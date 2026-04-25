import cv2
import numpy as np
import socket
import struct
import sys
import time
import threading
import os
import subprocess

# ESP32 IP
ip = "10.220.25.235"
port = 8888
if len(sys.argv) > 1:
    ip = sys.argv[1]

video_dir = "/home/pi/claude-project/camera_stream_tcp/recordings"
log_dir = "/home/pi/claude-project/camera_stream_tcp/logs"
os.makedirs(video_dir, exist_ok=True)
os.makedirs(log_dir, exist_ok=True)

timestamp = time.strftime('%Y%m%d_%H%M%S')
log_file = os.path.join(log_dir, f"tcp_log_{timestamp}.txt")
video_path = os.path.join(video_dir, f"{timestamp}.avi")
writer = None

latest_frame = None
frame_lock = threading.Lock()
running = True
frame_count = 0
corrupt_count = 0
total_bytes = 0
disconnect_count = 0
event_count = 0
writer_lock = threading.Lock()
test_start = time.time()
TEST_DURATION = 3600  # 1시간

# FPS 급락 감지용
fps_window = []
fps_window_lock = threading.Lock()
fps_drop = False          # 급락 상태 여부
fps_drop_lock = threading.Lock()

def warmup():
    return time.time() - test_start < 3

def log(msg):
    t = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{t}] {msg}"
    print(line)
    with open(log_file, "a") as f:
        f.write(line + "\n")

def recv_exact(sock, length):
    data = b''
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise ConnectionError("소켓 연결 끊김")
        data += chunk
    return data

def receive_stream():
    global latest_frame, running, frame_count, corrupt_count, total_bytes, fps_drop, event_count

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.settimeout(10)
        sock.connect((ip, port))
        log(f"TCP 연결됨: {ip}:{port}")
    except Exception as e:
        log(f"연결 실패: {e}")
        return

    frame_times = []

    try:
        while running:
            header = recv_exact(sock, 4)
            length = struct.unpack('<I', header)[0]

            if length == 0 or length > 200000:
                if not warmup():
                    event_count += 1
                    log(f"[비정상 프레임] 크기: {length}")
                break

            data = recv_exact(sock, length)
            total_bytes += 4 + length

            frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                corrupt_count += 1
                if not warmup():
                    event_count += 1
                    log(f"[깨진 프레임] #{frame_count+1}")
                continue

            frame = cv2.flip(frame, 0)
            with frame_lock:
                latest_frame = frame
            frame_count += 1

            now = time.time()
            frame_times.append(now)

            with writer_lock:
                if writer is not None:
                    writer.write(frame)

            # 순간 FPS (최근 5초)
            frame_times = [t for t in frame_times if now - t <= 5]
            instant_fps = len(frame_times) / 5.0

            # 전체 평균 FPS
            elapsed = now - test_start
            avg_fps_total = frame_count / elapsed if elapsed > 0 else 0

            with fps_window_lock:
                fps_window.append(now)

            if avg_fps_total > 0 and not warmup():
                with fps_drop_lock:
                    if not fps_drop and instant_fps < avg_fps_total * 0.4:
                        fps_drop = True
                        event_count += 1
                        log(f"[FPS 급락] 순간 FPS: {instant_fps:.1f} / 전체평균 {avg_fps_total:.1f} / 프레임 #{frame_count} → 1초 모니터링 전환")
                    elif fps_drop and instant_fps >= avg_fps_total * 0.8:
                        fps_drop = False
                        event_count += 1
                        log(f"[FPS 회복] 순간 FPS: {instant_fps:.1f} / 전체평균 {avg_fps_total:.1f} / 프레임 #{frame_count} → 5초 모니터링 복귀")

    except Exception as e:
        if not warmup():
            event_count += 1
            log(f"[수신 오류] {time.strftime('%Y-%m-%d %H:%M:%S')} / {e}")
    finally:
        sock.close()

def stream_with_reconnect():
    global running, disconnect_count
    while running:
        receive_stream()
        if not running:
            break
        disconnect_count += 1
        log(f"[끊김 #{disconnect_count}] 3초 후 재연결 시도")
        time.sleep(3)
        if running:
            log("[재연결] 시도 중...")

def ping_monitor():
    global event_count
    while running:
        r = subprocess.run(
            ["ping", "-c", "1", "-W", "1", ip],
            capture_output=True, text=True
        )
        ping_ms = None
        if "time=" in r.stdout:
            ping_ms = float(r.stdout.split("time=")[1].split(" ")[0])
            ping_str = f"{ping_ms:.1f}ms"
        else:
            ping_str = "타임아웃"
        with fps_window_lock:
            recent = [t for t in fps_window if time.time() - t <= 5]
        fps_5s = len(recent) / 5.0
        log(f"Ping: {ping_str} / FPS: {fps_5s:.1f} / 수신량: {total_bytes/1024:.0f}KB")
        if not warmup() and ping_ms is not None and ping_ms >= 100:
            event_count += 1
            log(f"[Ping 급등] Ping: {ping_str} (기준: 100ms 초과)")

        with fps_drop_lock:
            is_drop = fps_drop
        interval = 1 if is_drop else 5
        for _ in range(interval):
            if not running:
                break
            time.sleep(1)

def status_monitor():
    global running
    while running:
        for _ in range(60):
            if not running:
                break
            time.sleep(1)
        if not running:
            break
        elapsed = time.time() - test_start
        with fps_window_lock:
            recent = [t for t in fps_window if time.time() - t <= 60]
        fps_1min = len(recent) / 60.0
        log(f"[1분 요약] 1분 평균 FPS: {fps_1min:.1f} / 이벤트 발생: {event_count}건 / 수신: {total_bytes/1024:.0f}KB / 끊김: {disconnect_count}회")
        if elapsed >= TEST_DURATION:
            log("=== 1시간 테스트 완료 — 자동 종료 ===")
            running = False
            break

log(f"=== TCP 스트림 로그 시작 ===")
log(f"서버: {ip}:{port}")
log(f"녹화 저장: {video_path}")

t_stream = threading.Thread(target=stream_with_reconnect, daemon=True)
t_ping   = threading.Thread(target=ping_monitor, daemon=True)
t_status = threading.Thread(target=status_monitor, daemon=True)
t_stream.start()
t_ping.start()
t_status.start()

# 첫 프레임 수신 후 VideoWriter 초기화
try:
    while running and latest_frame is None:
        time.sleep(0.05)
except KeyboardInterrupt:
    log("사용자 강제 종료 (Ctrl+C)")
    running = False

if latest_frame is not None:
    h, w = latest_frame.shape[:2]
    fourcc = cv2.VideoWriter_fourcc(*'XVID')
    with writer_lock:
        writer = cv2.VideoWriter(video_path, fourcc, 15.0, (w, h))
    log(f"녹화 시작: {w}x{h}")

log("종료: q 키")
while running:
    with frame_lock:
        frame = latest_frame

    if frame is not None:
        cv2.imshow("ESP32-S3 TCP Stream", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        log("사용자 종료 (q)")
        running = False
        break

with writer_lock:
    if writer is not None:
        writer.release()

elapsed = time.time() - test_start
avg_fps = frame_count / elapsed if elapsed > 0 else 0
log(f"=== 최종 요약 ===")
log(f"테스트 시간: {elapsed:.0f}초")
log(f"총 프레임: {frame_count} / 깨진: {corrupt_count}")
log(f"평균 FPS: {avg_fps:.2f}")
log(f"끊김 횟수: {disconnect_count}")
log(f"총 수신: {total_bytes/1024:.1f}KB")
log(f"영상: {video_path}")
cv2.destroyAllWindows()
