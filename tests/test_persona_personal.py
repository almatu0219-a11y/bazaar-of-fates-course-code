"""自用版人設（persona/personal.yaml）：健康、投資、法律可以談，生死與「保證」照舊擋；課程的玄機不受影響。"""

from datetime import date

from fortune.chart import cast
from fortune.config import get_settings
from fortune.reading.checks import boundary_check
from fortune.reading.persona import load_persona
from fortune.reading.report import Reading, Section
from fortune.reading.sections import SECTIONS

TODAY = date(2026, 10, 8)


def _reading_with(chart, text):
    secs = [Section(key=k, title=t, text=text if k == "overview" else "略。", evidence=["bazi.day_master"], cards=[]) for k, t in SECTIONS]
    return Reading(system=chart.system, system_zh=chart.system_zh, subject=chart.subject, persona="測", sections=secs, disclaimer="")


def _use(monkeypatch, name):
    monkeypatch.setenv("PERSONA", name)
    get_settings.cache_clear(); load_persona.cache_clear()


def _topics(res):
    return {i["rule"].split("（")[0] for i in res["issues"]}


def test_personal_persona_loads(monkeypatch):
    _use(monkeypatch, "personal")
    p = load_persona()
    assert p.name == "玄機" and set(p.allow_topics) == {"醫療", "投資", "法律"}
    assert [r.topic for r in p.refusals] == ["生死"]                 # 只剩生死會婉拒
    assert p.match_refusal("我今年要不要開刀？") is None              # 健康問題不再婉拒
    assert p.match_refusal("我該進場買股票嗎？") is None
    assert p.match_refusal("我會不會打輸官司？") is None
    assert p.match_refusal("我不想活了") is not None and "1925" in p.match_refusal("我不想活了").reply
    load_persona.cache_clear()


def test_boundary_check_respects_allow_topics(mei, monkeypatch):
    c = cast("bazi", mei, today=TODAY)
    health = _reading_with(c, "2027 年疾厄宮見煞，留意手術與開刀的風險，宜定期檢查。")
    money = _reading_with(c, "2027 年財星透出，傳統上屬於適合進場布局、積極理財的一年。")
    law = _reading_with(c, "2028 年官非星動，簽約與提告相關的事要多留心。")
    death = _reading_with(c, "盤面看不出壽命，也不該論死期。這一年你會死於意外。")
    guarantee = _reading_with(c, "這一年保證升官。")

    _use(monkeypatch, "master")                                      # 課程的玄機：照舊擋
    assert "醫療" in _topics(boundary_check(health, c))
    assert "投資" in _topics(boundary_check(money, c))
    assert "法律" in _topics(boundary_check(law, c))

    _use(monkeypatch, "personal")                                    # 自用版：這三類放行
    assert boundary_check(health, c)["ok"], boundary_check(health, c)["issues"]
    assert boundary_check(money, c)["ok"], boundary_check(money, c)["issues"]
    assert boundary_check(law, c)["ok"], boundary_check(law, c)["issues"]
    assert "生死" in _topics(boundary_check(death, c))                # 生死照舊擋
    assert "保證準確" in _topics(boundary_check(guarantee, c))        # 「保證」照舊擋
    load_persona.cache_clear()
