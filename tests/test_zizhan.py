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
        assert [s["title"] for s in r["sections"]] == ["這件事的現況", "助力與阻力", "可能的發展", "建議"]
        q = r["question"]
        assert r["sections"][0]["direction"] == q["judge"] == ZZ.judge(q["level"]["壓力"], q["level"]["推力"])
        assert r["checks"]["passed"], r["checks"]
    with client.stream("POST", "/api/reading/stream", json={"system": "zizhan", "birth": QB, "focus": "感情"}) as resp:
        body = "".join(resp.iter_text())
    assert "event: done" in body and "紫占" in body


def test_person_birth_cannot_use_question_only_and_other_systems_unchanged(client):
    r = client.post("/api/reading", json={"system": "ziwei", "birth": QB, "focus": "換工作"}).json()
    assert r["error"] == "question_divination_only" and "紫占" in r["message"]
