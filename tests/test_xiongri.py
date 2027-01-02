"""大凶日（歲破、月破、四絕、四離、楊公忌、正四廢）與挑日子排除。"""

from datetime import date, timedelta

from fortune.birth import BirthInput
from fortune.calendar import zeri as Z
from fortune.calendar.xiongri import check


def kinds(d):
    return {x["kind"] for x in check(d)}


def test_each_kind():
    assert "月破" in kinds(date(2027, 1, 3))          # 子月，午日
    assert "歲破" in kinds(date(2027, 1, 9))          # 丙午年（立春前），子日
    assert "四絕" in kinds(date(2027, 2, 3))          # 2/4 立春
    assert "四離" in kinds(date(2027, 3, 20))         # 3/21 春分
    assert "楊公忌" in kinds(date(2027, 1, 26))       # 臘月十九
    assert "正四廢" in kinds(date(2027, 1, 27))       # 冬天丙午日
    assert check(date(2027, 1, 26))[0]["text"].endswith("臘月十九") or any(x["text"] == "楊公忌：農曆臘月十九" for x in check(date(2027, 1, 26)))


def test_lichun_day_is_new_year():
    """立春當天整天算新的一年：2027/2/4 起太歲是未，沖丑日才是歲破。"""
    d = date(2027, 2, 4)
    while True:
        from lunar_python import Solar
        if Solar.fromYmd(d.year, d.month, d.day).getLunar().getDayZhi() == "丑":
            break
        d += timedelta(days=1)
    assert "歲破" in kinds(d)


def test_month_break_equals_po_officer():
    from fortune.calendar import donggong as DG
    d = date(2027, 1, 1)
    while d.year == 2027:
        assert ("月破" in kinds(d)) == (DG.day_grades(d)["officer"] == "破"), d
        d += timedelta(days=1)


def test_zeri_avoids_xiong_days():
    main = BirthInput(birth_date="1989-12-24", birth_time="08:10", gender="female")
    r = Z.pick("入宅", main, [], date(2027, 1, 1), 2)
    for x in r["recommend"] + r["caution"]:
        assert not x["xiong"], x["date"]
    bad = [x for x in r["avoid"] if x["xiong"]]
    assert bad and all(any(t.startswith("大凶日・") for t in x["reasons"]) for x in bad)
