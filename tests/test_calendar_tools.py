"""曆法小工具（2027-01-01）：陽曆陰曆換算、四柱反查。只用合成測試日期。"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.bazi import engine as E
from fortune.birth import BirthInput
from fortune.calendar import convert as CV

client = TestClient(app)


def test_solar_lunar_roundtrip():
    d = CV.solar_to_lunar(date(1989, 12, 24))
    assert (d["year"], d["month"], d["day"], d["leap"]) == (1989, 11, 27, False)
    assert d["text"] == "農曆己巳年冬月廿七"
    assert CV.lunar_to_solar(1989, 11, 27)["solar"] == "1989-12-24"


def test_leap_month_and_bad_dates():
    assert CV.leap_month_of(2023) == 2
    assert CV.lunar_to_solar(2023, 2, 1, True)["solar"] == "2023-03-22"
    with pytest.raises(CV.CalendarError, match="沒有閏"):
        CV.lunar_to_solar(2024, 2, 1, True)
    # 找一個只有 29 天的農曆月：三十日要被擋下
    short = next(m for m in range(1, 13) if _month_len(2025, m) == 29)
    with pytest.raises(CV.CalendarError):
        CV.lunar_to_solar(2025, short, 30)


def _month_len(y, m):
    try:
        CV.lunar_to_solar(y, m, 30)
        return 30
    except CV.CalendarError:
        return 29


@pytest.mark.parametrize("d,t", [("1989-12-24", "08:10"), ("1983-02-15", "14:00"), ("1990-06-15", "10:00"), ("2015-03-10", "09:00")])
def test_pillars_search_finds_the_cast_date(d, t):
    c = E.cast(BirthInput(birth_date=d, birth_time=t, longitude=121.5))
    g = [c.pillars[k].gz for k in ("year", "month", "day", "hour")]
    hits = CV.pillars_search(*g)["matches"]
    assert d in [h["date"] for h in hits]
    assert all(h["hour"] == g[3][1] + "時" for h in hits)


def test_pillars_search_rejects_impossible_combos():
    with pytest.raises(CV.CalendarError, match="月干由年干決定"):
        CV.pillars_search("甲子", "甲寅", "甲子")
    with pytest.raises(CV.CalendarError, match="六十甲子"):
        CV.pillars_search("甲丑", "丙寅", "甲子")
    with pytest.raises(CV.CalendarError, match="時干由日干決定"):
        CV.pillars_search("甲子", "丙寅", "甲子", "丙子")


def test_calendar_api():
    r = client.post("/api/calendar/lunar", json={"solar": "1989-12-24"})
    assert r.status_code == 200 and r.json()["month"] == 11
    r = client.post("/api/calendar/lunar", json={"year": 1989, "month": 11, "day": 27})
    assert r.json()["solar"] == "1989-12-24"
    r = client.post("/api/calendar/lunar", json={"year": 2023})
    assert r.json()["leap_month"] == 2
    r = client.post("/api/calendar/lunar", json={"year": 2024, "month": 2, "day": 1, "leap": True})
    assert r.status_code == 400 and "閏" in r.json()["message"]
    r = client.post("/api/calendar/pillars", json={"year": "己巳", "month": "丙子", "day": "戊午", "hour": "丙辰"})
    assert r.status_code == 200 and "1989-12-24" in [m["date"] for m in r.json()["matches"]]
    r = client.post("/api/calendar/pillars", json={"year": "甲子", "month": "甲寅", "day": "甲子"})
    assert r.status_code == 400
