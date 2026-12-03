# 서브 ESP32 원복 절차 (네트워크 검증용 임시 변경)

> **이 문서는 세션이 끊겨도 혼자 되돌릴 수 있게 남긴 것이다.**
> 작성 = 2026-09-04 · 세션 `11fd399e-0f99-4455-9304-2ef90931aa4f`
> 목적 = ESP32 링크 요동 규명 중 「송신 윈도 가설」을 핫스팟 없이 검증하기 위해
> 서브(오디오) 보드를 잠시 카메라 스트리밍에 쓴 것. **검증이 끝나면 전부 되돌린다.**

---

## 0. 손댄 것 전부 (이 목록이 완전해야 한다)

| # | 대상 | 원래 상태 | 백업 |
|---|---|---|---|
| 1 | 서브 ESP32 플래시 | `mic_speaker_test` V1.5 오디오 브리지 | `subboard_full_20260904_205339.bin` ✅ **검증 통과** |
| 2 | `Rpi5/arduino/camera_stream_tcp/wifi_credentials.h` | SSID 2개 (<핫스팟>, <핫스팟>) | `wifi_credentials.h.bak-<TS>` |
| 3 | `Rpi5/Demo/.camera_ip` | `10.47.16.235` | `camera_ip.bak-<TS>` |
| 4 | `/tmp/camera_ip.backup` | `10.47.16.224` | `camera_ip.backup.bak-<TS>` |
| 5 | 파이 `tc qdisc` (eth0) | `fq_codel` (기본값) | 아래 6-③ |

🔴 **2026-09-22 정정 — 아래 시리얼번호는 틀렸다.** `3C:0F:02:DD:5E:58` 은 **메인(카메라)**
보드다(`Rpi5/CLAUDE.md` 가 맞다). 이 문서를 믿고 판정한 결과 「카메라가 죽었다」는 **틀린
결론**을 냈다(§12.65-(7)). 서브(오디오) 보드는 `3C:0F:02:DD:5E:40`, 예비는
`44:1B:F6:80:3A:DC` 다 — **마지막 바이트만 다르다.**
🔑 **개체는 시리얼번호만으로 확정하지 않는다** — 그 보드의 **시리얼 로그를 읽어** 무엇을
출력하는지로 가른다(카메라 = `=== TCP Streaming Start ===`).

⚠️ **서브 보드 식별**(⚠️ 위 정정을 먼저 읽을 것) — USB 시리얼번호 `3C:0F:02:DD:5E:58`. 포트는 `ttyACM0/1` 이
꽂는 순서로 뒤바뀌므로 **번호를 믿지 말고 시리얼번호로 확인**할 것:
```bash
python3 -c "from serial.tools import list_ports; [print(p.device, p.serial_number) for p in list_ports.comports() if p.vid]"
```

---

## ✅ 백업 검증 완료 (2026-09-04 20:58)

```
subboard_full_20260904_205339.bin   8,388,608 바이트
md5  a5dd592490fb8e98f6f00dd7da92bd29
esptool verify-flash → "Verification successful (digest matched)"
이미지 안에 V1.5 오디오 배너 확인 @0x010155 · 부트로더 매직 0xe9 · 391/2048 섹터 사용
```

## 1. 펌웨어 원복 — 길이 두 개다 (둘 다 확보됨)

### 길 A — 플래시 이미지 되쓰기 (바이트 단위, 우선)

```bash
cd ~/lab/esp32-link
BIN=$(ls -t subboard_full_*.bin | head -1)
esptool --port /dev/ttyACM1 --no-stub write-flash 0 "$BIN"
esptool --port /dev/ttyACM1 --no-stub verify-flash 0 "$BIN"    # ← 반드시 통과 확인
```

🔴 **`--no-stub` 을 빼지 말 것.** 이 파이 + USB-JTAG 조합에서 스텁 플래셔를 쓰면
`Packet content transfer stopped` 로 2%도 못 넘고 죽는다(2026-09-04 두 번 재현).

### 길 B — 소스에서 다시 굽기 (길 A 가 실패하면)

소스는 **커밋 상태**라 그대로 재현된다 — `Rpi5` `05a03ec`
(*fix(audio): 페이로드 흐름 제어 — 64KB 를 한 번에 밀면 끊긴다*).

```bash
cd ~/sop-project/Rpi5
~/bin/arduino-cli compile --fqbn "esp32:esp32:XIAO_ESP32S3:PSRAM=opi" arduino/mic_speaker_test
~/bin/arduino-cli upload -p /dev/ttyACM1 --fqbn "esp32:esp32:XIAO_ESP32S3:PSRAM=opi" arduino/mic_speaker_test
```

⚠️ 길 B 는 **바이트가 같지는 않다**(빌드 시각이 다르다). NVS(저장된 WiFi 자격증명·
부팅/브라운아웃 카운터)는 앱만 덮어쓰므로 **보존된다**.

### 확인 — 아래 배너가 그대로 나와야 끝난 것이다

```
=== 마이크 녹음 → 스피커 재생 + 오디오 다리 (V1.5) ===
[OK] PSRAM 버퍼 240000샘플 (468KB · 최대 10초)
[OK] 마이크(I2S0/PDM) + 스피커(I2S1/STD) 준비됨
```

읽는 법 (⚠️ 이 펌웨어는 **평소에 아무것도 출력하지 않는다** — 리셋해야 배너가 나온다):
```bash
python3 - <<'EOF'
import serial, time
s = serial.Serial('/dev/ttyACM1', 115200, timeout=1)
s.setDTR(False); s.setRTS(True); time.sleep(0.15); s.setRTS(False); time.sleep(0.05); s.setDTR(True)
t = time.time()
while time.time() - t < 15:
    l = s.readline()
    if l: print(l.decode('utf-8', 'replace').rstrip())
s.close()
EOF
```

---

## 2. 파이 쪽 원복

```bash
cd ~/lab/esp32-link
cp "$(ls -t wifi_credentials.h.bak-* | head -1)" ~/sop-project/Rpi5/arduino/camera_stream_tcp/wifi_credentials.h
cp "$(ls -t camera_ip.bak-*        | head -1)" ~/sop-project/Rpi5/Demo/.camera_ip
cp "$(ls -t camera_ip.backup.bak-* | head -1)" /tmp/camera_ip.backup

sudo tc qdisc del dev eth0 root 2>/dev/null   # netem 제거
tc qdisc show dev eth0                        # → 'fq_codel' 이어야 원복 완료
```

`net.core.default_qdisc = fq_codel` 이므로 `del` 하면 자동으로 fq_codel 로 돌아온다.

---

## 3. 최종 점검표

- [ ] `verify-flash` 통과 (길 A) **또는** V1.5 배너 확인 (길 B)
- [ ] `wifi_credentials.h` 가 23줄·SSID 2개
- [ ] `.camera_ip` = `10.47.16.235`
- [ ] `tc qdisc show dev eth0` = `fq_codel`
- [ ] 오디오 세션에 「서브 보드를 잠시 빌려 썼고 원복했다」고 알릴 것

---

## ⚠️ 함정 — 메인 보드 백업은 `--no-stub` 으로 뜬다 (2026-09-23)

- `esptool read-flash` 를 기본(stub) 방식으로 돌리면 메인 보드 `3C:0F:02:DD:5E:58` 에서 **0xF2000 번지에서 매번**
  `A fatal error occurred: Packet content transfer stopped` 로 끊긴다. 속도를 낮춰도 같고, 다른 구간은 정상이다.
  이 번지는 현재 펌웨어 앱 영역(0x10000~) 안이라 **특정 데이터 내용에서 걸리는 것**으로 보인다(원인 미규명).
- **`--no-stub` 은 통과한다** — 느리다(약 250kbit/s, 8MB 에 약 5분).
  ```bash
  esptool --port /dev/ttyACM0 --no-stub read-flash 0 0x800000 mainboard_full_<TS>.bin
  md5sum mainboard_full_<TS>.bin > mainboard_full_<TS>.bin.md5
  esptool --port /dev/ttyACM0 --no-stub verify-flash 0 mainboard_full_<TS>.bin
  ```
- 복원(`write-flash`)과 `verify-flash` 는 기본 방식으로도 통과했다(2026-09-23 두 번).
- 이전 백업 = `mainboard_full_20260923_153411.bin` (md5 `ed995a229c056426209e5841415286bf`) — XGA 탐침 전 상태(VGA).
- 🆕 최신 백업 = `mainboard_full_20261006_104423.bin` (md5 `39dcc561e98c2cf6d5fd24b242f0f163`) — **XGA·노출 9ms 펌웨어 상태 첫 백업**(실콘솔 현장 작업 Task 1 · 2026-10-06 · `--no-stub` 357초).
  - ⚠️ 전체 `verify-flash` 는 **불일치**가 난다 — 파티션별로 대조하면 `nvs`(0x9000 · 20KB)만 다르고 부트로더·파티션표·otadata·app0·app1·spiffs·coredump 는 모두 일치. 읽은 뒤 「Hard resetting」으로 펌웨어가 한 번 부팅하며 nvs(와이파이·RF 설정 저장)를 다시 쓰기 때문이다 → **펌웨어 복원용으로는 유효.** 백업 검증은 파티션별로 하거나, 읽기 직후 리셋 없이(`--after no-reset`) 대조한다.

