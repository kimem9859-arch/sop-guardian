#!/usr/bin/env python3
"""진단 명령(T = 와이파이 송신 세기 · G = I2S 구동 세기)을 바꿔 가며 영상 받는 중 순음 잡음배를 잰다.
실행(Rpi5/Demo): ~/env/tts/.venv/bin/python ../조사/가디언목소리-20261124/진단훑기.py "T 78" "T 34" "T 8" "G 0" …  (설정마다 on 3회 + 처음에 off 2회)"""
import sys, os, json, time, threading, numpy as np
args = sys.argv[1:]; sys.argv = ["x"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 순음재기 as T, voice_assistant as va, voice_tts
rate = 22050; pcm = (0.9 * 32000 * np.sin(2 * np.pi * 1000 * np.arange(rate * 4) / rate)).astype("<i2").tobytes()
spk = va.Speaker(va.esp_ip); m = T.Mic(); time.sleep(2)
def med(video, n):
    rs = [T.one(spk, pcm, rate, video, m) for _ in range(n)]
    v = [r["잡음배"] for r in rs if "잡음배" in r]
    return (round(float(np.median(v)), 1) if v else None), [r.get("잡음배") for r in rs], [r.get("fps") for r in rs]
print("기준 off", med(False, 2)[:2], flush=True)
for a in args:
    resp = spk.send((a + "\n").encode(), expect=False); time.sleep(1.0)
    r = med(True, 3); print(f"{a:6s} → on 중앙 {r[0]} · {r[1]} · fps {r[2]}", flush=True)
