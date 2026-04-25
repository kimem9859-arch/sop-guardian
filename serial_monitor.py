import serial, time, glob

def find_port():
    ports = sorted(glob.glob('/dev/ttyACM*'))
    return ports[0] if ports else None

while True:
    try:
        port = find_port()
        if not port:
            print('포트 없음. 대기중...')
            time.sleep(1)
            continue
        print(f'포트: {port}')
        s = serial.Serial(port, 115200, timeout=1)
        s.dtr = False  # GPIO0=HIGH (일반 부팅)
        s.rts = True   # EN=LOW (리셋 시작)
        time.sleep(0.1)
        s.rts = False  # EN=HIGH (리셋 해제)
        print('리셋 완료. 출력 대기중...')
        while True:
            line = s.readline()
            if line:
                print(line.decode('utf-8', errors='ignore'), end='', flush=True)
    except serial.SerialException:
        print('재연결 중...')
        time.sleep(0.5)
    except KeyboardInterrupt:
        break
