#!/usr/bin/env python3
"""이번 회차(2026-10-09)에 Claude 가 바꾼 곳만 빨간 글자로 칠한 확인용 판 — 출력/ 은 그대로, 변경표시/ 에 따로.

  python3 변경표시.py      → 변경표시/*.hwp (+ 합치기.py 로 합본)
바뀐 곳: 사용자 요청 「❌·❓ 10곳을 고칠 말대로」 · 「15주차 3D 프린팅 외주 요청을 팀원 역할로」 · 「자소서를 역량·경험 중심으로」.
사용자가 직접 고친 곳(1학기-1주차 배운 기술 · 1학기-3주차 「부품의」)은 칠하지 않는다.
"""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from 검토표시 import paint  # noqa: E402
from 만들기 import week_label  # noqa: E402

OUT, DST = HERE / "출력", HERE / "변경표시"
# 원고 번호: 바뀐 키(전체를 칠함) — 자소서는 18주 전부
CHANGED = {
    1: ["사용장비", "협업방식", "역할분담", "협업설명"],
    3: ["사용장비", "문제.해결", "문제.결과", "문제설명", "미완료", "결과설명", "배운설명"],
    9: ["사용SW"],
    15: ["사용장비"],
    18: ["협업설명", "본인기여", "다음계획.0"],
}


def values(spec, key):
    k, _, sub = key.partition(".")
    v = spec[k]
    if isinstance(v, dict):
        return [v[sub]]
    if isinstance(v, list):
        return [v[int(sub)]] if sub else v
    return [v]


def main():
    DST.mkdir(exist_ok=True)
    for f in DST.glob("*.hwp"):
        f.unlink()
    plan, rows = {}, []
    for n in range(1, 19):
        spec = json.loads((HERE / "원고" / f"{n:02d}주차.json").read_text(encoding="utf-8"))
        day = date(*map(int, spec["날짜"].replace(" ", "").rstrip(".").split(".")))
        stem = f"{day:%Y.%m.%d}_{week_label(day)}"
        marks = []
        for key in CHANGED.get(n, []) + ["자소서"]:
            for v in values(spec, key):
                marks.append((v, v))
                rows.append(f"{stem}\t{key}\t{v}\n")
        plan[stem] = marks
    for f in sorted(OUT.glob("2026.*_수행일지.hwp")):
        stem = f.name.replace("_수행일지.hwp", "")
        if plan.get(stem):
            missed = paint(f, DST / f.name, plan[stem])
            print(f"{stem}: {len(plan[stem])}곳" + (f" · 못 찾음 {missed}" if missed else ""))
        else:
            shutil.copy(f, DST / f.name)
    (DST / "변경목록.tsv").write_text("".join(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
