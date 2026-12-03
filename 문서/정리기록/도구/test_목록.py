import hashlib, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
여기 = Path(__file__).parent
sys.path.insert(0, str(여기))
from 목록 import 목록


class 목록시험(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.tmp = Path(self.d.name)

    def tearDown(self):
        self.d.cleanup()

    def test_이상한_이름(self):
        이름, 내용 = "[LG A_C] 한 글\n줄.txt", b"abc"
        (self.tmp / 이름).write_bytes(내용)
        항목 = list(목록(self.tmp))
        self.assertEqual(항목[0]["경로"], 이름)
        self.assertEqual(항목[0]["md5"], hashlib.md5(내용).hexdigest())
        self.assertEqual(항목[0]["크기"], 3)

    def test_링크는_링크로(self):
        (self.tmp / "a").mkdir(); os.symlink("../w.h", self.tmp / "a" / "w.h")
        e = [x for x in 목록(self.tmp) if x["경로"] == "a/w.h"][0]
        self.assertEqual((e["종류"], e["링크"]), ("l", "../w.h"))
        self.assertEqual(e["md5"], hashlib.md5(b"../w.h").hexdigest())

    def test_디렉터리_링크도_따라가지_않음(self):
        (self.tmp / "real").mkdir(); (self.tmp / "real" / "x").write_text("1")
        os.symlink("real", self.tmp / "ln")
        self.assertEqual({x["경로"] for x in 목록(self.tmp)}, {"real/x", "ln"})

    def test_숨김파일_포함(self):
        (self.tmp / ".env.example").write_text("x")
        self.assertIn(".env.example", {x["경로"] for x in 목록(self.tmp)})

    def test_CLI_제외와_기기(self):
        (self.tmp / ".git").mkdir(); (self.tmp / ".git" / "HEAD").write_text("x")
        (self.tmp / "a.txt").write_text("y")
        out = subprocess.run([sys.executable, str(여기 / "목록.py"), str(self.tmp), "--기기", "파이1", "--제외", ".git"],
                             capture_output=True, text=True, check=True).stdout
        줄 = [json.loads(l) for l in out.splitlines()]
        self.assertEqual([(x["경로"], x["기기"], x["뿌리"]) for x in 줄], [("a.txt", "파이1", str(self.tmp))])

    def test_CLI_경로들만(self):
        (self.tmp / "a.txt").write_text("y"); (self.tmp / "b.txt").write_text("z")
        out = subprocess.run([sys.executable, str(여기 / "목록.py"), str(self.tmp), "--기기", "파이2", "--경로들", "-"],
                             input="a.txt\0없는.txt\0", capture_output=True, text=True, check=True).stdout
        줄 = {x["경로"]: x["종류"] for x in map(json.loads, out.splitlines())}
        self.assertEqual(줄, {"a.txt": "f", "없는.txt": "없음"})


if __name__ == "__main__":
    unittest.main()
