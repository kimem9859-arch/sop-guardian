#!/bin/bash
# RTT 를 「만들어가며」 재는 통제 실험 — FPS 가 왕복지연에 매여 있나?
#
# 왜 이렇게 재나:
#   요동치는 핫스팟으로는 조건을 고정할 수 없어 두 달째 결론이 안 났다.
#   좋은 링크(iptime, 무선 1홉)에서 **파이가 보내는 ACK 를 일부러 늦춰** ESP32 가
#   겪는 RTT 를 원하는 값으로 만든다. 링크 품질은 그대로 두고 지연만 바꾸는 것이다.
#
# 무엇을 가르나:
#   가설 = ESP32 의 lwIP 송신 윈도 5744B 가 상한을 만든다 → 처리량 ≈ 5744B ÷ RTT
#     ✅ 맞으면: 지연을 2배로 하면 처리량이 절반. 각 점이 5744/RTT 선에 붙는다.
#     ❌ 틀리면: 지연을 늘려도 처리량이 별로 안 준다(대역폭·카메라가 상한).
#
# 🔴 이 실험은 「왜 핫스팟에서 RTT 가 오르나」에는 답하지 않는다. 그건 별개 갈래다.
#
# 사용: ./rtt_sweep.sh [라운드초]        (기본 45초 · 5점이면 약 7분)

set -uo pipefail
SECS="${1:-45}"
DEMO="$HOME/sop-project/Rpi5/Demo"
HOST=$(cat "$DEMO/.camera_ip" 2>/dev/null)
DELAYS=(0 12 25 50 100)

[ -n "$HOST" ] || { echo "❌ .camera_ip 가 비어 있다"; exit 1; }
IFACE=$(ip -o route get "$HOST" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="dev") print $(i+1)}')
[ -n "$IFACE" ] || { echo "❌ $HOST 로 가는 인터페이스를 못 찾았다"; exit 1; }

# 🔴 어떻게 끝나든 netem 을 반드시 걷는다 — 남으면 파이 통신이 계속 느려진다.
cleanup() { sudo tc qdisc del dev "$IFACE" root 2>/dev/null; echo; echo "🧹 netem 제거: $(tc qdisc show dev "$IFACE" | head -1)"; }
trap cleanup EXIT INT TERM

echo "대상 $HOST · 인터페이스 $IFACE · 라운드 ${SECS}초"
timeout 5 ping -c2 -W2 "$HOST" >/dev/null 2>&1 || { echo "❌ $HOST 에 닿지 않는다 — 먼저 연결을 확인하라"; exit 1; }
echo

for d in "${DELAYS[@]}"; do
  if [ "$d" -eq 0 ]; then
    sudo tc qdisc del dev "$IFACE" root 2>/dev/null
  else
    sudo tc qdisc replace dev "$IFACE" root netem delay "${d}ms" || { echo "❌ netem 적용 실패"; exit 1; }
  fi
  echo "═══ 주입 지연 ${d}ms ═══"
  ( cd "$DEMO" && python3 test/link_probe.py "netem+${d}ms" "$SECS" )
  echo
done

echo "═══ 마무리 대조 (지연 제거 후 원래대로 돌아오는지) ═══"
sudo tc qdisc del dev "$IFACE" root 2>/dev/null
( cd "$DEMO" && python3 test/link_probe.py "netem+0ms-후" "$SECS" )

echo
echo "집계:"
( cd "$DEMO" && python3 test/link_probe.py --summary )
echo
echo "🔑 읽는 법 — 각 라운드의 「상한의 %」가 60~120% 에 몰려 있으면 윈도 가설 ✅"
echo "   지연을 키워도 처리량이 안 줄면 윈도 가설 ❌ (병목은 다른 곳)"
