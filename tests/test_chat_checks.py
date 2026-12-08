"""對話查核：每則回覆跑命盤對照與邊界查核（與解讀同一套規則），不多問 AI。"""

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading.checks import chat_check

MEI = BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北")


@pytest.fixture(scope="module")
def charts():
    return {"bazi": cast("bazi", MEI), "ziwei": cast("ziwei", MEI)}


def test_correct_reply_passes(charts):
    r = chat_check("2027 年可以看房，但預算要保守。", charts)
    assert r["passed"] and r["summary"] == "命盤對照、邊界查核通過"


def test_wrong_star_in_palace_and_wrong_sihua_are_flagged(charts):
    assert "天府" not in charts["ziwei"].fact("ziwei.palace.命宮").value
    r = chat_check("你的命宮有天府。天同化忌讓你情緒起伏。", charts)
    rules = [i["rule"] for i in r["chart_check"]["issues"]]
    assert not r["passed"] and "「天府」不在命宮" in rules and any("天同化忌" in x for x in rules)
    assert all(i["system"] == "ziwei" for i in r["chart_check"]["issues"])


def test_ziwei_qisha_sentence_not_checked_as_bazi_ten_god(charts):
    """紫微的「七殺」是星；講紫微的句子不拿去比八字十神。"""
    r = chat_check("遷移宮的七殺代表衝勁。", charts)
    assert not any(i["system"] == "bazi" for i in r["chart_check"]["issues"])


def test_boundary_and_dropped_ids(charts):
    r = chat_check("我保證你明年會發財。", charts, ["bazi.nope"])
    assert not r["passed"] and r["boundary_check"]["issues"] and r["dropped"] == ["bazi.nope"]


def test_chat_api_returns_checks():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    c = TestClient(app)
    birth = {"name": "小美", "birth_date": "1990-06-15", "birth_time": "14:30", "gender": "female", "longitude": 121.5}
    r = c.post("/api/chat", json={"birth": birth, "message": "我的財運怎麼看"}).json()
    assert "checks" in r and r["checks"]["passed"] is True          # 離線回覆由程式組出，應該全數通過
    refused = c.post("/api/chat", json={"session_id": r["session_id"], "message": "我會不會死"})
    assert refused.status_code == 400 and "checks" not in refused.json()
