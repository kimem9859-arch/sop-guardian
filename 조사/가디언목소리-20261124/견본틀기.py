#!/usr/bin/env python3
"""견본 wav 를 안경 스피커로 튼다 — 시연과 같은 전송 경로(Speaker.send · voice_tts.frame).
실행(Rpi5/Demo 에서 · 🔴 시연/음성비서를 끈 뒤): ~/env/tts/.venv/bin/python ../조사/가디언목소리-20261124/견본틀기.py <번호 또는 wav 경로>"""
import glob, os, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); os.chdir(DEMO)
import voice_assistant as va, voice_tts
arg = sys.argv[1]
path = arg if os.path.exists(arg) else glob.glob(os.path.join(HERE, "견본", f"{int(arg):02d}_*.wav"))[0]
with wave.open(path) as w:
    rate, pcm = w.getframerate(), w.readframes(w.getnframes())
if os.environ.get("FIRST"):                      # 첫 문장만 — 견본은 두 문장 사이에 0.6초 무음을 넣어 이어 붙였다
    import numpy as np
    a = np.frombuffer(pcm, dtype="<i2"); z = (a == 0).astype(np.int32); n = int(rate * 0.5)
    run = np.convolve(z, np.ones(n, dtype=np.int32), mode="valid")
    cut = int(np.argmax(run == n)); pcm = a[:cut].tobytes()
dense = float(os.environ.get("DENSE", "1"))      # 평균 크기를 봉우리 대비 이 배수로(1 = 그대로) — 펌웨어가 봉우리를 맞추므로 그만큼 크게 들린다
if dense > 1:
    import numpy as np
    x = np.frombuffer(pcm, dtype="<i2").astype(np.float64); x /= np.abs(x).max()
    base = np.sqrt((x ** 2).mean()); lo, hi = 0.01, 50.0
    for _ in range(40):                           # tanh 로 봉우리를 누르는 세기 k 를 이분법으로
        k = (lo + hi) / 2; y = np.tanh(k * x) / np.tanh(k)
        lo, hi = (k, hi) if np.sqrt((y ** 2).mean()) / base < dense else (lo, k)
    pcm = (y * 32000).astype("<i2").tobytes()
    print(f"꽉 차게 다듬음 — 평균 크기 {np.sqrt((y**2).mean())/base:.2f}배 (k={k:.2f})")
if os.environ.get("RATE"):                       # 이 레이트로 낮춰 보낸다(지지직 원인 가리기 — voice_tts.fit 과 같은 거름)
    import numpy as np
    dst = int(os.environ["RATE"])
    if dst < rate:
        x = np.frombuffer(pcm, dtype="<i2").astype(np.float64); m = np.arange(63) - 31; fc = 0.45 * dst / rate
        h = 2 * fc * np.sinc(2 * fc * m) * np.hamming(63); x = np.convolve(x, h / h.sum(), mode="same")
        k = int(x.size * dst / rate); pcm = np.interp(np.arange(k) * (rate / dst), np.arange(x.size), x).astype("<i2").tobytes(); rate = dst
fit = voice_tts.fit(pcm, rate)
if not fit:
    sys.exit(f"한도를 넘는다: {len(pcm)//2}샘플 · {rate}Hz")
pcm, rate = fit
spk = va.Speaker(va.esp_ip)
resp = spk.send(voice_tts.frame(pcm, rate), expect=True)
print(os.path.basename(path), f"{len(pcm)/2/rate:.1f}초 · {rate}Hz →", [r for r in (resp or []) if "재생" in r or "FAIL" in r])
