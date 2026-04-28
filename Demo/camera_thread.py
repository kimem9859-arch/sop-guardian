import socket
import struct
import threading
import time

import cv2
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtGui import QImage

from config import (
    CAMERA_FLIP_VERTICAL, FSM_STATES, BUTTON_ROIS,
    CAMERA_TCP_IP, CAMERA_TCP_PORT,
    TCP_RECV_TIMEOUT_SEC, TCP_RECONNECT_DELAY_SEC, TCP_MAX_FRAME_BYTES,
)

# =============================================================================
# [MediaPipe 임포트] 설치 안 되거나 오류 시에도 프로그램은 동작
# =============================================================================
MEDIAPIPE_AVAILABLE = False
try:
    import mediapipe as mp
    _test = mp.solutions.hands
    MEDIAPIPE_AVAILABLE = True
except Exception:
    pass


class CameraThread(QThread):
    """
    ESP32-S3 TCP 스트림 수신 + MediaPipe 손 추적 + ROI 오버레이 스레드.

    시그널:
        change_pixmap_signal(QImage) — 처리된 프레임을 GUI에 전달
        log_signal(str)              — 로그 메시지를 GUI에 전달
        finger_roi_signal(str)       — 검지가 위치한 ROI id (없으면 빈 문자열)
    """

    change_pixmap_signal = pyqtSignal(QImage)
    log_signal           = pyqtSignal(str)
    finger_roi_signal    = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._running = True
        self.sock     = None

        # MediaPipe 초기화
        self._mediapipe_ok = False
        if MEDIAPIPE_AVAILABLE:
            try:
                self._mp_hands      = mp.solutions.hands
                self._mp_draw       = mp.solutions.drawing_utils
                self._hands = self._mp_hands.Hands(
                    static_image_mode=False,
                    max_num_hands=1,
                    min_detection_confidence=0.7,
                    min_tracking_confidence=0.5,
                )
                self._mediapipe_ok = True
            except Exception as e:
                print(f"[MediaPipe 초기화 실패] {e}")

        # 공유 변수 — 메인 스레드에서 쓰고 카메라 스레드에서 읽음
        self._roi_lock          = threading.Lock()
        self._correct_roi_id    = ""
        self._roi_active        = False
        self._current_fsm_state = "IDLE"

    # =========================================================================
    # [메인 스레드에서 호출]
    # =========================================================================
    def set_roi_config(self, correct_roi_id, active):
        with self._roi_lock:
            self._correct_roi_id = correct_roi_id
            self._roi_active     = active

    def set_fsm_state(self, state):
        with self._roi_lock:
            self._current_fsm_state = state

    # =========================================================================
    # [스레드 메인 루프]
    # =========================================================================
    def run(self):
        if self._mediapipe_ok:
            self.log_signal.emit("[MediaPipe] 손 추적 모듈 로드 완료.")
        else:
            self.log_signal.emit("[MediaPipe] 사용 불가! pip install mediapipe==0.10.14")

        while self._running:
            self.sock = self._connect_tcp()
            if self.sock is None:
                if not self._running:
                    break
                self.log_signal.emit(
                    f"[카메라] {TCP_RECONNECT_DELAY_SEC:.0f}초 후 재연결..."
                )
                time.sleep(TCP_RECONNECT_DELAY_SEC)
                continue

            try:
                while self._running:
                    header = self._recv_exact(4)
                    if header is None:
                        break

                    length = struct.unpack('<I', header)[0]
                    if length == 0 or length > TCP_MAX_FRAME_BYTES:
                        self.log_signal.emit(
                            f"[카메라] 비정상 프레임 크기({length}). 재연결합니다."
                        )
                        break

                    data = self._recv_exact(length)
                    if data is None:
                        break

                    frame = cv2.imdecode(
                        np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR
                    )
                    if frame is None:
                        continue

                    frame = self._process_frame(frame)

                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    qt_image = QImage(
                        rgb.data, w, h, ch * w, QImage.Format_RGB888
                    )
                    self.change_pixmap_signal.emit(qt_image)

            except Exception as e:
                if self._running:
                    self.log_signal.emit(f"[카메라] 수신 오류: {e}")
            finally:
                if self.sock is not None:
                    try:
                        self.sock.close()
                    except Exception:
                        pass
                    self.sock = None

            if self._running:
                self.log_signal.emit(
                    f"[카메라] 스트림 끊김. {TCP_RECONNECT_DELAY_SEC:.0f}초 후 재연결..."
                )
                time.sleep(TCP_RECONNECT_DELAY_SEC)

        self.log_signal.emit("[카메라] 카메라 자원이 해제되었습니다.")

    # =========================================================================
    # [프레임 처리]
    # =========================================================================
    def _process_frame(self, frame):
        if CAMERA_FLIP_VERTICAL:
            frame = cv2.flip(frame, 0)

        h, w, _ = frame.shape
        finger_in_roi = ""
        fingertip_pos = None

        # MediaPipe 손 감지
        if self._mediapipe_ok:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = self._hands.process(rgb)
            rgb.flags.writeable = True

            if results.multi_hand_landmarks:
                for hand_lm in results.multi_hand_landmarks:
                    self._mp_draw.draw_landmarks(
                        frame, hand_lm, self._mp_hands.HAND_CONNECTIONS,
                        self._mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=3),
                        self._mp_draw.DrawingSpec(color=(255, 255, 255), thickness=2),
                    )
                    idx_tip = hand_lm.landmark[self._mp_hands.HandLandmark.INDEX_FINGER_TIP]
                    fx = int(idx_tip.x * w)
                    fy = int(idx_tip.y * h)
                    fingertip_pos = (fx, fy)
                    cv2.circle(frame, (fx, fy), 12, (255, 0, 255), -1)
                    cv2.circle(frame, (fx, fy), 14, (255, 255, 255), 2)

        # 공유 변수 읽기
        with self._roi_lock:
            roi_active      = self._roi_active
            correct_roi_id  = self._correct_roi_id
            state           = self._current_fsm_state

        # ROI 비활성 상태면 시그널만 보내고 종료
        if not roi_active:
            self.finger_roi_signal.emit("")
            return frame

        # ROI 박스 그리기 및 충돌 검사
        for roi in BUTTON_ROIS:
            rx, ry, rw, rh = roi["rect"]
            x1, y1 = int(rx * w), int(ry * h)
            x2, y2 = int((rx + rw) * w), int((ry + rh) * h)

            is_correct = (roi["id"] == correct_roi_id)
            is_hovered = False
            if fingertip_pos is not None:
                fx, fy = fingertip_pos
                if x1 <= fx <= x2 and y1 <= fy <= y2:
                    is_hovered = True
                    finger_in_roi = roi["id"]

            color      = (0, 200, 0) if is_correct else (0, 0, 200)
            label_text = f"{roi['label']} [정답]" if is_correct else roi["label"]

            overlay = frame.copy()
            alpha   = 0.30 if is_hovered else 0.12
            cv2.rectangle(overlay, (x1, y1), (x2, y2), color, -1)
            frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3 if is_hovered else 1)
            cv2.putText(frame, label_text, (x1 + 5, y1 + 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

        # 상태별 시각 효과
        if state == "WARNING" and int(time.time() * 4) % 2 == 0:
            cv2.rectangle(frame, (0, 0), (w - 1, h - 1), (0, 0, 255), 8)
        if state == "MONITORING":
            cv2.rectangle(frame, (0, 0), (w - 1, h - 1), (0, 255, 255), 4)

        # 상태 텍스트 오버레이
        if state and state != "IDLE":
            state_label  = FSM_STATES.get(state, {}).get("label", state)
            display_text = f"[{state_label}] {state}"
            text_size    = cv2.getTextSize(display_text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
            cv2.rectangle(frame, (8, 8), (18 + text_size[0], 18 + text_size[1]), (0, 0, 0), -1)
            cv2.putText(frame, display_text, (12, 12 + text_size[1]),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        self.finger_roi_signal.emit(finger_in_roi)
        return frame

    # =========================================================================
    # [TCP 연결]
    # =========================================================================
    def _connect_tcp(self):
        try:
            self.log_signal.emit(
                f"[카메라] ESP32-S3 연결 시도: {CAMERA_TCP_IP}:{CAMERA_TCP_PORT}"
            )
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(TCP_RECV_TIMEOUT_SEC)
            sock.connect((CAMERA_TCP_IP, CAMERA_TCP_PORT))
            self.log_signal.emit(
                f"[카메라] 연결 성공! ({CAMERA_TCP_IP}:{CAMERA_TCP_PORT})"
            )
            return sock
        except Exception as e:
            self.log_signal.emit(f"[카메라] TCP 연결 실패: {e}")
            return None

    def _recv_exact(self, length):
        data = b''
        while len(data) < length:
            if not self._running:
                return None
            try:
                chunk = self.sock.recv(length - len(data))
            except socket.timeout:
                self.log_signal.emit("[카메라] 수신 타임아웃")
                return None
            if not chunk:
                return None
            data += chunk
        return data

    def stop(self):
        self._running = False
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
        self.wait()
