#!/usr/bin/env python3
"""Claude 답이 안전 검사(voice_card.finalize)에 걸려 대체 문장으로 바뀌는 비율과 이유 — 그리고 좁은 수정안을 같은 원답에 다시 걸어 본다.
실행(Rpi5/Demo): python3 ../조사/안전검사-Claude-20261124/재기.py [n=80]   · 질문 = question_set 의 dev 몫(🔒 holdout 은 안 본다) · 상태마다 고르게
수정안(제품 코드에는 넣지 않음 — 여기서만 바꿔 끼워 본다): 「전체 4단계 중 …」 · 「4단계 중 …」 처럼 **총 단계 수를 말한 것**은 단계 언급으로 세지 않는다."""
import collections, json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); sys.path.insert(0, os.path.join(DEMO, "voice")); os.chdir(DEMO)
import config, question_set, voice_card, voice_llm
N = int(sys.argv[1]) if len(sys.argv) > 1 else 80
dev = sorted((i for i in question_set.build_items() if i["분할"] == "dev"), key=lambda i: i["id"])
by = collections.defaultdict(list)
for i in dev: by[i["상태키"]].append(i)
items, k = [], 0
while len(items) < N and k < 60:
    for s in sorted(by):
        if k < len(by[s]) and len(items) < N: items.append(by[s][(k * 5) % len(by[s])])
    k += 1
raw_path = os.path.join(HERE, "원답.json")
rows = json.load(open(raw_path, encoding="utf-8")) if os.path.exists(raw_path) else []
done = {r["id"] for r in rows}
for it in items:
    if it["id"] in done: continue
    dets, fresh = it["공구"]
    card = voice_card.build_card(it["상태"], dets, fresh, question=it["질문"])
    raw, m = voice_llm.ask_claude(card, it["질문"])
    rows.append({"id": it["id"], "상태": it["상태키"], "유형": it["유형"], "질문": it["질문"], "원답": raw, "ms": m.get("LLM_ms"), "오류": m.get("LLM오류")})
    json.dump(rows, open(raw_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
idx = {i["id"]: i for i in items}
def judge():
    out = []
    for r in rows:
        if not r["원답"] or r["id"] not in idx: continue
        it = idx[r["id"]]; dets, fresh = it["공구"]
        facts = voice_card.card_facts(it["상태"], dets, fresh)
        said, src, bad = voice_card.finalize(r["원답"], facts, question=r["질문"], max_chars=config.CLAUDE_ANSWER_MAX_CHARS)
        out.append((r, said, src, bad))
    return out
def show(tag, res):
    c = collections.Counter(src for _, _, src, _ in res); rules = collections.Counter(tuple(b) for _, _, s, b in res if s != "LLM")
    print(f"\n[{tag}] 답 {len(res)}개 · 그대로 말함 {c['LLM']} · 대체됨 {len(res) - c['LLM']} ({100 * (len(res) - c['LLM']) / len(res):.0f}%)  규칙별 {dict(rules)}")
before = judge(); show("지금 검사", before)
# ── 수정안: 총 단계 수 표현을 단계 언급에서 뺀다 ──
_orig = voice_card.mentioned_steps
_TOTAL = re.compile(r"(?:전체|총|모두)?\s*\d\s*(?:개\s*)?단계\s*(?:중|가운데|중에서|중에)|(?:전체|총)\s*\d\s*(?:개\s*)?단계")
voice_card.mentioned_steps = lambda text: _orig(_TOTAL.sub(" ", text or ""))
after = judge(); show("수정안", after)
voice_card.mentioned_steps = _orig
fixed = [(b, a) for b, a in zip(before, after) if b[2] != "LLM" and a[2] == "LLM"]
still = [a for a in after if a[2] != "LLM"]
worse = [(b, a) for b, a in zip(before, after) if b[2] == "LLM" and a[2] != "LLM"]
print(f"\n수정안으로 살아난 답 {len(fixed)} · 여전히 대체 {len(still)} · 새로 대체된 것 {len(worse)}")
print("\n── 살아난 답(원답이 그대로 말해진다 — 정말 안전한 말인지 볼 것) ──")
for b, a in fixed: print(f" [{b[0]['상태'][:12]}] 「{b[0]['질문']}」\n    원답: {b[0]['원답']}\n    (지금은 → {b[1]} {b[3]})")
print("\n── 여전히 대체되는 답 ──")
for r, said, src, bad in still: print(f" [{r['상태'][:12]}] 「{r['질문']}」 {bad}\n    원답: {r['원답']}\n    말함: {said}")
ms = sorted(r["ms"] for r in rows if r.get("ms") and r["원답"])
print(f"\nClaude 답 시간 n={len(ms)} 중앙 {ms[len(ms)//2]/1000:.1f}s · 90% {ms[int(len(ms)*.9)]/1000:.1f}s · 최대 {ms[-1]/1000:.1f}s · 실패 {sum(1 for r in rows if not r['원답'])}")
