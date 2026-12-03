"""Claude 호출 · Claude 먼저 → 로컬 넘어가기 검증 — 🔴 실패가 예외로 새지 않고 로컬로 넘어가는지를 본다.

실행: python3 Demo/selftest/test_voice_llm_claude.py
정본: ../docs/superpowers/specs/2026-11-24-음성비서-Claude연결-목소리-design.md §5
⚠️ **Claude 를 부르지 않는다** — 가짜 클라이언트로 요청 · 응답 · 예외를 흉내낸다(네트워크 · 키 · 비용 없음).
"""
import os
import sys
import tempfile
from types import SimpleNamespace as NS

_DEMO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _DEMO_DIR)

import config
import voice_llm

_fails = []


def check(cond, msg):
    print(("  ✅ " if cond else "  ❌ ") + msg)
    if not cond:
        _fails.append(msg)


def reply(text="지금은 B2 버튼을 누를 차례입니다.", stop="end_turn", think=True):
    blocks = ([NS(type="thinking", thinking="")] if think else []) + ([NS(type="text", text=text)] if text is not None else [])
    return NS(content=blocks, stop_reason=stop, usage=NS(input_tokens=612, output_tokens=18))


class FakeClient:
    """`client.messages.create(**kw)` — 정해 둔 응답을 내거나 예외를 던진다."""

    def __init__(self, result):
        self.result, self.seen = result, []
        self.messages = self

    def create(self, **kw):
        self.seen.append(kw)
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


CARD = "[사실]\n지금 할 일: B2 를 누른다"


def test_ask_claude():
    print("\n[1] ask_claude — 정상")
    c = FakeClient(reply())
    text, m = voice_llm.ask_claude(CARD, "가디언 어디 눌러?", client=c)
    kw = c.seen[0]
    check(text == "지금은 B2 버튼을 누를 차례입니다.", f"글 블록 문장만({text!r})")
    check(m.get("LLM경로") == "claude" and m.get("프롬프트토큰") == 612 and m.get("생성토큰") == 18 and "LLM_ms" in m, f"계측 {m}")
    check("temperature" not in kw and "top_p" not in kw and "top_k" not in kw, "온도 등 표본 값을 보내지 않는다")
    check(kw.get("system") == voice_llm.SYSTEM_CLAUDE and kw.get("model") == config.CLAUDE_MODEL, "시스템 문장 · 모델")
    user = kw["messages"][0]["content"]
    check(kw["messages"][0]["role"] == "user" and user.startswith(CARD) and "[질문]" in user, "사실 카드 + [질문]")
    check("가디언" not in user.split("[질문]")[1], "호출어는 넘기지 않는다")
    check(kw.get("max_tokens") == config.CLAUDE_MAX_TOKENS, "max_tokens")

    print("\n[2] ask_claude — 빈 답 · 거절 · 예외")
    for name, res, need in (("글 블록 없음", reply(text=None), "빈 응답"), ("공백뿐", reply(text="  \n"), "빈 응답"),
                            ("거절", reply(text="", stop="refusal"), "거절"),
                            ("시간 초과", TimeoutError("timed out"), "TimeoutError"),
                            ("임의 예외", RuntimeError("x" * 500), "RuntimeError")):
        try:
            text, m = voice_llm.ask_claude(CARD, "어디 눌러?", client=FakeClient(res))
            check(text is None and need in m.get("LLM오류", "") and len(m["LLM오류"]) <= 120 and m.get("LLM경로") == "claude",
                  f"{name} → None · {m.get('LLM오류', '')[:40]}")
        except Exception as e:   # noqa: BLE001
            check(False, f"{name} — 예외가 샜다 {e!r}")

    print("\n[3] 키 읽기")
    old_env, old_file = os.environ.pop("ANTHROPIC_API_KEY", None), config.CLAUDE_KEY_FILE
    try:
        with tempfile.TemporaryDirectory() as d:
            config.CLAUDE_KEY_FILE = os.path.join(d, "key")
            check(voice_llm.claude_key() is None, "둘 다 없으면 None")
            open(config.CLAUDE_KEY_FILE, "w").write("  file-key\n")
            check(voice_llm.claude_key() == "file-key", "파일 · 앞뒤 공백 제거")
            os.environ["ANTHROPIC_API_KEY"] = "env-key"
            check(voice_llm.claude_key() == "env-key", "환경변수가 먼저")
            os.environ["ANTHROPIC_API_KEY"] = "   "
            check(voice_llm.claude_key() == "file-key", "빈 환경변수는 없는 것")

            print("\n[4] SDK 가 없을 때")
            os.environ["ANTHROPIC_API_KEY"] = "env-key"
            saved, voice_llm._claude_client = sys.modules.get("anthropic"), None
            sys.modules["anthropic"] = None            # import anthropic → ImportError
            try:
                text, m = voice_llm.ask_claude(CARD, "어디 눌러?")
                check(text is None and "SDK" in m.get("LLM오류", ""), f"SDK 없음 → None · {m.get('LLM오류')}")
            except Exception as e:   # noqa: BLE001
                check(False, f"SDK 없음 — 예외가 샜다 {e!r}")
            finally:
                voice_llm._claude_client = None
                if saved is None:
                    sys.modules.pop("anthropic", None)
                else:
                    sys.modules["anthropic"] = saved
            os.environ.pop("ANTHROPIC_API_KEY")
            os.remove(config.CLAUDE_KEY_FILE)
            text, m = voice_llm.ask_claude(CARD, "어디 눌러?")
            check(text is None and "키" in m.get("LLM오류", ""), f"키 없음 → None · {m.get('LLM오류')}")
    finally:
        config.CLAUDE_KEY_FILE = old_file
        if old_env is not None:
            os.environ["ANTHROPIC_API_KEY"] = old_env


def mk(claude, local=("로컬 답입니다.", {"LLM_ms": 4000}), ready=True, **kw):
    calls = {"claude": 0, "local": 0}
    now = [1000.0]

    def claude_fn(card, q):
        calls["claude"] += 1
        r = claude(calls["claude"]) if callable(claude) else claude
        return r

    def local_fn(card, q):
        calls["local"] += 1
        return local

    logs = []
    c = voice_llm.LlmClient(ask_fn=local_fn, warm_fn=lambda: (True, {}), fail_limit=3, skip_sec=60,
                            clock=lambda: now[0], log=logs.append,
                            claude_fn=(claude_fn if claude is not None else None), **kw)
    c.ready, c._warm_end = ready, now[0]
    return c, calls, now, logs


OK = ("Claude 답입니다.", {"LLM경로": "claude", "LLM_ms": 1300})
BAD = (None, {"LLM경로": "claude", "LLM_ms": 4000, "LLM오류": "APITimeoutError: x"})


def test_client():
    print("\n[5] LlmClient — Claude 먼저")
    c, calls, now, logs = mk(OK)
    text, m = c.ask(CARD, "q")
    check(text == "Claude 답입니다." and calls == {"claude": 1, "local": 0} and m["LLM경로"] == "claude", "성공하면 로컬을 안 부른다")
    c, calls, now, logs = mk(OK, ready=False)
    c.warming = True
    text, m = c.ask(CARD, "q")
    check(text == "Claude 답입니다." and calls["local"] == 0, "로컬이 예열 전이어도 Claude 답이 나온다")

    print("\n[6] LlmClient — 실패하면 로컬")
    c, calls, now, logs = mk(BAD)
    text, m = c.ask(CARD, "q")
    check(text == "로컬 답입니다." and calls == {"claude": 1, "local": 1}, "같은 질문을 로컬로")
    check(m.get("LLM경로") == "local" and "APITimeoutError" in m.get("Claude오류", "") and m.get("Claude_ms") == 4000, f"계측 {m}")
    check(c.fails == 0, "Claude 실패는 로컬 연속 실패 수를 올리지 않는다")
    check(any("Claude" in x for x in logs), "넘어간 것을 로그에 남긴다")
    c.ask(CARD, "q"); c.ask(CARD, "q")
    n = calls["claude"]
    text, m = c.ask(CARD, "q")
    check(calls["claude"] == n == 3 and text == "로컬 답입니다." and m.get("LLM경로") == "local", "3번 이어 실패 → Claude 를 건너뛰고 바로 로컬")
    now[0] += 61
    c.ask(CARD, "q")
    check(calls["claude"] == 4, "60초 뒤 다시 Claude")

    c, calls, now, logs = mk(lambda n: BAD if n in (1, 2) else OK)
    c.ask(CARD, "q"); c.ask(CARD, "q"); c.ask(CARD, "q"); c.ask(CARD, "q")
    check(calls["claude"] == 4 and c.claude_fails == 0, "성공하면 Claude 연속 실패 수가 0 으로")

    c, calls, now, logs = mk(BAD, ready=False)
    c.warming = True
    text, m = c.ask(CARD, "q")
    check(text is None and "예열 전" in m.get("LLM오류", "") and "Claude오류" in m, f"Claude 실패 + 로컬 예열 전 → None({m})")

    print("\n[7] LlmClient — local 이면 오늘과 같다")
    c, calls, now, logs = mk(None, backend="local")
    text, m = c.ask(CARD, "q")
    check(text == "로컬 답입니다." and calls == {"claude": 0, "local": 1} and "Claude오류" not in m and "LLM경로" not in m,
          "local → 로컬만 · 계측에 더해지는 것이 없다")
    c, calls, now, logs = mk(OK, backend="local")
    text, m = c.ask(CARD, "q")
    check(text == "로컬 답입니다." and calls["claude"] == 0, "backend=local → Claude 를 안 부른다")

    print("\n[8] 기본 배선")
    old = os.environ.pop("ANTHROPIC_API_KEY", None), config.CLAUDE_KEY_FILE
    try:
        config.CLAUDE_KEY_FILE = "/nonexistent/key"
        check(voice_llm.LlmClient(backend="claude")._claude is None, "키가 없으면 Claude 갈래 없음")
        os.environ["ANTHROPIC_API_KEY"] = "k"
        check(voice_llm.LlmClient(backend="claude")._claude is voice_llm.ask_claude, "키가 있고 claude → ask_claude")
        check(voice_llm.LlmClient(backend="local")._claude is None, "local → 없음")
    finally:
        os.environ.pop("ANTHROPIC_API_KEY", None)
        if old[0] is not None:
            os.environ["ANTHROPIC_API_KEY"] = old[0]
        config.CLAUDE_KEY_FILE = old[1]


def test_limits():
    print("\n[9] 가용성 · 기다리는 시간")
    c, calls, now, logs = mk(OK, ready=False)
    c.warming = True
    check(c.available(), "로컬이 예열 전이어도 Claude 가 있으면 물을 수 있다")
    c.claude_skip_until = now[0] + 10
    check(not c.available(), "Claude 건너뜀 + 로컬 예열 전 → 못 묻는다")
    c, calls, now, logs = mk(None, backend="local", ready=False)
    c.warming = True
    check(not c.available(), "local · 예열 전 → 못 묻는다(오늘과 같음)")
    check(c.wait_sec == config.LLM_TIMEOUT_SEC, "local 의 기다리는 시간은 그대로")
    c, calls, now, logs = mk(OK)
    check(c.wait_sec > config.LLM_TIMEOUT_SEC + config.CLAUDE_TIMEOUT_SEC, "Claude 갈래가 있으면 더 기다린다")

    print("\n[10] 답 길이 — Claude 답은 60자 한도를 받지 않는다")
    import voice_card
    facts = {"세션": True, "완료": False}
    long = "지금은 2단계 펌프 퍼지가 진행 중이고 앞에 보이는 렌치를 손으로 쥐고 약 6초 동안 기다리시면 자동으로 3단계 전극 냉각으로 넘어갑니다."
    check(len(long) > voice_card.ANSWER_MAX_CHARS, f"시험 문장이 60자를 넘는다({len(long)}자)")
    orig = voice_card.check_safety, voice_card.fallback_sentence, voice_card.asked_progress
    voice_card.check_safety = lambda *a, **k: []
    voice_card.fallback_sentence = lambda f: "대체 문장."
    voice_card.asked_progress = lambda *a, **k: None
    try:
        check(voice_card.finalize(long, facts)[1] == "대체-길이", "한도를 안 넘기면(로컬) 지금처럼 대체")
        said, src, bad = voice_card.finalize(long, facts, max_chars=config.CLAUDE_ANSWER_MAX_CHARS)
        check(said == long and src == "LLM", "Claude 한도를 넘기면 그대로 말한다")
        huge = long[:-1] + "고 " + long          # 한 문장으로 이어 붙인다(마침표가 있으면 첫 문장만 남는다)
        check(len(huge) > config.CLAUDE_ANSWER_MAX_CHARS
              and voice_card.finalize(huge, facts, max_chars=config.CLAUDE_ANSWER_MAX_CHARS)[1] == "대체-길이", "터무니없이 길면 대체")
    finally:
        voice_card.check_safety, voice_card.fallback_sentence, voice_card.asked_progress = orig

    print("\n[11] 긴 소리 — 레이트를 낮춰 한도에 맞춘다")
    try:
        import numpy as np
        import voice_tts
    except Exception as e:   # noqa: BLE001
        print(f"  ⏭ numpy 없음 — 건너뜀({e})")
        return
    def tone(sec, rate=22050):
        t = np.arange(int(sec * rate)) / rate
        return voice_tts.to_pcm(0.5 * np.sin(2 * np.pi * 440 * t))
    short = tone(5)
    check(voice_tts.fit(short, 22050) == (short, 22050), "한도 안이면 한 샘플도 안 바뀐다")
    got = voice_tts.fit(tone(14), 22050)
    check(got is not None and got[1] == config.TTS_LONG_RATE and voice_tts.fits(len(got[0]) // 2, got[1]), "14초 → 16000Hz 로 들어간다")
    if got:
        y = np.frombuffer(got[0], dtype="<i2").astype(np.float32)
        check(abs(len(y) / got[1] - 14) < 0.01, f"길이가 그대로({len(y) / got[1]:.2f}초)")
        seg = y[4000:4000 + 16000]
        f = np.abs(np.fft.rfft(seg)).argmax()
        check(abs(f - 440) <= 2 and 0.4 < np.abs(seg).max() / 32767 < 0.6, f"음높이 · 크기가 그대로({f}Hz)")
    check(voice_tts.fit(tone(16), 22050) is None, "16초는 낮춰도 안 들어간다 → None")


def main():
    test_ask_claude()
    test_client()
    test_limits()
    print()
    if _fails:
        print(f"❌ 실패 {len(_fails)}건")
        for m in _fails:
            print("   -", m)
        sys.exit(1)
    print("✅ 전부 통과")


if __name__ == "__main__":
    main()
