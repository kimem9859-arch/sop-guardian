#!/usr/bin/env python3
"""가디언 목소리 견본 — 같은 문장을 빠르기 · 합성 단계만 바꿔 만든다(계획 2026-11-24 Task 4).
실행: ~/env/tts/.venv/bin/python 조사/가디언목소리-20261124/견본만들기.py   → 견본/NN_빠르기_단계.wav · 결과.md
합성 경로는 시연과 같다(voice_tts.Tts.synth — 다듬기 · 쉿소리 줄이기 포함). 목소리 종류(F1)는 그대로."""
import os, sys, time, wave
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO)
import config, voice_tts
TEXT = ("지금은 2단계 펌프 퍼지가 진행 중이고, 앞에 보이는 렌치를 쥐고 약 6초 기다리시면 자동으로 3단계로 넘어갑니다.",
        "챔버 압력은 이 시스템이 확인할 수 없습니다.")
COMBOS = [(1.25, 4), (1.1, 4), (1.0, 4), (1.1, 8), (1.0, 8), (1.0, 12), (0.9, 8)]   # 1번 = 지금 설정
tts = voice_tts.Tts()
rows = []
for i, (sp, st) in enumerate(COMBOS, 1):
    config.TTS_ST_SPEED, config.TTS_ST_STEPS = sp, st
    pcm_all, secs, synth = b"", [], []
    for t in TEXT:
        t0 = time.time(); pcm, rate, sec = tts.synth(t); synth.append(time.time() - t0); secs.append(sec)
        pcm_all += pcm + b"\x00\x00" * int(rate * 0.6)
    name = f"{i:02d}_빠르기{sp}_단계{st}.wav"
    with wave.open(os.path.join(HERE, "견본", name), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm_all)
    rows.append((i, sp, st, secs[0], synth[0], secs[1], synth[1], name))
    print(rows[-1], flush=True)
with open(os.path.join(HERE, "결과.md"), "w", encoding="utf-8") as f:
    f.write("# 가디언 목소리 견본 (목소리 F1 · 같은 문장 2개)\n\n| 번호 | 빠르기 | 단계 | 긴 문장 말하는 초 | 긴 문장 합성 초 | 짧은 문장 말하는 초 | 짧은 문장 합성 초 | 파일 |\n|---|---|---|---|---|---|---|---|\n")
    for r in rows:
        f.write(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:.1f} | {r[4]:.1f} | {r[5]:.1f} | {r[6]:.1f} | {r[7]} |\n")
    f.write(f"\n긴 문장({len(TEXT[0])}자) = {TEXT[0]}\n짧은 문장 = {TEXT[1]}\n⚠️ 합성 초는 자가 테스트가 함께 도는 중에 잰 값이라 실제보다 길 수 있다.\n")
