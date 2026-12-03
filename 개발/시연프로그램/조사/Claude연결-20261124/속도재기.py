#!/usr/bin/env python3
"""Claude 모델 속도 재기 — 음성비서 답(한 문장)을 세 모델로. 계획 2026-11-24 Task 0.

실행(Rpi5 에서): python3 조사/Claude연결-20261124/속도재기.py [--n 12] [--rep 2]
🔴 키는 ~/.config/anthropic/key 또는 ANTHROPIC_API_KEY — 값을 출력하지 않는다.
질문 = voice/question_set.py 의 dev 몫에서 유형이 고르게 12개(고정 순서 · 🔒 holdout 은 안 본다).
"""
import argparse, json, os, statistics, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); sys.path.insert(0, os.path.join(DEMO, "voice"))
import anthropic
import question_set, voice_card

SYSTEM = open(os.path.join(HERE, "시스템문장.txt"), encoding="utf-8").read()
MODELS = {   # 모델마다 허용하는 가장 가벼운 생각 설정
    "claude-haiku-5-5":  {"thinking": {"type": "disabled"}},
    "claude-sonnet-5-5": {"thinking": {"type": "between_tools"}, "output_config": {"effort": "low"}},
    "claude-opus-5-5":   {"output_config": {"effort": "low"}},
}

def key():
    k = os.environ.get("ANTHROPIC_API_KEY") or open(os.path.expanduser("~/.config/anthropic/key")).read()
    return k.strip()

def pick(n):
    """dev 몫에서 상태 · 유형이 겹치지 않게 n 개(고정 순서)."""
    dev = sorted((i for i in question_set.build_items() if i["분할"] == "dev"), key=lambda i: i["id"])
    out, seen_s, seen_t = [], {}, {}
    for cap in (1, 2, 3, 99):
        for i in dev:
            if len(out) >= n:
                return out
            if i in out or seen_s.get(i["상태키"], 0) >= cap or seen_t.get(i["유형"], 0) >= cap + 1:
                continue
            out.append(i); seen_s[i["상태키"]] = seen_s.get(i["상태키"], 0) + 1; seen_t[i["유형"]] = seen_t.get(i["유형"], 0) + 1
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=12); ap.add_argument("--rep", type=int, default=2); ap.add_argument("--models", nargs="*"); ap.add_argument("--tag", default="")
    a = ap.parse_args()
    c = anthropic.Anthropic(api_key=key(), max_retries=0, timeout=20.0)
    items = pick(a.n)
    rows = []
    for model, extra in MODELS.items():
        if a.models and not any(m in model for m in a.models):
            continue
        ts = []
        for it in items:
            dets, fresh = it["공구"]
            card = voice_card.build_card(it["상태"], dets, fresh, question=it["질문"])
            for r in range(a.rep):
                t = time.time()
                try:
                    m = c.messages.create(model=model, max_tokens=1024, system=SYSTEM,
                                          messages=[{"role": "user", "content": f"{card}\n[질문] {it['질문']}"}], **extra)
                    txt = "".join(b.text for b in m.content if b.type == "text").strip()
                    err = "" if m.stop_reason == "end_turn" else m.stop_reason
                    tok = (m.usage.input_tokens, m.usage.output_tokens)
                except Exception as e:
                    txt, err, tok = "", f"{type(e).__name__}: {str(e)[:80]}", (0, 0)
                dt = time.time() - t; ts.append(dt)
                rows.append({"model": model, "상태": it["상태키"], "유형": it["유형"], "질문": it["질문"], "회": r, "초": round(dt, 2), "답": txt, "오류": err, "토큰": tok})
                print(f"{model[7:]:11s} {dt:5.2f}s {it['상태키'][:10]:10s}|{it['질문'][:20]:20s} → {txt[:95]} {err}", flush=True)
        ok = [x for x in ts]
        print(f"== {model}: 중앙 {statistics.median(ok):.2f}s · 최대 {max(ok):.2f}s · n={len(ok)}", flush=True)
    json.dump(rows, open(os.path.join(HERE, f"속도재기_원자료{a.tag}.json"), "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
