"""八字流月綜合判定（使用者 2026-12-15 同意的計畫；門檻維持 +2／−2）。"""
import random
from datetime import date

from fortune.bazi import month_grade as MG
from fortune.birth import BirthInput
from fortune.period import parse_period, period_chart

NATAL = [("年", "甲", "子"), ("月", "丙", "寅"), ("日", "丙", "午"), ("時", "戊", "戌")]


def test_element_base_only():
    g, s, why = MG.grade("甲", "辰", {"木"}, [("日", "丙", "午")])
    assert s == 0 and g == MG.FLAT and why == ["五行部分喜用 +0"]
    assert MG.grade("甲", "寅", {"木"}, [("日", "丙", "午")])[0] == MG.GOOD


def test_clash_day_branch_and_tiankedichong():
    g, s, why = MG.grade("壬", "子", {"水"}, [("日", "丙", "午")])   # 子沖午（日支）、壬沖丙（日干）
    assert why == ["五行喜用到位 +2", "沖日支 −2", "和日柱天剋地沖 −1"] and s == -1 and g == MG.FLAT


def test_same_pillar_counts_once():
    """丑未既沖又刑：同一柱只扣沖，不再扣刑。"""
    _, _, why = MG.grade("丁", "未", set(), [("時", "癸", "丑")])
    assert why.count("沖時支 −1") == 1 and not any("時支相刑" in w for w in why)


def test_he_into_unfavourable_deducts():
    _, _, why = MG.grade("丁", "未", set(), [("日", "丙", "午")])    # 午未六合化土，土不是喜用
    assert any(w.startswith("六合日支化土非喜用") for w in why)
    _, _, why = MG.grade("丁", "未", {"土"}, [("日", "丙", "午")])
    assert any(w.startswith("六合日支化土喜用") for w in why)


def test_dayun_and_liunian_clash():
    _, _, why = MG.grade("甲", "申", set(), [("日", "丙", "午")], dayun=("丙", "寅"), liunian=("丙", "寅"))
    assert "沖大運 −1" in why and "沖流年（歲月相沖）−1" in why


def test_tone_of():
    assert MG.tone_of("…綜合判定：要留意（−2：…）") == "要留意"
    assert MG.tone_of("對喜用 木 而言：喜用到位；與本命：無合沖") == "較順"   # 流日照舊
    assert MG.tone_of("對喜用 木 而言：部分喜用") == "平"


def test_months_differ_between_people():
    """原本 40 張盤只有 10 種月份排法；綜合判定後要明顯變多。"""
    random.seed(2)
    pats = set()
    for _ in range(20):
        d = date(random.randint(1960, 2005), random.randint(1, 12), random.randint(1, 28))
        b = BirthInput(name="x", birth_date=d.isoformat(), birth_time=f"{random.randint(0, 23):02d}:30",
                       gender=random.choice(["male", "female"]), place="台北")
        xs = sorted((x for x in period_chart("bazi", b, parse_period("year:2027", b)).facts if x.group == "流月"), key=lambda x: x.id)
        assert all("綜合判定：" in x.note for x in xs)
        pats.add(tuple(MG.tone_of(x.note) for x in xs))
    assert len(pats) >= 15


def test_day_clash_with_month_deducts():
    """流日多一項：沖當月流月 −1（2026-12-15）。"""
    g, s, why = MG.grade("乙", "酉", {"木", "金"}, [("日", "丙", "午")], liuyue=("丁", "卯"), me="流日")
    assert why == ["五行喜用到位 +2", "沖流月 −1"] and s == 1 and g == MG.GOOD   # 2027-01-02 門檻放寬：≥ +1 較順


def test_month_grade_ignores_liuyue_slot():
    """流月的判定不受 liuyue 參數影響。"""
    a = MG.grade("丁", "卯", {"木"}, NATAL, ("丙", "寅"), ("丁", "未"))
    b = MG.grade("丁", "卯", {"木"}, NATAL, ("丙", "寅"), ("丁", "未"), liuyue=("辛", "酉"))
    assert a == b


def test_days_differ_between_people():
    random.seed(3)
    pats = set()
    for _ in range(15):
        d = date(random.randint(1960, 2005), random.randint(1, 12), random.randint(1, 28))
        b = BirthInput(name="x", birth_date=d.isoformat(), birth_time=f"{random.randint(0, 23):02d}:30",
                       gender=random.choice(["male", "female"]), place="台北")
        xs = sorted((x for x in period_chart("bazi", b, parse_period("2027-03-01~2027-03-20", b)).facts if x.group == "流日"),
                    key=lambda x: x.id)
        assert xs and all("綜合判定：" in x.note for x in xs)
        pats.add(tuple(MG.tone_of(x.note) for x in xs))
    assert len(pats) >= 12


def test_thresholds_2027():
    """門檻（使用者 2027-01-02 放寬）：≥ +1 較順、≤ −3 要留意、其他平。"""
    g, s, _ = MG.grade("乙", "酉", {"木", "金"}, [("日", "丙", "午")], liuyue=("丁", "卯"), me="流日")
    assert s == 1 and g == MG.GOOD
    g, s, _ = MG.grade("甲", "寅", {"金"}, [("日", "丙", "午")])
    assert s == -2 and g == MG.FLAT
