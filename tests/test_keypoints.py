"""各段必寫重點（2026-12-13：解讀太籠統 → 程式先挑每段最關鍵的事，AI 必須逐條寫透）。"""

from datetime import date

import pytest

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading import hecan
from fortune.reading.keypoints import KEYPOINT_RULE, block, points
from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt, user_prompt
from fortune.reading.sections import directions, sections_for

TODAY = date(2026, 12, 13)
# 虛構的測試生日（公開 repo，不放真實個案）：各自挑到有對應特徵的盤
ZB = BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北")
BB = BirthInput(name="測試", birth_date="1983-02-15", birth_time="14:00", gender="female", place="台北")


@pytest.fixture(scope="module")
def zw():
    return cast("ziwei", ZB, today=TODAY)


@pytest.fixture(scope="module")
def bz():
    return cast("bazi", BB, today=TODAY)


def test_ziwei_points_catch_the_big_ones(zw):
    p = points(zw)
    assert "忌疊大限忌" in p["year"][0]                                  # 2026 流年忌疊大限忌：今年最要寫的事
    assert p["overview"][0].startswith("這十年的大限命宮落在本命")
    assert any("沖本宮" in x and "分量最重" in x for x in p["overview"])
    assert any("大限廉貞化忌入本宮" in x for x in p["wealth"])
    assert all(x.startswith("綜合傾向") for x in p["health"])
    assert all(len(v) <= 5 for v in p.values())   # 4 條＋飛化保留 1 條（2026-12-14）


def test_bazi_points(bz):
    p = points(bz)
    assert p["overview"][0].startswith("日主") and "都是喜用" in p["overview"][-1]
    assert p["love"][0].startswith("官殺（") and "（透出" in p["love"][0]       # 女命看官殺
    assert any("三合火局" in x for x in p["year"])                           # 2026 丙午與原局成火局
    assert any("比劫透出：月干比肩" in x for x in p["wealth"])
    male = points(cast("bazi", BirthInput(name="測試", birth_date="1983-02-15", birth_time="14:00", gender="male", place="台北"), today=TODAY))
    assert male["love"][0].startswith("財（")                              # 男命看財


def test_block_only_cites_existing_ids(zw, bz):
    import re
    for c in (zw, bz):
        text = block(c, sections_for(c.system, "person"))
        ids = {i.strip() for m in re.findall(r"（事實：(.*?)）", text) for i in m.split(",")}
        assert ids and ids <= set(c.fact_ids())


def test_prompts_include_points(zw, bz):
    from fortune.knowledge.store import select_cards
    up = user_prompt(zw, select_cards(zw), directions(zw))
    assert "=== 各段必寫重點" in up and "忌疊大限忌" in up
    assert KEYPOINT_RULE in system_prompt(load_persona(), "ziwei") and KEYPOINT_RULE in system_prompt(load_persona(), "bazi")
    assert KEYPOINT_RULE not in system_prompt(load_persona(), "meihua")
    hp = hecan.user_prompt(bz, zw, [], directions(bz), directions(zw), None)
    assert "・八字看法" in hp and "・紫微看法" in hp
    sp = hecan.system_prompt(load_persona(), "person")
    assert "（250–400 字）" in sp and "生活情境" in sp and KEYPOINT_RULE in sp


def test_company_and_question_have_no_points():
    co = cast("ziwei", BirthInput(kind="company", name="測試公司", birth_date="2015-03-02", birth_time="10:00", gender="male", place="台北"), today=TODAY)
    from fortune.knowledge.store import select_cards
    assert "必寫重點" not in user_prompt(co, select_cards(co), directions(co))
