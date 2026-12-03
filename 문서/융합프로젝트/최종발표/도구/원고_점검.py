"""결과 중심 개정(설계서 §10) 원고 점검 — 장 순서 · 배치 반복 · 옛 측정값 · ○○ 자리 대조.

실행(최종발표/ 에서): .venv/bin/python 도구/원고_점검.py 원고-결과중심.md [--화면 작업본-결과중심/index.html]
종료 코드 0 = 문제 없음.
"""
from __future__ import annotations

import argparse
import html as 문자
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import 검사  # noqa: E402

# 설계서 §16 — 개요 합침 · 기능 영상 Ⅱ 맨 끝 · 모델 학습 부록 + 실험 비교 장 · 부록 순서 정리(2026-10-12) · 본문 28장 + 부록 16장 순서(2026-10-13 모델 학습은 부록 그대로 · 사용자)(2026-10-13 측정 조건 · 설정값 장 더함)(2026-10-13 Thank you 넣음 · 수행 · 지원 뺌)(2026-10-13 개발 방식 한 장 → 줄이기 전 두 장 S49 하네스 · S61 개발 절차 · 사용자)
장_순서 = ["S01", "S02", "S03", "S04", "S05", "S07", "S06", "S09", "S41", "S42", "S12", "S17", "S13", "S18",
          "S44", "S45", "S53", "S47", "S46", "S15", "S54", "S23", "S48", "S55", "S50", "S51", "S58", "S35", "S10",
          "S36", "S59", "S38", "S56", "S52", "S57", "S37", "S60", "S27", "S28", "S29", "S49", "S61", "S33", "S32", "S40"]
# 설계서 §20 — 본선판(교내 캡스톤 · 5분) 본문 10장 · 부록 없음(2026-10-16 · 10장 = 사용자 2026-10-17 「10페이지에 맞게」)
본선_순서 = ["S02", "S62", "S09", "S12", "S63", "S44", "S54", "S47", "S64", "S58"]
판_순서 = {"학과": 장_순서, "본선": 본선_순서}
# 개정 전 화면 · 대본에 있던 측정값(설계서 §10-1 — 넣지 않는다) · 노출 9.02 ms 는 설정값이라 없음
옛_측정값 = ["18.6", "5.45", "22.56", "+41%", "+61%", "1.65배", "약 11 ms", "37건", "14%", "57%", "94%",
           "4.47", "86%", "83%"]
집계_장 = {"S33"}  # Claude Code 활용 집계 — 그대로 둔다(설계서 §10-1 ④)
자리 = re.compile(r"○+(?:\.○+)*")


def 배치(장) -> str:
    for 구절 in 장["화면"]:
        m = re.search(r"\[배치: ([^\]]+)\]", 구절)
        if m:
            return re.sub(r"\s+", " ", m[1]).strip()
    return ""


def 배치_반복(장들) -> list[str]:
    return [f"{a['id']}→{b['id']}: {배치(a)}" for a, b in zip(장들, 장들[1:])
            if a["구분"] == b["구분"] == "본문" and 배치(a) and 배치(a) == 배치(b)]


def 대본들(원고_글) -> dict[str, str]:
    out, 지금 = {}, None
    for 줄 in 원고_글.splitlines():
        m = re.match(r"^## (S\d+) · ", 줄)
        if m:
            지금 = m[1]
        elif 지금 and 줄.startswith("- 대본:"):
            out[지금] = 줄
    return out


def 옛_측정값_잔여(장들, 원고_글) -> list[str]:
    대본 = 대본들(원고_글)
    문제 = []
    for 장 in 장들:
        if 장["id"] in 집계_장:
            continue
        for 값 in 옛_측정값:
            if any(값 in 구절 for 구절 in 장["화면"]):
                문제.append(f"{장['id']} 화면: {값}")
            if 값 in 대본.get(장["id"], ""):
                문제.append(f"{장['id']} 대본: {값}")
    return 문제


def 화면_글(html_글) -> dict[str, str]:
    out = {}
    for m in re.finditer(r'<section[^>]*data-id="(S\d+)"[^>]*>(.*?)</section>', html_글, re.S):
        out[m[1]] = 문자.unescape(re.sub(r"<[^>]+>", " ", m[2]))
    return out


def 자리_대조(장들, html_글) -> list[str]:
    화면 = 화면_글(html_글)
    문제 = []
    for 장 in 장들:
        원고_수 = sum(len(자리.findall(구절)) for 구절 in 장["화면"])
        화면_수 = len(자리.findall(화면.get(장["id"], "")))
        if 원고_수 != 화면_수:
            문제.append(f"{장['id']}: 원고 {원고_수} · 화면 {화면_수}")
    return 문제


def 점검(원고, html=None, 장_순서=None, 판="학과") -> dict:
    장_순서 = 판_순서[판] if 장_순서 is None else 장_순서
    원고_글 = Path(원고).read_text(encoding="utf-8")
    장들 = 검사.원고_읽기(원고)
    ids = [장["id"] for 장 in 장들]
    항목 = {"순서": [] if ids == list(장_순서) else [f"{판}판 장 순서와 다름: {ids}"],
          "배치반복": 배치_반복(장들),
          "옛측정값": 옛_측정값_잔여(장들, 원고_글),
          "자리대조": 자리_대조(장들, Path(html).read_text(encoding="utf-8")) if html else []}
    return {"항목": 항목, "통과": not any(항목.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("원고")
    ap.add_argument("--화면")
    ap.add_argument("--판", choices=list(판_순서), default="학과")
    a = ap.parse_args(argv)
    r = 점검(a.원고, a.화면, 판=a.판)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["통과"] else 1


if __name__ == "__main__":
    sys.exit(main())
