"""frames.csv 분석 — 처리 시작 간격 vs 처리 시간, 대기, 측정 안 된 시간."""
import csv
import statistics as st
import sys


def q(v, p):
    v = sorted(v)
    if not v:
        return float("nan")
    k = (len(v) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def f(x):
    return float(x) if x not in ("", None) else 0.0


def main(path):
    rows = list(csv.DictReader(open(path)))
    print("==", path, "rows", len(rows))
    R = []
    for r in rows:
        R.append({k: f(r[k]) for k in ("frame", "t_recv_ms", "recv_seq", "t_start_ms", "t_done_ms",
                                         "decode_ms", "orient_ms", "detect_ms", "track_ms", "hand_ms",
                                         "tool_ms", "zone_ms")})
    stages = ["decode_ms", "orient_ms", "detect_ms", "track_ms", "hand_ms", "tool_ms", "zone_ms"]
    for s in stages:
        v = [x[s] for x in R]
        print(f"  {s:10s} med {q(v,.5):6.1f} p95 {q(v,.95):6.1f} mean {st.mean(v):6.1f}")
    proc = [x["t_done_ms"] - x["t_start_ms"] for x in R]
    total = [x["decode_ms"] + p for x, p in zip(R, proc)]
    meas = [sum(x[s] for s in stages[1:]) for x in R]
    unacc = [p - m for p, m in zip(proc, meas)]
    print(f"  proc(t_done-t_start) med {q(proc,.5):.1f} p95 {q(proc,.95):.1f} mean {st.mean(proc):.1f}")
    print(f"  total(decode+proc) med {q(total,.5):.1f} p95 {q(total,.95):.1f} mean {st.mean(total):.1f}")
    print(f"  measured stages sum (excl decode) med {q(meas,.5):.1f} mean {st.mean(meas):.1f}")
    print(f"  unaccounted in proc (cvtColor·QImage·copy·draw·emit·env) med {q(unacc,.5):.1f} p95 {q(unacc,.95):.1f} mean {st.mean(unacc):.1f}")
    # 연속 프레임 (frame 번호 연속 · 같은 연결 가정)
    starts, gaps, ivl_done, waits, recv_ivl, seqd, lat, start_after_recv = [], [], [], [], [], [], [], []
    for a, b in zip(R, R[1:]):
        if b["frame"] != a["frame"] + 1:
            continue
        si = b["t_start_ms"] - a["t_start_ms"]
        if si <= 0 or si > 2000:
            continue
        starts.append(si)
        ivl_done.append(b["t_done_ms"] - a["t_done_ms"])
        # 처리 끝 → 다음 디코드 시작 사이 (대기+측정줄쓰기 등) = 다음 t_start - decode - 이전 t_done
        gap = b["t_start_ms"] - b["decode_ms"] - a["t_done_ms"]
        gaps.append(gap)
        # 다음 프레임 수신이 이전 처리 끝보다 뒤면 → 프레임을 기다린 것
        waits.append(max(0.0, b["t_recv_ms"] - a["t_done_ms"]))
        recv_ivl.append(b["t_recv_ms"] - a["t_recv_ms"])
        seqd.append(b["recv_seq"] - a["recv_seq"])
    for x in R:
        lat.append(x["t_done_ms"] - x["t_recv_ms"])
        start_after_recv.append(x["t_start_ms"] - x["decode_ms"] - x["t_recv_ms"])
    print(f"  start interval med {q(starts,.5):.1f} p95 {q(starts,.95):.1f} -> {1000/q(starts,.5):.2f} fps(med)")
    print(f"  done interval med {q(ivl_done,.5):.1f} -> {1000/q(ivl_done,.5):.2f} fps")
    print(f"  gap(done->next decode start) med {q(gaps,.5):.2f} p95 {q(gaps,.95):.2f} mean {st.mean(gaps):.2f}")
    frac_wait = sum(1 for w in waits if w > 1) / len(waits)
    print(f"  next recv after prev done (waited for frame) share {frac_wait*100:.1f}% · wait med(of those) "
          f"{q([w for w in waits if w>1] or [0],.5):.1f}")
    print(f"  recv_seq diff med {q(seqd,.5)} mean {st.mean(seqd):.2f}")
    print(f"  recv->decode start (queue wait of chosen frame) med {q(start_after_recv,.5):.1f} p95 {q(start_after_recv,.95):.1f}")
    print(f"  latency recv->done med {q(lat,.5):.1f} p95 {q(lat,.95):.1f}")
    # 받은 간격: 수신 총수/시간
    span = (R[-1]["t_recv_ms"] - R[0]["t_recv_ms"]) / 1000
    rc = R[-1]["recv_seq"] - R[0]["recv_seq"]
    print(f"  recv rate {rc/span:.2f} fps over {span:.0f}s · processed rate {len(R)/span:.2f} fps")
    # 공구 구간 vs 아닌 구간
    tool_on = [x for x in R if x["tool_ms"] > 0]
    print(f"  frames with tool_ms>0: {len(tool_on)} ({len(tool_on)/len(R)*100:.1f}%)")
    big = [x["tool_ms"] for x in R if x["tool_ms"] > 5]
    if big:
        print(f"  tool request frames (tool_ms>5): n {len(big)} med {q(big,.5):.1f}")
    # 손 있음/없음 별 hand_ms
    hw = [x for x in rows if x["tip_x"] != ""]
    hn = [x for x in rows if x["tip_x"] == ""]
    print(f"  hand present {len(hw)} hand_ms med {q([f(x['hand_ms']) for x in hw],.5):.1f} · absent {len(hn)} med {q([f(x['hand_ms']) for x in hn],.5):.1f}")
    # 처리 시간 대 시작 간격 상관
    pr2 = [x["decode_ms"] + (x["t_done_ms"] - x["t_start_ms"]) for x in R]
    print(f"  mean(start interval) {st.mean(starts):.1f} vs mean(total) {st.mean(pr2):.1f} + mean(gap) {st.mean(gaps):.1f}")
    # 10프레임 주기 env (frame%30==1)
    e = [proc[i] for i, x in enumerate(R) if int(x["frame"]) % 30 == 1]
    ne = [proc[i] for i, x in enumerate(R) if int(x["frame"]) % 30 != 1]
    print(f"  proc env frames med {q(e,.5):.1f} vs others {q(ne,.5):.1f}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)
