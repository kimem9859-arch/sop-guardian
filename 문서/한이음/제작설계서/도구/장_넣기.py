"""새 장 조각을 정한 자리에 끼워 넣고 장 번호를 S01 부터 다시 매긴다.

쓰는 법(hanium-장려상/ 에서):
  .venv/bin/python 제작설계서/도구/장_넣기.py 작업본/새장/N1.html:S01 작업본/새장/N2.html:N1 작업본/새장/N3.html:S31 [--해 보기]
- 「파일:뒤에_올_장」 — 뒤에 올 장은 지금 번호(S01) 또는 앞서 넣은 새 장 이름(N1).
- 장 파일을 임시 이름으로 옮긴 뒤 새 번호로 바꾸므로 번호가 겹쳐도 안전하다. 새 장 원본은 지운다.
- 조각 본문 · 주석에 「S27」 같은 장 번호가 적혀 있으면 새 번호로 함께 바꾼다(「발표 27」 같은 다른 번호는 건드리지 않음).
- --해 보기 = 바꿀 차례만 찍고 파일은 그대로.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

J = Path(__file__).resolve().parents[1]
장_폴더 = J / "작업본" / "장"
번호꼴 = re.compile(r"\bS(\d{2})\b")


def 차례(넣기: list[tuple[Path, str]]) -> list[tuple[str, Path]]:
    """[(이름, 파일)] — 이름 = 지금 번호(S01) 또는 새 장 이름(N1)."""
    지금 = sorted(장_폴더.glob("S*.html"), key=lambda p: int(p.stem[1:]))
    줄 = [(p.stem, p) for p in 지금]
    for 파일, 뒤 in 넣기:
        자리 = next((i for i, (이름, _) in enumerate(줄) if 이름 == 뒤), None)
        if 자리 is None:
            raise SystemExit(f"🔴 「{뒤}」 장이 없다")
        줄.insert(자리 + 1, (파일.stem, 파일))
    return 줄


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("넣기", nargs="+", help="파일:뒤에_올_장")
    ap.add_argument("--해-보기", dest="해보기", action="store_true")
    a = ap.parse_args(argv)
    넣기 = []
    for x in a.넣기:
        f, _, 뒤 = x.rpartition(":")
        p = (J / f) if not Path(f).is_absolute() else Path(f)
        if not p.exists():
            raise SystemExit(f"🔴 {p} 없음")
        넣기.append((p, 뒤))
    줄 = 차례(넣기)
    새번호 = {이름: f"S{i:02d}" for i, (이름, _) in enumerate(줄, 1)}
    for 이름, p in 줄:
        if 이름 != 새번호[이름]:
            print(f"{이름} → {새번호[이름]}")
    if a.해보기:
        return 0
    옛번호 = {이름: 새 for 이름, 새 in 새번호.items() if 이름.startswith("S")}
    임시 = 장_폴더 / "_옮기는중"
    임시.mkdir(exist_ok=True)
    for 이름, p in 줄:
        글 = p.read_text(encoding="utf-8")
        글 = 번호꼴.sub(lambda m: 옛번호.get(m.group(0), m.group(0)), 글)
        (임시 / f"{새번호[이름]}.html").write_text(글, encoding="utf-8")
    for p in 장_폴더.glob("S*.html"):
        p.unlink()
    for p in 임시.glob("S*.html"):
        p.replace(장_폴더 / p.name)
    임시.rmdir()
    for 파일, _ in 넣기:
        파일.unlink(missing_ok=True)
    print(f"장 {len(줄)}개로 다시 매김")
    return 0


if __name__ == "__main__":
    sys.exit(main())
