#!/usr/bin/env bash
# 시험 화면 장면별 CPU — 사용: run_h.sh old|new 회차
J=/home/pi/lab/ui-perf/카메라없음-20261014; V=$1; N=$2
export DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority
rm -f $J/fifo_$V; mkfifo $J/fifo_$V
python3 $J/ui_harness.py $V < $J/fifo_$V > $J/결과/h_${V}_$N.out 2>&1 &
hp=$!
exec 7>$J/fifo_$V
sleep 8
S() { python3 $J/cpu_sample.py $hp "$1" "$2" >> $J/결과/h_${V}_$N.jsonl; }
S 30 "대기(작업 전)"
echo work >&7; sleep 0.5; S 9 "작업 진행(게이지 10초)"; sleep 2
echo static >&7; S 20 "작업 중 정지 화면"
echo warn >&7; sleep 0.3; S 3 "경고(첫 3초)"; S 10 "경고(3초 뒤)"; echo unwarn >&7; sleep 1
echo block >&7; sleep 0.5; S 30 "차단"
echo menu >&7; sleep 0.5; S 20 "메뉴 열림"
echo quit >&7; exec 7>&-; sleep 2; kill $hp 2>/dev/null; rm -f $J/fifo_$V
