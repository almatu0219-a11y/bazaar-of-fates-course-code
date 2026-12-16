"""主題解讀（使用者 2026-12-13）：選一個主題、一個時間，整篇只寫那件事；加「指定年份（流年）」時段。"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.period import parse_period, period_chart
from fortune.reading.keypoints import topic_points
from fortune.reading.persona import load_persona
from fortune.reading.report import make_reading
from fortune.reading.topic_reading import check_topic, sections, system_prompt, user_prompt

TODAY = date(2026, 12, 13)
# 虛構的測試生日（公開 repo，不放真實個案）
B = BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北")


def test_year_period():
    p = parse_period("year:2027", B)
    assert p.year and p.key == "year:2027" and p.group == "liunian"
    bz = period_chart("bazi", B, p)
    assert p.start == date(2027, 2, 4) and "立春" in p.text                       # 八字以立春為界
    assert sum(f.id.startswith("bazi.liuyue.2027.") for f in bz.facts) == 12
    zw = period_chart("ziwei", B, parse_period("流年 2027", B))
    ids = zw.fact_ids()
    assert "ziwei.liunian.2027" in ids and "ziwei.overlay.2027.命宮" in ids     # 問流年：本命、大限、流年三層
    assert not any(i.startswith(("ziwei.liuyue.", "ziwei.layer.")) for i in ids)
    with pytest.raises(ValueError):
        parse_period("year:1980", B)                                              # 早於出生


def test_sections_follow_layers():
    assert [k for k, _ in sections("ziwei", None)] == ["base", "decade", "timing", "advice"]
    assert [k for k, _ in sections("ziwei", parse_period("2027-03"))] == ["decade", "timing", "advice"]   # 流月組沒有本命層
    assert [k for k, _ in sections("bazi", parse_period("2027-03"))] == ["base", "decade", "timing", "advice"]
    assert dict(sections("ziwei", parse_period("daxian:2027")))["timing"] == "十年裡的關鍵年份"


def test_check_topic():
    assert check_topic("ziwei", "health") == "健康"
    with pytest.raises(ValueError):
        check_topic("bazi", "health")                                             # 八字沒有健康判定
    with pytest.raises(ValueError):
        check_topic("meihua", "career")
    with pytest.raises(ValueError):
        check_topic("ziwei", "money")
    # 公司盤：只有營運管理、財務、合作與團隊
    assert check_topic("bazi", "career", "company") == "營運管理" and check_topic("ziwei", "people", "company") == "合作與團隊"
    for t in ("love", "health", "study"):
        with pytest.raises(ValueError):
            check_topic("ziwei", t, "company")
    # 合參：沒有健康；時段只能整體或指定年份
    assert check_topic("hecan", "love") == "感情" and check_topic("hecan", "study", "person", "year:2027") == "學業"
    with pytest.raises(ValueError):
        check_topic("hecan", "health")
    with pytest.raises(ValueError):
        check_topic("hecan", "career", "person", "2027-03")


def test_topic_points():
    zw = cast("ziwei", B, today=TODAY)
    p = topic_points(zw, "love")
    assert p["base"][0].startswith("夫妻宮：") and p["decade"][0].startswith("這十年的大限命宮")
    assert any("忌疊大限忌" in x for x in p["timing"])
    assert all(x.startswith("綜合傾向") for x in topic_points(zw, "health")["timing"][:2])
    per = parse_period("year:2027", B)
    t = topic_points(period_chart("bazi", B, per), "wealth", per)["timing"]
    assert any("較順的月份" in x for x in t) and "None" not in "".join(t)


def test_prompt_is_one_topic():
    per = parse_period("year:2027", B)
    sp = system_prompt(load_persona(), "bazi", "study", per)
    assert "整篇只談學業" in sp and "不限年齡" in sp and "## 天生底子" in sp and "## 這一年的變化" in sp
    chart = period_chart("bazi", B, per)
    up = user_prompt(chart, "study", per, [], None)
    assert "主題：學業" in up and "各段必寫重點" in up and "2027 年流年" in up


def test_mock_readings_pass_checks():
    for system, topic, period in (("ziwei", "career", None), ("ziwei", "health", "year:2027"), ("ziwei", "love", "2027-03"),
                                  ("ziwei", "people", "2027-03-15"), ("ziwei", "study", "daxian:2027"),
                                  ("bazi", "wealth", "2027-03-01~2027-03-20"), ("bazi", "study", None)):
        r, _ = make_reading(system, B, topic=topic, period=period, today=TODAY)
        assert r.topic == topic and r.checks["passed"], (system, topic, period, r.checks)
        assert all(s.direction == "" for s in r.sections)                         # 不判吉凶
        assert "專題" in r.system_zh and r.period_text.startswith(check_topic(system, topic))
        assert bool(r.health) == (topic == "health")


@pytest.fixture
def client():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    return TestClient(app)


def test_api_topic(client):
    b = {"birth_date": "1989-12-24", "birth_time": "02:00", "gender": "female", "longitude": 121.5}
    r = client.post("/api/reading", json={"system": "ziwei", "birth": b, "topic": "career", "period": "year:2027"}).json()
    assert r["topic"] == "career" and [s["key"] for s in r["sections"]] == ["base", "decade", "timing", "advice"]
    assert client.post("/api/reading", json={"system": "bazi", "birth": b, "topic": "health"}).json()["error"] == "topic_unsupported"
    co = dict(b, kind="company")
    assert client.post("/api/reading", json={"system": "ziwei", "birth": co, "topic": "love"}).json()["error"] == "topic_unsupported"
    r = client.post("/api/reading", json={"system": "ziwei", "birth": co, "topic": "wealth"}).json()
    assert r["system_zh"].endswith("財務專題") and r["sections"][-1]["title"] == "經營建議"
    r = client.post("/api/reading", json={"system": "hecan", "birth": b, "topic": "love", "period": "year:2027"}).json()
    assert r["system"] == "hecan" and r["topic"] == "love" and r["checks"]["passed"]
    assert client.post("/api/reading", json={"system": "hecan", "birth": b, "topic": "love", "period": "2027-03"}).json()["error"] == "topic_unsupported"
    assert client.post("/api/reading", json={"system": "hecan", "birth": b, "period": "year:2027"}).json()["error"] == "period_unsupported"
    with client.stream("POST", "/api/reading/stream", json={"system": "bazi", "birth": b, "topic": "love"}) as resp:
        body = "".join(resp.iter_text())
    assert "event: done" in body and "感情專題" in body


C = BirthInput(name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北", kind="company")


def test_company_topics():
    for system, topic, period in (("bazi", "career", None), ("ziwei", "people", "2027-03"), ("ziwei", "wealth", "daxian:2027"),
                                  ("bazi", "wealth", "year:2027")):
        r, _ = make_reading(system, C, topic=topic, period=period, today=TODAY)
        assert r.checks["passed"] and r.sections[-1].title == "經營建議", (system, topic, period)
        assert r.sections[0].title in ("公司的底子", "這段時間的大背景")
    sp = system_prompt(load_persona(), "ziwei", "people", None, "company")
    assert "公司" in sp and "夫妻宮（合作對象" in sp
    zw = cast("ziwei", C, today=TODAY)
    assert topic_points(zw, "people")["base"][0].startswith("夫妻宮：")             # 公司的合作看夫妻宮


def test_hecan_topics():
    for birth, topic, period in ((B, "love", None), (B, "study", "year:2027"), (C, "wealth", None), (C, "people", "year:2027")):
        r, _ = make_reading("hecan", birth, topic=topic, period=period, today=TODAY)
        assert r.system == "hecan" and r.topic == topic and r.checks["passed"], (topic, period, r.checks)
        assert [len(s.parts) for s in r.sections] == [3, 3, 3, 1]                  # 前三段八字、紫微、合參；建議段只有合參
        assert all(s.direction == "" for s in r.sections)


def test_brief_only_timing():
    """使用者 2026-12-13：「只看時段變化」只寫變化與建議；原因從哪裡來的重點移到變化段；盤面不變。"""
    from fortune.reading.keypoints import topic_block
    assert [k for k, _ in sections("ziwei", None, "person", True)] == ["timing", "advice"]
    assert [k for k, _ in sections("ziwei", parse_period("2027-03"), "person", True)] == ["timing", "advice"]
    zw = cast("ziwei", B, today=TODAY)
    kp = topic_block(zw, "wealth", sections("ziwei", None, "person", True))
    assert "天生底子" not in kp and "飛忌" in kp and ("起因與動力" in kp or "牽到" in kp)   # 破財的前因後果還在（書中說明優先，2026-12-16）
    sp = system_prompt(load_persona(), "ziwei", "wealth", None, "person", True)
    assert "只看時段變化" in sp and "800–1200" in sp and "## 天生底子" not in sp
    for system, period in (("ziwei", "2027-03"), ("bazi", "2027-03-15"), ("hecan", None)):
        r, chart = make_reading(system, B, topic="wealth", period=period, today=TODAY, brief=True)
        assert [s.key for s in r.sections] == ["timing", "advice"] and r.checks["passed"], (system, period)
        assert r.period_text.endswith("・只看變化")
    full, c1 = make_reading("ziwei", B, topic="wealth", period="2027-03", today=TODAY)
    brief, c2 = make_reading("ziwei", B, topic="wealth", period="2027-03", today=TODAY, brief=True)
    assert c1.fact_ids() == c2.fact_ids()                                          # 排盤、給 AI 的盤面完全一樣


def test_health_topic_has_no_advice_section():
    """使用者 2026-12-15：健康只寫要注意的部分，不寫保養方法或建議。"""
    from fortune.reading import prompt as P
    from fortune.reading.topic_reading import HEALTH_ADVICE_TITLE, output_format, sections as tsec
    assert [t for k, t in tsec("ziwei", None, "person", topic="health")][-1] == HEALTH_ADVICE_TITLE
    assert [t for k, t in tsec("ziwei", None, "person", topic="career")][-1] == "具體建議"
    of = output_format("ziwei", None, "person", topic="health")
    assert "具體建議" not in of and "不寫保養方法" in of
    assert "怎麼保養" not in P.HEALTH_RULE and "怎麼保養" not in P.CHAT_HEALTH_RULE and "定期檢查" not in P.HEALTH_RULE
