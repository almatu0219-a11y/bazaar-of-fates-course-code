"""紫占（使用者 2026-12-17）：問事當下排占盤、只看一層、程式判吉凶、性別用上方資料。合成時間，不含真實資料。"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.ziwei import cause as CZ, engine as Z, zizhan as ZZ

Q = BirthInput(kind="question", birth_date=date(2026, 12, 17), birth_time="10:30", gender="female", place="台北")
QB = {"kind": "question", "birth_date": "2026-12-17", "birth_time": "10:30", "gender": "female", "place": "台北"}


def test_judge_table():
    """使用者審定的吉凶表。"""
    assert ZZ.judge("無", "強") == ZZ.judge("弱", "中") == "吉"
    assert ZZ.judge("強", "無") == ZZ.judge("中", "弱") == "凶"
    assert ZZ.judge("中", "中") == ZZ.judge("強", "強") == "吉凶參半"
    assert ZZ.judge("弱", "弱") == ZZ.judge("無", "無") == "平"
    assert ZZ.LEVELS == {"壓力": (5.5, 2.5), "推力": (5.0, 2.0)}


def test_chart_one_layer_and_labels():
    c = cast("zizhan", Q)
    assert c.system == "zizhan" and c.system_zh == "紫占" and c.payload["zizhan"] and c.payload["luck"] is None
    groups = {f.group for f in c.facts}
    assert not groups & {"大限", "流年", "流月", "疊宮", "健康", "煞忌分級", "時機挑選"}
    assert not any(f.id.startswith(("ziwei.liunian.", "ziwei.jiaji.", "ziwei.daxian.")) for f in c.facts)
    assert all(f.label.startswith("占盤") for f in c.facts if f.group == "四化")
    assert "ziwei.body_palace" not in c.fact_ids() and not any("大限" in w for w in c.warnings)


def test_chart_needs_gender_and_follows_school():
    with pytest.raises(ZZ.ZizhanNeedsGender):
        cast("zizhan", Q.model_copy(update={"gender": None}))
    geng = cast("zizhan", Q.model_copy(update={"birth_date": date(2030, 5, 1)}))      # 庚戌年：本流派陽武同相
    hua = {f.id: f.value.split("（")[0] for f in geng.facts if f.group == "四化"}
    assert hua == {"ziwei.hua.化祿": "太陽", "ziwei.hua.化權": "武曲", "ziwei.hua.化科": "天同", "ziwei.hua.化忌": "天相"}


def test_divination_scoring_has_no_born_items():
    c = Z.cast(Q.model_copy(update={"kind": "person"}))
    for pal in Z.PALACE_NAMES:
        r = CZ.score(c, None, None, pal, divination=True, levels=ZZ.LEVELS)
        assert not any(i.born for i in r["items"])
        assert all("本命" not in i.text for i in r["items"])


@pytest.fixture
def client():
    return TestClient(app)


def test_api_reading(client):
    assert client.post("/api/reading", json={"system": "zizhan", "birth": {**QB, "gender": None}, "focus": "換工作順不順"}).json()["error"] == "zizhan_needs_gender"
    assert client.post("/api/cast", json={"system": "zizhan", "birth": {**QB, "gender": None}}).json()["error"] == "zizhan_needs_gender"
    for focus, extra, name in (("下個月換工作順不順？", {}, "工作"), ("隨便問問", {}, "整體"), ("x", {"matter": "love"}, "感情"),
                               ("這筆資金週轉得過來嗎", {"owner": "company"}, "財務")):
        r = client.post("/api/reading", json={"system": "zizhan", "birth": QB, "focus": focus, **extra}).json()
        assert r["system"] == "zizhan" and r["question"]["name"] == name, r
        assert [s["title"] for s in r["sections"]] == ["這件事的現況", "助力與阻力", "可能的發展", "應期", "建議"]
        q = r["question"]
        assert r["sections"][0]["direction"] == q["judge"] == ZZ.judge(q["level"]["壓力"], q["level"]["推力"])
        assert r["checks"]["passed"], r["checks"]
    with client.stream("POST", "/api/reading/stream", json={"system": "zizhan", "birth": QB, "focus": "感情"}) as resp:
        body = "".join(resp.iter_text())
    assert "event: done" in body and "紫占" in body


def test_person_birth_cannot_use_question_only_and_other_systems_unchanged(client):
    r = client.post("/api/reading", json={"system": "ziwei", "birth": QB, "focus": "換工作"}).json()
    assert r["error"] == "question_divination_only" and "紫占" in r["message"]


# ---------------------------------------------------------------- 應期（使用者 2026-12-17：方法 A、分界直接用校正結果）
from fortune.ziwei import yingqi as YQ  # noqa: E402


def test_yingqi_window():
    ask = date(2026, 12, 17)
    assert YQ.window("下個月換工作", ask)[:2] == (date(2027, 1, 1), date(2027, 1, 31))
    assert YQ.window("這個月會簽嗎", ask)[:2] == (ask, date(2026, 12, 31))
    assert YQ.window("2027年3月簽約", ask)[:2] == (date(2027, 3, 1), date(2027, 3, 31))
    assert YQ.window("明年搬家好嗎", ask)[:2] == (date(2027, 1, 1), date(2027, 12, 31))
    assert YQ.window("年底前能拿到錢嗎", ask)[:2] == (ask, date(2026, 12, 31))
    assert YQ.window("換工作順不順", ask)[:2] == (ask, date(2027, 12, 16))           # 沒寫時間：問事當下起 12 個月
    assert YQ.LEVELS == {"月": {"壓力": (4.0, 3.0), "推力": (4.0, 3.0)}, "日": {"壓力": (4.0, 3.0), "推力": (4.0, 3.0)}}


def test_yingqi_scores_against_divination_palace():
    """宮名照占盤自己的宮位：流月化忌星在占盤主看宮位就算入（3 分）。"""
    from fortune.school import resolve
    rules = resolve().ziwei
    c = Z.cast(Q.model_copy(update={"kind": "person"}))
    for main in Z.PALACE_NAMES:
        p = c.palace(main)
        for stem in Z.STEMS:
            ji = Z.sihua_for(stem, rules.sihua_variant)[3]
            neg, pos, why_n, *_ = YQ.score(c, stem, 2027, None, main, rules)
            if ji in p.major + p.lucky + p.unlucky + p.other:
                assert neg >= 3 and any(f"{ji}化忌入占盤{main}" == w for w in why_n)


def test_yingqi_pick_follows_verdict():
    rows = [("一月", date(2027, 1, 1), date(2027, 1, 31), 5, 1, [], [], None, None),
            ("二月", date(2027, 2, 1), date(2027, 2, 28), 1, 4, [], [], None, None),
            ("三月", date(2027, 3, 1), date(2027, 3, 31), 0, 0, [], [], None, None)]
    assert [(s, [r[0] for r in rs]) for s, rs in YQ.pick(rows, "吉", "月")] == [("推力", ["二月"])]
    assert [(s, [r[0] for r in rs]) for s, rs in YQ.pick(rows, "凶", "月")] == [("壓力", ["一月"])]
    assert [s for s, _ in YQ.pick(rows, "吉凶參半", "月")] == ["壓力", "推力"]
    assert [(s, [r[0] for r in rs]) for s, rs in YQ.pick(rows, "平", "月")] == [("壓力", ["一月"])]
    weak = [(t, a, e, 2, 1, [], [], None, None) for t, a, e, *_ in rows]
    assert YQ.pick(weak, "平", "月") == []                                        # 都弱：沒有特別集中


def test_api_reading_has_yingqi(client):
    r = client.post("/api/reading", json={"system": "zizhan", "birth": QB, "focus": "感情會有結果嗎"}).json()
    assert [s["title"] for s in r["sections"]] == ["這件事的現況", "助力與阻力", "可能的發展", "應期", "建議"]
    assert [t["id"] for t in r["timing"]] == ["zizhan.應期", "zizhan.逐月"]
    y = r["question"]["yingqi"]
    assert y["unit"] == "月" and y["window"]["start"] == "2026-12-17" and 0 < y["chance"] <= 1
    assert all(m["side"] in ("壓力", "推力", "兩者都有") and m["level"][:2] in ("壓力", "推力") for m in y["months"])
    assert len({m["start"] for m in y["months"]}) == len(y["months"])               # 同一段只列一次
    assert r["checks"]["passed"] and "zizhan.應期" in r["sections"][3]["evidence"]
    d = client.post("/api/reading", json={"system": "zizhan", "birth": QB, "focus": "下個月換工作順不順"}).json()
    assert d["question"]["yingqi"]["unit"] == "日" and d["question"]["yingqi"]["chance"] is None
    assert d["timing"][1]["label"].startswith("逐日清單")
