# -*- coding: utf-8 -*-
"""개발보고서 S/W 주요 기능 「음성 안내 출력」 칸 — 시연 고정 음성 알림 두 문장의 합성 파형(지금 TTS = Supertonic 2).
입력 wav = 파이1 에서 Demo/voice_tts.Tts().synth 로 만든 것(2026-10-16 · 저장소 밖 스크립트 cap_tts.py) · 문장 = D/voice_card.py:214 · 219
실행: python3 g_tts파형.py <경고.wav> <차단.wav> <출력.png>
"""
import sys, wave, array
from PIL import Image, ImageDraw, ImageFont

FONT = "/home/kimem/.fonts/Pretendard-Medium.otf"
W, H, PAD = 1200, 520, 40
img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
f1, f2 = ImageFont.truetype(FONT, 30), ImageFont.truetype(FONT, 22)
d.text((PAD, 18), "TTS 합성 결과 — Supertonic 2 · 22,050Hz", font=f1, fill="#1F4E79")
rows = [("경고 음성 알림", "순서가 다르니 손을 떼고 B2 버튼을 누르세요.", sys.argv[1], "#C2703F"),
        ("차단 음성 알림", "차단 중이니 차단 해제를 누른 뒤 B2 버튼부터 다시 누르세요.", sys.argv[2], "#C0504D")]
for k, (tag, text, path, col) in enumerate(rows):
    with wave.open(path) as w:
        rate = w.getframerate(); x = array.array("h", w.readframes(w.getnframes()))
    sec = len(x) / rate
    top = 80 + k * 215
    d.text((PAD, top), f"{tag} · {sec:.2f}초", font=f2, fill=col)
    d.text((PAD, top + 30), f"「{text}」", font=f2, fill="#6B7A88")
    y0, hh, x0, ww = top + 70, 120, PAD, W - 2 * PAD
    d.rectangle([x0, y0, x0 + ww, y0 + hh], outline="#CBDCEF", fill="#F7F9FB")
    mid = y0 + hh / 2; n = len(x); step = max(1, n // ww)
    peak = max(1, max(abs(v) for v in x))              # 가장 큰 진폭에 맞춰 보이게(소리 크기는 바꾸지 않음)
    for i in range(ww):
        seg = x[i * step:(i + 1) * step]
        if not seg:
            break
        lo, hi = min(seg) / peak, max(seg) / peak
        d.line([(x0 + i, mid - hi * hh / 2 * 0.95), (x0 + i, mid - lo * hh / 2 * 0.95)], fill=col)
img.save(sys.argv[3]); print("생성:", sys.argv[3], img.size)
