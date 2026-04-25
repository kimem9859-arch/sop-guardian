import cv2
import numpy as np
import time
import os
from datetime import datetime
from hailo_platform import HEF, VDevice, InferVStreams, ConfigureParams, InputVStreamParams, OutputVStreamParams, HailoStreamInterface

MODEL_PATH = '/usr/share/hailo-models/yolov8s_h8l.hef'
CONF_THRESHOLD = 0.4
INPUT_SIZE = 640
VIDEO_DIR = '/home/pi/Videos/YOLOv8s_8l.hef_test_videos'
LOG_DIR   = '/home/pi/Documents/YOLOv8s_8l.hef_test_Log'

COCO_CLASSES = [
    'person','bicycle','car','motorcycle','airplane','bus','train','truck','boat',
    'traffic light','fire hydrant','stop sign','parking meter','bench','bird','cat',
    'dog','horse','sheep','cow','elephant','bear','zebra','giraffe','backpack',
    'umbrella','handbag','tie','suitcase','frisbee','skis','snowboard','sports ball',
    'kite','baseball bat','baseball glove','skateboard','surfboard','tennis racket',
    'bottle','wine glass','cup','fork','knife','spoon','bowl','banana','apple',
    'sandwich','orange','broccoli','carrot','hot dog','pizza','donut','cake','chair',
    'couch','potted plant','bed','dining table','toilet','tv','laptop','mouse',
    'remote','keyboard','cell phone','microwave','oven','toaster','sink','refrigerator',
    'book','clock','vase','scissors','teddy bear','hair drier','toothbrush'
]

def preprocess(frame):
    img = cv2.resize(frame, (INPUT_SIZE, INPUT_SIZE))
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    return img.astype(np.uint8)

def postprocess(output, orig_h, orig_w):
    detections = []
    raw = list(output.values())[0][0]
    for cls_id, dets in enumerate(raw):
        dets = np.array(dets)
        if dets.ndim != 2 or dets.shape[0] == 0:
            continue
        for det in dets:
            ymin, xmin, ymax, xmax, score = det
            if score < CONF_THRESHOLD:
                continue
            x1, y1 = int(xmin * orig_w), int(ymin * orig_h)
            x2, y2 = int(xmax * orig_w), int(ymax * orig_h)
            detections.append((cls_id, score, x1, y1, x2, y2))
    return detections

def draw(frame, detections, fps, recording):
    for cls_id, score, x1, y1, x2, y2 in detections:
        label = f"{COCO_CLASSES[cls_id]} {score:.2f}"
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(frame, label, (x1, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
    cv2.putText(frame, f"Objects: {len(detections)}", (10, 62),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 200, 255), 2)
    # 녹화 중 표시
    if recording:
        cv2.circle(frame, (620, 20), 10, (0, 0, 255), -1)
        cv2.putText(frame, "REC", (590, 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    return frame

# 저장 경로 설정
os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
video_path = os.path.join(VIDEO_DIR, f'{timestamp}.avi')
log_path   = os.path.join(LOG_DIR,   f'{timestamp}.csv')

hef = HEF(MODEL_PATH)

with VDevice() as target:
    configure_params = ConfigureParams.create_from_hef(hef, interface=HailoStreamInterface.PCIe)
    ngs = target.configure(hef, configure_params)
    ng = ngs[0]
    ng_params = ng.create_params()

    in_params  = InputVStreamParams.make(ng)
    out_params = OutputVStreamParams.make(ng)
    in_name    = ng.get_input_vstream_infos()[0].name

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)

    fourcc = cv2.VideoWriter_fourcc(*'XVID')
    writer = cv2.VideoWriter(video_path, fourcc, 30.0, (640, 480))

    log_file = open(log_path, 'w')
    log_file.write('시각,프레임,FPS,객체명,신뢰도,x1,y1,x2,y2\n')

    print(f"Hailo YOLOv8s 시작 - 'q' 종료")
    print(f"영상: {video_path}")
    print(f"로그: {log_path}")

    fps = 0.0
    prev_time = time.perf_counter()
    frame_count = 0

    with InferVStreams(ng, in_params, out_params) as pipeline:
        with ng.activate(ng_params):
            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                orig_h, orig_w = frame.shape[:2]
                inp = preprocess(frame)
                output = pipeline.infer({in_name: inp[np.newaxis]})

                cur_time = time.perf_counter()
                fps = 1.0 / (cur_time - prev_time)
                prev_time = cur_time

                detections = postprocess(output, orig_h, orig_w)
                frame = draw(frame, detections, fps, recording=True)

                # 녹화
                writer.write(frame)

                # 로그 기록 (탐지된 객체만)
                now = datetime.now().strftime('%H:%M:%S.%f')[:-3]
                if detections:
                    for cls_id, score, x1, y1, x2, y2 in detections:
                        log_file.write(
                            f'{now},{frame_count},{fps:.1f},'
                            f'{COCO_CLASSES[cls_id]},{score:.3f},{x1},{y1},{x2},{y2}\n'
                        )
                else:
                    log_file.write(f'{now},{frame_count},{fps:.1f},,,,,\n')

                frame_count += 1
                cv2.imshow('Hailo YOLOv8s Detection', frame)

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    cap.release()
    writer.release()
    log_file.close()
    cv2.destroyAllWindows()

    print(f"\n종료 — 총 {frame_count}프레임")
    print(f"영상: {video_path}")
    print(f"로그: {log_path}")
