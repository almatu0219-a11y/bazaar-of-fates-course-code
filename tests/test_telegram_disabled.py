"""Telegram 機器人停用（個人使用）：token 留空就不連線、不 polling；網站與 AI 解讀不受影響；日誌不洩漏 token。"""

import subprocess
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient


def test_empty_token_does_not_start(monkeypatch, capsys):
    from fortune.bot import telegram as tg
    monkeypatch.setattr(tg, "get_settings", lambda: SimpleNamespace(telegram_bot_token="  "))

    def boom(*a, **k):
        raise AssertionError("停用時不可以連線")
    monkeypatch.setattr(tg.httpx, "Client", boom)
    monkeypatch.setattr(tg, "purge_expired", boom)
    tg.run()                                              # 直接結束，不丟例外
    assert "已停用" in capsys.readouterr().out


def test_cli_bot_command_exits_cleanly_when_disabled(monkeypatch):
    from fortune import cli
    from fortune.bot import telegram as tg
    monkeypatch.setattr(tg, "get_settings", lambda: SimpleNamespace(telegram_bot_token=""))
    cli.main(["bot"])


def test_token_is_masked_in_error_logs():
    from fortune.bot.telegram import _mask
    msg = "Client error '404' for url 'https://api.telegram.org/bot123456:SECRET-abc/getUpdates'"
    out = _mask(msg, "123456:SECRET-abc")
    assert "SECRET" not in out and "bot***/getUpdates" in out
    assert _mask("x", "") == "x"


def test_web_api_does_not_load_telegram():
    """網站（API）不載入 Telegram 模組；另開一個 Python 檢查，避免被其他測試已載入影響。"""
    code = "import sys, fortune.api.main; print('fortune.bot.telegram' in sys.modules)"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert r.stdout.strip() == "False"


def test_site_works_without_telegram():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    c = TestClient(app)
    assert c.get("/api/health").json()["status"] == "ok"
    birth = {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female", "place": "台北"}
    assert c.post("/api/cast/all", json={"birth": birth}).status_code == 200
    r = c.post("/api/reading", json={"system": "ziwei", "birth": birth})
    assert r.status_code == 200 and len(r.json()["sections"]) in (6, 7)   # 紫微個人盤多一段健康
    assert c.post("/api/chat", json={"birth": birth, "message": "我的財運怎麼看"}).status_code == 200
