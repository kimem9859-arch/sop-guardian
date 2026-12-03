import json, subprocess, sys, tempfile, unittest
from pathlib import Path
여기 = Path(__file__).parent
sys.path.insert(0, str(여기))
from 분류 import 큰자료, 분류, 표본, 한벌


def 규칙(원본, 조건, 갈곳, 새자리, 이유="t"):
    return {"원본": 원본, "조건": 조건, "갈곳": 갈곳, "새자리": 새자리, "이유": 이유}


def 항목(경로, 크기=1, 뿌리="/home/pi/sop-project", 기기="파이1"):
    return {"경로": 경로, "크기": 크기, "뿌리": 뿌리, "기기": 기기, "종류": "f", "md5": "x", "링크": ""}


class 분류시험(unittest.TestCase):
    def test_큰자료_기준(self):
        for 경로, 크기, 기대 in [("m/a.mp4", 1, True), ("docs/f.png", 10, False),
                ("Rpi5/Demo/dataset/images/a.jpg", 10, True), ("x.txt", 60 * 2**20, True),
                ("models/m.pt", 5, True), ("Demo/logs/run.json", 5, True), ("docs/a.md", 5, False),
                ("v/a.wav", 5, True), ("t/bench.db", 5, True)]:
            self.assertEqual(큰자료(경로, 크기), 기대, 경로)

    def test_첫_규칙이_이김(self):
        규칙들 = [규칙("파이1:~/sop-project/docs/", "전부", "지움", "", "위"),
                  규칙("파이1:~/sop-project/", "전부", "깃허브", "문서/", "아래")]
        배정 = 분류(규칙들, 항목("docs/a.md"))
        self.assertEqual([(b["갈곳"], b["이유"]) for b in 배정], [("지움", "위")])

    def test_조건이_안_맞으면_다음_규칙(self):
        규칙들 = [규칙("파이1:~/sop-project/", "영상", "드라이브", "영상/"),
                  규칙("파이1:~/sop-project/", "작은자료", "깃허브", "문서/")]
        배정 = 분류(규칙들, 항목("docs/a.md"))
        self.assertEqual([(b["갈곳"], b["새경로"]) for b in 배정], [("깃허브", "문서/docs/a.md")])

    def test_영상은_두곳(self):
        배정 = 분류([규칙("파이1:~/sop-project/", "영상", "깃허브+드라이브", "큰자료/영상/sop-project/")], 항목("media/a.mp4"))
        self.assertEqual(sorted((b["갈곳"], b["새경로"]) for b in 배정),
                         [("깃허브", "큰자료/영상/sop-project/media/a.mp4"), ("드라이브", "큰자료/영상/sop-project/media/a.mp4")])

    def test_별표_폴더(self):
        배정 = 분류([규칙("파이1:~/lab/*/", "작은자료", "깃허브", "개발/실험/lab/<폴더>/")], 항목("a/x.py", 뿌리="/home/pi/lab"))
        self.assertEqual((배정[0]["새경로"], 배정[0]["원본기준"], 배정[0]["새자리"], 배정[0]["상대"]),
                         ("개발/실험/lab/a/x.py", "/home/pi/lab/a", "개발/실험/lab/a", "x.py"))

    def test_파일_무늬(self):
        r = 규칙("파이1:~/Documents/제출/**/*최종.pdf", "전부", "깃허브", "문서/제출본/")
        배정 = 분류([r], 항목("개발보고서/b_최종.pdf", 뿌리="/home/pi/Documents/제출"))
        self.assertEqual(배정[0]["새경로"], "문서/제출본/개발보고서/b_최종.pdf")
        self.assertEqual(분류([r], 항목("개발보고서/b.pdf", 뿌리="/home/pi/Documents/제출")), [])

    def test_다른_기기는_안_맞음(self):
        self.assertEqual(분류([규칙("파이2:~/sop-project/", "전부", "지움", "")], 항목("a.md")), [])

    def test_미정이면_종료코드_1(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "규칙.tsv").write_text("원본\t조건\t갈곳\t새자리\t이유\n파이1:~/sop-project/docs/\t전부\t깃허브\t문서/\tt\n")
            (d / "목록.jsonl").write_text(json.dumps(항목("dev/x.py"), ensure_ascii=False) + "\n")
            r = subprocess.run([sys.executable, str(여기 / "분류.py"), str(d / "규칙.tsv"), str(d / "목록.jsonl"), "-o", str(d / "대응표.jsonl")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("미정 1", r.stdout)

    def test_겹치면_종료코드_1(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "규칙.tsv").write_text("원본\t조건\t갈곳\t새자리\t이유\n파이1:~/a/\t전부\t깃허브\t문서/\tt\n파이1:~/b/\t전부\t깃허브\t문서/\tt\n")
            (d / "목록.jsonl").write_text("".join(json.dumps(항목("x.md", 뿌리=f"/home/pi/{r}"), ensure_ascii=False) + "\n" for r in "ab"))
            r = subprocess.run([sys.executable, str(여기 / "분류.py"), str(d / "규칙.tsv"), str(d / "목록.jsonl"), "-o", str(d / "대응표.jsonl")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("겹침 1", r.stdout)


    def _줄(self, 새경로, md5, 갈곳="드라이브", 표본n=0, 경로=None, 크기=20 * 2**20):
        d = {"갈곳": 갈곳, "새경로": 새경로, "md5": md5, "종류": "f", "크기": 크기, "기기": "파이2", "뿌리": "/r",
             "경로": 경로 or 새경로, "이유": "t"}
        if 표본n:
            d["_표본"] = 표본n
        return d

    def test_표본은_다시_해도_같음(self):
        def 만들기():
            return [self._줄(f"raw/{s}/f{i:03d}.png", f"{s}{i}", 표본n=20) for s in ("s1", "s2") for i in range(50)]
        한번, 두번 = 표본(만들기()), 표본(list(reversed(만들기())))
        남은 = lambda 줄들: sorted(x["새경로"] for x in 줄들 if x["갈곳"] == "드라이브")
        self.assertEqual(남은(한번), 남은(두번))
        for s in ("s1", "s2"):
            이름 = [p for p in 남은(한번) if f"/{s}/" in p]
            self.assertEqual(len(이름), 20); self.assertIn(f"raw/{s}/f000.png", 이름); self.assertIn(f"raw/{s}/f049.png", 이름)
        밖 = [x for x in 한번 if x["갈곳"] == "지움"]
        self.assertEqual(len(밖), 60); self.assertTrue(all(x["이유"] == "표본 밖" and x["새경로"] == "" for x in 밖))
        self.assertTrue(all("_표본" not in x for x in 한번))

    def test_표본보다_적으면_전부(self):
        줄들 = 표본([self._줄(f"raw/s/f{i}.png", str(i), 표본n=20) for i in range(7)])
        self.assertEqual(sum(x["갈곳"] == "드라이브" for x in 줄들), 7)

    def test_한벌은_드라이브_줄에서(self):
        줄들 = 한벌([self._줄("b/x.mp4", "같음"), self._줄("a/x.mp4", "같음"), self._줄("", "같음", 갈곳="지움"),
                     self._줄("문서/x.mp4", "같음", 갈곳="깃허브"), self._줄("c/y.mp4", "다름")])
        self.assertEqual(sorted((x["갈곳"], x["새경로"]) for x in 줄들 if x["갈곳"] != "지움"),
                         [("깃허브", "문서/x.mp4"), ("드라이브", "a/x.mp4"), ("드라이브", "c/y.mp4")])
        진 = [x for x in 줄들 if x["경로"] == "b/x.mp4"][0]
        self.assertEqual((진["갈곳"], 진["새경로"]), ("지움", "")); self.assertIn("a/x.mp4", 진["이유"])

    def test_한벌은_작은_파일을_건드리지_않음(self):
        줄들 = 한벌([self._줄("dataset/train/a.png", "같음", 크기=1000), self._줄("dataset/unique/a.png", "같음", 크기=1000)])
        self.assertEqual([x["갈곳"] for x in 줄들], ["드라이브", "드라이브"])

    def test_갈곳_이름(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "목록.jsonl").write_text(json.dumps(항목("docs/a.md"), ensure_ascii=False) + "\n")
            (d / "규칙.tsv").write_text("원본\t조건\t갈곳\t새자리\t이유\n파이1:~/sop-project/\t전부\t파이2\t큰자료/\t옛 이름\n")
            r = subprocess.run([sys.executable, str(여기 / "분류.py"), str(d / "규칙.tsv"), str(d / "목록.jsonl"), "-o", str(d / "o.jsonl")],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0); self.assertIn("갈곳", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
