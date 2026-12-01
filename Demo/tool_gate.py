"""공구 추론 게이트 — GUI 쪽에서 공구 검출을 부르는 **유일한 접점**.

정본: ../docs/superpowers/specs/2026-08-14-공구입력-A2-design.md §3·§4.6

갈래는 둘이다 — `HailoToolGate`(NPU · HEF · 시연 모델 설계 2026-10-07 §2.3)와 꺼진 갈래 `DisabledToolGate`.
만드는 곳은 `create_tool_gate()` 하나이고, 바깥 인터페이스는 `start()`·`stop()`·`available`·`request()`·`poll()` 이다.
🗑️ CPU 워커 갈래(`ToolGate` + `tool_worker.py` · `tool_v3.pt` · rfenv)는 2026-12-01 프로젝트 종료 정리 때 걷었다 —
   Rpi5 꼬리표 `종료-교내본선` 에 그대로 있다.

⚠️ 실패에 견딘다 — 모델을 못 올리면 `available` 이 False 로 남고 GUI 는 종전대로 돈다.
   🔴 단 **로그에 눈에 띄게 남긴다.** 이 경우 `wait_tool` 단계의 게이트가 영영 안 열리므로,
   조용히 넘어가면 원인을 못 찾는다.
"""

import json
import os
import threading
import time


class HailoToolGate:
    """공구 추론 — NPU(HEF) 갈래. 바깥 인터페이스 = start·stop·available·request·poll.

    정본: 상위 docs/superpowers/specs/2026-10-07-시연모델-재학습HEF-design.md §2.3

    - 생성 때(프로그램 시작 · 카메라 스레드가 돌기 전) 한 번 적재한다 — 버튼·손과 같은 공유 장치.
      start() 는 화면 스레드에서 불리므로 거기서 장치를 구성하면 카메라 추론과 겹친다.
    - request() 는 카메라 스레드에서 **그 자리에서** 추론한다(재압축 없음 · 640 늘리기 = 학습·채점과 같은 입력).
      결과는 그 프레임의 손끝과 함께 보관하고 poll() 이 한 번 돌려준다.
    - 🔴 적재 실패(파일 없음·장치 오류)면 available False + 로그 — **CPU 로 저절로 바꾸지 않는다**
      (다른 모델이 조용히 돌면 시연 기준이 흐려진다).
    - 🔑 검사마다 결과를 **음성비서 공유 파일**(`<TOOL_SHM_DIR>/resp.json` · CPU 워커와 같은 자리·모양)에도 쓴다 —
      음성비서(`voice_lib.read_tool_dets`)가 「보이는 공구」를 거기서 읽는다. 10/7 NPU 로 바꾼 뒤 이 파일을 아무도
      안 써 음성비서가 공구를 몰랐다(공구 구간 설계 D2). 끄거나 닫으면 지운다.
    - 🔴 생성 때 낸 로그는 화면 로그에 안 붙는다(CameraThread.__init__ 시점 — 손 검출과 같은 함정) →
      `loaded`·`reason` 을 두어 시연 화면이 시작 로그에 다시 적고, start() 도 실패면 다시 알린다(리뷰 I-1).
    """

    _ERR_LOG_SEC = 5.0               # 추론 오류가 이어져도 로그는 이 간격에 한 번(camera_thread C12 와 같은 값)

    def __init__(self, hef=None, names=None, conf=None, log=None, detector_factory=None, shm_dir=None):
        import config
        self._hef = hef if hef is not None else config.TOOL_HEF_PATH
        self._shm = shm_dir if shm_dir is not None else config.TOOL_SHM_DIR   # 음성비서 공유 파일 자리(D2)
        self._seq = 0
        self._share_err_at = None
        self._names = tuple(names if names is not None else config.TOOL_NAMES)
        self._conf = float(conf if conf is not None else config.TOOL_CONF)
        self._log = log or (lambda m: None)
        self._lock = threading.Lock()
        self._on = False
        self._gen = 0                # start·stop 마다 올린다 — 추론 도중 꺼졌다 켜져도 옛 결과가 새지 않게(리뷰 m3)
        self._result = None          # (dets, fingertip) — poll() 이 한 번 돌려준다
        self._err_at = None
        self._det = None
        self.loaded = False
        self.reason = ""
        try:
            if not os.path.exists(self._hef):
                raise FileNotFoundError(self._hef)
            if detector_factory is None:
                from detector import HailoDetector
                detector_factory = lambda: HailoDetector(hef_path=self._hef,          # noqa: E731
                                                         names=dict(enumerate(self._names)))
            self._det = detector_factory()
            self.loaded = True
            self.reason = f"NPU 적재 — {os.path.basename(self._hef)} · 문턱 {self._conf}"
            self._log(f"[공구] {self.reason} · {', '.join(self._names)}")
        except Exception as e:                                # noqa: BLE001
            self._det = None
            self.reason = f"NPU 공구 모델을 올리지 못했습니다({e})"
            self._log(f"[공구] ⚠️ 비활성 — {self.reason}. 공구 지참 단계가 자동으로 넘어가지 않습니다.")
        # 🔴 검출기(HailoDetector.detect)가 먼저 YOLO_CONF_LOW(버튼 설정)로 거른다 — 그보다 낮은 공구 문턱은 안 먹는다(리뷰 m5)
        low = getattr(config, "YOLO_CONF_LOW", 0.0)
        if self._conf < low:
            warn = f"⚠️ 공구 문턱 {self._conf} 이 검출기 하한 YOLO_CONF_LOW {low} 보다 낮다 — 실제 문턱은 {low}"
            self.reason += f" · {warn}"          # 생성 때 로그는 화면에 안 붙는다 — 시작 줄이 reason 으로 다시 적는다
            self._log(f"[공구] {warn}")

    def start(self):
        with self._lock:
            self._on = True
            self._gen += 1
            self._result = None
            det = self._det
        if det is None:
            self._log(f"[공구] ⚠️ 비활성 — {self.reason}. 공구 지참 단계가 자동으로 넘어가지 않습니다.")

    def stop(self):
        with self._lock:
            self._on = False
            self._gen += 1
            self._result = None       # 서브 작업이 끝난 뒤 늦게 남은 결과를 내지 않는다
            self._unshare()           # 같은 잠금 안 — request 가 그 뒤에 다시 쓰지 못한다

    @property
    def available(self):
        with self._lock:
            return self._on and self._det is not None

    def request(self, frame, fingertip):
        with self._lock:
            if not (self._on and self._det is not None):
                return
            det, gen = self._det, self._gen
        try:
            raw = det.detect(frame)
        except Exception as e:                                # noqa: BLE001 — 그 요청만 버린다(카메라는 계속)
            now = time.monotonic()
            if self._err_at is None or now - self._err_at >= self._ERR_LOG_SEC:
                self._err_at = now
                self._log(f"[공구] NPU 추론 오류 — 그 요청만 버린다: {e!r}")
            return
        dets = [(det.class_name(c), float(s), float(x1), float(y1), float(x2), float(y2))
                for c, s, x1, y1, x2, y2 in raw if s >= self._conf]
        with self._lock:
            if not (self._on and self._gen == gen):
                return
            self._result = (dets, fingertip)
            # 🔑 잠금 안에서 쓴다 — 밖에서 쓰면 화면 스레드의 stop()·close() 가 지운 **뒤에** 다시 써 낡은 파일이
            #    남을 수 있었다(최종 리뷰 Minor 1 · tmpfs 라 µs 수준).
            self._share(dets)

    def _share(self, dets):
        """음성비서가 읽는 공구 검출 파일 — 종전 CPU 워커와 같은 자리·모양 `{"seq", "dets"}`(D2).

        임시 파일에 쓰고 이름을 바꿔 한 번에 바꾼다(반쯤 쓰인 파일을 읽지 않게).
        🔴 실패해도 판정은 계속한다 — 음성 안내만 빠진다. 로그는 _ERR_LOG_SEC 간격에 한 번.
        """
        try:
            os.makedirs(self._shm, exist_ok=True)
            self._seq += 1
            path = os.path.join(self._shm, "resp.json")
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"seq": self._seq, "dets": [list(d) for d in dets]}, f)
            os.replace(tmp, path)
        except OSError as e:
            now = time.monotonic()
            if self._share_err_at is None or now - self._share_err_at >= self._ERR_LOG_SEC:
                self._share_err_at = now
                self._log(f"[공구] 음성비서 공유 파일을 못 썼다(판정은 계속): {e!r}")

    def _unshare(self):
        """공유 파일을 지운다 — 꺼진 뒤 낡은 검출을 음성비서가 읽지 않게(신선도 3초 전이라도)."""
        try:
            os.remove(os.path.join(self._shm, "resp.json"))
        except OSError:
            pass

    def poll(self):
        with self._lock:
            got, self._result = self._result, None
            return got

    def close(self):
        with self._lock:
            det, self._det = self._det, None
            self._on = False
            self._result = None
            self.loaded = False
            self.reason = "닫힘"
            self._unshare()
        if det is not None:
            try:
                det.close()
            except Exception:                                 # noqa: BLE001
                pass


class DisabledToolGate:
    """꺼진 공구 갈래 — 같은 바깥 인터페이스로 아무것도 하지 않고, 꺼진 사유를 시작 로그·start() 에 남긴다."""

    loaded = False

    def __init__(self, reason, log=None):
        self.reason = reason
        self._log = log or (lambda m: None)
        self._log(f"[공구] ⚠️ 비활성 — {reason}")

    def start(self):
        self._log(f"[공구] ⚠️ 비활성 — {self.reason}. 공구 지참 단계가 자동으로 넘어가지 않습니다.")

    def stop(self):
        pass

    @property
    def available(self):
        return False

    def request(self, frame, fingertip):
        pass

    def poll(self):
        return None

    def close(self):
        pass


def create_tool_gate(log=None):
    """설정(`config.TOOL_BACKEND`)대로 공구 추론 갈래를 만든다 — "hailo" = NPU(다른 값은 꺼진 갈래 · "cpu" 워커는 2026-12-01 걷음).
    모르는 값은 꺼진 갈래(DisabledToolGate) — 오타가 조용히 어느 한쪽으로 가지 않고, 사유가 시작 로그에 남는다(리뷰 m7·후속 m2)."""
    import config
    backend = getattr(config, "TOOL_BACKEND", "hailo")
    if backend == "hailo":
        return HailoToolGate(log=log)
    return DisabledToolGate(f"알 수 없는 TOOL_BACKEND {backend!r}(\"hailo\" 만 된다)", log=log)
