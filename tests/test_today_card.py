"""今日卡片（使用者 2027-01-01）：程式算、不叫 AI；AI 白話選用。"""
from datetime import date

from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.reading import today as T

B = {"birth_date": "1989-12-24", "birth_time": "08:10", "gender": "female"}


def test_card_parts():
    d = T.card(BirthInput(**B), date(2027, 1, 2))
    assert d["bazi"]["grade"] in ("較順", "平", "要留意")
    assert d["bazi"]["color"] and d["bazi"]["color"][0]["colors"] == T.COLOR[d["bazi"]["color"][0]["element"]]
    zw = d["ziwei"]
    assert zw["focus"]["area"] == T.AREA[zw["focus"]["palace"]]
    assert len(zw["good"]) == 3 and zw["bad"]["hua"] == "化忌"
    assert all(g["area"] == T.AREA[g["palace"]] for g in zw["good"])
    assert zw["bad"]["trait"] and "＝" in zw["bad"]["trait"]           # 星曜特性
    text = "\n".join(T.lines(d))
    assert "今天整體" in text and "要留意" in text and "穿搭顏色" in text


def test_card_without_time_and_company():
    d = T.card(BirthInput(birth_date="1989-12-24", gender="female"), date(2027, 1, 2))
    assert d["ziwei"] is None and d["ziwei_error"] == "紫微需要出生時辰" and d["bazi"]["grade"]
    c = T.card(BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", kind="company"), date(2027, 1, 2))
    assert c["ziwei"]["focus"]["area"] == T.AREA_COMPANY[c["ziwei"]["focus"]["palace"]]


def test_api_today_and_ai(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    c = TestClient(app)
    r = c.post("/api/today", json={"birth": B, "date": "2027-01-02"})
    assert r.status_code == 200 and r.json()["lines"]
    assert c.post("/api/today", json={"birth": B, "date": "1985-01-01"}).status_code == 400
    r = c.post("/api/today/ai", json={"birth": B, "date": "2027-01-02", "day_word": "明天"})
    assert r.status_code == 200 and r.json()["text"]
    assert "缺點直接說" in T.AI_SYSTEM and "不可加入清單裡沒有的判斷" in T.AI_SYSTEM


def test_api_cards_full_for_card_tab():
    """知識卡分頁（使用者 2027-01-01）：full=1 一次給全文；不帶照舊只給清單。"""
    c = TestClient(app)
    short = c.get("/api/cards").json()
    full = c.get("/api/cards?full=1").json()
    assert len(short) == len(full) > 200
    assert "body" not in short[0] and {"keywords", "body", "sections", "source"} <= set(full[0])
    lucun = next(x for x in full if x["id"] == "fuxing.lucun")
    assert "羊陀夾命" in lucun["body"]
