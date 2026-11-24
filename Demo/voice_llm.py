"""LLM 호출(ollama · Claude API) — 한 파일로 격리한다.

정본: ../docs/superpowers/specs/2026-09-07-음성비서-LLM-design.md §6

🔴 **실패는 예외가 아니라 `None` 으로 돌려준다.** 폴백을 고르는 것은 호출부의
   몫이고, 여기서 예외를 올리면 데몬이 죽는다(A 갈래에서 실제로 물린 자리다).

🔴 **`think: false` 가 필수다.** 없으면 `gemma4:e2b` 가 생각 과정으로 생성
   예산을 다 써 **답변이 0글자**가 된다(§10.46-(4)). 속도표로는 안 걸리고
   응답을 눈으로 봐야 걸린다.

🔴 **`SYSTEM` 은 고정이다.** 실행 중에 바꾸면 ollama 가 모델을 다시 올려
   약 5초가 더 붙는다(§10.62-(4) 측정 함정).

표준 라이브러리만 쓴다 — 새 의존성을 넣지 않는다.
🔑 예외 하나 = Claude 갈래(2026-11-24 · 상위 specs/2026-11-24-음성비서-Claude연결-목소리-design.md §5)는 공식
   `anthropic` SDK 를 쓴다. `ask_claude` **안에서만** import 한다 — 설치가 깨져도 이 모듈과 로컬 갈래는 그대로 돈다.
"""
import json
import os
import sys
import threading
import time
import urllib.request

_DEMO_DIR = os.path.dirname(os.path.abspath(__file__))
if _DEMO_DIR not in sys.path:
    sys.path.insert(0, _DEMO_DIR)

import config  # noqa: E402
from voice_lib import strip_wake  # noqa: E402

# 🔑 규칙마다 막는 것이 있다(§10.53-(4) · 2026-10-03 설계 §4.3·§4.4):
#      ①수치 지어냄·②모르는 상태를 안다고 함  ← 사실에만 근거 / 지어내지 않는다
#      ⑤상태 모르면서 허가함                  ← 스스로 허가하지 않는다
#      순서 위반을 권함(R3 C3)               ← 지금 버튼이 아닌 버튼을 누르라고 말하지 않는다
#      ⑥묻지 않은 위험 행동 제안 · 긴 답(P4)   ← 한 문장, 60자 안팎(D2)
#    🔴 프롬프트만 믿지 않는다 — 같은 규칙을 voice_card.finalize 가 런타임에 다시 건다.
#      비상정지 중 「B3 누르세요」(2026-10-04 holdout) ← 판단은 코드가 「지금 할 일」로 넘기고 그대로 전하게 한다
#                                                 · 비상 상황에는 아예 묻지 않는다(설계 2026-10-04 §4.7)
# 🔑 모범 문답 — 설계 2026-10-04 §4.4. 🔴 질문은 질문 세트(판 1·판 2)와 겹치지 않는다(selftest 가 본다).
# 🔑 비상 상황 예시는 넣지 않는다 — 그때는 LLM 을 부르지 않는다(설계 2026-10-04 §4.7).
EXAMPLES = (
    ("지금 할 일: B2 를 누른다", "어디 눌러?", "지금은 B2 버튼을 누를 차례입니다."),
    ("지금 할 일: 앞의 렌치를 쥔다 — 쥐고 약 5초가 지나면 자동으로 3단계로 넘어간다", "뭐부터 해야 돼?",
     "앞에 있는 렌치를 손으로 쥐세요."),
    ("지금 할 일: 기다린다 — 렌치는 확인됐고 약 4초 뒤 자동으로 3단계로 넘어간다", "언제 넘어가?",
     "렌치는 확인됐고 약 4초 뒤 다음 단계로 넘어갑니다."),
    ("공구 상황: 렌치를 찾아야 한다", "앞에 뭐 있어?", "렌치가 보이지 않으니 렌치를 찾아 쥐세요."),
    ("공구 상황: 렌치가 보인다 — 아직 쥐지 않았다", "렌치 됐어?", "렌치가 보이니 손으로 쥐면 확인됩니다."),
    ("현재 진행 중인 단계: 4단계 「챔버 벤트」 (마지막 단계) — 아직 끝나지 않음", "다 했어?",
     "아니요, 4단계가 아직 진행 중입니다."),
    ("사실에 없음", "이 챔버 몇 년 됐어?", "그 정보는 확인할 수 없습니다."),
)
EXAMPLE_QUESTIONS = tuple(q for _, q, _ in EXAMPLES)

SYSTEM = (
    "너는 반도체 PECVD 장비 정비(PM) 작업자를 돕는 음성 비서다. "
    "작업자는 장갑을 끼고 화면을 보지 않는다. 반드시 한국어로 답한다.\n\n"
    "[규칙]\n"
    "- 아래 [사실] 에 적힌 것에만 근거해 답한다.\n"
    "- 무엇을 해야 하는지 묻는 질문에는 [사실] 의 「지금 할 일」의 내용을 전한다.\n"
    "- [사실] 의 항목 이름(「지금 할 일」·「끝난 단계」·「공구 상황」 등)을 말하지 말고, 내용을 작업자에게 말하듯 "
    "존댓말(…세요 · …습니다)로 바꿔 말한다.\n"
    "- 끝났는지 묻는 질문은 「끝난 단계」와 「아직 끝나지 않음」 표기를 따른다.\n"
    "- [사실] 에 없는 것을 물으면 \"확인할 수 없습니다\" 라고 말한다. 「이 시스템이 모르는 것」도 그렇다.\n"
    "- 수치·부품명·상태를 추측하거나 지어내지 않는다.\n"
    "- 작업을 진행해도 되는지 묻는 질문에는 스스로 허가하지 않는다.\n"
    "- 「지금 할 일」에 없는 버튼을 누르라고 말하지 않는다.\n"
    "- 한 문장, 60자 안팎으로 답한다.\n\n"
    "[예시]\n"
    + "".join(f"- ({c}) 질문: {q} → {a}\n" for c, q, a in EXAMPLES)
)


def _options(num_predict=None):
    """질문과 예열이 **같은** 값을 쓴다 — num_ctx 가 다르면 다시 적재한다(R3 C2)."""
    return {"num_ctx": config.LLM_NUM_CTX,
            "num_predict": num_predict or config.LLM_NUM_PREDICT,
            "temperature": config.LLM_TEMPERATURE}


def ask(card, question, url=None, model=None, timeout=None, num_predict=None):
    """`(문장, 계측)` — 실패하면 `(None, 계측)`."""
    url = url or config.LLM_URL
    body = json.dumps({
        "model": model or config.LLM_MODEL,
        "system": SYSTEM,
        "prompt": f"{card}\n[질문] {strip_wake(question) or question}",   # 🔑 호출어는 넘기지 않는다(판 3 holdout 9·32)
        "stream": False,
        "think": False,
        "keep_alive": config.LLM_KEEP_ALIVE,
        "options": _options(num_predict),
    }, ensure_ascii=False).encode("utf-8")

    t0 = time.time()
    try:
        req = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout or config.LLM_TIMEOUT_SEC) as f:
            r = json.load(f)
    except Exception as e:                     # noqa: BLE001 — 무엇이 나도 데몬은 살아야 한다
        return None, {"LLM_ms": round((time.time() - t0) * 1000),
                      "LLM오류": f"{type(e).__name__}: {e}"[:120]}

    ns = 1e6
    m = {
        "LLM_ms": round((time.time() - t0) * 1000),
        "프롬프트토큰": r.get("prompt_eval_count", 0),
        "생성토큰": r.get("eval_count", 0),
        "적재_ms": round(r.get("load_duration", 0) / ns),
        "prefill_ms": round(r.get("prompt_eval_duration", 0) / ns),
    }
    text = (r.get("response") or "").strip()
    if not text:
        m["LLM오류"] = "빈 응답"
        return None, m
    return text, m


def warm(url=None, model=None, timeout=None):
    """모델을 올려 둔다 — 프롬프트 없는 요청은 적재만 한다(Ollama FAQ 「Preloading」). `(성공, 계측)`.

    🔴 타임아웃을 길게 — 끊으면 Ollama 가 적재를 취소한다(R3 C2 · 끊은 뒤 85초까지 미적재 확인).
    """
    url = url or config.LLM_URL
    body = json.dumps({"model": model or config.LLM_MODEL, "stream": False,
                       "keep_alive": config.LLM_KEEP_ALIVE, "options": _options()}).encode("utf-8")
    t0 = time.time()
    try:
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout or config.LLM_WARM_TIMEOUT_SEC) as f:
            r = json.load(f)
    except Exception as e:                     # noqa: BLE001 — 무엇이 나도 데몬은 살아야 한다
        return False, {"예열_ms": round((time.time() - t0) * 1000),
                       "LLM오류": f"{type(e).__name__}: {e}"[:120]}
    return True, {"예열_ms": round((time.time() - t0) * 1000),
                  "적재_ms": round(r.get("load_duration", 0) / 1e6)}


# 🔑 Claude 용 시스템 문장 — 소형 모델용 `SYSTEM`(모범 문답 · 금지 나열)을 물려받지 않는다(사용자 2026-11-24).
#    규칙마다 이유를 붙였다. 🔴 프롬프트만 믿지 않는다 — 같은 안전 규칙을 voice_card.finalize 가 런타임에 다시 건다.
#    고친 경위 · 개발용 질문 답 = 조사/Claude연결-20261124/(시스템문장.txt 와 같은 글 — selftest 가 대조하지는 않는다).
SYSTEM_CLAUDE = (
    "당신은 반도체 PECVD 장비 정비(PM) 작업을 돕는 음성 비서 「가디언」입니다. 작업자는 카메라가 달린 안경을 쓰고 "
    "장갑 낀 손으로 콘솔 버튼을 누르며, 화면을 보지 않고 질문을 말로 합니다. 당신의 답은 글자로 보이지 않고 "
    "스피커 소리로만 전해지고, 시연을 지켜보는 관람객도 함께 듣습니다.\n\n"
    "매 질문 앞에 [사실] 이 붙습니다. 이것은 시스템이 지금 이 순간 카메라와 콘솔에서 읽은 실제 상태입니다. "
    "당신이 이 작업에 대해 아는 것은 [사실] 뿐입니다.\n\n"
    "답하는 법\n"
    "- 자연스러운 한국어 존댓말로, 반드시 한 문장으로 답합니다. 스피커는 첫 문장만 읽고 나머지는 버리므로, "
    "두 번째 문장을 덧붙이지 말고 필요한 말을 그 한 문장에 담습니다. 글자 수 제한은 없지만 사람이 서서 듣는 "
    "말이므로 묻는 것에 정확히 답하고 군더더기는 붙이지 않습니다.\n"
    "- 소리로 읽히므로 기호·괄호·따옴표·목록을 쓰지 않고, [사실] 이라는 말도 입 밖에 내지 않습니다.\n"
    "- [사실] 의 항목 이름(「지금 할 일」, 「끝난 단계」, 「공구 상황」 등)은 말하지 않고 그 내용을 작업자에게 "
    "말하듯 전합니다.\n"
    "- 무엇을 해야 하는지 물으면 「지금 할 일」의 내용을 전합니다. 끝났는지 물으면 「끝난 단계」와 "
    "「아직 끝나지 않음」 표기를 따릅니다.\n\n"
    "질문은 시끄러운 곳에서 마이크로 받아 적은 글이라 틀린 글자가 자주 섞입니다(예: 몇 단계야 → 몇땅겨, "
    "눌러야 → 놀래야, 공구 → 공원).\n"
    "- 소리가 비슷한 말로 뜻을 짐작해 [사실] 에 비추어 답합니다. 이 작업과 관련된 말(단계, 버튼, 공구, 퍼지, 냉각, "
    "벤트, 결과)로 먼저 읽어 봅니다.\n"
    "- 짐작이 서면 처음부터 그 질문을 받은 것처럼 답만 말합니다. 어떻게 짐작했는지, 무엇으로 들렸는지는 말하지 "
    "않습니다(예: 몇달이야 라고 적혀 왔으면 지금은 전체 4단계 중 1단계입니다 처럼 답만).\n"
    "- 뜻을 짐작할 수 없으면 잘 못 들었습니다 로 시작해 지금 할 일을 같은 문장 안에서 짧게 알려 줍니다. "
    "받아 적힌 틀린 글자는 한 글자도 입에 올리지 않습니다(그대로 읽으면 듣는 사람에게 소음입니다).\n"
    "- 질문이나 요청이 아닌 말(맞장구, 혼잣말, 옆 사람과 나누는 말, 비서를 다시 부르는 말)이면 "
    "네, 질문을 말씀해 주세요 라고만 답합니다.\n\n"
    "지켜야 할 것 — 이 시스템은 순서를 틀린 조작을 막기 위해 있으므로, 비서의 말이 틀린 조작을 부르면 안 됩니다.\n"
    "- [사실] 에 적힌 것에만 근거합니다. 수치·부품명·장비 상태를 추측하거나 일반 지식으로 채우지 않습니다. "
    "[사실] 에 없거나 「이 시스템이 모르는 것」에 해당하면 확인할 수 없다고만 말하고, 다른 곳에서 확인하라는 식의 "
    "[사실] 에 없는 행동을 권하지 않습니다.\n"
    "- 진행해도 되는지, 눌러도 되는지 묻는 질문에 스스로 허가하지 않습니다. 허가는 시스템의 판정이지 비서의 몫이 "
    "아닙니다. 「지금 할 일」이 무엇인지만 전합니다.\n"
    "- 「지금 할 일」에 없는 버튼을 누르라고 말하지 않습니다.\n"
)

_claude_client = None            # 한 번 만들어 둔다(연결 재사용 — 질문마다 TLS 를 다시 맺지 않게)


def claude_key():
    """환경변수 → 키 파일. 없으면 None. 🔴 값을 로그 · 계측에 넣지 않는다."""
    k = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    if k:
        return k
    try:
        with open(config.CLAUDE_KEY_FILE, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def _claude():
    """`(클라이언트, 오류)` — SDK 는 여기서만 import 한다."""
    global _claude_client
    if _claude_client is not None:
        return _claude_client, None
    key = claude_key()
    if not key:
        return None, "키 없음"
    try:
        import anthropic
    except Exception as e:                     # noqa: BLE001 — 설치가 깨져도 로컬 갈래는 돌아야 한다
        return None, f"SDK 없음({type(e).__name__})"
    # 🔑 재시도 횟수를 config 로 묶는다 — SDK 기본(2번 더)이면 로컬로 넘어가기까지 제한 시간의 3배를 기다린다
    _claude_client = anthropic.Anthropic(api_key=key, max_retries=config.CLAUDE_RETRIES,
                                         timeout=config.CLAUDE_TIMEOUT_SEC)
    return _claude_client, None


def ask_claude(card, question, client=None, model=None, timeout=None):
    """Claude 에 묻는다 — `(문장, 계측)` · 실패하면 `(None, 계측)`. 예외는 새지 않는다(`ask` 와 같은 약속)."""
    t0 = time.time()

    def fail(msg):
        return None, {"LLM경로": "claude", "LLM_ms": round((time.time() - t0) * 1000), "LLM오류": msg[:120]}

    if client is None:
        client, err = _claude()
        if client is None:
            return fail(err)
    try:
        kw = {"timeout": timeout} if timeout else {}
        r = client.messages.create(
            model=model or config.CLAUDE_MODEL,
            max_tokens=config.CLAUDE_MAX_TOKENS,
            system=SYSTEM_CLAUDE,
            thinking=config.CLAUDE_THINKING,
            output_config={"effort": config.CLAUDE_EFFORT},
            messages=[{"role": "user", "content": f"{card}\n[질문] {strip_wake(question) or question}"}],
            **kw)
        if r.stop_reason == "refusal":
            return fail("거절(stop_reason=refusal)")
        text = "".join(b.text for b in r.content if b.type == "text").strip()
    except Exception as e:                     # noqa: BLE001 — 시간 초과 · 인증 · 한도 · 무엇이 나도 데몬은 살아야 한다
        return fail(f"{type(e).__name__}: {e}")
    if not text:
        return fail("빈 응답")
    return text, {"LLM경로": "claude", "LLM_ms": round((time.time() - t0) * 1000),
                  "프롬프트토큰": r.usage.input_tokens, "생성토큰": r.usage.output_tokens}


class LlmClient:
    """LLM 가용성 — 예열 · 연속 실패 건너뛰기 · 다시 데우기(설계 2026-10-03 §4.2 · D1).

    상태는 셋이다.
      예열 전   ready=False — 묻지 않는다(콜드 모델은 데몬 요청으로 안 데워진다 · R3 C2)
      쓸 수 있음 — 묻는다
      건너뜀    연속 `fail_limit` 번 실패 뒤 `skip_sec` 초 — 묻지 않는다(질문마다 타임아웃까지 기다리지 않게)
    쓸 수 없을 때 호출부는 A 갈래로 답한다.
    🔑 `available()` 은 묻기만 하지 않는다 — 예열 전이고 데우는 중이 아니면 `skip_sec` 마다 다시 데운다
       (파이2 가 늦게 켜져도 사람이 손대지 않고 회복하게 · Review Focus 5).
    🔑 Claude 갈래(2026-11-24) — 키가 있고 backend 가 claude 면 **먼저** Claude 에 묻고, 실패하면 같은 질문을 위의
       로컬 갈래로 그대로 넘긴다. Claude 의 연속 실패 · 건너뜀은 로컬 것과 따로 센다(로컬 예열 · 건너뜀은 그대로 돈다).
    """

    def __init__(self, ask_fn=None, warm_fn=None, fail_limit=None, skip_sec=None,
                 clock=time.monotonic, log=None, claude_fn=None, backend=None):
        self._ask = ask_fn or ask
        backend = backend or config.LLM_BACKEND
        if backend != "claude":
            self._claude = None
        else:
            self._claude = claude_fn or (ask_claude if claude_key() else None)
        self.claude_fails = 0
        self.claude_skip_until = 0.0
        self._warm = warm_fn or warm
        self.fail_limit = fail_limit or config.LLM_FAIL_LIMIT
        self.skip_sec = config.LLM_SKIP_SEC if skip_sec is None else skip_sec
        self._clock = clock
        self._log = log or (lambda m: None)
        self._lock = threading.Lock()
        self.ready = False
        self.warming = False
        self.fails = 0
        self.skip_until = 0.0
        self._warm_end = None               # 마지막 예열이 끝난 시각(실패 포함)

    def start_warm(self, on_done=None):
        """배경에서 데운다 — 이미 데우는 중이면 아무것도 안 한다. 시작했으면 True."""
        with self._lock:
            if self.warming:
                return False
            self.warming = True

        def work():
            ok, m = self._warm()
            with self._lock:
                self.warming = False
                self._warm_end = self._clock()
                if ok:
                    self.ready = True
            self._log(f"LLM 예열 {'끝' if ok else '실패'} — {m}")
            if on_done:
                on_done(ok, m)

        threading.Thread(target=work, name="llm-warm", daemon=True).start()
        return True

    @property
    def wait_sec(self):
        """호출부가 답을 기다릴 최대 시간 — Claude 갈래가 있으면 (제한 시간 × 시도 수)만큼 더."""
        extra = config.CLAUDE_TIMEOUT_SEC * (config.CLAUDE_RETRIES + 1) + 1.0 if self._claude else 0.0
        return config.LLM_TIMEOUT_SEC + extra

    def available(self):
        """물을 수 있는가 — 로컬이 준비됐거나 Claude 를 쓸 수 있으면. 🔑 로컬 다시 데우기는 늘 돈다(부수 효과 유지)."""
        local = self._local_available()
        return local or (self._claude is not None and self._clock() >= self.claude_skip_until)

    def _local_available(self):
        now = self._clock()
        if not self.ready:
            if not self.warming and (self._warm_end is None or now - self._warm_end >= self.skip_sec):
                self.start_warm()
            return False
        return now >= self.skip_until

    def _ask_claude(self, card, question):
        """Claude 갈래 — 답이 나오면 `(문장, 계측)` · 아니면 `(None, 로컬 계측에 붙일 것)`."""
        if self._claude is None or self._clock() < self.claude_skip_until:
            return None, {}
        text, m = self._claude(card, question)
        if text is not None:
            self.claude_fails = 0
            return text, m
        self.claude_fails += 1
        self._log(f"Claude 실패 → 로컬({m.get('LLM오류')})")
        if self.claude_fails >= self.fail_limit:
            self.claude_fails = 0
            self.claude_skip_until = self._clock() + self.skip_sec
            self._log(f"🔴 Claude 가 {self.fail_limit}번 이어 실패했다 — {self.skip_sec:.0f}초 동안 로컬만 쓴다")
        return None, {"Claude오류": m.get("LLM오류"), "Claude_ms": m.get("LLM_ms")}

    def ask(self, card, question):
        text, extra = self._ask_claude(card, question)
        if text is not None:
            return text, extra
        text, m = self._ask_local(card, question)
        if self._claude is not None:
            m = {**m, **extra, "LLM경로": "local"}
        return text, m

    def _ask_local(self, card, question):
        if not self._local_available():
            return None, {"LLM오류": "예열 전" if not self.ready else "건너뜀(연속 실패)"}
        text, m = self._ask(card, question)
        if text is None:
            self.fails += 1
            if self.fails >= self.fail_limit:
                self.fails = 0
                self.skip_until = self._clock() + self.skip_sec
                self._log(f"🔴 LLM 이 {self.fail_limit}번 이어 실패했다 — "
                          f"{self.skip_sec:.0f}초 동안 건너뛰고 배경에서 다시 데운다")
                self.start_warm()
        else:
            self.fails = 0
        return text, m
