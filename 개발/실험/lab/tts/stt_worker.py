"""작업자 발화 STT 채점 — 🔑 사람이 기계에게 하는 말로만 잰다.

🔴 왜 새로 만드나: 종전 시험지(§10.50)는 §10.49 의 TTS 문장 4개를 재활용한
   것이라 **기계가 사람에게 하는 말**이었다. STT 의 일은 사람이 한 말을
   받아쓰는 것이므로 시험 범위 자체가 어긋나 있었다(사용자 지적 2026-09-01).

사용: python stt_worker.py <접두사>      예) stt_worker.py phone/p
      파일은 <접두사>1.wav … <접두사>8.wav · 16kHz 모노
"""
import difflib
import sys
import time
import wave

import numpy as np
import sherpa_onnx

# 작업자가 실제로 할 말 8개. 숫자 = 파일 접미사.
REF = {
    1: "가디언, 지금 다음 순서 뭐야?",
    2: "가디언, 지금 몇 번째 단계야?",
    3: "가디언, 왜 안 눌려?",
    4: "가스 차단 됐어?",
    5: "펌프 퍼지 끝났어?",
    6: "전극 냉각 다 됐는지 확인해 줘.",
    7: "챔버 벤트 눌러도 돼?",
    8: "가디언, 이 공구 맞아?",
}
# 도메인 용어 — 이게 틀리면 기능이 안 되므로 따로 센다.
TERMS = {1: [], 2: [], 3: [], 4: ["가스", "차단"], 5: ["펌프", "퍼지"],
         6: ["전극", "냉각"], 7: ["챔버", "벤트"], 8: ["공구"]}
WAKE = "가디언"

Z = "sherpa-onnx-zipformer-korean-2024-06-24"


def read(p):
    with wave.open(p) as w:
        assert w.getframerate() == 16000, f"{p}: 16kHz 가 아니다"
        d = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return d.astype(np.float32) / 32768, 16000


def norm(s):
    return "".join(c for c in s if not c.isspace() and c not in ",.?!·")


def cer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    sm = difflib.SequenceMatcher(None, r, h)
    same = sum(b.size for b in sm.get_matching_blocks())
    return (len(r) - same) / len(r) * 100 if r else 0.0


def main(prefix):
    t0 = time.time()
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=f"{Z}/encoder-epoch-99-avg-1.int8.onnx",
        decoder=f"{Z}/decoder-epoch-99-avg-1.onnx",
        joiner=f"{Z}/joiner-epoch-99-avg-1.int8.onnx",
        tokens=f"{Z}/tokens.txt", num_threads=4)
    print(f"=== zipformer-ko  (적재 {time.time() - t0:.2f}s)  입력 {prefix}*.wav\n")

    tot_c = tot_t = tot_a = 0.0
    wake_ok = wake_n = 0
    term_ok = term_n = 0
    for k in sorted(REF):
        s, sr = read(f"{prefix}{k}.wav")
        dur = len(s) / sr
        t = time.time()
        st = rec.create_stream()
        st.accept_waveform(sr, s)
        rec.decode_stream(st)
        txt = st.result.text
        el = time.time() - t

        c = cer(REF[k], txt)
        tot_c += c
        tot_t += el
        tot_a += dur

        marks = []
        if WAKE in REF[k]:
            wake_n += 1
            hit = WAKE in norm(txt)
            wake_ok += hit
            marks.append(f"호출어{'✅' if hit else '❌'}")
        for w in TERMS[k]:
            term_n += 1
            hit = w in norm(txt)
            term_ok += hit
            marks.append(f"{w}{'✅' if hit else '❌'}")

        print(f"  {k}. CER {c:5.1f}%  ({el:.2f}s, {dur:.1f}초)  {' '.join(marks)}")
        print(f"     정답 {REF[k]}")
        print(f"     인식 {txt}")

    print(f"\n  평균 CER {tot_c / len(REF):5.1f}%   전체 RTF {tot_t / tot_a:.2f}")
    print(f"  호출어 '{WAKE}' {wake_ok}/{wake_n}   도메인 용어 {term_ok}/{term_n}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "phone/p")
