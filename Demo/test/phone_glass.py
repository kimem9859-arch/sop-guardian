#!/usr/bin/env python3
"""휴대폰 마이크 다리 — 휴대폰 앱(IP Webcam)의 소리(`/audio.wav`)를 **안경 마이크처럼**(8889 · 16kHz 16비트) 음성비서에 넘기고,
명령 채널(8890)은 가짜 안경(fake_glass.FakeGlass — 펌웨어와 같은 응답 줄 · 재생 시간만큼 기다렸다 「[재생 완료]」)으로 받는다.
(2026-11-25 현장 — 안경 카메라 고장으로 안경 전체가 멈춤 · 사용자 「휴대폰 마이크로 음성비서」)

실행(Rpi5/Demo · 시연을 휴대폰 모드로 켠 뒤 — SOP_CAMERA_HOST=127.0.0.1 이면 음성비서가 127.0.0.1 의 안경을 찾는다):
  python3 test/phone_glass.py --url http://<휴대폰 주소>:8080/audio.wav [--gain 1.0]

🔑 소리는 TV 로만 난다 — 안경 무음(config.GLASS_SPK_MUTE)이라 음성비서는 여기 8890 에 같은 길이의 무음을 보내고,
   가짜 안경이 그 길이만큼 「재생」한 뒤 「[재생 완료]」를 알려 마이크 귀 닫기 · TV 박자가 그대로 돈다.
🔑 --gain = 휴대폰 마이크 크기를 안경 마이크와 비슷하게 — 음성비서는 안경 마이크가 작아 ×4 로 키워 듣는다(SOP_MIC_GAIN).
"""
import argparse
import os
import struct
import sys
import time
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_glass import CHUNK, RATE, FakeGlass  # noqa: E402


JITTER_SEC = 0.8      # 완충 — 이만큼 모아 두고 일정한 속도로 넘긴다
MAX_SEC = 2.0         # 이보다 쌓이면 오래된 것을 버려 JITTER_SEC 로(늦어짐 상한)


class PhoneGlass(FakeGlass):
    """🔑 휴대폰 소리는 0.3~1.2초씩 멈췄다 몰려왔다(11-25 현장 20초 실측 · 한 번은 3.7초) — 그대로 넘기면 음성비서가
       3초 무수신으로 다시 붙고(반열림) · 몰려온 소리는 「밀렸다」며 2초를 버려 그 사이 「가디언」이 사라졌다.
       → 받는 쪽(읽기 스레드)과 보내는 쪽(마이크 손님)을 나누고, 가운데 완충 통으로 **실시간 속도로 고르게** 넘긴다.
          비면 작은 잡음으로 메워 연결을 살려 두고, 너무 쌓이면 오래된 것부터 버린다."""

    def __init__(self, audio_url, gain=1.0, **kw):
        super().__init__([], **kw)
        self.audio_url, self.gain = audio_url, gain
        self.level, self.fills, self.drops = 0.0, 0, 0
        self._buf = np.zeros(0, np.float32)
        self._lock = __import__("threading").Lock()

    def start(self):
        __import__("threading").Thread(target=self._reader, daemon=True).start()
        return super().start()

    def _phone(self):
        """휴대폰 소리를 연다 → (응답, 레이트, 채널)."""
        r = urllib.request.urlopen(self.audio_url, timeout=8)
        h = r.read(44)
        if h[:4] != b"RIFF":
            raise ValueError("wav 가 아니다")
        ch, rate = struct.unpack("<H", h[22:24])[0], struct.unpack("<I", h[24:28])[0]
        return r, rate, ch

    def _reader(self):
        while not self._stop.is_set():
            try:
                r, rate, ch = self._phone()
                self._log(f"휴대폰 소리 열림 — {rate}Hz · {ch}채널 → 16kHz · 크기 ×{self.gain:g} · 완충 {JITTER_SEC}초")
                carry, pos, tail = b"", 0.0, np.zeros(0, np.float32)
                while not self._stop.is_set():
                    b = r.read1(65536) if hasattr(r, "read1") else r.read(4096)
                    if not b:
                        raise EOFError("휴대폰 소리 끝")
                    b = carry + b
                    k = len(b) // (2 * ch) * (2 * ch)
                    carry, b = b[k:], b[:k]
                    if not b:
                        continue
                    x = np.frombuffer(b, "<i2").astype(np.float32)
                    if ch > 1:
                        x = x.reshape(-1, ch).mean(axis=1)
                    x = np.concatenate([tail, x])
                    step = rate / RATE
                    idx = np.arange(pos, len(x) - 1, step)
                    y = np.interp(idx, np.arange(len(x)), x) * self.gain
                    pos = (idx[-1] + step - (len(x) - 1)) if len(idx) else pos - (len(x) - 1)
                    tail = x[-1:]
                    if len(y):
                        self.level = float(np.sqrt((y ** 2).mean()))
                        with self._lock:
                            self._buf = np.concatenate([self._buf, y.astype(np.float32)])
            except Exception as e:                      # noqa: BLE001
                self._log(f"휴대폰 소리 끊김({type(e).__name__}: {e}) — 1초 뒤 다시 연다")
                self._stop.wait(1)

    def _take(self, n, primed):
        """보낼 n 표본 — (표본들, 채웠나?, primed). 완충이 차기 전 · 비었을 때는 작은 잡음."""
        with self._lock:
            have = len(self._buf)
            if have > MAX_SEC * RATE:                   # 너무 쌓였다 — 오래된 것을 버려 늦어짐을 줄인다
                cut = have - int(JITTER_SEC * RATE)
                self._buf = self._buf[cut:]
                self.drops += 1
                have = len(self._buf)
            if not primed and have >= JITTER_SEC * RATE:
                primed = True
            if primed and have >= n:
                out, self._buf = self._buf[:n], self._buf[n:]
                return out, False, primed
            if primed:                                  # 🔑 모자란 만큼만 메운다 — 다시 0.8초를 모으면 말 중간에 빈틈이 생겼다(11-25 현장)
                out, self._buf = self._buf, np.zeros(0, np.float32)
                pad = np.asarray(self._noise(n - len(out)), np.float32) * 0.3
                return np.concatenate([out, pad]), True, primed
        return np.asarray(self._noise(n), np.float32) * 0.3, True, False

    def _mic_loop(self):
        n_conn = 0
        step = CHUNK / RATE
        while not self._stop.is_set():
            c = self._accept(self._mic_srv)
            if c is None:
                return
            n_conn += 1
            self._log(f"마이크 업링크 연결됨 (8889 · {n_conn}번째) — 휴대폰 소리를 고르게 흘린다")
            c.settimeout(self.write_block_sec)
            primed, nxt = False, time.monotonic()
            while not self._stop.is_set():
                y, filled, primed = self._take(CHUNK, primed)
                if filled:
                    self.fills += 1
                if not self._push(c, [int(v) for v in np.clip(y, -32000, 32000)], realtime=False):
                    break
                nxt += step
                d = nxt - time.monotonic()
                if d > 0:
                    time.sleep(d)
                else:
                    nxt = time.monotonic()
            try:
                c.close()
            except OSError:
                pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="휴대폰 소리 주소(예: http://10.183.227.149:8080/audio.wav)")
    ap.add_argument("--gain", type=float, default=1.0)
    a = ap.parse_args()
    g = PhoneGlass(a.url, gain=a.gain, host="127.0.0.1").start()
    print(f"[휴대폰 마이크] 8889(마이크) · 8890(명령) 에서 음성비서를 기다린다", flush=True)
    while True:
        time.sleep(10)
        print(f"[휴대폰 마이크] 소리 크기(RMS) {g.level:.0f} · 빈 곳 메움 {g.fills}조각 · 늦어서 버림 {g.drops}번", flush=True)
        g.fills = g.drops = 0


if __name__ == "__main__":
    main()
