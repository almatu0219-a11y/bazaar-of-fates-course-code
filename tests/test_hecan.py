"""八字＋紫微合參解讀：兩邊各自判讀、程式判定一致／部分一致／分歧、分小段查核。"""
from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading import hecan as H
from fortune.reading.checks import hecan_checks
from fortune.reading.persona import load_persona
from fortune.reading.report import make_reading
from fortune.reading.sections import directions

TODAY = date(2026, 12, 9)
MEI = BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female")
client = TestClient(app)


@pytest.fixture(scope="module")
def charts():
    return cast("bazi", MEI, today=TODAY), cast("ziwei", MEI, today=TODAY)


def test_agreement():
    assert H.agreement("吉", "吉") == "一致" and H.agreement("平", "平") == "一致"
    assert H.agreement("吉", "凶") == "分歧" and H.agreement("凶", "吉") == "分歧"
    assert H.agreement("吉", "平") == "部分一致" and H.agreement("平", "凶") == "部分一致"


def test_offline_reading(charts):
    bz, zw = charts
    r, _ = make_reading("hecan", MEI, today=TODAY)
    assert r.system == "hecan" and r.system_zh == "八字＋紫微合參"
    assert [s.title for s in r.sections] == ["總論", "性格", "事業", "感情", "財運", "流年"]
    db, dz = {d.key: d.direction for d in directions(bz)}, {d.key: d.direction for d in directions(zw)}
    for s in r.sections:
        assert s.directions == {"bazi": db[s.key], "ziwei": dz[s.key]}          # 方向由程式判定
        assert s.agreement == H.agreement(db[s.key], dz[s.key])
        assert [p["key"] for p in s.parts] == ["bazi", "ziwei", "hecan"]
        assert all(e.startswith("bazi.") for e in s.parts[0]["evidence"]) and all(e.startswith("ziwei.") for e in s.parts[1]["evidence"])
    assert r.checks["passed"], r.checks
    assert r.health                                                               # 完整解讀附紫微健康提醒


AI_TEXT = """## **總論**
八字方向：平
紫微方向：吉
合參：部分一致
**八字看法**
日主辛金身弱，目前大運平穩。
依據：bazi.day_master, bazi.strength
### 紫微看法：
命宮太陽太陰同宮，太陽落陷、太陰入廟。
依據：ziwei.palace.命宮, ziwei.bright.太陽
### 合參
八字持平、紫微偏吉，一邊較明確。七殺的力量要留意。
依據：bazi.strength, ziwei.palace.命宮
知識卡：無
"""


def test_parse_tolerant_and_missing(charts):
    bz, zw = charts
    db, dz = directions(bz), directions(zw)
    secs = H.parse(AI_TEXT, db, dz, "person")
    s = secs[0]
    assert [p["text"][:4] for p in s.parts] == ["日主辛金", "命宮太陽", "八字持平"]
    assert s.parts[1]["evidence"] == ["ziwei.palace.命宮", "ziwei.bright.太陽"]
    assert "缺漏" in secs[1].text                                                  # 沒寫的段落標缺漏


def _checks(charts, text):
    from fortune.reading.report import Reading
    bz, zw = charts
    secs = H.parse(text, directions(bz), directions(zw), "person")
    return hecan_checks(Reading(system="hecan", system_zh="", subject="", persona="", disclaimer="", sections=secs), bz, zw)


def test_check_bare_qisha_in_hecan_part(charts):
    rules = [i["rule"] for i in _checks(charts, AI_TEXT)["chart_check"]["issues"]]
    assert any("（合參）「七殺」要寫明" in r for r in rules)


def test_check_cross_terms_and_citation(charts):
    text = AI_TEXT.replace("日主辛金身弱，目前大運平穩。", "日主辛金身弱，命宮見七殺星，化忌入疾厄宮。") \
                  .replace("命宮太陽太陰同宮", "命宮太陽太陰同宮，偏財透出") \
                  .replace("依據：bazi.day_master, bazi.strength", "依據：bazi.day_master, ziwei.palace.命宮") \
                  .replace("七殺的力量", "十神七殺的力量")
    c = _checks(charts, text)
    rules = [i["rule"] for i in c["chart_check"]["issues"]]
    assert any("（八字看法）出現紫微的用語" in r for r in rules)
    assert any("（紫微看法）出現八字的用語「偏財」" in r for r in rules)
    assert not any("七殺」要寫明" in r for r in rules)
    cit = [i["rule"] for i in c["citation_check"]["issues"]]
    assert any("（八字看法）只能引用八字的依據" in r for r in cit)


def test_check_brightness_in_ziwei_part(charts):
    text = AI_TEXT.replace("太陽落陷、太陰入廟", "太陽廟旺")
    rules = [i["rule"] for i in _checks(charts, text)["chart_check"]["issues"]]
    assert any("（紫微看法）「太陽」依本站亮度表是陷" in r for r in rules)


def test_prompt_rules(charts):
    bz, zw = charts
    sp = H.system_prompt(load_persona("personal"), "person")
    for must in ("十神七殺", "七殺星", "分歧", "### 八字看法", "### 合參", "廟旺利陷只論太陽、太陰"):
        assert must in sp
    up = H.user_prompt(bz, zw, [], directions(bz), directions(zw), "明年買房？")
    assert "八字盤面事實" in up and "紫微盤面事實" in up and "八字重點：" in up and "紫微重點：" in up and "明年買房" in up
    assert "合參：一致" not in up and "合參：分歧" not in up and "合參：部分一致" not in up   # 不判吉凶：沒有一致／分歧
    assert H.max_tokens() >= 24000


def test_company():
    co = BirthInput(name="某公司", kind="company", birth_date="2010-03-01", birth_time="09:00", gender="male")
    r, _ = make_reading("hecan", co, today=TODAY)
    assert [s.title for s in r.sections][1] == "經營體質" and not r.health and r.checks["passed"]


def test_api_no_time_and_consistency():
    body = {"system": "hecan", "birth": {"name": "x", "birth_date": "1990-06-15"}}
    r = client.post("/api/reading", json=body)
    assert r.status_code == 422 and r.json()["error"] == "hecan_needs_time" and "單獨解八字" in r.json()["message"]
    r = client.post("/api/consistency", json={**body, "runs": 3})
    assert r.status_code == 422 and r.json()["error"] == "hecan_unsupported"
    ok = client.post("/api/reading", json={"system": "hecan", "birth": {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}})
    assert ok.status_code == 200 and ok.json()["sections"][0]["parts"]
