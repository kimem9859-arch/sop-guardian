"""대응표대로 파이1 안의 작업 자리로 복사한다(rsync · 파이2 원본은 pi2: 에서). --실행 이 없으면 명령만 보인다.
이미 자리에 있는 파일은 덮어쓰지 않는다(가려 둔 사본을 원본으로 되돌리지 않기 위해 — 2026-12-01 실제로 되덮은 적이 있다).
드라이브로 올리는 일은 이 도구가 하지 않는다(작업 자리에서 걷고 묶은 뒤 rclone)."""
import argparse, json, shlex, subprocess, sys, tempfile
from collections import defaultdict


자리 = {"깃허브": "/home/pi/SOP가디언", "드라이브": "/home/pi/정리작업/드라이브자리"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("대응표"); ap.add_argument("--갈곳", required=True, choices=list(자리))
    ap.add_argument("--대상", help="파이1 안의 작업 자리 (기본 = 깃허브 ~/SOP가디언 · 드라이브 ~/정리작업/드라이브자리)")
    ap.add_argument("--실행", action="store_true")
    a = ap.parse_args()
    대상 = a.대상 or 자리[a.갈곳]
    묶음 = defaultdict(list)
    for l in open(a.대응표, encoding="utf-8"):
        e = json.loads(l)
        if e["갈곳"] == a.갈곳:
            묶음[(e["기기"], e["원본기준"], e["새자리"])].append(e["상대"])
    실패 = 0
    for (기기, 기준, 새자리), 상대들 in sorted(묶음.items()):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as t:
            t.write("".join(x + "\0" for x in 상대들))
        src = f"{기준}/" if 기기 == "파이1" else (f"pi2:{기준}/" if 기기 == "파이2" else f"wsl-train:{기준}/")
        명령 = ["rsync", "-a", "--ignore-existing", "--no-specials", "--no-devices", "-i", "--mkpath", "--from0", f"--files-from={t.name}", src, f"{대상}/{새자리}/"]
        print(f"{len(상대들)}개: " + " ".join(shlex.quote(x) for x in 명령))
        if a.실행:
            r = subprocess.run(명령, capture_output=True, text=True)
            for 줄 in r.stdout.splitlines():
                print("  " + 줄)
            if r.returncode:
                print(f"실패({r.returncode}): {r.stderr.strip()[-500:]}"); 실패 += 1
    sys.exit(1 if 실패 else 0)


if __name__ == "__main__":
    main()
