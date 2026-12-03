import hashlib, json, subprocess, sys, tempfile, unittest
from pathlib import Path
여기 = Path(__file__).parent


def md5(b): return hashlib.md5(b).hexdigest()


class 대조시험(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); t = Path(self.d.name)
        self.dst, self.표 = t / "dst", t / "대응표.jsonl"
        (self.dst / "개발").mkdir(parents=True)
        (self.dst / "개발" / "a.txt").write_bytes(b"a"); (self.dst / "개발" / "b.txt").write_bytes(b"b")
        줄들 = [{"갈곳": "깃허브", "새경로": f"개발/{n}", "종류": "f", "md5": md5(n[0].encode())} for n in ("a.txt", "b.txt")]
        줄들.append({"갈곳": "지움", "새경로": "", "종류": "f", "md5": "x"})
        self.표.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in 줄들))

    def tearDown(self):
        self.d.cleanup()

    def 돌림(self, *인자):
        return subprocess.run([sys.executable, str(여기 / "대조.py"), str(self.표), "--갈곳", "깃허브", "--대상", str(self.dst), *인자],
                              capture_output=True, text=True)

    def test_모두_같음(self):
        r = self.돌림()
        self.assertEqual(r.returncode, 0); self.assertIn("같음 2 · 다름 0 · 빠짐 0", r.stdout)

    def test_다름과_빠짐(self):
        (self.dst / "개발" / "a.txt").write_bytes(b"z"); (self.dst / "개발" / "b.txt").unlink()
        r = self.돌림()
        self.assertEqual(r.returncode, 1); self.assertIn("같음 0 · 다름 1 · 빠짐 1", r.stdout)

    def test_걷기기록은_새_md5로(self):
        (self.dst / "개발" / "a.txt").write_bytes(b"***")
        기록 = self.dst.parent / "걷기.jsonl"
        기록.write_text(json.dumps({"경로": "개발/a.txt", "새md5": md5(b"***")}, ensure_ascii=False) + "\n")
        r = self.돌림("--걷기기록", str(기록))
        self.assertEqual(r.returncode, 0); self.assertIn("같음 2", r.stdout)


if __name__ == "__main__":
    unittest.main()
