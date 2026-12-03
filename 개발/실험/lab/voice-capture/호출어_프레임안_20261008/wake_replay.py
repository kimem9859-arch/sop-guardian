#!/usr/bin/env python3
"""녹음된 호출 소리를 키워 가며 실제 VAD(find_utterance)·STT·호출어 판정에 다시 넣는다.

실행: cd Rpi5/Demo && ~/env/tts/.venv/bin/python <이 파일> <마이크_전체.wav> <구간 끝초>
"""
import sys
import wave

import numpy as np

sys.path.insert(0, ".")
from voice_lib import find_utterance, is_wake      # noqa: E402
import voice_assistant as va                        # noqa: E402

path, upto = sys.argv[1], float(sys.argv[2])
raw = open(path, "rb").read()[44:]
a = np.frombuffer(raw[:len(raw) // 2 * 2], dtype=np.int16).astype(np.float64)
R = va.RATE
a = a[:int(upto * R)]

# 소리 사건 — 0.1초 창 RMS 가 바닥의 3배를 넘는 곳
win = R // 10
rs = np.array([np.sqrt(((s - s.mean()) ** 2).mean()) for s in a[:len(a) // win * win].reshape(-1, win)])
floor = np.median(rs)
hot = np.where(rs > 3 * floor)[0]
events, cur = [], None
for k in hot:
    if cur and k - cur[1] <= 3:
        cur[1] = k
    else:
        if cur:
            events.append(cur)
        cur = [k, k]
if cur:
    events.append(cur)
print(f"바닥 {floor:.0f} · 사건 {len(events)}개")

rec = va.build_stt()
GAINS = (1, 2, 3, 4, 6, 8)
tally = {g: [0, 0] for g in GAINS}          # [VAD 통과, 호출어 인식]
for s, e in events:
    t0, t1 = s / 10, (e + 1) / 10
    lo, hi = max(0, int((t0 - 2.0) * R)), min(len(a), int((t1 + 1.5) * R))
    seg0 = a[lo:hi] - a[lo:hi].mean()
    row = []
    for g in GAINS:
        seg = np.clip(seg0 * g, -32768, 32767).astype(np.int16)
        u = find_utterance(seg, R)
        if u is None:
            row.append(f"×{g}:—")
            continue
        tally[g][0] += 1
        text = va.transcribe(rec, seg[u[0]:u[1]].tolist())
        w = is_wake(text)
        tally[g][1] += w
        row.append(f"×{g}:{'✅' if w else '❌'}{text}")
    print(f"{t0:6.1f}s  " + "  ".join(row))
print("요약 (VAD 통과 / 호출어 인식) — " + " · ".join(f"×{g} {v[0]}/{v[1]}" for g, v in tally.items()))
