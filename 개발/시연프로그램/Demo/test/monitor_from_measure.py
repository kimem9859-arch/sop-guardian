#!/usr/bin/env python3
"""측정 세션 폴더(measure/<세션>/) → 모니터링 기록(.jsonl) — 10월 측정 자료를 모니터링 화면으로 다시 본다.
실행(Rpi5): python3 Demo/test/monitor_from_measure.py Demo/measure/20261012_175844_장소1_위반 [--out 파일]
시각은 측정의 단조 시계 그대로 · 손끝은 화면 px → VGA 기준(÷ scale)으로 되돌려 monitor_feed 형식과 맞춘다."""
import argparse, csv, json, os, sys
DEMO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, DEMO)
import monitor_feed

def convert(src, out=None):
    ses = json.load(open(os.path.join(src, "session.json"), encoding="utf-8"))
    st = ses.get("설정", {})
    scale = 1.6                                    # 10월 측정은 XGA(1024×768) — frame_orient.px_scale
    slow = float(st.get("FSM_SLOW_ENTRY_PX_S_VGA") or 437.5)
    rows = [(float("-inf"), {"k": "hdr", "scale": scale, "slow": slow, "dwell": st.get("FSM_DWELL_THRESHOLD_SEC", 0.3), "wall": ses.get("시작_벽시계", "")})]
    for r in csv.DictReader(open(os.path.join(src, "frames.csv"), encoding="utf-8")):
        t = float(r["t_recv_ms"]) / 1000
        d = {"k": "f", "t": round(t, 4)}
        if r.get("tip_x"):
            d["x"], d["y"] = round(float(r["tip_x"]) / scale, 1), round(float(r["tip_y"]) / scale, 1)
        if r.get("roi"):
            d["roi"], d["lv"] = r["roi"], int(r["level"] or 0)
        rows.append((t, d))
    last, cur, cur_t = -1e9, {}, None
    for r in csv.DictReader(open(os.path.join(src, "boxes.csv"), encoding="utf-8")):
        if r["kind"] != "track" or r.get("confirmed") not in ("1", "True", "true"):
            continue
        t = float(r["t_recv_ms"]) / 1000
        if cur_t is not None and t != cur_t:
            rows.append((cur_t, {"k": "b", "t": round(cur_t, 4), "b": cur})); last = cur_t
        if t != cur_t:
            cur, cur_t = {}, t
        cur[r["cls_name"]] = [int(float(r[k])) for k in ("x1", "y1", "x2", "y2")]
    for r in csv.DictReader(open(os.path.join(src, "events.csv"), encoding="utf-8")):
        if r["kind"] in ("fps", "res", "tool_scan", "interlock", "interlock_req", "gpio_edge", "hand_gate", "camera", "stream_reset", "confirm"):
            continue
        t = float(r["t_ms"]) / 1000
        rows.append((t, {"k": "e", "t": round(t, 4), "kind": r["kind"], "d": json.loads(r["data"] or "{}")}))
    rows.sort(key=lambda x: x[0])
    name = os.path.basename(src.rstrip("/"))                       # 20261012_175844_장소1_위반
    out = out or os.path.join(monitor_feed.DEFAULT_DIR, name[:15] + "_측정_" + name[16:] + ".jsonl")   # 날짜_시각이 앞 — 기록 목록 순서
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for _, d in rows:
            f.write(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    return out, len(rows)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("--out")
    a = ap.parse_args(); print(*convert(a.src, a.out))
