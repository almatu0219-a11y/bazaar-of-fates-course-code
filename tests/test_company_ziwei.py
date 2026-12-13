"""公司紫微：盤照個人的算法排，十二宮改用公司的意思解讀（qiye.gong. 卡），六段同公司八字；合作與團隊看夫妻宮的三方四正（使用者 2026-12-10 改，不再加交友宮）。"""

from datetime import date

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.knowledge.store import load_cards, select_cards
from fortune.reading.persona import load_persona
from fortune.reading.prompt import COMPANY_RULE, COMPANY_ZIWEI_RULE, system_prompt
from fortune.reading.report import make_reading
from fortune.reading.sections import COMPANY_SECTIONS, SECTIONS, ZIWEI_PERSON, directions, sections_for
from fortune.ziwei.engine import PALACE_NAMES

TODAY = date(2026, 12, 6)
CO = {"kind": "company", "name": "測試公司", "birth_date": "2015-03-02", "shichen": "巳", "gender": "male", "place": "台北"}


def test_company_ziwei_chart_same_as_person():
    co = cast("ziwei", BirthInput(**CO), today=TODAY)
    person = cast("ziwei", BirthInput(**{**CO, "kind": "person"}), today=TODAY)
    assert co.payload["palaces"] == person.payload["palaces"]                    # 盤本身不變，只換解讀
    assert any(f.group == "疊宮" for f in co.facts) and any(f.group == "流月" for f in co.facts)


def test_palace_cards():
    cards = {k: c for k, c in load_cards().items() if k.startswith("qiye.gong.")}
    assert len(cards) == 12 and all(c.kind == "company" and c.system == "ziwei" for c in cards.values())
    assert {c.keywords[0] for c in cards.values()} == set(PALACE_NAMES)
    ids = [c.id for c in select_cards(cast("ziwei", BirthInput(**CO), today=TODAY))]
    assert set(cards) <= set(ids) and "gong.diegong" in ids
    assert not any(i.startswith("gong.") and i != "gong.diegong" for i in ids)  # 個人宮位卡（兄弟＝手足）不給公司盤


def test_person_ziwei_unchanged(mei):
    ids = [c.id for c in select_cards(cast("ziwei", mei, today=TODAY))]
    assert not any(i.startswith("qiye.") for i in ids) and "gong.ming" in ids
    p = load_persona()
    assert COMPANY_ZIWEI_RULE not in system_prompt(p, "ziwei") and sections_for("ziwei") == ZIWEI_PERSON
    assert "通論" not in next(d for d in directions(cast("ziwei", mei, today=TODAY)) if d.key == "love").reason


def test_sections_rules_and_reading():
    p = load_persona()
    assert COMPANY_ZIWEI_RULE in system_prompt(p, "ziwei", "company") and COMPANY_RULE not in system_prompt(p, "ziwei", "company")
    assert sections_for("ziwei", "company") == COMPANY_SECTIONS
    c = cast("ziwei", BirthInput(**CO), today=TODAY)
    love = next(d for d in directions(c) if d.key == "love")
    assert love.evidence == ["ziwei.palace.夫妻宮", "ziwei.sanfang.夫妻宮"] and "夫妻宮）三方四正" in love.reason and "交友宮" not in love.reason
    r, _ = make_reading("ziwei", BirthInput(**CO), today=TODAY)
    assert r.checks["passed"], r.checks
    assert [s.title for s in r.sections] == [t for _, t in COMPANY_SECTIONS]
    used = {x for s in r.sections for x in s.cards}
    assert any(x.startswith("qiye.gong.") for x in used)


def test_chat_has_both_charts_and_rules():
    from fortune.chat.session import _chat_system, start_session
    sess = start_session(BirthInput(**CO), today=TODAY)
    assert set(sess["charts"]) == {"bazi", "ziwei"}
    fixed, _ = _chat_system(sess, load_persona())
    assert COMPANY_RULE in fixed and COMPANY_ZIWEI_RULE in fixed
