"""萬年曆（2027-01-01）：月曆格子、點開某天、節氣年表。只用合成測試盤。"""
from datetime import date

from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.calendar import month as CM

client = TestClient(app)


def test_month_grid_basics():
    r = CM.month_days(2027, 2)
    assert r["first_weekday"] == date(2027, 2, 1).weekday() and len(r["days"]) == 28
    d4 = r["days"][3]
    assert d4["term"] == "立春" and d4["term_time"] and d4["month_gz"] == "壬寅"
    assert {d["huangdao"] for d in r["days"]} == {"黃道", "黑道"}
    fest = {d["date"]: d["festival"] for d in r["days"] if d["festival"]}
    assert "春節" in fest.get("2027-02-06", "") and "除夕" in fest.get("2027-02-05", "")
    assert r["days"][5]["lunar_label"] == "正月"                      # 初一寫月份
    assert "grade" not in r["days"][0]


def test_no_mainland_solar_holidays():
    r = CM.month_days(2027, 10)
    assert not any("國慶" in (d["festival"] or "") for d in r["days"])
    assert CM.month_days(2027, 1)["days"][0]["festival"] == "元旦"


def test_day_detail_traditional_text():
    d = CM.day_detail(date(2027, 2, 4))
    assert d["year_gz"] == "丁未" and d["zodiac"] == "羊" and d["term"]["name"] == "立春"
    a = d["almanac"]
    assert a["huangdao"] in ("黃道", "黑道") and a["chong"].startswith("沖") and a["sha"].startswith("煞")
    simplified = "马猪龙鸡东财喜门"
    assert not any(ch in "".join(a["yi"] + a["ji"] + [a["chong"], a["sha"], a["positions"]["財神"]]) for ch in simplified)


def test_year_terms():
    t = CM.year_terms(2027)
    assert len(t) == 24 and sum(x["jie"] for x in t) == 12
    assert next(x for x in t if x["name"] == "立春")["note"].startswith("八字換年")


def test_calendar_api_with_person():
    b = {"birth_date": "1983-02-15", "birth_time": "14:00", "gender": "male"}
    r = client.post("/api/calendar/month", json={"year": 2027, "month": 1, "birth": b})
    assert r.status_code == 200
    assert {d["grade"] for d in r.json()["days"]} <= {"較順", "平", "要留意"}
    r = client.post("/api/calendar/month", json={"year": 1983, "month": 2, "birth": b})
    assert r.json()["days"][0]["grade"] is None                       # 出生前不判
    assert client.post("/api/calendar/day", json={"date": "2027-01-01"}).status_code == 200
    assert client.get("/api/calendar/terms?year=2027").json()["terms"][0]["name"] == "小寒"
    assert client.post("/api/calendar/month", json={"year": 1800, "month": 1}).status_code == 422
