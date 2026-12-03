import sys, bisect, json
from common import *

def press_rows(name, kind="viol"):
    S, F, presses, viol, runs = build(name)
    T = [f["t"] for f in F]
    TG = [f["tg"] for f in F]
    if kind == "viol":
        P = viol
    else:   # 맞는 누름 — gpio · 기대 버튼 · 판 안 · 진행 중
        P = [p for p in presses if p["source"] == "gpio" and p["expected"] and p["button"] == p["expected"]
             and p["state"] in MC.RUN_STATES and MC.run_of(runs, p["t"]) is not None]
    out = []
    for p in P:
        b, ta, tp = p["button"], p["t_at"], p["t"]
        i = bisect.bisect_right(T, ta) - 1
        r = {"sess": name, "btn": b, "state": p["state"], "ta": ta, "tp": tp, "gui_delay": tp - ta}
        ig = bisect.bisect_left(TG, tp) - 1            # 누름 처리 전에 판정기가 처리한 마지막 프레임
        r["age_last_proc"] = ta - T[ig] if ig >= 0 else None
        r["lat_med"] = med([F[k]["tg"] - F[k]["t"] for k in range(max(0, i - 10), i + 1)])
        r["dt_med"] = med([F[k]["t"] - F[k - 1]["t"] for k in range(max(1, i - 10), i + 1)])
        if i < 0 or F[i]["rroi"] != b:
            # 없음 — 왜? 누르기 전 1초 안 원시 구역·손끝
            win = [F[k] for k in range(max(0, i - 15), i + 1) if ta - F[k]["t"] <= 1000]
            r["cls"] = "none"
            r["raw_hit_1s"] = any(f["roi"] == b for f in win)
            r["gate_off"] = any(f["off"] for f in win)
            r["other_roi"] = sorted({f["roi"] for f in win if f["roi"] and f["roi"] != b})
            r["tip_frac"] = sum(1 for f in win if f["tip"]) / len(win) if win else None
            # 누른 뒤 0.5초 안에는 보였나
            after = [F[k] for k in range(i + 1, min(len(F), i + 10)) if F[k]["t"] - ta <= 500]
            r["raw_hit_after"] = any(f["roi"] == b for f in after)
            out.append(r)
            continue
        j = i
        while j > 0 and F[j - 1]["rroi"] == b:
            j -= 1
        seg = F[j:i + 1]
        r["A"] = ta - F[j]["t"]                     # 구역(링 포함) 첫 관측 → 누름
        ks = [k for k in range(j, i + 1) if F[k]["rlv"] == 2]
        r["cls"] = "inside" if ks else "ring"
        r["B"] = ta - F[ks[0]]["t"] if ks else None  # 안쪽 첫 관측 → 누름
        r["n_fr"] = len(seg)
        r["n_raw"] = sum(1 for f in seg if f["roi"] == b)
        r["n_held"] = len(seg) - r["n_raw"]
        # 구역 들어오기 전 0.5초 — 손끝이 보였나 · 어디였나
        pre = [F[k] for k in range(max(0, j - 8), j) if F[j]["t"] - F[k]["t"] <= 500]
        r["pre_tip"] = sum(1 for f in pre if f["tip"]) / len(pre) if pre else None
        r["pre_roi"] = [f["rroi"] for f in pre]
        r["pre_gate"] = any(f["off"] for f in pre)
        r["first_lv"] = F[j]["rlv"]
        # 처리 지연이 깎는 몫: 문턱 0 이어도 경고가 누름 처리 전에 반영될 수 있었나
        r["first_proc_before_press"] = F[j]["tg"] < tp
        # 안쪽 첫 프레임의 처리 완료 시각 − 누름(엣지) — 음수면 누르기 전에 반영
        r["inside_tg_minus_ta"] = (F[ks[0]]["tg"] - ta) if ks else None
        out.append(r)
    return out

def summarize(rows, label):
    n = len(rows)
    cls = {}
    for r in rows:
        cls[r["cls"]] = cls.get(r["cls"], 0) + 1
    A = [r["A"] / 1000 for r in rows if "A" in r]
    B = [r["B"] / 1000 for r in rows if r.get("B") is not None]
    print(f"--- {label}: n={n} cls={cls}")
    print("  A(구역첫관측→누름) med %.3f p25 %.3f p75 %.3f p90 %.3f (n=%d)" % (med(A), pq(A, .25), pq(A, .75), pq(A, .9), len(A)))
    if B:
        print("  B(안쪽첫관측→누름) med %.3f p25 %.3f p75 %.3f (n=%d)" % (med(B), pq(B, .25), pq(B, .75), len(B)))
    print("  first frame level ring/inside:", sum(1 for r in rows if r.get("first_lv") == 1), sum(1 for r in rows if r.get("first_lv") == 2))
    lat = [r["lat_med"] / 1000 for r in rows if r.get("lat_med")]
    dt = [r["dt_med"] / 1000 for r in rows if r.get("dt_med")]
    age = [r["age_last_proc"] / 1000 for r in rows if r.get("age_last_proc") is not None]
    gd = [r["gui_delay"] / 1000 for r in rows]
    print("  처리지연(tg-t) med %.3f · 프레임간격 med %.3f · 누름시 마지막처리프레임 나이(ta - t) med %.3f · 엣지→화면처리 med %.3f" % (med(lat), med(dt), med(age), med(gd)))
    held = [r["n_held"] for r in rows if "n_held" in r]
    nfr = [r["n_fr"] for r in rows if "n_fr" in r]
    print("  구간 프레임수 med %s · 갭메우기로 유지된 프레임 있는 누름 %d/%d · 유지 프레임 합/전체 %d/%d" % (med(nfr), sum(1 for h in held if h > 0), len(held), sum(held), sum(nfr)))
    pt = [r["pre_tip"] for r in rows if r.get("pre_tip") is not None]
    print("  구역 진입 전 0.5초 손끝 보인 비율 med %.2f · 0 인 누름 %d/%d" % (med(pt), sum(1 for x in pt if x == 0), len(pt)))
    itg = [r["inside_tg_minus_ta"] / 1000 for r in rows if r.get("inside_tg_minus_ta") is not None]
    if itg:
        print("  안쪽 첫 프레임 처리완료 − 누름엣지 med %.3f · 누르기 전 반영(<0) %d/%d" % (med(itg), sum(1 for x in itg if x < 0), len(itg)))
    nn = [r for r in rows if r["cls"] == "none"]
    if nn:
        print("  none 내역:", [(r["sess"][:15], r["btn"], "raw1s" if r["raw_hit_1s"] else "-", "gate" if r["gate_off"] else "-", r["other_roi"], round(r["tip_frac"] or 0, 2), "after" if r["raw_hit_after"] else "-") for r in nn])

if __name__ == "__main__":
    allrows = {}
    for grp, names in (("TUNE", TUNE), ("HOLD", HOLD)):
        V, C = [], []
        for nm in names:
            V += press_rows(nm, "viol")
            C += press_rows(nm, "correct")
        summarize(V, grp + " 위반 누름")
        summarize(C, grp + " 맞는 누름")
        allrows[grp] = {"viol": V, "correct": C}
    import pickle
    pickle.dump(allrows, open(HERE + "/decomp.pkl", "wb"))
