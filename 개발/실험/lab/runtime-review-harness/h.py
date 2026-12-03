"""관점 B 하네스 — 실제 SafetyConsole 을 기본 설정(애니메이션 켬)으로 만들고 이벤트 루프를 돌리며
실제 CameraThread(스레드) + 가짜 ESP32 TCP + 가짜 검출기·손·공구 게이트로 시나리오를 끝까지 민다.

실행: python3 h.py <Demo 경로> <시나리오 이름>
종료 코드: 0 = 끝까지 옴 · 3 = 드라이버 쪽 파이썬 예외 · 134/-6 = PyQt 슬롯 예외 abort
"""
import os
import socket
import struct
import sys
import threading
import time
import traceback
import types
import faulthandler

DEMO = os.path.abspath(sys.argv[1])
SCEN = sys.argv[2]
SUB_SEC = float(os.environ.get("H_SUB_SEC", "2"))
SHM = os.environ.get("H_SHM", "/tmp/claude-1000/review-B-harness/shm")
sys.path.insert(0, DEMO)
os.chdir(DEMO)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
faulthandler.enable()

import cv2
import numpy as np

# ------------------------------------------------------------------ 가짜 버튼 검출기
# 회전 뒤 프레임(480×640) 좌표. 링(25px)이 겹치지 않게 띄운다.
BOXES = {0: (20, 40, 110, 130), 1: (170, 40, 260, 130), 2: (320, 40, 410, 130),
         3: (20, 250, 110, 340), 4: (320, 450, 410, 540)}
CENTER = {n: ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)
          for n, b in zip(("B1", "B2", "B3", "B4", "EMO"), BOXES.values())}
NEUTRAL = (200, 600)          # 어떤 버튼·링에도 들지 않는 자리(공구 쥔 손)


class FakeDet:
    backend_name = "가짜"
    NAMES = {0: "B1", 1: "B2", 2: "B3", 3: "B4", 4: "EMO"}

    def __init__(self):
        self.fail_next = 0
        self.fail_always = False
        self.calls = 0

    def class_name(self, i):
        return self.NAMES[i]

    def detect(self, frame):
        self.calls += 1
        if self.fail_always or self.fail_next > 0:
            if self.fail_next > 0:
                self.fail_next -= 1
            raise RuntimeError("HAILO_TIMEOUT(가짜)")
        return [(k, 0.9, *b) for k, b in BOXES.items()]

    def close(self):
        pass


DET = FakeDet()
_m = types.ModuleType("detector")
_m.create_detector = lambda: DET
sys.modules["detector"] = _m

HAND = types.SimpleNamespace(pos=None)


class FakeHand:
    def __init__(self, log=None):
        self.available = True
        self.reason = ""

    def detect(self, frame, draw_on=None):
        p = HAND.pos
        if p is not None and draw_on is not None:
            cv2.circle(draw_on, p, 6, (0, 255, 0), -1)
        return p


TOOL = types.SimpleNamespace(mode=None)   # None(결과 없음) | "wrong" | "right" | "empty"
REAL_GATE = os.environ.get("H_REAL_GATE") == "1"


def set_tool(mode):
    """공구 검출 결과를 정한다 — 가짜 게이트면 바로, 실제 게이트면 가짜 워커가 읽는 파일로."""
    TOOL.mode = mode
    with open(os.path.join(SHM, "tool_mode"), "w") as f:
        f.write(mode or "none")


class FakeGate:
    """공구 게이트 대역 — 카메라 스레드가 request/poll 을 부르고, 결과는 실제 tool_signal 로 나간다."""

    def __init__(self, log=None):
        self._log = log or (lambda m: None)
        self.on = False
        self.q = []
        self.lock = threading.Lock()
        self.starts = self.stops = 0

    def start(self):
        with self.lock:
            self.on = True
            self.starts += 1

    def stop(self):
        with self.lock:
            self.on = False
            self.stops += 1
            self.q.clear()

    @property
    def available(self):
        with self.lock:
            return self.on

    def request(self, frame, fingertip):
        with self.lock:
            if not self.on or TOOL.mode is None:
                return
            if TOOL.mode == "wrong":
                dets = [("driver-in-hand", 0.9, 150.0, 550.0, 250.0, 630.0)]
            elif TOOL.mode == "right":
                dets = [("wrench-in-hand", 0.9, 150.0, 550.0, 250.0, 630.0)]
            else:
                dets = []
            self.q.append((dets, fingertip))

    def poll(self):
        with self.lock:
            return self.q.pop(0) if self.q else None


# ------------------------------------------------------------------ 가짜 ESP32
class FakeCam:
    def __init__(self, interval=0.1):
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(4)
        self.srv.settimeout(0.2)
        self.port = self.srv.getsockname()[1]
        self.conns = 0
        self.clients = []
        self.interval = interval
        self.refuse = False
        self.garbage = False
        self._stop = False
        img = np.full((480, 640, 3), 90, np.uint8)
        cv2.putText(img, "FAKE ESP32", (100, 240), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 3)
        ok, buf = cv2.imencode(".jpg", img)
        self._frame = struct.pack("<I", len(buf)) + buf.tobytes()
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while not self._stop:
            try:
                c, _ = self.srv.accept()
            except OSError:
                time.sleep(0.05)
                continue
            if self.refuse:
                c.close()
                continue
            self.conns += 1
            self.clients.append(c)
            threading.Thread(target=self._send, args=(c,), daemon=True).start()

    def _send(self, c):
        try:
            while not self._stop:
                if self.garbage:
                    c.sendall(struct.pack("<I", 20) + b"x" * 20)   # JPEG 가 아닌 20바이트
                else:
                    c.sendall(self._frame)
                time.sleep(self.interval)
        except OSError:
            pass
        finally:
            try:
                c.close()
            except OSError:
                pass

    def set_listen(self, on):
        """ESP32 전원 끔(연결 거절) ↔ 켬 — 같은 포트를 닫았다 다시 연다."""
        if not on:
            self.srv.close()
            return
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", self.port))
        self.srv.listen(4)
        self.srv.settimeout(0.2)

    def drop(self):
        """지금 붙은 손님을 모두 끊는다(ESP32 리셋·Wi-Fi 끊김 흉내)."""
        for c in list(self.clients):
            try:
                c.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                c.close()
            except OSError:
                pass
        self.clients.clear()

    def close(self):
        self._stop = True
        self.drop()
        self.srv.close()


CAM = FakeCam()

# ------------------------------------------------------------------ 설정(기본값 유지 + HW 끔)
import config
config.RECORDING_ENABLED = False
config.GPIO_INPUT_ENABLED = False
config.INTERLOCK_ENABLED = False
config.CAMERA_TCP_HOST = "127.0.0.1"
config.HAND_ENABLED = True
config.TOOL_ENABLED = True
os.makedirs(SHM, exist_ok=True)
if hasattr(config, "STATE_SHM_DIR"):
    config.STATE_SHM_DIR = os.path.join(SHM, "state")
config.TOOL_SHM_DIR = os.path.join(SHM, "tool")
if os.environ.get("H_ANIM") == "0":
    config.UI_ANIMATION = False
if REAL_GATE:
    config.TOOL_WORKER_PYTHON = sys.executable
    config.TOOL_MODEL_PATH = os.path.abspath(__file__)       # 있기만 하면 된다
set_tool(None)

ITL = os.environ.get("H_ITL") == "1"
ITL_DEV = os.path.join(SHM, "ttyFAKE0")
if ITL:
    import tempfile
    config.INTERLOCK_ENABLED = True
    config.INTERLOCK_BOOT_WAIT_SEC = 0.05
    config.INTERLOCK_RECONNECT_DELAY_SEC = 0.3
    config.find_interlock_port = lambda: ((ITL_DEV, None) if os.path.exists(ITL_DEV)
                                          else (None, "장치를 못 찾았다(가짜)"))
    import interlock as _itl

    class _FakeSerial:
        ack = True
        opened = []

        def __init__(self, port, baud, timeout=None, write_timeout=None):
            if not str(port).startswith(SHM):
                raise RuntimeError(f"실제 장치를 열려고 했다: {port}")
            if not os.path.exists(port):
                raise OSError(f"no such port {port}")
            self.port = port
            self.is_open = True
            self.writes = []
            self._acks = 0
            _FakeSerial.opened.append(self)

        def write(self, b):
            if not os.path.exists(self.port):
                raise OSError("device gone")
            self.writes.append(b.decode().strip())
            if _FakeSerial.ack:
                self._acks += 1

        def flush(self):
            pass

        def readline(self):
            if self._acks:
                self._acks -= 1
                return b"ACK\n"
            time.sleep(0.2)
            return b""

        def reset_input_buffer(self):
            self._acks = 0

        def close(self):
            self.is_open = False

    _itl.serial = types.SimpleNamespace(Serial=_FakeSerial)
    open(ITL_DEV, "w").close()
print(f"[H] UI_ANIMATION={config.UI_ANIMATION} SUB_SEC={SUB_SEC} DEMO={DEMO}", flush=True)

from PyQt6.QtCore import Qt, QTimer, QAbstractAnimation, QVariantAnimation
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtTest import QTest

app = QApplication.instance() or QApplication([])
# main.py 와 같은 앱 전역 스타일(시연 실행과 같은 조건)
app.setStyleSheet(f"""
    QMainWindow  {{ background-color: {config.BG_PRIMARY}; }}
    QWidget      {{ background-color: {config.BG_PRIMARY}; color: {config.TEXT_PRIMARY}; font-family: '{config.UI_FONT_FAMILY}', sans-serif; }}
    QScrollBar:vertical {{ background: {config.BG_PANEL}; width: 8px; border: none; }}
    QScrollBar::handle:vertical {{ background: {config.BORDER_COLOR}; border-radius: 4px; min-height: 20px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
""")

import camera_thread as ct
ct.HandTracker = FakeHand
if REAL_GATE:
    import tool_gate as _tg
    _tg._WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_tool_worker.py")
else:
    ct.ToolGate = FakeGate
ct.TOOL_GATE_AVAILABLE = True
ct.CAMERA_TCP_PORT = CAM.port
if os.environ.get("H_FAST_RECONNECT") == "1":
    ct.TCP_RECONNECT_DELAY_SEC = 0.3

import safety_console as sc
from fsm import State
import recipe as _recipe_mod
_orig_load = sc.load_recipe


def _short_recipe(*a, **k):
    r = _orig_load(*a, **k)
    for s in r["steps"]:
        if s.get("sub"):
            s["sub"]["sec"] = SUB_SEC
    return r


sc.load_recipe = _short_recipe

win = sc.SafetyConsole()
_W, _H = (int(v) for v in os.environ.get("H_SIZE", "1280x720").split("x"))
win.resize(_W, _H)
win.show()
win._relayout()

PROBLEMS = []


def log(msg):
    print(f"[H {time.monotonic():9.2f}] {msg}", flush=True)


def wait(ms):
    QTest.qWait(int(ms))


def key(ch):
    if ch == "ESC":
        QTest.keyClick(win, Qt.Key.Key_Escape)
    else:
        QTest.keyClick(win, ch)


def click(w):
    QTest.mouseClick(w, Qt.MouseButton.LeftButton)


def hand(where):
    """손끝을 옮긴다. where = 버튼 이름 · "neutral" · None(손 없음)."""
    HAND.pos = None if where is None else (NEUTRAL if where == "neutral" else CENTER[where])


def running_anims():
    return [a for a in win.findChildren(QVariantAnimation)
            if a.state() == QAbstractAnimation.State.Running]


def sheet_open():
    return win._any_sheet_open()


def snap():
    f = win.fsm
    sub = win._sub
    return dict(
        state=f.state.value, step=f.expected_step, emo=getattr(f, "emo_active", None),
        alert=win.alert.mode, alert_vis=not win.alert.isHidden(),
        sub=(sub.label if sub else None), paused=(getattr(sub, "paused", None) if sub else None),
        elapsed=(round(sub.elapsed_sec, 1) if sub else None),
        gauge=not win.gauge_panel.isHidden(), scrim=not win.scrim.isHidden(),
        cta=not win.btn_cta.isHidden(), toolscan=win.camera_thread._tool_scan,
        pulse=win.alert._pulse.active(), result=not win.result_panel.isHidden(),
        anims=len(running_anims()), conns=CAM.conns, unread=win._unread,
    )


def inv(tag, allow=()):
    """상태 불변식 — 어긋나면 PROBLEMS 에 남기고 계속 간다."""
    s = snap()
    sub = win._sub
    p = []
    st = s["state"]
    if st == "BLOCK" and s["alert"] != "block":
        p.append(f"BLOCK 인데 배너 {s['alert']}")
    if st == "WARNING" and s["alert"] != "order":
        p.append(f"WARNING 인데 배너 {s['alert']}")
    if st not in ("BLOCK", "WARNING") and s["alert"] in ("block", "order"):
        p.append(f"{st} 인데 배너 {s['alert']}")
    if s["alert"] == "tool" and not (sub is not None and sub.wrong_tool):
        p.append("공구 배너인데 오답 공구 없음")
    if bool(s["alert"]) != s["alert_vis"]:
        p.append(f"배너 mode={s['alert']} 인데 보임={s['alert_vis']}")
    if st in ("BLOCK", "IDLE") and sub is not None:
        p.append(f"{st} 인데 서브 {s['sub']} 남음")
    if sub is not None and hasattr(sub, "paused") and sub.paused != (st == "WARNING"):
        p.append(f"서브 일시정지={sub.paused} 인데 상태 {st}")
    if s["gauge"] != bool(sub is not None and sub.is_active):
        p.append(f"게이지 보임={s['gauge']} 인데 서브={s['sub']}")
    want_scrim = sheet_open() or s["alert"] is not None
    if s["scrim"] != want_scrim:
        p.append(f"스크림 {s['scrim']} ≠ 계산 {want_scrim}")
    want_cta = st == "IDLE" and not sheet_open()
    if s["cta"] != want_cta:
        p.append(f"CTA {s['cta']} ≠ 계산 {want_cta}")
    want_scan = bool(sub is not None and sub.is_active and sub.needs_tool)
    if s["toolscan"] != want_scan:
        p.append(f"공구 스캔 {s['toolscan']} ≠ 계산 {want_scan}")
    if s["pulse"] != (s["alert"] == "block"):
        p.append(f"차단 맥박 {s['pulse']} 인데 배너 {s['alert']}")
    gp = win.gauge_panel
    if (gp._pulse_text.active() or gp._pulse_state.active()) and gp.isHidden():
        p.append("게이지가 숨었는데 공구 글자 맥박이 돈다")
    p = [x for x in p if not any(a in x for a in allow)]
    log(f"{tag}: {s}" + (f"  ❌ {p}" if p else ""))
    for x in p:
        PROBLEMS.append(f"{tag}: {x}")
    return s


def answer_modal(yes=True, delay=300):
    def _do():
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QMessageBox) and w.isVisible() and w.isModal():
                b = w.button(QMessageBox.StandardButton.Yes if yes else QMessageBox.StandardButton.No)
                if b is not None:
                    log(f"모달 응답 {'예' if yes else '아니오'}: {w.windowTitle()}")
                    b.click()
                    return
        log("⚠ 응답할 모달이 없다")
    QTimer.singleShot(delay, _do)


def wait_until(cond, ms=8000, step=50, what=""):
    t0 = time.monotonic()
    while time.monotonic() - t0 < ms / 1000:
        if cond():
            return True
        wait(step)
    log(f"⚠ 시간 초과: {what}")
    PROBLEMS.append(f"시간 초과: {what}")
    return False


def start_work():
    if win.btn_cta.isHidden():
        log(f"⚠ 작업 시작 버튼이 안 보인다(상태 {win.fsm.state.value}) — 누르지 않는다")
        return
    click(win.btn_cta)
    wait(300)


def dwell_warn(roi="B3", settle=600):
    hand(roi)
    ok = wait_until(lambda: win.fsm.state == State.WARNING, 3000, what=f"{roi} 체류 경고")
    wait(settle)
    return ok


def do_step_sub(n, tool=False):
    """n 단계: 버튼 누름 → 서브 대기 → (공구) → 자동 진행."""
    hand(f"B{n}")
    wait(150)
    key(str(n))
    wait(200)
    hand(None)
    if tool:
        wait_until(lambda: win._sub is not None and win._sub.time_done, SUB_SEC * 1000 + 3000, what="공구 단계 시간 참")
        wait(700)                       # 시간이 먼저 찬 채로 게이지 보간이 끝나 지워질 때까지
        key("t")
    wait_until(lambda: win.fsm.expected_step == n + 1 or win.fsm.state == State.IDLE,
               SUB_SEC * 1000 + 4000, what=f"{n}단계 자동 진행")
    wait(300)


# ================================================================== 시나리오
def s_normal():
    """4단계 정상 완주 — B2 는 시간이 먼저 차고 t 로 쥠 → 결과창 → ESC 닫기 → 한 번 더."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    wait(500)
    inv("기동")
    for rnd in (1, 2):
        start_work()
        inv(f"R{rnd} 작업 시작")
        do_step_sub(1)
        inv(f"R{rnd} 1단계 완료")
        do_step_sub(2, tool=True)
        inv(f"R{rnd} 2단계 완료")
        do_step_sub(3)
        inv(f"R{rnd} 3단계 완료")
        hand("B4")
        wait(150)
        key("4")
        wait(800)
        hand(None)
        inv(f"R{rnd} 4단계 → 결과창")
        if win.result_panel.isHidden():
            PROBLEMS.append(f"R{rnd} 결과창이 안 떴다")
        wait(1000)
        key("ESC")
        wait(500)
        inv(f"R{rnd} 결과창 닫음")


def s_warn_correct():
    """서브 중 경고 → 대기 → 경고 중 정답(같은 버튼) → 이어서 → 진행."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    wait(500)
    dwell_warn("B3", settle=1000)
    inv("경고(서브 멈춤)")
    e0 = win._sub.elapsed_sec
    wait(1000)
    if abs(win._sub.elapsed_sec - e0) > 0.05:
        PROBLEMS.append(f"경고 중 서브 시간이 흐름 {e0}→{win._sub.elapsed_sec}")
    hand("B1"); wait(200)
    key("1")
    wait(300)
    inv("경고 중 정답 → 이어서")
    hand(None)
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what="이어서 끝나 2단계")
    wait(500)
    inv("2단계")


def s_warn_release():
    """서브 중 경고 → 대기 → 손 떼고 해제 버튼 → 이어서 → 진행."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    wait(400)
    dwell_warn("B3", settle=1200)
    inv("경고")
    hand(None); wait(400)
    click(win.alert._release)
    wait(400)
    inv("해제 버튼 → 이어서")
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what="이어서 끝나 2단계")
    wait(500)
    inv("2단계")


def s_warn_wrong_press():
    """서브 중 경고 → 대기 → 오답 눌림(차단) → 대기 → 해제 → 같은 단계 다시."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    wait(500)
    dwell_warn("B3", settle=1000)
    key("3")
    wait(1200)
    inv("오답 → 차단")
    hand(None); wait(300)
    click(win.alert._release)
    wait(500)
    inv("차단 해제")
    do_step_sub(1)
    inv("다시 1단계 완료")


def s_tool_warn_block():
    """공구 단계(B2): 시간이 먼저 참 → 오답 공구 → 순서 경고가 공구 배너를 덮음 → 해제 → 공구 배너 복귀
    → 오답 버튼 차단 → 해제 → 다시 B2 → 올바른 공구로 완료."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(200); hand("neutral")
    wait_until(lambda: win._sub is not None and win._sub.time_done, SUB_SEC * 1000 + 3000, what="B2 시간 참")
    wait(800)
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    wait(800)
    inv("공구 경고")
    dwell_warn("B3", settle=800)
    inv("공구 경고 위에 순서 경고")
    hand("neutral"); wait(400)
    click(win.alert._release)
    wait(1500)
    inv("경고 해제 → 공구 배너 복귀")
    key("3")
    wait(1200)
    inv("오답 → 차단(공구 배너 덮지 않음)")
    set_tool(None)
    wait(1500)                          # 차단 뒤 늦게 오는 공구 결과
    inv("차단 유지")
    click(win.alert._release)
    wait(500)
    inv("차단 해제")
    hand("B2"); wait(150); key("2"); wait(200); hand("neutral")
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고 2")
    wait(500)
    set_tool("right")
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 5000, what="올바른 공구로 3단계")
    set_tool(None)
    wait(600)
    inv("3단계")


def s_emo_states():
    """EMO: 서브 중 → 해제 → 작업 시작 / 경고 중 → 해제 / 위반 차단 중 → 해제 / 결과창 → 해제.
    미복귀 거부(해제 여러 번) 포함."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    # ① 서브 중
    start_work()
    hand("B1"); wait(150); key("1"); wait(600); hand(None)
    key("e"); wait(1000)
    inv("① 서브 중 EMO")
    win.gpio_input.emo_active = lambda: True            # 미복귀 흉내
    for _ in range(3):
        click(win.alert._release); wait(200)
    inv("① 미복귀 해제 거부 ×3")
    log(f"거부 창 수 = {sum(1 for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible())}")
    win.gpio_input.emo_active = lambda: False
    click(win.alert._release); wait(600)
    inv("① EMO 해제 → 대기")
    # ② 경고 중(서브 없음 — 1단계 서브 전)
    start_work()
    dwell_warn("B3", settle=800)
    key("e"); wait(900)
    hand(None)
    inv("② 경고 중 EMO")
    click(win.alert._release); wait(600)
    inv("② EMO 해제")
    # ③ 위반 차단 중 (서브 진행 중 오답)
    start_work()
    hand("B1"); wait(150); key("1"); wait(400); hand(None)
    key("3"); wait(900)
    inv("③ 위반 차단")
    key("e"); wait(900)
    inv("③ 차단 중 EMO")
    key("e"); key("e"); wait(300)
    click(win.alert._release); wait(600)
    inv("③ EMO 해제")
    # ④ 결과창
    start_work()
    do_step_sub(1); do_step_sub(2, tool=True); do_step_sub(3)
    hand("B4"); wait(150); key("4"); wait(900); hand(None)
    inv("④ 결과창")
    key("e"); wait(900)
    inv("④ 결과창 위 EMO", allow=("CTA",))
    click(win.alert._release); wait(600)
    inv("④ EMO 해제")
    key("ESC"); wait(400)
    inv("④ 결과창 닫음")
    start_work()
    do_step_sub(1)
    inv("다시 작업 시작 → 1단계")


def s_block_theme_menu_reset():
    """차단 중 테마 전환 · 메뉴·설정 열고 닫기 · 알림 · 작업 초기화(경고 중·서브 중·차단 중)."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    key("3"); wait(1000)
    inv("위반 차단")
    click(win.btn_menu); wait(300)
    inv("차단 중 메뉴 열림")
    click(win.menu_panel._items[3]); wait(400)           # ⚙ 설정
    inv("설정 열림")
    btns = win.settings_panel._theme_group.buttons()
    btns[1].click(); wait(700)                            # 화이트
    inv("차단 중 화이트")
    btns[0].click(); wait(700)
    inv("차단 중 다크")
    bgb = win.settings_panel._bg_group.buttons()
    bgb[1].click(); wait(400); bgb[0].click(); wait(400)
    inv("패널 배경 토글")
    key("ESC"); wait(300)
    inv("설정 닫음(ESC)")
    click(win.btn_notify); wait(300)
    inv("알림 열림")
    click(win.btn_notify); wait(300)
    inv("알림 닫음")
    click(win.alert._release); wait(500)
    inv("차단 해제")
    # 서브 중 초기화
    hand("B1"); wait(150); key("1"); wait(400); hand(None)
    click(win.btn_menu); wait(300)
    answer_modal(True)
    click(win.menu_panel._items[4]); wait(600)           # ↺ 작업 초기화
    inv("서브 중 초기화")
    # 경고 중 초기화(서브 멈춤)
    start_work()
    hand("B1"); wait(150); key("1"); wait(400); hand(None)
    dwell_warn("B3", settle=900)
    hand(None)
    click(win.btn_menu); wait(300)
    answer_modal(True)
    click(win.menu_panel._items[4]); wait(600)
    inv("경고 중 초기화")
    # 차단 중 초기화
    start_work()
    key("3"); wait(900)
    click(win.btn_menu); wait(300)
    answer_modal(True)
    click(win.menu_panel._items[4]); wait(600)
    inv("차단 중 초기화")
    # 공구 단계 중 테마 전환(글자 맥박 · 공구 배너)
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    wait(600)
    click(win.btn_menu); wait(200); click(win.menu_panel._items[3]); wait(300)
    btns[1].click(); wait(500)
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    btns[0].click(); wait(500)
    key("ESC"); wait(300)
    inv("공구 단계 테마 전환")
    set_tool("right")
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 5000, what="3단계")
    set_tool(None)
    wait(500)
    inv("3단계")


def s_camera_reconnect():
    """재연결(R5·C19)이 서브 중·경고 중·공구 서브 중에 난다 — 앱 생존·상태 유지."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    c0 = CAM.conns
    CAM.drop()
    wait_until(lambda: CAM.conns > c0, 8000, what="서브 중 재연결")
    wait(400)
    inv("서브 중 재연결 뒤")
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 4000, what="2단계")
    # 경고 중 재연결 — 손이 B3 에 그대로
    hand("B2"); wait(150); key("2"); wait(300); hand(None)
    dwell_warn("B3", settle=500)
    c0 = CAM.conns
    CAM.drop()
    wait_until(lambda: CAM.conns > c0, 8000, what="경고 중 재연결")
    wait(800)
    inv("경고 중 재연결 뒤(손 B3 그대로)")
    hand("neutral"); wait(400)
    click(win.alert._release); wait(500)
    inv("경고 해제")
    # 공구 서브 중 재연결
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    c0 = CAM.conns
    CAM.drop()
    wait_until(lambda: CAM.conns > c0, 8000, what="공구 중 재연결")
    wait(1500)
    inv("공구 경고 중 재연결 뒤")
    set_tool("right")
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 6000, what="3단계")
    set_tool(None)
    inv("3단계")
    # 연결을 거부하는 동안(ESP32 꺼짐) 경고·차단
    CAM.refuse = True
    CAM.drop()
    wait(1500)
    hand("B3"); wait(150); key("3"); wait(300); hand(None)
    inv("카메라 없음 · 3단계 서브")
    key("1"); wait(800)
    inv("카메라 없음 · 오답 차단")
    CAM.refuse = False
    wait_until(lambda: win._last_frame_time and time.time() - win._last_frame_time < 0.5, 15000, what="카메라 복귀")
    wait(500)
    inv("카메라 복귀 · 차단 유지")
    click(win.alert._release); wait(500)
    inv("해제")


def s_frame_error():
    """프레임 처리 오류(C12)가 서브·경고·공구 중에 난다 — 연결 유지·상태 유지."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    c0 = CAM.conns
    DET.fail_next = 5
    wait(1200)
    inv("서브 중 프레임 오류 5장")
    if CAM.conns != c0:
        PROBLEMS.append(f"프레임 오류로 재연결됨 {c0}→{CAM.conns}")
    dwell_warn("B3", settle=400)
    DET.fail_always = True
    wait(2500)
    inv("경고 중 프레임 오류 계속(2.5초)")
    DET.fail_always = False
    wait(800)
    hand(None); wait(300)
    click(win.alert._release); wait(500)
    inv("경고 해제")
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 4000, what="2단계")
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    DET.fail_always = True
    wait(2500)
    inv("공구 경고 중 프레임 오류")
    DET.fail_always = False
    CAM.garbage = True
    wait(1500)
    inv("JPEG 아닌 프레임")
    CAM.garbage = False
    set_tool("right")
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 5000, what="3단계")
    set_tool(None)
    if CAM.conns != c0:
        PROBLEMS.append(f"프레임 오류로 재연결됨 {c0}→{CAM.conns}")
    inv("3단계")


def s_close_mid_tool():
    """공구 서브 중(오답 공구 배너·글자 맥박) 창 닫기 — 워커 내림·상태 파일 지움·정상 종료."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    wait(300)
    inv("공구 경고")
    gate = win.camera_thread._tool_gate
    sp = os.path.join(config.STATE_SHM_DIR, "gui_state.json") if hasattr(config, "STATE_SHM_DIR") else None
    key("ESC")
    wait(800)
    on = gate.on if hasattr(gate, "on") else (gate._proc is not None)
    log(f"닫은 뒤 gate 켜짐={on} 창 보임={win.isVisible()}")
    if on:
        PROBLEMS.append("창을 닫아도 공구 게이트가 켜져 있다")
    st_dir = getattr(config, "STATE_SHM_DIR", None)
    if st_dir and os.path.isdir(st_dir):
        left = [f for f in os.listdir(st_dir) if not f.endswith(".tmp")]
        log(f"상태 폴더 남은 파일 = {left}")
        if left:
            PROBLEMS.append(f"상태 파일이 남음 {left}")


def s_rapid():
    """빠른 입력 — 배너 등장(260ms) 중 모드 전환 · 누르고 곧바로 EMO · 해제 연타 · 테마 연타."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(50); key("3"); wait(50); key("e"); wait(30)
    inv("1→3→E 연타", allow=("스크림", "CTA"))
    wait(800)
    inv("연타 후 안정")
    for _ in range(3):
        click(win.alert._release)
    wait(600)
    inv("해제 연타")
    start_work()
    hand("B3"); wait_until(lambda: win.fsm.state == State.WARNING, 3000, what="경고")
    click(win.alert._release); wait(20)                 # 손이 B3 그대로 — 곧 다시 경고
    wait(700)
    inv("해제 직후 재경고")
    hand(None)
    key("2"); wait(40)                                   # 경고 중 오답 → 차단(등장 중)
    btns = win.settings_panel._theme_group.buttons()
    btns[1].click(); wait(30); btns[0].click(); wait(30); btns[1].click(); wait(30); btns[0].click()
    wait(800)
    inv("차단 등장 중 테마 연타")
    click(win.alert._release); wait(400)
    # 서브 시작 직후 경고 → 곧바로 정답 → 곧바로 경고
    hand("B1"); wait(100); key("1"); wait(100)
    hand("B3"); wait_until(lambda: win.fsm.state == State.WARNING, 3000, what="경고2")
    key("1"); wait(50)
    wait_until(lambda: win.fsm.state == State.WARNING, 3000, what="경고3(손 B3 그대로)")
    wait(100)
    key("1"); wait(50)
    hand(None)
    wait(600)
    inv("경고/정답 반복")
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 4000, what="2단계")
    inv("2단계")


def s_idle_soak():
    """작업 없이 오래 — 기동 뒤 CTA 만 보이는 상태에서 애니메이션·타이머 누수(달리는 보간 수)."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    for i in range(3):
        wait(2000)
        inv(f"대기 {i}")
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    wait(1500)
    n1 = len(running_anims())
    inv("공구 찾기 중(글자 맥박)")
    key("e"); wait(1000)
    inv("EMO")
    click(win.alert._release); wait(1500)
    inv("해제 뒤 대기")
    if len(running_anims()) != 0:
        PROBLEMS.append(f"대기 상태인데 달리는 보간 {len(running_anims())}개: "
                        f"{[(a.parent().__class__.__name__, a.loopCount(), a.duration()) for a in running_anims()]}")


def s_interlock():
    """가짜 시리얼 인터락 — 차단 배너가 연결을 따라가는가(M-1·I1) · 뽑힘/다시 꽂힘 · 무ACK 폴트 창(U20)."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    wait_until(lambda: win.interlock.connected, 5000, what="인터락 연결")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    key("3"); wait(1200)
    inv("위반 차단(연결됨)")
    log(f"배너 2줄 = {win.alert._line2.text()!r} · 연결={win.interlock.connected}")
    if "화면에서만" in win.alert._line2.text():
        PROBLEMS.append("인터락이 붙어 있는데 「화면에서만」")
    os.remove(ITL_DEV)                                   # 뽑힘
    wait(2500)
    log(f"뽑힌 뒤 배너 2줄 = {win.alert._line2.text()!r} · 연결={win.interlock.connected}")
    if "화면에서만" not in win.alert._line2.text():
        PROBLEMS.append("뽑혔는데 차단 배너가 「화면에서만」을 안 띄운다")
    inv("차단 중 뽑힘")
    key("e"); wait(800)
    log(f"뽑힌 채 EMO 배너 = {win.alert._line1.text()!r} / {win.alert._line2.text()!r}")
    inv("뽑힌 채 EMO")
    open(ITL_DEV, "w").close()                           # 다시 꽂음
    wait(3000)
    log(f"다시 꽂은 뒤 배너 = {win.alert._line2.text()!r} · 연결={win.interlock.connected} · "
        f"보낸 것 = {_itl.serial.Serial.opened[-1].writes if _itl.serial.Serial.opened else None}")
    if "화면에서만" in win.alert._line2.text():
        PROBLEMS.append("다시 꽂혀 BLOCK ACK 가 왔는데 「화면에서만」이 남음")
    inv("다시 꽂음")
    click(win.alert._release); wait(800)
    inv("EMO 해제")
    # 무ACK 장치 — BLOCK 을 여러 번(폴트 창은 하나)
    _itl.serial.Serial.ack = False
    for i in range(3):
        start_work()
        key("3"); wait(2500)
        click(win.alert._release); wait(1500)
    n = sum(1 for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible())
    log(f"무ACK 차단 3번 뒤 보이는 알림 창 = {n} · 배너 2줄 = {win.alert._line2.text()!r}")
    inv("무ACK 뒤")
    _itl.serial.Serial.ack = True


def s_banner_heights():
    """배너 문구별 필요한 높이 — 같은 크기여야 한다(사용자 결정) · 다시 칠할 때 _relayout 을 안 부르는 경로(연결 변화·차단 중 EMO)."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    a = win.alert
    w = int(win._root.width() * 0.46)
    variants = {
        "order": lambda: a.show_order_violation("B1", "클린·가스차단"),
        "tool": lambda: a.show_wrong_tool("드라이버", "렌치"),
        "block_linked": lambda: a.show_block(hint=""),
        "block_screen": lambda: a.show_block(hint="⚠ 인터락 미연결 — 화면에서만 차단 중"),
        "emo_linked": lambda: a.show_block("비상정지로 차단됐습니다", "— EMO 를 복귀한 뒤 「차단 해제」를 누르세요"),
        "emo_screen": lambda: a.show_block("비상정지로 차단됐습니다", "⚠ 화면에서만 차단 · EMO 복귀 뒤 해제"),
    }
    hs = {}
    for name, fn in variants.items():
        fn()
        a.layout().activate()
        hs[name] = a.heightForWidth(w)
    a.hide_all()
    log(f"창 {win.width()}×{win.height()} 배너 폭 {w} — 필요 높이 {hs}")
    if len(set(hs.values())) > 1:
        PROBLEMS.append(f"배너마다 필요 높이가 다르다 {hs}")
    # 실제 경로: 경고 등장(260ms) 중 오답 → 차단
    start_work()
    hand("B3")
    wait_until(lambda: win.fsm.state == State.WARNING, 3000, what="경고")
    wait(60)
    key("2")
    wait(30)
    g_now = a.geometry()
    wait(1500)
    g_after = a.geometry()
    need = a.heightForWidth(a.width())
    log(f"등장 중 차단: 곧바로 {g_now} · 1.5초 뒤 {g_after} · 필요 {need} · 재등장 대기 {a._needs_entrance}")
    if g_after.height() < need:
        PROBLEMS.append(f"차단 배너 높이 {g_after.height()} < 필요 {need} (잘림)")
    hand(None)
    inv("등장 중 차단")
    # 위반 차단 중 EMO — _relayout 없이 문구만 바뀐다
    key("e"); wait(600)
    need = a.heightForWidth(a.width())
    log(f"위반 차단 → EMO: 높이 {a.height()} · 필요 {need}")
    if a.height() < need:
        PROBLEMS.append(f"차단 중 EMO 배너 높이 {a.height()} < 필요 {need} (잘림)")
    inv("차단 중 EMO")


def s_real_gate():
    """실제 ToolGate + 가짜 워커 프로세스 — 서브 시작/끝마다 워커 띄우고 내림(C13) · 워커가 죽음(C14) · 다음 서브에서 다시."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    gate = win.camera_thread._tool_gate
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 6000, what="공구 경고(실제 게이트)")
    inv("공구 경고(실제 게이트)")
    set_tool("crash")
    wait(3000)
    log(f"워커 죽은 뒤 proc={gate._proc}")
    inv("워커 죽은 뒤")
    set_tool(None)
    key("t"); wait(600)
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 3000, what="t 로 3단계")
    inv("3단계")
    # 다시 B2 로 돌아오기: EMO → 해제 → 처음부터
    key("e"); wait(500); click(win.alert._release); wait(500)
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    set_tool("right")
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 8000, what="워커 다시 떠서 3단계")
    set_tool(None)
    inv("다시 떠서 3단계")
    # 서브 끝남과 poll 이 겹치게 — 공구 서브를 빠르게 여러 번 시작/취소
    for i in range(4):
        key("e"); wait(300); click(win.alert._release); wait(300)
        start_work()
        hand("B1"); wait(100); key("1"); wait(200); hand(None)
        wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what="1단계")
        hand("B2"); wait(100); key("2"); wait(200); hand("neutral")
        set_tool("wrong")
        wait(900 + 150 * i)
        key("3"); wait(300)                               # 차단 → 서브 취소 → 워커 내림
        set_tool(None)
    inv("시작/취소 반복 뒤")
    log(f"반복 뒤 워커 proc={gate._proc} · 연결 수 {CAM.conns}")
    if CAM.conns != 1:
        PROBLEMS.append(f"공구 워커 시작/내림 중 카메라가 다시 붙음(연결 {CAM.conns})")


def s_theme_race():
    """단계가 바뀐 직후(막대 300ms · 반짝 520ms) 테마를 바꾸면 공정 단계 행이 새 색으로 남는가(U14 ①)."""
    import theme
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(200); hand(None)
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what="2단계")
    wait(80)                                             # 막대·반짝이 도는 중
    win.settings_panel._theme_group.buttons()[1].click() # 화이트
    wait(1000)
    rows = win.status_panel._rows
    cur = theme.C("current")
    done = theme.C("done")
    log(f"화이트 current={cur} done={done}")
    log(f"행0 QSS={rows[0].styleSheet()[:160]!r}")
    log(f"행1 QSS={rows[1].styleSheet()[:160]!r}")
    if done.lower() not in rows[0].styleSheet().lower():
        PROBLEMS.append("단계 직후 테마 전환 — 완료 행이 옛 테마 색으로 남음")
    if cur.lower() not in rows[1].styleSheet().lower():
        PROBLEMS.append("단계 직후 테마 전환 — 현재 행이 옛 테마 색으로 남음")
    inv("테마 경쟁")


def s_g11_putdown():
    """G11 — 같은 오답 공구는 한 번만 센다 · 빈손 3번 연속이면 내려놓음 → 다시 쥐면 다시 센다(실제 스레드·신호)."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")

    def wrong_count():
        return sum(t.get("wrong", {}).get("driver", 0) for t in win._stats._tools)
    set_tool("wrong"); wait(3500)
    c1 = wrong_count()
    set_tool("empty"); wait(1500)                        # 빈손 1~2번 — 내려놓음 아님
    set_tool("wrong"); wait(2000)
    c2 = wrong_count()
    set_tool("empty"); wait(4500)                        # 빈손 3번 넘게
    set_tool("wrong"); wait(2500)
    c3 = wrong_count()
    log(f"오답 횟수 {c1} → {c2} → {c3} · 알림 {win._unread}")
    if (c1, c2, c3) != (1, 1, 2):
        PROBLEMS.append(f"오답 공구 횟수 {c1},{c2},{c3} (기대 1,1,2)")
    set_tool("right")
    wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 5000, what="3단계")
    set_tool(None)
    inv("3단계")


def s_demo_capture():
    """시연 촬영(SOP_DEMO_CAPTURE=1 · DISPLAY=:99 로 화면 캡처는 곧바로 실패) — 1인칭 두 벌 실제 ffmpeg ·
    첫 프레임 크기(G10) · 한쪽 ffmpeg 를 죽이면 다른 쪽은 계속하고 알림(G12)."""
    wait_until(lambda: win._demo is not None and win._demo_on, 15000, what="촬영 시작")
    d = win._demo
    log(f"1인칭 크기 = {d._fpv_size} · 파이프 = {d._ff.fpv_pipes}")
    if tuple(d._fpv_size) != (480, 640):
        PROBLEMS.append(f"1인칭 크기 {d._fpv_size} ≠ 첫 프레임 480×640")
    start_work()
    do_step_sub(1)
    p0 = d._pushed
    fpv = [p for p in d._ff._procs if p.stdin is not None]
    log(f"ffmpeg 1인칭 프로세스 {len(fpv)}개 — 첫째를 죽인다")
    fpv[0].kill()
    wait(3000)
    p1 = d._pushed
    titles = [r.findChildren(sc.QLabel)[1].text() if len(r.findChildren(sc.QLabel)) > 1 else "?"
              for r in win.notify_panel._rows]
    log(f"밀어넣기 {p0} → {p1} · 알림 = {titles[-3:]}")
    if p1 <= p0 + 10:
        PROBLEMS.append(f"한쪽이 죽은 뒤 다른 쪽 밀어넣기가 멈춤 {p0}→{p1}")
    if not any("시연 녹화 일부 중단" in t for t in titles):
        PROBLEMS.append("1인칭 한쪽이 죽었는데 알림이 없다")
    do_step_sub(2, tool=True)
    inv("촬영 중 2단계")
    key("ESC"); wait(2500)
    files = sorted(os.listdir(win._demo_dir)) if os.path.isdir(win._demo_dir) else []
    log(f"촬영 폴더 = {files}")
    for f in files:
        if f.endswith(".mp4"):
            log(f"  {f} {os.path.getsize(os.path.join(win._demo_dir, f))} B")


def s_reset_dialog_emo():
    """작업 초기화 확인창(모달 · 중첩 이벤트 루프)이 떠 있는 동안 GPIO EMO 가 들어오고 복귀 안 된 채 「예」."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    click(win.btn_menu); wait(300)

    def _emo():
        log("확인창이 떠 있는 동안 GPIO EMO 눌림(복귀 안 됨)")
        win.gpio_input.emo_active = lambda: True
        win.gpio_button_signal.emit("EMO")          # gpiozero 스레드가 하는 것과 같은 신호
    QTimer.singleShot(250, _emo)
    answer_modal(True, delay=900)
    click(win.menu_panel._items[4])                  # ↺ 작업 초기화 → QMessageBox.question(중첩 루프)
    wait(600)
    s = inv("확인창 「예」 뒤", allow=("CTA",))
    log(f"EMO 레벨={win.gpio_input.emo_active()} · 판정기 EMO={getattr(win.fsm, "emo_active", None)} · 상태={win.fsm.state.value}")
    if win.gpio_input.emo_active() and win.fsm.state != State.BLOCK:
        PROBLEMS.append(f"EMO 가 눌린 채인데 초기화가 통과해 {win.fsm.state.value} (인터락 해제)")


def s_cam_giveup_retry():
    """카메라 5회 실패 → 포기 알림 → 점검 창의 「재연결」 → 다시 붙음(R5) — 서브 작업 중."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    CAM.set_listen(False)
    CAM.drop()
    wait_until(lambda: win.camera_thread.gave_up, 20000, what="카메라 포기")
    wait(500)
    inv("카메라 포기")
    CAM.set_listen(True)
    c0 = CAM.conns
    click(win.btn_menu); wait(200)
    click(win.menu_panel._items[0]); wait(400)       # 🔧 점검(연결)
    inv("점검 창")
    win.check_panel.retry_requested.emit("camera")
    wait_until(lambda: CAM.conns > c0, 8000, what="수동 재연결")
    wait(2000)
    inv("수동 재연결 뒤(점검 창 다시 그림)")
    key("ESC"); wait(300)
    inv("점검 창 닫음")


def s_cam_flap():
    """ESP32 가 0.4초마다 끊겼다 붙는다(빠른 재연결) — 서브·경고 중 · 옛 수신 스레드(C19) · 스레드 수."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    t0 = threading.active_count()
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand("B3")
    for i in range(25):
        CAM.drop()
        wait(400)
    hand(None)
    wait(1500)
    inv("흔들린 뒤", allow=("서브 일시정지",))
    log(f"연결 {CAM.conns}번 · 스레드 {t0} → {threading.active_count()} · 상태 {win.fsm.state.value}")
    if threading.active_count() > t0 + 3:
        PROBLEMS.append(f"스레드가 늘었다 {t0} → {threading.active_count()}")
    if win.fsm.state == State.WARNING:
        hand(None); wait(300); click(win.alert._release); wait(500)
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 6000, what="2단계")
    inv("2단계")


def s_u15_gauge():
    """U15 — 서브가 끝난 뒤 게이지 진행률이 0 으로 남는가 · 다음 서브 게이지가 빈 채로 시작하는가(애니메이션 켬 · 실제 타이머)."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    gp = win.gauge_panel
    over = {"max": 0}

    def probe():
        n = sum(1 for a in gp.findChildren(QVariantAnimation)
                if a.state() == QAbstractAnimation.State.Running and a.loopCount() == 1
                and a.duration() == 200)
        over["max"] = max(over["max"], n)
    t = QTimer()
    t.timeout.connect(probe)
    t.start(5)
    start_work()
    results = []
    for n in (1, 2, 3):
        hand(f"B{n}"); wait(150)
        key(str(n))
        QApplication.processEvents()
        w0 = gp._fill.width(); tw = gp._track.width()
        results.append((n, "시작", round(gp._shown_progress, 3), w0, tw))
        wait(60)
        results.append((n, "시작+60ms", round(gp._shown_progress, 3), gp._fill.width(), tw))
        hand(None)
        if n == 2:
            wait_until(lambda: win._sub is not None and win._sub.time_done, SUB_SEC * 1000 + 3000, what="시간 참")
            key("t")
        wait_until(lambda: win.fsm.expected_step == n + 1, SUB_SEC * 1000 + 4000, what=f"{n}단계 진행")
        wait(400)
        results.append((n, "끝+400ms", round(gp._shown_progress, 3), round(gp._target_progress, 3), gp._fill.width()))
    t.stop()
    for r in results:
        log(f"게이지 {r}")
    log(f"같은 때 달린 게이지 보간 최대 {over['max']}개")
    bad_end = [r for r in results if r[1] == "끝+400ms" and r[2] != 0.0]
    bad_start = [r for r in results if r[1] == "시작" and r[3] > 2]
    if bad_end:
        PROBLEMS.append(f"서브가 끝난 뒤 진행률이 0 이 아니다(U15): {bad_end}")
    if bad_start:
        PROBLEMS.append(f"다음 서브 게이지가 찬 채로 시작(U15 번쩍임): {bad_start}")


def s_shots():
    """화면 사진 — 차단 중 설정 창 · 공구 경고 중 설정 창 · 결과창 위 EMO (겹침 순서 확인)."""
    out = os.environ.get("H_SHOTS", "/tmp/claude-1000/review-B-harness/shots")
    os.makedirs(out, exist_ok=True)
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(150); key("1"); wait(300); hand(None)
    key("3"); wait(1200)
    click(win.btn_menu); wait(200); click(win.menu_panel._items[3]); wait(600)
    win.grab().save(os.path.join(out, "block_settings.png"))
    from PyQt6.QtCore import QPoint
    rb = win.settings_panel._theme_group.buttons()[1]
    c = rb.mapTo(win, rb.rect().center())
    top = win.childAt(c)
    log(f"화이트 라디오 중심 {c} 위에 있는 위젯 = {type(top).__name__} / 부모 {type(top.parent()).__name__ if top else None}")
    lbl = win.alert.geometry(); sp = win.settings_panel.geometry()
    log(f"차단 배너 {lbl} · 설정 창 {sp} · 겹침 {lbl.intersected(sp)}")
    key("ESC"); wait(300)
    click(win.alert._release); wait(500)
    # 공구 경고 중 설정 창(서브가 200ms 마다 _relayout)
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    click(win.btn_menu); wait(200); click(win.menu_panel._items[3]); wait(700)
    win.grab().save(os.path.join(out, "tool_settings.png"))
    c = rb.mapTo(win, rb.rect().center())
    top = win.childAt(c)
    log(f"(공구 경고 중) 화이트 라디오 위 위젯 = {type(top).__name__}")
    key("ESC"); wait(300)
    win.grab().save(os.path.join(out, "tool_banner.png"))


def gpio(btn):
    """gpiozero 콜백 스레드에서 오는 것처럼 — 다른 스레드에서 신호를 쏜다."""
    th = threading.Thread(target=lambda: win.gpio_button_signal.emit(btn))
    th.start(); th.join()


def s_misc():
    """GPIO 스레드 입력 · 작업 전 EMO · 공구 배너 중 작업 초기화 · 4단계 경고 중 정답 → 결과창."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    gpio("EMO"); wait(700)
    inv("작업 전 EMO")
    click(win.alert._release); wait(500)
    inv("작업 전 EMO 해제")
    start_work()
    hand("B1"); wait(150); gpio("B1"); wait(300); hand(None)
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what="GPIO B1 → 2단계")
    hand("B2"); wait(150); gpio("B2"); wait(300); hand("neutral")
    set_tool("wrong")
    wait_until(lambda: win.alert.mode == "tool", 4000, what="공구 경고")
    click(win.btn_menu); wait(300)
    answer_modal(True)
    click(win.menu_panel._items[4]); wait(700)
    set_tool(None)
    inv("공구 배너 중 초기화")
    start_work()
    do_step_sub(1); do_step_sub(2, tool=True); do_step_sub(3)
    hand("B3"); wait(100); hand("B1")                    # 4단계: B1 에 머묾 → 경고
    wait_until(lambda: win.fsm.state == State.WARNING, 3000, what="4단계 경고")
    wait(400)
    hand(None)
    gpio("B4"); wait(900)
    inv("4단계 경고 중 정답 → 결과창")
    if win.result_panel.isHidden():
        PROBLEMS.append("4단계 경고 중 정답 뒤 결과창이 없다")


def s_soak():
    """반복 — 8바퀴(경고·차단·EMO·공구 포함) 뒤 보간 객체·스레드·메모리."""
    import resource
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    for i in range(8):
        start_work()
        hand("B1"); wait(100); key("1"); wait(200); hand(None)
        wait(300)
        dwell_warn("B3", settle=300)
        hand(None); key("1"); wait(200)
        wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what=f"{i} 2단계")
        hand("B2"); wait(100); key("2"); wait(200); hand("neutral")
        set_tool("wrong"); wait(1500)
        set_tool(None)
        key("3"); wait(500)
        click(win.alert._release); wait(300)
        hand("B2"); wait(100); key("2"); wait(200); hand("neutral")
        set_tool("right")
        wait_until(lambda: win.fsm.expected_step == 3, SUB_SEC * 1000 + 4000, what=f"{i} 3단계")
        set_tool(None)
        do_step_sub(3)
        hand("B4"); wait(100); key("4"); wait(600); hand(None)
        key("ESC"); wait(200)
        all_anims = win.findChildren(QVariantAnimation)
        log(f"바퀴 {i}: 보간 객체 {len(all_anims)}(달림 {len(running_anims())}) · 스레드 {threading.active_count()} · "
            f"알림 {win.notify_panel.count} · maxrss {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}MB")
    inv("반복 끝")
    wait(1500)
    left = win.findChildren(QVariantAnimation)
    if len(left) > 3:
        PROBLEMS.append(f"끝난 뒤 남은 보간 객체 {len(left)}")


def s_emo_idle_cta():
    """작업 시작 전 EMO — 「작업 시작」 버튼이 차단 중에도 보이고 눌리는가 · 누르면 무엇이 되나."""
    out = os.environ.get("H_SHOTS", "/tmp/claude-1000/review-B-harness/shots")
    os.makedirs(out, exist_ok=True)
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    gpio("EMO"); wait(800)
    win.grab().save(os.path.join(out, "emo_idle.png"))
    c = win.btn_cta.geometry().center()
    top = win.childAt(c)
    log(f"CTA 보임={not win.btn_cta.isHidden()} · CTA {win.btn_cta.geometry()} · 배너 {win.alert.geometry()} · "
        f"CTA 가운데 위 위젯 = {type(top).__name__}/{type(top.parent()).__name__ if top else None}")
    n0 = win._unread
    click(win.btn_cta); wait(400)
    log(f"차단 중 CTA 누름 → 상태 {win.fsm.state.value} · stats.running={win._stats.running} · 알림 +{win._unread - n0}")
    inv("차단 중 CTA 누름", allow=("CTA",))
    click(win.alert._release); wait(500)
    titles = [l.text() for r in win.notify_panel._rows for l in r.findChildren(sc.QLabel)]
    log(f"EMO 해제 뒤 알림 = {titles[-4:]}")
    inv("EMO 해제")


def s_cpu():
    """상태별 CPU(프로세스 전체 · 5초) — 대기 · 차단(맥박) · 공구 찾기(글자 맥박 2개) · 순서 경고."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    wait(1000)

    def measure(tag, sec=5):
        c0, t0 = time.process_time(), time.monotonic()
        wait(sec * 1000)
        c1, t1 = time.process_time(), time.monotonic()
        log(f"CPU {tag}: {100 * (c1 - c0) / (t1 - t0):.0f}% (달리는 보간 {len(running_anims())})")
    measure("대기")
    start_work()
    key("3"); wait(500)
    measure("위반 차단(맥박)")
    click(win.alert._release); wait(500)
    do_step_sub(1)
    hand("B2"); wait(150); key("2"); wait(300); hand("neutral")
    measure("공구 찾기(글자 맥박)")
    key("t"); wait(3000)
    hand("B1"); wait_until(lambda: win.fsm.state == State.WARNING, 3000, what="경고")
    measure("순서 경고")


def s_p2p3():
    """P2·P3 실제 파이프라인 — 누른 버튼 위에 손을 둔 채 단계가 넘어가도 경고 없음 · EMO 박스 위 머묾도 경고 없음."""
    wait_until(lambda: CAM.conns >= 1 and win._last_frame_time, 5000, what="첫 프레임")
    start_work()
    hand("B1"); wait(200); key("1")
    wait_until(lambda: win.fsm.expected_step == 2, SUB_SEC * 1000 + 3000, what="2단계(손 B1 그대로)")
    wait(1500)
    s1 = inv("P2 — 손이 방금 누른 B1 위에 그대로")
    if s1["state"] == "WARNING":
        PROBLEMS.append("P2: 방금 누른 버튼 위 손으로 경고")
    hand("EMO"); wait(2000)
    s2 = inv("P3 — 손이 EMO 박스 위 2초")
    if s2["state"] == "WARNING":
        PROBLEMS.append("P3: EMO 박스 머묾으로 경고")
    hand("B1"); wait(1000)
    s3 = inv("P2 — 떠났다가 B1 로 돌아옴(이제 오답 체류)")
    if s3["state"] != "WARNING":
        PROBLEMS.append("P2: 떠났다 돌아온 B1 체류가 경고가 안 됨")


SCENARIOS = {n[2:]: f for n, f in list(globals().items()) if n.startswith("s_") and callable(f)}

if __name__ == "__main__":
    rc = 0
    try:
        SCENARIOS[SCEN]()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        rc = 3
    wait(300)
    inv("끝")
    tail = win.log_browser.toPlainText().splitlines()
    interesting = [l for l in tail if any(k in l for k in ("오류", "예외", "Traceback", "폴트", "거부", "취소", "이어서", "재연결", "연결 —", "일시정지"))]
    print("----- 앱 로그(발췌) -----")
    for l in interesting[-60:]:
        print("  " + l)
    print("----- PROBLEMS -----")
    for p in PROBLEMS:
        print("  ❌ " + p)
    print(f"RESULT scen={SCEN} problems={len(PROBLEMS)} rc={rc}", flush=True)
    if win.isVisible():
        win.close()
    CAM.close()
    wait(200)
    sys.exit(rc)
