"""挑日子（擇日第二步）：分層規則、沖、簽約、輸入檢查、API。全部用合成的測試生日。"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.calendar import zeri as Z

MAIN = BirthInput(birth_date="1989-12-24", birth_time="08:10", gender="female")
OTHER = BirthInput(birth_date="1983-02-15", birth_time="14:00", gender="male")
COMPANY = BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", kind="company")


@pytest.fixture(scope="module")
def res():
    return Z.pick("入宅", MAIN, [OTHER, COMPANY], date(2027, 1, 5), 1)


def test_counts_and_range(res):
    assert res["start"] == "2027-01-05" and res["end"] == "2027-02-04"
    assert res["total"] == 31 == sum(res["counts"].values())
    assert res["main_zodiac"] == "蛇"


def test_tier_rules(res):
    good = set(Z.GOOD)
    for x in res["recommend"]:
        assert x["donggong"] in good and not x["clash_main"] and not x["clash_others"] and x["personal"] != "要留意"
    for x in res["avoid"]:
        assert x["donggong"] == "不宜" or x["clash_main"] or x["xiong"]   # 2027-01-02 大凶日也不建議
    for x in res["caution"]:
        assert x["donggong"] != "不宜" and not x["clash_main"]
        assert x["donggong"] not in good or x["clash_others"] or x["personal"] == "要留意"


def test_clash_main_is_avoid(res):
    # 屬蛇（巳）：亥日一律不建議
    hai = [x for t in ("recommend", "caution", "avoid") for x in res[t] if x["day_gz"][1] == "亥"]
    assert hai and all(x["tier"] == "avoid" and x["clash_main"] for x in hai)


def test_recommend_sorted_and_hours(res):
    rank = {g: i for i, g in enumerate(Z.DG.GRADES)}
    keys = [rank[x["donggong"]] for x in res["recommend"]]
    assert keys == sorted(keys)
    for x in res["recommend"]:
        for h in x["best_hours"]:
            assert h["name"].endswith("時")
    assert all(x["best_hours"] == [] for x in res["caution"] + res["avoid"])


def test_others_are_indexed_not_named(res):
    for x in res["caution"] + res["avoid"]:
        for c in x["clash_others"]:
            assert c["who"] in (0, 1)
    kinds = {c["kind"] for t in ("caution", "avoid") for x in res[t] for c in x["clash_others"] + x["clash_main"]}
    assert kinds and kinds <= {"生肖", "成立年", "日柱"}
    assert all(c["kind"] != "成立年" for t in ("caution", "avoid") for x in res[t] for c in x["clash_others"] if c["who"] == 0)


def test_sign_contract_uses_huangdao():
    r = Z.pick("簽約", MAIN, [], date(2027, 1, 5), 1)
    for x in r["recommend"]:
        assert x["donggong"] is None and x["huangdao"] == "黃道"
    assert any("董公原文沒有" in n for n in r["notes"])


def test_input_checks():
    with pytest.raises(Z.ZeriError):
        Z.pick("簽約", COMPANY, [], date(2027, 1, 5), 1)
    with pytest.raises(Z.ZeriError):
        Z.pick("入宅", MAIN, [], date(2027, 1, 5), 4)
    with pytest.raises(Z.ZeriError):
        Z.pick("買股票", MAIN, [], date(2027, 1, 5), 1)
    with pytest.raises(Z.ZeriError):
        Z.pick("入宅", MAIN, [OTHER] * 5, date(2027, 1, 5), 1)


def test_three_months_end():
    r = Z.pick("出行", MAIN, [], date(2027, 1, 31), 3)
    assert r["end"] == "2027-04-29"


def test_api():
    c = TestClient(app)
    body = {"act": "開張", "main": MAIN.model_dump(mode="json"), "others": [COMPANY.model_dump(mode="json")], "start": "2027-01-05", "months": 1}
    r = c.post("/api/zeri/pick", json=body)
    assert r.status_code == 200 and r.json()["total"] == 31
    r = c.post("/api/zeri/pick", json={**body, "main": COMPANY.model_dump(mode="json")})
    assert r.status_code == 400 and "負責人" in r.json()["message"]
    r = c.post("/api/calendar/day", json={"date": "2027-01-06"})
    dg = r.json()["donggong"]
    assert dg["basis"] == "董公・十二月成酉" and len(dg["items"]) == 7
