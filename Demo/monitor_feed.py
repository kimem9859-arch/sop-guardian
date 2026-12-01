"""모니터링 자료 내보내기 — 시연 프로그램이 손끝 · 버튼 위치 · 사건을 밖으로 낸다(TV 모니터링 `monitor_view.py` 가 받는다).

설계 = 상위 sop-project docs/superpowers/specs/2026-11-24-손속도-모니터링-design.md

🔴 **기본 꺼짐** — `start()` 를 부르기 전에는 모든 호출이 바로 돌아온다(시연은 종전과 같다).
🔴 시연을 막지 않는다 — 보내기는 UDP(받는 쪽이 없어도 버려질 뿐) · 파일 쓰기는 배경 스레드 · 무엇이 나도 예외를 올리지 않는다
   (Qt 슬롯에서 예외가 나면 PyQt6 가 앱 전체를 내린다 — measure_log 와 같은 약속).

한 줄 = JSON 하나(UDP 한 덩어리 = 파일 한 줄 · 시각 t = time.monotonic() 초):
  {"k":"hdr","scale":1.6,"slow":375.0,"dwell":0.3,"wall":"2026-11-25T10:00:00"}   scale = 화면 px ÷ VGA 기준 px
  {"k":"f","t":..,"x":..,"y":..,"roi":"B2","lv":1}     손끝(VGA 기준 px · 안 보이면 x · y 없음) · roi = 손끝이 든 버튼 · lv 1 링 / 2 안쪽
  {"k":"b","t":..,"b":{"B1":[x1,y1,x2,y2],…}}          확정된 버튼 상자(화면 px) — 매 장면
  {"k":"e","t":..,"kind":"press","d":{…}}               사건 — measure_log 의 kind · data 그대로(+ btn_up = 버튼 뗌)
"""
import datetime
import json
import os
import queue
import socket
import threading
import time

PORT = 47810                       # 127.0.0.1 — 이 파이 안에서만
BOX_EVERY_SEC = 0.0        # 매 장면 — 안경 카메라라 버튼이 화면 속에서 움직여, 모니터링이 손끝을 콘솔 기준으로 옮기는 데 쓴다(11-25 · 한 줄 약 150바이트)
HDR_EVERY_SEC = 2.0                # 머리줄(배율 · 기준 · 지금 상태)을 다시 내는 간격
DEFAULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "monitor")


class MonitorFeed:
    def __init__(self, out_dir=None, port=PORT, log=None):
        self.on = False
        self.path = None
        self._dir = out_dir or DEFAULT_DIR
        self._addr = ("127.0.0.1", port)
        self._log = log or (lambda m: None)
        self._sock = None
        self._q = None
        self._th = None
        self._box_at = 0.0
        self._hdr = None
        self._hdr_at = None                # 머리줄을 마지막으로 낸 장면 시각(첫 장면부터 센다)
        self._state = (None, None)         # (지금 상태, 눌러야 할 버튼) — 머리줄에 실어 늦게 뜬 창이 받게 한다
        self.dropped = 0

    # ── 켜고 끄기 ────────────────────────────────────────────────────────────
    def start(self, scale=1.0, slow=0.0, dwell=0.0, state=None, expected=None):
        """켠다 — 기록 파일을 새로 연다. 이미 켜져 있으면 머리줄만 다시 보낸다(모니터링 창을 다시 띄웠을 때)."""
        try:
            if not self.on:
                os.makedirs(self._dir, exist_ok=True)
                self.path = os.path.join(self._dir, time.strftime("%Y%m%d_%H%M%S") + ".jsonl")
                self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self._sock.setblocking(False)
                self._q = queue.Queue(maxsize=20000)
                self._th = threading.Thread(target=self._writer, args=(self.path, self._q), name="monitor-feed", daemon=True)
                self._th.start()
                self.on = True
            self._hdr_at = None
            self._hdr = {"k": "hdr", "scale": scale, "slow": slow, "dwell": dwell,
                         "wall": datetime.datetime.now().isoformat(timespec="seconds")}
            self._put(self._hdr)
            if state:
                self.event("state", new=state, expected=expected, old=None)
            return True
        except Exception as e:                     # noqa: BLE001
            self.on = False
            self._log(f"[모니터링] 자료 내보내기를 켜지 못했다 — {e}")
            return False

    def stop(self):
        if not self.on:
            return
        self.on = False
        try:
            self._q.put_nowait(None)
            self._th.join(timeout=2.0)
            self._sock.close()
        except Exception:                          # noqa: BLE001
            pass

    def set_scale(self, scale):
        """화면 배율이 정해지거나 바뀌면 머리줄을 다시 낸다 — 배율은 첫 프레임 뒤에야 정해진다(XGA 1.6)."""
        if self.on and self._hdr and scale != self._hdr["scale"]:
            self._hdr = dict(self._hdr, scale=scale)
            self._put(self._hdr)

    # ── 내보내기 ─────────────────────────────────────────────────────────────
    def frame(self, t, tip=None, roi=None, level=0):
        if not self.on:
            return
        if self._hdr_at is None:
            self._hdr_at = t
        elif t - self._hdr_at >= HDR_EVERY_SEC and self._hdr:
            # 🔑 머리줄을 2초마다 다시 — 모니터링 창은 시연이 켠 **뒤에** 떠서 첫 머리줄 · 첫 상태를 놓쳤다
            #    (배율 1.0 · 느린 진입 기준 없음 · 상태 띠 비어 있음 — 11-25 현장 TV)
            self._hdr_at = t
            self._put(dict(self._hdr, t=round(t, 4), state=self._state[0], expected=self._state[1]))
        d = {"k": "f", "t": round(t, 4)}
        if tip is not None:
            d["x"], d["y"] = round(tip[0], 1), round(tip[1], 1)
        if roi:
            d["roi"], d["lv"] = roi, level
        self._put(d)

    def boxes(self, dets, t=None):
        """dets = [(이름, 점수, x1, y1, x2, y2), …] — 매 장면 낸다(BOX_EVERY_SEC > 0 이면 그 간격)."""
        if not self.on:
            return
        now = time.monotonic() if t is None else t
        if not dets or (BOX_EVERY_SEC > 0 and now - self._box_at < BOX_EVERY_SEC):
            return
        self._box_at = now
        try:
            self._put({"k": "b", "t": round(now, 4), "b": {d[0]: [int(v) for v in d[2:6]] for d in dets}})
        except Exception:                          # noqa: BLE001
            self.dropped += 1

    def event(self, kind, t=None, **data):
        if kind == "state":
            self._state = (data.get("new"), data.get("expected") or self._state[1])
        if not self.on:
            return
        self._put({"k": "e", "t": round(time.monotonic() if t is None else t, 4), "kind": kind, "d": data})

    def _put(self, d):
        try:
            line = json.dumps(d, ensure_ascii=False, separators=(",", ":"), default=str)
            try:
                self._sock.sendto(line.encode("utf-8"), self._addr)
            except OSError:
                pass                               # 받는 쪽이 없거나 버퍼가 찼다 — 실시간 화면만 한 줄 빠진다
            self._q.put_nowait(line)
        except Exception:                          # noqa: BLE001 — queue.Full 포함
            self.dropped += 1

    @staticmethod
    def _writer(path, q):
        with open(path, "a", encoding="utf-8") as f:
            last = time.monotonic()
            while True:
                try:
                    line = q.get(timeout=0.5)
                except queue.Empty:
                    line = ""
                if line is None:
                    break
                if line:
                    f.write(line + "\n")
                if time.monotonic() - last > 0.5:
                    f.flush()
                    last = time.monotonic()


class TeeLog:
    """측정 기록기(measure_log.NullLog · MeasureLog)를 감싼다 — 사건을 모니터링에도 낸다. 나머지는 그대로 넘긴다."""

    def __init__(self, inner, feed):
        self._inner, self._feed = inner, feed

    def event(self, kind, t=None, **data):
        self._inner.event(kind, t=t, **data)
        self._feed.event(kind, t=t, **data)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def list_records(out_dir=None):
    """기록 파일 — 최근 것부터(파일 이름이 「날짜_시각…」으로 시작한다 · 10월 측정을 바꾼 것도 같은 규칙)."""
    d = out_dir or DEFAULT_DIR
    try:
        return [os.path.join(d, f) for f in sorted((f for f in os.listdir(d) if f.endswith(".jsonl")), reverse=True)]
    except OSError:
        return []


def latest_record(out_dir=None):
    """가장 최근 기록 파일(없으면 None) — 「지난 기록」 재생이 쓴다."""
    d = out_dir or DEFAULT_DIR
    try:
        fs = sorted(f for f in os.listdir(d) if f.endswith(".jsonl"))
    except OSError:
        return None
    return os.path.join(d, fs[-1]) if fs else None
