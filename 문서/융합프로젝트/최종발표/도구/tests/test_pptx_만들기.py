import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pptx_만들기 as M  # noqa: E402


def test_무대_px_를_EMU_와_pt_로():
    assert M.px_emu(1) == 6350 and M.px_emu(1920) == 12192000
    assert M.px_pt(40) == 20 and M.px_pt(28) == 14


def test_CSS_색():
    assert M.css_색("rgb(214, 48, 39)") == ("D63027", 1.0)
    assert M.css_색("rgba(43, 43, 43, 0.72)") == ("2B2B2B", 0.72)
    assert M.css_색("rgba(0, 0, 0, 0)")[1] == 0
    assert M.css_색("transparent")[1] == 0


def test_테마_색_이름():
    assert M.테마_색("D63027") == "accent1"
    assert M.테마_색("2B2B2B") == "tx1" and M.테마_색("FDF4ED") == "bg2"
    assert M.테마_색("123456") is None


def test_선형_그라데이션_각도와_멈춤():
    g = M.그라데이션("linear-gradient(90deg, rgb(232, 93, 47), rgba(0, 0, 0, 0))")
    assert g["ooxml각"] == 0
    assert g["멈춤"] == [(0.0, "E85D2F", 1.0), (1.0, "E85D2F", 0.0)]   # 투명 멈춤은 이웃 색 · 알파 0
    g = M.그라데이션("linear-gradient(rgb(255, 82, 71) 0%, rgb(214, 48, 39) 45%, rgb(184, 36, 28) 100%)")
    assert g["ooxml각"] == 90 and [m[0] for m in g["멈춤"]] == [0.0, 0.45, 1.0]
    assert M.그라데이션("linear-gradient(to right, rgb(0, 0, 0), rgb(255, 255, 255))")["ooxml각"] == 0
    g = M.그라데이션("linear-gradient(135deg, rgb(0, 0, 0), rgb(1, 1, 1), rgb(2, 2, 2))")
    assert g["ooxml각"] == 45 and [m[0] for m in g["멈춤"]] == [0.0, 0.5, 1.0]
    assert M.그라데이션("none") is None


def test_그림자():
    assert M.그림자("rgba(214, 48, 39, 0.08) 0px 2px 12px 0px") == \
        {"색": "D63027", "알파": 0.08, "dx": 0.0, "dy": 2.0, "흐림": 12.0, "퍼짐": 0.0}
    assert M.그림자("none") is None


def test_테두리_삼각형():
    # border-left 14 주황 · 위아래 9 투명 · 내용 0 → 오른쪽을 가리키는 삼각형
    상자 = {"w": 14, "h": 18, "bw": [9, 0, 9, 14],
          "bc": ["rgba(0, 0, 0, 0)", "rgb(232, 93, 47)", "rgba(0, 0, 0, 0)", "rgb(232, 93, 47)"],
          "bs": ["solid"] * 4}
    assert M.삼각형(상자) == ("오른쪽", "E85D2F", 1.0)
    assert M.삼각형({**상자, "w": 40}) is None   # 내용 폭이 있으면 보통 테두리


def test_object_fit_cover_자르기():
    # 1000×500 원본을 400×400 상자에 cover → 800×400 으로 보이고 좌우 25% 씩 잘림
    assert M.cover_자르기(1000, 500, 400, 400) == pytest.approx((0.25, 0.0, 0.25, 0.0))
    # 보이는 칸이 상자보다 작으면(조상 overflow) 그만큼 더 자름
    assert M.cover_자르기(1000, 500, 400, 400, 보임=(0, 0, 400, 200)) == pytest.approx((0.25, 0.0, 0.25, 0.5))


def test_굵기와_글꼴_이름():
    assert M.글꼴(400) == ("+mn-lt", "+mn-ea", False)
    assert M.글꼴(700) == ("+mn-lt", "+mn-ea", True)
    assert M.글꼴(600) == ("Pretendard SemiBold", "Pretendard SemiBold", False)
    assert M.글꼴(800)[0] == "Pretendard ExtraBold" and M.글꼴(500)[0] == "Pretendard Medium"


def test_글상자_배치_왼쪽_내어쓰기():
    줄들 = [{"l": 100, "r": 500, "base": 140, "fs": 28}, {"l": 128, "r": 400, "base": 182, "fs": 28},
          {"l": 128, "r": 300, "base": 224, "fs": 28}]
    b = M.글상자_배치(줄들, "l", None)
    assert b["간격"] == 42 and b["x"] == 100 and b["marL"] == 28 and b["indent"] == -28
    assert b["y"] == pytest.approx(140 - 42 + M.아래_비율 * 28)
    assert b["w"] > 400   # 다시 줄이 바뀌지 않게 여유


def test_글상자_배치_가운데_한_줄():
    b = M.글상자_배치([{"l": 300, "r": 500, "base": 80, "fs": 40}], "c", 60)
    assert b["간격"] == 60 and b["marL"] == 0 and b["indent"] == 0
    assert b["x"] + b["w"] / 2 == pytest.approx(400)


def test_한_줄은_글자_상자_가운데에_세운다():
    # 정확 줄 간격의 첫 기준선 자리는 프로그램마다 달라(LibreOffice · PowerPoint) 원 안 숫자가 위로 뜬다 —
    # 한 줄은 100% 줄 간격 + 세로 가운데로, 브라우저 글자 상자(t~b) 가운데에 맞춘다
    b = M.글상자_배치([{"l": 114.8, "r": 134.8, "t": 81.1, "b": 124.1, "base": 115.4, "fs": 36}], "l", 54)
    assert b["세로"] == "ctr" and b["간격"] is None
    assert b["y"] + b["h"] / 2 == pytest.approx((81.1 + 124.1) / 2) and b["h"] == pytest.approx(43)
    assert b["x"] == pytest.approx(114.8)


def test_가운데가_아니면_정확_줄_간격():
    b = M.글상자_배치([{"l": 0, "r": 100, "t": 10, "b": 43, "base": 36.3, "fs": 28}], "l", 42, 가운데=False)
    assert b["세로"] == "t" and b["간격"] == 42


def test_상자_가운데_글을_찾는다():
    원 = {"kind": "box", "이름": "div.num", "x": 96, "y": 74.3, "w": 57.6, "h": 57.6}
    카드 = {"kind": "box", "이름": "div.card", "x": 50, "y": 50, "w": 600, "h": 200}
    숫자 = {"kind": "text", "이름": "div.num", "줄": [{"l": 114.8, "r": 134.8, "t": 81.1, "b": 124.1}]}
    제목 = {"kind": "text", "이름": "div.card", "줄": [{"l": 80, "r": 300, "t": 70, "b": 103}]}
    assert M.가운데_상자(숫자, [원, 카드]) is 원
    assert M.가운데_상자(제목, [원, 카드]) is None


def test_뒤흐림은_그_자리만_흐린다():
    import io
    from PIL import Image
    im = Image.new("RGBA", (200, 100), (255, 255, 255, 255))
    for x in range(0, 200, 2):              # 세로 줄무늬 — 흐리면 회색으로 뭉개진다
        for y in range(100):
            im.putpixel((x, y), (0, 0, 0, 255))
    b = io.BytesIO(); im.save(b, "PNG")
    out = Image.open(io.BytesIO(M.뒤흐림_적용(b.getvalue(), {"x": 0, "y": 0, "w": 100},
                                             [{"x": 50, "y": 0, "w": 50, "h": 50, "흐림": 4, "채도": 1, "둥": 0}]))).convert("L")
    assert out.getpixel((10, 10)) == 0 and out.getpixel((11, 10)) == 255      # 밖은 그대로(2배 크기 그림)
    assert 60 < out.getpixel((150, 40)) < 200                                  # 안은 뭉개짐


def test_반투명_색을_바탕에_섞기():
    assert M.섞기("000000", 0.5, "FFFFFF") == "808080"
    assert M.섞기("D63027", 1.0, "FDF4ED") == "D63027"


def test_구역_이름은_간지_글에서_읽는다():
    # 장 구성이 바뀌어도(모의 발표 뒤 Ⅴ = 결과와 배운 점) 고정 표를 고치지 않게 — 간지의 번호 · 제목을 그대로
    def 글(이름, t): return {"kind": "text", "이름": 이름, "줄": [{"runs": [[0, t]]}]}
    간지 = {"id": "S55", "kind": "간지", "items": [글("div.divider-num", "Ⅴ"), 글("h2.divider-title.slide-title", "결과와 배운 점")]}
    본문 = {"id": "S50", "kind": "본문", "items": []}
    부록 = {"id": "S27", "kind": "부록", "items": []}
    assert M.구역_이름들([{"id": "S02", "kind": "표지", "items": []}, 간지, 본문, 부록]) == ["시작", "Ⅴ 결과와 배운 점", "Ⅴ 결과와 배운 점", "부록"]


# ── 본선판(설계서 §20) — 가벼운 애니메이션 · 장 넘김 · 영상 첫 화면 ──

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def test_애니_xml_은_묶음을_차례대로_나타나게():
    from lxml import etree
    xml = M.애니_xml([[11, 12], [13]], 간격=400)
    t = etree.fromstring(xml)
    ns = {"p": P_NS}
    assert [e.get("spid") for e in t.iterfind(".//p:spTgt", ns)][::2] == ["11", "12", "13"]   # set · animEffect 가 같은 도형을 두 번 가리킴
    효과 = t.findall(".//p:cTn[@presetClass='entr']", ns)
    assert [e.get("presetID") for e in 효과] == ["10", "10", "10"]                            # 10 = 페이드
    assert [e.get("nodeType") for e in 효과] == ["afterEffect", "withEffect", "afterEffect"]
    assert len(t.findall(".//p:animEffect[@filter='fade']", ns)) == 3


def test_전환과_애니는_PowerPoint_순서대로_들어간다():
    import io
    from pptx import Presentation
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    a = s.shapes.add_textbox(0, 0, 100, 100)
    b = s.shapes.add_textbox(0, 200, 100, 100)
    M.애니_넣기(s, [[a.shape_id], [b.shape_id]], 전환=True)
    이름 = [etree_local(e) for e in s._element]
    assert 이름.index("transition") < 이름.index("timing") and 이름[0] == "cSld"
    buf = io.BytesIO(); prs.save(buf); buf.seek(0)
    assert len(Presentation(buf).slides) == 1


def test_전환만_넣을_수도_있다():
    from pptx import Presentation
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    M.애니_넣기(s, [], 전환=True)
    이름 = [etree_local(e) for e in s._element]
    assert "transition" in 이름 and "timing" not in 이름


def etree_local(e):
    return e.tag.split("}")[1]


def test_측정은_영상_첫화면을_그림으로_잡고_애니_번호를_단다(tmp_path):
    from PIL import Image
    Image.new("RGB", (160, 90), "red").save(tmp_path / "첫.png")
    덱 = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#000}
.stage{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#fff;overflow:hidden}
.slide{position:absolute;inset:0;display:none;font:28px sans-serif}.slide.active{display:block}
video{position:absolute;left:100px;top:100px;width:640px;height:360px}
</style></head><body><div class="stage"><section class="slide active" data-id="S01">
<p data-anim="1" style="position:absolute;left:100px;top:600px;margin:0">첫 묶음</p>
<video poster="첫.png" data-video></video></section></div><script>
const s=[...document.querySelectorAll('.slide')];let c=0;
window.deck={count:()=>s.length,index:()=>c,go:i=>{s[c].classList.remove('active');c=i;s[c].classList.add('active');}};
</script></body></html>"""
    p = tmp_path / "덱.html"
    p.write_text(덱, encoding="utf-8")
    장 = M.측정(p)[0]
    그림 = [it for it in 장["items"] if it["kind"] == "img"]
    assert len(그림) == 1 and 그림[0]["src"].endswith("첫.png") and round(그림[0]["w"]) == 640
    글 = [it for it in 장["items"] if it["kind"] == "text"]
    assert 글 and all(it.get("anim") == "1" for it in 글)


def test_애니_묶음엔_그_번호_항목의_도형만_든다(monkeypatch, tmp_path):
    # 10/17 사용자 — 7 · 9장으로 넘어갈 때 문제: 제목 · 배경 원 · 장 틀(id 1)까지 묶음 1에 들어가 있었다
    빌더 = M.만들기(tmp_path)

    def 가짜(slide, it, 글꼴표):
        for _ in range(it["몇"]):
            slide.shapes.add_textbox(0, 0, 100, 100)
    monkeypatch.setattr(빌더, "_장_항목", 가짜)
    항목 = [{"kind": "text", "z": 0, "순": 0, "몇": 3}, {"kind": "text", "z": 0, "순": 1, "몇": 2, "anim": "1"},
            {"kind": "text", "z": 0, "순": 2, "몇": 1, "anim": "2"}]
    빌더.장_만들기({"id": "S54", "bg": "rgb(255, 255, 255)", "글꼴": {}, "items": 항목})
    _, 묶음 = 빌더._애니[0]
    번호 = lambda k: [e.find(f".//{{{P_NS}}}cNvPr").get("id") for e in 묶음[k]]
    assert 번호("1") == ["5", "6"] and 번호("2") == ["7"]       # 2 · 3 · 4 = 애니 없는 글상자 · 1 = 장 틀
