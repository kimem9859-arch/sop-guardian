import collections, types, bisect, math
import a123 as A, rules as R, entry as E, branch as B, newrule as N, sim
from common import *

SC = 0.66
def cats(nm):
    B.N = types.SimpleNamespace(annotate=E.annotate, Decel=lambda mode: E.EntryDecel(mode))
    return [r["cat"] for r in B.per_viol([nm], SC)]

for g, names in (("조정", TUNE), ("홀드", HOLD)):
    print("####", g)
    for kind in ("entry", "B"):
        X = collections.Counter(); lost = collections.Counter(); gz = collections.Counter(); a1 = collections.Counter()
        for nm in names:
            S, F, presses, viol, runs = R.ctx(nm)
            cs = cats(nm)
            out = {}
            for a1f, a2f in ((False, False), (True, False), (False, True)):
                rule = A.make(kind, a1f)
                res, fires, G = A.run1(nm, rule, SC, a2f)
                hits, passes = A.detail(nm, G, fires)
                out[(a1f, a2f)] = (hits, passes, rule, fires, G)
            h0, p0, r0, f0, G0 = out[(False, False)]
            h2, p2, r2, f2, G2 = out[(False, True)]
            h1, p1, r1, f1, G1 = out[(True, False)]
            for c, a, b in zip(cs, h0, h2):
                X[(c, "기본적중" if a else "-", "A2적중" if b else "-")] += 1
            # A2 로 놓친 위반 — 누름 직전 받은 프레임들의 실제/보정 구역
            for p, a, b in zip(viol, h0, h2):
                if a and not b:
                    W = [(F[i]["roi"], F[i]["lv"], G2[i]["roi"], G2[i]["lv"]) for i in range(len(F)) if p["t_at"] - 1500 < F[i]["t"] < p["t_at"] and F[i]["tg"] < p["t"]]
                    real_in = [w for w in W if w[0] == p["button"] and w[1] == 2]
                    lost["놓침"] += 1
                    lost["그중 실제 안쪽 장이 보정 뒤 다른 곳(밖·링·다른 버튼)"] += int(any(not (w[2] == p["button"] and w[3] == 2) for w in real_in))
            for a, b in zip(p0, p2):
                if b["w"] and not a["w"] and not a["stay"]:
                    gz["A2 새 스침경고"] += 1; gz["  그중 실제 손끝 안쪽 없음(링만)"] += int(not a["raw_in"])
            for a, b in zip(p0, p1):
                if a["stay"]: continue
                if a["w"] and not b["w"]: a1["A1이 거른 스침경고"] += 1
            for a, b in zip(h0, h1):
                if a and not b: a1["A1로 놓친 위반"] += 1
                if b and not a: a1["A1로 새로 잡은 위반"] += 1
            a1["정답 가는 길 판정(체류 수)"] += len(r1.paths)
        print(" ", kind, "A1:", dict(a1))
        print(" ", kind, "A2 놓침:", dict(lost), "| A2 헛경고:", dict(gz))
        bycat = collections.defaultdict(lambda: [0, 0, 0])
        for (c, a, b), n in X.items():
            bycat[c][0] += n; bycat[c][1] += n if a != "-" else 0; bycat[c][2] += n if b != "-" else 0
        print(" ", kind, "갈래별 [n, 기본적중, A2적중]:", dict(bycat))
