"""태스크 하나 실행 — 계획서 지시 적용·Run·Expected 비교(plan_dryrun) → 전부 일치할 때만 계획서의 커밋 블록 실행 → ledger 한 줄."""
import os, re, subprocess, sys
W = os.path.dirname(os.path.abspath(__file__))
PLAN = "/home/pi/sop-project/docs/superpowers/plans/2026-09-25-런타임문제수정-3-인식인터락음성.md"
n = int(sys.argv[1])
rpi = "/home/pi/sop-project/Rpi5"
base = subprocess.check_output(["git", "-C", rpi, "rev-parse", "--short=7", "HEAD"], text=True).strip()
log = f"{W}/task-{n}.log"
with open(log, "w") as f:
    subprocess.run(["python3", f"{W}/plan_dryrun.py", PLAN, "/home/pi/sop-project", str(n)], stdout=f, stderr=subprocess.STDOUT)
out = open(log, encoding="utf-8").read()
print(out[-3000:])
m = re.search(r"== Expected 일치 (\d+)/(\d+)", out)
if not m or m.group(1) != m.group(2) or "❌ rep" in out or "❌ add" in out:
    sys.exit(f"🛑 Task {n}: Expected 불일치 또는 적용 실패 — 커밋하지 않는다 ({log})")
text = open(PLAN, encoding="utf-8").read()
body = re.split(r"\n### Task (\d+):", text)
body = dict(zip(map(int, body[1::2]), body[2::2]))[n]
blocks = [b for b in re.findall(r"```bash\n(.*?)```", body, re.S) if "git commit" in b]
for b in blocks:
    r = subprocess.run(["bash", "-c", b], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip()[-600:])
    if r.returncode != 0:
        sys.exit(f"🛑 Task {n}: 커밋 실패 rc={r.returncode}")
head = subprocess.check_output(["git", "-C", rpi, "rev-parse", "--short=7", "HEAD"], text=True).strip()
line = f"Task {n}: complete (commits {base}..{head}, tests: 계획서 Run {m.group(1)}개 → Expected {m.group(1)}/{m.group(2)} 일치 · 로그 task-{n}.log)"
open(f"{W}/progress.md", "a", encoding="utf-8").write(line + "\n")
print("ledger:", line)
