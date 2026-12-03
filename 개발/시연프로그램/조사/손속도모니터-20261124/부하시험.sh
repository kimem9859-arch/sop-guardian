#!/bin/bash
# 모니터링이 시연을 느리게 하는지 — 가짜 카메라(녹화 영상 25장/초)로 시연을 돌리며 세 조건을 번갈아 잰다.
#   A 끔 · B 실시간 모니터링(TV 크기 창) · C 끔 + 지난 기록 재생 창(10월 측정 · 그릴 것이 많은 경우)
# 조건마다 워밍업 20초 뒤 45초: 시연 처리 fps(기록의 [FPS]) · 프로세스별 CPU(코어 1개 = 100%) · 온도
cd /home/pi/sop-project/Rpi5/Demo
S=/home/pi/sop-project/Rpi5/조사/손속도모니터-20261124
export DISPLAY=:0 XAUTHORITY=/home/pi/.Xauthority SOP_CAMERA_HOST=127.0.0.1 SOP_VOICE=0 SOP_AUDIENCE_SPEAKER=0 SOP_MONITOR_WINDOW=1
PYTHONPATH=/home/pi/sop-project/Rpi5/Demo python3 test/fake_camera.py recordings/20261006_201449_camera.mp4 --unorient --fps 25 >/dev/null 2>&1 &
CAM=$!; sleep 6; kill -0 $CAM || { echo "가짜 카메라가 뜨지 않았다"; exit 1; }
cpu(){ awk '{print $14+$15}' /proc/$1/stat 2>/dev/null; }
one(){ # $1=이름 $2=SOP_MONITOR 값 $3=재생 창(1/0)
  SOP_MONITOR=$2 bash run_demo.sh >/dev/null 2>&1 < /dev/null &
  sleep 20
  D=$(pgrep -f '^python3 main.py' | head -1); G=$(pgrep -f '^python3 demo_guide.py' | head -1); M=""
  [ "$3" = 1 ] && { python3 monitor_view.py --replay $S/측정1012.jsonl --window >/dev/null 2>&1 & sleep 3; }
  M=$(pgrep -f 'monitor_view.py' | head -1)
  LOG=$(ls -t logs/*_log.txt | head -1); n0=$(grep -c "\[FPS\]" $LOG)
  d0=$(cpu $D); m0=$(cpu ${M:-0}); t0=$(date +%s.%N); idle0=$(awk '/^cpu /{print $5}' /proc/stat); tot0=$(awk '/^cpu /{s=0;for(i=2;i<=9;i++)s+=$i;print s}' /proc/stat)
  sleep 45
  d1=$(cpu $D); m1=$(cpu ${M:-0}); t1=$(date +%s.%N); idle1=$(awk '/^cpu /{print $5}' /proc/stat); tot1=$(awk '/^cpu /{s=0;for(i=2;i<=9;i++)s+=$i;print s}' /proc/stat)
  fps=$(grep "\[FPS\]" $LOG | tail -n +$((n0+1)) | grep -o "FPS\] [0-9.]*" | awk '{print $2}' | tr '\n' ' ')
  python3 - "$1" "$fps" $d0 $d1 ${m0:-0} ${m1:-0} $t0 $t1 $idle0 $idle1 $tot0 $tot1 "$(vcgencmd measure_temp)" "$(vcgencmd get_throttled)" <<'PY'
import sys,statistics as S
n,fps,d0,d1,m0,m1,t0,t1,i0,i1,T0,T1,temp,thr=sys.argv[1:]
f=[float(x) for x in fps.split()]; dt=float(t1)-float(t0)
print(f"{n} | 시연 fps 중앙 {S.median(f) if f else 0:.1f} (최저 {min(f) if f else 0:.1f} · {len(f)}회) | 시연 CPU {(float(d1)-float(d0))/dt:.0f}% | 모니터링 CPU {(float(m1 or 0)-float(m0 or 0))/dt:.0f}% | 파이 전체 여유 {100*(float(i1)-float(i0))/(float(T1)-float(T0)):.0f}% | {temp} {thr}", flush=True)
PY
  for pat in '^python3 main.py' '^python3 demo_guide.py' 'monitor_view.py'; do p=$(pgrep -f "$pat"); [ -n "$p" ] && kill $p; done
  sleep 5
}
for r in 1 2; do one "A 끔      $r" "" 0; one "B 실시간   $r" live 0; one "C 재생창   $r" "" 1; done
kill $CAM
echo 끝
