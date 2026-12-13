"""模型太忙（503／429）自動重試：最多 2 次、只在還沒吐字前；金鑰錯不重試。驗證改成淺思考、等 45 秒，只是慢不算不能用。"""

import httpx
import pytest
from fastapi.testclient import TestClient

from fortune.reading import llm, providers
from tests.test_providers import FakeServer

MEI = {"name": "小美", "birth_date": "1990-06-15", "birth_time": "14:30", "gender": "female", "longitude": 121.5}
DS = {"backend": "deepseek", "api_key": "sk-test"}


class BusyFirst(FakeServer):
    """前 busy 次 POST 回 503（或指定狀態碼），之後照 FakeServer 回正常內容。"""

    def __init__(self, busy: int, status: int = 503):
        super().__init__()
        self.busy, self.status, self.posts = busy, status, 0

    def handler(self, request):
        if request.method == "POST":
            self.posts += 1
            if self.posts <= self.busy:
                return httpx.Response(self.status, json={"error": {"message": "The model is overloaded."}})
        return super().handler(request)


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    waits = []
    monkeypatch.setattr(llm, "_sleep", waits.append)
    return waits


def _use(monkeypatch, srv):
    monkeypatch.setattr(providers, "_transport_factory", lambda: httpx.MockTransport(srv.handler))


@pytest.fixture
def client():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    return TestClient(app)


def test_reading_retries_when_busy(monkeypatch, client, no_wait):
    srv = BusyFirst(2)
    _use(monkeypatch, srv)
    r = client.post("/api/reading", json={"system": "bazi", "birth": MEI, "llm": DS})
    assert r.status_code == 200 and r.json()["backend"] == "deepseek"
    assert no_wait == [3, 8] and srv.posts == 3


def test_gives_up_after_two_retries(monkeypatch, client, no_wait):
    _use(monkeypatch, BusyFirst(9))
    r = client.post("/api/reading", json={"system": "bazi", "birth": MEI, "llm": DS})
    assert r.status_code == 502 and "太忙" in r.json()["message"] and no_wait == [3, 8]


def test_no_retry_for_bad_key(monkeypatch, client, no_wait):
    _use(monkeypatch, BusyFirst(9, status=401))
    assert client.post("/api/reading", json={"system": "bazi", "birth": MEI, "llm": DS}).status_code == 502
    assert no_wait == []


def test_stream_shows_status_then_reading(monkeypatch, client):
    _use(monkeypatch, BusyFirst(1))
    r = client.post("/api/reading/stream", json={"system": "bazi", "birth": MEI, "llm": DS})
    assert "event: status" in r.text and "自動重試" in r.text and "event: done" in r.text and "event: error" not in r.text


def test_chat_retries(monkeypatch, client, no_wait):
    _use(monkeypatch, BusyFirst(1))
    r = client.post("/api/chat", json={"message": "2027 年適合換工作嗎？", "birth": MEI, "llm": DS})
    assert r.status_code == 200 and r.json().get("backend") == "deepseek" and no_wait == [3]


def test_verify_probe_is_light_and_slow_is_not_broken(monkeypatch, client):
    srv = FakeServer()
    _use(monkeypatch, srv)
    assert client.post("/api/llm/models", json={"backend": "gemini", "api_key": "k"}).json()["ok"]
    probe = [x["body"] for x in srv.requests if x["body"]][-1]
    assert probe["max_tokens"] == providers.VERIFY_MAX_TOKENS and probe["reasoning_effort"] == "low"

    def slow(request):
        if request.method == "GET":
            return srv.handler(request)
        raise httpx.ReadTimeout("The read operation timed out")
    monkeypatch.setattr(providers, "_transport_factory", lambda: httpx.MockTransport(slow))
    r = client.post("/api/llm/models", json={"backend": "gemini", "api_key": "k"}).json()
    assert not r["ok"] and r["slow"] and r["models"]


def test_verify_retries_without_thinking_param_on_400(monkeypatch, client):
    srv = FakeServer()

    def old_model(request):
        if request.method == "POST" and b"reasoning_effort" in request.content:
            return httpx.Response(400, json={"error": {"message": "thinking is not supported"}})
        return srv.handler(request)
    monkeypatch.setattr(providers, "_transport_factory", lambda: httpx.MockTransport(old_model))
    assert client.post("/api/llm/models", json={"backend": "gemini", "api_key": "k"}).json()["ok"]


def test_stream_closes_upstream_when_client_stops():
    """使用者 2026-12-13：按「停止解讀」（連線中斷）時，要立刻關掉往模型的串流，不再計費。"""
    import anyio
    from fortune.api.main import _close_on_disconnect
    log = []

    def upstream():
        try:
            for i in range(100):
                log.append(i)
                yield f"字{i}"
        finally:
            log.append("closed")

    async def main():
        agen = _close_on_disconnect(upstream())
        got = [await agen.__anext__() for _ in range(3)]
        await agen.aclose()                       # _ClosingStream 在連線中斷時會這樣做
        return got

    assert anyio.run(main) == ["字0", "字1", "字2"]
    assert log[-1] == "closed" and len(log) <= 5
