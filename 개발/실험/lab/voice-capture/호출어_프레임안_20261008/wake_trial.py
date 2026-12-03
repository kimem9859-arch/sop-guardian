#!/usr/bin/env python3
"""호출어·질문 인식 시험 — 실제 음성비서를 그대로 띄우고 「답하기」만 막는다.

저장소 코드는 고치지 않는다. 띠링(호출어 인식 신호)은 그대로 난다 — 사용자가 질문할 때를 알아야 한다.
실행: cd Rpi5/Demo && ~/env/tts/.venv/bin/python <이 파일> <ESP32 IP> <기록 폴더>
"""
import os
import sys

ip, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
# 🔑 config·voice_assistant 가 import 때 읽으므로 그 전에 둔다
os.environ["SOP_LLM"] = "0"               # LLM 을 데우지 않는다
os.environ["SOP_VOICE_ALERTS"] = "0"      # GUI 가 없으니 알림도 끈다
os.environ["SOP_VOICE_AUDIO"] = out       # 마이크 전체·발화별 wav/txt
os.environ["SOP_VOICE_METRICS"] = os.path.join(out, "metrics.jsonl")

sys.path.insert(0, os.getcwd())
import voice_assistant as va              # noqa: E402


def no_answer(self, text, tool_q, m):
    m["답변출처"] = "시험-무응답"
    va.log(f"🧪 질문 받음(답 안 함): {text}")


va.Assistant._answer = no_answer

# 🧪 시험용 증폭 — VAD·STT 로 가는 소리만 키운다(마이크_전체.wav 는 원본 그대로 남는다)
GAIN = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
if GAIN != 1.0:
    import numpy as np
    import voice_mic
    _pull = voice_mic.MicReceiver.pull

    def pull_gain(self, now=None):
        a = _pull(self, now)
        return np.clip(a.astype(np.int32) * GAIN, -32768, 32767).astype(np.int16)

    voice_mic.MicReceiver.pull = pull_gain
    va.log(f"🧪 시험용 증폭 ×{GAIN:g}")

sys.argv = ["voice_assistant.py", "--ip", ip]
va.main()
