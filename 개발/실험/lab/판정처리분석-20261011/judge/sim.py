"""그림자 모의 — 기록된 판정기 맥락(상태·기대 버튼·누름)은 그대로 두고, 체류·경고 결정만 규칙을 바꿔 다시 낸다.
fsm.py 의 update_vision 을 그대로 따른다: ①관측 기록 ②갭메우기 ③방금 완료한 버튼 해제 ④상태 게이트 ⑤오답 체류.
"""
import bisect, math
from common import *

EMO = "EMO"
RUN = ("PROCESS_RUN", "MONITOR")

class Rule:
    """기본 = 지금 규칙(체류 thr · 링 예열 · 안쪽에서만 발화). 하위 규칙은 fire() 를 바꾼다."""
    name = "base"
    def __init__(self, thr=0.3, gap=0.3, fire_levels=(2,), soft=False):
        self.thr, self.gap, self.fire_levels = thr, gap, fire_levels
    def start(self, roi, t, fr):          # 체류 시작 때 규칙별 기억 초기화
        self.mem = {}
    def observe(self, roi, lv, t, fr, held):   # 체류 중 매 프레임
        pass
    def fire(self, roi, lv, t, t0, fr, held):
        return (t - t0) >= self.thr * 1000 - 1e-6 and lv in self.fire_levels

def run(name, rule, F=None, ctx=None):
    if F is None:
        S, F, presses, viol, runs = build(name, with_boxes=getattr(rule, "need_boxes", False))
    else:
        S, presses, viol, runs = ctx
    run_end_t = sorted(t for t, k, d in S["events"] if k == "run_end")
    press_tg = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
    last_roi = last_lv = last_seen = None
    just_done = None
    dwell_roi = dwell_t0 = None
    shadow_gate_until_press = False
    fires = []          # (i, t, tg, roi)
    filled = []
    prev_exp, prev_tg = None, None
    gap_ms = rule.gap * 1000
    for i, f in enumerate(F):
        t = f["t"]
        # 그림자 경고는 다음 누름(어느 버튼이든)까지 — 그 뒤 첫 프레임에서 푼다
        if shadow_gate_until_press and prev_tg is not None:
            k = bisect.bisect_right(press_tg, prev_tg)
            if k < len(press_tg) and press_tg[k] <= f["tg"]:
                shadow_gate_until_press = False
        if f["flip"]:
            last_roi = last_lv = last_seen = None
            dwell_roi = dwell_t0 = None
        roi, lv = (None, None) if f["off"] else (f["roi"], f["lv"])
        held = False
        if roi is not None:
            last_roi, last_lv, last_seen = roi, lv, t
        elif last_roi is not None and gap_ms > 0 and t - last_seen <= gap_ms + 1e-6:
            roi, lv, held = last_roi, last_lv, True
        else:
            last_roi = last_lv = last_seen = None
        filled.append(roi)
        # 기대 버튼 변화 = 단계 완료(+1) 또는 초기화 — 체류 리셋 · 방금 완료한 버튼
        exp = f["exp"]
        if prev_exp is not None and exp != prev_exp:
            dwell_roi = dwell_t0 = None
            try:
                a, b = int(prev_exp[1:]), int(exp[1:])
            except (TypeError, ValueError):
                a = b = None
            if a is not None and b == a + 1:
                just_done = prev_exp
            elif a == 4 and b == 1 and any(prev_tg < te <= f["tg"] for te in run_end_t):
                just_done = prev_exp
            else:
                just_done = None
        prev_exp, prev_tg = exp, f["tg"]
        if just_done is not None and roi != just_done:
            just_done = None
        allowed = f["st"] in RUN or (f["st"] == "WARNING" and f["wcause"])
        if not allowed or shadow_gate_until_press:
            dwell_roi = dwell_t0 = None
            continue
        if roi is None or roi in (exp, just_done, EMO):
            dwell_roi = dwell_t0 = None
            continue
        if dwell_roi != roi:
            dwell_roi, dwell_t0 = roi, t
            rule.start(roi, t, f)
            rule.observe(roi, lv, t, f, held)
            # 지금 규칙은 체류 시작 프레임에서는 발화하지 않는다(elif) — 문턱 0 규칙만 여기서 본다
            if getattr(rule, "fire_on_entry", False) and rule.fire(roi, lv, t, t, f, held):
                fires.append((i, t, f["tg"], roi))
                dwell_roi = dwell_t0 = None
                shadow_gate_until_press = True
            continue
        rule.observe(roi, lv, t, f, held)
        if rule.fire(roi, lv, t, dwell_t0, f, held):
            fires.append((i, t, f["tg"], roi))
            dwell_roi = dwell_t0 = None
            shadow_gate_until_press = True
    return fires, filled

def evaluate(name, rule, cache={}):
    key = (name, getattr(rule, "need_boxes", False))
    if key not in cache:
        S, F, presses, viol, runs = build(name, with_boxes=key[1])
        cache[key] = (S, F, presses, viol, runs)
    S, F, presses, viol, runs = cache[key]
    fires, filled = run(name, rule, F, (S, presses, viol, runs))
    press_tg = sorted([p["t"] for p in presses] + [t for t, k, d in S["events"] if k == "release"])
    T = [f["t"] for f in F]
    # 1 — 위반 누름마다: 누름 처리(p.t) 전에 처리된 발화가 있고, 그 뒤 다른 누름이 없었나
    res = {"n": 0, "k": 0, "k_same": 0, "leads": [], "fires": len(fires)}
    for p in viol:
        res["n"] += 1
        before = [x for x in fires if x[2] < p["t"]]
        ok = False
        if before:
            x = before[-1]
            k = bisect.bisect_right(press_tg, x[2])
            nxt = press_tg[k] if k < len(press_tg) else float("inf")
            ok = nxt >= p["t"]
            # 기록상 이미 WARNING 이던 누름(실제 경고)도 같은 방식으로 잡힌다
        if ok:
            res["k"] += 1
            res["k_same"] += int(x[3] == p["button"])
            res["leads"].append((p["t_at"] - x[2]) / 1000)
    # 2 — 정상 판 헛경고(판 안 발화가 하나라도 있으면 실패)
    ids = MC.normal_run_ids(S, runs)
    nr = [r for r in runs if r["i"] in ids and r["end"] != "미완"]
    res["norm_n"] = len(nr)
    res["norm_alarm"] = sum(1 for r in nr if any(r["t0"] <= x[2] <= r["t1"] for x in fires))
    res["norm_fires"] = sum(sum(1 for x in fires if r["t0"] <= x[2] <= r["t1"]) for r in nr)
    res["norm_min"] = sum((r["t1"] - r["t0"]) for r in nr) / 60000
    # 23 — 기록된 판정기 구역 구간(공식 v_graze 와 같은 구간) 가운데 지나감 · 대본 머묾 분리
    gap = float(S["settings"].get("FSM_GAP_FILL_SEC") or 0)
    Fr = [f["frame"] for f in F]
    Tt = [f["t"] / 1000 for f in F]
    rec = [f["rroi"] for f in F]
    exp_at = {f["frame"]: f["exp"] for f in F}
    ps = [p for p in presses if p["source"] == "gpio"]
    passes = []
    idx = {f["frame"]: i for i, f in enumerate(F)}
    for roi, f0, f1, dur in MC.hoi_metrics.segments(rec, Fr, Tt):
        if roi == EMO:
            continue
        t0, t1 = F[idx[f0]]["t"], F[idx[f1]]["t"]
        if any(p["button"] == roi and t0 <= p["t_at"] <= t1 + gap * 1000 for p in ps):
            continue
        if exp_at.get(f0) == roi:
            continue
        warned = any(x[3] == roi and t0 <= x[1] <= t1 for x in fires)
        lv = [F[k]["rlv"] for k in range(idx[f0], idx[f1] + 1)]
        passes.append({"t0": t0, "t1": t1, "roi": roi, "w": warned, "dur": dur, "inside": 2 in lv, "stay": False})
    if S["script"] is not None:
        for r in runs:
            te = r["t1"] if r["t1"] is not None else float("inf")
            cand = [x for x in passes if r["t0"] <= x["t0"] <= te and not x["stay"]]
            for row in S["script"]:
                if int(row["판"]) != r["i"] or row["행동"] != "머묾":
                    continue
                mine = [x for x in cand if x["roi"] == row["대상"]]
                if not mine:
                    continue
                m = max(mine, key=lambda x: x["dur"])
                m["stay"] = True
                cand.remove(m)
    gz = [x for x in passes if not x["stay"]]
    res["graze_n"] = len(gz)
    res["graze_w"] = sum(1 for x in gz if x["w"])
    res["graze_in_n"] = sum(1 for x in gz if x["inside"])
    res["stay_n"] = sum(1 for x in passes if x["stay"])
    res["stay_w"] = sum(1 for x in passes if x["stay"] and x["w"])
    # 판 진행 시간(분) 당 발화 가운데 「위반 누름 직전·머묾」이 아닌 것 = 헛발화
    good = set()
    for p in viol:
        before = [x for x in fires if x[2] < p["t"] + 1000 and x[1] > p["t_at"] - 3000]
        for x in before:
            good.add(x[:2])
    for x in passes:
        if x["stay"]:
            for y in fires:
                if y[3] == x["roi"] and x["t0"] <= y[1] <= x["t1"]:
                    good.add(y[:2])
    res["false_fires"] = sum(1 for x in fires if x[:2] not in good)
    run_min = sum(((r["t1"] or r["t0"]) - r["t0"]) for r in runs) / 60000
    res["run_min"] = run_min
    return res, fires, filled

def validate(name):
    """지금 규칙으로 돌려 기록과 대조 — ①갭메우기 뒤 구역 일치 ②발화 프레임 일치 ③누름 순간 WARNING 일치."""
    S, F, presses, viol, runs = build(name)
    rule = Rule(thr=float(S["settings"]["FSM_DWELL_THRESHOLD_SEC"]), gap=float(S["settings"]["FSM_GAP_FILL_SEC"]))
    fires, filled = run(name, rule, F, (S, presses, viol, runs))
    same = sum(1 for f, r in zip(F, filled) if (f["rroi"] or None) == (r or None))
    rec_w = {i for i, f in enumerate(F) if f["wcause"]}
    sim_w = {x[0] for x in fires}
    res, _, _ = evaluate(name, rule)
    rec_k = sum(1 for p in viol if p["state"] == "WARNING")
    return {"frames": len(F), "roi_match": same / len(F), "rec_warn": len(rec_w), "sim_warn": len(sim_w),
            "both": len(rec_w & sim_w), "kpi1_rec": (rec_k, len(viol)), "kpi1_sim": (res["k"], res["n"]),
            "graze": (res["graze_w"], res["graze_n"]), "stay": (res["stay_w"], res["stay_n"]),
            "mism_roi": [(i, F[i]["rroi"], filled[i], F[i]["off"], F[i]["roi"]) for i in range(len(F)) if (F[i]["rroi"] or None) != (filled[i] or None)][:5],
            "only_rec": sorted(rec_w - sim_w)[:5], "only_sim": sorted(sim_w - rec_w)[:5]}

if __name__ == "__main__":
    for nm in TUNE + HOLD:
        print(nm, validate(nm))
