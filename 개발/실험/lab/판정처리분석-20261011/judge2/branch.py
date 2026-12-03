import sys, bisect, collections, statistics as st
import newrule as N, rules as R, sim
from common import *

def per_viol(names, sc, mode="b"):
    out = []
    for nm in names:
        S, F, presses, viol, runs = R.ctx(nm)
        G = R.retime(S, N.annotate(F), sc)
        rule = N.Decel(mode)
        fires, _ = sim.run(nm, rule, G, (S, presses, viol, runs))
        term = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
        tats = sorted(p["t_at"] for p in presses)
        for p in viol:
            b = p["button"]
            row = {"sess": nm, "btn": b}
            before = [x for x in fires if x[2] < p["t"]]
            hit = None
            if before:
                x = before[-1]
                k = bisect.bisect_right(term, x[2])
                if (term[k] if k < len(term) else 1e18) >= p["t"] and x[3] == b:
                    hit = rule.br[x[1]]
            j = bisect.bisect_left(tats, p["t_at"])
            lo = max(tats[j - 1] if j > 0 else -1e18, p["t_at"] - 3000)
            W = [g for g in G if lo < g["t"] < p["t_at"] and g["roi"] == b and not g["off"]]
            Win = [g for g in W if g["lv"] == 2]
            row["recv"], row["proc"] = len(W), sum(1 for g in W if g["tg"] < p["t"])
            row["recv_in"], row["proc_in"] = len(Win), sum(1 for g in Win if g["tg"] < p["t"])
            # 다가오던 속도 — 처음 안쪽 프레임(받은 기준)
            e = Win[0] if Win else None
            a = e["appr_" + mode] if e else None
            row["appr"] = ("안쪽없음" if e is None else "앞장<2" if a is None and e["npre"] < 2 else
                           "상자없음" if a is None else "멀어짐/0" if a <= 0 else "앎")
            rat = [g["in_" + mode] / a for g in Win[1:] if a and a > 0 and g.get("in_" + mode) is not None]
            row["minratio"] = min(rat) if rat else None
            if hit:
                row["cat"] = {1: "1 오입력직전", 3: "3 머무름", 4: "4 판단불가→3"}[hit]
            elif row["recv"] == 0:
                row["cat"] = "못 봄(구역 프레임 0)"
            elif row["proc"] == 0 or (row["recv_in"] > 0 and row["proc_in"] == 0):
                row["cat"] = "처리 지연으로 늦음"
            elif row["recv_in"] == 0:
                row["cat"] = "링만(안쪽 0)"
            else:
                row["cat"] = "안쪽 처리됐으나 조건 미충족"
            out.append(row)
    return out

if __name__ == "__main__":
    for g, names in (("조정", TUNE), ("홀드", HOLD)):
        for sc in (1.0, 0.5):
            rows = per_viol(names, sc)
            print("##", g, "x", sc, "n", len(rows))
            print("  갈래", collections.Counter(r["cat"] for r in rows).most_common())
            if sc == 1.0:
                print("  다가오던 속도", collections.Counter(r["appr"] for r in rows).most_common())
                mr = [r["minratio"] for r in rows if r["minratio"] is not None]
                print("  안쪽 2장 이상+속도앎 n", len(mr), "최소비 ≤0.5:", sum(1 for x in mr if x <= 0.5), "중앙", round(st.median(mr), 2) if mr else None)
                print("  미충족 세부", collections.Counter((r["appr"], r["proc_in"]) for r in rows if r["cat"].startswith("안쪽")).most_common())
