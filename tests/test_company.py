"""公司命盤（八字；紫微另見 test_company_ziwei.py）：六段換成經營角度、公司專用知識卡、八字紫微以外的系統擋下；個人盤完全不受影響。"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from fortune.birth import BirthInput
from fortune.chart import CompanyBaziOnly, cast
from fortune.knowledge.store import load_cards, select_cards
from fortune.reading.persona import load_persona
from fortune.reading.prompt import COMPANY_RULE, system_prompt
from fortune.reading.report import make_reading
from fortune.reading.sections import COMPANY_SECTIONS, SECTIONS, ZIWEI_PERSON, directions, sections_for

TODAY = date(2026, 12, 6)
CO = {"kind": "company", "name": "測試公司", "birth_date": "2015-03-02", "shichen": "巳", "gender": "male", "place": "台北"}


@pytest.fixture
def client():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    return TestClient(app)


def test_kind_field():
    assert BirthInput(birth_date="1990-06-15").kind == "person"              # 舊資料沒有 kind＝個人
    co = BirthInput(birth_date="2015-03-02", kind="公司")
    assert co.is_company and co.label().startswith("公司・")
    with pytest.raises(ValidationError):
        BirthInput(birth_date="2015-03-02", kind="團體")


def test_company_reading_uses_business_sections_and_cards():
    r, chart = make_reading("bazi", BirthInput(**CO), today=TODAY)
    assert [s.title for s in r.sections] == [t for _, t in COMPANY_SECTIONS]
    assert r.checks["passed"], r.checks
    used = {c for s in r.sections for c in s.cards}
    assert any(c.startswith("qiye.") for c in used)
    assert not any(c.startswith("shishen.") for c in used)                    # 十神一律引用公司版的卡
    love = next(d for d in directions(chart) if d.key == "love")
    assert "公司盤" in love.reason and "合夥" in love.reason


def test_person_charts_unchanged(mei):
    persona = load_persona()
    assert system_prompt(persona, "bazi") == system_prompt(persona, "bazi", "person")
    assert COMPANY_RULE not in system_prompt(persona, "bazi") and COMPANY_RULE in system_prompt(persona, "bazi", "company")
    assert sections_for("bazi") == SECTIONS and sections_for("ziwei") == ZIWEI_PERSON and sections_for("meihua", "company") != COMPANY_SECTIONS
    c = cast("bazi", mei, today=TODAY)
    assert not any(x.id.startswith("qiye.") for x in select_cards(c))         # 個人盤挑不到公司卡
    assert "通論" in next(d for d in directions(c) if d.key == "love").reason


def test_company_cards():
    qiye = {k: c for k, c in load_cards().items() if k.startswith("qiye.") and not k.startswith("qiye.gong.")}
    assert len(qiye) == 10
    assert all(c.kind == "company" and c.system == "bazi" and {"意義", "正面", "負面", "出處"} <= set(c.sections) for c in qiye.values())
    assert {c.keywords[0] for c in qiye.values()} == {"比肩", "劫財", "食神", "傷官", "偏財", "正財", "七殺", "正官", "偏印", "正印"}


def test_other_systems_blocked():
    for system in ("meihua", "xiaoliuren", "liuren"):
        with pytest.raises(CompanyBaziOnly):
            cast(system, BirthInput(**CO))


def test_api(client):
    r = client.post("/api/cast", json={"system": "meihua", "birth": CO})
    assert r.status_code == 422 and r.json()["error"] == "company_bazi_only"
    allc = client.post("/api/cast/all", json={"birth": CO}).json()
    assert allc["bazi"]["subject"].startswith("測試公司") and allc["company_only"]
    assert allc["ziwei"]["subject"].startswith("測試公司")                     # 公司盤也排紫微
    assert "astrology" not in allc and "xingming" not in allc and allc["xiaoliuren"] is None and allc["meihua"] is None
    before = client.get("/api/usage").json()
    assert client.post("/api/reading", json={"system": "meihua", "birth": CO}).status_code == 422
    assert client.get("/api/usage").json() == before                         # 擋在扣用量之前
    r = client.post("/api/reading", json={"system": "bazi", "birth": CO}).json()
    assert [s["title"] for s in r["sections"]][1] == "經營體質"


def test_chat_company():
    from fortune.chat.session import _chat_system, start_session
    sess = start_session(BirthInput(**CO), today=TODAY)
    assert list(sess["charts"]) == ["bazi", "ziwei"]                          # 公司對話也帶紫微盤
    assert COMPANY_RULE in _chat_system(sess, load_persona())[0]
