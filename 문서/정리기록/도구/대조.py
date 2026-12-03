"""대응표의 기대 md5 와 파이1 작업 자리의 실제 md5 를 맞댄다 — 같음 · 다름 · 빠짐.
드라이브에 올린 뒤의 대조는 rclone check 로 한다(묶음 파일은 묶음 목록과 맞댄다)."""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from 목록 import 한개


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("대응표"); ap.add_argument("--갈곳", required=True, choices=["깃허브", "드라이브"])
    ap.add_argument("--대상", help="파이1 안의 작업 자리 (기본 = 깃허브 ~/SOP가디언 · 드라이브 ~/정리작업/드라이브자리)")
    ap.add_argument("--걷기기록")
    a = ap.parse_args()
    기대 = {}
    for l in open(a.대응표, encoding="utf-8"):
        e = json.loads(l)
        if e["갈곳"] == a.갈곳:
            기대[e["새경로"]] = e["md5"]
    if a.걷기기록:
        for l in open(a.걷기기록, encoding="utf-8"):
            r = json.loads(l)
            if r["경로"] in 기대:
                기대[r["경로"]] = r["새md5"]
    대상 = a.대상 or {"깃허브": "/home/pi/SOP가디언", "드라이브": "/home/pi/정리작업/드라이브자리"}[a.갈곳]
    실제 = {}
    for p in 기대:
        x = 한개(Path(os.path.expanduser(대상)), p)
        실제[p] = x["md5"] if x["종류"] != "없음" else None
    다름 = [p for p in 기대 if 실제.get(p) and 실제[p] != 기대[p]]
    빠짐 = [p for p in 기대 if not 실제.get(p)]
    print(f"같음 {len(기대) - len(다름) - len(빠짐)} · 다름 {len(다름)} · 빠짐 {len(빠짐)}")
    for p in 다름[:20]:
        print(f"  다름: {p}")
    for p in 빠짐[:20]:
        print(f"  빠짐: {p}")
    sys.exit(1 if 다름 or 빠짐 else 0)


if __name__ == "__main__":
    main()
