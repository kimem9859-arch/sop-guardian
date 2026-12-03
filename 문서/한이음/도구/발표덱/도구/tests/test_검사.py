import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 검사  # noqa: E402

미니_덱 = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#000}
.stage{position:absolute;left:50%;top:50%;width:1920px;height:1080px;transform:translate(-50%,-50%);background:#fff;overflow:hidden}
.slide{position:absolute;inset:0;display:none;font:28px sans-serif}
.slide.active{display:block}
</style></head><body><div class="stage">{slides}</div><script>
const s=[...document.querySelectorAll('.slide')];let c=0;s[0].classList.add('active');
window.deck={count:()=>s.length,index:()=>c,go:i=>{s[c].classList.remove('active');c=i;s[c].classList.add('active');}};
</script></body></html>"""


def 덱(tmp_path, slides_html, name="deck.html"):
    p = tmp_path / name
    p.write_text(미니_덱.replace("{slides}", slides_html), encoding="utf-8")
    return p


정상 = ('<section class="slide" data-id="S01"><h1 class="cover-title">표지 제목</h1></section>'
        '<section class="slide" data-id="S02"><h2 class="slide-title">첫 본문</h2><p>본문 글</p></section>'
        '<section class="slide" data-id="S03"><h2 class="slide-title">부록 예비</h2></section>')

원고_예 = """# 원고
## S01 · 표지 제목
- 구분: 표지
- 시간: 0:20
- 화면: 제목만
- 출처:
- 대본: (나중 작업)

## S02 · 첫 본문
- 구분: 본문
- 시간: 16:00
- 화면: FSM 6상태로 순서를 판정 [통합 §7.2]
  - 버튼 5종 인식
- 출처: [통합 §7.2]
- 대본: (나중 작업)

## S03 · 부록 예비
- 구분: 부록
- 시간: 3:00
- 화면: 부록
- 출처:
- 대본: (나중 작업)
"""


def 원고(tmp_path, text=원고_예):
    p = tmp_path / "원고.md"
    p.write_text(text, encoding="utf-8")
    return p


def test_정상_덱은_브라우저_검사_통과(tmp_path):
    r = 검사.브라우저_검사(덱(tmp_path, 정상))
    assert r["ids"] == ["S01", "S02", "S03"]
    assert r["넘침"] == [] and r["작은글자"] == [] and r["외부요청"] == []


def test_넘침_작은글자_외부요청을_잡는다(tmp_path):
    나쁨 = ('<section class="slide" data-id="S01">'
           '<div style="position:absolute;left:1850px;top:10px;width:200px;height:50px">밖</div>'
           '<p style="font-size:12px">작은 글</p>'
           '<img src="https://example.com/a.png" width="10" height="10"></section>')
    r = 검사.브라우저_검사(덱(tmp_path, 나쁨))
    assert any("무대 밖" in x for x in r["넘침"])
    assert any("작은 글" in x for x in r["작은글자"])
    assert any("example.com" in x for x in r["외부요청"])


def test_상자_넘침을_잡는다(tmp_path):
    html = ('<section class="slide" data-id="S01"><div style="width:300px;height:40px;overflow:hidden">'
            + "긴 글 " * 80 + "</div></section>")
    r = 검사.브라우저_검사(덱(tmp_path, html))
    assert any("상자 넘침" in x for x in r["넘침"])


def test_본문_칸_밖으로_나간_것을_잡는다(tmp_path):
    # 가운데 맞춘 본문이 칸보다 길면 위로 넘쳐 제목을 덮는다 — 무대 안 · 잘리지 않는 상자라 앞 검사로는 못 잡았다(2026-10-07 음성비서)
    본문 = ('<section class="slide" data-id="S01"><div style="height:200px"></div>'
          '<div class="slide-body" style="height:300px;display:flex;flex-direction:column;justify-content:center">'
          '<div style="flex:none;height:500px">긴 본문</div></div></section>')
    r = 검사.브라우저_검사(덱(tmp_path, 본문))
    assert any("본문 칸 밖" in x for x in r["넘침"])
    맞음 = 본문.replace("height:500px", "height:250px")
    assert 검사.브라우저_검사(덱(tmp_path, 맞음))["넘침"] == []


def test_장식_요소는_검사하지_않는다(tmp_path):
    html = ('<section class="slide" data-id="S01"><div class="deco" style="position:absolute;left:1800px;'
            'width:400px;height:10px;font-size:10px">장식</div></section>')
    r = 검사.브라우저_검사(덱(tmp_path, html))
    assert r["넘침"] == [] and r["작은글자"] == []


def test_주석_출처_하한(tmp_path):
    html = ('<section class="slide" data-id="S01"><p class="note" style="font-size:20px">주석</p>'
            '<p class="cite" style="font-size:16px">출처</p>'
            '<p class="note" style="font-size:18px">작은주석</p></section>')
    r = 검사.브라우저_검사(덱(tmp_path, html))
    assert len(r["작은글자"]) == 1 and "작은주석" in r["작은글자"][0]


def test_캡처와_모아보기(tmp_path):
    캡처 = tmp_path / "캡처"
    검사.브라우저_검사(덱(tmp_path, 정상), 캡처=캡처)
    assert sorted(f.name for f in 캡처.glob("*.png")) == ["01_S01.png", "02_S02.png", "03_S03.png"]
    out = 검사.모아보기(캡처, tmp_path / "모아보기.png", 열=2)
    from PIL import Image
    assert Image.open(out).size == (960, 2 * (270 + 24))


def test_원고_읽기와_출처_누락(tmp_path):
    장들 = 검사.원고_읽기(원고(tmp_path))
    assert [s["id"] for s in 장들] == ["S01", "S02", "S03"]
    assert 장들[1]["시간초"] == 960 and 장들[2]["구분"] == "부록"
    assert 장들[1]["화면"] == ["FSM 6상태로 순서를 판정 [통합 §7.2]", "- 버튼 5종 인식"]
    assert 검사.출처_누락(장들) == ["S02: - 버튼 5종 인식"]


def test_시간_합계는_부록을_뺀다(tmp_path):
    합계, 빠짐 = 검사.시간_합계(검사.원고_읽기(원고(tmp_path)))
    assert 합계 == 20 + 960 and 빠짐 == []


def test_시간_칸이_틀리면_빠짐으로_센다(tmp_path):
    장들 = 검사.원고_읽기(원고(tmp_path, 원고_예.replace("- 시간: 0:20", "- 시간: 20초")))
    assert 검사.시간_합계(장들)[1] == ["S01"]


def test_원고_대조(tmp_path):
    장들 = 검사.원고_읽기(원고(tmp_path))
    assert 검사.원고_대조(장들, ["S01", "S02", "S03"], ["표지 제목", "첫  본문", "부록 예비"]) == []
    assert any("순서" in x for x in 검사.원고_대조(장들, ["S02", "S01", "S03"], ["첫 본문", "표지 제목", "부록 예비"]))
    문제 = 검사.원고_대조(장들, ["S01", "S02", "S03"], ["표지 제목", "다른 제목", "부록 예비"])
    assert any("S02" in x and "제목" in x for x in 문제)


def test_검사_전체와_종료코드(tmp_path):
    알맞다 = 원고_예.replace("- 시간: 16:00", "- 시간: 9:00")
    html = 덱(tmp_path, 정상)
    r = 검사.검사(html, 원고(tmp_path, 알맞다))
    assert r["통과"] is False
    assert r["항목"]["⑤출처누락"] == ["S02: - 버튼 5종 인식"] and r["항목"]["⑥시간"] == []
    assert r["정보"]["발표 시간"] == "9:20"
    assert 검사.main([str(html), "--원고", str(원고(tmp_path, 알맞다))]) == 1
    고친 = 알맞다.replace("  - 버튼 5종 인식", "  - 버튼 5종 인식 [통합 §6.1]")
    assert 검사.main([str(html), "--원고", str(원고(tmp_path, 고친))]) == 0


def test_잘라내기_허용은_넘침만_빼고_글자_크기는_본다(tmp_path):
    html = ('<section class="slide" data-id="S01"><div data-allow-overflow style="width:300px;height:40px;overflow:hidden">'
            + "긴 글 " * 80 + '<span style="font-size:12px">잘린 곳 작은 글</span></div></section>')
    r = 검사.브라우저_검사(덱(tmp_path, html))
    assert r["넘침"] == []
    assert any("잘린 곳 작은 글" in x for x in r["작은글자"])


def test_발표_시간은_8분에서_10분(tmp_path):
    # 모의 발표 뒤 최대 10분으로 줄임(사용자 2026-10-07)
    html = 덱(tmp_path, 정상)
    r = 검사.검사(html, 원고(tmp_path))                       # 예시 원고 = 16:20
    assert any("8:00~10:00" in x for x in r["항목"]["⑥시간"])
    짧다 = 원고_예.replace("- 시간: 16:00", "- 시간: 7:00")    # 7:20
    r = 검사.검사(html, 원고(tmp_path, 짧다))
    assert any("8:00~10:00" in x for x in r["항목"]["⑥시간"])
    알맞다 = 원고_예.replace("- 시간: 16:00", "- 시간: 9:00")  # 9:20
    assert 검사.검사(html, 원고(tmp_path, 알맞다))["항목"]["⑥시간"] == []


def test_시간_범위를_고른다(tmp_path):
    # 본선판(설계서 §20) — 5분 이내 · 4:00~5:00 · 학과판 기본값(8:00~10:00)은 그대로
    html = 덱(tmp_path, 정상)
    길다 = 원고_예.replace("- 시간: 16:00", "- 시간: 9:00")      # 9:20
    r = 검사.검사(html, 원고(tmp_path, 길다), 시간=(240, 300))
    assert any("4:00~5:00" in x for x in r["항목"]["⑥시간"])
    알맞다 = 원고_예.replace("- 시간: 16:00", "- 시간: 4:00")    # 4:20
    assert 검사.검사(html, 원고(tmp_path, 알맞다), 시간=(240, 300))["항목"]["⑥시간"] == []
    assert any("8:00~10:00" in x for x in 검사.검사(html, 원고(tmp_path, 알맞다))["항목"]["⑥시간"])
    고친 = 알맞다.replace("  - 버튼 5종 인식", "  - 버튼 5종 인식 [통합 §6.1]")
    assert 검사.main([str(html), "--원고", str(원고(tmp_path, 고친)), "--시간", "4:00-5:00"]) == 0
    assert 검사.main([str(html), "--원고", str(원고(tmp_path, 고친))]) == 1


# ── 4:3 무대 · 하한 · 시간 없음(장려상 계획서3 Task 2) ──

def test_시간_없음이면_시간_항목이_없다(tmp_path, monkeypatch):
    monkeypatch.setattr(검사, "브라우저_검사", lambda *a, **k: {"ids": [], "제목들": [], "넘침": [], "작은글자": [], "외부요청": []})
    p = 원고(tmp_path, "")
    r = 검사.검사("x.html", 원고=p, 시간=None)
    assert "⑥시간" not in r["항목"] and r["통과"]


def test_4대3_무대와_하한(tmp_path):
    p = 덱(tmp_path, '<section class="slide" data-id="S01"><p style="font-size:20px">작은 글</p></section>')
    p.write_text(p.read_text(encoding="utf-8").replace("width:1920px", "width:1440px"), encoding="utf-8")
    r = 검사.브라우저_검사(p, 무대=(1440, 1080), 하한={"본문": 22, "주석": 18, "출처": 16})
    assert r["작은글자"] and not r["넘침"]
    r = 검사.브라우저_검사(p, 무대=(1440, 1080), 하한={"본문": 18, "주석": 18, "출처": 16})
    assert not r["작은글자"]
