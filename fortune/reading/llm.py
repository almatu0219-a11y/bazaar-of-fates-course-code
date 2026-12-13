"""LLM 閘道 — 只做一件事：把「盤面事實＋知識卡」變成文字。

後端由 fortune/reading/providers.py 決定：
- mock：不需金鑰，回傳由程式組出的確定性解讀（離線模式，整條流程照樣能跑、能查核）
- anthropic：官方 SDK（有 prompt cache）
- openai / deepseek / gemini / openai_compatible：OpenAI 相容的 /chat/completions
站台自己的 AI 失敗時退回 mock，不讓整個服務掛掉；使用者自帶金鑰時改丟 AIFailed，讓畫面說出失敗原因（不默默換成離線版）。
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from fortune.config import get_settings
from fortune.reading import providers


@dataclass
class LLMResult:
    text: str
    backend: str
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    truncated: bool = False          # 達 max_tokens 被截斷（已重試一次仍截斷才會是 True）
    retried: bool = False
    byok: bool = False               # 使用者自帶金鑰

    @property
    def cost_usd(self) -> float:
        if self.backend == "mock":
            return 0.0
        pin, pout = providers.MODEL_PRICES.get(self.model, providers.resolve().price())
        return round((self.input_tokens - self.cache_read_tokens) * pin / 1e6 + self.cache_read_tokens * pin * 0.1 / 1e6
                     + self.output_tokens * pout / 1e6, 5)


# 模型太忙（503／529）或次數暫時到上限（429）：自動重試，分別等這麼多秒；只在還沒開始吐字前重試
RETRY_DELAYS = (3, 8)
_sleep = time.sleep                       # 測試時換成不等待


@dataclass
class Busy:
    """串流中「模型太忙，正在重試」的狀態訊息（不是解讀文字）。"""
    message: str


def _status(e: Exception):
    return getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)


def busy_kind(e: Exception) -> str:
    """分辨「太忙」是哪一種（使用者 2026-12-13 要分清楚）：
    quota_day＝今天的免費額度用完（重試沒用）；quota＝每分鐘次數或額度到上限；busy＝供應商（Google）伺服器太忙；""＝都不是。"""
    raw = str(e)
    low = raw.lower().replace(" ", "").replace("_", "")
    if _status(e) == 429 or "429" in raw or "resourceexhausted" in low or "quota" in low or "ratelimit" in low:
        return "quota_day" if "perday" in low else "quota"
    if _status(e) in (500, 503, 529) or "overloaded" in low or "503serviceunavailable" in low or "unavailable" in low:
        return "busy"
    return ""


BUSY_TEXT = {"quota": "免費額度這一分鐘的次數用完了", "busy": "Google（模型那邊）暫時太忙"}


def is_busy(e: Exception) -> bool:
    """這個錯誤值得等一下重試嗎？只認「太忙」與「每分鐘次數到上限」；今天額度用完、金鑰錯、模型不存在等不重試。"""
    if _status(e) == 500:
        return False
    return busy_kind(e) in ("quota", "busy")


def call_with_retry(fn: Callable, on_retry: Callable[[int, int], None] | None = None):
    """呼叫 fn()；遇到「太忙」就等一下再試（最多 len(RETRY_DELAYS) 次），其他錯誤直接往外丟。"""
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if attempt == len(RETRY_DELAYS) or not is_busy(e):
                raise
            delay = RETRY_DELAYS[attempt]
            print(f"[llm] {BUSY_TEXT[busy_kind(e)]}，{delay} 秒後重試（第 {attempt + 1} 次）：{str(e)[:120]}")
            if on_retry:
                on_retry(attempt + 1, delay)
            _sleep(delay)


class Cancel(threading.Event):
    """使用者按了停止（連線中斷）：set() 時順便跑登記的收尾（例如關掉往模型的連線，進行中的請求會立刻中斷）。"""

    def __init__(self) -> None:
        super().__init__()
        self._hooks: list[Callable[[], None]] = []
        self._lock = threading.Lock()

    def on_cancel(self, fn: Callable[[], None]) -> None:
        with self._lock:
            if not self.is_set():
                self._hooks.append(fn)
                return
        _quiet(fn)

    def set(self) -> None:
        with self._lock:
            super().set()
            hooks, self._hooks = self._hooks, []
        for fn in hooks:
            _quiet(fn)


def _quiet(fn: Callable[[], None]) -> None:
    try:
        fn()
    except Exception:  # noqa: BLE001 — 收尾失敗不影響停止
        pass


class AIFailed(RuntimeError):
    """自帶金鑰呼叫 AI 失敗：不退回離線版，把原因（白話＋原始訊息，金鑰已遮掉）交給畫面。"""
    code = "ai_failed"


def explain_failure(e: Exception, p=None) -> str:
    """把供應商的錯誤翻成白話；原始訊息附在括號裡（遮掉金鑰、截斷過長的內容）。"""
    raw = str(e) or e.__class__.__name__
    key = getattr(p, "api_key", "") or ""
    if key:
        raw = raw.replace(key, "***")
    low = raw.lower()
    kind = busy_kind(e)
    if kind == "quota_day":
        why = ("【額度用完】今天的免費額度用完了（Google 每天的次數上限，台灣時間大約下午 3～4 點重置）。"
               "可以等重置後再試；急著用的話，到「AI 設定」換成付費金鑰")
    elif kind == "quota":
        why = ("【額度用完】免費額度這一分鐘的次數用完了（每分鐘上限）。等一兩分鐘再按一次；"
               "常常發生的話，可以到「AI 設定」換成付費金鑰")
    elif "402" in raw or "payment required" in low or "billing" in low and "prepay" in low:
        why = ("【需要付款】這把金鑰連到的帳單帳戶沒有可用的餘額（例如預付制餘額是 0；Google Cloud 的新用戶試用額度不一定能抵）。"
               "請到 aistudio.google.com 的帳單（Billing）頁加值，或到「AI 設定」換回免費金鑰")
    elif "timeout" in low or "timed out" in low:
        why = "等太久沒有回應（模型思考太久或網路慢）"
    elif kind == "busy" or "500" in raw:
        why = ("【Google 太忙】這是 Google（模型那邊）的伺服器暫時太忙或故障，不是你的額度問題，換付費金鑰也可能遇到。"
               "等幾分鐘再試")
    elif "401" in raw or "403" in raw or "api key" in low or "permission" in low:
        why = "金鑰無效或沒有權限"
    elif "404" in raw or "not found" in low:
        why = "模型名稱不存在或已停用"
    elif "沒有回傳文字" in raw or "拒絕" in raw:
        why = "模型沒有回傳內容"
    else:
        why = "呼叫失敗"
    return f"{why}（{raw[:180]}）"


def _fail(p, e: Exception, fallback: Callable[[], str]) -> LLMResult:
    """失敗時：自帶金鑰 → 丟 AIFailed；站台的 AI → 照舊退回離線版。"""
    print(f"[llm:{p.backend}] 呼叫失敗{'（自帶金鑰，回報給使用者）' if p.byok else '，退回離線模式'}：{explain_failure(e, p)}")
    if p.byok:
        raise AIFailed(explain_failure(e, p)) from e
    return LLMResult(text=fallback(), backend="mock")


def _anthropic_client(p=None):
    import anthropic
    return anthropic.Anthropic(api_key=(p or providers.resolve()).api_key)


def _anthropic_extra() -> dict:
    """LLM_THINKING → output_config.effort（Claude 5 系列不能關思考，用 effort 控制深度）。"""
    mode = providers.thinking_mode()
    return {} if mode == "default" else {"output_config": {"effort": "low" if mode == "off" else mode}}


def complete(system: str, user: str, *, fallback: Callable[[], str], max_tokens: int | None = None, _retry: bool = False,
             provider=None) -> LLMResult:
    """一次拿完整回覆。system 固定不變的部分放前面並加快取，省錢（9-1）。provider 可明確指定（串流路徑用）。"""
    s = get_settings()
    p = provider or providers.resolve()
    max_tokens = max_tokens or s.reading_max_tokens
    if not p.ready:
        return LLMResult(text=fallback(), backend="mock")
    try:
        if p.kind == "anthropic":
            def _call():
                with _anthropic_client(p).messages.stream(
                    model=p.model, max_tokens=max_tokens,
                    system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                    messages=[{"role": "user", "content": user}], **_anthropic_extra(),
                ) as st:
                    return st.get_final_message()
            msg = call_with_retry(_call)
            providers.note_served(getattr(msg, "model", None), backend=p.backend)
            if msg.stop_reason == "refusal":
                return _fail(p, RuntimeError("模型拒絕回答"), fallback)
            if msg.stop_reason == "max_tokens" and not _retry:
                print(f"[llm:{p.backend}] 輸出被截斷（max_tokens={max_tokens}），加倍重試")
                res = complete(system, user, fallback=fallback, max_tokens=max_tokens * 2, _retry=True, provider=p)
                res.retried = True
                return res
            u = msg.usage
            return LLMResult(text="".join(b.text for b in msg.content if b.type == "text").strip(), backend=p.backend, model=p.model,
                             input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                             cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
                             truncated=msg.stop_reason == "max_tokens", byok=p.byok)
        r = call_with_retry(lambda: providers.OpenAICompatible(p).complete(system, [{"role": "user", "content": user}], max_tokens=max_tokens))
        if r.finish_reason == "length" and not _retry:
            print(f"[llm:{p.backend}] 輸出被截斷（max_tokens={max_tokens}，思考型模型的推理 token 也算在內），加倍重試")
            res = complete(system, user, fallback=fallback, max_tokens=max_tokens * 2, _retry=True, provider=p)
            res.retried = True
            return res
        if not r.text:
            raise RuntimeError("模型沒有回傳文字")
        return LLMResult(text=r.text, backend=p.backend, model=p.model, input_tokens=r.input_tokens,
                         output_tokens=r.output_tokens, cache_read_tokens=r.cache_read_tokens, truncated=r.finish_reason == "length", byok=p.byok)
    except AIFailed:
        raise
    except Exception as e:  # noqa: BLE001 — 站台的 AI 失敗退回離線模式；自帶金鑰回報原因
        return _fail(p, e, fallback)


def stream(system: str, user: str, *, fallback: Callable[[], str], max_tokens: int | None = None, provider=None) -> Iterator[str | LLMResult]:
    """逐字產生；最後一個 yield 是 LLMResult（含用量）。離線模式把 fallback 文字切片吐出。"""
    s = get_settings()
    p = provider or providers.resolve()
    max_tokens = max_tokens or s.reading_max_tokens
    attempt = 0
    while p.ready:
        started = False                       # 已經吐出文字就不重試（免得寫到一半又重來）
        try:
            if p.kind == "anthropic":
                with _anthropic_client(p).messages.stream(
                    model=p.model, max_tokens=max_tokens,
                    system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                    messages=[{"role": "user", "content": user}], **_anthropic_extra(),
                ) as st:
                    for piece in st.text_stream:
                        started = True
                        yield piece
                    msg = st.get_final_message()
                providers.note_served(getattr(msg, "model", None), backend=p.backend)
                if msg.stop_reason == "max_tokens":
                    print(f"[llm:{p.backend}] 串流輸出被截斷，改以非串流加倍重試")
                    res = complete(system, user, fallback=fallback, max_tokens=max_tokens * 2, _retry=True, provider=p)
                    res.retried = True
                    yield res
                    return
                if msg.stop_reason == "refusal":
                    raise RuntimeError("模型拒絕回答")
                u = msg.usage
                yield LLMResult(text="".join(b.text for b in msg.content if b.type == "text").strip(), backend=p.backend, model=p.model,
                                input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                                cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0, byok=p.byok)
                return
            final = None
            for item in providers.OpenAICompatible(p).stream(system, [{"role": "user", "content": user}], max_tokens=max_tokens):
                if isinstance(item, providers.ChatResult):
                    final = item
                else:
                    started = True
                    yield item
            if final and final.finish_reason == "length":
                print(f"[llm:{p.backend}] 串流輸出被截斷（max_tokens={max_tokens}），改以非串流加倍重試")
                res = complete(system, user, fallback=fallback, max_tokens=max_tokens * 2, _retry=True, provider=p)
                res.retried = True
                yield res
                return
            if final and final.text:
                yield LLMResult(text=final.text, backend=p.backend, model=p.model, input_tokens=final.input_tokens,
                                output_tokens=final.output_tokens, cache_read_tokens=final.cache_read_tokens, byok=p.byok)
                return
            raise RuntimeError("模型沒有回傳文字")
        except AIFailed:
            raise
        except Exception as e:  # noqa: BLE001
            if not started and attempt < len(RETRY_DELAYS) and is_busy(e):
                delay = RETRY_DELAYS[attempt]
                attempt += 1
                print(f"[llm:{p.backend}] {BUSY_TEXT[busy_kind(e)]}，{delay} 秒後重試（第 {attempt} 次）：{str(e)[:120]}")
                yield Busy(f"{BUSY_TEXT[busy_kind(e)]}，{delay} 秒後自動重試（第 {attempt} 次）…")
                _sleep(delay)
                continue
            _fail(p, e, fallback)                  # 自帶金鑰：丟 AIFailed；站台的 AI：印紀錄後往下走離線版
            break
    text = fallback()
    for i in range(0, len(text), 24):
        yield text[i:i + 24]
    yield LLMResult(text=text, backend="mock")
