"""위반 누름마다 「누름 처리 전에 판정기가 처리한, 그 버튼 구역 프레임」 수 — 어떤 구역 규칙이든 쓸 수 있는 재료의 상한."""
import bisect
from common import *

def avail(name):
    S, F, presses, viol, runs = build(name)
    T = [f["t"] for f in F]
    TG = [f["tg"] for f in F]
    allp = sorted(p["t"] for p in presses)
    rows = []
    for p in viol:
        b = p["button"]
        k = bisect.bisect_left(allp, p["t"])
        prev = allp[k - 1] if k > 0 else -1e18          # 직전 누름 처리 시각 — 그 뒤 프레임만(체류 리셋)
        i = bisect.bisect_right(T, p["t_at"]) - 1      # 받은 시각이 누름 전인 마지막 프레임
        # 그 버튼 구역(원시 · 손 판정 끔 제외) 연속 구간 — 받은 시각 기준
        j = i
        while j >= 0 and F[j]["roi"] == b and not F[j]["off"]:
            j -= 1
        # 갭 0.3초 허용해 앞으로 이어 붙임(갭메우기와 같은 효과)
        jj = j
        while jj >= 0:
            # jj 는 구역 밖 프레임 — 0.3초 안에 앞쪽 같은 구역이 있으면 이어간다
            m = jj
            while m >= 0 and F[m]["roi"] != b and F[jj + 1]["t"] - F[m]["t"] <= 300:
                m -= 1
            if m >= 0 and F[m]["roi"] == b and F[jj + 1]["t"] - F[m]["t"] <= 300 and not F[m]["off"]:
                jj = m
                while jj >= 0 and F[jj]["roi"] == b and not F[jj]["off"]:
                    jj -= 1
            else:
                break
        stretch = [F[x] for x in range(jj + 1, i + 1) if F[x]["roi"] == b and F[x]["tg"] > prev]
        # 받은 시각이 누름 전인 구역 프레임 / 그중 누름 처리 전에 처리된 것
        av = [f for f in stretch if f["tg"] < p["t"]]
        rows.append({"sess": name, "btn": b, "n_recv": len(stretch), "n_av": len(av),
                     "n_av_in": sum(1 for f in av if f["lv"] == 2), "n_recv_in": sum(1 for f in stretch if f["lv"] == 2),
                     "A": (p["t_at"] - stretch[0]["t"]) / 1000 if stretch else None,
                     "lag_first": (stretch[0]["tg"] - stretch[0]["t"]) / 1000 if stretch else None,
                     "av_first_lead": (p["t_at"] - av[0]["tg"]) / 1000 if av else None,
                     "av_in_first_lead": next(((p["t_at"] - f["tg"]) / 1000 for f in av if f["lv"] == 2), None),
                     "rec_warn": p["state"] == "WARNING"})
    return rows

def table(rows, label):
    n = len(rows)
    print(f"=== {label} 위반 누름 n={n}")
    c = lambda pred: sum(1 for r in rows if pred(r))
    print("  받은 시각 기준 구역 프레임 0개(카메라가 못 봄):", c(lambda r: r["n_recv"] == 0))
    print("  받았으나 누름 처리 전 처리된 구역 프레임 0개(처리 지연으로 못 씀):", c(lambda r: r["n_recv"] > 0 and r["n_av"] == 0))
    print("  처리 전 구역 프레임 ≥1:", c(lambda r: r["n_av"] >= 1), " ≥2:", c(lambda r: r["n_av"] >= 2), " ≥3:", c(lambda r: r["n_av"] >= 3), " ≥4:", c(lambda r: r["n_av"] >= 4))
    print("  처리 전 '안쪽' 프레임 ≥1:", c(lambda r: r["n_av_in"] >= 1), " ≥2:", c(lambda r: r["n_av_in"] >= 2))
    print("  받은 시각 기준(지연 0 가정) 구역 ≥1:", c(lambda r: r["n_recv"] >= 1), " 안쪽 ≥1:", c(lambda r: r["n_recv_in"] >= 1), " 구역 ≥2:", c(lambda r: r["n_recv"] >= 2))
    v = [r["av_first_lead"] for r in rows if r["av_first_lead"] is not None]
    print("  첫 처리 구역 프레임 처리완료 → 누름 엣지(선행) med %.3f p25 %.3f p75 %.3f" % (med(v), pq(v, .25), pq(v, .75)))
    v = [r["av_in_first_lead"] for r in rows if r["av_in_first_lead"] is not None]
    if v:
        print("  첫 처리 안쪽 프레임 → 누름 엣지(선행) med %.3f (n=%d) · ≥0.25초 %d" % (med(v), len(v), sum(1 for x in v if x >= 0.25)))
    print("  (기록) 실제 WARNING:", c(lambda r: r["rec_warn"]))

if __name__ == "__main__":
    for grp, names in (("TUNE", TUNE), ("HOLD", HOLD)):
        R = []
        for nm in names:
            R += avail(nm)
        table(R, grp)
