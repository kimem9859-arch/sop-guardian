#!/usr/bin/env python3
"""안경 영상(8888) · 마이크(8889)를 받아서 버린다 — 「시연 중처럼 안경이 영상 · 소리를 보내는 상태」를 만든다(지지직 원인 가리기).
실행: python3 영상받기.py [초=40] [mic]   · 끝나면 받은 장 수 · fps 를 적는다. 🔴 시연을 끈 뒤에."""
import socket, struct, sys, threading, time
ip = open("/home/pi/sop-project/Rpi5/Demo/.camera_ip").read().strip()
sec = float(sys.argv[1]) if len(sys.argv) > 1 else 40
stop = time.time() + sec
import os
FPS = float(os.environ.get("FPS", "0"))
def cam():
    s = socket.create_connection((ip, 8888), timeout=5); s.settimeout(5); n = 0; t0 = time.time()
    def rd(k):
        b = b""
        while len(b) < k:
            c = s.recv(k - len(b))
            if not c: raise EOFError
            b += c
        return b
    try:
        while time.time() < stop:
            (ln,) = struct.unpack("<I", rd(4))
            if not 0 < ln < 2_000_000: (ln,) = struct.unpack(">I", struct.pack("<I", ln))
            rd(ln); n += 1
            if FPS: time.sleep(max(0, t0 + n / FPS - time.time()))    # 천천히 받는다 — 안경의 전송이 밀려 덜 쏜다
    except Exception as e:
        print("영상 끊김", type(e).__name__, e)
    print(f"영상 {n}장 · {n/(time.time()-t0):.1f}fps", flush=True)
def mic():
    try:
        s = socket.create_connection((ip, 8889), timeout=5); s.settimeout(5); b = 0
        while time.time() < stop: b += len(s.recv(65536))
        print(f"마이크 {b/2/16000:.1f}초 분량 받음", flush=True)
    except Exception as e:
        print("마이크 끊김", type(e).__name__, e)
th = [threading.Thread(target=cam)] + ([threading.Thread(target=mic)] if "mic" in sys.argv else [])
[t.start() for t in th]; [t.join() for t in th]
