import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
여기 = Path(__file__).parent


def 줄(원본기준, 상대, 갈곳="깃허브", 새자리="개발", 기기="파이1"):
    return {"기기": 기기, "뿌리": str(원본기준), "경로": 상대, "원본기준": str(원본기준), "상대": 상대, "갈곳": 갈곳,
            "새자리": 새자리, "새경로": f"{새자리}/{상대}", "종류": "f", "md5": "x", "링크": "", "크기": 1, "이유": "t"}


class 옮기기시험(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); t = Path(self.d.name)
        self.src, self.dst, self.표 = t / "src", t / "dst", t / "대응표.jsonl"
        self.src.mkdir()
        self.이름들 = ["[LG A_C] 한 글.txt", "줄\n바꿈.txt", "w.h"]
        (self.src / self.이름들[0]).write_text("a"); (self.src / self.이름들[1]).write_text("b")
        os.symlink("../w.h", self.src / "w.h")
        self.쓰기([줄(self.src, n) for n in self.이름들])

    def tearDown(self):
        self.d.cleanup()

    def 쓰기(self, 줄들):
        self.표.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in 줄들))

    def 돌림(self, *인자):
        return subprocess.run([sys.executable, str(여기 / "옮기기.py"), str(self.표), "--대상", str(self.dst), *인자],
                              capture_output=True, text=True, check=True).stdout

    def test_마른실행은_바꾸지_않음(self):
        out = self.돌림("--갈곳", "깃허브")
        self.assertIn("rsync", out)
        self.assertFalse(self.dst.exists() and any(self.dst.rglob("*")))

    def test_다시_실행해도_같음(self):
        self.돌림("--갈곳", "깃허브", "--실행")
        self.assertEqual((self.dst / "개발" / self.이름들[1]).read_text(), "b")
        self.assertEqual(os.readlink(self.dst / "개발" / "w.h"), "../w.h")
        두번째 = self.돌림("--갈곳", "깃허브", "--실행")
        self.assertEqual([l for l in 두번째.splitlines() if l.startswith("  ")], [])

    def test_파이2_원본은_pi2에서_파이1_자리로(self):
        self.쓰기([줄("/home/pi/보관", "a.txt", 갈곳="드라이브", 새자리="보관", 기기="파이2")])
        out = self.돌림("--갈곳", "드라이브")
        self.assertIn("pi2:/home/pi/보관/", out); self.assertIn(f"{self.dst}/보관/", out)
        self.assertNotIn(f"pi2:{self.dst}", out); self.assertNotIn("rclone", out)

    def test_옛_갈곳_이름은_오류(self):
        self.쓰기([줄(self.src, "w.h")])
        r = subprocess.run([sys.executable, str(여기 / "옮기기.py"), str(self.표), "--갈곳", "파이2"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)

if __name__ == "__main__":
    unittest.main()
