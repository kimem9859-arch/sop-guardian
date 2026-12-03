import hashlib, json, re, subprocess, zipfile
from pathlib import Path
import pytest
from PIL import Image
from 도구.서식견본 import 뽑기
from 도구.조판 import 조판
from 도구.원고 import 원고오류

원본 = Path.home() / "project-docs/백업/한이음/01_개발보고서/원본·최종본/2026 한이음 드림업 개발보고서_최종.docx"
원본_지문 = "b28d57dff019496d5ca7dd736a0e8863"


def 지문(p): return hashlib.md5(p.read_bytes()).hexdigest()
def 문서(p, 이름="word/document.xml"): return zipfile.ZipFile(p).read(이름).decode("utf8")
def 글(x): return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x))


@pytest.fixture(scope="module")
def 견본():
    return 뽑기(원본)


@pytest.fixture
def 만든(tmp_path, 견본):
    Image.new("RGB", (4000, 1000), "white").save(tmp_path / "넓은.png")
    Image.new("RGB", (300, 300), "white").save(tmp_path / "작은.png")
    (tmp_path / "원고.md").write_text("""@프로젝트명: 시험 작품명
@날짜: 2026. 10. 30
@주제영역: 업무
@기술분야: 인공지능
@요약.소개: 첫째 줄 / 둘째 줄
# Ⅰ. 프로젝트 개요
## 1. 첫 절
### 첫 소제목
- 글머리 A & <B>
## 2. 둘째 절
### 둘째 절 첫 소제목
* 문제: 내어쓰기
!그림 넓은.png 100 | 넓은 그림
|표 1,1|
| 구분 | 내용 |
| 가 | {사진:작은.png} |
| ^ | 다 |

- 근거가 있는 문장[^1]
※ [^1] 출처 하나 · 2026
|표 1c,2b|
| 기능 | 설명 |
| 굵은 칸 | 글머리 하나 / 글머리 둘 |
""", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    return out


def test_견본에_필요한_종류가_다_있다(견본):
    assert {"장", "절", "소제목", "소제목_abstract", "항목", "글머리", "내어쓰기", "그림", "그림제목", "표", "빈줄_장앞", "빈줄_장뒤", "빈줄_절앞"} <= set(견본)
    assert all("<w:r>" not in 견본[k] and "<w:r " not in 견본[k] for k in ("빈줄_장앞", "빈줄_장뒤", "빈줄_절앞"))
    assert "HY헤드라인M" in 견본["장"] and 'w:val="28"' in 견본["절"]


def test_원본은_바뀌지_않는다(만든):
    assert 지문(원본) == 원본_지문


def test_형식_검사_통과(만든):
    v = next(Path.home().glob(".claude/plugins/cache/anthropic-agent-skills/document-skills/*/skills/docx/scripts/office/validate.py"))
    r = subprocess.run(["python3", str(v), str(만든), "--original", str(원본)], capture_output=True, text=True, cwd=v.parents[2])
    assert "PASSED" in r.stdout, r.stdout + r.stderr


def test_본문_글_특수문자(만든):
    x = 문서(만든)
    assert "글머리 A &amp; &lt;B&gt;" in x and "[그림 1] 넓은 그림" in 글(x)
    assert "Ⅲ. 프로젝트 수행 내용" not in 글(x)          # 1차 본문은 비워졌다


def test_절마다_소제목_번호가_새로(만든):
    x, n = 문서(만든), 문서(만든, "word/numbering.xml")
    ids = re.findall(r'<w:numId w:val="(\d+)"/>', "".join(p for p in re.findall(r"<w:p>.*?</w:p>", x, re.S) if "소제목" in 글(p)))
    assert len(set(ids)) == 2
    for i in ids:
        assert re.search(rf'<w:num w:numId="{i}"><w:abstractNumId w:val="\d+"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/>', n)


def test_그림_너비_상한(만든):
    x = 문서(만든)
    폭 = (11906 - 1134 - 1134) * 635
    cx = [int(c) for c in re.findall(r'<wp:extent cx="(\d+)"', x)]
    assert cx and max(cx) <= 폭
    표 = re.findall(r"<w:tbl>.*?</w:tbl>", x, re.S)[-2]
    칸 = re.search(r"<w:tc>(?:(?!</w:tc>).)*?<w:drawing>.*?</w:tc>", 표, re.S).group(0)
    tcw = int(re.search(r'<w:tcW w:w="(\d+)"', 칸).group(1))
    assert int(re.search(r'<wp:extent cx="(\d+)"', 칸).group(1)) <= tcw * 635


def test_표_병합(만든):
    표 = re.findall(r"<w:tbl>.*?</w:tbl>", 문서(만든), re.S)[-2]
    assert '<w:vMerge w:val="restart"/>' in 표 and "<w:vMerge/>" in 표


def test_표지_요약본(만든):
    x = 글(문서(만든))
    assert "시험 작품명" in x and "2026. 10. 30" in x and "2026. 9. 08" not in x
    assert "■ 업무" in x and "□ 생활" in x and "■ 인공지능" in x and "□ 소프트웨어" in x
    assert "첫째 줄" in x and "둘째 줄" in x


def test_문서_정보_비움(만든):
    c = 문서(만든, "docProps/core.xml")
    assert not re.search(r"<dc:creator>[^<]+<", c) and not re.search(r"<cp:lastModifiedBy>[^<]+<", c)


def test_안_쓰는_1차_그림은_빠진다(만든):
    z = zipfile.ZipFile(만든)
    media = [n for n in z.namelist() if n.startswith("word/media/")]
    rels = z.read("word/_rels/document.xml.rels").decode()
    원래 = [n for n in zipfile.ZipFile(원본).namelist() if n.startswith("word/media/")]
    assert all(Path(m).name in rels for m in media) and len(media) < len(원래)


def test_장_절_앞뒤_빈줄은_1차처럼(만든):
    """1차는 빈 단락으로 간격을 낸다 — 장 앞 · 장 뒤 한 줄, 둘째 절부터 절 앞 한 줄."""
    x = 문서(만든)
    ps = [글(p).strip() for p in re.findall(r"<w:p[ >].*?</w:p>", x[x.rfind("<w:tbl>", 0, x.find("Ⅰ. 프로젝트 개요")):], re.S)]
    k = ps.index("Ⅰ. 프로젝트 개요")
    assert ps[k - 1] == "" and ps[k + 1] == "" and ps[k + 2] == "1. 첫 절"
    j = ps.index("2. 둘째 절")
    assert ps[j - 1] == "" and ps[j - 2] != ""
    단 = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)
    k = next(i for i, p in enumerate(단) if 글(p).strip() == "Ⅰ. 프로젝트 개요")
    assert 'w:sz w:val="10"' in 단[k + 1] and "<w:r>" not in 단[k + 1]   # 장 뒤 빈 줄 = 1차처럼 글 조각 없이 작은 크기


def test_새_그림_부품_이름은_ASCII(만든):
    """Word 는 docx 안 부품 이름에 한글이 있으면 「파일이 손상되었습니다」로 거부한다(2026-10-16 실측 · validate 는 통과)."""
    z = zipfile.ZipFile(만든)
    assert all(n.isascii() for n in z.namelist()), [n for n in z.namelist() if not n.isascii()]


def test_제목과_그림은_다음_단락과_같은_쪽에(만든):
    """장 · 절 · 소제목 · 그림 단락이 쪽 끝에 홀로 남지 않게 keepNext(2026-10-16 · Ⅰ장 4쪽 끝에 소제목만 남음)."""
    x = 문서(만든)
    ps = re.findall(r"<w:p[ >].*?</w:p>", x[x.find("Ⅰ. 프로젝트 개요") - 3000:], re.S)
    def 단(t): return next(p for p in ps if 글(p).strip() == t)
    for t in ("Ⅰ. 프로젝트 개요", "1. 첫 절", "첫 소제목", "2. 둘째 절"):
        assert "<w:keepNext/>" in 단(t), t
    assert all("<w:keepNext/>" in p for p in ps if "<w:drawing>" in p and "<w:tbl>" not in p and "넓은" in 글(ps[ps.index(p) + 1]))
    assert "<w:keepNext/>" not in 단("글머리 A & <B>".replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def test_표_머리_행은_쪽마다_반복(만든):
    표 = re.findall(r"<w:tbl>.*?</w:tbl>", 문서(만든), re.S)[-2]
    첫행 = re.search(r"<w:tr[ >].*?</w:tr>", 표, re.S).group(0)
    assert "<w:tblHeader/>" in 첫행 and 표.count("<w:tblHeader/>") == 1


def test_위첨자_번호와_작은_출처_단락(만든):
    """출처는 본문 괄호가 아니라 문장 끝 위첨자 번호 + 절 아래 작은 글씨(사용자 2026-10-16)."""
    x = 문서(만든)
    assert "[^" not in 글(x)
    ps = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)
    근거 = next(p for p in ps if 글(p).startswith("근거가 있는 문장"))
    위 = re.search(r'<w:r>(?:(?!</w:r>).)*<w:vertAlign w:val="superscript"/>(?:(?!</w:r>).)*<w:t[^>]*>1</w:t></w:r>', 근거, re.S)
    assert 위, 근거[-400:]
    출처 = next(p for p in ps if "출처 하나" in 글(p))
    assert 'w:sz w:val="16"' in 출처 and "<w:numPr>" not in 출처 and 글(출처).strip() == "1 출처 하나 · 2026"


def test_표_칸서식_c는_굵게_가운데_b는_글머리(만든):
    """1차 기능 표처럼 — 기능 칸 = 굵게 · 가운데, 설명 칸 = 「•」 글머리 · 보통 굵기(2026-10-16)."""
    표 = re.findall(r"<w:tbl>.*?</w:tbl>", 문서(만든), re.S)[-1]
    몸 = re.findall(r"<w:tr[ >].*?</w:tr>", 표, re.S)[1]
    c칸, b칸 = re.findall(r"<w:tc>.*?</w:tc>", 몸, re.S)
    assert '<w:jc w:val="center"/>' in c칸 and "<w:b/>" in c칸
    b단락 = re.findall(r"<w:p[ >].*?</w:p>", b칸, re.S)
    assert len(b단락) == 2 and all("<w:numPr>" in p and "<w:b/>" not in re.sub(r"<w:pPr>.*?</w:pPr>", "", p, flags=re.S) for p in b단락)


def test_장_제목_뒤_빈줄도_다음과_같은_쪽(만든):
    x = 문서(만든)
    단 = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)
    k = next(i for i, p in enumerate(단) if 글(p).strip() == "Ⅰ. 프로젝트 개요")
    assert "<w:keepNext/>" in 단[k + 1]


def test_틀표_칠하기는_그_행의_월_칸만_노랗게(tmp_path, 견본):
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 14|\n칠 작업자 UI 개발 => 7,8,10\n칠 AI 데이터셋 구축, 라벨링 => 9\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    def 칠한_달(행글):
        for tr in re.findall(r"<w:tr[ >].*?</w:tr>", x, re.S):
            tcs = re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)
            if len(tcs) == 11 and 글(tcs[1]).strip() == 행글:
                return [4 + i for i, tc in enumerate(tcs[2:]) if 'w:fill="FFFF00"' in tc]
    assert 칠한_달("작업자 UI 개발") == [7, 8, 10]
    assert 칠한_달("AI 데이터셋 구축, 라벨링") == [9]
    assert 칠한_달("음성 안내 기능 개발") == [8, 9]          # 손대지 않은 행은 그대로


def test_틀표_칠_표시는_1차에_없던_달만_주황으로(tmp_path, 견본):
    # 사용자가 1차 뒤 더한 칸을 확인하도록(2026-10-17) — 1차 「작업자 UI 개발」 = 7 · 8월
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 14|\n칠 표시\n칠 작업자 UI 개발 => 7,8,10\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    for tr in re.findall(r"<w:tr[ >].*?</w:tr>", x, re.S):
        tcs = re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)
        if len(tcs) == 11 and 글(tcs[1]).strip() == "작업자 UI 개발":
            칸 = tcs[2:]
    assert [4 + i for i, tc in enumerate(칸) if 'w:fill="FFFF00"' in tc] == [7, 8]
    assert [4 + i for i, tc in enumerate(칸) if 'w:fill="FFC000"' in tc] == [10]


def test_틀표_바꾸기는_조각_앞뒤_빈칸을_두고_글만(tmp_path, 견본):
    # 1차 개발 환경 표의 「 YOLOv8 8.4.117」처럼 앞에 빈칸이 붙은 조각도 빈칸 없이 적어 바꾼다
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 13|\nYOLOv8 8.4.117 => YOLOv8 8.4.171\nㅈ => \n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    assert "> YOLOv8 8.4.171<" in x and "YOLOv8 8.4.117" not in x
    assert ">ㅈ<" not in x


def test_틀표_바꾸기는_이어진_조각을_세로줄로_묶어_한번에(tmp_path, 견본):
    # 1차 개발 환경 표의 「 (」「비전 추론용」「)」처럼 여러 조각에 걸친 글 — 「)」 하나만으로는 앞의 「BlazeHandLandmark)」를 먼저 지운다
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 13|\n( | 비전 추론용 | ) => \n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    t = 글(문서(out))
    assert "비전 추론용" not in t and "(8GB, Cortex-A76 2.4GHz)  [2]" in t
    assert "BlazeHandLandmark)" in t


def _조각들(x, 글자):
    return [r for r in re.findall(r"<w:r[ >].*?</w:r>", x, re.S) if 글(r) == 글자]


def test_빨강_지움_표시는_빨간_글자와_빨간_취소선(tmp_path, 견본):
    """전체 검토 변경 표시(사용자 2026-10-17) — {빨강:…} = 고친 · 새 글 · {지움:…} = 지운 글(빨간 취소선)."""
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n### 소제목\n- 앞 {빨강:새 글} 뒤 {지움:옛 글}\n"
                                      "|표 50,50|\n| 가 | 나 |\n| {빨강:칸 글} | 그대로 |\n\n※ - {지움:조건 줄}\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    빨강 = 'w:color w:val="FF0000"'
    for 글자, 줄 in (("새 글", False), ("칸 글", False), ("옛 글", True), ("조건 줄", True)):
        r = _조각들(x, 글자)
        assert r and 빨강 in r[0] and ("<w:strike/>" in r[0]) == 줄, 글자
    assert all(빨강 not in r for r in _조각들(x, "앞 ") + _조각들(x, "그대로"))
    assert "{빨강" not in 글(x) and "{지움" not in 글(x)
    # 글자 서식 순서(규격) — strike 는 color 앞, color 는 sz 앞
    rpr = re.search(r"<w:rPr>.*?</w:rPr>", _조각들(x, "조건 줄")[0], re.S).group(0)
    assert rpr.index("<w:strike/>") < rpr.index("<w:color") < rpr.index("<w:sz ")


def test_표_칸_사진_뒤_숫자는_칸_너비에_대한_비율(tmp_path, 견본):
    # 사용자가 Word 에서 줄여 둔 사진 크기를 원고로 남긴다(2026-10-18) — {사진:파일 50} = 칸 안쪽 너비의 50%
    Image.new("RGB", (300, 300), "white").save(tmp_path / "작은.png")
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|표 50,50|\n| 가 | 나 |\n| {사진:작은.png} | {사진:작은.png 50} |\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    cx = [int(c) for c in re.findall(r'<wp:extent cx="(\d+)"', 문서(out))]
    cx = cx[-2:]                           # 앞의 것은 1차 틀 표지 그림
    assert abs(cx[1] / cx[0] - 0.5) < 0.01


def test_표_칸_사진은_칸_안쪽_여백을_뺀_폭에_딱_맞고_비율_유지(tmp_path, 견본):
    # 사용자 2026-10-19 「사진 가로 길이를 열 폭에 딱 맞게 · 비율을 유지」 — 칸 안쪽 = 칸 폭 − 표 스타일 a1 왼쪽 · 오른쪽 여백 108 + 108
    Image.new("RGB", (400, 300), "white").save(tmp_path / "가로.png")
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|표 50,50|\n| 가 | 나 |\n| 글 | {사진:가로.png} |\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    칸 = [c for c in re.findall(r"<w:tc>.*?</w:tc>", x, re.S) if "<w:drawing>" in c][-1]
    w = int(re.search(r'<w:tcW w:w="(\d+)"', 칸).group(1))
    cx, cy = (int(v) for v in re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"/>', 칸).groups())
    assert cx == (w - 216) * 635, (cx, w)
    assert abs(cy / cx - 300 / 400) < 0.001


def test_표_앞_단락은_뒤를_띄우고_표_뒤_단락은_앞을_띄운다(tmp_path, 견본):
    # 사용자 2026-10-19 「표와 소제목 또는 절 제목 사이 간격이 좁다」 — 표 바로 앞 단락 뒤 120(6pt) · 바로 뒤 단락 앞 200(10pt)
    # 표 뒤가 절 앞 빈 줄이면 빈 줄이 이미 띄우므로 더하지 않는다
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n### 소제목\n|표 50,50|\n| 가 | 나 |\n| 다 | 라 |\n\n"
                                    "### 다음 소제목\n- 글머리\n|표 50,50|\n| 마 | 바 |\n| 사 | 아 |\n\n## 2. 다음 절\n- 끝\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    본문 = x[x.index(">Ⅰ. 장<"):]                 # 「본문」 글자는 1차 틀에서 여러 조각이라 첫 장 제목부터
    for 앞글, 표첫칸, 뒤글 in (("소제목", "가", "다음 소제목"), ("글머리", "마", None)):
        표시작 = 본문.index("<w:tbl>", 본문.index(f">{앞글}<"))
        앞p = 본문[본문.rindex("<w:p>", 0, 표시작) if 본문.rfind("<w:p>", 0, 표시작) > 본문.rfind("<w:p ", 0, 표시작) else 본문.rindex("<w:p ", 0, 표시작):표시작]
        assert 'w:after="120"' in 앞p, 앞p[:300]
        표끝 = 본문.index("</w:tbl>", 표시작) + len("</w:tbl>")
        뒤p = re.match(r"<w:p[ >].*?</w:p>", 본문[표끝:], re.S).group(0)
        if 뒤글:
            assert 뒤글 in 글(뒤p) and 'w:before="200"' in 뒤p, 뒤p[:300]
        else:                                   # 절 앞 빈 줄 — 그대로
            assert 글(뒤p) == "" and 'w:before="200"' not in 뒤p, 뒤p[:300]


def test_그림도_표처럼_앞_단락은_뒤를_띄우고_그림_설명_뒤_단락은_앞을_띄운다(tmp_path, 견본):
    # 사용자 2026-10-19 문단 간격 점검 A 「적용」 — 제목 → 그림 앞 120(6pt) · 그림 설명 → 다음 단락 앞 200(10pt)
    Image.new("RGB", (400, 200), "white").save(tmp_path / "그림.png")
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n### 소제목\n!그림 그림.png 50 | 설명\n### 다음 소제목\n- 끝\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    본문 = x[x.index(">Ⅰ. 장<"):]
    단락들 = re.findall(r"<w:p[ >].*?</w:p>", 본문, re.S)
    k = next(i for i, p in enumerate(단락들) if "<w:drawing>" in p)
    assert 글(단락들[k - 1]) == "소제목" and 'w:after="120"' in 단락들[k - 1], 단락들[k - 1][:300]
    assert "[그림 1] 설명" in 글(단락들[k + 1])
    assert 글(단락들[k + 2]) == "다음 소제목" and 'w:before="200"' in 단락들[k + 2], 단락들[k + 2][:300]


def test_사진_칸은_위아래_가운데_정렬(tmp_path, 견본):
    # 사진이 칸 위에 붙어 있었음(사용자 2026-10-18 「칸 중앙에 배치되게」)
    Image.new("RGB", (300, 300), "white").save(tmp_path / "작은.png")
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|표 50,50|\n| 가 | 나 |\n| 글이 길게 / 여러 줄 / 있는 칸 | {사진:작은.png 50} |\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    칸 = [c for c in re.findall(r"<w:tc>.*?</w:tc>", 문서(out), re.S) if "<w:drawing" in c]
    assert 칸 and all('<w:vAlign w:val="center"/>' in c for c in 칸)
    assert all('<w:jc w:val="center"/>' in re.search(r"<w:p[ >].*?</w:p>", c, re.S).group(0) for c in 칸)
    # 견본 단락의 1.4배 줄 간격이 사진 줄에 걸리면 사진이 위로 치우친다 → 사진 단락은 1배 · 앞뒤 0
    단 = [p for c in 칸 for p in re.findall(r"<w:p[ >].*?</w:p>", c, re.S) if "<w:drawing" in p]
    assert all('<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>' in p for p in 단)


def test_틀표_새_글의_세로줄_슬래시는_같은_칸에_새_줄(tmp_path, 견본):
    # 1차 개발 환경 표 칸에 항목을 한 줄 더한다(사용자 2026-10-19 「공유기 추가」) — 「옛 => 새 / 더할 줄」
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 13|\nArduino UNO R4 Minima => Arduino UNO R4 Minima / {빨강:공유기}\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    칸 = next(c for c in re.findall(r"<w:tc>.*?</w:tc>", x, re.S) if "Arduino UNO R4 Minima" in 글(c))
    줄 = [글(p) for p in re.findall(r"<w:p[ >].*?</w:p>", 칸, re.S)]
    assert 줄[-2:] == ["Arduino UNO R4 Minima", "공유기"], 줄
    assert " / " not in 글(칸) and "\x01" not in x
    assert 'w:color w:val="FF0000"' in [r for r in re.findall(r"<w:r[ >].*?</w:r>", 칸, re.S) if 글(r) == "공유기"][0]


def test_틀표_빈_글로_바꿔_글자가_다_없어진_줄은_지움(tmp_path, 견본):
    # 1차 개발 환경 표 「WiFiManager 2.0.17」을 지우자 글자 없는 글머리 줄이 남았다(2026-10-19 판 14쪽)
    # 칸의 하나뿐인 문단(1차의 빈 글자 「ㅈ」 칸)은 칸이 비지 않게 둔다
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 13|\nWiFiManager | 2.0.17 => \nㅈ => \n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    칸 = next(c for c in re.findall(r"<w:tc>.*?</w:tc>", x, re.S) if "Ollama 0.32.13" in 글(c))
    줄 = [글(p) for p in re.findall(r"<w:p[ >].*?</w:p>", 칸, re.S)]
    assert 줄 == ["HailoRT 4.23.0 / hailo_platform (Python API)", "PyQt6 6.11.0", "OpenCV 4.10 / NumPy 2.2.4",
                 "pySerial 3.5 / gpiozero 2.0.1", "Ollama 0.32.13", "sherpa-onnx 1.13.7"], 줄
    assert "ㅈ" not in 글(x) and "\x02" not in x
    assert all(re.search(r"<w:p[ >]", c) for c in re.findall(r"<w:tc>.*?</w:tc>", x, re.S))


def test_표_칸의_줄바꿈이_표시를_가르면_멈춤(tmp_path, 견본):
    # 「 / 」가 {지움:…} 안에 있으면 칸이 둘로 갈려 「{지움:」 글자가 그대로 찍혔다(2026-10-18 사용자 수정본에서 발견)
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|표 50,50|\n| 가 | 나 |\n| 버튼{지움: / 비상정지} | 그대로 |\n", "utf8")
    with pytest.raises(Exception, match="표시"):  # 조판은 원고.원고오류(경로가 달라 클래스가 다름)
        조판(tmp_path / "원고.md", 원본, 견본, tmp_path / "out.docx", tmp_path)


def test_틀표_바꾸기의_새_글_표시도_그_조각만(tmp_path, 견본):
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 13|\nWiFiManager | 2.0.17 => {지움:WiFiManager 2.0.17}\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    r = _조각들(x, "WiFiManager 2.0.17")
    assert r and 'w:color w:val="FF0000"' in r[0] and "<w:strike/>" in r[0]
    assert "{지움" not in 글(x) and "\x00" not in x
    assert 'w:color w:val="FF0000"' not in "".join(_조각들(x, "Ollama 0.32.13"))


def test_측정_조건은_한_줄에_하나씩_들여쓰고_뒤를_띄운다(tmp_path, 견본):
    """측정 조건 = 작은 글씨 머리 줄 + 조건마다 들여 쓴 한 줄 · 마지막 줄 뒤는 다음 문단과 띄움(사용자 2026-10-17)."""
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n### 소제목\n- 앞 글머리\n※ 측정 조건\n※ - 시연 모델\n※ - 작업자 1인\n- 다음 글머리\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    ps = re.findall(r"<w:p[ >].*?</w:p>", 문서(out), re.S)
    머리 = next(p for p in ps if 글(p).strip() == "측정 조건")
    항목 = [p for p in ps if 글(p).strip() in ("- 시연 모델", "- 작업자 1인")]
    assert len(항목) == 2 and all('w:sz w:val="16"' in p for p in 항목 + [머리])
    들여 = lambda p: int(re.search(r'<w:ind w:left="(\d+)"', p).group(1))
    뒤 = lambda p: int(re.search(r'w:after="(\d+)"', p).group(1))
    assert all(들여(p) > 들여(머리) for p in 항목)
    assert 뒤(머리) == 0 and 뒤(항목[0]) == 0 and 뒤(항목[1]) >= 160


def _행들(표):
    return re.findall(r"<w:tr[ >].*?</w:tr>", 표, re.S)


def _붙은_행(tr):
    ps = re.findall(r"<w:p[ >].*?</w:p>", tr, re.S)
    return bool(ps) and all("<w:keepNext/>" in p for p in ps)


def test_표_행은_쪽_사이에서_갈리지_않고_머리_행은_첫_몸_행과_붙는다(만든):
    """14쪽 개발 환경 표의 「디바이스」 칸이 두 쪽으로 갈림 · 표 머리만 쪽 끝에 남지 않게(사용자 2026-10-20 쪽 배치)."""
    x = 문서(만든)
    표들 = re.findall(r"<w:tbl>.*?</w:tbl>", x[x.index(">Ⅰ. 프로젝트 개요<"):], re.S)
    for 표 in 표들:
        행 = _행들(표)
        assert all("<w:cantSplit/>" in tr for tr in 행)
        assert _붙은_행(행[0]) and not _붙은_행(행[1])
        trpr = re.search(r"<w:trPr>.*?</w:trPr>", 행[0], re.S).group(0)
        assert trpr.index("<w:cantSplit/>") < trpr.index("<w:tblHeader/>")   # 규격 순서


def test_틀표_머리_N은_앞_N행을_쪽마다_반복하고_첫_몸_행과_붙인다(tmp_path, 견본):
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 13|\n머리 1\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    행 = _행들(re.findall(r"<w:tbl>.*?</w:tbl>", x[x.index(">Ⅰ. 장<"):], re.S)[0])
    assert "<w:tblHeader/>" in 행[0] and "<w:tblHeader/>" not in 행[1]
    assert _붙은_행(행[0]) and not _붙은_행(행[1])
    assert all("<w:cantSplit/>" in tr for tr in 행)


def test_틀표_한_쪽은_마지막_행만_빼고_다음_행과_붙인다(tmp_path, 견본):
    """수행일정 표 머리와 첫 행만 16쪽 끝에 걸림 → 표를 통째로 다음 쪽에(사용자 2026-10-20)."""
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|틀표 14|\n한 쪽\n칠 작업자 UI 개발 => 7,8\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    x = 문서(out)
    행 = _행들(re.findall(r"<w:tbl>.*?</w:tbl>", x[x.index(">Ⅰ. 장<"):], re.S)[0])
    assert all(_붙은_행(tr) for tr in 행[:-1]) and not _붙은_행(행[-1])


def test_소제목_번호가_두_자리면_내어쓰기를_넓혀_번호_뒤를_띄운다(tmp_path, 견본):
    """「10)생성형」 — 두 자리 번호가 내어쓰기 폭(340)을 넘어 번호 뒤 틈이 사라짐(2026-10-19 검토) · 글 시작 위치는 그대로."""
    소제목 = "".join(f"### 소제목{k}\n- 글\n" for k in range(1, 11))
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n" + 소제목, "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    ps = re.findall(r"<w:p[ >].*?</w:p>", 문서(out), re.S)
    단 = lambda t: next(p for p in ps if 글(p).strip() == t)
    ind = lambda p: re.search(r"<w:ind [^>]*/>", p).group(0)
    assert "w:hanging" not in ind(단("소제목9"))
    assert 'w:hanging="472"' in ind(단("소제목10")) and 'w:left="623"' in ind(단("소제목10"))


def test_제목은_두_줄이어도_한_쪽에_붙어_넘어간다(만든):
    """15쪽 끝에 「5. 기타 사항 […] 및 제작」 첫 줄만 남고 「노력]」이 16쪽으로 갈림(2026-10-20) — keepNext 는 마지막 줄만 다음과 붙인다."""
    x = 문서(만든)
    ps = re.findall(r"<w:p[ >].*?</w:p>", x[x.find("Ⅰ. 프로젝트 개요") - 3000:], re.S)
    def 단(t): return next(p for p in ps if 글(p).strip() == t)
    for t in ("Ⅰ. 프로젝트 개요", "1. 첫 절", "첫 소제목"):
        p = 단(t)
        assert "<w:keepNext/><w:keepLines/>" in p, t     # 규격 순서 keepNext → keepLines


결과양식 = Path(__file__).resolve().parents[2] / "결과보고서/2026_결과보고서_서식/[결과보고서 워드서식] 파일명은 팀번호 입력 후 제출 (예 26_HC000).docx"


def test_앞부분_양식을_주면_그_양식의_표지_요약본_쪽설정으로_바꾼다(tmp_path, 견본):
    """결과보고서 = 1차 서식 본문 + 결과보고서 양식의 표지 · 요약본 · 「(본문)」 머리(설계 D16 · D17)."""
    (tmp_path / "원고.md").write_text("@프로젝트명: 시험 작품명\n@요약.소개: 소개 줄\n# Ⅰ. 장\n## 1. 절\n- 본문 글머리\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path, 앞부분=결과양식)
    x = 문서(out); t = 글(x)
    assert "프로젝트 결과보고서" in t and "(본문) 프로젝트 결과보고서" in t
    assert t.index("(본문) 프로젝트 결과보고서") < t.index("본문 글머리")
    assert "개 발 보 고 서" not in t and "홈페이지에 입력한" not in t and "시험 작품명" in t and "소개 줄" in t
    assert 'w:val="aa"' not in x                          # 결과 양식 표 스타일 aa(Table Grid) → 1차 a5
    # 구역 둘 — 표지 · 요약본 = 양식 여백(위아래 851 · 1차 여백이면 요약본 마지막 행이 다음 쪽으로 넘어감) ·
    #          본문 = 1차 여백(양식 여백이면 개발보고서와 같은 내용이 달리 나뉘어 표 행이 혼자 밀림) — 2026-10-24
    assert 'w:top="1417"' in re.findall(r"<w:pgMar [^>]*/>", x)[-1]
    구역 = re.findall(r"<w:pPr>(?:(?!</w:pPr>).)*<w:sectPr\b.*?</w:sectPr>", x, re.S)
    assert len(구역) == 1 and 'w:top="851"' in 구역[0]
    assert x.index(구역[0]) < x.index("(본문) 프로젝트 결과보고서")
    # 채운 칸 글자 = 1차의 같은 칸 서식(맑은 고딕 · 검은 글자) — 양식 안내문의 파란 기울임을 물려받지 않음(D16)
    소개 = next(r for r in re.findall(r"<w:r>.*?</w:r>", x, re.S) if 글(r) == "소개 줄")
    assert "<w:i/>" not in 소개 and "0000FF" not in 소개 and "맑은 고딕" in 소개
    소개단락 = next(p for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S) if 글(p) == "소개 줄")
    assert "ResultForm" not in 소개단락                      # 채운 칸은 단락 서식도 1차 칸 것(양식 11pt 면 요약본이 한 쪽을 넘음)
    # 요약본 표는 새 쪽에서 — 양식은 쪽 나눔 없이 문단 높이로 쪽을 맞춰, 1차 서식과 섞이면 요약본이 표지 쪽으로 올라옴(본문 머리는 구역 나눔으로 새 쪽)
    표들 = re.findall(r"<w:tbl>.*?</w:tbl>", x, re.S)
    표 = next(t for t in 표들 if 글(t).strip() == "요약본")
    assert "<w:pageBreakBefore/>" in re.search(r"<w:p[ >].*?</w:p>", 표, re.S).group(0)
    # 앞부분 글자는 양식 기본(맑은 고딕 11pt) — 1차 기본은 바탕이라 양식의 「요약본」 · 칸 이름 · □ 항목이 명조로 바뀌었음(2026-10-24)
    st = 문서(out, "word/styles.xml")
    기본 = re.search(r'<w:style [^>]*w:styleId="ResultForm".*?</w:style>', st, re.S).group(0)
    assert 'w:eastAsia="맑은 고딕"' in 기본 and '<w:sz w:val="22"/>' in 기본
    요약본 = re.search(r"<w:p[ >].*?</w:p>", 표, re.S).group(0)
    assert '<w:pStyle w:val="ResultForm"/>' in 요약본
    앞 = x[:x.index("(본문) 프로젝트 결과보고서")]
    assert "Theme=" not in 앞 and "w:cstheme" not in 앞       # 테마 글꼴은 1차 테마(Cambria)로 풀리므로 이름을 박아 넣음
    글머리 = next(p for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S) if 글(p) == "본문 글머리")
    assert "ResultForm" not in 글머리                         # 원고로 쓴 본문은 1차 서식 그대로


def test_양식표는_앞부분_양식의_N번째_표를_넣고_옛_새로_글을_바꾼다(tmp_path, 견본):
    """비워 둘 양식 칸(업무분장 · 달성 성과)을 양식 표 그대로(사용자 2026-10-24 「개발보고서에 없는 내용은 쓰지 말아」)."""
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|양식표 27|\n# 지도교수가 없는 경우 공란으로 남김 => \n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path, 앞부분=결과양식)
    t = 글(문서(out))
    본문 = t[t.index("(본문) 프로젝트 결과보고서"):]
    assert "담당업무" in 본문 and "지도교수" in 본문 and "공란으로 남김" not in 본문
    x = 문서(out)
    칸 = next(p for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S) if 글(p).strip() == "담당업무")
    assert '<w:pStyle w:val="ResultForm"/>' in 칸            # 양식 표 글도 양식 기본(맑은 고딕) — 1차 기본(바탕)이면 명조로 보임


def test_앞부분_없이_양식표를_쓰면_멈춘다(tmp_path, 견본):
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 절\n|양식표 27|\n", "utf8")
    with pytest.raises(Exception, match="앞부분"):  # 조판은 원고.원고오류(경로가 달라 클래스가 다름)
        조판(tmp_path / "원고.md", 원본, 견본, tmp_path / "out.docx", tmp_path)


# ── 최종 리뷰(2026-10-24) 지적 — 결과보고서 앞부분 조판 ──
from 도구 import 조판 as 조판모듈


def _결과(tmp_path, 견본, 원고글, 앞=None):
    (tmp_path / "원고.md").write_text(원고글, "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path, 앞부분=앞 or 결과양식)
    return out


def test_양식기본_스타일에는_뒤_간격을_넣지_않는다(tmp_path, 견본):
    """단락 스타일의 뒤 간격(after=160)은 표 스타일의 after=0 을 이겨, 양식 칸마다 8pt 가 더 붙었다(리뷰 Important 1)."""
    out = _결과(tmp_path, 견본, "@요약.소개: 소개 줄\n# Ⅰ. 장\n## 1. 절\n- 글\n")
    기본 = re.search(r'<w:style [^>]*w:styleId="ResultForm".*?</w:style>', 문서(out, "word/styles.xml"), re.S).group(0)
    assert "<w:spacing" not in 기본 and "<w:wordWrap" in 기본


def test_같은_이름_칸은_1차의_같은_차례_칸_서식을_쓴다(tmp_path, 견본):
    """1차 「프로젝트명」은 표지(굵게)와 요약본(보통) 두 곳 — 요약본에 표지 서식이 붙었다(리뷰 Important 2)."""
    out = _결과(tmp_path, 견본, "@프로젝트명: 시험 작품명\n# Ⅰ. 장\n## 1. 절\n- 글\n")
    런 = [r for r in re.findall(r"<w:r>.*?</w:r>", 문서(out), re.S) if 글(r) == "시험 작품명"]
    assert len(런) == 2 and "<w:b/>" in 런[0] and "<w:b/>" not in 런[1]


def test_고른_체크_항목이_양식에_없으면_멈춘다(tmp_path, 견본):
    with pytest.raises(Exception, match="없는분야"):
        _결과(tmp_path, 견본, "@기술분야: 없는분야\n# Ⅰ. 장\n## 1. 절\n- 글\n")


def test_양식표_병합_묶음은_쪽_사이에서_갈리지_않는다(tmp_path, 견본):
    """달성 성과 표의 「프로그램 / 등록」 세로 병합이 두 쪽으로 갈렸다(리뷰 Minor) — 다음 행이 병합 이어짐이면 붙인다."""
    out = _결과(tmp_path, 견본, "# Ⅰ. 장\n## 1. 절\n|양식표 25|\n")
    x = 문서(out); 본문 = x[x.index("(본문) 프로젝트 결과보고서"):]
    행 = _행들(re.findall(r"<w:tbl>.*?</w:tbl>", 본문, re.S)[0])   # 「(본문)」 글은 머리 표 안 → 그 뒤 첫 표 = 양식표
    for a, b in zip(행, 행[1:]):
        if re.search(r'<w:vMerge/>|<w:vMerge w:val="continue"/>', b):
            assert _붙은_행(a)


def test_양식표_번호가_없으면_양식표라고_말한다(tmp_path, 견본):
    with pytest.raises(Exception, match="양식"):
        _결과(tmp_path, 견본, "# Ⅰ. 장\n## 1. 절\n|양식표 99|\n")


def test_쓰지_않는_양식_표의_스타일은_따지지_않는다(tmp_path, 견본):
    """양식 표 34개를 미리 다 바꾸면 쓰지 않는 표의 스타일 때문에 멈출 수 있다(리뷰 Minor)."""
    앞 = tmp_path / "양식.docx"
    with zipfile.ZipFile(결과양식) as z, zipfile.ZipFile(앞, "w") as w:
        for n in z.namelist():
            데 = z.read(n)
            if n == "word/document.xml":
                x = 데.decode()
                표들 = re.findall(r"<w:tbl>.*?</w:tbl>", x, re.S)
                x = x.replace(표들[29], 표들[29].replace("<w:tblPr>", '<w:tblPr><w:tblStyle w:val="없는스타일"/>', 1), 1)   # 30번째 = 안내 상자(쓰지 않음)
                데 = x.encode()
            w.writestr(n, 데)
    _결과(tmp_path, 견본, "# Ⅰ. 장\n## 1. 절\n- 글\n", 앞)


def test_자기닫힘_단락도_양식기본을_한_번만_붙인다():
    x = '<w:p w14:paraId="1A"/><w:p><w:r><w:t>가</w:t></w:r></w:p>'
    y = 조판모듈._양식기본_붙임(x)
    assert y.count("<w:p") - y.count("<w:pPr") - y.count("<w:pStyle") == y.count("</w:p>") == 2
    assert y.count('<w:pStyle w:val="ResultForm"/>') == 2


def test_스타일_이름표는_한_번에_바꾼다():
    """a→a0 · a0→a1 이면 차례로 바꿀 때 둘 다 a1 이 됐다(리뷰 Minor)."""
    앞 = '<w:style w:styleId="a"><w:name w:val="가"/></w:style><w:style w:styleId="a0"><w:name w:val="나"/></w:style>'
    틀 = '<w:style w:styleId="a0"><w:name w:val="가"/></w:style><w:style w:styleId="a1"><w:name w:val="나"/></w:style>'
    y = 조판모듈._스타일_맞춤('<w:pStyle w:val="a"/><w:pStyle w:val="a0"/>', 앞, 틀)
    assert y == '<w:pStyle w:val="a0"/><w:pStyle w:val="a1"/>'


def test_테마가_있으면_글꼴_이름을_테마_글꼴로_덮는다():
    """규격은 테마가 이름보다 우선 — 이름을 남기면 글꼴이 바뀐다(리뷰 Minor)."""
    y = 조판모듈._테마_풀기('<w:rFonts w:ascii="Arial" w:asciiTheme="minorHAnsi"/>', {"minorHAnsi": "맑은 고딕"})
    assert y == '<w:rFonts w:ascii="맑은 고딕"/>'


# ── 결과보고서 사용자 입력 칸(2026-10-26 · 업무분장 이름 · 달성 성과 · 증빙) ──
def test_틀표_칸_행열은_빈_칸에도_글을_넣는다(tmp_path, 견본):
    out = _결과(tmp_path, 견본, "# Ⅰ. 장\n## 1. 절\n|양식표 27|\n칸 2,2 => 홍길동\n칸 4,2 => 김철수\n")
    x = 문서(out); 표 = re.findall(r"<w:tbl>.*?</w:tbl>", x[x.index("(본문) 프로젝트 결과보고서"):], re.S)[0]
    행 = [[글(c).strip() for c in re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)] for tr in _행들(표)]
    assert 행[1][:3] == ["1", "홍길동", "멘토"] and 행[3][:3] == ["3", "김철수", "팀장"]


def test_틀표_칸_행열이_표_밖이면_멈춘다(tmp_path, 견본):
    with pytest.raises(Exception, match="칸 99,2 — 표 밖"):
        _결과(tmp_path, 견본, "# Ⅰ. 장\n## 1. 절\n|양식표 27|\n칸 99,2 => 홍길동\n")


def test_달성성과와_공모전명은_요약본과_본문_표에_표시한다(tmp_path, 견본):
    out = _결과(tmp_path, 견본, "@달성성과: 공모전\n@공모전명: 시험 대회\n# Ⅰ. 장\n## 1. 절\n|양식표 25|\n")
    t = 글(문서(out))
    assert t.count("■공모전") + t.count("■ 공모전") == 2          # 요약본 · Ⅱ-8 표
    assert "(시험 대회)" in t and "공모전명 기재" not in t
    assert "■ 앱등록" not in t and "■앱(APP)" not in t


def test_공모전명은_안내문의_폭_맞춤과_기울임을_빼고_세로줄_슬래시에서_줄을_바꾼다(tmp_path, 견본):
    """양식 「(공모전명 기재)」 글자는 2.3cm 폭 맞춤(fitText) · 84% 장평 · 기울임이라 긴 대회 이름이 납작하게 눌렸고,
    Word 가 한글을 글자 단위로 끊어 「캡스 / 톤」이 됐다(2026-10-27) — 「 / 」 = 같은 칸 새 단락 · 가운데 정렬."""
    out = _결과(tmp_path, 견본, "@달성성과: 공모전\n@공모전명: 2026년 캡스톤 / 프로젝트 작품 대회\n# Ⅰ. 장\n## 1. 절\n")
    x = 문서(out)
    i = x.index("2026년 캡스톤")
    tc = x[x.rfind("<w:tc>", 0, i):x.index("</w:tc>", i)]
    ps = [p for p in re.findall(r"<w:p[ >].*?</w:p>", tc, re.S) if 글(p).strip()]
    assert [글(p) for p in ps] == ["■ 공모전", "(2026년 캡스톤", "프로젝트 작품 대회)"]
    for p in ps[1:]:
        assert "<w:fitText" not in p and "<w:i/>" not in p and "<w:w " not in p
        assert '<w:jc w:val="center"/>' in p and "<w:ind " not in p
        assert '<w:sz w:val="18"/>' in p          # 9pt — 요약본 칸(2.3cm)에 두 줄로 들어가 쪽이 밀리지 않게


def test_기타명은_요약본_기타_괄호를_채우고_달성성과_기타는_두_곳에_표시한다(tmp_path, 견본):
    """캡스톤 대회는 공모전이 아니라 「기타」(사용자 2026-10-27) — 요약본 「□ 기타(      )」 괄호 안을 채운다."""
    out = _결과(tmp_path, 견본, "@달성성과: 기타\n@기타명: 시험 성과\n# Ⅰ. 장\n## 1. 절\n|양식표 25|\n")
    t = 글(문서(out))
    assert "기타(시험 성과)" in t and t.count("■ 기타") + t.count("■기타") == 2
    assert "■ 공모전" not in t and "■공모전" not in t


def test_새_쪽_다음_절은_새_쪽에서_시작하고_절_앞_빈_줄을_넣지_않는다(tmp_path, 견본):
    """결과보고서는 앞 표가 쪽 끝까지 차서 절 앞 빈 줄이 다음 쪽 맨 위에 걸려 제목이 한 줄 내려갔다(2026-10-28)
    — 빈 줄만 빼면 쪽이 당겨질 때 제목이 앞 표에 붙으므로, 그 절은 늘 새 쪽에서 시작한다."""
    (tmp_path / "원고.md").write_text("# Ⅰ. 장\n## 1. 첫 절\n- 가\n## 2. 둘째 절\n- 나\n새 쪽\n## 3. 셋째 절\n- 다\n", "utf8")
    out = tmp_path / "out.docx"
    조판(tmp_path / "원고.md", 원본, 견본, out, tmp_path)
    ps = re.findall(r"<w:p[ >].*?</w:p>", 문서(out), re.S)
    둘째 = next(k for k, p in enumerate(ps) if "둘째 절" in 글(p))
    셋째 = next(k for k, p in enumerate(ps) if "셋째 절" in 글(p))
    assert 글(ps[둘째 - 1]).strip() == "" and 글(ps[셋째 - 1]).strip() == "나"
    assert "<w:pageBreakBefore/>" in ps[셋째] and "<w:pageBreakBefore/>" not in ps[둘째]
    assert re.search(r"<w:keepLines/><w:pageBreakBefore/>", ps[셋째])        # 규격 순서(keepNext · keepLines 뒤)
