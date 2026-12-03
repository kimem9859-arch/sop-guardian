import hashlib, json, subprocess, sys, tempfile, unittest
from pathlib import Path
여기 = Path(__file__).parent
sys.path.insert(0, str(여기))
from 비밀 import 값정리, 이력값, 개인목록, 검사, 걷기, 바꿈파일

가짜 = "sk-" + "ant-" + "x" * 24          # 실행할 때 이어 붙인다(커밋 검사에 안 걸리게)
가짜와이파이 = "pw" + "-9" * 5


class 비밀시험(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.t = Path(self.d.name)
        self.뿌리 = self.t / "공간"; self.뿌리.mkdir()
        self.값 = {"가짜 키": 가짜, "가짜 와이파이": 가짜와이파이}
        self.값파일 = self.t / "값.json"; self.값파일.write_text(json.dumps(self.값))

    def tearDown(self):
        self.d.cleanup()

    def cli(self, *인자):
        return subprocess.run([sys.executable, str(여기 / "비밀.py"), *인자, "--값", str(self.값파일)], capture_output=True, text=True)

    def test_값은_출력하지_않음(self):
        (self.뿌리 / "a.txt").write_text(f"key={가짜}\npass={가짜와이파이}\n")
        for 인자 in (["검사", str(self.뿌리)], ["걷기", str(self.뿌리), "-o", str(self.t / "기록.jsonl")],
                     ["바꿈파일", "-o", str(self.t / "바꿈.txt")]):
            r = self.cli(*인자)
            for v in self.값.values():
                self.assertNotIn(v, r.stdout + r.stderr, 인자[0])

    def test_걷기_후_검사_0(self):
        (self.뿌리 / "a.md").write_text(f"키 {가짜}\n")
        (self.뿌리 / "b.py").write_text("메일 <이메일> 전화 <전화번호>\n")
        (self.뿌리 / "c.txt").write_text(f"집 <집 와이파이> 비번 {가짜와이파이}\n")
        기록 = 걷기(self.뿌리, self.값, 개인목록())
        self.assertEqual(검사([self.뿌리], self.값, 개인목록()), [])
        self.assertIn("<이메일>", (self.뿌리 / "b.py").read_text())
        self.assertIn("<집 와이파이>", (self.뿌리 / "c.txt").read_text())
        a = [r for r in 기록 if r["경로"] == "a.md"][0]
        self.assertEqual(a["새md5"], hashlib.md5((self.뿌리 / "a.md").read_bytes()).hexdigest())

    def test_바이너리_걸림은_따로(self):
        (self.뿌리 / "fw.bin").write_bytes(b"\x00\x01" + 가짜.encode() + b"\x00")
        걸림 = 검사([self.뿌리], self.값, 개인목록())
        self.assertEqual([(x["위치"], x["바이너리"]) for x in 걸림], [("fw.bin", True)])
        r = self.cli("걷기", str(self.뿌리), "-o", str(self.t / "기록.jsonl"))
        self.assertEqual(r.returncode, 1)
        self.assertIn(가짜.encode(), (self.뿌리 / "fw.bin").read_bytes())

    def test_허용_넘으면_멈춤(self):
        (self.뿌리 / "a.txt").write_text((가짜 + "\n") * 51)
        r = self.cli("걷기", str(self.뿌리), "-o", str(self.t / "기록.jsonl"))
        self.assertEqual(r.returncode, 1)
        self.assertIn(가짜, (self.뿌리 / "a.txt").read_text())

    def test_짧은_값은_버림(self):
        self.assertEqual(값정리({"a": "12345", "b": "123456", "c": ""}), {"b": "123456"})

    def test_이름은_둠(self):
        문장 = "김응민 · ○○대학교 · Kim Eung Min · noreply@anthropic.com · 240455489+kimem9859-arch@users.noreply.github.com · git@github.com:x/y\n"
        (self.뿌리 / "a.md").write_text(문장)
        걷기(self.뿌리, self.값, 개인목록())
        self.assertEqual((self.뿌리 / "a.md").read_text(), 문장)

    def test_이력값_추출(self):
        패치 = ('+const char* ssid = "<핫스팟>";\n+const char* password = "' + 가짜와이파이 + '";\n'
                '+// WIFI_CREDS 1순위\n+  { "MySSID_1", "' + 가짜와이파이 + 'x" },\n'
                '+  WiFi.begin("어떤망", "' + 가짜와이파이 + 'y");\n+  d = {"title": "버튼"}\n')
        self.assertEqual(sorted(이력값(패치)), sorted([가짜와이파이, 가짜와이파이 + "x", 가짜와이파이 + "y"]))

    def test_git_이력_검사(self):
        g = self.t / "저장소"; g.mkdir()
        def git(*a): subprocess.run(["git", "-C", str(g), *a], check=True, capture_output=True)
        git("init", "-q"); git("config", "user.email", "t@invalid"); git("config", "user.name", "t")
        git("config", "core.hooksPath", "/dev/null")
        (g / "a.txt").write_text(가짜); git("add", "a.txt"); git("commit", "-qm", "1")
        (g / "a.txt").write_text("없음"); git("add", "a.txt"); git("commit", "-qm", "2")
        걸림 = 검사([], self.값, 개인목록(), git=g)
        self.assertEqual(sum(x["건수"] for x in 걸림 if x["이름표"] == "가짜 키"), 1)

    def test_제외(self):
        (self.t / "공간" / "숨김").mkdir(); (self.t / "공간" / "숨김" / "a.txt").write_text(가짜)
        self.assertEqual(검사([self.뿌리], self.값, 개인목록(), 제외=[str(self.뿌리 / "숨김")]), [])

    def test_바꿈파일_형식(self):
        글 = 바꿈파일(self.값, 개인목록())
        줄들 = [l for l in 글.splitlines() if l]
        self.assertTrue(all("==>" in l for l in 줄들))
        self.assertIn(가짜 + "==>***", 줄들)
        self.assertTrue(any(l.startswith("regex:") and l.endswith("==><이메일>") for l in 줄들))


    def test_긴_글자열에서도_빠르다(self):
        import time
        from 비밀 import _큰식, _셈, 개인목록
        식, 뜻 = _큰식({}, 개인목록())
        데이터 = b"a1." * 300000 + b" who" + b"@" + b"corp.co.kr " + b"0.5," * 200000
        t0 = time.time(); 건수 = _셈(식, 뜻, 데이터)
        self.assertLess(time.time() - t0, 3.0); self.assertEqual(건수.get("이메일"), 1)


    def test_빠른_거름이_값을_놓치지_않음(self):
        from 비밀 import _큰식, _셈, _후보, 개인목록
        값 = {"가짜 (괄호)": "p(a)ss\\w.rd+1", "가짜2": "abc" + "def" + "123"}
        식, 뜻 = _큰식(값, 개인목록())
        for v in 값.values():
            self.assertTrue(_후보(식, b"x " + v.encode() + b" y")); self.assertEqual(sum(_셈(식, 뜻, b"x " + v.encode()).values()), 1)
        self.assertTrue(_후보(식, b"tok " + b"sk-" + b"ant-" + b"a" * 30))
        self.assertTrue(_후보(식, b"tel <전화번호>"))
        self.assertFalse(_후보(식, b"0.5,0.25,1024\n" * 1000))


    def test_통로_파일은_건너뜀(self):
        import os, tempfile
        from 비밀 import _파일들
        with tempfile.TemporaryDirectory() as d:
            os.mkfifo(os.path.join(d, "pipe")); open(os.path.join(d, "a.txt"), "w").write("x")
            self.assertEqual([p.name for p in _파일들(Path(d), [])], ["a.txt"])


if __name__ == "__main__":
    unittest.main()
