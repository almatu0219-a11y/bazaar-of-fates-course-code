"""董公擇日等第表：資料完整、建除和黃曆一致、使用者定案的兩條、四廢日不會是好日子。"""

from datetime import date, timedelta

import pytest

from fortune.calendar import donggong as D

GOOD = {"大吉", "上吉", "吉", "次吉"}


def test_table_complete():
    assert len(D.DATA) == 144
    assert len(D.TABLE) == 720
    for m in range(1, 13):
        gzs = [gz for (mm, gz) in D.TABLE if mm == m]
        assert len(gzs) == 60 and len(set(gzs)) == 60
    for row in D.TABLE.values():
        assert set(row) == set(D.ACTS)
        assert all(v in D.GRADES for v in row.values())


def test_officer_matches_almanac():
    from lunar_python import Solar

    from fortune.bazi.almanac_zh_tw import tw
    d = date(2024, 1, 1)
    while d < date(2028, 1, 1):
        r = D.day_grades(d)
        assert r["officer"] == tw(Solar.fromYmd(d.year, d.month, d.day).getLunar().getZhiXing()), d
        d += timedelta(days=1)


def test_user_decisions():
    # 八月定丑：照原文，四丑次吉、己丑不利
    assert set(D.TABLE[(8, "己丑")].values()) == {"不宜"}
    for s in "乙丁辛癸":
        assert set(D.TABLE[(8, s + "丑")].values()) == {"次吉"}
    assert "後人按語" in D.NOTES[(8, "定")]
    # 十二月成酉：乙酉、癸酉大吉，己酉原文沒提
    assert set(D.TABLE[(12, "己酉")].values()) == {"未提"}
    assert D.TABLE[(12, "乙酉")]["嫁娶"] == "大吉" and D.TABLE[(12, "癸酉")]["安葬"] == "大吉"


@pytest.mark.parametrize("months,days", [((1, 2, 3), ("庚申", "辛酉")), ((4, 5, 6), ("壬子", "癸亥")),
                                         ((7, 8, 9), ("甲寅", "乙卯")), ((10, 11, 12), ("丙午", "丁巳"))])
def test_four_waste_days_never_good(months, days):
    for m in months:
        for gz in days:
            assert not GOOD & set(D.TABLE[(m, gz)].values()), (m, gz)


def test_sample_entries():
    assert set(D.TABLE[(1, "甲寅")].values()) == {"不宜"}                 # 正月建寅：百事不宜
    assert D.TABLE[(3, "丁巳")]["入宅"] == "大吉" and D.TABLE[(3, "己巳")]["安葬"] == "不宜"
    assert D.TABLE[(5, "丙寅")]["動土"] == "大吉" and D.TABLE[(5, "丙寅")]["安葬"] == "未提"
    assert D.TABLE[(11, "壬寅")]["動土"] == "不宜" and D.TABLE[(11, "壬寅")]["嫁娶"] == "上吉"


def test_day_grades_shape():
    r = D.day_grades(date(2027, 3, 10))
    assert r["basis"].startswith("董公・") and r["day_gz"] == "戊子" and r["officer"] == "收"
    assert set(r["grades"]) == set(D.ACTS)


def test_flags_point_at_real_entries():
    for m, off, text, prov in D.FLAGS:
        assert (m, off) in D.DATA and text and prov


def test_no_forbidden_words():
    import inspect
    src = inspect.getsource(D)
    for w in ("殺人", "損小口", "重喪", "死別", "自縊", "一定", "絕對", "保證"):
        assert w not in src, w
