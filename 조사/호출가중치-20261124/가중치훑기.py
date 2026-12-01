#!/usr/bin/env python3
"""호출어 가중치(「가디언 :W」)를 바꿔 가며 10월 녹음 발화를 다시 받아 적는다 — 방향 보기(11-24).
실행(Rpi5/Demo): ~/env/tts/.venv/bin/python ../조사/호출가중치-20261124/가중치훑기.py
자료 = ~/lab/voice-capture/호출어_{고친뒤,현재보드,현재보드_소음}_20261011/발화_NNN.wav (원본 → 시연과 같이 ×MIC_GAIN 증폭 뒤 받아쓰기)
🔴 정답(무엇을 말했나)이 없다 — 기준 가중치 8 의 받아쓰기와 견줘 「새로 호출로 잡힌 것 · 호출에서 빠진 것 · 질문 글이 바뀐 것」을 보인다."""
import glob, json, os, sys, tempfile, wave, array
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); os.chdir(DEMO)
import sherpa_onnx, config, voice_assistant as va, voice_lib
WEIGHTS = [0.0, 4.0, 8.0, 10.0, 12.0, 16.0]
files = sorted(f for d in ("호출어_고친뒤_20261011", "호출어_현재보드_20261011", "호출어_현재보드_20261011_소음")
               for f in glob.glob(os.path.expanduser(f"~/lab/voice-capture/{d}/발화_*.wav")))
base = [l.strip() for l in open(va.HOTWORDS, encoding="utf-8") if l.strip()]
def rec_for(w):
    tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    tf.write("\n".join((f"가디언 :{w}" if l.startswith("가디언") else l) for l in base if not (w == 0 and l.startswith("가디언"))) + "\n"); tf.close()
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=f"{va.STT_DIR}/encoder-epoch-99-avg-1.int8.onnx", decoder=f"{va.STT_DIR}/decoder-epoch-99-avg-1.onnx",
        joiner=f"{va.STT_DIR}/joiner-epoch-99-avg-1.int8.onnx", tokens=f"{va.STT_DIR}/tokens.txt", num_threads=2,
        decoding_method="modified_beam_search", hotwords_file=tf.name, hotwords_score=3.0, modeling_unit="bpe", bpe_vocab=va.BPE_VOCAB)
def load(f):
    with wave.open(f) as w:
        a = array.array("h"); a.frombytes(w.readframes(w.getnframes()))
    import numpy as np
    return voice_lib.amplify(np.array(a, dtype=np.int16), config.MIC_GAIN).tolist()
out = {}
for w in WEIGHTS:
    r = rec_for(w); out[w] = [va.transcribe(r, load(f)) for f in files]
    n = sum(voice_lib.is_wake(t) for t in out[w]); print(f"가중치 {w:4.0f}: 호출로 잡힌 발화 {n} / {len(files)}", flush=True)
old = [open(f[:-4] + ".txt", encoding="utf-8").read().strip() if os.path.exists(f[:-4] + ".txt") else None for f in files]
same = sum(1 for a, b in zip(old, out[8.0]) if a is not None and a == b); tot = sum(1 for a in old if a is not None)
print(f"검산 — 가중치 8 받아쓰기가 그때 기록과 같은 발화 {same} / {tot}")
json.dump({"files": files, "old": old, "out": {str(k): v for k, v in out.items()}}, open(os.path.join(HERE, "결과.json"), "w"), ensure_ascii=False, indent=1)
b = out[8.0]
for w in WEIGHTS:
    if w == 8.0: continue
    gain = [(b[i], t) for i, t in enumerate(out[w]) if voice_lib.is_wake(t) and not voice_lib.is_wake(b[i])]
    lost = [(b[i], t) for i, t in enumerate(out[w]) if not voice_lib.is_wake(t) and voice_lib.is_wake(b[i])]
    chg = [(b[i], t) for i, t in enumerate(out[w]) if t != b[i] and not voice_lib.is_wake(t) and not voice_lib.is_wake(b[i])]
    print(f"\n== 가중치 {w:.0f} (기준 8 과 견줌) · 새로 호출 {len(gain)} · 호출에서 빠짐 {len(lost)} · 호출 아닌 글이 바뀜 {len(chg)}")
    for a, t in gain: print(f"   + 「{a}」 → 「{t}」")
    for a, t in lost: print(f"   − 「{a}」 → 「{t}」")
    for a, t in chg[:8]: print(f"   ~ 「{a}」 → 「{t}」")
