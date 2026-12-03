#!/bin/bash
# 연속 구동 시험 지켜보기 — 30초마다 한 줄(시각 · 온도 · 스로틀 · 남은 메모리MB · 안경 응답ms(없으면 X) · USB 끊김 누적 · 과전류 누적 · 시연 프로세스 메모리MB)
# 실행: nohup bash 조사/연속구동-20261124/지켜보기.sh &   끄기: pkill -f 지켜보기.sh   (읽기만 한다 — 시연에 손대지 않는다)
OUT="$(dirname "$0")/기록_$(date +%m%d_%H%M).csv"
echo "시각,온도,스로틀,남은메모리MB,안경ms,USB끊김,과전류,시연메모리MB" > "$OUT"
while true; do
  t=$(vcgencmd measure_temp | tr -dc '0-9.'); th=$(vcgencmd get_throttled | cut -d= -f2)
  mem=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  g=$(ping -c1 -W1 -I eth0 192.168.1.9 2>/dev/null | sed -n 's/.*time=\([0-9.]*\).*/\1/p'); g=${g:-X}
  ud=$(dmesg 2>/dev/null | grep -c "USB disconnect"); oc=$(dmesg 2>/dev/null | grep -c "over-current")
  pm=$(ps -eo rss,args | awk '/[m]ain.py/{s+=$1} END{print int(s/1024)}')
  echo "$(date +%H:%M:%S),$t,$th,$mem,$g,$ud,$oc,$pm" >> "$OUT"
  sleep 30
done
