"""원고 안에서 서로 다른 절에 비슷한 문장이 있는지 후보를 뽑는다(D13). 판정은 사람이 한다.

사용: python 도구/검사_중복.py <원고.md> [--기준 0.6]
      python 도구/검사_중복.py <작업본.html> --형식 html  ← 장(section.slide[data-id])끼리 비교(제작설계서)
출력 = 비슷한 정도가 높은 순서로 「점수 · 앞 절(줄) · 문장 · 뒤 절(줄) · 문장」. 종료 코드 0(후보는 판정 재료다).
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from 원고 import 읽기  # noqa: E402


def 문장들(원고글: str) -> list[tuple[str, int, str]]:
    _, 블록들 = 읽기(원고글)
    절, out = "(앞)", []
    for b in 블록들:
        if b.종류 == "절":
            절 = b.글
            continue
        글들 = [c for 행 in b.행 for c in 행 if c not in ("^", "<")] if b.종류 == "표" else [b.글]
        for t in 글들:
            for s in re.split(r"(?<=[.다함임음])\s+| / ", t):
                s = re.sub(r"\s+", " ", s).strip()
                if len(s) >= 12:
                    out.append((절, b.줄, s))
    return out


_블록 = {"p", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "div", "figcaption", "dt", "dd", "pre"}


def 문장들_html(html글: str) -> list[tuple[str, int, str]]:
    """장(section.slide[data-id])마다 안쪽 블록이 없는 블록의 글을 문장으로 — (장 번호, 0, 문장)."""
    from lxml import html as lh
    out = []
    for 장 in lh.fromstring(html글).xpath("//section[contains(concat(' ', normalize-space(@class), ' '), ' slide ')][@data-id]"):
        for el in 장.iter():
            if not isinstance(el.tag, str) or el.tag not in _블록:
                continue
            if any(isinstance(d.tag, str) and d.tag in _블록 for d in el.iterdescendants()):
                continue
            for s in re.split(r"(?<=[.다함임음])\s+| / ", el.text_content()):
                s = re.sub(r"\s+", " ", s).strip()
                if len(s) >= 12:
                    out.append((장.get("data-id"), 0, s))
    return out


def 후보(원고글: str, 기준: float = 0.6, 형식: str = "절"):
    문장 = 문장들_html(원고글) if 형식 == "html" else 문장들(원고글)
    결과 = []
    for i in range(len(문장)):
        for j in range(i + 1, len(문장)):
            (a절, a줄, a), (b절, b줄, b) = 문장[i], 문장[j]
            if a절 == b절:
                continue
            m = difflib.SequenceMatcher(None, a, b, autojunk=False)
            if m.quick_ratio() < 기준:
                continue
            r = m.ratio()
            if r >= 기준:
                결과.append((round(r, 2), a절, a줄, a, b절, b줄, b))
    return sorted(결과, reverse=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("원고", type=Path)
    a.add_argument("--기준", type=float, default=0.6)
    a.add_argument("--형식", choices=["절", "html"], default="절")
    o = a.parse_args()
    r = 후보(o.원고.read_text("utf8"), o.기준, o.형식)
    for 점수, a절, a줄, a, b절, b줄, b in r:
        print(f"{점수}  [{a절} · {a줄}줄] {a}\n      [{b절} · {b줄}줄] {b}")
    print(f"후보 {len(r)}쌍(기준 {o.기준})")
