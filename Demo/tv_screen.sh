#!/bin/sh
# TV 화면 바꾸기 — 시연 프로그램이 모니터링(TV)을 켜고 끌 때 부른다(2026-11-25 현장 · 사용자 「모니터링은 TV 에만 · 콘솔에는 안 나오게」).
#   mirror   = 콘솔(제우스랩)과 같은 화면을 TV 에 복제 — 부팅 기본(/usr/share/dispsetup.sh 를 그대로 부른다)
#   separate = TV 를 콘솔 오른쪽에 따로 둔 두 번째 화면 — 모니터링(monitor_view.py)이 「주 화면이 아닌 화면」에 뜬다
# 제우스랩은 단자가 아니라 모니터 이름(EDID 의 ZEUSLAP)으로 찾는다(dispsetup.sh 와 같은 규칙).
# 터치는 늘 제우스랩에만 맞춘다 — 화면이 넓어지면 터치가 두 화면 전체로 퍼져 손가락 자리가 어긋난다.
# 종료 코드: 0 바꿈 · 3 화면이 둘이 아님(TV 없음) · 2 쓰임새 틀림
MODE="$1"
MAIN=""
SUB=""
for c in /sys/class/drm/card*-HDMI-A-*; do
    [ "$(cat "$c/status" 2>/dev/null)" = connected ] || continue
    out="HDMI-${c##*-}"
    if grep -aq ZEUSLAP "$c/edid" 2>/dev/null; then
        MAIN=$out
    else
        SUB=$out
    fi
done
[ -n "$MAIN" ] && [ -n "$SUB" ] || exit 3
case "$MODE" in
    separate)
        xrandr --output "$MAIN" --mode 1920x1280 --pos 0x0 --primary \
               --output "$SUB" --auto --scale 1x1 --pos 1920x0 || exit 1 ;;
    mirror)
        sh /usr/share/dispsetup.sh || exit 1 ;;
    *)
        echo "쓰임새: tv_screen.sh mirror|separate" >&2; exit 2 ;;
esac
xinput map-to-output "pointer:Silicon Integrated System Co. SiS HID Touch Controller" "$MAIN" 2>/dev/null
exit 0
