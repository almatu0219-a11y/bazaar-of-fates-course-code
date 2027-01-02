"""某一年的紫微運限細項（複製給 AI 選別年用）：只留大限與那一年、挑對大限、輸入檢查、API。合成的測試生日。"""

import re

import pytest
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.ziwei.year_facts import year_facts

MAIN = BirthInput(birth_date="1989-12-24", birth_time="08:10", gender="female")
client = TestClient(app)


@pytest.fixture(scope="module")
def y2028():
    return year_facts(MAIN, 2028)


def test_only_that_year_and_daxian(y2028):
    assert y2028["year"] == 2028 and y2028["facts"]
    for f in y2028["facts"]:
        years = re.findall(r"(?:^|\.)(\d{4})(?:小限|流年)?(?:\.|$)", f["id"])
        assert ".liuyue." not in f["id"]
        assert years == ["2028"] or (not years and (".daxian." in f["id"] or ".大限." in f["id"])), f["id"]


def test_has_full_details(y2028):
    ids = {f["id"] for f in y2028["facts"]}
    assert "ziwei.liunian.2028" in ids and "ziwei.overlay.2028.sihua" in ids and "ziwei.overlay.2028.命宮" in ids
    assert any(i.startswith("ziwei.shaji.2028流年.") for i in ids)
    assert any(i.startswith("ziwei.shaji.大限.") for i in ids)
    assert any(f["label"].startswith("2028 年當時大限") for f in y2028["facts"])
    assert not any("今年" in f["value"] or "今年" in f["note"] for f in y2028["facts"])


def test_daxian_branch_pick():
    r = year_facts(MAIN, 2027, daxian_branch="亥")
    assert r["daxian"]["branch"] == "亥"
    with pytest.raises(ValueError):
        year_facts(MAIN, 2027, daxian_branch="子")
    with pytest.raises(ValueError):
        year_facts(MAIN, 1985)


def test_api():
    body = {"birth": {"birth_date": "1989-12-24", "birth_time": "08:10", "gender": "female"}, "year": 2028, "daxian_branch": "亥"}
    r = client.post("/api/ziwei/year", json=body)
    assert r.status_code == 200 and r.json()["year"] == 2028 and r.json()["facts"]
    r = client.post("/api/ziwei/year", json={**body, "daxian_branch": "子"})
    assert r.status_code == 400
    r = client.post("/api/ziwei/year", json={**body, "birth": {"birth_date": "1989-12-24", "gender": "female"}})
    assert r.status_code == 422


def test_on_date_used_first():
    from datetime import date
    r = year_facts(MAIN, 2028, on=date(2028, 5, 1))
    assert r["as_of"] == "2028-05-01" and any(f["id"] == "ziwei.overlay.2028.sihua" for f in r["facts"])
    body = {"birth": {"birth_date": "1989-12-24", "birth_time": "08:10", "gender": "female"}, "year": 2028, "date": "2028-05-01"}
    assert client.post("/api/ziwei/year", json=body).json()["as_of"] == "2028-05-01"
    assert client.post("/api/ziwei/year", json={**body, "date": "2028/05/01"}).status_code == 400
