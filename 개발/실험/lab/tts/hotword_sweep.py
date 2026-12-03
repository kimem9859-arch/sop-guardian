"""핫워드(문맥 편향) 가중치 스윕 — 🔑 얻는 것과 잃는 것을 함께 잰다.

§10.51-(5)-1 의 미실시 항목. 도메인 용어가 살아나는지(이득)와
안 한 말을 그 단어로 듣는지(헛듣기·손해)를 같은 표에서 본다.
"켜니 좋아졌다"로 끝내면 안 되는 이유 = CLAUDE.md §5.

정답·채점 규칙은 stt_worker 에서 가져온다(정본 하나).

사용: python hotword_sweep.py [접두사]     기본 phone/p
"""
import sys
import time

import sherpa_onnx
from stt_worker import REF, TERMS, WAKE, Z, cer, norm, read

HOTWORDS = "hotwords_ko.txt"
# 스윕할 가중치. 0 = 핫워드 끔(빔서치만의 효과를 가르는 대조).
SCORES = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 20.0, 30.0]

with open(HOTWORDS, encoding="utf-8") as f:
    WORDS = [w.strip() for w in f if w.strip()]


def build(method, score):
    kw = {}
    if method == "modified_beam_search":
        kw = dict(hotwords_file=HOTWORDS, hotwords_score=score,
                  modeling_unit="bpe", bpe_vocab="bpe.vocab")
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=f"{Z}/encoder-epoch-99-avg-1.int8.onnx",
        decoder=f"{Z}/decoder-epoch-99-avg-1.onnx",
        joiner=f"{Z}/joiner-epoch-99-avg-1.int8.onnx",
        tokens=f"{Z}/tokens.txt", num_threads=4,
        decoding_method=method, **kw)


def run(rec, wavs):
    """한 설정으로 8문장을 돌려 지표를 모은다."""
    tot_c = tot_t = tot_a = 0.0
    wake_ok = wake_n = term_ok = term_n = 0
    false_ok = false_n = 0   # 헛듣기: 정답에 없는 용어가 인식문에 나타난 횟수
    ctrl_c = ctrl_n = 0      # 도메인 용어 없는 문장(1·2·3)의 CER
    lines = []
    for k in sorted(REF):
        s, sr, dur = wavs[k]
        t = time.time()
        st = rec.create_stream()
        st.accept_waveform(sr, s)
        rec.decode_stream(st)
        txt = st.result.text
        tot_t += time.time() - t
        tot_a += dur

        c = cer(REF[k], txt)
        tot_c += c
        ref_n, hyp_n = norm(REF[k]), norm(txt)
        if not TERMS[k]:
            ctrl_c += c
            ctrl_n += 1
        if WAKE in REF[k]:
            wake_n += 1
            wake_ok += WAKE in hyp_n
        for w in TERMS[k]:
            term_n += 1
            term_ok += w in hyp_n
        for w in WORDS:                      # 정답에 없는 단어가 들렸나
            if w not in ref_n:
                false_n += 1
                false_ok += w in hyp_n
        lines.append((k, c, txt))
    n = len(REF)
    return dict(cer=tot_c / n, rtf=tot_t / tot_a, wake=(wake_ok, wake_n),
                term=(term_ok, term_n), false=(false_ok, false_n),
                ctrl=ctrl_c / ctrl_n if ctrl_n else 0.0, lines=lines)


def main(prefix):
    wavs = {}
    for k in sorted(REF):
        s, sr = read(f"{prefix}{k}.wav")
        wavs[k] = (s, sr, len(s) / sr)

    configs = [("greedy_search", None)] + [("modified_beam_search", s) for s in SCORES]
    print(f"입력 {prefix}*.wav · 핫워드 {len(WORDS)}개 {WORDS}\n")
    hdr = f"{'디코딩':<22}{'가중치':>6} {'평균CER':>8} {'용어':>7} {'호출어':>7} {'헛듣기':>8} {'대조CER':>8} {'RTF':>6}"
    print(hdr)
    print("-" * len(hdr))
    results = []
    for method, score in configs:
        r = run(build(method, score or 0.0), wavs)
        results.append((method, score, r))
        tag = "greedy" if score is None else "beam"
        print(f"{tag:<22}{'-' if score is None else score:>6} "
              f"{r['cer']:7.1f}% {r['term'][0]:3d}/{r['term'][1]:<3d} "
              f"{r['wake'][0]:3d}/{r['wake'][1]:<3d} {r['false'][0]:3d}/{r['false'][1]:<4d} "
              f"{r['ctrl']:7.1f}% {r['rtf']:6.3f}")

    print("\n=== 문장별 인식 결과 ===")
    for method, score, r in results:
        tag = "greedy" if score is None else f"beam h={score}"
        print(f"\n[{tag}]")
        for k, c, txt in r["lines"]:
            print(f"  {k}. CER {c:5.1f}%  {txt}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "phone/p")
