"""紫微流月：斗君法（預設）／月建法；流月命宮疊流年、大限、本命；流月四化飛入三層；閏月依閏月設定分配國曆日期。"""

from datetime import date

from fortune.chart import _lunar_month_ranges, cast
from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt
from fortune.reading.report import make_reading
from fortune.school import schema

TODAY = date(2026, 12, 6)


def _ly(c):
    return {f.id: f for f in c.facts if f.group == "流月" and f.id.startswith("ziwei.")}


def test_doujun_default(mei):
    ly = _ly(cast("ziwei", mei, today=TODAY))
    assert list(ly) == ["ziwei.liuyue.2026.start"] + [f"ziwei.liuyue.2026.{n:02d}" for n in range(1, 13)]
    # 小美生於農曆五月未時；2026 流年命宮在午 → 午起正月逆數到五月是寅，寅起子時順數到未時是酉
    assert ly["ziwei.liuyue.2026.start"].value == "斗君法・正月流月命宮在酉"
    assert ly["ziwei.liuyue.2026.01"].value.startswith("流月命宮在酉＝流年田宅宮＝大限父母宮＝本命夫妻宮")
    assert ly["ziwei.liuyue.2026.02"].value.startswith("流月命宮在戌")                    # 每月順行一宮
    assert ly["ziwei.liuyue.2026.01"].note.startswith("國曆 2026/02/17–03/18")            # 2026 年農曆正月初一＝2/17
    assert "（庚寅）" in ly["ziwei.liuyue.2026.01"].label and "太陽化祿入" in ly["ziwei.liuyue.2026.01"].note   # 丙年正月庚寅，庚干太陽化祿
    assert [k for k, f in ly.items() if "本月" in f.note] == ["ziwei.liuyue.2026.10"]   # 12/6 是農曆十月


def test_month_branch_method(mei):
    ly = _ly(cast("ziwei", mei, today=TODAY, overrides={"ziwei": {"liuyue_method": "month_branch"}}, with_alternatives=False))
    assert ly["ziwei.liuyue.2026.01"].value.startswith("流月命宮在寅") and ly["ziwei.liuyue.2026.12"].value.startswith("流月命宮在丑")
    assert "liuyue_method" in schema()["ziwei"]


def test_leap_month_rules():
    # 2025 有閏六月（國曆 7/25–8/22）
    split = _lunar_month_ranges(2025, "split")
    assert [(a.isoformat(), e.isoformat()) for a, e in split[6]][1] == ("2025-07-25", "2025-08-08")
    assert split[7][0][0].isoformat() == "2025-08-09"
    assert len(_lunar_month_ranges(2025, "same")[6]) == 2 and len(_lunar_month_ranges(2025, "same")[7]) == 1
    assert _lunar_month_ranges(2025, "next")[7][0][0].isoformat() == "2025-07-25"
    assert all(len(v) == 1 for v in _lunar_month_ranges(2026, "split").values())         # 2026 沒有閏月


def test_prompt_and_reading(mei):
    assert "不要自己推算斗君" in system_prompt(load_persona(), "ziwei")
    r, _ = make_reading("ziwei", mei, today=TODAY)
    assert r.checks["passed"], r.checks
