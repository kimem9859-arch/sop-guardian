#!/usr/bin/env python3
"""받아쓰기가 틀린 질문에 Claude · 파이2 가 어떻게 답하나 — 10월 시연 기록(logs/voice_202610*.log 「들림:」)의 실제 문장.
실행: python3 조사/Claude연결-20261124/오인식확인.py   (상태 = 2단계 진행 중 · 렌치가 보임 · 답은 finalize 까지)"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Demo")
sys.path.insert(0, DEMO); sys.path.insert(0, os.path.join(DEMO, "voice"))
import config, question_set, voice_card, voice_llm
Q = [  # (실제 받아쓰기, 말했을 법한 것)
 ("이투버트는모아", "이 버튼은 뭐야"), ("지금놀래야하는버튼이뭐.", "지금 눌러야 하는 버튼이 뭐야"), ("강남에뭔  놀아야돼.", "다음에 뭐 눌러야 돼"),
 ("하언뭐눌러야돼?", "다음 뭐 눌러야 돼"), ("팀눌러야하는버튼이", "지금 눌러야 하는 버튼이"), ("지금몇땅겨.", "지금 몇 단계야"),
 ("지금몇학년야", "지금 몇 단계야"), ("지금몇살이야?", "지금 몇 단계야"), ("아볼봉구가뭐야?", "앞에 보이는 공구가 뭐야"),
 ("이번단계에무슨공원같은데?", "이번 단계에 무슨 공구 필요해"), ("이번단계에의존공구가어떻게돼.", "이번 단계에 필요한 공구가"),
 ("지금무슨버터는몰라.", "지금 무슨 버튼 눌러"), ("자꼬결국어때?", "작업 결과 어때"), ("아프지끊었어?", "퍼지 끝났어"),
 ("가디야.", "(호출어를 다시 부름)"), ("아니야.", "(혼잣말)"), ("오늘날씨어때?", "(범위 밖)"), ("상관없대.", "(옆 사람 말)"),
]
it = next(i for i in question_set.build_items() if i["상태키"].startswith("S11"))
dets, fresh = it["공구"]; st = it["상태"]
facts = voice_card.card_facts(st, dets, fresh)
loc = voice_llm.LlmClient(backend="local"); loc.start_warm()
while not loc.ready: time.sleep(0.3)
cl = voice_llm.LlmClient(backend="claude")
print("상태 =", it["상태키"])
for q, meant in Q:
    card = voice_card.build_card(st, dets, fresh, question=q)
    out = []
    for name, c in (("Claude", cl), ("파이2", loc)):
        t = time.time(); raw, m = c.ask(card, q); dt = time.time() - t
        said, src, bad = voice_card.finalize(raw, facts, question=q, max_chars=(config.CLAUDE_ANSWER_MAX_CHARS if m.get("LLM경로") == "claude" else None)) if raw else ("(답 없음)", "실패", None)
        out.append(f"   {name:6s} {dt:4.1f}s 원답: {raw}\n          말함: {said} [{src}]")
    print(f"\n「{q}」 ← {meant}\n" + "\n".join(out), flush=True)
