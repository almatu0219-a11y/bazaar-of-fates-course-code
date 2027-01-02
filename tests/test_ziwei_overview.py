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


def test_palace_tables_cover_all_palaces_and_clean():
    for t in (OV.LU_IN, OV.JI_IN, OV.FOCUS_IN, OV.LU_IN_CO, OV.JI_IN_CO, OV.FOCUS_IN_CO, OV.YANG_IN, OV.TUO_IN, OV.YANG_IN_CO, OV.TUO_IN_CO):
        assert set(t) == set(Z.PALACE_NAMES)
        assert not [w for w in BANNED if w in "".join(t.values())]
        assert len(set(t.values())) == 12                               # 每宮一句不同的話


def test_year_text_differs_by_palace_not_star():
    # 同一年（流年四化同一組星），兩張盤化祿落宮不同，主句就不同；星曜特性另放 trait 小字
    a = OV.overview(BirthInput(birth_date="1983-02-15", birth_time="14:00", gender="male", longitude=121.5), 2027)
    b = OV.overview(BirthInput(birth_date="1989-12-24", birth_time="08:10", gender="female", longitude=121.5), 2027)
    la, lb = a["smooth"][0], b["smooth"][0]
    assert la["star"] == lb["star"] == "太陰" and la["trait"] == lb["trait"]
    assert la["text"] == OV.LU_IN[la["palace"]] and lb["text"] == OV.LU_IN[lb["palace"]]
    assert a["focus"]["text"] == OV.FOCUS_IN[a["focus"]["palace"]]
    assert a["watch"][0]["text"] == OV.JI_IN[a["watch"][0]["palace"]] and "本命" in a["watch"][0]["basis"]


def test_company_uses_company_tables():
    d = OV.overview(BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", kind="company", longitude=121.5), 2027)
    assert d["focus"]["text"] == OV.FOCUS_IN_CO[d["focus"]["palace"]]
    for x in d["smooth"]:
        assert x["text"] == OV.LU_IN_CO[x["palace"]] and x["trait"] is None
    ji = [x for x in d["watch"] if x["hua"] == "化忌"]
    assert all(x["text"] == OV.JI_IN_CO[x["palace"]] for x in ji)


def test_yang_tuo_by_palace():
    a = OV.overview(BirthInput(birth_date="1983-02-15", birth_time="14:00", gender="male", longitude=121.5), 2027)
    yang = next(x for x in a["watch"] if x["star"] == "擎羊")
    tuo = next(x for x in a["watch"] if x["star"] == "陀羅")
    assert yang["text"] == OV.YANG_IN[yang["palace"]] and tuo["text"] == OV.TUO_IN[tuo["palace"]]
    c = OV.overview(BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", kind="company", longitude=121.5), 2027)
    cy = next(x for x in c["watch"] if x["star"] == "擎羊")
    assert cy["text"] == OV.YANG_IN_CO[cy["palace"]]
