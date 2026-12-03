#!/usr/bin/env python3
"""시연 안내 — 집 연결 확인(계획 Task 9a) · 진짜 음성비서 + 진짜 안내 프로그램 + 가짜 안경(fake_glass) + 가짜 시연 상태.

실행: ~/env/tts/.venv/bin/python ~/lab/guide-demo/20261018/연결확인.py
확인하는 것(프로세스 사이 연결 — 화면 · 카메라 · 실제 소리 · 손 장면은 학교):
  ① 안내 모드 켬 + 작업 시작 → 안내 프로그램이 1-1 부터 요청 → 음성비서가 가짜 안경으로 재생 → 응답 → 다음 문장
  ② 노랑 눌림(대기) → 4-1 · 대기 끝 → 4-2
  ③ 5-1 중 계획에 없던 차단 → 알림이 색 이름판(alert_block_B2_c) · 끊긴 5-1 은 알림 뒤 · 13-1 · 풀리면 5-1 다시
  ④ 음성 사건 거울(voice.json)이 생긴다 · 끔으로 바꾸면 안내가 멈춘다
🔴 /dev/shm 의 실제 상태 파일을 쓴다 — 시연 · 음성비서가 떠 있으면 하지 않는다(시작할 때 확인).
"""
import json
import os
import subprocess
import sys
import time

DEMO = os.path.expanduser("~/sop-project/Rpi5/Demo")
sys.path.insert(0, DEMO)
sys.path.insert(0, os.path.join(DEMO, "test"))
import config                                  # noqa: E402
from rehearse_glass import LiveGlass            # noqa: E402 — 마이크 연결을 열어 둔 채 잡음(집 리허설과 같은 가짜 안경)
from state_publisher import StatePublisher     # noqa: E402

OUT = os.path.dirname(os.path.abspath(__file__))
TTS_PY = os.path.expanduser("~/env/tts/.venv/bin/python")
VA_LOG, G_LOG = os.path.join(OUT, "연결_음성비서.log"), os.path.join(OUT, "연결_안내.log")
fails = []


def check(cond, msg):
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)
    if not cond:
        fails.append(msg)


def text(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def wait_for(pred, sec, step=0.2):
    end = time.time() + sec
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return False


def said(sid):
    return f"▶ {sid}" in text(G_LOG)


if subprocess.run(["pgrep", "-f", "voice_assistant.py|demo_guide.py|Demo/main.py"], capture_output=True).stdout:
    sys.exit("시연 · 음성비서 · 안내 프로그램이 떠 있다 — 끄고 다시")

g = LiveGlass(host="127.0.0.1")
g.start()
pub, hpub = StatePublisher(), StatePublisher(name=config.HAND_STATE_FILE)
st = {"세션": False, "비상정지": False, "EMO신호없음": False, "안내모드": True}
pub.publish(st)
hpub.publish({"roi": None, "level": 0, "공구단계": None, "손판정끔": False, "seq": 0, "t_ms": 0})
procs = []
try:
    env = dict(os.environ, SOP_LLM="0")
    procs.append(subprocess.Popen([TTS_PY, "voice_assistant.py", "--ip", "127.0.0.1"], cwd=DEMO, env=env,
                                  stdout=open(VA_LOG, "w"), stderr=subprocess.STDOUT, start_new_session=True))
    print("음성비서 띄움 — 준비 기다림", flush=True)
    check(wait_for(lambda: "STT 준비됨" in text(VA_LOG), 120), "음성비서 준비(STT)")
    procs.append(subprocess.Popen(["python3", "demo_guide.py"], cwd=DEMO,
                                  stdout=open(G_LOG, "w"), stderr=subprocess.STDOUT, start_new_session=True))
    check(wait_for(lambda: "시연 안내 프로그램 시작" in text(G_LOG), 30), "안내 프로그램 시작")
    time.sleep(1.0)

    print("\n① 작업 시작 → 1-1 … 3-1", flush=True)
    st.update(세션=True, 현재단계=1, 현재버튼="B1", 상태="PROCESS RUN", 서브진행=None, 결과=None)
    pub.publish(st)
    check(wait_for(lambda: said("3-1"), 90), "1-1 → 3-1 까지 차례대로 요청 · 재생 · 응답")
    check("📣 안내 → cue_g1_1" in text(VA_LOG), "음성비서가 cue_g1_1 을 냈다")

    print("\n② 노랑 눌림 → 4-1 · 대기 끝 → 4-2", flush=True)
    time.sleep(2.0)
    st.update(서브진행={"상태": "진행 중", "남은초": 5, "공구충족": False, "공구오답": None})
    pub.publish(st)
    check(wait_for(lambda: said("4-1"), 15), "노랑 눌림 → 4-1")
    time.sleep(5.0)
    st.update(현재단계=2, 현재버튼="B2", 서브진행=None)
    pub.publish(st)
    check(wait_for(lambda: said("4-2"), 20), "대기 끝 → 4-2")

    print("\n③ 5-1 중 계획에 없던 차단", flush=True)
    check(wait_for(lambda: said("5-1"), 20), "5-1 시작")
    time.sleep(0.8)
    st.update(상태="BLOCK")
    pub.publish(st)
    check(wait_for(lambda: "🔔 알림 → alert_block_B2_c" in text(VA_LOG), 15), "알림 = 색 이름판 alert_block_B2_c")
    check(wait_for(lambda: said("13-1 (다시 · 예외)"), 20), "알림 뒤 13-1")
    time.sleep(6.0)
    st.update(상태="PROCESS RUN")
    pub.publish(st)
    check(wait_for(lambda: text(G_LOG).count("▶ 5-1") >= 2, 20), "풀린 뒤 5-1 다시(6-1 로 건너뛰지 않음)")
    vj = os.path.join(config.CUE_SHM_DIR, config.GUIDE_VOICE_FILE)
    kinds = [e[1] for e in (json.load(open(vj)).get("events") or [])] if os.path.exists(vj) else []
    check("alert" in kinds and "play_end" in kinds, f"음성 사건 거울 voice.json({sorted(set(kinds))})")

    gl, vl = text(G_LOG), text(VA_LOG)
    check(gl.count("소리 못 냄") == 0 and gl.count("응답 없음") == 0, f"안내 소리가 모두 재생 확인됨(못 냄 {gl.count('소리 못 냄')} · 응답 없음 {gl.count('응답 없음')})")
    check("재생이 확인되지 않았다" not in vl and "다시 붙인다" not in vl, "음성비서 재생 실패 · 다시 붙기 없음")
    check(vl.count("📣 안내 →") >= 10 and vl.count("· 재생됨") >= 10, f"안내 재생됨 {vl.count('· 재생됨')}건")

    print("\n④ 끔 → 멈춤", flush=True)
    st.update(안내모드=False)
    pub.publish(st)
    check(wait_for(lambda: "안내 끔" in text(G_LOG), 10), "끄면 안내 프로그램이 멈춘다")
finally:
    for p in procs:
        try:
            os.killpg(p.pid, 15)
        except OSError:
            pass
    time.sleep(1.5)
    g.stop()
    for f in (os.path.join(config.STATE_SHM_DIR, "state.json"), os.path.join(config.STATE_SHM_DIR, config.HAND_STATE_FILE),
              os.path.join(config.CUE_SHM_DIR, config.GUIDE_VOICE_FILE)):
        try:
            os.remove(f)
        except OSError:
            pass
print(f"\n{'✅ 연결 확인 통과' if not fails else f'❌ {len(fails)}건'} — 기록 {VA_LOG} · {G_LOG}")
sys.exit(1 if fails else 0)
