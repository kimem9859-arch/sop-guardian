"""장 조각(작업본/장/Snn.html) → 작업본/index.html + 원고.md(장 목록).

쓰는 법(hanium-장려상/ 에서): .venv/bin/python 제작설계서/도구/모으기.py [--장 S19-S36 --이름 A2]
- --장 · --이름 을 주면 그 범위만 작업본/index-<이름>.html 로 모은다(원고.md 는 쓰지 않음) — 여럿이 나눠 고칠 때 서로 덮어쓰지 않게.
- 조각 맨 앞 주석에 「제목 · 구분 · 산출물 · 질문 · 출처 · 1차」 를 적는다. 몸은 그 뒤 HTML.
- 구분이 본문이면 머리 띠(양식 장 2~3 모양) · 로고 · 쪽 번호 · 본문 칸을 씌운다. 표지 · 끝은 몸을 그대로 둔다.
- 원고.md 는 이 스크립트가 만든다(손으로 고치지 않음) — 검사.py ④ 원고 대조 · 장 목록 · 출처 추적용.
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

J = Path(__file__).resolve().parents[1]
장_폴더 = J / "작업본" / "장"
머리 = re.compile(r"\A\s*<!--(.*?)-->\s*", re.S)
칸 = ("제목", "구분", "산출물", "질문", "출처", "1차")


def 읽기(p: Path) -> dict:
    글 = p.read_text(encoding="utf-8")
    m = 머리.match(글)
    if not m:
        raise SystemExit(f"🔴 {p.name}: 맨 앞 주석(제목 · 구분 …)이 없다")
    meta = {"id": p.stem, "몸": 글[m.end():].strip()}
    for 줄 in m.group(1).strip().splitlines():
        k, _, v = 줄.partition(":")
        if k.strip() in 칸:
            meta[k.strip()] = v.strip()
    for k in ("제목", "구분"):
        if not meta.get(k):
            raise SystemExit(f"🔴 {p.name}: 「{k}」 칸이 비었다")
    return meta


def 장_html(m: dict) -> str:
    if m["구분"] in ("표지", "끝"):
        return (f'<section class="slide" data-id="{m["id"]}" data-kind="{m["구분"]}">\n'
                f'{m["몸"]}\n<img class="logo" src="../틀/자산/한이음로고.png" alt="">\n</section>')
    return (f'<section class="slide" data-id="{m["id"]}" data-kind="{m["구분"]}">\n'
            '<div class="hd-arc deco"></div>\n'
            f'<div class="hd"><div class="band"><span class="band-line"></span><h2 class="slide-title">{html.escape(m["제목"])}</h2></div>'
            '<span class="hd-rule"></span><img class="hd-end" src="../틀/자산/선끝장식.png" alt=""></div>\n'
            '<img class="logo" src="../틀/자산/한이음로고.png" alt="">\n'
            f'<div class="slide-body">\n{m["몸"]}\n</div>\n<span class="page-num cite"></span>\n</section>')


def 모으기(범위: tuple[int, int] | None = None, 이름: str | None = None) -> tuple[int, Path, Path | None]:
    조각 = sorted(장_폴더.glob("S*.html"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
    if 범위:
        조각 = [p for p in 조각 if 범위[0] <= int(re.sub(r"\D", "", p.stem)) <= 범위[1]]
    장들 = [읽기(p) for p in 조각]
    본문 = "\n\n".join(장_html(m) for m in 장들)
    index = J / "작업본" / (f"index-{이름}.html" if 이름 else "index.html")
    index.write_text(
        '<!doctype html>\n<html lang="ko"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>제작설계서</title>\n'
        '<link rel="stylesheet" href="../틀/제작설계서.css">\n'
        '<style>.slide-title::before{content:"| "}</style>\n'
        f'</head><body>\n<div class="stage">\n{본문}\n</div>\n'
        '<script src="../../도구/발표덱/틀/동작.js"></script>\n</body></html>\n', encoding="utf-8")
    if 이름:
        return len(장들), index, None
    원고 = J / "원고.md"
    줄 = ["# 장려상 제작설계서 — 장 목록(모으기.py 가 작업본/장/ 조각에서 만듦 · 손으로 고치지 않음)", "",
         "> 화면 글의 정본 = `작업본/장/Snn.html` · 출처 꼬리표 = [사실 …] 개발보고서 사실 장부 · [코드 D/…] Rpi5/Demo · [발표 n] 학과 발표 10/14 판 쪽 · [개발보고서 …] 원고 절", ""]
    for m in 장들:
        줄 += [f"## {m['id']} · {m['제목']}", f"- 구분: {m['구분']}"]
        for k in ("산출물", "질문", "출처", "1차"):
            if m.get(k):
                줄.append(f"- {k}: {m[k]}")
        줄.append("")
    원고.write_text("\n".join(줄), encoding="utf-8")
    return len(장들), index, 원고


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--장", help="S19-S36 꼴 범위")
    ap.add_argument("--이름", help="index-<이름>.html 로 따로 모음")
    a = ap.parse_args()
    범위 = tuple(int(x.strip().lstrip("Ss")) for x in a.장.split("-")) if a.장 else None
    n, i, w = 모으기(범위, a.이름)
    print(f"장 {n}개 → {i} · {w}")
    sys.exit(0)
