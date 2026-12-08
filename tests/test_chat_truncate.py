"""對話：思考型模型把 token 用完、回答被截斷時，自動加倍上限重試一次。"""

from fortune.chat import session
from fortune.reading import providers
from fortune.reading.providers import ChatResult, Provider


def test_truncated_chat_reply_retries_with_double_limit(monkeypatch):
    calls = []

    def fake_complete(self, system, messages, *, max_tokens=2500, tools=None):
        calls.append(max_tokens)
        if len(calls) == 1:
            return ChatResult(text="先講結論：2027 年這一年雖然容易", tool_calls=[], raw_message={}, finish_reason="length")
        return ChatResult(text="完整的回答。", tool_calls=[], raw_message={}, finish_reason="stop")

    monkeypatch.setattr(providers.OpenAICompatible, "complete", fake_complete)
    p = Provider("openai", "gemini", "k", "gemini-3.6-flash", "https://example.invalid", "Gemini", byok=True)
    out = session._openai_loop({}, p, "固定", "盤", [{"role": "user", "content": "2027 買房？"}])
    assert out["reply"] == "完整的回答。"
    assert calls == [session.CHAT_MAX_TOKENS, session.CHAT_MAX_TOKENS * 2]
    assert session.CHAT_MAX_TOKENS >= 4000
