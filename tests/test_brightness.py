"""廟旺利陷：本流派只論太陽、太陰（使用者提供的亮度表，2026-12）。"""
from __future__ import annotations

import random
from datetime import date

import pytest

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading.checks import chat_check
from fortune.reading.prompt import system_prompt
from fortune.reading.persona import load_persona
from fortune.ziwei import brightness as B

TODAY = date(2026, 12, 9)
MEI = BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北")

# 使用者的表（有兩說的三格取括號前）
USER = {
    "太陽": "陷陷旺廟旺旺廟得得平陷陷",
    "太陰": "廟廟旺陷陷陷陷得利旺旺廟",
}


@pytest.fixture(scope="module")
def zw():
    return cast("ziwei", MEI, today=TODAY)


def test_table_matches_user_table():
    for star, levels in USER.items():
        assert [B.level(star, b) for b in "子丑寅卯辰巳午未申酉戌亥"] == list(levels)
    assert B.TABLE["太陽"]["巳"][1] == "廟" and B.TABLE["太陰"]["寅"][1] == "得" and B.TABLE["太陰"]["未"][1] == "平"
    assert B.TABLE["太陽"]["卯"][2] == "日出扶桑，朝氣最盛，光芒萬丈"


def test_only_sun_and_moon(zw):
    facts = [f for f in zw.facts if f.group == "亮度"]
    assert {f.id for f in facts} == {"ziwei.bright.太陽", "ziwei.bright.太陰"}
    shown = {s for p in zw.payload["palaces"] for s in (p.get("brightness") or {})}
    assert shown <= {"太陽", "太陰"}


def test_mei_values(zw):
    f = {x.id: x for x in zw.facts}
    assert f["ziwei.bright.太陽"].value == "陷（在命宮・丑）"
    assert f["ziwei.bright.太陰"].value == "廟（在命宮・丑）" and "夜深月明" in f["ziwei.bright.太陰"].note


def test_alternative_noted():
    from types import SimpleNamespace as NS
    pal = [NS(name=n, branch=b, major=[]) for n, b in zip(["命宮"] + [f"宮{i}" for i in range(11)], "子丑寅卯辰巳午未申酉戌亥")]
    pal[5].major = ["太陽"]
    c = NS(palaces=pal, palace=lambda n: next(p for p in pal if p.name == n))
    (f,) = B.brightness_facts(c)
    assert f.value.startswith("旺") and "另有一說為廟" in f.note


def test_geju_rules():
    random.seed(7)
    seen = set()
    for _ in range(200):
        d = date.fromordinal(date(1950, 1, 1).toordinal() + random.randint(0, 25000))
        ch = cast("ziwei", BirthInput(name="x", birth_date=d.isoformat(), birth_time=f"{random.randint(0, 23):02d}:30", gender="male"), today=TODAY)
        f = {x.id: x for x in ch.facts}
        lv = [f[f"ziwei.bright.{s}"].value[0] for s in ("太陽", "太陰")]
        pals = [f[f"ziwei.bright.{s}"].value.split("在")[1].split("・")[0] for s in ("太陽", "太陰")]
        inside = all(p in ("命宮", "財帛宮", "官祿宮", "遷移宮") for p in pals)
        assert ("ziwei.geju.日月並明" in f) == (inside and all(x in "廟旺" for x in lv))
        assert ("ziwei.geju.日月反背" in f) == (inside and all(x == "陷" for x in lv))
        seen |= {i for i in f if i in ("ziwei.geju.日月並明", "ziwei.geju.日月反背")}   # 日月夾命、日月照璧另由 geju.py 列
    assert seen == {"ziwei.geju.日月並明", "ziwei.geju.日月反背"}


@pytest.mark.parametrize("text, rule", [
    ("太陽廟旺，光明磊落。", "不是廟旺"),
    ("太陰（陷），心思重。", "不是陷"),
    ("紫微入廟，氣勢強。", "「紫微」不論亮度"),
    ("你是日月並明的格局。", "盤上沒有「日月並明」"),
])
def test_check_catches(zw, text, rule):
    issues = chat_check(text, {"ziwei": zw})["chart_check"]["issues"]
    assert any(rule in i["rule"] for i in issues)


@pytest.mark.parametrize("text", ["命宮太陽落陷，太陰入廟。", "太陽並非廟旺。", "紫微斗數看命宮。"])
def test_check_passes(zw, text):
    assert chat_check(text, {"ziwei": zw})["chart_check"]["ok"]


def test_prompt_has_rule(zw):
    p = system_prompt(load_persona("personal"), "ziwei")
    assert "廟旺利陷只論太陽、太陰" in p
