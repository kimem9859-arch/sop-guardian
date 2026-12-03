import zipfile
from pathlib import Path
from 도구.검사_중복 import 후보
from 도구.검사_블라인드 import 찾기

def test_다른_절의_비슷한_문장을_잡는다():
    원고 = ("# Ⅰ. 개요\n## 1. 소개\n- 버튼을 누르기 직전에 순서 위반을 감지하여 경고함\n"
          "## 2. 배경\n- 버튼을 누르기 직전에 순서 위반을 감지해 경고함\n- 전혀 다른 내용의 문장이 여기에 있음\n")
    r = 후보(원고)
    assert r and r[0][1] == "1. 소개" and r[0][4] == "2. 배경"

def test_같은_절_안은_비교하지_않는다():
    원고 = "## 1. 소개\n- 같은 문장이 두 번 나오는 경우를 본다\n- 같은 문장이 두 번 나오는 경우를 본다\n"
    assert 후보(원고) == []

def test_블라인드_본문_문서정보_파일이름(tmp_path):
    금지 = {"학교": ["가나대학교"], "학과": ["반도체과"], "실명": ["홍길동"]}
    d = tmp_path / "a.docx"
    with zipfile.ZipFile(d, "w") as z:
        z.writestr("word/document.xml", "<w:t>반도체과 소개</w:t>")
        z.writestr("docProps/core.xml", "<dc:creator>홍길동</dc:creator>")
        z.writestr("word/media/가나대학교_전경.jpg", b"x")
    걸림 = {(종류, 낱말) for _, 종류, 낱말 in 찾기(d, 금지)}
    assert 걸림 == {("학과", "반도체과"), ("실명", "홍길동"), ("학교", "가나대학교")}
    assert ("실명", "홍길동") not in {(종류, 낱말) for _, 종류, 낱말 in 찾기(d, 금지, 실명허용=True)}

def test_블라인드_원고_md(tmp_path):
    f = tmp_path / "원고.md"
    f.write_text("- 홍길동 팀원이 만듦\n", "utf8")
    assert 찾기(f, {"실명": ["홍길동"]})


def test_중복_html_형식은_장끼리_비교한다():
    from 도구.검사_중복 import 문장들_html
    html = ('<section class="slide" data-id="S03"><h2 class="slide-title">가</h2><p>손끝이 버튼 안쪽에 머물면 경고를 띄운다</p></section>'
            '<section class="slide" data-id="S09"><h2 class="slide-title">나</h2><div>손끝이 버튼 안쪽에 머물면 경고를 띄운다</div></section>')
    문 = 문장들_html(html)
    assert ("S03", 0, "손끝이 버튼 안쪽에 머물면 경고를 띄운다") in 문
    r = 후보(html, 형식="html")
    assert r and r[0][0] == 1.0 and {r[0][1], r[0][4]} == {"S03", "S09"}
