#!/usr/bin/env python3
"""교정.tsv 를 원본 HWP 에 차례로 치환한다 — 사진·배치는 그대로(rhwp replace-text).

쓰는 법: python3 교정적용.py <원본.hwp> <출력.hwp>
찾을 글자가 0건이면 멈춘다(교정 목록과 원본이 어긋났다는 뜻).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RHWP = str(Path.home() / ".local/bin/rhwp")
TSV = Path(__file__).resolve().parent / "교정.tsv"


def main(src, dst):
    rules = [ln.split("\t") for ln in TSV.read_text(encoding="utf-8").splitlines()
             if ln and not ln.startswith("#")]
    with tempfile.TemporaryDirectory() as tmp:
        cur = Path(tmp) / "s0.hwp"
        shutil.copy(src, cur)
        for i, (find, rep) in enumerate(rules, 1):
            nxt = Path(tmp) / f"s{i}.hwp"
            r = subprocess.run([RHWP, "edit", "replace-text", str(cur), "--find", find,
                                "--replace", rep, "-o", str(nxt), "--json"],
                               capture_output=True, text=True)
            n = json.loads(r.stdout).get("replacedCount") if r.stdout.strip().startswith("{") else None
            if r.returncode != 0 or not nxt.exists():
                sys.exit(f"[{i}] 0건 또는 실패: {find!r}\n{r.stdout}{r.stderr}")
            print(f"[{i:02d}] {n}건  {find[:40]!r}")
            cur.unlink()
            cur = nxt
        shutil.copy(cur, dst)


if __name__ == "__main__":
    main(*sys.argv[1:3])
