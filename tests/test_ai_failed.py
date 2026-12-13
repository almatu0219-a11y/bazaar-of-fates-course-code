"""自帶金鑰的 AI 呼叫失敗：不默默換成離線版，回 ai_failed 與白話原因（金鑰遮掉）、不扣次數；站台自己的 AI 失敗仍退回離線版。
另：說明判定規則的句子（「判定規則：…傷官見官與否」）不算宣稱盤上有那個十神。"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.reading import llm

MEI = {"birth_date": "1990-06-15", "birth_time": "14:30", "gender": "female", "longitude": 121.5}
# 連不上的本機埠：一定失敗，而且很快
BAD = {"backend": "openai_compatible", "base_url": "http://127.0.0.1:9/v1", "api_key": "sk-secret-123", "model": "x"}


@pytest.fixture
def client():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    return TestClient(app)


def test_reading_reports_failure_and_refunds(client):
    before = client.get("/api/usage").json()["total_readings"]
    r = client.post("/api/reading", json={"system": "bazi", "birth": MEI, "llm": BAD})
    assert r.status_code == 502 and r.json()["error"] == "ai_failed"
    assert "AI 這次沒有回應成功" in r.json()["message"] and "sk-secret-123" not in r.text
    assert client.get("/api/usage").json()["total_readings"] == before          # 失敗不扣次數


def test_stream_reports_failure(client):
    r = client.post("/api/reading/stream", json={"system": "ziwei", "birth": MEI, "llm": BAD})
    assert "event: error" in r.text and "ai_failed" in r.text and "離線示範" not in r.text and "sk-secret-123" not in r.text


def test_chat_and_synastry_report_failure(client):
    r = client.post("/api/chat", json={"message": "今年工作運如何？", "birth": MEI, "llm": BAD})
    assert r.status_code == 502 and r.json()["error"] == "ai_failed"
    r = client.post("/api/synastry", json={"a": MEI, "b": {**MEI, "birth_date": "1988-03-02", "gender": "male"}, "llm": BAD})
    assert r.status_code == 502 and r.json()["error"] == "ai_failed"


def test_site_ai_failure_still_falls_back(monkeypatch):
    from fortune.reading import providers
    site = providers.Provider("openai", "openai_compatible", "k", "x", "http://127.0.0.1:9/v1", "測試")
    monkeypatch.setattr(providers, "resolve", lambda: site)
    res = llm.complete("s", "u", fallback=lambda: "離線內容")
    assert res.backend == "mock" and res.text == "離線內容"


def test_explain_failure_masks_key():
    class P:
        api_key = "sk-abc"
    msg = llm.explain_failure(RuntimeError("429 quota exceeded for key sk-abc"), P())
    assert msg.startswith("【額度用完】免費額度這一分鐘") and "sk-abc" not in msg


def test_busy_kinds():
    """使用者 2026-12-13：分清楚「額度用完」和「Google 太忙」；今天額度用完不重試。"""
    day = RuntimeError("429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    minute = RuntimeError("429 Quota exceeded quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
    busy = RuntimeError("503 The model is overloaded. Please try again later. UNAVAILABLE")
    assert [llm.busy_kind(x) for x in (day, minute, busy)] == ["quota_day", "quota", "busy"]
    assert not llm.is_busy(day) and llm.is_busy(minute) and llm.is_busy(busy)
    assert "下午 3～4 點重置" in llm.explain_failure(day) and "付費金鑰" in llm.explain_failure(day)
    assert llm.explain_failure(busy).startswith("【Google 太忙】") and "不是你的額度問題" in llm.explain_failure(busy)
    assert llm.busy_kind(RuntimeError("401 invalid api key")) == ""


def test_rule_sentence_not_flagged(mei):
    from fortune.chart import cast
    from fortune.reading.checks import chart_check
    from fortune.reading.report import Reading, Section
    from fortune.reading.sections import SECTIONS
    c = cast("bazi", mei, today=date(2026, 12, 6))                       # 小美命中沒有正官

    def rd(t):
        secs = [Section(key=k, title=t2, text=t if k == "career" else "略。", evidence=["bazi.day_master"], cards=[]) for k, t2 in SECTIONS]
        return Reading(system="bazi", system_zh=c.system_zh, subject=c.subject, persona="測", sections=secs, disclaimer="")
    assert chart_check(rd("整體順勢；判定規則：依正官、七殺是否在命中出現，及傷官見官與否。"), c)["ok"]
    assert not chart_check(rd("你的月柱是正官，所以適合公職。"), c)["ok"]      # 真的在講盤上有正官，照樣抓


def test_payment_required():
    msg = llm.explain_failure(RuntimeError("Client error '402 Payment Required' for url 'https://example'"))
    assert msg.startswith("【需要付款】") and "加值" in msg
