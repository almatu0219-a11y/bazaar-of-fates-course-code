"""排盤疊流月、流日（使用者 2026-12-18）：/api/luck/date 只排盤、不叫 AI；算法和給 AI 的流月組、流日組相同。"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.chart import ziwei_liuri_facts
from fortune.school import resolve
from fortune.ziwei import layers as LY

MEI = {"birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female", "longitude": 121.5}


@pytest.fixture()
def client():
    return TestClient(app)


def test_liuri_life_matches_liuri_fact():
    b = BirthInput(**MEI)
    for d in (date(2026, 12, 18), date(2027, 1, 20), date(2027, 3, 1)):
        z = LY.date_overlay(b, d, resolve())
        f = ziwei_liuri_facts(b, d, resolve())[0]
        assert f.value.startswith(f"流日命宮在{z['liuri']['life_branch']}"), (d, f.value)
        assert f"流月命宮在{z['liuyue']['life_branch']}" in f.note


def test_day_layers_unchanged_by_refactor():
    """流日組的事實照舊：流日命宮那一條的地支就是 date_overlay 的流日命宮。"""
    b = BirthInput(**MEI)
    d = date(2026, 12, 18)
    facts, _ = LY.day_layers(b, d, resolve())
    life = next(f for f in facts if f.id == f"ziwei.layer.{d.isoformat()}.命宮")
    assert life.label.endswith(f"{LY.date_overlay(b, d, resolve())['liuri']['life_branch']}）")


def test_liuyue_stem_follows_school_switch():
    b = BirthInput(**MEI)
    d = date(2026, 11, 8)        # 立冬（11/7）後、還是農曆九月三十：節氣月柱己亥，五虎遁的農曆九月是戊戌
    jq = LY.date_overlay(b, d, resolve(None, {"ziwei": {"liuyue_stem": "jieqi"}}))["liuyue"]["stem"]
    lm = LY.date_overlay(b, d, resolve(None, {"ziwei": {"liuyue_stem": "lunar_month"}}))["liuyue"]["stem"]
    assert (jq, lm) == ("己", "戊")


def test_api_luck_date(client):
    r = client.post("/api/luck/date", json={"birth": MEI, "date": "2026-12-18"})
    assert r.status_code == 200
    j = r.json()
    assert j["bazi"] == {"year": 2026, "month_gz": "庚子", "day_gz": "丙寅"}
    z = j["ziwei"]
    assert z["groups"] == {"liuyue": ["大限", "流年", "流月"], "liuri": ["流年", "流月", "流日"]}
    assert z["daxian"]["life_branch"] == "戌" and z["liunian"]["life_branch"] == "午"
    assert all(len(z[k]["sihua"]) == 4 for k in ("daxian", "liunian", "liuyue", "liuri"))
    assert set(z["liuyue"]["flow"]) == {"流月祿存", "流月擎羊", "流月陀羅"}


def test_api_luck_date_lunar_year_before_new_year(client):
    j = client.post("/api/luck/date", json={"birth": MEI, "date": "2027-01-20"}).json()
    assert j["ziwei"]["liunian"]["year"] == 2026          # 農曆年還沒過
    assert j["bazi"]["year"] == 2026                      # 立春前


def test_api_luck_date_errors(client):
    assert client.post("/api/luck/date", json={"birth": MEI, "date": "1980-01-01"}).json()["error"] == "bad_date"
    assert client.post("/api/luck/date", json={"birth": MEI, "date": "2026/12/18"}).json()["error"] == "bad_date"
    j = client.post("/api/luck/date", json={"birth": {**MEI, "birth_time": None}, "date": "2026-12-18"}).json()
    assert j["ziwei"] is None and "時辰" in j["ziwei_error"] and j["bazi"]["day_gz"] == "丙寅"
    q = {**MEI, "kind": "question"}
    assert client.post("/api/luck/date", json={"birth": q, "date": "2026-12-18"}).status_code == 400


# ---- 排盤疊小限（使用者 2026-12-18）：流年資料帶的小限要和給 AI 的大限組一模一樣
@pytest.mark.parametrize("birth", [MEI, {"birth_date": "1983-02-15", "birth_time": "14:00", "gender": "male", "longitude": 121.5}])
def test_payload_xiaoxian_matches_daxian_group(birth):
    from fortune.chart import cast
    b = BirthInput(**birth)
    c = cast("ziwei", b)
    checked = 0
    for dx in c.payload["luck"]["daxian"]:
        assert dx["flow"] == LY._lu_yang_tuo(dx["stem"], "大限")
        y0, y1 = dx["years"]
        if y0 < 1990 or y1 > 2080:
            continue
        facts, _, _ = LY.daxian_layers(b, date(y0, 7, 1), resolve())
        by_id = {f.id: f for f in facts}
        for ln in dx["liunian"]:
            f = by_id.get(f"ziwei.xiaoxian.{ln['year']}")
            if not f:
                continue
            xx = ln["xiaoxian"]
            assert f.value.startswith(f"小限命宮在{xx['branch']}"), (ln["year"], f.value, xx)
            assert f"小限四化（{xx['stem']}干）" in f.note
            assert all(f"{k}在{v}" in f.note for k, v in xx["flow"].items())
            checked += 1
    assert checked >= 20


def test_payload_without_gender_has_no_luck():
    from fortune.chart import cast
    c = cast("ziwei", BirthInput(**{**MEI, "gender": None}))
    assert c.payload["luck"] is None                     # 性別未填：大限、小限方向都無法定
