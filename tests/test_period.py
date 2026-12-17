"""指定時段（國曆月份／日期）：流月篩選、流日（八字日柱、紫微文墨天機取法）、解讀、對話、日誌依據。"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.chart import bazi_liuri_facts, cast, ziwei_liuri_facts, ziwei_month_of
from fortune.journal import year_basis
from fortune.period import parse_period, period_chart

MEI = BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female")


def test_parse_period_formats():
    assert parse_period("2027-03").key == "2027-03"
    assert parse_period("2027/3").end == date(2027, 3, 31)
    assert parse_period("2027年3月15日").day == date(2027, 3, 15)
    assert parse_period("2027/3/15").key == "2027-03-15"
    for bad in ("2027-13", "2027-02-30", "明天", ""):
        with pytest.raises(ValueError):
            parse_period(bad)
    with pytest.raises(ValueError):
        parse_period("1980-01", MEI)                     # 早於出生


def _zw_month_palace(year: int, n: int) -> str:
    c = cast("ziwei", MEI, today=date(year, 6, 1), years_ahead=0, with_alternatives=False)
    return c.fact(f"ziwei.liuyue.{year}.{n:02d}").value.split("＝", 1)[0]     # 「流月命宮在酉」


def test_ziwei_liuri_starts_at_liuyue_palace_and_moves_forward():
    """文墨天機取法：農曆初一的流日命宮＝流月命宮，之後順行一日一宮。"""
    from lunardate import LunarDate
    first = LunarDate(2027, 2, 1).to_solar_date()            # 農曆二月初一
    eighth = LunarDate(2027, 2, 8).to_solar_date()
    month_palace = _zw_month_palace(2027, 2)[-1]
    d1 = ziwei_liuri_facts(MEI, first)[0]
    assert d1.value.startswith(f"流日命宮在{month_palace}＝流月命宮")
    d8 = ziwei_liuri_facts(MEI, eighth)[0]
    branches = "子丑寅卯辰巳午未申酉戌亥"
    assert d8.value[5] == branches[(branches.index(month_palace) + 7) % 12]
    assert "文墨天機" in d8.how


def test_liuri_stems_follow_calendar():
    # 2000-01-07 是甲子日（萬年曆基準）
    assert bazi_liuri_facts(MEI, date(2000, 1, 7))[0].value.startswith("甲子")
    assert "（甲干）" in ziwei_liuri_facts(MEI, date(2000, 1, 7))[0].note


def test_leap_month_follows_setting():
    from lunardate import LunarDate
    leap_16 = LunarDate(2023, 2, 16, True).to_solar_date()     # 2023 閏二月十六
    assert ziwei_month_of(leap_16, "split") == (2023, 3)       # 預設：下半月歸下個月
    assert ziwei_month_of(leap_16, "same") == (2023, 2)


def test_month_crossing_new_year_keeps_both_years():
    c = period_chart("ziwei", MEI, parse_period("2027-02"))
    ids = c.fact_ids()
    assert {"ziwei.liuyue.2026.12", "ziwei.liuyue.2027.01", "ziwei.layer.2027.01.命宮"} <= ids
    # 本流派流月天干照農民曆月柱：2027/2/4 立春落在農曆十二月中間 → 十二月分兩段（丑月柱、寅月柱）各疊一次
    assert {"ziwei.layer.2026.12a.命宮", "ziwei.layer.2026.12b.命宮"} <= ids
    assert not any(i.startswith("ziwei.liuyue.2027.0") and i not in ("ziwei.liuyue.2027.01",) for i in ids)
    b = period_chart("bazi", MEI, parse_period("2027-02"))
    assert {"bazi.liuyue.2026.12", "bazi.liuyue.2027.01"} <= b.fact_ids()
    assert "bazi.liunian.current" not in b.fact_ids()
    assert all("・今年" not in f.note and "・本月" not in f.note for f in c.facts + b.facts)


def test_day_period_has_liuri_and_one_month():
    c = period_chart("bazi", MEI, parse_period("2027-03-15"))
    months = [f.id for f in c.facts if f.group == "流月"]
    assert months == ["bazi.liuyue.2027.02"]
    assert c.fact("bazi.liuri.2027-03-15")
    assert c.fact("bazi.period.target").value.startswith("國曆 2027/03/15")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    from fortune.api.main import app
    return TestClient(app)


B = {"birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}


def test_period_reading_api(client):
    r = client.post("/api/reading", json={"system": "ziwei", "birth": B, "period": "2027-03-15"}).json()
    assert r["period"] == "2027-03-15" and r["period_text"] == "國曆 2027/03/15"
    assert [s["title"] for s in r["sections"]] == ["整體", "事業財務", "人際感情", "健康提醒", "宜忌建議"]
    assert all(s["direction"] == "" for s in r["sections"])          # 紫微指定時段不判吉凶
    assert r["checks"]["passed"]
    b = client.post("/api/reading", json={"system": "bazi", "birth": B, "period": "2027-03"}).json()
    assert [s["key"] for s in b["sections"]] == ["overview", "career", "love", "advice"]
    assert all(s["direction"] == "" for s in b["sections"])            # 使用者 2026-12-11：八字也不判吉凶


def test_period_reading_company_has_no_health(client):
    co = {"kind": "company", "birth_date": "2020-10-05", "birth_time": "09:00", "gender": "male"}
    r = client.post("/api/reading", json={"system": "ziwei", "birth": co, "period": "2027-05"}).json()
    assert [s["title"] for s in r["sections"]] == ["整體", "營運財務", "合作人際", "宜忌建議"]
    assert r["health"] == []


def test_period_reading_guards(client):
    assert client.post("/api/reading", json={"system": "meihua", "birth": B, "period": "2027-03"}).json()["error"] == "period_unsupported"
    assert client.post("/api/reading", json={"system": "hecan", "birth": B}).json()["error"] == "system_removed"      # 合參 2026-12-17 刪除
    assert client.post("/api/reading", json={"system": "hecan", "birth": B, "topic": "love"}).json()["error"] == "system_removed"
    assert client.post("/api/reading", json={"system": "bazi", "birth": B, "period": "2027-13"}).json()["error"] == "bad_period"
    r = client.post("/api/reading/stream", json={"system": "meihua", "birth": B, "period": "2027-03"})
    assert r.status_code == 422


def test_chat_recasts_a_date(client):
    r = client.post("/api/chat", json={"birth": B, "message": "2027年3月15日運勢如何"}).json()
    ids = [e["id"] for e in r["evidence_facts"]]
    assert "bazi.liuri.2027-03-15" in ids and "ziwei.liuri.2027-03-15" in ids


def test_journal_basis_with_day():
    ids = [i["id"] for i in year_basis(MEI, 2020, when="2020-10-15")["items"]]
    assert "bazi.liuri.2020-10-15" in ids and "ziwei.liuri.2020-10-15" in ids
    assert "ziwei.layer.2020-10-15.sihua.流日" in ids and not any(i.startswith("ziwei.liuyue.") for i in ids)   # 流日組：流年、流月、流日
    ids_m = [i["id"] for i in year_basis(MEI, 2020, when="2020-10")["items"]]
    assert any(i.startswith("bazi.liuyue.2020.") for i in ids_m) and not any(".liuri." in i for i in ids_m)
    with pytest.raises(ValueError):
        year_basis(MEI, 2021, when="2020-10")


# ---------------------------------------------------------------- 紫微三層疊宮（2026-12 使用者口徑）
def test_xiaoxian_start_and_direction():
    from fortune.ziwei.layers import xiaoxian_branch
    from fortune.ziwei.engine import BRANCHES
    assert BRANCHES[xiaoxian_branch("午", 1, True)] == "辰" and BRANCHES[xiaoxian_branch("午", 2, True)] == "巳"
    assert BRANCHES[xiaoxian_branch("午", 2, False)] == "卯"                 # 女命逆行
    assert BRANCHES[xiaoxian_branch("子", 1, True)] == "戌" and BRANCHES[xiaoxian_branch("酉", 1, False)] == "未"
    assert BRANCHES[xiaoxian_branch("卯", 13, True)] == "丑"                 # 十二年一輪


def test_keep_for_groups():
    from fortune.ziwei.layers import keep_for
    assert keep_for("liunian", "ziwei.overlay.2027.命宮") and not keep_for("liunian", "ziwei.liuyue.2027.01")
    assert not keep_for("liuyue", "ziwei.palace.命宮") and keep_for("liuyue", "ziwei.layer.2027.01.命宮")
    assert not keep_for("liuri", "ziwei.layer.2027.01.命宮") and keep_for("liuri", "ziwei.layer.2027-03-15.命宮")
    assert keep_for("daxian", "ziwei.xiaoxian.2027") and not keep_for("liunian", "ziwei.xiaoxian.2027")
    assert keep_for("daxian", "ziwei.palace.命宮") and not keep_for("daxian", "ziwei.overlay.2027.命宮")
    assert all(keep_for(g, "ziwei.health.肝") for g in ("daxian", "liunian", "liuyue", "liuri"))   # 健康提醒照舊


def test_daxian_period_chart():
    c = period_chart("ziwei", MEI, parse_period("daxian:2027"))
    ids = c.fact_ids()
    assert "ziwei.period.target" in ids and "ziwei.palace.命宮" in ids
    assert any(i.startswith("ziwei.xiaoxian.") for i in ids) and any(i.startswith("ziwei.layer.daxian.") for i in ids)
    assert not any(i.startswith(("ziwei.liunian.", "ziwei.overlay.", "ziwei.liuyue.")) for i in ids)
    assert len([i for i in ids if i.startswith("ziwei.xiaoxian.")]) == 10
    with pytest.raises(ValueError):
        period_chart("bazi", MEI, parse_period("daxian:2027"))


def test_month_and_day_only_three_layers():
    m = period_chart("ziwei", MEI, parse_period("2027-03"))
    assert not any(i.startswith(("ziwei.palace.", "ziwei.overlay.", "ziwei.xiaoxian.")) for i in m.fact_ids())   # 流月組沒有本命
    d = period_chart("ziwei", MEI, parse_period("2027-03-15"))
    assert not any(i.startswith(("ziwei.palace.", "ziwei.liuyue.", "ziwei.daxian.")) for i in d.fact_ids())    # 流日組沒有本命、大限
    assert "ziwei.layer.2027-03-15.sihua.流日" in d.fact_ids()


def test_normal_reading_drops_month_layers():
    from fortune.reading.report import make_reading
    r, chart = make_reading("ziwei", MEI)
    assert not any(i.startswith(("ziwei.liuyue.", "ziwei.layer.")) for i in chart.fact_ids())
    assert r.checks["passed"], r.checks


def test_daxian_period_api(client):
    r = client.post("/api/reading", json={"system": "bazi", "birth": B, "period": "daxian:2027"})
    assert r.status_code == 422 and r.json()["error"] == "period_unsupported"
    r = client.post("/api/reading", json={"system": "ziwei", "birth": B, "period": "daxian:2027"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["period"] == "daxian:2027" and "大限" in body["period_text"]
    assert all(s["direction"] == "" for s in body["sections"])


def test_chat_recasts_daxian(client):
    r = client.post("/api/chat", json={"birth": B, "message": "2027年的大限怎麼看"}).json()
    ids = [e["id"] for e in r["evidence_facts"]]
    assert any(i.startswith("ziwei.xiaoxian.") for i in ids) and any(i.startswith("ziwei.layer.daxian.") for i in ids)


# ---------------------------------------------------------------- 指定期間（國曆起訖，2026-12）
def test_parse_span():
    p = parse_period("2027/3/10 到 2027/3/24", MEI)
    assert p.span and p.key == "2027-03-10~2027-03-24" and p.days == 15 and p.group == "liuri"
    assert "15 天" in p.text
    assert parse_period("2027-01-15~2027-09-30").group == "liuyue"
    assert parse_period("2027-03-10~2027-03-10").day == date(2027, 3, 10)          # 起訖同一天＝指定日期
    for bad in ("2027-03~2027-04", "2027-03-10~2027-03-01", "2027-01-01~2028-06-01"):
        with pytest.raises(ValueError):
            parse_period(bad)


def test_span_chart_daily_and_monthly():
    p = parse_period("2027-03-10~2027-03-24")
    for system in ("bazi", "ziwei"):
        c = period_chart(system, MEI, p)
        assert len([f for f in c.facts if f.group == "流日"]) == 15, system
    z = period_chart("ziwei", MEI, p)
    assert not any(i.startswith(("ziwei.palace.", "ziwei.liuyue.", "ziwei.layer.")) for i in z.fact_ids())   # 流日組，逐日事實已寫明三層
    long = period_chart("ziwei", MEI, parse_period("2027-02-01~2028-01-31"))
    assert not any(f.group == "流日" for f in long.facts)
    assert {"ziwei.liuyue.2027.01", "ziwei.liuyue.2027.12"} <= long.fact_ids()
    assert all(".sihua." in i for i in long.fact_ids() if i.startswith("ziwei.layer."))   # 跨很多月只留四化落點
    b = period_chart("bazi", MEI, parse_period("2027-12-20~2028-02-20"))                   # 跨年：兩年的流年都帶
    assert {"bazi.liunian.2027", "bazi.liunian.2028"} <= b.fact_ids()


def test_span_reading_sections_and_days(client):
    r = client.post("/api/reading", json={"system": "bazi", "birth": B, "period": "2027-03-10~2027-03-24", "focus": "去日本旅行"}).json()
    assert [s["title"] for s in r["sections"]] == ["整體", "事業財務", "人際感情", "出行安全", "宜忌建議"]
    assert "較順的日子" in r["sections"][0]["direction_reason"] and r["period"] == "2027-03-10~2027-03-24"
    z = client.post("/api/reading", json={"system": "ziwei", "birth": B, "period": "2027-03-10~2027-03-24"}).json()
    assert "出行安全" in [s["title"] for s in z["sections"]] and all(s["direction"] == "" for s in z["sections"])
    co = client.post("/api/reading", json={"system": "ziwei", "birth": {**B, "kind": "company"}, "period": "2027-03-10~2027-03-24"}).json()
    assert "出行安全" not in [s["title"] for s in co["sections"]]
    bad = client.post("/api/reading", json={"system": "bazi", "birth": B, "period": "2027-03-10~2028-06-24"})
    assert bad.status_code == 400 and bad.json()["error"] == "bad_period"


def test_chat_recasts_a_span(client):
    r = client.post("/api/chat", json={"birth": B, "message": "2027/3/10 到 2027/3/14 去日本要注意什麼"}).json()
    ids = [e["id"] for e in r["evidence_facts"]]
    assert len([i for i in ids if i.startswith("ziwei.liuri.")]) == 5 and len([i for i in ids if i.startswith("bazi.liuri.")]) == 5


def test_period_format_drops_direction_line_when_not_judging():
    """不判吉凶（預設）時，指定時段的輸出格式不留「方向：吉／平／凶」那一行（2026-12-11 健檢）。"""
    from fortune.reading.period_reading import output_format
    assert "方向：" not in output_format("bazi", "person") and "方向：" not in output_format("ziwei", "person", span=True)


def test_ziwei_rules_have_no_judgement_words():
    from fortune.reading import prompt as P
    for text in (P.BRIGHTNESS_RULE, P.COMPANY_ZIWEI_RULE):
        assert "吉凶關鍵" not in text and "凶性" not in text and "判吉凶" not in text
