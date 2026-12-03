"""라벨링 규칙 Word 생성기 — 실행 후 soffice 로 PDF 변환.

사용:
    ~/env/docvenv/bin/python make_guide.py <예시사진 폴더> <출력 docx>
    soffice --headless --convert-to pdf <출력 docx>

내용 정본 = Rpi5/Demo/docs/labeling_guide.md — 문구를 바꾸면 두 곳을 함께 고친다.
예시사진 = Rpi5/Demo/docs/labeling_guide_img/
"""
import sys
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

IMG = sys.argv[1].rstrip('/') + '/'
OUT = sys.argv[2]
FONT = 'NanumGothic'

d = Document()
sec = d.sections[0]
sec.page_height = Cm(29.7); sec.page_width = Cm(21.0)
sec.left_margin = sec.right_margin = Cm(1.5)
sec.top_margin = Cm(1.3); sec.bottom_margin = Cm(1.3)


def setfont(run, size=10.5, bold=False, color=None):
    run.font.name = FONT; run.font.size = Pt(size); run.font.bold = bold
    rpr = run._element.get_or_add_rPr(); rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts'); rpr.append(rf)
    for a in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rf.set(qn(a), FONT)
    if color:
        run.font.color.rgb = RGBColor(*color)


st = d.styles['Normal']; st.font.name = FONT; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)


def para(text='', size=10.5, bold=False, color=None, align=None, space_after=4, parts=None, keep=False):
    p = d.add_paragraph(); pf = p.paragraph_format
    pf.space_after = Pt(space_after); pf.space_before = Pt(0); pf.keep_with_next = keep
    if align is not None:
        p.alignment = align
    for t, b in (parts or [(text, bold)]):
        setfont(p.add_run(t), size, b, color)
    return p


def heading(text, newpage=False):
    p = para(text, 14, True, (0x1F, 0x4E, 0x79), space_after=3, keep=True)
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.page_break_before = newpage


def noborder(t):
    tblPr = t._element.tblPr; b = OxmlElement('w:tblBorders')
    for e in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        x = OxmlElement('w:' + e); x.set(qn('w:val'), 'nil'); b.append(x)
    tblPr.append(b)


def images_row(names, width):
    t = d.add_table(rows=1, cols=len(names)); t.alignment = WD_TABLE_ALIGNMENT.CENTER; noborder(t)
    for j, n in enumerate(names):
        p = t.cell(0, j).paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(IMG + n, width=Cm(width))
    d.add_paragraph().paragraph_format.space_after = Pt(4)


def shade(cell, hexcolor):
    tcPr = cell._element.get_or_add_tcPr(); sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hexcolor); tcPr.append(sh)


def table(rows):
    t = d.add_table(rows=len(rows), cols=len(rows[0])); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j); c.text = ''; p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(1)
            setfont(p.add_run(v), 10, i == 0 or j == 0)
            if i == 0:
                shade(c, 'D9E2F3')
    d.add_paragraph().paragraph_format.space_after = Pt(2)


GRAY = (0x40, 0x40, 0x40)
para('라벨링 규칙 — 버튼 · 공구', 20, True, (0x1F, 0x4E, 0x79), space_after=2)
para('Roboflow 에서 사각형 박스(Bounding Box)만 사용합니다.  폴리곤 · 기울어진 박스는 쓰지 않습니다.', 10, False, (0x59, 0x59, 0x59), space_after=2)
para('', parts=[('사진 보는 법 — ', True), ('초록 테두리 = 정답,  빨간 테두리 + X = 틀림,  주황 테두리 = 그리지 않는 게 정답', False)], space_after=6)

heading('1. 그릴 것 — 8종류')
table([['버튼', '생김새', '자리'], ['B1', '노랑', '왼쪽 아래'], ['B2', '흰색', '왼쪽 위'], ['B3', '핑크', '오른쪽 위'],
       ['B4', '검정 + 파란 동그라미 스티커', '오른쪽 아래'], ['EMO', '빨간 비상정지 · 흰 테두리 무늬', '맨 아래 가운데']])
images_row(['01_buttons.jpg'], 9.5)
table([['공구', '이름'], ['driver', '드라이버'], ['wrench', '렌치 (스패너)'], ['pliers', '플라이어 (펜치)']])
images_row(['05_driver.jpg', '05_wrench.jpg', '05_pliers.jpg'], 5.8)
para('', parts=[('이 8가지 말고는 그리지 않습니다 ', True), ('(다른 공구 · 손 · 장갑 포함).', False)])

heading('2. 규칙 5개', newpage=True)
para('① 반듯한 사각형으로, 물체에 딱 맞게.  물체 하나에 박스 하나.', 11.5, True, space_after=6)
for t, pair, sub in [
    ('② 버튼이 손가락에 조금 가려져도 → 버튼 동그라미 전체를 그립니다.', ('02_ok.jpg', '02_ng.jpg'), ''),
    ('③ 거의 안 보이거나(⅓ 이하) 무엇인지 확신이 없으면 → 그리지 않습니다.', ('03_ok.jpg', '03_ng.jpg'),
     '추측해서 그리지 않습니다.  흔들림 잔상으로 물체가 두 개로 겹쳐 보이거나 번져서 알아볼 수 없을 때도 그리지 않습니다.'),
    ('④ 공구를 쥐어 두 조각으로 보여도 → 박스 하나로 두 조각을 모두 감쌉니다.', ('04_ok.jpg', '04_ng.jpg'), '가려진 끝은 늘려 그리지 않습니다.'),
]:
    para(t, 11.5, True, space_after=1, keep=True)
    if sub:
        para(sub, 10, False, GRAY, space_after=2, keep=True)
    images_row(list(pair), 8.6)
para('⑤ 손 · 장갑 자체에는 박스를 치지 않습니다.', 11.5, True, space_after=1, keep=True)
para('손에 가려진 버튼 · 공구는 ②~④ 대로 그립니다.', 10, False, GRAY, space_after=2, keep=True)
images_row(['06_glove.jpg'], 9.0)

heading('3. 헷갈리는 것 두 가지')
para('', parts=[('색이 달라 보일 때 — ', True), ('빛 반사로 노랑이 하얗게 보여도, 그 자리의 버튼 이름을 씁니다.', False)])
para('', parts=[('B3(핑크) ↔ EMO(빨강) — ', True), ('다른 버튼과의 자리로 구분합니다(EMO = 맨 아래 가운데). 버튼 하나만 크게 보이면 흰 테두리 무늬가 있으면 EMO.  그래도 모르면 앞뒤 사진을 봅니다.', False)])

heading('4. 사진 처리')
table([['사진', '처리'], ['그릴 물체가 있다', '규칙대로 그립니다'],
       ['물체가 하나도 없다 (배경 · 손만)', '박스 0개로 그대로 둡니다 — 태그 없음'],
       ['확신 못 하는 물체만 보인다 (잔상 · 번짐으로 알아볼 수 없는 경우 포함)', '박스 없이 태그 exclude + 코멘트에 이유 한 줄']])
para('모르면 그리지 않습니다.  틀린 박스는 없는 박스보다 해롭습니다.', 12, True, (0xC0, 0x00, 0x00), WD_ALIGN_PARAGRAPH.CENTER, 6)
para('※ 예시 사진은 이전 가로 촬영본입니다(실제 작업은 세로 화면, 규칙은 같습니다). 장갑 사진은 이전 모조 콘솔(EMO 가 가운데)입니다.', 8.5, False, (0x70, 0x70, 0x70))
d.save(OUT)
print('docx ok:', OUT)
