"""幾點做什麼比較好（個人流時）與十二時辰宜忌（通用黃曆），2027-01-02 使用者同意。只用合成測試盤。"""
from datetime import date

from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.calendar import month as CM
from fortune.reading import today as T
from fortune.school import resolve

client = TestClient(app)
B = BirthInput(birth_date="1983-02-15", birth_time="14:00", gender="male")


def test_hour_pillars_and_late_zi():
    r = T.hours(B, date(2027, 1, 2))            # 辛巳日：子時戊子；晚子換日→隔天壬午日，庚子時
    names = [h["name"] for h in r["hours"]]
    assert names[0] == "早子時" and names[-1] == "晚子時" and len(names) == 13
    assert r["hours"][0]["gz"] == "戊子" and r["hours"][-1]["gz"] == "庚子"
    assert {h["grade"] for h in r["hours"]} <= {"較順", "平", "要留意"}
    assert len(r["best"]) <= 3 and all(next(h for h in r["hours"] if h["name"] == n)["grade"] == "較順" for n in r["best"])


def test_hours_ziwei_layer_and_three_layer_rule():
    r = T.hours(B, date(2027, 1, 2))
    goods = [h["good"] for h in r["hours"] if h["good"]]
    assert goods and all(g["hua"] == "化祿" and g["area"] for g in goods)
    assert all(h["bad"]["hua"] == "化忌" for h in r["hours"] if h["bad"])


def test_hours_without_birth_time_only_bazi():
    r = T.hours(BirthInput(birth_date="1983-02-15", gender="male"), date(2027, 1, 2))
    assert r["ziwei_error"] and all(h["good"] is None and h["bad"] is None for h in r["hours"])


def test_same_day_late_zi_school_keeps_day():
    sch = resolve()
    sch2 = sch.model_copy(update={"bazi": sch.bazi.model_copy(update={"late_zi": "same_day"})})
    r = T.hours(B, date(2027, 1, 2), sch2)
    assert r["hours"][-1]["gz"] == "庚子"          # 時干兩派都依隔日日干起


def test_hours_almanac():
    hs = CM.day_hours_almanac(date(2027, 1, 2))
    assert len(hs) == 13 and hs[0]["name"] == "早子時" and hs[0]["gz"] == "戊子"
    assert {h["huangdao"] for h in hs} == {"黃道", "黑道"}
    assert not any(ch in "".join(sum((h["yi"] + h["ji"] for h in hs), [])) for ch in "马东门开盖财")


def test_hours_api():
    b = {"birth_date": "1983-02-15", "birth_time": "14:00", "gender": "male"}
    r = client.post("/api/today/hours", json={"birth": b, "date": "2027-01-02"})
    assert r.status_code == 200 and len(r.json()["hours"]) == 13
    r = client.post("/api/calendar/hours", json={"date": "2027-01-02"})
    assert r.status_code == 200 and len(r.json()["hours"]) == 13
    assert client.post("/api/today/hours", json={"birth": b, "date": "1982-01-01"}).status_code == 400
