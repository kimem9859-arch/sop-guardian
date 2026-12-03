#!/usr/bin/env python3
"""지지직을 순음으로 잰다 — 1kHz 순음을 틀고 안경 마이크에 들어온 소리에서 ① 순음 밖 잡음 ② 순음이 끊긴 조각을 센다.
스피커가 마이크에서 멀어(콘솔 안) 말소리로는 못 가른다 — 순음은 좁은 대역만 보면 되므로 약해도 잡힌다.
실행(Rpi5/Demo · 시연 끈 뒤): ~/env/tts/.venv/bin/python ../조사/가디언목소리-20261124/순음재기.py [회수=5] [--tag 이름] [--hz 1000]"""
import json, os, socket, struct, sys, threading, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); os.chdir(DEMO)
import voice_assistant as va, voice_tts
R = 16000; IP = va.esp_ip()
HZ = int(sys.argv[sys.argv.index("--hz") + 1]) if "--hz" in sys.argv else 1000

def cam(stop, out):
    n, t0 = 0, time.time()
    try:
        s = socket.create_connection((IP, 8888), timeout=5); s.settimeout(5); buf = b""
        while not stop.is_set():
            while len(buf) < 4: buf += s.recv(65536)
            (ln,) = struct.unpack("<I", buf[:4])
            while len(buf) < 4 + ln: buf += s.recv(65536)
            buf = buf[4 + ln:]; n += 1
    except Exception as e:
        out["cam_err"] = type(e).__name__
    out["fps"] = round(n / max(time.time() - t0, 0.1), 1)

class Mic:
    """마이크를 한 번 붙여 계속 받는다 — 회차마다 새로 붙으면 펌웨어가 옛 손님을 놓기 전이라 자주 빈다."""
    def __init__(self):
        self.b = bytearray(); self.drops = 0; self.stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()
    def _run(self):
        while not self.stop.is_set():
            try:
                s = socket.create_connection((IP, 8889), timeout=4); s.settimeout(4)
                while not self.stop.is_set():
                    c = s.recv(65536)
                    if not c: raise EOFError
                    self.b += c
            except Exception:
                self.drops += 1; time.sleep(0.5)
    def mark(self): return len(self.b) // 2
    def cut(self, a, b): return np.frombuffer(bytes(self.b[a * 2:b * 2]), dtype="<i2").astype(np.float64)


def analyze(a):
    k = 320                                             # 20ms 조각
    w = a[:len(a) // k * k].reshape(-1, k)
    if len(w) < 60: return {"오류": f"마이크 {len(a)/R:.1f}초뿐"}
    P = np.abs(np.fft.rfft(w * np.hanning(k), axis=1)) ** 2; f = np.fft.rfftfreq(k, 1 / R)
    tone = (np.abs(f - HZ) <= 75); harm = np.zeros_like(tone)
    for h in (2, 3, 4, 5, 6, 7):
        harm |= np.abs(f - HZ * h) <= 75
    band = (f >= 300) & ~tone & ~harm                   # 순음 · 배음 밖(300Hz 위)
    T = P[:, tone].sum(1); N = P[:, band].sum(1)
    on = T > T.max() * 0.1
    idx = np.where(on)[0]
    if len(idx) < 40: return {"오류": "순음 구간을 못 찾음"}
    i0, i1 = idx[0] + 3, idx[-1] - 3                     # 앞뒤 끝은 뺀다
    Ts, Ns = T[i0:i1], N[i0:i1]
    quiet = np.r_[N[:max(idx[0] - 3, 1)], N[idx[-1] + 4:]]  # 재생 앞뒤 = 바탕 잡음
    floor = np.median(quiet) if len(quiet) > 5 else np.nan
    return {"순음초": round((i1 - i0) * k / R, 2), "순음크기": int(np.sqrt(np.median(Ts))),
            "잡음배": round(float(np.median(Ns) / floor), 2),           # 순음 밖 잡음이 바탕의 몇 배(중앙)
            "잡음배_상위10%": round(float(np.percentile(Ns, 90) / floor), 2),
            "끊긴조각%": round(100 * float((Ts < np.median(Ts) * 0.25).mean()), 1),   # 순음이 1/4 아래로 꺼진 20ms 조각
            "순음흔들림%": round(100 * float(np.std(np.sqrt(Ts)) / np.mean(np.sqrt(Ts))), 1)}

def one(spk, pcm, rate, video, m):
    stop, out = threading.Event(), {}
    th = [threading.Thread(target=cam, args=(stop, out))] if video else []
    [t.start() for t in th]; d0 = m.drops; a = m.mark(); time.sleep(2.0)
    resp = spk.send(voice_tts.frame(pcm, rate), expect=True)
    time.sleep(1.5); b = m.mark(); stop.set(); [t.join(timeout=8) for t in th]
    r = analyze(m.cut(a, b))
    r.update({"영상": "on" if video else "off", "fps": out.get("fps", "-"), "마이크끊김": m.drops - d0,
              "완료": bool(resp) and any("재생 완료" in x for x in resp)})
    return r

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 5
    tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else time.strftime("%H%M%S")
    rate = 22050
    pcm = (0.9 * 32000 * np.sin(2 * np.pi * HZ * np.arange(rate * 4) / rate)).astype("<i2").tobytes()
    spk = va.Speaker(va.esp_ip); rows = []; m = Mic(); time.sleep(2.0)
    for i in range(n):
        for v in (False, True):
            r = one(spk, pcm, rate, v, m); r["회"] = i + 1; rows.append(r); print(json.dumps(r, ensure_ascii=False), flush=True); time.sleep(1.0)
    json.dump(rows, open(os.path.join(HERE, f"순음_{tag}.json"), "w"), ensure_ascii=False, indent=1)
    for v in ("off", "on"):
        g = [x for x in rows if x["영상"] == v and "오류" not in x]
        if g:
            print(v, "n=%d" % len(g), {k: round(float(np.median([x[k] for x in g])), 2) for k in ("잡음배", "잡음배_상위10%", "끊긴조각%", "순음흔들림%")},
                  "범위 잡음배", min(x["잡음배"] for x in g), "~", max(x["잡음배"] for x in g))
