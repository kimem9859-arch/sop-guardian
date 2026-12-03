#!/bin/bash
# 합성음을 파이 HDMI 모니터 스피커로 재생한다.
#   사용법: ./play.sh kss_short          (하나만)
#           ./play.sh                    (kss 4개 연속, 사이에 2초)
cd "$(dirname "$0")"
amixer -c 0 sset PCM 100% >/dev/null 2>&1
if [ -n "$1" ]; then
  aplay -D plughw:0,0 "$1.wav"
else
  for k in warn short mid long; do
    echo "▶ kss_$k"
    aplay -q -D plughw:0,0 "kss_$k.wav"
    sleep 2
  done
fi
