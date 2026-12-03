"""계획서 드라이런 — 계획서의 교체·추가·새 파일 지시와 Run 명령을 복사본에 순서대로 적용·실행한다."""
import os, re, shutil, subprocess, sys
PLAN = sys.argv[1]; ROOT = sys.argv[2]           # ROOT = 복사본 루트(그 아래 Rpi5/)
only = set(int(x) for x in sys.argv[3].split(",")) if len(sys.argv) > 3 else None
REAL = "/home/pi/sop-project/"
text = open(PLAN, encoding="utf-8").read()
tasks = re.split(r"\n### Task (\d+):", text)
def path(p): return os.path.join(ROOT, p)
def apply(kind, p, blocks):
    f = path(p)
    if kind == "new":
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w", encoding="utf-8").write(blocks[0]); return
    s = open(f, encoding="utf-8").read()
    if kind == "rep":
        n = s.count(blocks[0])
        if n != 1: raise SystemExit(f"❌ rep 원문 {n}곳: {p}\n{blocks[0][:120]}")
        s = s.replace(blocks[0], blocks[1])
    elif kind == "add":
        a = '\n\nif __name__ == "__main__":'
        if s.count(a) != 1: raise SystemExit(f"❌ add 위치 {s.count(a)}곳: {p}")
        s = s.replace(a, "\n\n" + blocks[0].rstrip("\n") + a)
    open(f, "w", encoding="utf-8").write(s)
RESULTS = []
tok = re.compile(r"<!-- (rep|add|new): (\S+) -->\s*\n```[a-z]*\n(.*?)```(?:\s*\n```[a-z]*\n(.*?)```)?|Run:\s*`([^`]+)`|Run:\s*\n```bash\n(.*?)```", re.S)
for i in range(1, len(tasks), 2):
    n = int(tasks[i]); body = tasks[i + 1]
    if only and n not in only: continue
    print(f"\n######## Task {n}")
    for m in tok.finditer(body):
        if m.group(1):
            blocks = [m.group(3)] + ([m.group(4)] if m.group(4) is not None else [])
            apply(m.group(1), m.group(2), blocks)
            print(f"  [{m.group(1)}] {m.group(2)}")
        else:
            cmd = (m.group(5) or m.group(6)).replace(REAL, ROOT + "/")
            print(f"  $ {cmd[:110]}")
            r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=1800)
            out = (r.stdout + r.stderr).rstrip()
            print("\n".join("    | " + l for l in out.splitlines()[-25:]))
            # 바로 뒤 Expected 와 비교(복사본 경로 → 실제 경로 · 「(0.00Xs)」 실행 시간 무시)
            em = re.match(r"\s*Expected:\s*(?:`([^`\n]+)`|\n```\n(.*?)```)", body[m.end():], re.S)
            if em:
                norm = lambda t: [re.sub(r" \(\d+\.\d+s\)", "", l).rstrip()
                                  for l in t.replace(ROOT + "/", REAL).strip("\n").splitlines()]
                want = norm(em.group(1) or em.group(2))
                got = norm(out)
                print("  ✔ Expected 일치" if want == got else
                      "  ✘ Expected 불일치\n" + "\n".join("      기대 " + l for l in want)
                      + "\n" + "\n".join("      실제 " + l for l in got[-len(want)-3:]))
                RESULTS.append(want == got)
print(f"\n== Expected 일치 {sum(RESULTS)}/{len(RESULTS)}")
