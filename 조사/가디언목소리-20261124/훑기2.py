#!/usr/bin/env python3
"""설정마다 off · on 을 번갈아 n 회 — 「"" (그대로)」 · "T 34" 처럼 준다. 절대 잡음 크기도 적는다."""
import sys, os, time, numpy as np
args = sys.argv[1:]; sys.argv = ["x"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 순음재기 as T, voice_assistant as va, voice_tts
N = int(os.environ.get("N", "4")); rate = 22050
pcm = (0.9 * 32000 * np.sin(2 * np.pi * 1000 * np.arange(rate * 4) / rate)).astype("<i2").tobytes()
spk = va.Speaker(va.esp_ip); m = T.Mic(); time.sleep(2)
for a in args:
    if a.strip():
        spk.send((a + "\n").encode(), expect=False); time.sleep(1.0)
    r = {"off": [], "on": []}; f = []
    for i in range(N):
        for v in (False, True):
            x = T.one(spk, pcm, rate, v, m); r["on" if v else "off"].append(x.get("잡음배"))
            if v: f.append(x.get("fps"))
    md = lambda z: round(float(np.median([q for q in z if q is not None])), 1) if any(q is not None for q in z) else None
    print(f"[{a or '그대로':6s}] off 중앙 {md(r['off'])} {r['off']} | on 중앙 {md(r['on'])} {r['on']} fps {f}", flush=True)
