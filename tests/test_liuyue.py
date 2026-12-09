"""八字流月（今年十二個月）交給 AI：干支用五虎遁、起訖日期依節氣、與本命四柱的合沖由程式算；個人盤與公司盤都有。"""

from datetime import date

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt
from fortune.reading.report import make_reading

TODAY = date(2026, 12, 6)


def _liuyue(c):
    return [f for f in c.facts if f.group == "流月"]


def test_twelve_months(mei):
    ms = _liuyue(cast("bazi", mei, today=TODAY))
    assert [f.id for f in ms] == [f"bazi.liuyue.2026.{i:02d}" for i in range(1, 13)]
    assert ms[0].value.startswith("庚寅") and ms[-1].value.startswith("辛丑")      # 丙午年：丙辛之年起庚寅
    assert ms[0].note.startswith("2026/02/04–03/05（立春起）")
    assert ms[-1].note.startswith("2027/01/05–02/04（小寒起）")                    # 臘月跨到隔年
    assert [f.id for f in ms if "本月" in f.note] == ["bazi.liuyue.2026.10"]       # 12/6 還在亥月（立冬–大雪）
    assert "日支亥與流月支巳相沖" in ms[3].note                                     # 小美日支亥，巳月相沖
    assert all("對喜用" in f.note and "與本命" in f.note for f in ms)


def test_before_lichun_uses_previous_year(mei):
    ms = _liuyue(cast("bazi", mei, today=date(2027, 1, 20)))                       # 還沒立春：仍是 2026 流年
    assert ms[0].id == "bazi.liuyue.2026.01" and "本月" in ms[-1].note


def test_company_has_liuyue_and_prompt_rule():
    co = BirthInput(kind="company", name="測試公司", birth_date="2015-03-02", shichen="巳", gender="male", place="台北")
    assert len(_liuyue(cast("bazi", co, today=TODAY))) == 12
    p = load_persona()
    assert "流月" in system_prompt(p, "bazi") and "「流年」段可點出" in system_prompt(p, "bazi")
    assert "八字以節氣換月" in system_prompt(p, "bazi") and "八字以節氣換月" not in system_prompt(p, "ziwei")   # 紫微另有自己的流月規則
    r, _ = make_reading("bazi", co, today=TODAY)
    assert r.checks["passed"], r.checks


def test_chat_recast_year_includes_months(mei):
    from fortune.chat.session import start_session, tool_recast_year
    sess = start_session(mei, today=TODAY)
    text, ev = tool_recast_year(sess, 2028)
    assert "bazi.liunian.2028" in ev and "bazi.liuyue.2028.01" in ev and len([e for e in ev if e.startswith("bazi.liuyue.")]) == 12
    assert not [e for e in ev if e.startswith("ziwei.liuyue.")]   # 紫微流年只疊本命、大限、流年三層，不帶流月  #                   # 紫微流月：起點＋十二個月
    assert "甲寅" in text                                                           # 戊申年：戊癸之年起甲寅
