"""驗證日誌：某一年盤上的相關依據（只排盤，不呼叫 AI）。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.journal import year_basis

MEI = BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female")
client = TestClient(app)


def test_past_year_uses_that_years_luck():
    r = year_basis(MEI, 2019)
    ids = {i["id"]: i for i in r["items"]}
    assert r["as_of"] == "2019-07-01"
    assert {"bazi.liunian.2019", "bazi.dayun.current", "ziwei.liunian.2019", "ziwei.daxian.current", "ziwei.overlay.2019.sihua"} <= set(ids)
    assert ids["ziwei.daxian.current"]["label"].startswith("2019 年當時大限（實歲 29 歲）")   # 不是今天的歲數；本流派大限用實歲
    assert ids["bazi.dayun.current"]["label"].startswith("2019 年當時")
    assert not any("2020" in i or "liuyue" in i for i in ids)                        # 只要那一年，不要流月
    assert all(not i.startswith("ziwei.health.") or ".2019." in i for i in ids)


def test_future_year_and_health():
    ids = {i["id"] for i in year_basis(MEI, 2027)["items"]}
    assert "ziwei.health.alert.2027.疾厄宮" in ids and "ziwei.liunian.2027" in ids


def test_no_birth_time_only_bazi():
    r = year_basis(BirthInput(name="x", birth_date="1990-06-15"), 2019)
    assert {i["system"] for i in r["items"]} == {"bazi"} and r["notes"]


def test_api_and_bad_year():
    ok = client.post("/api/journal/basis", json={"birth": {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}, "year": 2019})
    assert ok.status_code == 200 and ok.json()["items"]
    for y in (1980, 2200):
        bad = client.post("/api/journal/basis", json={"birth": {"name": "x", "birth_date": "1990-06-15"}, "year": y})
        assert bad.status_code == 400 and bad.json()["error"] == "bad_year"


def test_chat_returns_evidence_contents():
    r = client.post("/api/chat", json={"message": "我明年財運如何？", "birth": {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}}).json()
    facts = {f["id"]: f for f in r["evidence_facts"]}
    assert [f["id"] for f in r["evidence_facts"]] == r["evidence"]
    assert all(f["label"] and f["value"] for f in facts.values())
    assert all("note" in f for f in facts.values())                      # 說明也回傳（大運十神、大限四化在這裡，統計要用）


def test_born_late_in_year_and_no_this_year_tag():
    co = BirthInput(name="測試公司", kind="company", birth_date="2020-10-15", birth_time="09:00", gender="male")
    r = year_basis(co, 2020)
    assert r["as_of"] == "2020-10-15"                                   # 不早於成立日
    ids = {i["id"]: i for i in r["items"]}
    assert ids["bazi.dayun.current"]["value"].startswith("尚未起運")
    assert not any("今年" in i["value"] or "今年" in i["note"] for i in r["items"])
