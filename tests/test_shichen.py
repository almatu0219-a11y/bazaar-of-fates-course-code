"""只知道時辰（區間）時：選「丑時」就照丑時排，不被真太陽時、日光節約時間推到隔壁時辰。"""

from datetime import date, time

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from fortune.birth import SHICHEN, BirthInput
from fortune.chart import cast

TODAY = date(2026, 12, 6)
BRANCH = {"早子": "子", "晚子": "子"}


def _hour(c):
    return next(f.value for f in c.facts if f.id == "bazi.pillar.hour")


def test_shichen_sets_midpoint_and_turns_off_conversions():
    b = BirthInput(birth_date="1990-06-15", shichen="丑時", birth_time="05:55", use_true_solar_time=True)
    assert b.shichen == "丑" and b.birth_time == time(2, 0)          # 「丑時」也收；時辰蓋過幾點幾分
    assert b.use_true_solar_time is False and b.dst_hours == 0
    assert "丑時（01–03 點）" in b.label()
    assert BirthInput(**b.model_dump()).model_dump() == b.model_dump()   # 存檔再讀回來不會變
    with pytest.raises(ValidationError):
        BirthInput(birth_date="1990-06-15", shichen="子")             # 子時要選早子或晚子


@pytest.mark.parametrize("key", list(SHICHEN))
def test_every_shichen_lands_in_its_own_branch(key):
    # 經度 100°（離 120° 很遠，真太陽時會差一個多小時）仍照選的時辰排
    b = BirthInput(birth_date="1990-06-15", shichen=key, gender="male", longitude=100)
    want = BRANCH.get(key, key)
    assert _hour(cast("bazi", b, today=TODAY))[1] == want
    assert cast("ziwei", b, today=TODAY).payload["hour_branch"] == want


def test_dst_year_not_shifted():
    # 1975 年 7 月台北實施日光節約時間：選丑時仍是丑時，時區退回標準時 +8
    b = BirthInput(birth_date="1975-07-01", shichen="丑", gender="female", place="台北").with_geo()
    assert (b.tz_offset_hours, b.dst_hours) == (8.0, 0.0)
    assert _hour(cast("bazi", b, today=TODAY)) == "癸丑"
    form = BirthInput(birth_date="1975-07-01", shichen="丑", tz_offset_hours=9, dst_hours=1)   # 網頁表單送來的樣子
    assert (form.tz_offset_hours, form.dst_hours) == (8.0, 0.0)


def test_late_and_early_zi_differ_in_day():
    late = cast("bazi", BirthInput(birth_date="1975-07-01", shichen="晚子", place="台北").with_geo(), today=TODAY)
    early = cast("bazi", BirthInput(birth_date="1975-07-01", shichen="早子", place="台北").with_geo(), today=TODAY)
    assert _hour(late) == "甲子" and _hour(early) == "壬子"          # 晚子時干依隔日日干起
    assert any("時辰輸入" in w for w in late.warnings)


def test_api_accepts_shichen():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    client = TestClient(app)
    r = client.post("/api/cast", json={"system": "bazi", "birth": {"birth_date": "1990-06-15", "shichen": "丑", "gender": "female", "longitude": 121.5}})
    assert r.status_code == 200 and "丑時" in r.json()["subject"]
    r = client.post("/api/cast", json={"system": "astrology", "birth": {"birth_date": "1990-06-15", "shichen": "丑", "place": "台北"}})
    assert r.status_code == 200 and any("上升" in w and "僅供參考" in w for w in r.json()["warnings"])
