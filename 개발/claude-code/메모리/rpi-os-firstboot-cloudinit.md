---
name: rpi-os-firstboot-cloudinit
description: Raspberry Pi OS 2026-06-18 이미지부터 첫부팅 자동설정이 custom.toml → cloud-init으로 바뀜
metadata: 
  node_type: memory
  type: reference
  originSessionId: 0e0e8c17-143c-4f49-a6ca-366b791c181b
  modified: 2026-09-30T09:44:30.031Z
---

Raspberry Pi OS **2026-06-18(trixie) 이미지부터 `/boot/firmware/custom.toml`이 무시된다.** 첫부팅 자동설정은 cloud-init(NoCloud)으로 바뀌었다.

- 확인 방법: 이미지 rootfs에 `/usr/lib/raspberrypi-sys-mods/init_config`가 **없으면** custom.toml 방식이 아니다.
- 새 방식: `/etc/cloud/cloud.cfg.d/99_raspberry-pi.cfg` → `datasource_list: [NoCloud, None]`, `seedfrom: file:///boot/firmware`
- 부트 파티션에 두는 파일 3개: **`user-data`(cloud-config), `meta-data`(없으면 시드 인식 안 함), `network-config`(netplan v2)**
- SSH 활성화는 여전히 별개다 — 부트 파티션에 빈 **`ssh`** 파일 (`raspberrypi-sys-mods/sshswitch`가 읽는다)
- 검증: `cloud-init schema --config-file <user-data>` (pi1에 설치돼 있음)

**Why:** 2026-08-15 pi2용 SD카드를 만들며 custom.toml을 먼저 썼는데 이 이미지에선 조용히 무시된다. 부팅해봤으면 원인 모를 실패로 시간을 날렸을 것이다.

**How to apply:** 새 라즈베리파이 카드를 구울 때 이미지 rootfs에서 `init_config` 존재 여부를 먼저 확인하고 방식을 고른다. 참고 스크립트 = `~/env/pi2-image/gen-cloudinit.sh`(2026-09-13 `Downloads` 에서 옮김). 이미지 `.img.xz` 는 2026-09-30 디스크 정리로 지웠다 — 필요하면 `downloads.raspberrypi.com/raspios_arm64/images/raspios_arm64-2026-06-19/` 에서 다시 받고 같은 폴더 `.sha256` 으로 대조.

관련: [[second-pi-sop-pi-2]]
