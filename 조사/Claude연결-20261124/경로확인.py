#!/usr/bin/env python3
"""실제 LlmClient 로 Claude 경로 · 넘어가기를 본다(계획 Task 3). 실행: python3 조사/Claude연결-20261124/경로확인.py [--n 20] [--split holdout]
인터넷 끊김 흉내 = ANTHROPIC_BASE_URL=http://192.0.2.1 python3 … --n 5"""
import argparse, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); sys.path.insert(0, os.path.join(DEMO, "voice"))
import question_set, voice_card, voice_llm
ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=20); ap.add_argument("--split", default="holdout")
a = ap.parse_args()
items = sorted((i for i in question_set.build_items() if i["분할"] == a.split), key=lambda i: i["id"])
items = items[::max(1, len(items) // a.n)][:a.n]
llm = voice_llm.LlmClient(log=lambda m: print("   [로그]", m))
llm.start_warm()
t = time.time()
while not llm.ready and time.time() - t < 95: time.sleep(0.5)
print("로컬 예열", "됨" if llm.ready else "안 됨", f"{time.time()-t:.1f}s · Claude 갈래", "있음" if llm._claude else "없음")
for it in items:
    dets, fresh = it["공구"]
    card = voice_card.build_card(it["상태"], dets, fresh, question=it["질문"])
    facts = voice_card.card_facts(it["상태"], dets, fresh)
    t = time.time(); raw, m = llm.ask(card, it["질문"]); dt = time.time() - t
    import config as _c
    said, src, bad = voice_card.finalize(raw, facts, question=it["질문"], max_chars=(_c.CLAUDE_ANSWER_MAX_CHARS if m.get("LLM경로") == "claude" else None)) if raw else (None, "실패", None)
    print(f"{dt:5.2f}s {m.get('LLM경로','?'):6s} {it['상태키'][:11]:11s}|{it['질문'][:18]:18s} → {said} [{src}{' · '+str(bad) if bad else ''}]", flush=True)
