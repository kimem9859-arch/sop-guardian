"""원고(md) → 1차 개발보고서 서식의 docx(D6 · D16).

사용: .venv/bin/python 도구/조판.py <원고.md> <틀.docx> <견본.json> <출력.docx> --그림폴더 <폴더> [--앞부분 <결과보고서 양식.docx>]
- 틀 = 1차 최종 docx 사본. 「본문」 머리 표 뒤를 비우고 원고로 채운다. 표지 · 요약본은 @값으로 칸 글만 바꾼다.
- 문서 정보(작성자 · 마지막 수정자 · 제목 · 회사)는 비운다(블라인드). 안 쓰는 1차 그림은 뺀다.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from 원고 import 블록, 원고오류, 읽기  # noqa: E402

EMU_TWIP = 635
IMG = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
체크 = {
    "주제영역": ["생활", "업무", "공공/교통", "금융/핀테크", "의료", "교육", "유통/쇼핑", "엔터테인먼트"],
    "기술분야": ["소프트웨어", "인공지능", "스마트 디바이스", "방송, 콘텐츠", "디지털융합", "차세대통신", "사이버보안"],
    "성과목표": ["논문게재 및 포스터 발표", "앱등록", "프로그램등록", "특허", "기술이전", "실용화", "공모전", "기타"],
}
체크["달성성과"] = 체크["성과목표"]       # 결과보고서 양식은 같은 칸 이름이 「달성성과」(2026-10-26)
요약칸 = {"요약.소개": "프로젝트소개", "요약.배경": "개발배경및필요성", "요약.특장점": "프로젝트특·장점",
        "요약.기능": "주요기능", "요약.기대효과": "기대효과및활용분야"}


def 글(x: str) -> str:
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x))


def _위첨자(rpr: str) -> str:
    """글자 서식에 위첨자를 더한다 — 규격 순서상 w:lang 보다 앞."""
    if not rpr:
        return '<w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
    at = rpr.find("<w:lang") if "<w:lang" in rpr else rpr.rfind("</w:rPr>")
    return rpr[:at] + '<w:vertAlign w:val="superscript"/>' + rpr[at:]


# 글자 서식 자식의 규격 순서(CT_RPr) — 빨강 · 지움 표시를 끼울 때 이 순서를 지킨다
_rPr순서 = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline", "shadow",
          "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing", "w", "kern",
          "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs",
          "em", "lang", "eastAsianLayout", "specVanish", "oMath"]
표시 = re.compile(r"\{(빨강|지움):([^{}]*)\}")   # 전체 검토 변경 표시(사용자 2026-10-17) — 확인 뒤 원고에서 걷어 냄


def _표시(rpr: str, 지움: bool) -> str:
    """글자 서식을 빨간 글자로(지움이면 빨간 취소선까지)."""
    속 = [e for e in re.findall(r"<w:\w+\b[^>]*/>", rpr) if not re.match(r"<w:(color|strike)\b", e)]
    속 += ['<w:color w:val="FF0000"/>'] + (["<w:strike/>"] if 지움 else [])
    이름 = lambda e: re.match(r"<w:(\w+)", e).group(1)
    속.sort(key=lambda e: _rPr순서.index(이름(e)) if 이름(e) in _rPr순서 else len(_rPr순서))
    return "<w:rPr>" + "".join(속) + "</w:rPr>"


def _안내문_풀기(rpr: str) -> str:
    """양식 안내문 글자 서식(폭 맞춤 · 장평 · 자간 · 기울임)을 빼고 9pt 로 — 요약본 「(공모전명 기재)」 자리(2026-10-27)."""
    속 = [e for e in re.findall(r"<w:\w+\b[^>]*/>", rpr) if not re.match(r"<w:(fitText|w|spacing|i|iCs|sz|szCs)\b", e)]
    속 += ['<w:sz w:val="18"/>', '<w:szCs w:val="18"/>']
    이름 = lambda e: re.match(r"<w:(\w+)", e).group(1)
    속.sort(key=lambda e: _rPr순서.index(이름(e)) if 이름(e) in _rPr순서 else len(_rPr순서))
    return "<w:rPr>" + "".join(속) + "</w:rPr>"


def 글조각들(rpr: str, 새글: str) -> str:
    """글을 w:r 조각들로 — [^N] 은 위첨자 번호 N · {빨강:…} 은 빨간 글자 · {지움:…} 은 빨간 취소선."""
    out = []
    덩이 = 표시.split(새글)                 # [글, 종류, 속글, 글, …]
    for j in range(0, len(덩이), 3):
        for 글자, 서식 in ((덩이[j], rpr),) + (((덩이[j + 2], _표시(rpr, 덩이[j + 1] == "지움")),) if j + 1 < len(덩이) else ()):
            for k, 조각 in enumerate(re.split(r"\[\^(\d+)\]", 글자)):
                if not 조각:
                    continue
                r = _위첨자(서식) if k % 2 else 서식
                out.append("<w:r>" + r + f'<w:t xml:space="preserve">{escape(조각)}</w:t></w:r>')
    return "".join(out) or "<w:r>" + rpr + '<w:t xml:space="preserve"></w:t></w:r>'


def 단락(견본: str, 새글: str) -> str:
    """견본 단락의 단락 서식과 첫 글 조각의 글자 서식을 남기고 글만 바꾼다."""
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", 견본, re.S)
    run = re.search(r"<w:r(?: [^>]*)?>(?:(?!</w:r>).)*?<w:t[ >].*?</w:r>", 견본, re.S)
    rpr = re.search(r"<w:rPr>.*?</w:rPr>", run.group(0), re.S) if run else None
    return "<w:p>" + (ppr.group(0) if ppr else "") + 글조각들(rpr.group(0) if rpr else "", 새글) + "</w:p>"


출처_단락 = ('<w:p><w:pPr><w:spacing w:before="40" w:after="{뒤}" w:line="264" w:lineRule="auto"/><w:ind w:left="623"/></w:pPr>'
          '{조각}</w:p>')
출처항목_단락 = ('<w:p><w:pPr><w:spacing w:before="0" w:after="{뒤}" w:line="264" w:lineRule="auto"/><w:ind w:left="1083" w:hanging="180"/></w:pPr>'
            '{조각}</w:p>')
작은글씨_뒤 = 160            # 작은 글씨 묶음의 마지막 줄 뒤 간격(8pt) — 다음 문단과 띄움(사용자 2026-10-17)
칸여백 = 216                 # 표 칸 왼쪽 · 오른쪽 여백 합(1차 표 스타일 a5 ← a1 의 108 + 108) — 사진을 칸 안쪽 폭에 딱 맞춤(사용자 2026-10-19)
두자리_내어쓰기 = 472        # 소제목 번호 1~9 내어쓰기 340 + 132 — 「10)」 뒤 틈을 한 자리 번호와 같은 6.8pt 로(2026-10-20 PDF 실측)
표앞_뒤, 표뒤_앞 = 120, 200   # 표 바로 앞 단락 뒤 6pt · 바로 뒤 단락 앞 10pt — 소제목 · 절 제목과 표가 붙어 보임(사용자 2026-10-19)


def _간격(p: str, 속성: str, 값: int) -> str:
    """단락의 w:spacing 에 앞(before) · 뒤(after) 간격을 넣거나 바꾼다. spacing 이 없으면 규격 순서에 맞게 새로 넣는다."""
    if m := re.search(r"<w:spacing [^>]*/>", p):
        sp = re.sub(rf' w:{속성}="\d+"', "", m.group(0)).replace("<w:spacing ", f'<w:spacing w:{속성}="{값}" ', 1)
        return p[:m.start()] + sp + p[m.end():]
    sp = f'<w:spacing w:{속성}="{값}"/>'
    if "<w:pPr>" not in p:
        return p.replace("<w:p>", f"<w:p><w:pPr>{sp}</w:pPr>", 1)
    뒤에 = re.search(r"<w:ind |<w:jc |<w:rPr>|</w:pPr>", p)       # spacing 은 ind · jc · rPr 앞
    return p[:뒤에.start()] + sp + p[뒤에.start():]


def _표_앞뒤_띄움(조각: list[str]) -> list[str]:
    """표 · 그림 바로 앞 단락은 뒤를, 바로 뒤 단락(그림은 그림 설명 다음 단락)은 앞을 띄운다.
    뒤가 빈 줄(절 · 장 앞 빈 줄)이면 빈 줄이 이미 띄우므로 그대로. 그림 = 사진 단락 + 그림 설명 단락(사용자 2026-10-19 「그림도 표처럼」)."""
    for k, x in enumerate(조각):
        if x.startswith("<w:tbl>"):
            뒤 = k + 1
        elif x.startswith("<w:p") and "<w:drawing>" in x:
            뒤 = k + 2
        else:
            continue
        if k > 0 and 조각[k - 1].startswith("<w:p"):
            조각[k - 1] = _간격(조각[k - 1], "after", 표앞_뒤)
        if 뒤 < len(조각) and 조각[뒤].startswith("<w:p") and (글(조각[뒤]).strip() or "<w:drawing>" in 조각[뒤]):
            조각[뒤] = _간격(조각[뒤], "before", 표뒤_앞)
    return 조각
출처_글자 = ('<w:rPr><w:rFonts w:ascii="맑은 고딕" w:eastAsia="맑은 고딕" w:hAnsi="맑은 고딕" w:cs="맑은 고딕"/>'
          '<w:color w:val="595959"/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>')


def 붙임(p: str) -> str:
    """단락에 keepNext · keepLines — 제목 · 그림이 쪽 끝에 홀로 남지 않게. 규격 순서상 pStyle 바로 뒤(없으면 pPr 맨 앞)."""
    # + keepLines — keepNext 는 마지막 줄만 다음과 붙여, 두 줄 제목의 첫 줄이 쪽 끝에 남았다(15쪽 「5. 기타 사항」 · 2026-10-20)
    if "<w:keepNext/>" not in p:
        if "<w:pPr>" not in p:
            return re.sub(r"^<w:p(?: [^>]*)?>", lambda q: q.group(0) + "<w:pPr><w:keepNext/><w:keepLines/></w:pPr>", p, count=1)
        m = re.search(r"<w:pPr>(<w:pStyle [^>]*/>)?", p)
        p = p[:m.end()] + "<w:keepNext/>" + p[m.end():]
    if "<w:keepLines/>" not in p:
        p = p.replace("<w:keepNext/>", "<w:keepNext/><w:keepLines/>", 1)
    return p


def _행속성(tr: str, 요소: str, 앞: str) -> str:
    """행 속성(trPr)에 요소를 넣는다 — 규격 순서상 「앞」 요소들보다 앞에. trPr 이 없으면 첫 칸 앞에 만든다."""
    if 요소 in tr:
        return tr
    m = re.search(r"<w:trPr>.*?</w:trPr>", tr, re.S)
    if not m:
        k = tr.index("<w:tc>")
        return tr[:k] + f"<w:trPr>{요소}</w:trPr>" + tr[k:]
    trpr = m.group(0)
    k = re.search(앞 + "|</w:trPr>", trpr).start()
    return tr[:m.start()] + trpr[:k] + 요소 + trpr[k:] + tr[m.end():]


def _쪽나눔(tbl: str, 머리: int, 한쪽: bool = False, 병합묶음: bool = False) -> str:
    """행은 쪽 사이에서 갈리지 않음 · 앞 머리 행은 쪽마다 다시 찍히고 첫 몸 행과 같은 쪽 · 한쪽 = 마지막 행까지 붙여 표를 통째로
    (14쪽 개발 환경 표 「디바이스」 칸이 갈림 · 16쪽 끝에 수행일정 표 머리만 걸림 — 사용자 2026-10-20)."""
    행들 = re.findall(r"<w:tr[ >].*?</w:tr>", tbl, re.S)
    n = len(행들)
    차례 = iter(range(n))
    # 병합묶음 = 다음 행이 세로 병합 이어짐이면 붙인다(양식표 · 달성 성과 「프로그램 / 등록」이 두 쪽으로 갈림 · 2026-10-24 리뷰)
    이어짐 = [병합묶음 and k + 1 < n and bool(re.search(r'<w:vMerge/>|<w:vMerge w:val="continue"/>', 행들[k + 1])) for k in range(n)]

    def 고침(q: re.Match) -> str:
        k = next(차례)
        새 = _행속성(q.group(0), "<w:cantSplit/>", r"<w:trHeight |<w:tblHeader/>|<w:tblCellSpacing |<w:jc |<w:hidden/>")
        if k < 머리:
            새 = _행속성(새, "<w:tblHeader/>", r"<w:tblCellSpacing |<w:jc |<w:hidden/>")
        if k < 머리 or (한쪽 and k < n - 1) or 이어짐[k]:
            새 = re.sub(r"<w:p[ >].*?</w:p>", lambda p: 붙임(p.group(0)), 새, flags=re.S)
        return 새
    return re.sub(r"<w:tr[ >].*?</w:tr>", 고침, tbl, flags=re.S)


class 번호표:
    def __init__(self, x: str):
        self.x = x
        self.다음 = max(int(n) for n in re.findall(r'<w:num w:numId="(\d+)"', x)) + 1

    def 새로(self, abstract: str) -> str:
        n = str(self.다음)
        self.다음 += 1
        self.x = self.x.replace("</w:numbering>", f'<w:num w:numId="{n}"><w:abstractNumId w:val="{abstract}"/>'
                                f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num></w:numbering>')
        return n


class 그림함:
    def __init__(self, d: Path, 폭_emu: int):
        self.d, self.폭 = d, 폭_emu
        self.rels = (d / "word/_rels/document.xml.rels").read_text("utf8")
        self.ct = (d / "[Content_Types].xml").read_text("utf8")
        self.rid = max(int(n) for n in re.findall(r'Id="rId(\d+)"', self.rels)) + 1
        self.pid = 9000

    def 넣기(self, 파일: Path, 너비비: float, 견본: str) -> str:
        if not 파일.exists():
            raise 원고오류(f"그림 파일 없음: {파일}")
        ext = 파일.suffix.lower().lstrip(".")
        if ext not in ("png", "jpg", "jpeg"):
            raise 원고오류(f"그림 형식 {ext} — png · jpg 만")
        이름 = f"new{self.rid}.{ext}"          # 부품 이름은 ASCII — 한글이면 Word 가 「파일이 손상되었습니다」로 거부
        shutil.copyfile(파일, self.d / "word/media" / 이름)
        rid = f"rId{self.rid}"
        self.rid += 1
        self.rels = self.rels.replace("</Relationships>", f'<Relationship Id="{rid}" Type="{IMG}" Target="media/{이름}"/></Relationships>')
        if f'Extension="{ext}"' not in self.ct:
            self.ct = self.ct.replace("</Types>", f'<Default Extension="{ext}" ContentType="image/{"png" if ext == "png" else "jpeg"}"/></Types>')
        w, h = Image.open(파일).size
        cx = int(self.폭 * min(너비비, 1.0))
        cy = int(cx * h / w)
        self.pid += 1
        x = re.sub(r'r:embed="[^"]+"', f'r:embed="{rid}"', 견본)
        x = re.sub(r'<wp:extent cx="\d+" cy="\d+"/>', f'<wp:extent cx="{cx}" cy="{cy}"/>', x)
        x = re.sub(r'<a:ext cx="\d+" cy="\d+"/>', f'<a:ext cx="{cx}" cy="{cy}"/>', x)
        x = re.sub(r'<wp:docPr id="\d+"', f'<wp:docPr id="{self.pid}"', x)
        return re.sub(r'(<pic:cNvPr id=")\d+', rf"\g<1>{self.pid}", x)

    def 저장(self, doc: str) -> None:
        """새 문서가 쓰지 않는 그림 관계 · 파일을 지우고 저장한다."""
        for m in re.finditer(r'<Relationship Id="(rId\d+)" Type="[^"]*/image" Target="(media/[^"]+)"/>', self.rels):
            if f'"{m.group(1)}"' not in doc:
                self.rels = self.rels.replace(m.group(0), "")
                (self.d / "word" / m.group(2)).unlink(missing_ok=True)
        (self.d / "word/_rels/document.xml.rels").write_text(self.rels, "utf8")
        (self.d / "[Content_Types].xml").write_text(self.ct, "utf8")


def _칸(견본칸: str, w: int, span: int, vmerge: str, 값: str, 그림: 그림함, 그림견본: str, 그림폴더: Path) -> str:
    tcpr = re.search(r"<w:tcPr>.*?</w:tcPr>", 견본칸, re.S)
    tcpr = re.sub(r"<w:tcW [^>]*/>|<w:gridSpan [^>]*/>|<w:vMerge[^>]*/>", "", tcpr.group(0) if tcpr else "<w:tcPr></w:tcPr>")
    더 = f'<w:tcW w:w="{w}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>' if span > 1 else "") + vmerge
    tcpr = tcpr.replace("<w:tcPr>", "<w:tcPr>" + 더, 1)
    p견본 = re.search(r"<w:p[ >].*?</w:p>", 견본칸, re.S).group(0)
    속 = []
    for 조각 in (값.split(" / ") if 값 else [""]):
        if 조각.count("{빨강:") + 조각.count("{지움:") != 조각.count("}") - len(re.findall(r"\{사진:[^}]*\}", 조각)):
            raise 원고오류(f"표 칸 「{값[:30]}」: 빨강 · 지움 표시가 「 / 」 줄바꿈에 갈렸다 — 표시는 한 줄 안에서 닫는다")
        if m := re.fullmatch(r"\{사진:([^}]+?)(?: (\d+))?\}", 조각.strip()):   # 뒤 숫자 = 칸 안쪽 너비에 대한 %(사용자가 줄인 크기)
            비 = int(m.group(2)) / 100 if m.group(2) else 1.0
            사진 = 그림.넣기(그림폴더 / m.group(1), (w - 칸여백) * EMU_TWIP / 그림.폭 * 비, 그림견본)
            # 견본의 1.4배 줄 간격이 사진 줄에 걸리면 칸 가운데 정렬에서 사진이 위로 치우친다(사용자 2026-10-18) → 1배 · 앞뒤 0
            한줄 = '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
            사진 = re.sub(r"<w:spacing [^>]*/>", 한줄, 사진, count=1) if "<w:spacing " in 사진 else re.sub(r"(<w:pPr>(?:<w:pStyle [^>]*/>)?)", lambda q: q.group(1) + 한줄, 사진, count=1)
            속.append(사진)
        else:
            속.append(단락(p견본, 조각))
    return "<w:tc>" + tcpr + "".join(속) + "</w:tc>"


def 표(b: 블록, 견본표: str, 폭_twip: int, 그림: 그림함, 그림견본: str, 그림폴더: Path) -> str:
    tblpr = re.search(r"<w:tblPr>.*?</w:tblPr>", 견본표, re.S).group(0)
    줄 = re.findall(r"<w:tr[ >].*?</w:tr>", 견본표, re.S)
    머리칸, 몸칸 = (re.search(r"<w:tc>.*?</w:tc>", 줄[k], re.S).group(0) for k in (0, 1))
    몸칸들 = re.findall(r"<w:tc>.*?</w:tc>", 줄[1], re.S)
    글머리칸 = 몸칸들[1] if len(몸칸들) > 1 else 몸칸            # 1차 견본 표 둘째 칸 = 「•」 글머리 · 보통 굵기
    칸서식 = b.칸서식 or [""] * len(b.비율)
    폭들 = [폭_twip * r // sum(b.비율) for r in b.비율]
    tblpr = re.sub(r"<w:tblW [^>]*/>", f'<w:tblW w:w="{sum(폭들)}" w:type="dxa"/>', tblpr)
    n행, n열 = len(b.행), len(b.비율)
    행들 = []
    for r, 행 in enumerate(b.행):
        if 행[0] == "<":
            raise 원고오류(f"{b.줄}줄 표 {r + 1}행: 「<」는 맨 앞 칸에 올 수 없다")
        칸들, c = [], 0
        while c < n열:
            span = 1
            while c + span < n열 and 행[c + span] == "<":
                span += 1
            if 행[c] == "^":
                v = "<w:vMerge/>"
            elif r + 1 < n행 and b.행[r + 1][c] == "^":
                v = '<w:vMerge w:val="restart"/>'
            else:
                v = ""
            견본칸 = 머리칸 if r == 0 else (글머리칸 if 칸서식[c] == "b" else 몸칸)
            칸들.append(_칸(견본칸, sum(폭들[c:c + span]), span, v,
                          "" if 행[c] == "^" else 행[c], 그림, 그림견본, 그림폴더))
            c += span
        trpr = re.search(r"<w:trPr>.*?</w:trPr>", 줄[0 if r == 0 else 1], re.S)
        trpr = trpr.group(0) if trpr else ""
        if r == 0 and "<w:tblHeader/>" not in trpr:  # 머리 행은 쪽이 넘어가면 다시 찍힌다
            trpr = trpr.replace("</w:trPr>", "<w:tblHeader/></w:trPr>") if trpr else "<w:trPr><w:tblHeader/></w:trPr>"
        행들.append("<w:tr>" + trpr + "".join(칸들) + "</w:tr>")
    grid = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in 폭들) + "</w:tblGrid>"
    return "<w:tbl>" + tblpr + grid + "".join(행들) + "</w:tbl>"


def 틀표(b: 블록, 틀_표들: list[str]) -> str:
    이름 = "양식표" if b.양식 else "틀표"
    if not 1 <= b.표번호 <= len(틀_표들):
        raise 원고오류(f"{b.줄}줄: {'앞부분 양식' if b.양식 else '틀'}에 {b.표번호}번째 표가 없다(|{이름} {b.표번호}|)")
    x = 틀_표들[b.표번호 - 1]
    for 옛, 새 in b.바꾸기:
        # 조각 앞뒤 빈칸은 원고에서 지워져 오므로(1차 「 YOLOv8 8.4.117」 등) 빈칸은 두고 글만 맞춰 바꾼다
        # 「|」 = 이어진 글 조각 여러 개(1차 「 (」「비전 추론용」「)」) — 새 글은 첫 조각에, 나머지 조각은 비운다
        조각들 = [c.strip() for c in 옛.split("|")]
        사이 = r"(</w:t>(?:(?!<w:t[ >]).)*?<w:t(?: [^>]*)?>)"
        틀 = re.compile(">" + 사이.join(r"(\s*)" + re.escape(escape(c)) + r"(\s*)" for c in 조각들) + "<", re.S)
        if not 틀.search(x):
            raise 원고오류(f"{b.줄}줄: {이름} {b.표번호} 에 「{옛}」 조각이 없다(한 글 조각과 똑같아야 한다)")
        첫, *더 = 새.split(" / ")                # 「 / 」 뒤 = 같은 칸에 줄을 더함(1차 개발 환경 표에 항목 추가 · 2026-10-19)
        칠 = 표시.fullmatch(첫)                  # 새 글 전체가 {빨강:…} · {지움:…} 이면 그 조각의 글자 서식에 표시
        넣을 = ("\x01" if 더 else "") + (("\x00" + 칠.group(2)) if 칠 else 첫) or "\x02"   # \x02 = 빈 글로 지움
        x = 틀.sub(lambda m: ">" + "".join(m.group(3 * i + 1) + (escape(넣을) if i == 0 else "") + m.group(3 * i + 2)
                                           + (m.group(3 * i + 3) if i < len(조각들) - 1 else "")
                                           for i in range(len(조각들))) + "<", x, count=1)
        if 칠:
            at = x.index("\x00")
            시작 = max(x.rfind("<w:r>", 0, at), x.rfind("<w:r ", 0, at))
            t시작 = x.rfind("<w:t", 시작, at)
            구간 = x[시작:t시작]
            m = re.search(r"<w:rPr>.*?</w:rPr>", 구간, re.S)
            새구간 = (구간.replace(m.group(0), _표시(m.group(0), 칠.group(1) == "지움")) if m
                     else re.sub(r"^(<w:r[^>]*>)", lambda q: q.group(1) + _표시("", 칠.group(1) == "지움"), 구간))
            x = x[:시작] + 새구간 + x[t시작:].replace("\x00", "", 1)
        if 더:
            at = x.index("\x01")
            ps = max(x.rfind("<w:p>", 0, at), x.rfind("<w:p ", 0, at))
            pe = x.index("</w:p>", at) + len("</w:p>")
            p = x[ps:pe].replace("\x01", "", 1)
            x = x[:ps] + p + "".join(단락(p, 줄) for 줄 in 더) + x[pe:]
        if "\x02" in x:
            # 줄 글자를 다 지웠으면 그 줄(글머리째)도 지운다 — 1차 「WiFiManager 2.0.17」 빈 글머리(2026-10-19) · 칸의 마지막 문단은 둔다
            at = x.index("\x02")
            x = x[:at] + x[at + 1:]
            ps = max(x.rfind("<w:p>", 0, at), x.rfind("<w:p ", 0, at))
            pe = x.index("</w:p>", at) + len("</w:p>")
            tc = x.rfind("<w:tc>", 0, ps), x.index("</w:tc>", pe)
            if not 글(x[ps:pe]).strip() and len(re.findall(r"<w:p[ >]", x[tc[0]:tc[1]])) > 1:
                x = x[:ps] + x[pe:]
    for 행글, 달들 in b.칠하기:
        x = _칠하기(x, 행글, 달들, b.줄, b.칠표시)
    for r, c, 새글 in b.칸:                      # 「칸 행,열 => 글」 — 빈 칸 채우기(업무분장 이름 · 달성 성과 · 2026-10-26)
        행들 = re.findall(r"<w:tr[ >].*?</w:tr>", x, re.S)
        tcs = re.findall(r"<w:tc>.*?</w:tc>", 행들[r - 1], re.S) if 1 <= r <= len(행들) else []
        if not 1 <= c <= len(tcs):
            raise 원고오류(f"{b.줄}줄: {이름} {b.표번호} 칸 {r},{c} — 표 밖(행 {len(행들)}개 · 그 행 칸 {len(tcs)}개)")
        새행 = 행들[r - 1].replace(tcs[c - 1], _칸글(tcs[c - 1], 새글), 1)
        x = x.replace(행들[r - 1], 새행, 1)
    return x


노랑 = '<w:shd w:val="clear" w:color="auto" w:fill="FFFF00"/>'
주황 = '<w:shd w:val="clear" w:color="auto" w:fill="FFC000"/>'   # 1차에 없던 달(사용자 확인용)


def _칠하기(x: str, 행글: str, 달들: list[int], 줄: int, 표시: bool = False) -> str:
    """수행일정 표 — 「N월」 머리 행의 칸 자리로 그 행의 달 칸을 노랗게 칠하고 나머지 달은 지운다."""
    행들 = re.findall(r"<w:tr[ >].*?</w:tr>", x, re.S)
    자리 = {}
    for tr in 행들:
        tcs = re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)
        for k, tc in enumerate(tcs):
            if m := re.fullmatch(r"(\d+)월", 글(tc).strip()):
                자리[int(m.group(1))] = k
        if 자리:
            break
    for tr in 행들:
        tcs = re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)
        if len(tcs) > 1 and re.sub(r"\s+", " ", 글(tcs[1])).strip() == 행글:
            새칸 = list(tcs)
            for 달, k in 자리.items():
                pr = re.search(r"<w:tcPr>.*?</w:tcPr>", tcs[k], re.S).group()
                새pr = re.sub(r"<w:shd [^>]*/>", "", pr)
                if 달 in 달들:
                    색 = 주황 if 표시 and 'w:fill="FFFF00"' not in pr else 노랑
                    새pr = re.sub(r"(?=<w:noWrap|<w:tcMar|<w:textDirection|<w:tcFitText|<w:vAlign|<w:hideMark|</w:tcPr>)",
                                 색, 새pr, count=1)
                새칸[k] = tcs[k].replace(pr, 새pr, 1)
            새tr = tr
            for 옛칸, 새 in zip(tcs, 새칸):
                새tr = 새tr.replace(옛칸, 새, 1)
            return x.replace(tr, 새tr, 1)
    raise 원고오류(f"{줄}줄: 틀표에 추진내용 「{행글}」 행이 없다")


def _칸글(tc: str, 새글: str, 서식: tuple[str, str] | None = None) -> str:
    """칸 글을 바꾼다. 서식 = (단락 서식, 글자 서식) — 앞부분 양식의 안내문 서식 대신 1차의 같은 칸 서식(D16)."""
    ps = re.findall(r"<w:p[ >].*?</w:p>", tc, re.S)
    s, e = tc.find(ps[0]), tc.rfind(ps[-1]) + len(ps[-1])
    if 서식 is None:
        속 = "".join(단락(ps[0], 조각) for 조각 in 새글.split(" / "))
    else:
        속 = "".join("<w:p>" + 서식[0] + 글조각들(서식[1], 조각) + "</w:p>" for 조각 in 새글.split(" / "))
    return tc[:s] + 속 + tc[e:]


def _칸_서식(doc: str) -> dict[str, list[tuple[str, str]]]:
    """표지 · 요약본 칸(머리 → 나온 차례대로 [둘째 칸 첫 단락의 단락 서식 · 첫 글 조각의 글자 서식]) — 앞부분 양식으로 바꾸기 전
    1차 칸 서식을 받아 둔다. 같은 이름이 여럿(프로젝트명 = 표지 굵게 · 요약본 보통)이라 차례로 맞춘다."""
    out: dict[str, list[tuple[str, str]]] = {}
    for tr in re.findall(r"<w:tr[ >].*?</w:tr>", doc, re.S):
        tcs = re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)
        if len(tcs) > 1 and (머리 := re.sub(r"\s", "", 글(tcs[0]))):
            p0 = re.search(r"<w:p[ >].*?</w:p>", tcs[1], re.S)
            run = re.search(r"<w:r(?: [^>]*)?>(?:(?!</w:r>).)*?<w:t[ >]", tcs[1], re.S)
            if p0 and run:
                ppr = re.search(r"<w:pPr>.*?</w:pPr>", p0.group(0), re.S)
                rpr = re.search(r"<w:rPr>.*?</w:rPr>", run.group(0), re.S)
                out.setdefault(머리, []).append((ppr.group(0) if ppr else "", rpr.group(0) if rpr else ""))
    return out


def 표지_요약본(doc: str, 값: dict[str, str], 서식: dict[str, list[tuple[str, str]]] | None = None) -> str:
    """서식 = 앞부분 모드에서 칸마다 쓸 1차 칸 서식(같은 이름은 나온 차례대로) — 맞는 것이 없으면 멈춘다(양식 안내문 서식으로 조용히 돌아가지 않게)."""
    차례: dict[str, int] = {}

    def 꺼냄(머리: str) -> tuple[str, str] | None:
        if 서식 is None:
            return None
        k = 차례.get(머리, 0)
        차례[머리] = k + 1
        if k >= len(서식.get(머리, [])):
            raise 원고오류(f"앞부분 칸 「{머리}」({k + 1}번째)에 맞는 1차 칸 서식이 없다")
        return 서식[머리][k]

    if "날짜" in 값:
        for p in re.findall(r"<w:p[ >].*?</w:p>", doc, re.S):
            if re.fullmatch(r"2026\.\s*\d+\.\s*\d+", 글(p).strip()):
                doc = doc.replace(p, 단락(p, 값["날짜"]), 1)
                break
    for tr in re.findall(r"<w:tr[ >].*?</w:tr>", doc, re.S):
        tcs = re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)
        머리 = re.sub(r"\s", "", 글(tcs[0])) if tcs else ""
        새 = tr
        if 머리 == "프로젝트명" and "프로젝트명" in 값 and len(tcs) > 1:
            새 = tr.replace(tcs[1], _칸글(tcs[1], 값["프로젝트명"], 꺼냄(머리)), 1)
        for 키, 칸이름 in 요약칸.items():
            if 머리 == 칸이름 and 키 in 값:
                새 = tr.replace(tcs[1], _칸글(tcs[1], 값[키], 꺼냄(머리)), 1)
        doc = doc.replace(tr, 새, 1)
    if "공모전명" in 값:                        # 결과보고서 요약본 「(공모전명 기재)」 자리(2026-10-26)
        if ">공모전명 기재<" not in doc:
            raise 원고오류("@공모전명 — 양식에서 「공모전명 기재」 자리를 찾지 못했다")
        이름 = escape(값["공모전명"])
        doc = doc.replace(">공모전명 기재<", f">{이름}<", 1)
        # 안내문 글자 = 2.3cm 폭 맞춤(fitText) · 84% 장평 · 기울임 — 그대로면 긴 대회 이름이 납작하게 눌린다(2026-10-27)
        # 9pt = 칸에 두 줄로 들어가 요약본이 다음 쪽으로 밀리지 않는 크기(11pt 면 세 줄 → 「활용 분야」 줄이 3쪽으로)
        # 「 / 」 = 같은 칸 새 단락 — Word 가 한글을 글자 단위로 끊어 「캡스 / 톤」이 되므로 끊을 자리를 원고가 정한다 · 가운데 정렬
        i = doc.index(f">{이름}<")
        ps = max(doc.rfind("<w:p>", 0, i), doc.rfind("<w:p ", 0, i))
        pe = doc.index("</w:p>", i) + len("</w:p>")
        p = re.sub(r"<w:rPr>.*?</w:rPr>", lambda q: _안내문_풀기(q.group(0)), doc[ps:pe], flags=re.S)
        p = re.sub(r"<w:jc [^>]*/>", '<w:jc w:val="center"/>', re.sub(r"<w:ind [^>]*/>", "", p))
        j = p.index(f">{이름}<") + 1
        앞, 뒤, 조각들 = p[:j], p[j + len(이름):], 이름.split(" / ")
        새 = [(앞 if k == 0 else re.sub(r"^<w:p [^>]*>", "<w:p>", 앞).replace(">(<", "><", 1)) + 조각
              + (뒤 if k == len(조각들) - 1 else 뒤.replace(">)<", "><", 1)) for k, 조각 in enumerate(조각들)]
        doc = doc[:ps] + "".join(새) + doc[pe:]
    if "기타명" in 값:                          # 결과보고서 요약본 「□ 기타(      )」 괄호 안(2026-10-27)
        m = re.search(r"(<w:t[^>]*>)기타\( (</w:t>)((?:(?!</w:p>).)*?)(<w:t[^>]*>)\)(</w:t>)", doc, re.S)
        if m is None:
            raise 원고오류("@기타명 — 양식에서 「기타( … )」 자리를 찾지 못했다")
        사이 = re.sub(r"(<w:t[^>]*>)\s*(</w:t>)", r"\1\2", m.group(3))   # 괄호 안 빈칸 조각은 비운다
        doc = (doc[:m.start()] + m.group(1) + f"기타({escape(값['기타명'])}" + m.group(2) + 사이
               + m.group(4) + ")" + m.group(5) + doc[m.end():])
    for 키, 이름들 in 체크.items():
        if 키 not in 값:
            continue
        고른 = {s.strip() for s in 값[키].split(",")}
        if 모름 := 고른 - set(이름들):
            raise 원고오류(f"@{키} 에 모르는 항목 — {', '.join(sorted(모름))}")
        for 이름 in 이름들:
            doc, 찾음 = _체크(doc, 이름, "■" if 이름 in 고른 else "□")
            if 이름 in 고른 and not 찾음:
                raise 원고오류(f"@{키} 「{이름}」 칸을 양식에서 찾지 못했다")
    return doc


def _체크(doc: str, 이름: str, 표시: str) -> tuple[str, bool]:
    """「■ 이름」의 네모를 바꾼다 — 1차 docx 는 네모와 이름이 다른 글 조각(w:t)에 나뉘어 있어 글 조각을 이어 붙여 찾는다."""
    조각 = list(re.finditer(r"(<w:t[^>]*>)([^<]*)</w:t>", doc))
    이은, 자리 = "", []
    for m in 조각:
        이은 += m.group(2)
        자리 += range(m.start(2), m.end(2))
    찾음 = False
    for m in re.finditer(r"[■□](?=\s*" + re.escape(escape(이름)) + ")", 이은):
        k = 자리[m.start()]
        doc = doc[:k] + 표시 + doc[k + 1:]
        찾음 = True
    return doc, 찾음


def _스타일_맞춤(x: str, 앞_styles: str, 틀_styles: str) -> str:
    """앞부분 양식 XML 이 쓰는 스타일 이름표를 틀(1차)에서 **같은 이름**의 스타일 이름표로 바꾼다
    (결과보고서 양식 aa = Table Grid → 1차 a5). 틀에 같은 이름이 없으면 멈춘다 — 서식이 조용히 바뀌지 않게."""
    이름 = lambda st, i: (m.group(1) if (m := re.search(rf'<w:style [^>]*w:styleId="{re.escape(i)}"[^>]*>.*?<w:name w:val="([^"]+)"', st, re.S)) else None)
    짝 = {}
    for i in sorted(set(re.findall(r'w:(?:pStyle|tblStyle|rStyle) w:val="([^"]+)"', x))):
        n = 이름(앞_styles, i)
        새 = next((m.group(1) for m in re.finditer(r'<w:style [^>]*w:styleId="([^"]+)"[^>]*>.*?<w:name w:val="([^"]+)"', 틀_styles, re.S)
                   if m.group(2) == n), None)
        if 새 is None:
            raise 원고오류(f"앞부분 양식의 스타일 「{n or i}」가 틀에 없다")
        짝[i] = 새
    # 한 번에 바꾼다 — 차례로 바꾸면 a→a0 · a0→a1 이 둘 다 a1 이 된다(2026-10-24 리뷰)
    return re.sub(r'(w:(?:pStyle|tblStyle|rStyle) w:val=")([^"]+)"', lambda q: q.group(1) + 짝.get(q.group(2), q.group(2)) + '"', x)


양식기본 = "ResultForm"


def _테마글꼴(theme: str) -> dict[str, str]:
    """테마 글꼴 이름표(minorEastAsia 등) → 그 양식 테마의 실제 글꼴 이름."""
    out = {}
    for 종류 in ("minor", "major"):
        m = re.search(rf"<a:{종류}Font>.*?</a:{종류}Font>", theme, re.S)
        if not m:
            continue
        latin = re.search(r'<a:latin typeface="([^"]*)"', m.group(0))
        hang = re.search(r'<a:font script="Hang" typeface="([^"]*)"', m.group(0))
        cs = re.search(r'<a:cs typeface="([^"]*)"', m.group(0))
        ea = (hang.group(1) if hang else "") or (latin.group(1) if latin else "")
        out.update({f"{종류}HAnsi": latin.group(1) if latin else ea, f"{종류}Ascii": latin.group(1) if latin else ea,
                    f"{종류}EastAsia": ea, f"{종류}Bidi": (cs.group(1) if cs and cs.group(1) else ea)})
    return out


def _테마_풀기(x: str, 글꼴: dict[str, str]) -> str:
    """rFonts 의 테마 속성(asciiTheme · eastAsiaTheme · hAnsiTheme · cstheme)을 그 양식 테마의 글꼴 이름으로 박아 넣는다
    — 1차 테마로 풀리면 다른 글꼴(Cambria)이 된다."""
    def 고침(m: re.Match) -> str:
        속 = m.group(1)
        for 속성, 이름 in (("asciiTheme", "ascii"), ("eastAsiaTheme", "eastAsia"), ("hAnsiTheme", "hAnsi"), ("cstheme", "cs")):
            if t := re.search(rf' w:{속성}="([^"]+)"', 속):
                속 = re.sub(rf' w:{속성}="[^"]+"', "", 속)
                if 글꼴.get(t.group(1)):          # 규격상 테마가 이름보다 우선 — 이름이 있어도 테마 글꼴로 덮는다(2026-10-24 리뷰)
                    속 = re.sub(rf' w:{이름}="[^"]*"', "", 속) + f' w:{이름}="{글꼴[t.group(1)]}"'
        return f"<w:rFonts{속}/>"
    return re.sub(r"<w:rFonts((?: [^>]*?)?)/>", 고침, x)


def _양식기본_스타일(앞_styles: str, 글꼴: dict[str, str]) -> str:
    """앞부분 양식의 기본 서식(docDefaults + Normal)을 단락 스타일 하나로 — 1차 기본(바탕)과 섞이지 않게 앞부분 단락에만 붙인다."""
    rpr = re.search(r"<w:rPrDefault><w:rPr>(.*?)</w:rPr></w:rPrDefault>", 앞_styles, re.S)
    normal = next((m.group(0) for m in re.finditer(r"<w:style (?=[^>]*w:type=\"paragraph\")(?=[^>]*w:default=\"1\")[^>]*>.*?</w:style>", 앞_styles, re.S)), None)
    if normal is None:
        raise 원고오류("앞부분 양식에서 기본 단락 스타일(Normal)을 찾지 못했다")
    npr = re.search(r"<w:pPr>(.*?)</w:pPr>", normal, re.S)
    nrpr = re.search(r"<w:rPr>(.*?)</w:rPr>", normal, re.S)
    # 글자 = docDefaults 위에 Normal 을 덮음(같은 요소는 Normal 것) · 규격 순서로
    요소 = {re.match(r"<(w\d*:\w+)", e).group(1): e for e in re.findall(r"<w\d*:\w+\b[^>]*/>", rpr.group(1) if rpr else "")}
    요소.update({re.match(r"<(w\d*:\w+)", e).group(1): e for e in re.findall(r"<w\d*:\w+\b[^>]*/>", nrpr.group(1) if nrpr else "")})
    요소 = {k: v for k, v in 요소.items() if k.startswith("w:")}   # w14 확장(합자 등)은 모양에 영향이 없어 버린다
    순서 = lambda k: _rPr순서.index(k[2:]) if k[2:] in _rPr순서 else len(_rPr순서)
    r = _테마_풀기("".join(요소[k] for k in sorted(요소, key=순서)), 글꼴)
    # 단락 = Normal 만 — docDefaults 의 뒤 간격(after=160)을 단락 스타일에 넣으면 표 스타일의 after=0 을 이겨 양식 칸마다 8pt 가 붙는다
    #        (1차 docDefaults 도 after=160 이라 표 밖 단락은 그대로 · 2026-10-24 리뷰)
    p = npr.group(1) if npr else ""
    return (f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="{양식기본}"><w:name w:val="결과보고서 양식 기본"/>'
            f"<w:qFormat/><w:pPr>{p}</w:pPr><w:rPr>{r}</w:rPr></w:style>")


def _양식기본_붙임(x: str) -> str:
    """앞부분 단락 중 스타일이 없는 단락에 양식 기본 스타일을 붙인다."""
    def 고침(m: re.Match) -> str:
        p = m.group(0)
        if "<w:pStyle " in p:
            return p
        if "<w:pPr>" in p:
            return p.replace("<w:pPr>", f'<w:pPr><w:pStyle w:val="{양식기본}"/>', 1)
        if p.endswith("/>"):                        # 자기닫힘 단락 <w:p …/>
            return p[:-2] + f'><w:pPr><w:pStyle w:val="{양식기본}"/></w:pPr></w:p>'
        return re.sub(r"^<w:p(?: [^>/]*)?>", lambda q: q.group(0) + f'<w:pPr><w:pStyle w:val="{양식기본}"/></w:pPr>', p, count=1)
    # 여는 태그의 속성에 「/」를 허용하지 않아 자기닫힘 <w:p …/> 를 여는 태그로 잡지 않는다(2026-10-24 리뷰)
    return re.sub(r"<w:p(?: [^>/]*)?/>|<w:p(?: [^>/]*)?>(?:(?!</w:p>).)*</w:p>", 고침, x, flags=re.S)


def 문서정보_비우기(d: Path) -> None:
    for 이름, 칸 in (("docProps/core.xml", ("dc:creator", "cp:lastModifiedBy", "dc:title")), ("docProps/app.xml", ("Company", "Manager"))):
        f = d / 이름
        if f.exists():
            x = f.read_text("utf8")
            for c in 칸:
                x = re.sub(rf"<{c}>[^<]*</{c}>", f"<{c}></{c}>", x)
            f.write_text(x, "utf8")


def 조판(원고: Path, 틀: Path, 견본: dict, 출력: Path, 그림폴더: Path, 앞부분: Path | None = None) -> None:
    """앞부분 = 다른 양식 docx(결과보고서 양식) — 표지 · 요약본 · 「(본문)」 머리를 그 양식 것으로 바꾸고
    원고 |양식표 N| 은 그 양식의 표를 쓴다. 본문 단락 서식은 그대로 틀(1차) 것(설계 D16 · D17)."""
    값, 블록들 = 읽기(원고.read_text("utf8"))
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        with zipfile.ZipFile(틀) as z:
            z.extractall(d)
        doc = (d / "word/document.xml").read_text("utf8")
        틀_표들 = re.findall(r"<w:tbl>.*?</w:tbl>", doc, re.S)
        양식_표들, 앞_doc, 칸서식 = [], None, None
        if 앞부분:
            with zipfile.ZipFile(앞부분) as z:
                앞_doc, 앞_styles = z.read("word/document.xml").decode("utf8"), z.read("word/styles.xml").decode("utf8")
                앞_doc = re.sub(r"<w:p((?: [^>/]*)?)/>", r"<w:p\1></w:p>", 앞_doc)   # 자기닫힘 단락을 풀어 둔다 — <w:p[ >].*?</w:p> 가 뒤 단락을 삼키지 않게
                앞_글꼴 = _테마글꼴(z.read("word/theme/theme1.xml").decode("utf8")) if "word/theme/theme1.xml" in z.namelist() else {}
            틀_styles = (d / "word/styles.xml").read_text("utf8")
            (d / "word/styles.xml").write_text(틀_styles.replace("</w:styles>", _양식기본_스타일(앞_styles, 앞_글꼴) + "</w:styles>"), "utf8")
            양식_표들 = re.findall(r"<w:tbl>.*?</w:tbl>", 앞_doc, re.S)    # 바꾸기는 쓸 때만(쓰지 않는 표의 스타일로 멈추지 않게)
        m = re.search(r'<w:pgSz w:w="(\d+)"[^>]*/><w:pgMar [^>]*w:right="(\d+)"[^>]*w:left="(\d+)"', doc)
        폭_twip = int(m.group(1)) - int(m.group(2)) - int(m.group(3))
        그림, 번호 = 그림함(d, 폭_twip * EMU_TWIP), 번호표((d / "word/numbering.xml").read_text("utf8"))
        조각, 그림번호, 소제목번호, 소제목차례, 장직후 = [], 0, None, 0, False
        빈 = {k: "<w:p>" + re.search(r"<w:pPr>.*?</w:pPr>", 견본[f"빈줄_{k}"], re.S).group(0) + "</w:p>" for k in ("장앞", "장뒤", "절앞")}
        for i, b in enumerate(블록들):
            작은끝 = i + 1 == len(블록들) or 블록들[i + 1].종류 not in ("출처", "출처항목")
            if b.종류 == "장":                       # 1차처럼 장 앞 · 뒤에 빈 줄
                조각 += [빈["장앞"], 붙임(단락(견본["장"], b.글)), 붙임(빈["장뒤"])]
            elif b.종류 == "절":                     # 둘째 절부터 절 앞에 빈 줄
                제목 = 붙임(단락(견본["절"], b.글))
                if b.새쪽:                           # 「새 쪽」 — 새 쪽 맨 위에서 시작(규격 순서 = keepNext · keepLines 뒤)
                    제목 = re.sub(r"(<w:pPr>(?:<w:pStyle [^>]*/>)?(?:<w:keepNext/>)?(?:<w:keepLines/>)?)", r"\1<w:pageBreakBefore/>", 제목, count=1)
                조각 += ([] if 장직후 or b.새쪽 else [빈["절앞"]]) + [제목]
                소제목번호, 소제목차례 = 번호.새로(견본["소제목_abstract"]), 0
            elif b.종류 == "소제목":
                if 소제목번호 is None:
                    raise 원고오류(f"{b.줄}줄: 소제목이 절보다 먼저 나왔다")
                소제목차례 += 1
                p = re.sub(r'<w:numId w:val="\d+"/>', f'<w:numId w:val="{소제목번호}"/>', 단락(견본["소제목"], b.글))
                if 소제목차례 >= 10:   # 「10)」은 내어쓰기 폭을 넘어 번호 뒤 틈이 사라짐 → 번호만 왼쪽으로 내어 씀(글 시작은 그대로)
                    p = re.sub(r"<w:ind ([^>]*?)/>", lambda q: "<w:ind " + re.sub(r' w:(hanging|firstLine)(Chars)?="\d+"', "", q.group(1))
                               + f' w:hanging="{두자리_내어쓰기}"/>', p, count=1)
                조각.append(붙임(p))
            elif b.종류 in ("항목", "글머리", "내어쓰기"):
                조각.append(단락(견본[b.종류], b.글))
            elif b.종류 == "출처":                   # 절 아래 작은 회색 글씨(사용자 2026-10-16)
                조각.append(출처_단락.format(뒤=작은글씨_뒤 if 작은끝 else 0, 조각=글조각들(출처_글자, b.글)))
            elif b.종류 == "출처항목":
                조각.append(출처항목_단락.format(뒤=작은글씨_뒤 if 작은끝 else 0, 조각=글조각들(출처_글자, "- " + b.글)))
            elif b.종류 == "그림":
                그림번호 += 1
                조각.append(붙임(그림.넣기(그림폴더 / b.파일, b.너비 / 100, 견본["그림"])))
                조각.append(단락(견본["그림제목"], f"[그림 {그림번호}] {b.글}"))
            elif b.종류 == "표":
                조각.append(_쪽나눔(표(b, 견본["표"], 폭_twip, 그림, 견본["그림"], 그림폴더), 1))
            elif b.종류 == "틀표":
                if b.양식 and 앞_doc is None:
                    raise 원고오류(f"{b.줄}줄: |양식표| 는 --앞부분 양식이 있어야 쓴다")
                if b.양식 and 1 <= b.표번호 <= len(양식_표들):
                    표들 = list(양식_표들)
                    표들[b.표번호 - 1] = _양식기본_붙임(_테마_풀기(_스타일_맞춤(표들[b.표번호 - 1], 앞_styles, 틀_styles), 앞_글꼴))
                else:
                    표들 = 양식_표들 if b.양식 else 틀_표들
                조각.append(_쪽나눔(틀표(b, 표들), b.머리, b.한쪽, 병합묶음=b.양식))
            장직후 = b.종류 == "장"
        본문표 = next((t for t in 틀_표들 if 글(t).strip() == "본문"), None)
        if 본문표 is None:
            raise 원고오류("틀에서 「본문」 머리 표를 찾지 못했다")
        끝 = doc.find(본문표) + len(본문표)
        doc = doc[:끝] + "".join(_표_앞뒤_띄움(조각)) + doc[doc.rfind("<w:sectPr"):]
        if 앞_doc is not None:
            # 표지 · 요약본 · 「(본문)」 머리 = 앞부분 양식의 것(본문 머리 표까지)
            앞_머리 = next((t for t in re.findall(r"<w:tbl>.*?</w:tbl>", 앞_doc, re.S) if "(본문)" in 글(t)), None)
            if 앞_머리 is None:
                raise 원고오류("앞부분 양식에서 「(본문)」 머리 표를 찾지 못했다")
            a, b = 앞_doc.index("<w:body>") + len("<w:body>"), 앞_doc.find(앞_머리) + len(앞_머리)
            시작 = doc.index("<w:body>") + len("<w:body>")
            칸서식 = _칸_서식(doc[시작:끝])
            앞 = _양식기본_붙임(_테마_풀기(_스타일_맞춤(앞_doc[a:b], 앞_styles, 틀_styles), 앞_글꼴))
            # 요약본 표는 새 쪽에서 — 양식은 쪽 나눔 없이 문단 높이로 쪽을 맞춰, 1차 서식과 섞으면 요약본이 표지 쪽으로 올라온다
            for t in re.findall(r"<w:tbl>.*?</w:tbl>", 앞, re.S):
                if 글(t).strip() == "요약본":
                    p0 = re.search(r"<w:p[ >].*?</w:p>", t, re.S).group(0)
                    새p = p0 if "<w:pageBreakBefore/>" in p0 else (re.sub(r"(<w:pPr>(?:<w:pStyle [^>]*/>)?(?:<w:keepNext/>)?(?:<w:keepLines/>)?)", r"\1<w:pageBreakBefore/>", p0, count=1)
                                                                   if "<w:pPr>" in p0 else re.sub(r"^(<w:p(?: [^>]*)?>)", r"\1<w:pPr><w:pageBreakBefore/></w:pPr>", p0, count=1))
                    앞 = 앞.replace(t, t.replace(p0, 새p, 1), 1)
            # 구역 둘(2026-10-24) — 표지 · 요약본 = 양식 여백(1차 여백이면 요약본 마지막 행이 다음 쪽으로 넘어감) ·
            # 본문 = 1차 여백(양식 여백이면 개발보고서와 같은 내용이 달리 나뉨). 「(본문)」 머리 앞 구역 나눔 = 새 쪽
            앞_sect = re.findall(r"<w:sectPr\b.*?</w:sectPr>", 앞_doc, re.S)[-1]
            본문머리 = [t for t in re.findall(r"<w:tbl>.*?</w:tbl>", 앞, re.S) if "(본문)" in 글(t)][-1]   # 스타일 이름을 바꾼 뒤의 표
            k = 앞.rfind(본문머리)
            앞 = 앞[:k] + f"<w:p><w:pPr>{앞_sect}</w:pPr></w:p>" + 앞[k:]
            doc = doc[:시작] + 앞 + doc[끝:]
        doc = 표지_요약본(doc, 값, 칸서식 if 앞_doc is not None else None)
        (d / "word/document.xml").write_text(doc, "utf8")
        (d / "word/numbering.xml").write_text(번호.x, "utf8")
        그림.저장(doc)
        문서정보_비우기(d)
        출력.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(출력, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(d / "[Content_Types].xml", "[Content_Types].xml")
            for f in sorted(d.rglob("*")):
                if f.is_file() and f.name != "[Content_Types].xml":
                    z.write(f, f.relative_to(d).as_posix())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("원고", type=Path); a.add_argument("틀", type=Path); a.add_argument("견본", type=Path); a.add_argument("출력", type=Path)
    a.add_argument("--그림폴더", type=Path, default=Path("."))
    a.add_argument("--앞부분", type=Path, default=None, help="표지 · 요약본 · 본문 머리를 가져올 양식 docx(결과보고서)")
    o = a.parse_args()
    try:
        조판(o.원고, o.틀, json.load(open(o.견본, encoding="utf8")), o.출력, o.그림폴더, o.앞부분)
    except 원고오류 as e:
        sys.exit(f"🔴 {e}")
    print(f"✅ {o.출력}")
