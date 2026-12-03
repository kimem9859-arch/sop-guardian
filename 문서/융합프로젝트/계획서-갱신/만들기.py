"""원고.md → 학교 양식(.hwpx)에 조판해 계획서 .hwpx 를 만든다.

실행:  <python-hwpx 6.5 가 깔린 파이썬> 만들기.py
       환경이 없으면: python3 -m venv <폴더> && <폴더>/bin/pip install python-hwpx==6.5.0 pillow
변경 표시: 만들기.py --표시 <기준 커밋> → 기준 판 원고와 다른 글자만 빨간색으로 칠해 「계획서_변경표시.hwpx」로 저장
       (고친 문장은 바뀐 어절만 · 새 문장은 전부 빨강 · 지운 글은 나타나지 않는다). 제출본은 옵션 없이 만든다.
🔴 결과 「계획서.hwpx」를 덮어쓴다 — 사용자가 한글에서 직접 고쳤으면 먼저 저장본을 「계획서_사용자수정_<월일-시분>.hwpx」로
   보관하고, 바뀐 곳을 원고·이 파일에 옮긴 뒤 돌린다(규칙 = ../.claude/rules/hwp편집.md 「계획서 조판」)
- 양식 = ../hwpx/(붙임2) … 계획서(양식).hwpx  (한글이 변환한 백지 양식 · 표지·Ⅰ·Ⅱ·Ⅲ 머리는 그대로 쓴다)
- 그림 = 개발보고서 최종본 docx 의 word/media 를 그대로 꺼내 쓴다(사본을 두지 않는다)
  · 새로 그린 그림은 ./그림/ 에 그리는 스크립트와 함께 둔다(같은 이름이 있으면 docx 보다 먼저 쓴다)
- 결과 = 같은 폴더 「계획서.hwpx」 → 한글에서 열어 확인 · PDF 로 저장
서식 기준: 양식의 원래 글자(표지·Ⅰ·Ⅱ·Ⅲ 머리·Ⅱ 표)는 그대로 · 새로 쓴 글 = 맑은 고딕
        1. 14pt · 가. 13pt · 1) 12pt · ① 11pt · 「-」 10pt(줄 간격 170%·아래 3pt) · 과제목표 10pt · 표 10pt · 그림 제목 8pt · 표·그림 가운데
"""
import difflib
import re
import subprocess
import sys
import warnings
import zipfile
from pathlib import Path

from copy import deepcopy

from hwpx import HwpxDocument
from lxml.etree import SubElement

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "hwpx" / "(붙임2) 2026학년도 (융합)프로젝트 실습 계획서(양식).hwpx"
DOCX = Path.home() / "project-docs/백업/한이음/01_개발보고서/원본·최종본/2026 한이음 드림업 개발보고서_최종.docx"
SOURCE = HERE / "원고.md"
OUT = HERE / "계획서.hwpx"
OUT_MARK = HERE / "계획서_변경표시.hwpx"
RED = "#FF0000"                   # 변경 표시 글자색
SKIP_MARK = {"", "^", "<", "·", "■"}   # 표의 병합·일정 기호는 비교하지 않는다

HP = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
BODY_W = 48190                    # A4 59528 − 좌우 여백 5669×2 (HWPUNIT)
BODY_MM = 170.0
FONT = "맑은 고딕"                  # 새로 쓴 글의 글꼴 — 바꾸려면 이 줄만
FORM_FONT = "휴먼명조"             # 양식 원래 글꼴(Ⅱ 표 값에 씀)
LANGS = ["HANGUL", "LATIN", "HANJA", "JAPANESE", "OTHER", "SYMBOL", "USER"]
HEAD_FILL = "#D6D6D6"             # 양식 Ⅱ 표 머리 칸 색
GANTT_FILL = "#FFFF00"            # 개발보고서 수행일정 색칠
DESC_COLS = {"역할", "설명", "상세 내용", "작업자가 하는 일", "누락·역순 시 결과", "감시 대상", "개입", "목표"}   # 문장 열 = 왼쪽, 나머지 = 가운데
# 과제목표 문단 서식 — 사용자가 한글에서 직접 고친 값(09-27 23:50 내어쓰기 · 09-28 00:24 위·아래 5pt)을 그대로 쓴다
GOAL_PARAPR = (
    '<hh:paraPr id="0" tabPrIDRef="0" condense="0" fontLineHeight="0" snapToGrid="0" suppressLineNumbers="0" checked="0" textDir="LTR">'
    '<hh:align horizontal="JUSTIFY" vertical="BASELINE"/><hh:heading type="NONE" idRef="0" level="0"/>'
    '<hh:breakSetting breakLatinWord="KEEP_WORD" breakNonLatinWord="KEEP_WORD" widowOrphan="0" keepWithNext="0" keepLines="0" pageBreakBefore="0" lineWrap="BREAK"/>'
    '<hh:autoSpacing eAsianEng="0" eAsianNum="0"/><hp:switch><hp:case hp:required-namespace="http://www.hancom.co.kr/hwpml/2016/HwpUnitChar">'
    '<hh:margin><hc:intent value="-1000" unit="HWPUNIT"/><hc:left value="0" unit="HWPUNIT"/><hc:right value="0" unit="HWPUNIT"/><hc:prev value="500" unit="HWPUNIT"/><hc:next value="500" unit="HWPUNIT"/></hh:margin>'
    '<hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/></hp:case><hp:default>'
    '<hh:margin><hc:intent value="-2000" unit="HWPUNIT"/><hc:left value="0" unit="HWPUNIT"/><hc:right value="0" unit="HWPUNIT"/><hc:prev value="1000" unit="HWPUNIT"/><hc:next value="1000" unit="HWPUNIT"/></hh:margin>'
    '<hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/></hp:default></hp:switch>'
    '<hh:border borderFillIDRef="2" offsetLeft="0" offsetRight="0" offsetTop="0" offsetBottom="0" connect="0" ignoreMargin="0"/></hh:paraPr>'
)
# 「❍ 세부내용」 문단 서식 — 사용자가 한글에서 위 간격 10pt 로 고친 값(09-28 00:24 저장본)
SUBHEAD_PARAPR = GOAL_PARAPR.replace('value="-1000"', 'value="-4951"').replace('value="-2000"', 'value="-9902"') \
    .replace('<hc:prev value="500" unit="HWPUNIT"/><hc:next value="500"', '<hc:prev value="1000" unit="HWPUNIT"/><hc:next value="0"') \
    .replace('<hc:prev value="1000" unit="HWPUNIT"/><hc:next value="1000"', '<hc:prev value="2000" unit="HWPUNIT"/><hc:next value="0"')
# 사용자가 한글에서 추가로 자른 사진(Word 자르기·회전 뒤에 적용) — 09-28 00:24 저장본
EXTRA_CROP = {"image23.jpeg": {"b": 0.1153}}
NS = {"hh": "http://www.hancom.co.kr/hwpml/2011/head", "hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
      "hc": "http://www.hancom.co.kr/hwpml/2011/core"}
MONTHS = ["2월", "3월", "4월", "5월", "6월", "7월", "8월", "9월", "10월", "11월", "12월"]


# ───────────────────────── 원고 읽기 ─────────────────────────
def parse(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    front, blocks, lines = {}, [], text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        i += 1
        if not ln.strip():
            continue
        if ln.startswith("@"):
            k, v = ln[1:].split(":", 1)
            front.setdefault(k.strip(), []).append(v.strip())
        elif ln.startswith("#"):
            level = len(ln) - len(ln.lstrip("#"))
            blocks.append((f"h{level}", ln[level:].strip()))
        elif ln.startswith("- "):
            blocks.append(("bullet", ln[2:].strip()))
        elif ln.startswith("※ "):
            blocks.append(("note", ln.strip()))
        elif ln.startswith("!그림"):
            m = re.match(r"!그림\s+(\S+)\s+(\d+)\s*\|\s*(.+)", ln)
            blocks.append(("fig", m.group(1), int(m.group(2)), m.group(3).strip()))
        elif ln.startswith("|표") or ln.startswith("|일정|"):
            kind = "gantt" if ln.startswith("|일정|") else "table"
            weights = [float(w) for w in re.findall(r"[\d.]+", ln)] if kind == "table" else None
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            blocks.append((kind, weights, rows))
        else:
            raise ValueError(f"원고 {i}줄 해석 불가: {ln}")
    return front, blocks


# ───────────────────────── 변경 표시 ─────────────────────────
KIND = {"h1": "제목", "h2": "제목", "h3": "제목", "h4": "제목", "bullet": "본문", "body": "본문", "note": "주석",
        "fig": "그림", "cap": "그림", "goal": "목표", "table": "칸", "gantt": "칸", "th": "칸", "td": "칸", "gh": "칸", "gd": "칸"}


def units(front, blocks):
    """원고의 글 단위(문단 하나 · 표 칸 한 줄)를 종류별로 모은다 — 변경 표시의 비교 대상."""
    out = [("목표", g) for g in front.get("목표", [])]
    for b in blocks:
        if b[0] in ("h1", "h2", "h3", "h4", "bullet", "note"):
            out.append((KIND[b[0]], b[1]))
        elif b[0] == "fig":
            out.append(("그림", b[3]))
        elif b[0] in ("table", "gantt"):
            for row in b[2]:
                for cell in row:
                    out.extend(("칸", x.strip()) for x in cell.split(" / "))
    return [(k, u) for k, u in out if u not in SKIP_MARK]


class Marker:
    """기준 판(git 커밋) 원고와 비교해 빨간색으로 칠할 구간을 돌려준다.
    같은 글이 기준 판에 있으면 검정 · 같은 종류(제목·본문·칸…)에 비슷한 글이 있으면 어절 단위로 바뀐 곳만 빨강 · 없으면 전부 빨강(추가).
    🔑 종류를 가르는 이유 = 새 소제목 「① 역할 분담」이 일정표 칸 「주제 선정, 역할 분담」과 맞춰져 「①」만 칠해졌다."""

    def __init__(self, rev):
        old = subprocess.run(["git", "show", f"{rev}:./{SOURCE.name}"], cwd=HERE,
                             capture_output=True, text=True, check=True).stdout
        self.base = {}
        for k, u in units(*parse(old)):
            self.base.setdefault(k, []).append(u)
        self.base_set = {u for us in self.base.values() for u in us}

    def segments(self, text, kind):
        if text in self.base_set or text.strip() in SKIP_MARK:
            return [(text, False)]
        near = difflib.get_close_matches(text, self.base.get(kind, []), n=1, cutoff=0.6)
        if not near:
            return [(text, True)]
        a, b = re.split(r"(\s+)", near[0]), re.split(r"(\s+)", text)
        out = []
        for op, _, _, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            s, red = "".join(b[j1:j2]), op != "equal"
            if not s:
                continue
            if out and out[-1][1] == red:
                out[-1] = (out[-1][0] + s, red)
            else:
                out.append((s, red))
        return out


# ───────────────────────── 조판 ─────────────────────────
class Builder:
    def __init__(self, marker=None):
        self.d = HwpxDocument.open(str(TEMPLATE))
        self.s = self.d.sections[0]
        self.media = zipfile.ZipFile(DOCX)
        self.rot = self.rotations()
        self.d.styles.ensure_font(FONT, lang=LANGS)
        run = lambda size, bold=False, font=FONT, color=None: self.d.styles.ensure_run(font=font, size=size, bold=bold, color=color)
        spec = {
            "h1": (14, True), "h2": (13, True), "h3": (12, True), "h4": (11, True),
            "body": (10,), "goal": (10,), "goal_mark": (10, False, FORM_FONT), "cap": (8,), "note": (8,), "th": (10, True), "td": (10,),
            "gh": (9, True), "gd": (9,), "ftd": (9,),
        }
        self.ch = {k: run(*v) for k, v in spec.items()}
        self.marker = marker
        self.red = {k: run(*v, color=RED) for k, v in spec.items()} if marker else {}
        self.size_of = {"th": 10, "td": 10, "gh": 9, "gd": 9, "ftd": 9}
        self.first_h1 = True
        self._pp_cache = {}

    # 문단 하나 붙이고 서식 적용
    def para(self, text, ch, **fmt):
        p = self.d.add_paragraph(text, section=self.s, char_pr_id_ref=self.ch[ch], inherit_style=False)
        idx = len(self.s.paragraphs) - 1
        if fmt:
            self.d.set_paragraph_format(paragraph_index=idx, **fmt)
        self.colorize(self.s.paragraphs[idx].element, ch)
        return p

    # 변경 표시 — 글자 run 하나를 기준 판과 비교해 바뀐 구간만 빨간 글자 run 으로 나눈다(「- 」 머리는 검정)
    def colorize(self, p_el, ch):
        runs = list(p_el.iter(f"{HP}run"))
        if self.marker and len(runs) == 1:
            self.colorize_run(runs[0], ch)

    def colorize_run(self, run, ch):
        if not self.marker or len(run) != 1 or run[0].tag != f"{HP}t" or not run[0].text:
            return
        m = re.match(r"(\s*(?:- )?)(.*)", run[0].text, flags=re.S)
        segs = [(m.group(1), False)] + self.marker.segments(m.group(2), KIND.get(ch, "칸"))
        if not any(red for s, red in segs if s):
            return
        for s, red in segs:
            if s:
                new = deepcopy(run)
                new[0].text = s
                new.set("charPrIDRef", self.red[ch] if red else self.ch[ch])
                run.addprevious(new)
        p = run.getparent()
        p.remove(run)
        for seg in list(p.iter(f"{HP}linesegarray")):
            seg.getparent().remove(seg)

    # 칸 안 문단에 쓸 paraPr id — 임시 문단에 서식을 입혀 id 를 얻고 지운다
    def cell_pp(self, align):
        if align not in self._pp_cache:
            self.d.add_paragraph("", section=self.s, inherit_style=False)
            idx = len(self.s.paragraphs) - 1
            if align == "HANG":          # 표 안 「- 」 줄: 둘째 줄을 「- 」 뒤에 맞춘다(10pt 기준 폭 2.25mm)
                self.d.set_paragraph_format(paragraph_index=idx, alignment="LEFT", line_spacing_percent=130,
                                            indent_left_mm=2.25, first_line_indent_mm=-2.25)
            else:
                self.d.set_paragraph_format(paragraph_index=idx, alignment=align, line_spacing_percent=130)
            self._pp_cache[align] = self.s.paragraphs[idx].element.get("paraPrIDRef")
            self.d.remove_paragraph(idx, section=self.s)
        return self._pp_cache[align]

    # 보고서(Word)가 사진에 건 자르기(srcRect)·회전값 — 사진 파일 자체에는 반영돼 있지 않다
    def rotations(self):
        x = self.media.read("word/document.xml").decode()
        rels = dict(re.findall(r'Id="([^"]+)"[^>]*Target="media/([^"]+)"', self.media.read("word/_rels/document.xml.rels").decode()))
        look = {}
        for d in re.findall(r"<w:drawing>.*?</w:drawing>", x, re.S):
            rid = re.search(r'r:embed="([^"]+)"', d)
            if not rid or rels[rid.group(1)] in look:
                continue
            src = re.search(r"<a:srcRect([^/]*)/>", d)
            crop = {k: int(v) / 100000 for k, v in re.findall(r'(\w)="(-?\d+)"', src.group(1))} if src else {}
            r = re.search(r'<a:xfrm[^>]*rot="(-?\d+)"', d)
            look[rels[rid.group(1)]] = (crop, int(r.group(1)) / 60000 if r else 0)
        return look

    # Word 와 같은 순서(자르기 → 회전)로 가공한 그림 바이트 · 형식 · 가로/세로 비
    def image(self, name):
        from io import BytesIO
        from PIL import Image
        local = HERE / "그림" / name        # 새로 그린 그림(그리는 스크립트와 같은 폴더)이 먼저
        data = local.read_bytes() if local.exists() else self.media.read(f"word/media/{name}")
        fmt = name.rsplit(".", 1)[1].lower().replace("jpeg", "jpg")
        im = Image.open(BytesIO(data))
        crop, rot = self.rot.get(name, ({}, 0))
        if crop or rot % 360:
            w, h = im.size
            box = (round(w * crop.get("l", 0)), round(h * crop.get("t", 0)),
                   round(w * (1 - crop.get("r", 0))), round(h * (1 - crop.get("b", 0))))
            im = im.crop(box)
            if rot % 360:
                im = im.rotate(-rot, expand=True)
        extra = EXTRA_CROP.get(name)
        if extra:
            w, h = im.size
            im = im.crop((0, 0, w, round(h * (1 - extra.get("b", 0)))))
        if crop or rot % 360 or extra:
            buf = BytesIO()
            if fmt == "png":
                im.save(buf, "PNG")
            else:
                im.convert("RGB").save(buf, "JPEG", quality=92)
                fmt = "jpg"
            data = buf.getvalue()
        return data, fmt, im.size[0] / im.size[1]

    # ── 앞부분(표지·Ⅰ·Ⅱ) ──
    def front(self, f):
        ps = self.s.paragraphs
        for p in ps:
            for t in p.element.iter(f"{HP}t"):
                if t.text == "OOOOO과":
                    t.text = f["학과"][0]
                elif t.text == "2026. 0.":
                    t.text = f["날짜"][0]
        # 과제목표: 첫 ❍ 줄 뒤에 13pt 한 문장을 새 글자 서식으로 붙이고, 둘째 ❍ 줄은 지운다
        goals = [p for p in ps if p.text.strip() == "❍"]
        last_run = list(goals[0].element.iter(f"{HP}run"))[-1]
        last_run.set("charPrIDRef", self.ch["goal_mark"])   # ❍ 도 글자와 같은 크기 → 첫 줄만 넓어지지 않게
        goals[0].element.set("paraPrIDRef", self.add_para_pr(GOAL_PARAPR))
        new_run = deepcopy(last_run)
        for child in list(new_run):
            new_run.remove(child)
        new_run.set("charPrIDRef", self.ch["goal"])
        SubElement(new_run, f"{HP}t").text = f["목표"][0]
        last_run.addnext(new_run)
        self.colorize_run(new_run, "goal")
        for extra in goals[1:]:
            self.d.remove_paragraph(extra, section=self.s)
        sub = next(p for p in self.s.paragraphs if p.text.strip() == "❍ 세부내용")
        sub.element.set("paraPrIDRef", self.add_para_pr(SUBHEAD_PARAPR))
        ps = self.s.paragraphs
        # 글자를 바꾼 문단은 옛 줄바꿈 캐시(linesegarray)를 지워 한글이 다시 계산하게 한다
        for p in ps:
            if any(x in p.text for x in [f["학과"][0], f["날짜"][0], f["목표"][0][:20]]):
                for seg in list(p.element.iter(f"{HP}linesegarray")):
                    seg.getparent().remove(seg)
        vals = [v.strip() for v in f["개발과제"][0].split("|")]
        table = next(t for t in self.d.tables.all if "교과명" in "".join(x.text or "" for x in t.element.iter(f"{HP}t")))
        for c, v in enumerate(vals):
            table.set_cell_text(1, c, v)
            self.style_cell(table, 1, c, "ftd", "CENTER")
        # 양식 안내 줄(「- 목적, 제작기간 …」)과 뒤 빈 줄을 지운다
        for idx in range(len(ps) - 1, -1, -1):
            if "목적, 제작기간" in ps[idx].text or (idx == len(ps) - 1 and not ps[idx].text.strip()):
                self.d.remove_paragraph(idx, section=self.s)

    # 문단 서식(paraPr) XML 을 header 에 새 id 로 추가하고 그 id 를 돌려준다
    def add_para_pr(self, xml):
        from lxml import etree
        header = self.d.oxml.headers[0]
        props = header.element.find(".//{%s}paraProperties" % NS["hh"])
        wrap = etree.fromstring('<w %s>%s</w>' % (" ".join(f'xmlns:{k}="{v}"' for k, v in NS.items()), xml))
        el = wrap[0]
        new_id = str(max(int(x.get("id")) for x in props) + 1)
        el.set("id", new_id)
        props.append(el)
        props.set("itemCnt", str(len(props)))
        header.mark_dirty()
        return new_id

    def style_cell(self, table, r, c, ch, align):
        cell = table.cell(r, c)
        for p in cell.element.iter(f"{HP}p"):
            text = "".join(x.text or "" for x in p.iter(f"{HP}t"))
            p.set("paraPrIDRef", self.cell_pp("HANG" if align == "LEFT" and text.startswith("- ") else align))
            for run in p.iter(f"{HP}run"):
                run.set("charPrIDRef", self.ch[ch])

    def cell_lines(self, table, r, c, lines, ch, align):
        table.set_cell_text(r, c, lines[0])
        cell = table.cell(r, c)
        for extra in lines[1:]:
            cell.add_paragraph(extra, para_pr_id_ref=self.cell_pp(align), char_pr_id_ref=self.ch[ch])
        self.style_cell(table, r, c, ch, align)
        for p in list(cell.element.iter(f"{HP}p")):
            self.colorize(p, ch)

    # ── 본문 블록 ──
    def h1(self, text):
        fmt = dict(spacing_before_pt=0 if self.first_h1 else 0, spacing_after_pt=6, keep_with_next=True, line_spacing_percent=160)
        if not self.first_h1:
            fmt["page_break_before"] = True
        else:
            fmt["spacing_before_pt"] = 10
        self.first_h1 = False
        self.para(" " + text, "h1", **fmt)

    def h2(self, text):
        self.para(text, "h2", indent_left_mm=3, spacing_before_pt=8, spacing_after_pt=3, keep_with_next=True, line_spacing_percent=160)

    def h3(self, text):
        self.para(text, "h3", indent_left_mm=6, spacing_before_pt=5, spacing_after_pt=2, keep_with_next=True, line_spacing_percent=160)

    def h4(self, text):
        self.para(text, "h4", indent_left_mm=8, spacing_before_pt=4, spacing_after_pt=1, keep_with_next=True, line_spacing_percent=160)

    def bullet(self, text):
        self.para("- " + text, "body", indent_left_mm=11.5, first_line_indent_mm=-2.3, spacing_after_pt=3, line_spacing_percent=170)

    def note(self, text):          # 출처·조사 범위 같은 작은 글씨 줄
        self.para(text, "note", indent_left_mm=6, spacing_after_pt=1, line_spacing_percent=130)

    def fig(self, name, pct, caption):
        data, fmt, ratio = self.image(name)
        w = round(BODY_MM * pct / 100, 1)
        self.d.add_picture(data, fmt, section=self.s, width_mm=w, height_mm=round(w / ratio, 1), align="CENTER")
        idx = len(self.s.paragraphs) - 1
        self.d.set_paragraph_format(paragraph_index=idx, alignment="CENTER", spacing_before_pt=6, keep_with_next=True)
        self.para(caption, "cap", alignment="CENTER", spacing_before_pt=3, spacing_after_pt=10)

    def photo_mm(self, ratio, max_w, max_h):
        w = min(max_w, max_h * ratio)
        return round(w, 1), round(w / ratio, 1)

    # 칸 색칠 — 표 기본 테두리(실선)를 바탕으로 새 서식을 만든다(라이브러리 기본값은 테두리가 사라진다)
    def fill(self, t, r, c, color):
        # 라이브러리는 같은 색 서식을 재사용해 양식의 테두리 없는 회색 서식(10번)을 고르므로,
        # 색을 칠한 뒤 네 변을 실선으로 다시 지정한다(채우기는 보존)
        t.set_cell_shading(r, c, color)
        t.set_cell_borders(r, c, color="#000000", line_type="SOLID")

    def put_photos(self, table, r, c, names, width_mm):
        cell = table.cell(r, c)
        sub = cell.element.find(f"{HP}subList")
        for p in list(sub.findall(f"{HP}p")):
            sub.remove(p)
        for name in names:
            data, fmt, ratio = self.image(name)
            w, h = self.photo_mm(ratio, width_mm, 38)
            self.d.add_picture(data, fmt, section=self.s, width_mm=w, height_mm=h, align="CENTER")
            pel = self.s.paragraphs[-1].element
            pel.getparent().remove(pel)
            pel.set("paraPrIDRef", self.cell_pp("CENTER"))
            sub.append(pel)
        table.mark_dirty()

    def table(self, weights, rows):
        head, body = rows[0], rows[1:]
        n_r, n_c = len(rows), len(head)
        t = self.d.add_table(n_r, n_c, section=self.s, width=BODY_W)
        t.set_column_widths(weights)
        idx = len(self.s.paragraphs) - 1
        self.d.set_paragraph_format(paragraph_index=idx, alignment="CENTER", spacing_before_pt=4, spacing_after_pt=10)
        for c, h in enumerate(head):
            self.cell_lines(t, 0, c, [h], "th", "CENTER")
            self.fill(t, 0, c, HEAD_FILL)
        photos = []
        dash_cols = {c for c in range(n_c) if any(" / " in row[c] for row in body)}
        for r, row in enumerate(body, start=1):
            for c, val in enumerate(row):
                if val in ("^", "<"):
                    continue
                m = re.fullmatch(r"\{사진:(.+)\}", val)
                if m:
                    photos.append((r, c, m.group(1).split(",")))
                    continue
                lines = [x.strip() for x in val.split(" / ")]
                if c in dash_cols:
                    lines = ["- " + x for x in lines]
                align = "LEFT" if head[c] in DESC_COLS else "CENTER"
                self.cell_lines(t, r, c, lines, "td", align)
        self.merge_down(t, body, start=1)
        for r, row in enumerate(body, start=1):     # 「<」 = 왼쪽 칸과 가로로 합친다(사진을 뺀 칸 등)
            for c, val in enumerate(row):
                if val == "<":
                    t.merge_cells(r, c - 1, r, c)
        col_mm = BODY_MM * weights[-1] / sum(weights)
        for r, c, names in photos:
            self.put_photos(t, r, c, names, min(35.0, round(col_mm - 3.6, 1)))
        self.finish_table(t)

    # 칸 내용(글자 수·사진 높이)으로 필요한 높이를 어림한다 — 한글·rhwp 가 같은 모양이 되게
    def need_height(self, tc, pad_lr=425, pad_tb=170):
        width_mm = int(tc.find(f"{HP}cellSz").get("width")) / 283.46 - 2 * pad_lr / 283.46
        size_of = {v: k for d in (self.ch, self.red) for k, v in d.items()}
        sizes = self.size_of
        total = 0
        for p in tc.find(f"{HP}subList").findall(f"{HP}p"):
            pic = p.find(f".//{HP}pic")
            if pic is not None:
                total += int(pic.find(f"{HP}sz").get("height")) + 300
                continue
            text = "".join(x.text or "" for x in p.iter(f"{HP}t"))
            run = p.find(f"{HP}run")
            pt = sizes.get(size_of.get(run.get("charPrIDRef") if run is not None else ""), 10)
            em = pt * 0.3528
            units = sum(0.95 if ord(ch) > 0x2E80 else 0.55 for ch in text) or 1   # 맑은 고딕 한글 폭 ≈ 0.95em
            lines = max(1, -(-int(units * em * 1.02) // max(1, int(width_mm))))
            total += lines * pt * 0.3528 * 1.3 * 283.46
        return int(total + 2 * pad_tb + 60)

    def finish_table(self, t, head_rows=1, pad_lr=425):
        el = t.element
        el.set("repeatHeader", "1")
        el.set("pageBreak", "CELL")
        t.set_treat_as_char(False)
        pos = el.find(f"{HP}pos")
        if pos is not None:
            pos.set("horzAlign", "CENTER")
        n_rows = int(el.get("rowCnt"))
        cells = []
        for tc in el.iter(f"{HP}tc"):
            r = int(tc.find(f"{HP}cellAddr").get("rowAddr"))
            span = int(tc.find(f"{HP}cellSpan").get("rowSpan"))
            if r < head_rows:
                tc.set("header", "1")
            cells.append((r, span, tc, self.need_height(tc, pad_lr=pad_lr)))
        rows = [0] * n_rows
        for r, span, tc, h in cells:          # 한 행짜리 칸이 행 높이를 정한다
            if span == 1:
                rows[r] = max(rows[r], h)
        for r, span, tc, h in cells:          # 여러 행을 합친 칸은 모자라면 마지막 행에 보탠다
            if span > 1:
                have = sum(rows[r:r + span])
                if have < h:
                    rows[r + span - 1] += h - have
        for r, span, tc, h in cells:
            tc.find(f"{HP}cellSz").set("height", str(sum(rows[r:r + span])))
        el.find(f"{HP}sz").set("height", str(sum(rows)))
        om = el.find(f"{HP}outMargin")      # 표는 글자 취급이 아니라 문단 간격이 안 먹는다 → 바깥 여백으로
        if om is not None:
            om.set("top", "283"); om.set("bottom", "1134")
        m = el.find(f"{HP}inMargin")
        if m is not None:
            m.set("left", str(pad_lr)); m.set("right", str(pad_lr)); m.set("top", "170"); m.set("bottom", "170")
        t.mark_dirty()

    def merge_down(self, t, body, start, cols=None):
        n_c = len(body[0])
        for c in range(n_c) if cols is None else cols:
            r = 0
            while r < len(body):
                end = r
                while end + 1 < len(body) and body[end + 1][c] == "^":
                    end += 1
                if end > r:
                    t.merge_cells(start + r, c, start + end, c)
                r = end + 1

    def gantt(self, _weights, rows):
        n_c = 2 + len(MONTHS)
        t = self.d.add_table(len(rows) + 2, n_c, section=self.s, width=BODY_W)
        t.set_column_widths([8, 30] + [5.6] * len(MONTHS))
        idx = len(self.s.paragraphs) - 1
        self.d.set_paragraph_format(paragraph_index=idx, alignment="CENTER", spacing_before_pt=4, spacing_after_pt=10)
        self.cell_lines(t, 0, 0, ["구분"], "gh", "CENTER")
        self.cell_lines(t, 0, 1, ["추진내용"], "gh", "CENTER")
        self.cell_lines(t, 0, 2, ["프로젝트 기간"], "gh", "CENTER")
        for k, mon in enumerate(MONTHS):
            self.cell_lines(t, 1, 2 + k, [mon], "gh", "CENTER")
        for r in range(2):
            for c in range(n_c):
                self.fill(t, r, c, HEAD_FILL)
        for r, row in enumerate(rows, start=2):
            if row[0] != "^":
                self.cell_lines(t, r, 0, [row[0]], "gh", "CENTER")
                self.fill(t, r, 0, HEAD_FILL)
            self.cell_lines(t, r, 1, [row[1]], "gd", "LEFT")
            for k, mark in enumerate(row[2:]):
                if mark == "■":
                    self.fill(t, r, 2 + k, GANTT_FILL)
        self.merge_down(t, rows, start=2, cols=[0])
        t.merge_cells(0, 2, 0, n_c - 1)
        t.merge_cells(0, 0, 1, 0)
        t.merge_cells(0, 1, 1, 1)
        self.finish_table(t, head_rows=2, pad_lr=142)   # 일정표: 좁은 달 칸에 「10월」이 한 줄로 들어가게 좌우 여백 0.5mm

    def build(self):
        front, blocks = parse(SOURCE.read_text(encoding="utf-8"))
        self.front(front)
        for b in blocks:
            getattr(self, b[0])(*b[1:])
        out = OUT_MARK if self.marker else OUT
        self.d.save_to_path(str(out))
        print(f"저장: {out.name} · 블록 {len(blocks)}개")


if __name__ == "__main__":
    rev = sys.argv[sys.argv.index("--표시") + 1] if "--표시" in sys.argv else None
    Builder(Marker(rev) if rev else None).build()
