"""모니터링 자료 내보내기 검증 — 🔴 꺼져 있으면 아무 일도 없고, 켜도 시연을 막지 않는지를 본다.
실행: python3 Demo/selftest/test_monitor_feed.py   (설계 = 상위 specs/2026-11-24-손속도-모니터링-design.md)"""
import json, os, socket, sys, tempfile, time
_DEMO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _DEMO)
import monitor_feed, measure_log
_fails = []
def check(c, m):
    print(("  ✅ " if c else "  ❌ ") + m)
    if not c: _fails.append(m)

def main():
    print("[1] 꺼져 있을 때")
    with tempfile.TemporaryDirectory() as d:
        f = monitor_feed.MonitorFeed(out_dir=d, port=47999)
        f.frame(1.0, (10, 20), "B1", 2); f.boxes([("B1", 0.9, 1, 2, 3, 4)]); f.event("press", button="B1")
        check(os.listdir(d) == [] and f.path is None, "파일 · 소켓을 만들지 않는다")
        tee = monitor_feed.TeeLog(measure_log.NullLog(), f)
        tee.event("state", t=1.0, new="READY"); tee.row("fsm", [1]); tee.close()
        check(tee.enabled is False and tee.dropped == 0, "측정 기록기의 속성 · 호출이 그대로 넘어간다")

        print("[2] 켰을 때 — 파일 · UDP")
        rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rx.bind(("127.0.0.1", 47999)); rx.settimeout(1.0)
        check(f.start(scale=1.6, slow=375.0, dwell=0.3, state="READY", expected="B1"), "start")
        f.frame(2.0, (10.04, 20.0), "B1", 2); f.frame(2.1, None); tee.event("press", t=2.2, button="B2", expected="B1")
        f.boxes([("B1", 0.9, 1.2, 2, 3, 4)], t=10.0); f.boxes([("B1", 0.9, 1, 2, 3, 4)], t=10.1)
        f.event("bad", obj=object())
        got = []
        try:
            while len(got) < 8: got.append(json.loads(rx.recvfrom(65535)[0]))
        except socket.timeout:
            pass
        f.stop()
        lines = [json.loads(x) for x in open(f.path, encoding="utf-8")]
        check([x["k"] for x in lines] == ["hdr", "e", "f", "f", "e", "b", "b", "e"], f"파일 줄 순서 {[x['k'] for x in lines]}")
        check(got == lines, "UDP 로 온 것 = 파일에 쓴 것")
        check(lines[0]["scale"] == 1.6 and lines[1]["d"]["new"] == "READY" and lines[1]["d"]["expected"] == "B1", "머리줄 · 시작 상태")
        check(lines[2] == {"k": "f", "t": 2.0, "x": 10.0, "y": 20.0, "roi": "B1", "lv": 2} and "x" not in lines[3], "프레임 — 손끝 없으면 x · y 없음")
        check(lines[4]["kind"] == "press" and lines[4]["t"] == 2.2 and lines[5]["b"] == {"B1": [1, 2, 3, 4]} and lines[6]["t"] == 10.1, "사건 · 상자(매 장면)")
        check(f.dropped == 0, "JSON 으로 못 쓰는 값도 글자로 넘긴다")
        f.frame(3.0, (1, 1)); check(len(open(f.path).read().splitlines()) == 8, "끈 뒤에는 쓰지 않는다")

        print("[3] 받는 쪽이 없어도 · 폴더를 못 만들어도 예외 없음")
        rx.close()
        g = monitor_feed.MonitorFeed(out_dir=d, port=47998); g.start(); t0 = time.time()
        for i in range(2000): g.frame(i * 0.04, (i, i))
        check(time.time() - t0 < 1.0, f"2000장 보내기 {1000 * (time.time() - t0):.0f}ms")
        g.stop()
        h = monitor_feed.MonitorFeed(out_dir="/proc/nope/x")
        check(h.start() is False and h.on is False, "기록 폴더를 못 만들면 꺼진 채로")
        h.frame(1.0, (1, 1)); h.event("x")
        check(monitor_feed.latest_record(d) is not None and monitor_feed.latest_record("/nonexistent") is None, "가장 최근 기록 찾기")
    print()
    if _fails:
        print(f"❌ 실패 {len(_fails)}건"); [print("   -", m) for m in _fails]; sys.exit(1)
    print("✅ 전부 통과")

if __name__ == "__main__":
    main()
