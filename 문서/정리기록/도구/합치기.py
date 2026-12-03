"""파이 · 데스크톱 대응표를 하나로 — 데스크톱 문서 10MB 넘는 것은 드라이브로 · 이미 남기는 것과 같은 내용이면 데스크톱 줄은 지움."""
import json, sys, collections
P = [json.loads(l) for l in open(sys.argv[1])]
D = [json.loads(l) for l in open(sys.argv[2])]
for r in D:
    if r["갈곳"] == "깃허브" and r["크기"] > 10 * 2**20:
        r["갈곳"] = "드라이브"; r["새경로"] = "문서-큰파일/" + r["새경로"].split("/", 1)[1]; r["이유"] += " · 10MB 넘어 드라이브로"
have = {}
for r in P:
    if r["갈곳"] != "지움" and r.get("md5") and r["크기"] > 0: have.setdefault(r["md5"], r["갈곳"] + ":" + r["새경로"])
for r in sorted(D, key=lambda r: r["새경로"]):
    if r["갈곳"] != "지움" and r.get("md5") and r["크기"] > 0:
        if r["md5"] in have: r.update(갈곳="지움", 이유="같은 내용 — 남은 자리 " + have[r["md5"]], 새경로="")
        else: have[r["md5"]] = r["갈곳"] + ":" + r["새경로"]
A = P + D
자리 = collections.defaultdict(set)
for r in A:
    if r["갈곳"] != "지움": 자리[(r["갈곳"], r["새경로"])].add(r["기기"] + r["뿌리"] + r["경로"])
겹침 = sum(1 for v in 자리.values() if len(v) > 1)
with open(sys.argv[3], "w") as o:
    for r in A: o.write(json.dumps(r, ensure_ascii=False) + "\n")
print({k: v for k, v in collections.Counter(r["갈곳"] for r in A).items()}, "겹침", 겹침); sys.exit(1 if 겹침 else 0)
