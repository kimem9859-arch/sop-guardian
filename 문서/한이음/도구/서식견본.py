"""1차 개발보고서 docx 에서 단락 종류마다 견본 XML 을 하나씩 뽑는다(D16 — 서식을 그대로 쓰기 위해).

사용: python 도구/서식견본.py <1차 docx> <출력 json>
종류마다 조건에 맞는 단락 가운데 「같은 서식이 가장 많이 쓰인 무리」의 첫 단락을 견본으로 삼는다.
"""
from __future__ import annotations

import collections
import json
import re
import sys
import zipfile
from pathlib import Path


def 글(x: str) -> str:
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x)).strip()


def _서식(p: str) -> str:
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", p, re.S)
    rpr = re.search(r"<w:r(?: [^>]*)?>\s*<w:rPr>.*?</w:rPr>", p, re.S)
    s = (ppr.group(0) if ppr else "") + (rpr.group(0) if rpr else "")
    return re.sub(r'w:rsid\w*="[^"]*"', "", re.sub(r'<w:numId w:val="\d+"/>', "", s))


def 뽑기(docx: Path) -> dict[str, str]:
    z = zipfile.ZipFile(docx)
    x = z.read("word/document.xml").decode("utf8")
    num = z.read("word/numbering.xml").decode("utf8")
    표들 = re.findall(r"<w:tbl>.*?</w:tbl>", x, re.S)
    단락들 = re.findall(r"<w:p[ >].*?</w:p>", re.sub(r"<w:tbl>.*?</w:tbl>", "", x, flags=re.S), re.S)

    def 형식(p):
        m = re.search(r'<w:numId w:val="(\d+)"', p)
        if not m:
            return None, None
        a = re.search(r'<w:num w:numId="%s"[^>]*>.*?<w:abstractNumId w:val="(\d+)"' % m.group(1), num, re.S).group(1)
        ab = re.search(r'<w:abstractNum [^>]*w:abstractNumId="%s".*?</w:abstractNum>' % a, num, re.S).group(0)
        return a, re.search(r'<w:lvl w:ilvl="0".*?<w:numFmt w:val="([^"]+)"', ab, re.S).group(1)

    조건 = {
        "장": lambda p: re.match(r"^(Ⅰ|Ⅱ|Ⅲ|Ⅳ|Ⅴ)\.", 글(p)),
        "절": lambda p: re.match(r"^\d+\. ", 글(p)) and 'w:sz w:val="28"' in p,
        "소제목": lambda p: 형식(p)[1] == "decimal",
        "항목": lambda p: 글(p)[:1] in "①②③④⑤⑥⑦⑧⑨" and 글(p),
        "글머리": lambda p: 형식(p)[1] == "bullet" and "w:hanging=" not in p,
        "내어쓰기": lambda p: 형식(p)[1] == "bullet" and "w:hanging=" in p,
        "그림": lambda p: "<w:drawing>" in p and not 글(p),
        "그림제목": lambda p: 글(p).startswith("[그림"),
    }
    견본: dict[str, str] = {}
    for 이름, 맞나 in 조건.items():
        무리 = collections.OrderedDict()
        for p in 단락들:
            if 맞나(p):
                무리.setdefault(_서식(p), []).append(p)
        if not 무리:
            raise SystemExit(f"견본 없음: {이름}")
        견본[이름] = max(무리.values(), key=len)[0]
    견본["소제목_abstract"] = 형식(견본["소제목"])[0]
    # 1차는 글 조각 없는 빈 단락으로 장 · 절 간격을 낸다 — 자리마다 크기가 달라 셋을 따로 뽑는다
    def 빈(p):
        return not 글(p) and "<w:drawing>" not in p
    k장 = next(k for k, p in enumerate(단락들) if 조건["장"](p))
    k절 = next(k for k, p in enumerate(단락들) if k > 1 and 조건["절"](p) and 빈(단락들[k - 1])
               and not 빈(단락들[k - 2]) and not 조건["장"](단락들[k - 2]))
    for 이름, p in (("빈줄_장앞", 단락들[k장 - 1]), ("빈줄_장뒤", 단락들[k장 + 1]), ("빈줄_절앞", 단락들[k절 - 1])):
        if not 빈(p):
            raise SystemExit(f"견본 없음: {이름}")
        견본[이름] = p
    견본["표"] = next(t for t in 표들 if 글(t).startswith("구성 요소"))
    return 견본


if __name__ == "__main__":
    json.dump(뽑기(Path(sys.argv[1])), open(sys.argv[2], "w", encoding="utf8"), ensure_ascii=False, indent=1)
