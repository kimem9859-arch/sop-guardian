#!/usr/bin/env bash
# 지금 시연 프로그램 · 카메라 없음 · 장면별 CPU(진단용 · 저장소 밖)
cd ~/sop-project/Rpi5/Demo || exit 1
export DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority
J=/home/pi/lab/ui-perf/카메라없음-20261014
SOP_VOICE=0 SOP_CAMERA_HOST=127.0.0.2 python3 main.py > $J/결과/old_main_$1.out 2>&1 &
mp=$!
sleep 25                                   # 기동 · 모델 적재 · 연결 시도 안정
S() { python3 $J/cpu_sample.py $mp "$1" "$2" >> $J/결과/old_$3.jsonl; }
W=$(xdotool search --pid $mp | tail -1)
S 30 "대기(작업 전)" $1
xdotool mousemove 960 640 click 1; sleep 1          # 작업 시작
xdotool windowactivate $W 2>/dev/null; xdotool key 1; sleep 0.5   # B1 → 서브 10초
S 9 "작업 진행(게이지 10초)" $1
sleep 2
S 20 "작업 중 정지 화면" $1
xdotool key 3; sleep 1                              # 오답 → 차단(맥박)
S 30 "차단" $1
xdotool mousemove ${MENU_XY:-1753 58} click 1; sleep 1   # 메뉴 열기(차단 위) · 개선 전 = MENU_XY="1623 90"
S 20 "메뉴 열림" $1
for w in $(xdotool search --pid $mp); do xdotool windowactivate $w key Escape 2>/dev/null; done; sleep 1
for w in $(xdotool search --pid $mp); do xdotool windowactivate $w key Escape 2>/dev/null; done
sleep 3; kill $mp 2>/dev/null; wait $mp 2>/dev/null
