"""八字旺衰 v3：原局合沖結算（使用者 2026-12-12 照通行做法，第一階段）。"""

from types import SimpleNamespace as P

from fortune.bazi.combine import settle
from fortune.bazi.strength import analyze


def pil(*gz: str) -> dict:
    return {r: P(stem=g[0], branch=g[1]) for r, g in zip(("year", "month", "day", "hour"), gz)}


def test_sanhui_and_sanhe_bonus():
    s = settle(pil("甲寅", "丁卯", "丙辰", "壬子"))                     # 寅卯辰三會木
    assert ("木", 3.0) in s.bonus and any("三會木方" in x for x in s.lines)
    s = settle(pil("庚申", "戊子", "甲辰", "丙寅"))                     # 申子辰三合水（不論相鄰）
    assert ("水", 2.0) in s.bonus and not any("半合" in x for x in s.lines)   # 已成三合的支不再算半合


def test_banhe_needs_middle_and_adjacent():
    assert ("水", 1.0) in settle(pil("甲午", "庚申", "壬子", "丙午")).bonus     # 申子相鄰、子是中神
    assert not any("半合" in x for x in settle(pil("甲申", "丙午", "壬辰", "丙午")).lines)   # 申辰沒有中神


def test_liuhe_transforms_only_with_month():
    s = settle(pil("甲子", "乙丑", "丙午", "丁酉"))                     # 子丑合土，月支丑屬土 → 合化
    assert s.branch_w["year"] == 0.5 and ("土", 1.0) in s.bonus
    s = settle(pil("甲寅", "丁亥", "丙午", "丁酉"))                     # 寅亥合木，月支亥屬水 → 羈絆
    assert s.branch_w["year"] == 0.7 and s.branch_w["month"] == 0.7 and not s.bonus


def test_chong_and_tigang():
    s = settle(pil("甲子", "庚午", "丙寅", "丁酉"))                     # 年月子午沖，沖到月支
    assert s.branch_w["year"] == 0.5 and s.branch_w["month"] == 0.5 and round(s.month_w, 3) == round(2 / 3, 3)
    assert any("沖提綱" in x for x in s.lines)
    s = settle(pil("甲子", "丙寅", "庚午", "丁酉"))                     # 子午不相鄰 → 不算
    assert not any("相沖" in x for x in s.lines) and s.month_w == 1.0


def test_he_and_chong_together():
    s = settle(pil("甲子", "乙丑", "丁未", "丁酉"))                     # 月支丑：與年子合、與日未沖
    assert any("同時逢沖，合而不化" in x for x in s.lines) and any("沖的損傷減輕" in x for x in s.lines)
    assert not s.bonus


def test_stem_he():
    s = settle(pil("丁巳", "壬寅", "丙午", "戊戌"))                     # 丁壬合木，月支寅木 → 化木
    assert s.stem_elem == {"year": "木", "month": "木"}
    s = settle(pil("丁巳", "壬子", "丙午", "戊戌"))                     # 月支子水 → 不化
    assert s.stem_w["year"] == 0.5 and s.stem_w["month"] == 0.5 and not s.stem_elem
    s = settle(pil("甲子", "己丑", "甲寅", "丙寅"))                     # 月干己被年甲、日甲爭合
    assert any("爭合" in x for x in s.lines) and not s.stem_elem and s.stem_w.get("month") == 0.5
    s = settle(pil("甲子", "丙寅", "辛卯", "丙申"))                     # 月丙合日辛、日辛又合時丙：日干被爭，日主不變
    assert "day" not in s.stem_w and not s.stem_elem


def test_day_master_never_changes():
    s = settle(pil("甲子", "庚辰", "乙酉", "丙子"))                     # 月庚合日乙
    assert "day" not in s.stem_elem and s.stem_w["month"] == 0.5


def test_v3_changes_strength_and_v2_unchanged():
    p = pil("甲子", "乙丑", "丙午", "丁酉")
    v2, v3 = analyze(p), analyze(p, combine=True)
    assert v2["method"] == "score_v2" and v3["method"] == "score_v3"
    assert not any("合沖結算" in x for x in v2["notes"]) and v3["notes"][0].startswith("合沖結算")
    assert v2["support"] != v3["support"] or v2["drain"] != v3["drain"]


def test_no_structure_line():
    s = settle(pil("甲子", "丙寅", "戊辰", "庚午"))
    assert s.lines == ["合沖結算：原局沒有影響力量的相鄰合沖或成局"] and not s.bonus and not s.branch_w and not s.stem_w


def test_school_switch_and_prompt():
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.reading.persona import load_persona
    from fortune.reading.prompt import system_prompt
    b = BirthInput(name="x", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北")
    v2 = {f.id: f for f in cast("bazi", b, today=date(2026, 12, 8)).facts}["bazi.strength"]
    v3 = {f.id: f for f in cast("bazi", b, today=date(2026, 12, 8), overrides={"bazi": {"strength_method": "score_v3"}}).facts}["bazi.strength"]
    assert "合沖結算" not in v2.note and "合沖結算" in v3.note and "v3 先做原局合沖結算" in v3.how
    assert "不要自己重算或改判身強身弱" in system_prompt(load_persona(), "bazi")
