"""紫微「先看這張盤說什麼」（2027-01-01 使用者審定）。只用合成測試盤。"""
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.reading import overview as OV
from fortune.ziwei import engine as Z

client = TestClient(app)
BANNED = ["外遇", "出軌", "小三", "正宮", "牢籠", "冷血", "毀了", "孤寡", "癌", "官非", "課程", "一定", "絕對"]


def test_personality_table_covers_all_major_stars_and_no_banned_words():
    assert set(OV.PERSONALITY) == set(Z.MAJOR_STARS)
    text = "".join(OV.PERSONALITY.values()) + "".join(OV.SHA_ATTENTION.values()) + OV.EMPTY_LIFE + OV.LIFE_JI + OV.YANG_WATCH + OV.TUO_WATCH
    assert not [w for w in BANNED if w in text]
    assert all("缺點" in v for v in OV.PERSONALITY.values())      # 缺點直說


def test_overview_person_chart():
    b = BirthInput(birth_date="1983-02-15", birth_time="14:00", gender="male", longitude=121.5)
    d = OV.overview(b, 2027)
    assert d["year_gz"] == "丁未"
    assert d["personality"] and "務實果斷" in d["personality"][0]          # 命宮武曲、貪狼
    assert d["focus"]["palace"] == "命宮"                                  # 丁未年流年命宮在未
    assert [w["palace"] for w in d["watch"]] == ["父母宮", "命宮", "夫妻宮"]  # 流年巨門忌、擎羊、陀羅
    assert "流年巨門化忌入父母宮" in d["basis"]
    assert "化忌" not in "".join(d["personality"] + [d["focus"]["text"]] + [x["text"] for x in d["smooth"] + d["watch"]])   # 術語只在依據


def test_overview_empty_life_palace_not_borrowed():
    b = BirthInput(birth_date="1989-12-24", birth_time="08:10", gender="female", longitude=121.5)
    d = OV.overview(b, 2027)
    assert d["personality"][0].startswith(OV.EMPTY_LIFE) and "更容易隨環境變" in d["personality"][0]
    assert "不借對宮" in d["basis"]


def test_overview_company_has_no_personality():
    b = BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", kind="company", longitude=121.5)
    d = OV.overview(b, 2027)
    assert d["company"] and d["personality"] == []
    assert "存款" not in "".join(x["text"] for x in d["smooth"])


def test_overview_api():
    r = client.post("/api/ziwei/overview", json={"birth": {"birth_date": "1983-02-15", "birth_time": "14:00", "gender": "male"}, "year": 2027})
    assert r.status_code == 200 and r.json()["focus"]["palace"]
    r = client.post("/api/ziwei/overview", json={"birth": {"birth_date": "1983-02-15", "gender": "male"}, "year": 2027})
    assert r.status_code == 422
