"""問題模式（紫微，使用者 2026-12-17 同意的計畫）：只回答問的那件事。"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.reading import question_reading as Q
from fortune.reading.report import make_reading, stream_reading

TODAY = date(2026, 12, 17)
MEI = BirthInput(name="測", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北")
CO = BirthInput(kind="company", name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北")


@pytest.mark.parametrize("q,key", [
    ("今年換工作好嗎？", "work"), ("老闆會不會加薪", "work"), ("想跟朋友合夥開店", "startup"), ("今年感情如何", "love"),
    ("借钱给朋友好吗", "money"), ("明年3月搬家好嗎？", "house"), ("貸款什麼時候會過", "docs"), ("證照考得上嗎", "study"),
    ("開刀時間", "health"), ("今年適合出國嗎", "travel"), ("同事是不是小人", "people"), ("媽媽身體", "parents"), ("想懷孕", "kids")])
def test_classify_person(q, key):
    assert Q.classify(q).key == key


@pytest.mark.parametrize("q,key", [("銀行何時撥款", "bank"), ("哪個月開工", "plant"), ("客戶合作", "partner"),
                                   ("要不要招人", "staff"), ("海外展店", "market"), ("現金流", "finance"), ("今年業績", "ops")])
def test_classify_company(q, key):
    assert Q.classify(q, "company").key == key


def test_classify_unknown_and_manual_pick():
    assert Q.classify("你好嗎") is None
    assert Q.classify("你好嗎", pick="love").key == "love"
    assert Q.classify("今年業績", "company", pick="love") is None          # 手動選錯組（個人事項用在公司盤）不採用


@pytest.mark.parametrize("q,want", [("今年換工作", None), ("今年3月", "2026-03"), ("三月開刀", "2027-03"), ("明年3月", "2027-03"),
                                    ("2027年", "year:2027"), ("2027年5月簽約", "2027-05"), ("十二月搬家", "2026-12"), ("後年考試", "year:2028")])
def test_when_of(q, want):
    assert Q.when_of(q, TODAY) == want


def test_question_reading_four_sections_and_slim():
    r, c = make_reading("ziwei", MEI, focus="今年換工作好嗎？", question_mode=True, today=TODAY)
    assert r.system_zh.endswith("問題解讀") and [s.title for s in r.sections] == ["結論", "可能發生的事", "起因", "最該注意的一件事"]
    assert r.question["main"] == "官祿宮" and "接下來 12 個月" in r.question["when"]
    assert all(s.evidence for s in r.sections)
    S = Q.palace_set(Q.classify("今年換工作好嗎？"))
    pal = {f.id.rsplit(".", 1)[-1] for f in c.facts if f.id.startswith("ziwei.palace.")}
    assert pal <= S and "兄弟宮" not in pal
    assert not any(f.group == "健康" for f in c.facts)                     # 不是健康問題就不帶健康提醒
    assert [s for s in c.facts if s.id.startswith("ziwei.shaji.")] and all(
        f.id.rsplit(".", 1)[-1] in ("官祿宮", "最要注意") for f in c.facts if f.id.startswith("ziwei.shaji."))
    t = next(x for x in r.timing if x["id"] == "ziwei.shiji.month.問題")
    assert "2026/12/17" in t["value"] or "2027/" in t["value"]               # 從今天起往後 12 個月
    full, fc = make_reading("ziwei", MEI, focus="今年換工作好嗎？", today=TODAY)   # 沒勾問題模式：完整解讀照舊
    assert len(full.sections) >= 6 and len(c.facts) < len(fc.facts) * 0.7


def test_question_month_gives_days_and_health_keeps_reminders():
    r, c = make_reading("ziwei", MEI, focus="明年3月開刀好嗎？", question_mode=True, today=TODAY)
    assert r.question["name"] == "健康" and r.period == "2027-03"
    assert any(x["id"] == "ziwei.shiji.day.問題" for x in r.timing)
    assert any(f.group == "健康" for f in c.facts)


def test_unknown_question_falls_back_to_full_reading():
    r, _ = make_reading("ziwei", MEI, focus="你好嗎", question_mode=True, today=TODAY)
    assert r.warnings[0] == Q.UNKNOWN_NOTE and len(r.sections) >= 6


def test_company_bank_question_and_stream():
    items = list(stream_reading("ziwei", CO, focus="2027年銀行哪個月撥款？", question_mode=True, today=TODAY))
    r, c = items[-1]
    assert r.question["main"] == "父母宮" and r.question["name"] == "銀行與文書"
    assert "主管機關、銀行" in Q.system_prompt(Q.load_persona(), "company", Q.classify("銀行", "company"))


def test_bazi_and_topic_not_affected():
    r, _ = make_reading("bazi", MEI, focus="今年換工作好嗎？", question_mode=True, today=TODAY)
    assert "問題解讀" not in r.system_zh
    r, _ = make_reading("ziwei", MEI, focus="今年換工作好嗎？", question_mode=True, topic="career", today=TODAY)
    assert "專題" in r.system_zh


def test_api_question_mode():
    from fortune.api.main import app
    res = TestClient(app).post("/api/reading", json={"system": "ziwei", "birth": MEI.model_dump(mode="json"),
                                                     "focus": "今年感情如何？", "question_mode": True})
    assert res.status_code == 200
    d = res.json()
    assert d["question"]["matter"] == "love" and d["sections"][0]["title"] == "結論"
