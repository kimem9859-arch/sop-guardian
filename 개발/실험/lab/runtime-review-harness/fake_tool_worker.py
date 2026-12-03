"""가짜 공구 워커 — tool_worker.py 와 같은 파일 규약(ready · req_<seq>.jpg · resp.json)으로 답한다.
결과는 <shm_dir>/../tool_mode 파일(wrong|right|empty|none)이 정한다. 추론 대신 0.3초 쉰다."""
import json
import os
import re
import sys
import time

_REQ_RE = re.compile(r"^req_(\d+)\.jpg$")


def _write_atomic(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(data)
    os.replace(tmp, path)


def main():
    shm_dir = sys.argv[1]
    mode_path = os.path.join(os.path.dirname(shm_dir.rstrip("/")), "tool_mode")
    time.sleep(float(os.environ.get("H_WORKER_LOAD", "0.8")))        # 모델 로딩 흉내
    _write_atomic(os.path.join(shm_dir, "ready"), str(os.getpid()))
    print("[fake_worker] ready", flush=True)
    while True:
        if os.getppid() == 1:
            break
        try:
            names = os.listdir(shm_dir)
        except OSError:
            time.sleep(0.05)
            continue
        found = sorted((int(m.group(1)), n) for n in names for m in [_REQ_RE.match(n)] if m)
        if not found:
            time.sleep(0.05)
            continue
        seq, name = found[-1]
        for _s, old in found[:-1]:
            try:
                os.remove(os.path.join(shm_dir, old))
            except OSError:
                pass
        time.sleep(0.3)
        try:
            mode = open(mode_path).read().strip()
        except OSError:
            mode = "none"
        if mode == "crash":
            print("[fake_worker] 일부러 죽는다(OOM 흉내)", file=sys.stderr, flush=True)
            os._exit(137)
        dets = []
        if mode == "wrong":
            dets = [["driver-in-hand", 0.9, 150.0, 550.0, 250.0, 630.0]]
        elif mode == "right":
            dets = [["wrench-in-hand", 0.9, 150.0, 550.0, 250.0, 630.0]]
        try:
            os.remove(os.path.join(shm_dir, name))
        except OSError:
            pass
        if mode != "none":
            _write_atomic(os.path.join(shm_dir, "resp.json"), json.dumps({"seq": seq, "dets": dets}))


if __name__ == "__main__":
    main()
