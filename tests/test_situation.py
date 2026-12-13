"""現況背景（選填，命主自述）：只附在使用者訊息尾端、不當依據；沒寫就完全不變（使用者 2026-12-11 選 A）。"""
from datetime import date

import pytest

from fortune.birth import BirthInput
from fortune.reading import llm
from fortune.reading import prompt as P
from fortune.reading.report import make_reading

B = BirthInput(birth_date=date(1985, 11, 2), birth_time="10:30", gender="male")
TODAY = date(2026, 12, 11)
SIT = "已婚、做業務第五年，\n\n正在考慮換工作"


def test_block_rules():
    assert P.situation_block(None) == "" and P.situation_block("   ") == ""
    b = P.situation_block(SIT)
    assert "「已婚、做業務第五年， 正在考慮換工作」" in b              # 換行壓成空白
    assert "不是盤面事實" in b and "現況不可當依據" in b and "不可從現況倒推盤面" in b
    assert len(P.clean_situation("字" * 999)) == P.SITUATION_MAX


@pytest.fixture
def seen(monkeypatch):
    got = []
    real = llm.complete

    def spy(sp, up, **kw):
        got.append(up)
        return real(sp, up, **kw)
    monkeypatch.setattr(llm, "complete", spy)
    return got


@pytest.mark.parametrize("system,kw", [("ziwei", {}), ("bazi", {}), ("hecan", {}), ("ziwei", {"period": "2027-03"})])
def test_reading_carries_situation_only_when_given(seen, system, kw):
    r0, _ = make_reading(system, B, today=TODAY, **kw)
    r1, _ = make_reading(system, B, today=TODAY, situation=SIT, **kw)
    assert "命主自述的現況" not in seen[0] and r0.situation == ""
    assert seen[1].startswith(seen[0]) and "命主自述的現況" in seen[1]   # 原本的內容不變，只在尾端加
    assert r1.situation == "已婚、做業務第五年， 正在考慮換工作"
    assert all("已婚" not in e for s in r1.sections for e in s.evidence)


def test_chat_situation_only_this_turn(monkeypatch):
    from fortune.chat import session as S
    seen = {}

    def fake(sess, message, situation=None, cancel=None):
        seen["situation"] = situation
        return {"action": "answer", "reply": "好", "evidence": [], "cards": []}
    monkeypatch.setattr(S, "_llm_reply", fake)
    monkeypatch.setattr(type(S.get_settings()), "llm_ready", property(lambda self: True))
    out = S.chat(None, "我適合換工作嗎", B, situation=SIT)
    assert seen["situation"] == SIT
    assert all("已婚" not in h["content"] for h in S._load(out["session_id"])["history"])   # 不存進對話紀錄


def test_api_accepts_situation():
    from fastapi.testclient import TestClient
    from fortune.api.main import app
    r = TestClient(app).post("/api/reading", json={"system": "ziwei", "birth": B.model_dump(mode="json"), "situation": SIT})
    assert r.status_code == 200 and r.json()["situation"].startswith("已婚")
