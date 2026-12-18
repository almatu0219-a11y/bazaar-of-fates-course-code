"""用大事紀比對出生時辰（使用者 2026-12-18）：12 個時辰各排紫微盤，逐件用回測同一套程式判斷計分。
合成命例，不含真實資料。"""

from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.journal import judge
from fortune.rectify import ORDER, current_shichen, rectify, score_event

PERSON = dict(birth_date="1990-06-15", birth_time="10:00", gender="female", longitude=121.5)
EVENTS = [
    {"year": 2012, "when": "2012-05", "matter": "work", "nature": "好事"},
    {"year": 2015, "when": "2015-09-10", "matter": "money", "nature": "壓力事件"},
    {"year": 2018, "when": "", "matter": "love", "nature": "兩者都有"},
    {"year": 2021, "when": "2021-03", "matter": "health", "nature": "壓力事件"},
]


def test_score_event_points():
    j = {"year": {"level": {"壓力": "強", "推力": "弱"}}, "month": {"is_bad_top": True, "is_good_top": False, "chance_bad": 0.2, "chance_good": 0.3}}
    s = score_event(j, "壓力事件")
    assert (s["points"], s["max"], s["year_hit"], s["month_hit"]) == (3.0, 3.0, True, 1.0)
    s = score_event(j, "好事")
    assert (s["points"], s["year_hit"], s["month_hit"]) == (0.0, False, 0.0)
    s = score_event(j, "兩者都有")                       # 兩邊平均
    assert s["points"] == 1.0 + 0.5 and s["year_level"] == "強／弱" and s["month_chance"] == 0.25
    s = score_event({"year": {"level": {"壓力": "中", "推力": "中"}}, "month": None}, "壓力事件")
    assert (s["points"], s["max"], s["month_hit"]) == (1.0, 2.0, None)


def test_rectify_ranks_twelve_hours_and_marks_current():
    b = BirthInput(**PERSON)
    r = rectify(b, EVENTS)
    cs = r["candidates"]
    assert len(cs) == 12 and r["current"] == "巳" and r["used"] == 4
    assert sorted("子" if c["shichen"] == "早子" else c["shichen"] for c in cs) == sorted(ORDER)
    assert len({c["life_branch"] for c in cs}) == 12          # 同一個月，換時辰命宮各不同
    assert [c["score"] for c in cs] == sorted((c["score"] for c in cs), reverse=True)
    assert sum(c["current"] for c in cs) == 1 and cs[0]["rank"] == 1
    assert all(c["max"] == 3 + 3 + 2 + 3 for c in cs)
    # 目前時辰那一列，和直接拿「選這個時辰」的出生資料逐件呼叫 judge 算出來的一樣
    cur = next(c for c in cs if c["current"])
    bs = BirthInput(**{**PERSON, "shichen": "巳", "birth_time": None})
    want = sum(score_event(judge(bs, e["year"], e["when"] or None, e["matter"]), e["nature"])["points"] for e in EVENTS)
    assert cur["score"] == round(want, 2)


def test_current_shichen_late_zi_and_unknown():
    assert current_shichen(BirthInput(**{**PERSON, "birth_time": "23:30", "longitude": None})) == "晚子"
    assert current_shichen(BirthInput(**{**PERSON, "birth_time": "00:20", "longitude": None})) == "早子"
    assert current_shichen(BirthInput(**{**PERSON, "birth_time": None})) is None
    r = rectify(BirthInput(**{**PERSON, "birth_time": "23:30", "longitude": None}), EVENTS[:1])
    assert "晚子" in {c["shichen"] for c in r["candidates"]} and "早子" not in {c["shichen"] for c in r["candidates"]}
    r = rectify(BirthInput(**{**PERSON, "birth_time": None}), EVENTS[:1])
    assert r["current"] is None and len(r["candidates"]) == 12 and not any(c["current"] for c in r["candidates"])


def test_api_rectify():
    cl = TestClient(app)
    r = cl.post("/api/journal/rectify", json={"birth": PERSON, "events": EVENTS})
    assert r.status_code == 200 and len(r.json()["candidates"]) == 12
    assert cl.post("/api/journal/rectify", json={"birth": PERSON, "events": []}).status_code == 422
    bad = cl.post("/api/journal/rectify", json={"birth": PERSON, "events": [{**EVENTS[0], "nature": "還好"}]})
    assert bad.status_code == 422
    q = cl.post("/api/journal/rectify", json={"birth": {**PERSON, "kind": "question"}, "events": EVENTS})
    assert q.status_code == 400
