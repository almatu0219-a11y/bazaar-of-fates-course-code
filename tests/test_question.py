"""問事（占事）：用問事當下起卦，只能用梅花、小六壬、大六壬；梅花六段換成占事說法、吉凶規則不變；越界問題婉拒、不扣用量。"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.chart import QuestionDivinationOnly, cast
from fortune.reading.persona import load_persona
from fortune.reading.prompt import QUESTION_RULE, system_prompt, user_prompt
from fortune.reading.report import make_reading
from fortune.reading.sections import QUESTION_MEIHUA, SECTIONS, directions, sections_for

TODAY = date(2026, 12, 6)
Q = {"kind": "question", "birth_date": "2026-12-06", "birth_time": "15:20", "place": "台北"}
ASK = "下個月跟客戶簽約順不順？"


@pytest.fixture
def client():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    return TestClient(app)


def test_kind_question():
    b = BirthInput(**{**Q, "kind": "問事"})
    assert b.is_question and b.label().startswith("問事・2026-12-06 15:20")
    with pytest.raises(QuestionDivinationOnly):
        cast("bazi", b)


@pytest.mark.parametrize("system", ["meihua", "xiaoliuren", "liuren"])
def test_question_reading_each_method(system):
    r, chart = make_reading(system, BirthInput(**Q), focus=ASK, today=TODAY)
    assert r.checks["passed"], r.checks
    assert len(r.sections) == 6


def test_meihua_question_sections_same_rules():
    q = cast("meihua", BirthInput(**Q), today=TODAY)
    natal = cast("meihua", BirthInput(**{**Q, "kind": "person"}), today=TODAY)
    assert sections_for("meihua", "question") == QUESTION_MEIHUA and sections_for("meihua") == SECTIONS
    dq, dn = directions(q), directions(natal)
    assert [d.direction for d in dq] == [d.direction for d in dn]                  # 吉凶規則不變，只換說法
    assert dq[2].reason.startswith("過程看互卦") and dn[2].reason.startswith("事業看互卦")
    r, _ = make_reading("meihua", BirthInput(**Q), focus=ASK, today=TODAY)
    assert [s.title for s in r.sections] == [t for _, t in QUESTION_MEIHUA]
    text = " ".join(s.text for s in r.sections)
    assert "結果看變卦" in text and "財運看變卦" not in text


def test_prompt_mentions_the_question():
    p = load_persona()
    assert QUESTION_RULE in system_prompt(p, "meihua", "question") and QUESTION_RULE not in system_prompt(p, "meihua")
    from fortune.knowledge.store import select_cards
    c = cast("liuren", BirthInput(**Q), today=TODAY)
    assert f"所問之事：{ASK}" in user_prompt(c, select_cards(c), directions(c), ASK)


def test_api(client):
    assert client.post("/api/cast", json={"system": "bazi", "birth": Q}).json()["error"] == "question_divination_only"
    r = client.post("/api/reading", json={"system": "meihua", "birth": Q, "focus": ASK})
    assert r.status_code == 200 and r.json()["sections"][4]["title"] == "結果（變卦）"
    before = client.get("/api/usage").json()
    r = client.post("/api/reading", json={"system": "xiaoliuren", "birth": Q, "focus": "我幾歲會死？"})
    assert r.status_code == 400 and r.json()["error"] == "refused" and "1925" in r.json()["reply"]
    assert client.get("/api/usage").json() == before                               # 婉拒在扣用量之前
    # 一般解讀（不是問事）的「想問的重點」照舊不檢查，行為不變
    natal = {"birth_date": "1990-06-15", "birth_time": "14:30", "gender": "female", "longitude": 121.5}
    assert client.post("/api/reading", json={"system": "bazi", "birth": natal, "focus": "今年適合投資嗎？"}).status_code == 200
