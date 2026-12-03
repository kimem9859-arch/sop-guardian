# 프로젝트 진행 타임라인

> Raspberry Pi5 + Hailo AI 가속기 기반 안전 콘솔 시스템
> 작성일: 2026-05-13

---

## 📋 프로젝트 개요

| 항목 | 내용 |
|------|------|
| 플랫폼 | Raspberry Pi 5 8GB |
| AI 가속기 | Hailo-8 (HEF 모델) |
| 카메라 | ESP32-S3 (OV3660) TCP 스트림 |
| UI | PyQt5 안전 콘솔 |
| 언어 | Python, C++ (Arduino) |

---

## 🗓️ 타임라인

### 2026-03-28 — 개발 환경 구축

- Arduino CLI 설치 및 Raspberry Pi 개발 환경 세팅

---

### 2026-03-30 ~ 03-31 — YOLO PT 모델 수령 및 초기 테스트

- `best.pt` 다운로드 → 팀에서 훈련한 YOLO 커스텀 모델 수령
- `Project_Demo_Version/` → 팀원 작성 데모 코드 참고
- Python 가상환경(`venv`) 구성
- `yolo_camera.py` 작성, PT 모델로 카메라 검출 테스트 시작
- 테스트 영상 3개 녹화

---

### 2026-04-06 — Hailo 가속기 도입 및 모델 변환

- `best.pt` → `best.onnx` 변환 완료
- `best.onnx` → `best.hef` 변환 완료 (Hailo 전용 포맷)
- `hailo-rpi5-examples` 클론 및 가상환경 설치
- GStreamer 파이프라인 성능 측정(`gstshark`) 실행

---

### 2026-04-07 ~ 04-08 — Hailo HEF 모델 집중 테스트

- `labels.json` 적용 → 커스텀 클래스 라벨 연동
- `best.hef` 모델로 하루 종일 검출 테스트
  - 테스트 영상 17개 녹화
  - 검출 데이터 CSV 19개 생성
- `detection.py` 커스텀 수정 → `YOLOv8s_8l.hef` 비교 테스트

---

### 2026-04-09 — YOLOv8s 모델 성능 비교

- `hailo_test.py` 작성
- `best.hef` vs `YOLOv8s_8l.hef` 성능 비교 테스트
- 테스트 영상 1개 + CSV 1개 생성

---

### 2026-04-15 — Arduino ESP32 연동 시작

- `hello_test.ino` → Arduino CLI 동작 확인 (첫 업로드)
- `wifi_test.ino` → ESP32 WiFi 연결 테스트

---

### 2026-04-17 — ESP32 카메라 스트림 개발 (UDP 방식)

- `camera_stream.ino` + `view_stream.py` 작성
- 공유기 / 핫스팟 환경별 지연시간 측정
- 28fps 목표 달성 여부 분석

---

### 2026-04-22 — TCP 방식으로 전환

- UDP 불안정 문제 확인 → TCP 방식으로 재구현
- `camera_stream_tcp.ino` + `yolo_hailo_tcp.py` 작성
- `serial_monitor.py` 작성 (Arduino 시리얼 디버깅)
- TCP 스트림 안정성 테스트, 영상 다수 녹화

---

### 2026-04-24 — Gemma3 LLM 사이드 테스트

- `Gemma3_fast/` → Gemma3 응답속도 및 성능 분석
- 프로젝트 통합 가능성 검토

---

### 2026-04-25 ~ 04-26 — 안정화 및 Git / Claude Code 도입

- TCP 스트림 최종 안정화 테스트
- Git 저장소 초기화 및 첫 커밋
- `CLAUDE.md` 작성 → Claude Code 도입

---

### 2026-04-28 — Demo 구조 분리 및 WiFiManager 도입

- `Demo/` 폴더 생성, 프로젝트 구조 분리
- `safety_console.py` → PyQt5 안전 콘솔 UI 작성
- WiFiManager 라이브러리 설치 (`Arduino/libraries/WiFiManager`)
- `wifi_dialog.py`, `provision_wifi.py` → UI 내 WiFi 설정 기능 추가
- Git 커밋: `파일 구조 분리 (Demo/ 폴더)`

---

### 2026-04-29 ~ 04-30 — 카메라 스레드 분리 및 설정 모듈화

- `camera_thread.py` → 카메라를 별도 스레드로 분리
- `config.py` → 설정값 중앙 관리 모듈 작성
- 안전 콘솔 집중 테스트 (영상 8개 녹화, 최대 2.7GB)

---

### 2026-05-02 — ESP32 펌웨어 업데이트

- `camera_stream_tcp.ino` 수정 및 재업로드

---

### 2026-05-13 — TCP + Hailo YOLO 파이프라인 통합 (현재)

- `yolo_hailo_tcp.py` 최종 수정
- TCP 네트워크 성능 테스트 CSV 9개 생성
- SD카드 스토리지 정리 및 파일 구조 재정비

---

## 🗂️ 핵심 파일 구조

```
claude-project/
├── Demo/                    # 메인 프로젝트
│   ├── main.py              # 진입점
│   ├── safety_console.py    # PyQt5 안전 콘솔 UI
│   ├── camera_thread.py     # 카메라 스레드
│   ├── config.py            # 설정 관리
│   ├── wifi_dialog.py       # WiFi 설정 UI
│   └── provision_wifi.py    # WiFi 프로비저닝
├── camera_stream_tcp/
│   ├── camera_stream_tcp.ino  # ESP32 펌웨어
│   └── yolo_hailo_tcp.py      # TCP + Hailo YOLO
└── venv/                    # Python 가상환경
```

---

## 🔄 기술 전환 흐름

```
PT 모델 테스트
      ↓
HEF 변환 (Hailo 가속)
      ↓
ESP32 카메라 연동 (UDP)
      ↓
TCP 방식으로 전환
      ↓
PyQt5 안전콘솔 UI 구축
      ↓
WiFi 자동설정 기능 추가
      ↓
전체 파이프라인 통합 (현재)
```
