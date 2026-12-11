"""合盤對話（使用者 2026-12-11）：對方的事實 id 加 B.、和命主分開；帶合盤比對；不給對方的健康；查核兩張盤都對不上才算。"""
from datetime import date

import pytest

from fortune.birth import BirthInput
from fortune.chat import session as S

A = BirthInput(birth_date=date(1985, 11, 2), birth_time="10:30", gender="male")
B = BirthInput(birth_date=date(1988, 3, 2), birth_time="14:00", gender="female")


def test_partner_session_facts_and_rules():
    sess = S.start_session(A, partner=B)
    block = S._facts_block(sess)
    assert "[bazi.day_master]" in block and "[B.bazi.day_master]" in block
    assert "合盤比對（程式算好；甲方＝命主，乙方＝對方）" in block
    assert "[B.ziwei.health." not in block                                      # 不給對方的健康
    fixed, _ = S._chat_system(sess, S.load_persona())
    assert "這是合盤對話" in fixed and "不判合不合" in fixed


def test_single_session_unchanged():
    sess = S.start_session(A)
    assert "partner" not in sess and "B." not in S._facts_block(sess)
    fixed, _ = S._chat_system(sess, S.load_persona())
    assert "這是合盤對話" not in fixed


def test_partner_ids_kept_apart():
    text, ev, _ = S._strip_ids("兩人很合拍。\n依據：bazi.day_master, B.bazi.day_master, B.ziwei.palace.命宮")
    assert ev == ["bazi.day_master", "B.bazi.day_master", "B.ziwei.palace.命宮"] and "依據" not in text


def test_partner_chat_offline_and_evidence():
    out = S.chat(None, "我們兩個相處要注意什麼", A, partner=B)
    assert out["evidence"] == ["bazi.day_master", "B.bazi.day_master"]
    assert {e["id"] for e in out["evidence_facts"]} == set(out["evidence"])
    assert next(e for e in out["evidence_facts"] if e["id"].startswith("B."))["label"].startswith("對方・")
    assert "partner" in out["chart_summary"]
    out2 = S.chat(out["session_id"], "我們合不合")                                  # 之後只靠 session_id
    assert out2["topic"] == "synastry"


def test_check_ignores_sentences_true_for_partner(monkeypatch):
    sess = S.start_session(A, partner=B)
    calls = []
    real = S.__dict__.get("chat_check")
    from fortune.reading import checks as K
    def fake(text, charts, dropped=None):
        calls.append(set(charts))
        mine = "ziwei" in charts and charts["ziwei"].subject == S._charts(sess)["ziwei"].subject and len(calls) == 1
        issue = [{"sentence": "對方命宮是太陽", "system": "ziwei"}] if mine else []
        return {"passed": not issue, "chart_check": {"ok": not issue, "issues": issue}, "boundary_check": {"ok": True}, "dropped": [], "summary": ""}
    monkeypatch.setattr(K, "chat_check", fake)
    monkeypatch.setattr(S, "_mock_reply", lambda sess, m: {"action": "answer", "reply": "對方命宮是太陽", "evidence": [], "cards": []})
    out = S.chat(sess["id"], "對方的個性")
    assert out["checks"]["chart_check"]["issues"] == [] and out["checks"]["passed"]


def test_api_partner(client=None):
    from fastapi.testclient import TestClient
    from fortune.api.main import app
    r = TestClient(app).post("/api/chat", json={"birth": A.model_dump(mode="json"), "partner": B.model_dump(mode="json"), "message": "我們合不合"})
    assert r.status_code == 200 and r.json()["topic"] == "synastry"
