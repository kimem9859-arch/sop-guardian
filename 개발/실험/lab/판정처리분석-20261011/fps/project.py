"""현장 frames.csv 로 안별 기대 FPS 를 프레임마다 다시 계산한다(설계 근거용).

가정
- 디코드 「빠른 값」 = 처리 스레드가 프레임을 25ms 넘게 기다린 뒤(=화면 스레드가 쉬던 때)의 디코드 중앙값 — 세션별
- 방향 「빠른 값」 = 그런 프레임(디코드 < 12ms)의 방향 보정 중앙값 — 세션별
- 안1(화면 확대를 GIL 밖으로): 디코드·방향을 각각 min(현재, 빠른 값) 으로
- 안2(맵 하나 remap): 방향에서 2.7ms 더 뺌(CPU 벤치 6.87 → 4.18) · 바닥 4ms
- 안3(디코드·방향을 다른 스레드로 미리 · 겹침 최대): 한 장 = max(디코드+방향, 나머지)  — 🔴 HailoRT infer 가 GIL 을 잡아 실제로는 덜 겹친다(상한)
- 카메라 공급 = 세션의 받은 속도(recv_seq/시간) — 처리 간격은 그 간격보다 짧아질 수 없다: 간격 = max(한 장, 1000/받은fps)
"""
import csv
import statistics as st
import sys


def f(x):
    return float(x) if x not in ("", None) else 0.0


def run(path):
    R = [{k: f(r[k]) for k in ("frame", "t_recv_ms", "recv_seq", "t_start_ms", "t_done_ms", "decode_ms", "orient_ms",
                                "detect_ms", "track_ms", "hand_ms", "tool_ms", "zone_ms")} for r in csv.DictReader(open(path))]
    span = (R[-1]["t_recv_ms"] - R[0]["t_recv_ms"]) / 1000
    recv_fps = (R[-1]["recv_seq"] - R[0]["recv_seq"]) / span
    T = 1000 / recv_fps
    fast_dec, fast_or = [], []
    for a, b in zip(R, R[1:]):
        if b["frame"] == a["frame"] + 1 and b["t_start_ms"] - b["decode_ms"] - a["t_done_ms"] > 25:
            fast_dec.append(b["decode_ms"])
    D = st.median(fast_dec)
    O = st.median([x["orient_ms"] for x in R if x["decode_ms"] < 12])
    out = {}
    for name in ("현행(재계산)", "안1", "안1+2", "안1+2+3(상한)", "안1·카메라무한"):
        iv = []
        for x in R:
            proc = x["t_done_ms"] - x["t_start_ms"]
            rest = proc - x["orient_ms"]                        # 검출·손·공구·구역·그리기·emit
            dec, ori = x["decode_ms"], x["orient_ms"]
            if name != "현행(재계산)":
                dec, ori = min(dec, D), min(ori, O)
            if "2" in name:
                ori = max(4.0, ori - 2.7)
            one = (max(dec + ori, rest) if "3" in name else dec + ori + rest)
            iv.append(one if name in ("현행(재계산)", "안1·카메라무한") else max(one, T))
        out[name] = 1000 / st.median(iv)
    print(f"{path.split('/')[-2]:28s} 받은 {recv_fps:4.1f}fps · 빠른 디코드 {D:4.1f} · 빠른 방향 {O:4.1f} · " +
          " · ".join(f"{k} {v:4.1f}" for k, v in out.items()))


for p in sys.argv[1:]:
    run(p)
