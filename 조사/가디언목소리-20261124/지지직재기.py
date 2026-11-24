#!/usr/bin/env python3
"""지지직을 안경 마이크로 잰다 — 같은 문장을 영상 없이(off) · 영상 받으며(on) 번갈아 틀고, 마이크에 들어온 소리의 특징을 적는다.
실행(Rpi5/Demo · 시연 끈 뒤): ~/env/tts/.venv/bin/python ../조사/가디언목소리-20261124/지지직재기.py [회수=3] [off|on|both] [--tag 이름]
🔑 판정 기준은 off(사용자 귀 「깨끗」)와 on(「지지직」)이 갈리는 특징으로 정한다 — 결과.md 「지지직 기준」."""
import glob, json, os, socket, struct, sys, threading, time, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); os.chdir(DEMO)
import config, voice_assistant as va, voice_tts
R = 16000
IP = va.esp_ip()

def load():
    with wave.open(glob.glob(os.path.join(HERE, "견본", "01_*.wav"))[0]) as w:
        rate, pcm = w.getframerate(), w.readframes(w.getnframes())
    a = np.frombuffer(pcm, dtype="<i2"); n = int(rate * 0.5)
    cut = int(np.argmax(np.convolve((a == 0).astype(np.int32), np.ones(n, np.int32), "valid") == n))
    return voice_tts.densify(a[:cut].tobytes()), rate

def cam(stop, out):
    try:
        s = socket.create_connection((IP, 8888), timeout=5); s.settimeout(5); n = 0; t0 = time.time(); buf = b""
        def rd(k):
            nonlocal buf
            while len(buf) < k:
                c = s.recv(65536)
                if not c: raise EOFError
                buf += c
            r, buf = buf[:k], buf[k:]; return r
        while not stop.is_set():
            (ln,) = struct.unpack("<I", rd(4)); rd(ln); n += 1
        out["fps"] = round(n / (time.time() - t0), 1)
    except Exception as e:
        out["fps"] = f"끊김 {type(e).__name__}"

def mic(stop, out):
    try:
        s = socket.create_connection((IP, 8889), timeout=5); s.settimeout(5); b = b""
        while not stop.is_set(): b += s.recv(65536)
        out["mic"] = np.frombuffer(b[:len(b) // 2 * 2], dtype="<i2").astype(np.float64)
    except Exception as e:
        out["mic"] = np.zeros(1); out["err"] = type(e).__name__

def feats(a, ref, rate):
    env = np.abs(a[:len(a) // 160 * 160]).reshape(-1, 160).mean(1)          # 10ms
    thr = max(env[:100].mean() * 4, 60); on = np.where(env > thr)[0]
    if len(on) < 50: return {"오류": "재생 구간을 못 찾음"}
    seg = a[on[0] * 160: on[-1] * 160]
    F = np.abs(np.fft.rfft(seg)) ** 2; f = np.fft.rfftfreq(len(seg), 1 / R); tot = F.sum()
    d = np.abs(np.diff(seg)); rms = np.sqrt((seg ** 2).mean())
    # 20ms 조각마다 4kHz 위 비율 — 지지직이 「전체에 깔리는지」
    k = 320; fr = seg[:len(seg) // k * k].reshape(-1, k); P = np.abs(np.fft.rfft(fr * np.hanning(k), axis=1)) ** 2
    ff = np.fft.rfftfreq(k, 1 / R); loud = P.sum(1) > np.percentile(P.sum(1), 40)
    hi_fr = (P[:, ff > 4000].sum(1) / (P.sum(1) + 1e-9))[loud]
    return {"길이": round(len(seg) / R, 2), "rms": int(rms), "hf4k": round(100 * F[f > 4000].sum() / tot, 1),
            "hf6k": round(100 * F[f > 6000].sum() / tot, 1), "튐": int((d > 6 * rms).sum()),
            "조각hf중앙": round(100 * float(np.median(hi_fr)), 1), "조각hf>30%": round(100 * float((hi_fr > 0.3).mean()), 1)}

def one(spk, pcm, rate, video):
    stop, out = threading.Event(), {}
    th = [threading.Thread(target=mic, args=(stop, out))] + ([threading.Thread(target=cam, args=(stop, out))] if video else [])
    [t.start() for t in th]; time.sleep(2.5)
    resp = spk.send(voice_tts.frame(pcm, rate), expect=True)
    time.sleep(1.0); stop.set(); [t.join(timeout=8) for t in th]
    r = feats(out.get("mic", np.zeros(1)), pcm, rate)
    r.update({"영상": "on" if video else "off", "fps": out.get("fps", "-"), "완료": bool(resp) and any("재생 완료" in x for x in resp)})
    return r, out.get("mic")

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 3
    mode = next((x for x in sys.argv if x in ("off", "on", "both")), "both")
    tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else time.strftime("%H%M%S")
    pcm, rate = load(); spk = va.Speaker(va.esp_ip); rows = []
    for i in range(n):
        for v in ([False, True] if mode == "both" else [mode == "on"]):
            r, m = one(spk, pcm, rate, v); r["회"] = i + 1; rows.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
            if m is not None and i == 0:
                np.save(os.path.join(HERE, f"mic_{tag}_{r['영상']}.npy"), m.astype(np.int16))
            time.sleep(1.5)
    json.dump(rows, open(os.path.join(HERE, f"지지직_{tag}.json"), "w"), ensure_ascii=False, indent=1)
