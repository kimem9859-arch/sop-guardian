import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 원고_점검  # noqa: E402

원고_예 = """# 원고
## S01 · 가
- 구분: 본문
- 시간: 0:30
- 화면: [배치: 사진 한 장 · 사진 오른쪽] 처리 속도 `○○ fps` [통합 §4.1]
- 출처:
- 대본: 평균 18.6 fps 였다

## S02 · 나
- 구분: 본문
- 시간: 0:30
- 화면: [배치: 사진 한 장 · 사진 오른쪽] 결과 `○.○초` · `○○%`
- 출처:
- 대본: (나중 작업)

## S33 · 활용
- 구분: 본문
- 시간: 0:30
- 화면: [배치: 큰 숫자] 캐시 86% 절감
- 출처:
- 대본: (나중 작업)
"""


def 쓰기(tmp_path, 글, 이름="원고.md"):
    p = tmp_path / 이름
    p.write_text(글, encoding="utf-8")
    return p


def test_배치_반복은_이웃한_본문만():
    장들 = [{"id": "S01", "구분": "본문", "화면": ["[배치: 표] 가"]},
           {"id": "S02", "구분": "본문", "화면": ["[배치: 표] 나"]},
           {"id": "S03", "구분": "간지", "화면": ["[배치: 간지]"]},
           {"id": "S04", "구분": "본문", "화면": ["[배치: 표] 다"]}]
    assert 원고_점검.배치_반복(장들) == ["S01→S02: 표"]


def test_옛_측정값은_화면과_대본에서_찾고_집계_장은_뺀다(tmp_path):
    r = 원고_점검.점검(쓰기(tmp_path, 원고_예), 장_순서=["S01", "S02", "S33"])
    assert r["항목"]["옛측정값"] == ["S01 대본: 18.6"]


def test_자리_대조(tmp_path):
    html = ('<section class="slide" data-id="S01"><p>처리 속도 <b>○○</b> fps</p></section>'
            '<section class="slide" data-id="S02"><p>○.○초</p></section>'
            '<section class="slide" data-id="S33"><p>86%</p></section>')
    r = 원고_점검.점검(쓰기(tmp_path, 원고_예), 쓰기(tmp_path, html, "덱.html"), 장_순서=["S01", "S02", "S33"])
    assert r["항목"]["자리대조"] == ["S02: 원고 2 · 화면 1"]
    assert r["항목"]["배치반복"] == ["S01→S02: 사진 한 장 · 사진 오른쪽"]
    assert r["통과"] is False


def test_순서와_종료코드(tmp_path):
    p = 쓰기(tmp_path, 원고_예)
    assert 원고_점검.점검(p, 장_순서=["S02", "S01", "S33"])["항목"]["순서"] != []
    assert 원고_점검.main([str(p)]) == 1


def test_본선_순서(tmp_path):
    # 설계서 §20 — 본문 11장 · 부록 없음
    assert 원고_점검.본선_순서 == ["S02", "S62", "S09", "S12", "S63", "S44", "S53", "S54", "S50", "S48", "S58"]
    p = 쓰기(tmp_path, 원고_예)
    assert 원고_점검.main([str(p), "--판", "본선"]) == 1
    순서_틀림 = 원고_점검.점검(p, 판="본선")["항목"]["순서"]
    assert 순서_틀림 and "본선" in 순서_틀림[0]
