#!/usr/bin/env python3
"""TV 모니터링 화면 — 손끝 속도(감속 · 등속 · 가속)와 시스템 동작(누름 · 뗌 · 경고 · 차단 …)을 한 시간축에 흘려 보여 준다.

설계 = 상위 sop-project docs/superpowers/specs/2026-11-24-손속도-모니터링-design.md
시연 프로그램과 **따로 도는 프로그램**이다 — 그리는 부담이 영상 판정을 깎지 않고, 이 창이 죽어도 시연은 돈다.

실행(Rpi5/Demo):
  python3 monitor_view.py                      실시간 — 시연이 내보내는 자료(monitor_feed · UDP)를 받아 그린다 · TV(주 화면이 아닌 화면)에 전체 화면
  python3 monitor_view.py --replay <파일|latest>  지난 기록 — 기록을 실제 빠르기로 다시 흘린다(끝나면 처음부터)
  … --window                                  화면이 하나뿐일 때 창으로(시험) · 없으면 「TV 없음」으로 끝난다(종료 코드 3)
  … --shot out.png --at 20                    그리지 않고 그림 파일로(시험 · 재생 20초 지점 · QT_QPA_PLATFORM=offscreen)
🔑 실시간과 지난 기록은 같은 창고(Store) · 같은 그리기 코드를 쓴다 — 다른 것은 줄이 들어오는 곳뿐이다.
"""
import argparse
import collections
import json
import math
import os
import re
import socket
import sys
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QWidget

_DEMO = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _DEMO)
import monitor_feed  # noqa: E402
import theme         # noqa: E402

WIN_SEC = 10.0            # 시간축에 보이는 길이 — 16 → 10(아티팩트에서 4 · 6 · 8 · 10 을 보고 사용자 11-25 「10 이 괜찮다」 · 짧으면 끊겨 보였다)
V_MAX = 2600.0            # 속도 축 위끝(화면 px/초)
# 🔑 감속 · 등속 · 가속 = 이웃 두 장 사이 속도 → 절반씩 섞어 다듬기 → 한 장 사이 변화율이 ±ACC_THR 를 넘으면 가속 · 감속.
#    11-25 에 「0.2초 직선 맞추기 + 0.1초 머무름」(깜빡임 3.4 → 0.9번/초)을 시험했으나 가파른 오르내림이 「등속」으로 칠해져
#    되돌림(사용자 11-25 「이전 기준이 감속 · 등속 · 가속을 잘 표현한다」) — 비교 = 조사/손속도모니터-20261124/등속기준_비교.png
ACC_THR = 1200.0          # 화면 px/초² — 손이 거의 멈춘 구간의 흔들림(직선 맞추기로 잰 95% 844)보다 조금 위
# 1초에 그리는 횟수(시간축) — 10 은 끊겨 보였다(사용자 11-25). 처음 판 30 은 코어 하나의 86% 를 써 시연이 20 → 16fps 로 밀렸다
#    → 선 묶어 그리기 · 안 바뀌는 것은 바탕에 한 번 · 시간축만 매번(11-25 · 30 에서 모니터링 33~41% · 시연 −10%).
#    11-25 현장 — 30 에서 모니터링을 켜면 시연 영상이 15~17 → 약 13장/초로 떨어져(와이파이 감시가 짚음) 사용자 「신경 쓰인다」 → 20.
#    되돌리기 = 시연을 SOP_MONITOR_FPS=30 으로 켠다(모니터링 창은 시연의 환경을 물려받는다).
FPS_DRAW = max(5, min(60, int(os.environ.get("SOP_MONITOR_FPS", "20"))))
PANEL_EVERY = max(1, round(FPS_DRAW / 5))   # 나머지 칸 · 머리 띠는 그리는 횟수와 상관없이 1초 5번
# 🔑 시간축은 LAG 초 늦게 그리고 마지막 토막을 두 장면 사이로 이어 채운다 — 손끝 자료는 0.05~0.08초마다 와서 선 끝이 계단처럼
#    자라 「미세한 끊김」으로 보였다(사용자 11-25 · 아티팩트로 확인). 그리는 횟수(30)는 부하 때문에 그대로.
LAG_SEC = 0.15
GAP_SEC = 0.25            # 손끝이 이보다 오래 끊기면 선을 잇지 않는다
APPROACH_SEC = 1.5        # 누르기 직전 겹쳐 보기 길이
# 🔑 카메라 칸 = 평소에는 비워 두고 버튼을 누르면 「누르기 1.5초 전 ~ 0.5초 뒤」를 0.3배로 다시 보기(사용자 11-25 「산만하다 · 천천히」 · 아티팩트 초안)
RP_BEFORE, RP_AFTER, RP_SPEED = 1.5, 0.5, 0.3
STATE_NAME = {"IDLE": "대기", "READY": "준비", "PROCESS_RUN": "진행", "MONITOR": "버튼 근처", "WARNING": "경고", "BLOCK": "차단"}
MOVE_NAME = {"decel": "감속", "steady": "등속", "accel": "가속"}


_QC = {}


def qc(s, alpha=None):
    """theme.py 의 색 글자(#rrggbb · rgba(r, g, b, a))를 QColor 로 — 해석은 한 번만(한 장에 3천 번 부르던 것) · 돌려주는 것은 복사본."""
    hit = _QC.get((s, alpha))
    if hit is None:
        hit = _QC[(s, alpha)] = _qc(s, alpha)
    return QColor(hit)


def _qc(s, alpha=None):
    m = re.match(r"rgba?\(([^)]+)\)", s.strip())
    if m:
        p = [float(v) for v in m.group(1).split(",")]
        c = QColor(int(p[0]), int(p[1]), int(p[2]))
        c.setAlphaF(p[3] if len(p) > 3 else 1.0)
    else:
        c = QColor(s)
    if alpha is not None:
        c.setAlphaF(alpha)
    return c


class Store:
    """받은 줄을 쌓고 속도 · 구분 · 상태 구간을 만든다 — 실시간 · 재생 공통."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.scale, self.slow, self.wall = 1.0, 0.0, ""
        self.pts = collections.deque(maxlen=6000)        # (t, x, y, v, cls) — x 없음 = 손끝 안 보임
        self.frames = collections.deque(maxlen=400)      # 프레임 시각(영상 속도)
        self.events = collections.deque(maxlen=400)      # (t, lane, tone, sym, text)
        self.states = collections.deque(maxlen=400)      # [t0, 이름, 눌러야 할 버튼]
        self.boxes = {}
        self.presses = collections.deque(maxlen=10)      # (t, 맞음?, 버튼, [(dt, v), …])
        # 🔑 콘솔 그림 칸 = 배경 없는 카메라 화면(사용자 11-25) — 버튼 상자 · 손끝 · 지나간 길을 카메라가 본 자리 그대로
        self.boxes_t = None                              # 마지막으로 버튼 상자를 받은 시각
        self.last_press = None                           # (t, 맞음?, 버튼, [(x, y), …]) — 누르기 직전 길(카메라 화면 좌표)
        self.press_seq = 0                               # 누름 번호 — 카메라 칸 다시 보기를 건다
        self.bh = collections.deque(maxlen=600)          # (t, 상자들) — 다시 보기가 그 시각의 상자를 꺼낸다
        self._prev = None
        self._ema = None
        self.last_t = None

    def add(self, d):
        k = d.get("k")
        if k == "hdr":
            self.scale, self.slow, self.wall = float(d.get("scale") or 1.0), float(d.get("slow") or 0.0), d.get("wall", "")
            # 🔑 창이 시연보다 늦게 떠 첫 상태를 놓쳤으면 머리줄(2초마다 다시 옴)의 지금 상태로 시작한다(11-25 현장)
            if not self.states and d.get("state") and d.get("t") is not None:
                self.states.append([d["t"], d["state"], d.get("expected")])
            return
        t = d.get("t")
        if t is None:
            return
        self.last_t = t if self.last_t is None else max(self.last_t, t)
        if k == "f":
            self.frames.append(t)
            if "x" not in d:
                self.pts.append((t, None, None, None, None, 0))
                self._prev, self._ema = None, None
                return
            x, y = d["x"] * self.scale, d["y"] * self.scale
            v = cls = None
            if self._prev and 0 < t - self._prev[0] <= GAP_SEC:
                raw = math.hypot(x - self._prev[1], y - self._prev[2]) / (t - self._prev[0])
                v = raw if self._ema is None else self._ema * 0.5 + raw * 0.5
                if self._ema is not None:
                    a = (v - self._ema) / (t - self._prev[0])
                    cls = "accel" if a > ACC_THR else "decel" if a < -ACC_THR else "steady"
                self._ema = v
            else:
                self._ema = None
            self._prev = (t, x, y)
            # 🔑 lv = 손끝이 든 버튼 구역의 단계(1 링 = 버튼 둘레 · 2 안쪽 = 버튼 상자 안) — 상태 띠의 「버튼 근처」를 두 단계로 칠한다(사용자 11-25)
            self.pts.append((t, x, y, v, cls, int(d.get("lv") or 0) if d.get("roi") else 0))
        elif k == "b":
            self.boxes, self.boxes_t = dict(d.get("b") or {}), t
            self.bh.append((t, self.boxes))
        elif k == "e":
            self._event(t, d.get("kind"), d.get("d") or {})

    def _event(self, t, kind, e):
        ev = None
        if kind == "state":
            new = e.get("new")
            exp = e.get("expected") or (self.states[-1][2] if self.states else None)
            self.states.append([t, new, exp])
            if new == "WARNING":
                why = "느린 진입" if e.get("reason") == "slow" else "머무름"
                ev = (t, 1, "warn", "▲", f"경고 — {e.get('dwell_roi') or ''} {why}".strip())
            elif new == "BLOCK":
                ev = (t, 1, "danger", "■", "차단")
        elif kind == "press":
            ok = e.get("button") == e.get("expected")
            ev = (t, 0, "done" if ok else "danger", "▼", f"{e.get('button')} 누름" + ("" if ok else f" (차례는 {e.get('expected')})"))
            self.presses.append((t, ok, e.get("button"),
                                 [(p[0] - t, p[3]) for p in self.pts if p[3] is not None and t - APPROACH_SEC <= p[0] <= t]))
            self.last_press = (t, ok, e.get("button"),
                               [(p[1], p[2]) for p in self.pts if p[1] is not None and t - APPROACH_SEC <= p[0] <= t],
                               self.boxes.get(e.get("button")))   # 누를 때 그 버튼이 있던 자리(고개가 움직여도 남긴다)
            self.press_seq += 1
        elif kind == "btn_up":
            ev = (t, 0, "label", "△", f"{e.get('button')} 뗌")
        elif kind == "release":
            what = "차단" if e.get("what") == "block" else "경고"
            ev = (t, 1, "done" if e.get("ok") else "warn", "◇", f"{what} 해제" + ("" if e.get("ok") else " 실패"))
        elif kind == "sub":
            w = {"start": "시작", "finish": "끝", "pause": "멈춤", "resume": "이어감", "cancel": "취소"}.get(e.get("what"), e.get("what"))
            ev = (t, 2, "info", "▷" if e.get("what") == "start" else "▣", f"서브 작업 {w}" + (f" — {e['label']}" if e.get("label") else ""))
        elif kind == "step_done":
            ev = (t, 2, "done", "●", f"{e.get('order')}단계 완료 ({e.get('button')})")
        elif kind == "wrong_tool":
            ev = (t, 2, "warn", "✕", f"틀린 공구 — {e.get('got')}(필요 {e.get('want')})")
        elif kind == "run_start":
            ev = (t, 2, "info", "▷", "작업 시작")
        elif kind == "run_end":
            ev = (t, 2, "done" if e.get("ok") else "warn", "■", "작업 끝" + (f" · {e['total_sec']}초" if e.get("total_sec") else ""))
        if ev:
            self.events.append(ev)

    def boxes_at(self, t):
        """그 시각에 보이던 버튼 상자(0.6초 안에 받은 것) — 없으면 None."""
        for bt, b in reversed(self.bh):
            if bt <= t:
                return b if t - bt < 0.6 else None
        return None

    def state_at(self, t):
        cur = None
        for s in self.states:
            if s[0] <= t:
                cur = s
            else:
                break
        return cur


class View(QWidget):
    def __init__(self, mode, replay_lines=None, replay_name="", theme_name="dark", playlist=None):
        super().__init__()
        self.T = theme.THEMES.get(theme_name, theme.THEMES["dark"])
        self.dark = theme_name != "light"
        self.mode, self.store = mode, Store()
        self.lines, self.name = replay_lines or [], replay_name
        self.playlist, self.pi = playlist or [], 0       # 지난 기록 — 최근 것부터 차례로(사용자 11-25 「A」)
        self.i, self.t0, self.wall0, self.now = 0, None, time.monotonic(), None
        self._shot_at = None                             # 그림 파일로 찍을 때(--shot) — 정해진 시각으로 그린다
        self._rp, self._rp_seq = None, 0                 # 카메라 칸 다시 보기(누름 시각 · 맞음? · 버튼 · 시작한 벽시계)
        self.sock = None
        if mode == "live":
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(("127.0.0.1", monitor_feed.PORT))
            self.sock.setblocking(False)
        self.setWindowTitle("SOP 가디언 — 모니터링")
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)   # 기본(Coarse)은 5% 흔들려 박자가 들쭉날쭉했다
        self.timer.timeout.connect(self.tick)
        self.timer.start(int(1000 / FPS_DRAW))

    # ── 자료 들이기 ──────────────────────────────────────────────────────────
    def tick(self):
        self.pump()
        # 🔑 시간축만 매번(1초 30번) · 나머지 칸 · 머리 띠는 PANEL_EVERY 번에 한 번 — 화면에 옮기는 양을 줄인다(11-25)
        self._ticks = getattr(self, "_ticks", 0) + 1
        main = getattr(self, "_main_rect", None)
        busy = self._rp is not None and self._ticks % max(1, round(FPS_DRAW / 10)) == 0   # 다시 보기 중 = 1초 10번
        if main is None or self._ticks % PANEL_EVERY == 0 or busy:
            self.update()
        else:
            self.update(main.toAlignedRect())

    def pump(self, force_now=None):
        if self.mode == "live":
            for _ in range(2000):
                try:
                    raw = self.sock.recv(65535)
                except (BlockingIOError, OSError):
                    break
                try:
                    self.store.add(json.loads(raw))
                except ValueError:
                    pass
            self.now = time.monotonic()
            return
        if not self.lines:
            return
        if self.t0 is None:
            self.t0 = next((d["t"] for d in self.lines if "t" in d), 0.0)
        self.now = self.t0 + (force_now if force_now is not None else time.monotonic() - self.wall0)
        while self.i < len(self.lines) and self.lines[self.i].get("t", -1e18) <= self.now:
            self.store.add(self.lines[self.i])
            self.i += 1
        if self.i >= len(self.lines) and force_now is None and self.now > self.lines[-1].get("t", 0) + 3.0:
            if len(self.playlist) > 1:               # 끝 → 3초 쉬고 다음(더 옛) 기록 · 마지막 다음은 다시 가장 최근
                self.pi = (self.pi + 1) % len(self.playlist)
                self.lines, self.name = load(self.playlist[self.pi]), _rec_name(self.playlist[self.pi])
            self.store.reset()
            self._rp, self._rp_seq = None, 0
            self.i, self.wall0, self.t0 = 0, time.monotonic(), None

    # ── 그리기 ───────────────────────────────────────────────────────────────
    def font(self, px, weight=600):
        f = QFont("Pretendard")
        f.setPixelSize(max(8, int(px * self.k)))
        f.setWeight(QFont.Weight(weight))
        return f

    def col(self, key, alpha=None):
        if key == "accent":
            return qc(self.T["cta_bg"], alpha)
        if key == "ink3":
            return qc(self.T["label"], 0.62 if alpha is None else alpha)
        return qc(self.T[key], alpha)

    MOVE_KEY = {"decel": "info", "steady": "label", "accel": "current"}

    def paintEvent(self, e):
        p = QPainter(self)
        W, H = self.width(), self.height()
        main = getattr(self, "_main_rect", None)
        if main is not None and self.now is not None and main.toAlignedRect().contains(e.rect()):
            # 시간축만 — 바탕에서 그 칸만 옮기고 시간축을 다시 그린다
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            ar = QRectF(main.toAlignedRect())          # 🔴 정렬된 칸 전체를 덮는다 — 소수점 칸만 덮으면 가장자리 1화소가 흰색으로 남았다(11-25 TV)
            p.drawImage(ar, self._bg, ar)
            self.draw_timeline(p, main, self.store, self._paint_now())
        else:
            self.render_to(p, W, H)
        p.end()

    def _paint_now(self):
        """시간축을 그릴 시각 — 타이머가 불린 때가 아니라 **그리는 순간**의 시각 − LAG(박자가 밀려도 위치는 시간에 맞는다)."""
        if self.mode == "live":
            return time.monotonic() - LAG_SEC
        if self.t0 is None:
            return (self.now or 0.0) - LAG_SEC
        return self.t0 + (time.monotonic() - self.wall0) - LAG_SEC

    def _layout(self, W, H):
        """🔑 배치 = 위 띠 / 왼쪽 시간축(넓게) · 오른쪽 「지금」 + 카메라 — TV 가로 한 화면(사용자 11-25 · 아티팩트 초안).
        「최근 사건」 · 「누르기 직전 1.5초」 · 움직임 · 판정 상태 칸은 뺐다(사용자 11-25 「복잡하다」)."""
        k = self.k
        m, gap = 28 * k, 16 * k
        head_h, side_w = 78 * k, 540 * k
        top = m + head_h
        main = QRectF(m, top, W - 2 * m - side_w - gap, H - top - m)
        side_now = QRectF(main.right() + gap, top, side_w, 150 * k)
        side_cam = QRectF(side_now.left(), side_now.bottom() + gap, side_w, main.bottom() - side_now.bottom() - gap)
        return m, head_h, main, side_now, side_cam

    def _backdrop(self, W, H, rects, main):
        """배경 · 판 · 제목 · 시간축의 눈금 · 범례 · 줄 이름 — 창 크기가 같으면 한 번만 그린다(안 바뀌는 몫)."""
        key = (W, H)
        if getattr(self, "_bg_key", None) != key:
            img = QImage(int(W), int(H), QImage.Format.Format_RGB32)
            q = QPainter(img); q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.fillRect(QRectF(0, 0, W, H), QColor("#14171a") if self.dark else QColor("#d9d5cc"))
            for r, title in rects:
                self.panel(q, r, title)
            self.draw_timeline_static(q, main)
            q.end()
            self._bg_key, self._bg = key, img
        return self._bg

    def render_to(self, p, W, H):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.k = k = min(W / 1920.0, H / 1080.0)
        S, now = self.store, self.now
        m, head_h, main, side_now, side_cam = self._layout(W, H)
        self._main_rect = main
        p.drawImage(0, 0, self._backdrop(W, H, ((main, "시간축 — 손끝 속도 · 판정 상태 · 사건"), (side_now, "지금"),
                                                (side_cam, "카메라 — 누름 다시 보기")), main))
        # 머리 띠
        p.setPen(self.col("text")); p.setFont(self.font(34, 700))
        p.drawText(QRectF(m, m - 6 * k, W, head_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "손 움직임 · 시스템 동작")
        live = self.mode == "live"
        fresh = live and S.last_t is not None and now is not None and now - S.last_t < 2.0
        tag = (("● 실시간" if fresh else "○ 실시간 — 시연 자료를 기다리는 중") if live else
               f"▶ 지난 기록 {self.name}" + (f"  ({self.pi + 1} / {len(self.playlist)})" if len(self.playlist) > 1 else ""))
        p.setFont(self.font(22, 700)); p.setPen(self.col("danger" if fresh else "label") if live else self.col("info"))
        p.drawText(QRectF(m + 470 * k, m - 6 * k, W, head_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, tag)
        fps = sum(1 for t in S.frames if now is not None and now - 1.0 < t <= now)
        p.setPen(self.col("label")); p.setFont(self.font(20))
        p.drawText(QRectF(0, m - 6 * k, W - m, head_h), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   f"영상 {fps}장/초" + (f"   ·   기록 시작 {S.wall[11:19]}" if S.wall else ""))
        if now is None:
            return
        self.draw_timeline(p, main, S, self._paint_now() if self._shot_at is None else now - LAG_SEC)
        self.draw_now(p, side_now, S, now)
        self.draw_cam(p, side_cam, S, now)

    def panel(self, p, r, title):
        p.setPen(QPen(qc(self.T["panel_border"]), 1)); p.setBrush(qc(self.T["sheet_bg"]))
        p.drawRoundedRect(r, 8 * self.k, 8 * self.k)
        p.setPen(self.col("label")); p.setFont(self.font(17, 700))
        p.drawText(QRectF(r.left() + 16 * self.k, r.top() + 8 * self.k, r.width(), 28 * self.k), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)

    LANE = 44   # 사건 줄 간격(1920×1080 기준 px)

    def _tl_geom(self, r):
        """시간축 자리 — 아래에서부터 범례 · 시간 눈금 · 사건 세 줄(아이콘 아래 글자 몫 포함) · 상태 띠 · 속도 그래프."""
        k = self.k
        x0, x1 = r.left() + 92 * k, r.right() - 22 * k
        ly0 = r.bottom() - 210 * k                      # 사건 첫 줄(버튼) · 둘째(판정) · 셋째(작업) = + LANE
        bh = 30 * k
        by = ly0 - bh - 34 * k
        y_top, y_bot = r.top() + 78 * k, by - 18 * k
        return x0, x1, y_top, y_bot, by, bh, ly0

    def draw_timeline_static(self, p, r):
        """시간축에서 안 바뀌는 것 — 격자 · 축 글자 · 줄 이름 · 시간 눈금(창이 늘 「지금 − 10초 ~ 지금」이라 자리가 고정) · 범례(아래 · 손끝 속도만)."""
        k = self.k
        x0, x1, y_top, y_bot, by, bh, ly0 = self._tl_geom(r)
        sy = lambda v: y_bot - min(v, V_MAX) / V_MAX * (y_bot - y_top)
        p.setFont(self.font(15))
        for g in range(0, 2501, 500):
            p.setPen(QPen(qc(self.T["panel_border"]), 1)); p.drawLine(QPointF(x0, sy(g)), QPointF(x1, sy(g)))
            p.setPen(self.col("ink3")); p.drawText(QRectF(r.left(), sy(g) - 12 * k, 82 * k, 24 * k), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{g:,}")
        p.drawText(QPointF(x0, y_top - 10 * k), "속도 (px/초)")
        p.setFont(self.font(15, 700)); p.setPen(self.col("ink3"))
        p.drawText(QRectF(r.left(), by, 82 * k, bh), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "상태")
        for i, nm in enumerate(("버튼", "판정", "작업")):
            y = ly0 + i * self.LANE * k
            p.setPen(self.col("ink3")); p.setFont(self.font(15, 700))
            p.drawText(QRectF(r.left(), y - 14 * k, 82 * k, 28 * k), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, nm)
            p.setPen(QPen(qc(self.T["panel_border"]), 1)); p.drawLine(QPointF(x0, y), QPointF(x1, y))
        p.setFont(self.font(14)); p.setPen(self.col("ink3"))
        ty = r.bottom() - 84 * k
        for s in range(0, int(WIN_SEC) + 1):
            x = x1 - s / WIN_SEC * (x1 - x0)
            p.drawText(QRectF(x - 40 * k, ty, 80 * k, 22 * k), Qt.AlignmentFlag.AlignCenter, "지금" if s == 0 else f"−{s}초")
        # 범례 — 시간축 아래 · 손끝 속도만(사용자 11-25 「범례는 아래로 · 손끝 속도만」)
        sep = r.bottom() - 52 * k
        p.setPen(QPen(qc(self.T["panel_border"]), 1)); p.drawLine(QPointF(r.left() + 16 * k, sep), QPointF(r.right() - 16 * k, sep))
        yy = sep + 26 * k
        p.setPen(self.col("ink3")); p.setFont(self.font(15, 700)); p.drawText(QPointF(r.left() + 20 * k, yy + 5 * k), "손끝 속도")
        lx = r.left() + 130 * k
        p.setFont(self.font(15))
        for key in ("decel", "steady", "accel"):
            pen = QPen(self.col(self.MOVE_KEY[key]), 5 * k); pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen)
            p.drawLine(QPointF(lx, yy), QPointF(lx + 26 * k, yy))
            p.setPen(self.col("label")); p.drawText(QPointF(lx + 34 * k, yy + 5 * k), MOVE_NAME[key]); lx += 100 * k
        pen = QPen(self.col("warn"), 2 * k); pen.setStyle(Qt.PenStyle.DashLine); p.setPen(pen)
        p.drawLine(QPointF(lx, yy), QPointF(lx + 26 * k, yy))
        p.setPen(self.col("label")); p.drawText(QPointF(lx + 34 * k, yy + 5 * k), "느린 진입 기준"); lx += 170 * k
        p.fillRect(QRectF(lx, yy - 8 * k, 18 * k, 16 * k), qc("#ffffff" if self.dark else "#000000", 0.12))
        p.setPen(self.col("label")); p.drawText(QPointF(lx + 26 * k, yy + 5 * k), "손끝 안 보임")

    def draw_timeline(self, p, r, S, now):
        k = self.k
        x0, x1, y_top, y_bot, by, bh, ly0 = self._tl_geom(r)
        a, b = now - WIN_SEC, now
        sx = lambda t: x0 + (t - a) / (b - a) * (x1 - x0)
        sy = lambda v: y_bot - min(v, V_MAX) / V_MAX * (y_bot - y_top)
        # 🔑 최근 창만 훑는다 — 창고에는 수천 장이 쌓여 있다(뒤에서부터 창 앞까지)
        pts = []
        for q in reversed(S.pts):
            if q[0] < a - GAP_SEC:
                break
            pts.append(q)
        pts.reverse()
        if S.slow > 0:
            v = S.slow * S.scale
            pen = QPen(self.col("warn"), 2 * k); pen.setStyle(Qt.PenStyle.DashLine); p.setPen(pen)
            p.drawLine(QPointF(x0, sy(v)), QPointF(x1, sy(v)))
            p.setPen(self.col("warn_text")); p.drawText(QRectF(x1 - 320 * k, sy(v) - 26 * k, 320 * k, 22 * k), Qt.AlignmentFlag.AlignRight, f"느린 진입 기준 {v:,.0f}")
        # 손끝이 안 보인 구간
        gs = None
        for (t, x, *_r) in [q for q in pts if q[0] <= now] + [(now, 0, 0, None, None)]:
            if t < a:
                continue
            if x is None and gs is None:
                gs = t
            elif x is not None and gs is not None:
                if t - gs >= 0.3:
                    p.fillRect(QRectF(sx(max(gs, a)), y_top, sx(min(t, b)) - sx(max(gs, a)), y_bot - y_top), qc("#ffffff" if self.dark else "#000000", 0.05))
                gs = None
        # 속도 선 — 🔑 색깔(구분)별로 한 줄(QPainterPath)에 이어 담아 세 번만 그린다(토막마다 그리면 한 장에 2천 번)
        paths, last = {}, {}
        prev = None
        for pt in pts:
            t, x, _y, v, c = pt[:5]
            if prev is not None and prev[0] > now:
                break
            if t < a or v is None:
                prev = pt if v is not None else None
                continue
            if prev and prev[3] is not None and t - prev[0] <= GAP_SEC:
                c = c if c in ("accel", "decel") else "steady"
                if t > now:                              # 그릴 시각을 넘는 장면 — 두 장면 사이로 이어 채우고 멈춘다
                    f = (now - prev[0]) / (t - prev[0])
                    t, v = now, prev[3] + (v - prev[3]) * f
                q0, q1 = QPointF(sx(max(prev[0], a)), sy(prev[3])), QPointF(sx(t), sy(v))
                path = paths.setdefault(c, QPainterPath())
                if last.get(c) != prev[0]:
                    path.moveTo(q0)
                path.lineTo(q1)
                last[c] = t
            prev = pt
        p.setBrush(Qt.BrushStyle.NoBrush)
        for c, path in paths.items():
            pen = QPen(self.col(self.MOVE_KEY[c]), (4.5 if c != "steady" else 3) * k)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin); p.setPen(pen)
            p.drawPath(path)
        # 상태 띠
        p.setFont(self.font(15, 700))
        fill = {"IDLE": qc(self.T["gauge_track"]), "READY": self.col("label", 0.25), "PROCESS_RUN": self.col("label", 0.25),
                "MONITOR": self.col("todo", 0.85), "WARNING": self.col("warn"), "BLOCK": self.col("danger")}
        sts = list(S.states)
        for i, (t0, name, _e) in enumerate(sts):
            t1 = sts[i + 1][0] if i + 1 < len(sts) else now
            if t1 < a or t0 > b:
                continue
            xa, xb = sx(max(t0, a)), sx(min(t1, b))
            if xb - xa < 1:
                continue
            if name == "MONITOR":
                self._monitor_band(p, S, t0, t1, a, now, xa, xb, by, bh, sx)
                continue
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(fill.get(name, self.col("label", 0.25)))
            p.drawRoundedRect(QRectF(xa, by, max(xb - xa - 2 * k, 1), bh), 3 * k, 3 * k)
            if xb - xa > 70 * k:
                p.setPen(QColor("#101214") if name in ("MONITOR", "WARNING", "BLOCK") and self.dark else
                         QColor("#ffffff") if name in ("MONITOR", "WARNING", "BLOCK") else self.col("text"))
                p.drawText(QRectF(xa + 8 * k, by, xb - xa, bh), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, STATE_NAME.get(name, name))
        # 사건 줄(줄 이름 · 선은 바탕에 있다) — 🔑 같은 줄에서 가까운(26px 안) 사건은 한 묶음으로 **좌우로 나란히**, 글자는 **아이콘 아래**
        #    (경고 ▲ 와 차단 ■ 이 0.2초 안에 겹쳤다 · 글자가 옆 아이콘을 덮었다 — 사용자 11-25 · 아티팩트 초안)
        L = self.LANE * k
        groups = []
        for ev in S.events:
            if ev[0] < a or ev[0] > b:
                continue
            x = sx(ev[0])
            gl = next((g for g in reversed(groups) if g["lane"] == ev[1]), None)
            if gl is not None and x - gl["x1"] < 26 * k:
                gl["items"].append(ev); gl["x1"] = x
            else:
                groups.append({"lane": ev[1], "x0": x, "x1": x, "items": [ev]})
        last_x = {}
        for gr in groups:
            n, y = len(gr["items"]), ly0 + gr["lane"] * L
            cx = (gr["x0"] + gr["x1"]) / 2
            for i2, (t, lane, tone, sym, _text) in enumerate(gr["items"]):
                x = cx + (i2 - (n - 1) / 2) * 24 * k
                c = self.col(tone)
                if lane < 2 and i2 == 0:
                    p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 110), 1.5 * k)); p.drawLine(QPointF(sx(t), y_top), QPointF(sx(t), y - 13 * k))
                p.setPen(c); p.setFont(self.font(22, 700))
                p.drawText(QRectF(x - 20 * k, y - 16 * k, 40 * k, 32 * k), Qt.AlignmentFlag.AlignCenter, sym)
            if cx - last_x.get(gr["lane"], -1e9) > 170 * k and x0 + 40 * k < cx < x1 - 60 * k:
                label = " → ".join(e[4].split(" — ")[0].split(" (")[0] for e in gr["items"])
                p.setPen(self.col("text")); p.setFont(self.font(14))
                p.drawText(QRectF(cx - 140 * k, y + 13 * k, 280 * k, 22 * k), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, label)
                last_x[gr["lane"]] = cx
        # 지금 선(시간 눈금은 바탕에 있다)
        p.setPen(QPen(self.col("accent"), 2.5 * k)); p.drawLine(QPointF(x1, y_top - 8 * k), QPointF(x1, ly0 + 2 * L + 16 * k))

    def _monitor_band(self, p, S, t0, t1, a, now, xa, xb, by, bh, sx):
        """「버튼 근처」 구간을 손끝 단계로 나눠 칠한다 — 링(버튼 둘레) = 옅게 + 점선 테두리 · 안쪽(버튼 상자 안) = 진하게(사용자 11-25)."""
        k = self.k
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(self.col("todo", 0.25))
        p.drawRoundedRect(QRectF(xa, by, max(xb - xa - 2 * k, 1), bh), 3 * k, 3 * k)
        lo, hi = max(t0, a), min(t1, now)
        runs = []
        for q in reversed(S.pts):
            if q[0] < lo:
                break
            if q[0] > hi:
                continue
            z = q[5] if len(q) > 5 else 0
            if runs and runs[-1][2] == z:
                runs[-1][0] = q[0]
            else:
                runs.append([q[0], q[0], z])
        runs.reverse()                                    # 시간 순서 — [시작, 끝, 단계]
        p.setFont(self.font(15, 700))
        for i, (ra_t, _rb_t, z) in enumerate(runs):
            if not z:
                continue
            ra = sx(max(ra_t, lo)); rb = sx(runs[i + 1][0]) if i + 1 < len(runs) else xb
            if rb - ra < 1:
                continue
            rc = QRectF(ra, by, max(rb - ra - 1, 1), bh)
            if z == 2:
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(self.col("todo")); p.drawRect(rc)
            else:
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(self.col("todo", 0.32)); p.drawRect(rc)
                pen = QPen(self.col("todo"), 1.5 * k); pen.setStyle(Qt.PenStyle.DashLine); p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(rc.adjusted(1 * k, 1 * k, -1 * k, -1 * k))
            if rb - ra > 70 * k:
                p.setPen(QColor("#101214") if z == 2 and self.dark else QColor("#ffffff") if z == 2 else self.col("text"))
                p.drawText(QRectF(ra + 6 * k, by, rb - ra, bh), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "버튼 안" if z == 2 else "버튼 근처")

    def chip(self, p, x, y, text, color):
        k = self.k
        p.setFont(self.font(26, 700)); w = p.fontMetrics().horizontalAdvance(text) + 52 * k
        p.setPen(QPen(qc(self.T["panel_border"]), 1)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRoundedRect(QRectF(x, y, w, 44 * k), 6 * k, 6 * k)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(color); p.drawRoundedRect(QRectF(x + 12 * k, y + 14 * k, 16 * k, 16 * k), 3 * k, 3 * k)
        p.setPen(self.col("text")); p.drawText(QRectF(x + 38 * k, y, w, 44 * k), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)

    def draw_now(self, p, r, S, now):
        """지금 — 손끝 속도 · 눌러야 할 버튼 두 값만(움직임 · 판정 상태는 뺐다 — 사용자 11-25)."""
        k = self.k
        cur = next((q for q in reversed(S.pts) if q[0] <= now), None)
        seen = cur is not None and cur[1] is not None and now - cur[0] < 0.4
        x, y = r.left() + 20 * k, r.top() + 46 * k
        half = r.width() / 2
        p.setFont(self.font(16)); p.setPen(self.col("ink3"))
        p.drawText(QPointF(x, y + 16 * k), "손끝 속도 (px/초)"); p.drawText(QPointF(x + half, y + 16 * k), "눌러야 할 버튼")
        p.setPen(self.col("text")); p.setFont(self.font(46, 700))
        p.drawText(QPointF(x, y + 76 * k), f"{cur[3]:,.0f}" if seen and cur[3] is not None else "–")
        st = S.state_at(now)
        p.setPen(self.col("current_text"))
        p.drawText(QPointF(x + half, y + 76 * k), (st[2] if st and st[2] else "–"))

    def draw_cam(self, p, r, S, now):
        """카메라 칸 — 평소에는 비워 두고, 버튼을 누르면 「누르기 1.5초 전 ~ 0.5초 뒤」를 0.3배로 다시 보여 준다(사용자 11-25).
        카메라가 본 자리 그대로(배경 없는 카메라 화면) — 그 시각의 버튼 상자 · 손끝 · 지나간 길(1.5초)."""
        k = self.k
        if S.press_seq != self._rp_seq and S.last_press is not None:
            self._rp_seq = S.press_seq
            lp = S.last_press
            self._rp = (lp[0], lp[1], lp[2], time.monotonic())
        tau = None
        if self._rp is not None:
            tp, ok, btn, w0 = self._rp
            tau = tp - RP_BEFORE + (time.monotonic() - w0) * RP_SPEED
            if tau > tp + RP_AFTER:
                self._rp, tau = None, None
        area = QRectF(r.left() + 16 * k, r.top() + 44 * k, r.width() - 32 * k, r.height() - 76 * k)
        if tau is None:
            p.setPen(self.col("ink3")); p.setFont(self.font(18))
            p.drawText(area, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, "버튼을 누르면 그 순간을\n느리게 다시 보여 줍니다")
            return
        tp, ok, btn, _w0 = self._rp
        tone = self.col("done" if ok else "danger")
        fw, fh = 480 * S.scale, 640 * S.scale             # 카메라 화면(세로 · 시연이 보는 그림과 같은 좌표)
        s_ = min(area.width() / fw, area.height() / fh)
        ox, oy = area.left() + (area.width() - fw * s_) / 2, area.top() + (area.height() - fh * s_) / 2
        mx, my = (lambda x: ox + x * s_), (lambda y: oy + y * s_)
        frame = QRectF(ox, oy, fw * s_, fh * s_)
        p.setPen(QPen(tone, 2 * k)); p.setBrush(qc("#000000", 0.25)); p.drawRect(frame)
        p.save(); p.setClipRect(frame)
        st = S.state_at(tau)
        need = st[2] if st else None
        bx = S.boxes_at(tau)
        if bx:
            for name, b in bx.items():
                rc = QRectF(mx(b[0]), my(b[1]), (b[2] - b[0]) * s_, (b[3] - b[1]) * s_)
                pressed = name == btn and tau >= tp
                hot = name == need
                col = tone if pressed else self.col("current") if hot else self.col("danger") if name == "EMO" else self.col("todo", 0.8)
                p.setPen(QPen(col, (3.5 if pressed else 3 if hot else 1.5) * k))
                p.setBrush(QColor(col.red(), col.green(), col.blue(), 56) if (pressed or hot) else Qt.BrushStyle.NoBrush)
                p.drawRect(rc)
                p.setPen(self.col("text")); p.setFont(self.font(14, 700))
                p.drawText(QRectF(rc.left() - 4 * k, rc.top() - 22 * k, 80 * k, 20 * k), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, name)
        tr = [q for q in S.pts if tau - RP_BEFORE < q[0] <= tau and q[1] is not None]
        for i in range(1, len(tr)):
            if tr[i][0] - tr[i - 1][0] > GAP_SEC:
                continue
            c = self.col(self.MOVE_KEY.get(tr[i][4], "label")); c.setAlphaF(0.3 + 0.7 * i / len(tr))
            pen = QPen(c, 5 * k); pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen)
            p.drawLine(QPointF(mx(tr[i - 1][1]), my(tr[i - 1][2])), QPointF(mx(tr[i][1]), my(tr[i][2])))
        if tr and tau - tr[-1][0] < 0.4:
            p.setPen(QPen(QColor("#14171a") if self.dark else QColor("#ffffff"), 2 * k)); p.setBrush(self.col("accent"))
            p.drawEllipse(QPointF(mx(tr[-1][1]), my(tr[-1][2])), 10 * k, 10 * k)
        if not bx:
            p.setPen(self.col("ink3")); p.setFont(self.font(16)); p.drawText(frame, Qt.AlignmentFlag.AlignCenter, "버튼이 보이지 않습니다")
        p.restore()
        p.setPen(tone); p.setFont(self.font(17, 700))
        when = f"누르기 {tp - tau:.1f}초 전" if tau < tp else "누름"
        p.drawText(QRectF(ox + 10 * k, oy + 8 * k, frame.width() - 20 * k, 26 * k), Qt.AlignmentFlag.AlignLeft,
                   f"다시 보기 {RP_SPEED:g}배 — {btn} 누름{'' if ok else ' (틀린 버튼)'}  {when}")
        p.setPen(self.col("label")); p.setFont(self.font(14, 600))
        p.drawText(QRectF(area.left(), area.bottom() + 6 * k, area.width(), 22 * k), Qt.AlignmentFlag.AlignLeft,
                   "카메라가 본 자리 그대로 · 다시 보기가 끝나면 비워 둡니다")


def _rec_name(path):
    """파일 이름 → 화면 이름 — 「20261012_175844_측정_장소1_위반」 → 「10/12 17:58 측정 장소1_위반」."""
    b = os.path.basename(path).replace(".jsonl", "")
    m = re.match(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})\d{2}_?(.*)", b)
    return f"{int(m[2])}/{int(m[3])} {m[4]}:{m[5]} {m[6].replace('_', ' ')}".strip() if m else b


def load(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay"); ap.add_argument("--window", action="store_true")
    ap.add_argument("--theme", default="dark"); ap.add_argument("--shot"); ap.add_argument("--at", type=float, default=20.0)
    a = ap.parse_args()
    if a.shot:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        os.nice(10)                                # 시연이 바쁠 때 양보한다
    except OSError:
        pass
    app = QApplication(sys.argv[:1])
    lines, name, playlist = None, "", []
    if a.replay:
        playlist = monitor_feed.list_records() if a.replay in ("all", "latest") else [a.replay]
        if a.replay == "latest":
            playlist = playlist[:1]
        if not playlist or not os.path.exists(playlist[0]):
            print("지난 기록이 없습니다 — 모니터링을 켠 채 시연을 한 번 돌리면 생깁니다", file=sys.stderr)
            return 4
        lines, name = load(playlist[0]), _rec_name(playlist[0])
    v = View("replay" if a.replay else "live", lines, name, a.theme, playlist)
    if a.shot:
        v.pump(force_now=a.at); v._shot_at = a.at
        img = QImage(1920, 1080, QImage.Format.Format_ARGB32)
        p = QPainter(img); v.render_to(p, 1920, 1080); p.end()
        img.save(a.shot)
        print("그림 저장", a.shot)
        return 0
    screens = QGuiApplication.screens()
    tv = next((s for s in screens if s is not QGuiApplication.primaryScreen()), None)
    if tv is None and not a.window:
        print("TV(두 번째 화면)가 연결돼 있지 않습니다 — 콘솔 화면에는 띄우지 않습니다", file=sys.stderr)
        return 3
    if tv is not None:
        v.setGeometry(tv.geometry()); v.showFullScreen()
    else:
        g = QGuiApplication.primaryScreen().availableGeometry()
        v.resize(min(1920, g.width()), min(1080, g.height())); v.show()      # 시험 — TV(1920×1080)와 같은 크기로
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
