"""依據相關性（使用者 2026-12-10：只提醒、不算不通過）。"""
from datetime import date

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading.checks import relevance_check, run_checks
from fortune.reading.report import Reading, Section

B = BirthInput(birth_date="1985-11-02", birth_time="10:30", gender="male")
TODAY = date(2026, 12, 10)


def _r(system, **ev):
    return Reading(system=system, system_zh="", subject="", persona="", disclaimer="",
                   sections=[Section(key=k, title=k, text="內文", evidence=v) for k, v in ev.items()])


def test_ziwei_topic_mismatch_is_flagged():
    c = cast("ziwei", B, today=TODAY)
    rel = relevance_check(_r("ziwei", love=["ziwei.palace.財帛宮"], wealth=["ziwei.sanfang.財帛宮"],
                             year=["ziwei.palace.命宮"]), {"ziwei": c})
    assert {i["section"] for i in rel["issues"]} == {"love", "year"}
    assert "夫妻宮" in next(i for i in rel["issues"] if i["section"] == "love")["rule"]


def test_ziwei_value_mention_counts():
    c = cast("ziwei", B, today=TODAY)
    hua_in_love = next(f.id for f in c.facts if f.id.startswith("ziwei.feiru.夫妻宮"))
    assert relevance_check(_r("ziwei", love=[hua_in_love]), {"ziwei": c})["issues"] == []


def test_bazi_topic_and_year():
    c = cast("bazi", B, today=TODAY)
    rel = relevance_check(_r("bazi", career=["bazi.gods.present"], year=["bazi.day_master"]), {"bazi": c})
    assert [i["section"] for i in rel["issues"]] == ["year"]


def test_reminder_does_not_fail_checks():
    c = cast("ziwei", B, today=TODAY)
    chk = run_checks(_r("ziwei", love=["ziwei.palace.財帛宮"]), c)
    assert chk["relevance"]["issues"] and chk["passed"] is True
