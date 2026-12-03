#!/bin/bash
# ESP32 통신 경로 관문 러너 — 계획서 Task 3~6 을 한 번에 돌린다.
#   계획 = ~/sop-project/docs/superpowers/plans/2026-09-06-esp32-통신경로.md
#
# 🔴 **사용자가 손으로 해야 하는 것은 세 번뿐이다.** 나머지는 전부 자동이다.
#      ① 시작 전 — 파이1 랜선을 공유기에, 메인 ESP32 를 USB 에
#      ② G4 전   — ESP32 를 배터리·안경 착용으로 (시연과 같은 조건)
#      ③ G5      — 공유기 전원 껐다 켜기
#    각 지점에서 스크립트가 멈추고 무엇을 하라고 알려 준 뒤 Enter 를 기다린다.
#
# 🔴 관문이 실패하면 **거기서 멈춘다.** 계획서의 중단 규칙 그대로다.
#
# 사용:
#   ./run_gates.sh                 # 처음부터
#   ./run_gates.sh --from 4        # G4 부터 다시 (앞 관문은 통과한 상태여야)
#   ./run_gates.sh --ssid iptime   # 공유기 SSID 지정 (기본 iptime)
#   ./run_gates.sh --pass '비번'   # 공유기가 개방망이 아니면
#
# ⚠️ **이 스크립트는 실HW 에서 한 번도 안 돌아봤다**(2026-09-06 작성, HW 부재).
#    첫 실행에서 스크립트 자체 문제가 날 수 있다 — 그때는 계획서를 손으로 따라간다.

set -uo pipefail

RPI5="$HOME/sop-project/Rpi5"
LAB="$HOME/lab/esp32-link"
FQBN="esp32:esp32:XIAO_ESP32S3:PSRAM=opi"
CLI="$HOME/bin/arduino-cli"
GW="192.168.1.1"
GW_MAC="58:86:94:e5:5e:8a"     # 2026-09-04 에 확인한 공유기 MAC (계획 G1-①)
SSID="iptime"
PSK=""
FROM=1
TS=$(date +%Y%m%d_%H%M%S)
LOG="$LAB/gates_$TS.log"

while [ $# -gt 0 ]; do
  case "$1" in
    --from) FROM="$2"; shift 2 ;;
    --ssid) SSID="$2"; shift 2 ;;
    --pass) PSK="$2";  shift 2 ;;
    *) echo "모르는 인자: $1"; exit 1 ;;
  esac
done

mkdir -p "$LAB"
exec > >(tee -a "$LOG") 2>&1

hr()   { echo "────────────────────────────────────────────────────────"; }
say()  { echo; hr; echo "$*"; hr; }
ok()   { echo "  ✅ $*"; }
bad()  { echo "  🔴 $*"; }
halt() { echo; bad "$*"; echo; echo "  → 여기서 멈춘다. 고친 뒤 './run_gates.sh --from $1' 로 이어서 돌린다."; echo "  → 로그: $LOG"; exit 1; }
pause(){ echo; echo "  ⏸ $*"; read -rp "     다 하셨으면 Enter — " _; }

# 🔴 **반드시 시리얼번호로 고른다.** vid 만 보면 서브 보드를 집을 수 있고,
#    그러면 카메라 펌웨어가 **음성비서 펌웨어를 덮어써 날린다.**
#    포트 번호(ttyACM0/1)는 꽂는 순서로 뒤바뀌므로 믿지 않는다.
MAIN_SN="44:1B:F6:80:3A:DC"     # 메인 ESP32 (안경 프레임)
SUB_SN="3C:0F:02:DD:5E:58"      # 서브 ESP32 (음성비서) — 🔴 절대 굽지 않는다

esp_port() {
  python3 - "$MAIN_SN" "$SUB_SN" <<'PY'
import sys
from serial.tools import list_ports
main_sn, sub_sn = sys.argv[1], sys.argv[2]
esp = [p for p in list_ports.comports() if p.vid == 0x303a]
hit = [p for p in esp if (p.serial_number or "") == main_sn]
if len(hit) == 1:
    print(hit[0].device)
else:
    others = ", ".join(f"{p.device}({p.serial_number})" for p in esp) or "없음"
    print(f"__ERR__ 메인({main_sn})을 하나로 특정 못 함. 붙어 있는 것: {others}",
          file=sys.stderr)
PY
}

say "ESP32 통신 경로 관문 — 시작 $(date '+%Y-%m-%d %H:%M')  · 로그 $LOG"

# ══════════════════════════════════════════════════════ 사전 점검
if [ "$FROM" -le 1 ]; then
say "사전 점검 — 물리 연결"
echo "  이번 실행에 필요한 것:"
echo "    · 파이1 랜선 → 콘솔 안 공유기"
echo "    · 메인 ESP32 → 파이 USB (굽기용)"
echo "    · 공유기 전원 ON"
pause "위 세 가지를 연결해 주세요."

CARRIER=$(cat /sys/class/net/eth0/carrier 2>/dev/null || echo 0)
[ "$CARRIER" = "1" ] && ok "랜선 연결됨" || halt 1 "랜선이 안 꽂혀 있다 (eth0 carrier=0)"
ETH=$(ip -4 -br addr show eth0 | awk '{print $3}')
[ -n "$ETH" ] && ok "eth0 = $ETH" || halt 1 "eth0 에 IP 가 없다 — 공유기 DHCP 확인"

PORT=$(esp_port)
case "$PORT" in ""|*__ERR__*) halt 1 "메인 ESP32 를 특정하지 못했다 — 서브 보드를 굽는 사고를 막기 위해 멈춘다" ;; esac
ok "메인 ESP32 포트 = $PORT (sn $MAIN_SN)"
fi

# ══════════════════════════════════════════════════════ G1
if [ "$FROM" -le 1 ]; then
say "G1 — 공유기 신원·생존"

ping -c3 -W2 "$GW" >/dev/null 2>&1
MAC=$(ip neigh show dev eth0 | awk -v g="$GW" '$1==g{print $3}')
echo "  게이트웨이 $GW 의 MAC = ${MAC:-(없음)}"
if [ "$MAC" = "$GW_MAC" ]; then
  ok "2026-09-04 에 쟀던 그 공유기가 맞다"
elif [ -z "$MAC" ]; then
  halt 1 "게이트웨이에 닿지 않는다 — 랜선·공유기 전원 확인"
else
  bad "MAC 이 다르다 (기대 $GW_MAC)"
  echo "     → 다른 공유기다. 계속해도 되지만 §10.58 의 기준선과 비교할 수 없다."
  pause "그래도 계속하려면 Enter, 아니면 Ctrl+C."
fi

echo "  무선 스캔 (🔴 콘솔 옆에서 해야 의미가 있다):"
SCAN=$(sudo iw dev wlan0 scan 2>/dev/null | awk -v s="$SSID" '
  /^BSS/{b=$2} /freq:/{f=$2} /signal:/{g=$2} $0 ~ ("SSID: " s "$"){print "    " b "  " f "MHz  " g "dBm"}')
if [ -n "$SCAN" ]; then echo "$SCAN"; ok "'$SSID' 무선이 살아 있다"
else
  bad "'$SSID' 가 스캔에 안 잡힌다"
  echo "     ⚠️ 공유기가 콘솔 안이라 전파가 갇힌다. **파이를 콘솔 옆으로** 옮겨 다시 보라."
  echo "     ⚠️ 멀리서 안 잡힌다고 「무선 꺼짐」으로 판정하지 말 것(계획 G1 함정)."
  pause "파이를 콘솔 가까이 두고 Enter (건너뛰려면 그냥 Enter)."
fi
ok "G1 통과"
fi

# ══════════════════════════════════════════════════════ Task 3 + G2
if [ "$FROM" -le 2 ]; then
say "Task 3 — ESP32 접속 우선순위를 '$SSID' 로 · G2 접속 확인"

CRED="$RPI5/arduino/wifi_credentials.h"
cp "$CRED" "$LAB/wifi_credentials.h.bak-$TS" && ok "사본: $LAB/wifi_credentials.h.bak-$TS"

python3 - "$CRED" "$SSID" "$PSK" <<'PY'
import re, sys
path, ssid, psk = sys.argv[1], sys.argv[2], sys.argv[3]
s = open(path, encoding='utf-8').read()
if f'"{ssid}"' in s:
    # 이미 있으면 맨 앞으로 끌어올린다
    s = re.sub(r'\n[ \t]*\{\s*"' + re.escape(ssid) + r'".*?\},[^\n]*', '', s, count=1)
line = f'  {{ "{ssid}", "{psk}" }},  // 🔴 1순위 — 콘솔 공유기(무선 1홉). 폰은 폴백으로 남긴다\n'
s2 = re.sub(r'(static const WifiCred WIFI_CREDS\[\] = \{\n)', r'\1' + line, s, count=1)
assert s2 != s, '패턴 불일치 — 손으로 고칠 것'
open(path, 'w', encoding='utf-8').write(s2)
names = re.findall(r'\{\s*"([^"]+)"', s2)
print("  우선순위:", " → ".join(names))
assert len(names) >= 2, '🔴 폰 폴백이 사라졌다'
PY
[ $? -eq 0 ] || halt 2 "자격증명 편집 실패"
ok "폰 폴백이 남아 있다"

echo "  🔴 --clean 으로 빌드 (심볼릭 링크 헤더는 캐시가 변경을 놓친다)"
"$CLI" compile --clean --fqbn "$FQBN" "$RPI5/arduino/camera_stream_tcp" 2>&1 | tail -2 \
  || halt 2 "컴파일 실패"
ok "컴파일 통과"

PORT=$(esp_port)
case "$PORT" in ""|*__ERR__*) halt 2 "메인 ESP32 를 특정하지 못했다 — 굽지 않고 멈춘다" ;; esac
echo "  🔴 굽는 대상: $PORT (sn $MAIN_SN) — 서브($SUB_SN)는 건드리지 않는다"
"$CLI" upload -p "$PORT" --fqbn "$FQBN" "$RPI5/arduino/camera_stream_tcp" 2>&1 | tail -2 \
  || halt 2 "업로드 실패"
ok "업로드 완료"

echo "  부팅 로그에서 IP 회수:"
"$RPI5/arduino/read_esp32_ip.sh" "$PORT" || halt 2 "IP 회수 실패 — ESP32 가 '$SSID' 에 못 붙었을 수 있다"

echo "  계측 줄(RSSI·채널) 확인:"
timeout 20 python3 - "$PORT" <<'PY'
import serial, sys, time
s = serial.Serial(sys.argv[1], 115200, timeout=1)
t = time.time()
while time.time() - t < 16:
    l = s.readline()
    if l:
        d = l.decode('utf-8', 'replace').rstrip()
        if 'Link:' in d or 'Status:' in d: print("   ", d)
s.close()
PY
ok "G2 통과 — 위 RSSI 를 기록해 둘 것"
fi

# ══════════════════════════════════════════════════════ G3
if [ "$FROM" -le 3 ]; then
say "G3 — 무선(ESP32) ↔ 유선(파이) 도달"
IP=$(cat "$RPI5/Demo/.camera_ip")
echo "  대상 = $IP"
ROUTE=$(ip -4 -o route get "$IP" 2>/dev/null); echo "  경로: $ROUTE"
echo "$ROUTE" | grep -q ' via ' && halt 3 "게이트웨이 밖으로 나가려 한다 — 같은 망이 아니다"
echo "$ROUTE" | grep -q 'dev eth0' && ok "eth0 로 직결" || bad "eth0 가 아니다 — 경로를 확인하라"
ping -c5 -W2 "$IP" | tail -2
ping -c5 -W2 "$IP" >/dev/null 2>&1 \
  && ok "G3 통과" \
  || halt 3 "ESP32 에 안 닿는다 — 공유기의 **단말 격리** 의심. 관리자 비번이 없어 해제 못 한다. 폰 폴백을 유지하라"
fi

# ══════════════════════════════════════════════════════ G4
if [ "$FROM" -le 4 ]; then
say "G4 — 성능 (합격선: 3라운드 **전부** FPS ≥ 15 · ping 평균 < 15ms)"
echo "  🔴 시연과 같은 조건으로 맞춰야 값이 의미가 있다."
pause "ESP32 를 **배터리 전원**으로 바꾸고 **안경을 착용**해 주세요 (안테나는 프레임 밖)."

cd "$RPI5/Demo" || halt 4 "Demo 로 못 들어감"
for i in 1 2 3; do
  echo "  ── $i 회차"
  python3 test/link_probe.py "공유기경유-$i회차" 45 2>&1 | grep -E "FPS |간격 |ping |윈도상한|문맥"
done

echo
echo "  ── 판정"
python3 - <<'PY'
import json
rows = [r for r in json.load(open('test/link_probe.json'))
        if r['label'].startswith('공유기경유-')][-3:]
ok = len(rows) == 3
for r in rows:
    p = r['stream_ping']['avg']
    hit = r['fps'] >= 15 and p < 15
    ok &= hit
    print(f"    {r['label']}: FPS {r['fps']:.2f} · ping {p:.1f}ms "
          f"· 프레임 {r['size_med_kb']:.1f}KB → {'✅' if hit else '🔴'}")
print()
print("    ✅ G4 통과" if ok else "    🔴 G4 미달 — 중단 규칙 발동")
raise SystemExit(0 if ok else 1)
PY
[ $? -eq 0 ] || halt 4 "G4 미달 — AP 갈래를 접고 전송 개선(§10.56-(8))으로 튼다"
fi

# ══════════════════════════════════════════════════════ G5
if [ "$FROM" -le 5 ]; then
say "G5 — 폰 자동 폴백 (🔴 시연장 안전판이다)"
pause "공유기 **전원을 끄고** ESP32 를 **재부팅**해 주세요."
PORT=$(esp_port)
if [ -n "$PORT" ]; then
  echo "  부팅 로그:"
  timeout 70 python3 - "$PORT" <<'PY'
import serial, sys, time
s = serial.Serial(sys.argv[1], 115200, timeout=1)
t = time.time()
while time.time() - t < 60:
    l = s.readline()
    if l:
        d = l.decode('utf-8', 'replace').rstrip()
        if any(k in d for k in ('not in range', ': found', 'WiFi connected', 'Link:')):
            print("   ", d)
s.close()
PY
  echo "  기대: '$SSID : not in range' → 폰 SSID ': found' → 'WiFi connected'"
else
  echo "  ⚠️ ESP32 가 USB 에 없다 — 폰으로 넘어갔는지는 파이에서 ping 으로 확인하라"
fi
pause "확인했으면 공유기 **전원을 다시 켜** 주세요."
ok "G5 확인 (위 로그로 판단)"
fi

# ══════════════════════════════════════════════════════ G6
if [ "$FROM" -le 6 ]; then
say "G6 — 회귀"
cd "$RPI5/Demo" || halt 6 "Demo 로 못 들어감"
FAIL=0
for t in selftest/test_*.py; do
  OUT=$(timeout 120 python3 "$t" 2>&1 | tail -1)
  case "$OUT" in *통과*|*passed*) ;; *) echo "  🔴 $t → $OUT"; FAIL=1 ;; esac
done
[ "$FAIL" = "0" ] && ok "selftest 전부 통과" || halt 6 "selftest 실패 — 위 항목 확인"
echo
echo "  🔴 마지막 하나는 손으로 — GUI 실기동은 화면이 필요하다:"
echo "       cd $RPI5/Demo && ./run_demo.sh"
echo "     import 검사로 못 잡는 런타임 오류가 있다(CLAUDE.md §5)."
fi

# ══════════════════════════════════════════════════════ 요약
say "요약"
echo "  로그      : $LOG"
echo "  자격증명 사본: $LAB/wifi_credentials.h.bak-$TS"
echo "  측정 기록  : $RPI5/Demo/test/link_probe.json"
echo
echo "  ▶ 다음 — 결과를 §10.58 에 이어 붙이고 [CURRENT] 표를 고친다 (계획 Task 6)."
echo "    🔴 조건 병기: 메인 보드 · 배터리 · 안경 착용 · 공유기 SSID/채널/RSSI"
