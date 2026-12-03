#!/bin/bash
# 서브 ESP32 + 파이를 검증 이전 상태로 되돌린다. 절차 설명 = RESTORE.md
#
# 🔴 이 스크립트는 「했다」가 아니라 「됐다」까지 확인한다 — 각 항목을 되돌린 뒤
#    실제 상태를 다시 읽어 대조하고, 하나라도 어긋나면 0 이 아닌 코드로 끝난다.

set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RPI5="$HOME/sop-project/Rpi5"
PORT="${1:-/dev/ttyACM1}"
FAIL=0
ok()   { echo "  ✅ $1"; }
bad()  { echo "  ❌ $1"; FAIL=1; }

echo "═══ 1. 파이 쪽 원복 ═══"

sudo tc qdisc del dev eth0 root 2>/dev/null
q=$(tc qdisc show dev eth0 | head -1 | awk '{print $2}')
[ "$q" = "fq_codel" ] && ok "eth0 qdisc = fq_codel" || bad "eth0 qdisc = $q (fq_codel 이어야 함)"

cp "$(ls -t "$HERE"/wifi_credentials.h.bak-* | head -1)" "$RPI5/arduino/wifi_credentials.h"
n=$(grep -cE '^\s*\{\s*"' "$RPI5/arduino/wifi_credentials.h")
[ "$n" = "2" ] && ok "wifi_credentials.h SSID 2개 (iptime 제거됨)" || bad "wifi_credentials.h SSID $n 개"

cp "$(ls -t "$HERE"/camera_ip.bak-* | head -1)" "$RPI5/Demo/.camera_ip"
ip=$(cat "$RPI5/Demo/.camera_ip")
[ "$ip" = "10.47.16.235" ] && ok ".camera_ip = $ip" || bad ".camera_ip = $ip"

cp "$(ls -t "$HERE"/camera_ip.backup.bak-* | head -1)" /tmp/camera_ip.backup
ok "/tmp/camera_ip.backup = $(cat /tmp/camera_ip.backup)"

# jpeg_quality 임시값(35) → 원래값(15)
if grep -q "config.jpeg_quality = 35" "$RPI5/arduino/camera_stream_tcp/camera_stream_tcp.ino"; then
  python3 - "$RPI5" <<'EOF'
import pathlib, sys, re
p = pathlib.Path(sys.argv[1]) / "arduino/camera_stream_tcp/camera_stream_tcp.ino"
s = p.read_text(encoding="utf-8")
s = re.sub(r"  // 🔬 2026-09-04 처방 검증용.*?config\.jpeg_quality = 35;",
           "  config.jpeg_quality = 15;", s, flags=re.S)
p.write_text(s, encoding="utf-8")
EOF
fi
grep -q "config.jpeg_quality = 15;" "$RPI5/arduino/camera_stream_tcp/camera_stream_tcp.ino" \
  && ok "jpeg_quality = 15 (원래값)" || bad "jpeg_quality 원복 실패"

echo
echo "═══ 2. 서브 보드 펌웨어 원복 (전체 이미지 되쓰기) ═══"
BIN=$(ls -t "$HERE"/subboard_full_*.bin | head -1)
echo "  이미지: $(basename "$BIN")"
sn=$(python3 -c "
from serial.tools import list_ports
print(next((p.serial_number for p in list_ports.comports() if p.device=='$PORT'), ''))" 2>/dev/null)
if [ "$sn" != "3C:0F:02:DD:5E:58" ]; then
  bad "$PORT 의 보드가 서브보드가 아니다 (sn=$sn) — 중단"
  exit 1
fi
ok "대상 확인: sn=$sn"

# 🔴 --no-stub 필수 (RESTORE.md 참조)
esptool --port "$PORT" --no-stub write-flash 0 "$BIN" 2>&1 | tr '\r' '\n' | grep -viE "^\s*$|Writing at 0x" | tail -4
esptool --port "$PORT" --no-stub verify-flash 0 "$BIN" 2>&1 | tr '\r' '\n' | grep -qi "digest matched" \
  && ok "verify-flash 통과 (바이트 일치)" || bad "verify-flash 실패 — RESTORE.md 길 B 로 갈 것"

echo
echo "═══ 3. 오디오 펌웨어가 실제로 도는지 ═══"
banner=$(timeout 25 python3 - "$PORT" <<'EOF'
import serial, sys, time
s = serial.Serial(sys.argv[1], 115200, timeout=1)
s.setDTR(False); s.setRTS(True); time.sleep(0.15); s.setRTS(False); time.sleep(0.05); s.setDTR(True)
t = time.time(); out = []
while time.time() - t < 18:
    l = s.readline()
    if l: out.append(l.decode('utf-8', 'replace').rstrip())
s.close(); print("\n".join(out))
EOF
)
echo "$banner" | grep -q "오디오 다리 (V1.5)" && ok "V1.5 오디오 배너 확인" || bad "V1.5 배너 없음"
echo "$banner" | grep -q "마이크(I2S0/PDM) + 스피커" && ok "마이크·스피커 초기화 확인" || bad "오디오 초기화 줄 없음"

echo
if [ "$FAIL" = "0" ]; then echo "🎉 원복 완료 — 검증 항목 전부 통과"; else echo "🔴 원복 미완 — 위 ❌ 항목을 손으로 처리할 것 (RESTORE.md)"; fi
exit "$FAIL"
