import sys
from common import *
import sim, rules, feat, bisect
names = TUNE if sys.argv[1] == "TUNE" else HOLD
R = []
for nm in names:
    S, F, presses, viol, runs = rules.ctx(nm)
    rule = rules.Dwell(0.0)
    fires, filled = sim.run(nm, rule, F, (S, presses, viol, runs))
    res, _ = rules.score(S, F, presses, viol, runs, fires)
    term = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
    true = set()
    for p in viol:
        b = [x for x in fires if x[2] < p["t"]]
        if b:
            x = b[-1]
            k = bisect.bisect_right(term, x[2])
            if (term[k] if k < len(term) else 1e30) >= p["t"] and x[3] == p["button"]:
                true.add(x[:2])
    ids = MC.normal_run_ids(S, runs)
    nr = [r for r in runs if r["i"] in ids and r["end"] != "미완"]
    vt = [(p["t_at"], p["button"]) for p in viol]
    for x in fires:
        i = x[0]
        f = F[i]
        ft = feat.tip_feats(F, i, x[3])
        lab = "TRUE" if x[:2] in true else ("viol_late" if any(b == x[3] and 0 <= ta - x[1] <= 2000 for ta, b in vt) else
               ("NORM" if any(r["t0"] <= x[2] <= r["t1"] for r in nr) else "other"))
        # 체류 시작(링 예열 포함) 뒤 경과 · 들어오기 직전 구역
        j = i
        while j > 0 and filled[j - 1] == x[3]:
            j -= 1
        R.append(dict(lab=lab, sess=nm[:15], roi=x[3], exp=f["exp"], el=(f["t"] - F[j]["t"]) / 1000,
                      came=filled[j - 1] if j > 0 else None, held=f["roi"] != x[3], **ft,
                      nxt_in=sum(1 for k in range(i + 1, min(len(F), i + 4)) if F[k]["roi"] == x[3] and F[k]["lv"] == 2)))
for lab in ("TRUE", "NORM", "other", "viol_late"):
    D = [r for r in R if r["lab"] == lab]
    print(f"== {lab} n={len(D)}")
    for key in ("speed", "toward", "depth", "score", "el"):
        v = [r[key] for r in D if r[key] is not None]
        if v:
            print(f"   {key}: n={len(v)} p10={pq(v,.1):.2f} p25={pq(v,.25):.2f} med={med(v):.2f} p75={pq(v,.75):.2f} p90={pq(v,.9):.2f}")
    c = {}
    for r in D:
        k = (r["came"] or "-") + ">" + r["roi"] + "(exp " + r["exp"] + ")"
        c[k] = c.get(k, 0) + 1
    print("   경로:", sorted(c.items(), key=lambda z: -z[1])[:12])
    print("   held:", sum(1 for r in D if r["held"]), " 다음3프레임 안쪽 계속:", [r["nxt_in"] for r in D][:40])
