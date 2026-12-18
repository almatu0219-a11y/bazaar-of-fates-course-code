"""八字流年犯太歲（使用者 2026-12-18）：出生年支對流年地支，值／沖／刑／害／破。
後端查表、流年事實的註記、大運流年表的欄位、網頁換算一致、公司盤不標、說明卡挑得到。"""

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from fortune.bazi import engine as E
from fortune.bazi.extras import taisui, taisui_text
from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.knowledge.store import select_cards

WEB = Path(__file__).resolve().parent.parent / "web"
NODE = shutil.which("node")


@pytest.mark.parametrize("birth, year, want", [
    ("午", "午", ["值", "刑"]),     # 自刑支：值又刑
    ("子", "子", ["值"]),
    ("子", "午", ["沖"]),
    ("子", "卯", ["刑"]),
    ("寅", "巳", ["刑", "害"]),
    ("巳", "申", ["刑", "破"]),
    ("子", "未", ["害"]),
    ("子", "酉", ["破"]),
    ("子", "辰", []),               # 三合，不算犯
    ("丑", "未", ["沖", "刑"]),
])
def test_taisui_table(birth, year, want):
    assert taisui(birth, year) == want
    assert taisui(year, birth) == want                      # 關係對稱


def test_every_branch_has_value_and_chong_each_year():
    for y in E.BRANCHES:
        hit = [b for b in E.BRANCHES if "值" in taisui(b, y)]
        assert hit == [y]
        assert len([b for b in E.BRANCHES if "沖" in taisui(b, y)]) == 1


def _person():
    return BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", longitude=121.5)


def test_liunian_fact_note_and_dayun_table():
    c = cast("bazi", _person(), today=date(2026, 6, 1))
    yb = c.payload["pillars"][0]["branch"] if c.payload["pillars"][0]["name"] == "年柱" else None
    assert yb == "午"                                       # 1990-06-15 庚午年
    f = next(x for x in c.facts if x.id == "bazi.liunian.2026")    # 丙午年：值太歲＋自刑
    assert "犯太歲：值太歲、刑太歲（生肖屬馬）" in f.note and f.note.endswith("・今年")
    f27 = next(x for x in c.facts if x.id == "bazi.liunian.2027")  # 丁未：午未六合，不犯
    assert "犯太歲" not in f27.note
    rows = {ln["year"]: ln["taisui"] for d in c.payload["dayun"] for ln in d["liunian"]}
    assert rows[2026] == ["值", "刑"] and rows[2020] == ["沖"] and rows[2027] == []
    assert any(card.id == "shensha.taisui" for card in select_cards(c))


def test_company_chart_not_marked():
    b = BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", longitude=121.5, kind="company")
    c = cast("bazi", b, today=date(2026, 6, 1))
    assert not any("犯太歲" in x.note for x in c.facts if x.id.startswith("bazi.liunian."))


def test_prompt_has_taisui_rule():
    from fortune.reading.prompt import _LIUYUE_RULE
    assert "犯太歲" in _LIUYUE_RULE and "不可寫成凶兆" in _LIUYUE_RULE


@pytest.mark.skipif(NODE is None, reason="沒有 node")
def test_web_taisui_matches_backend():
    src = (WEB / "render.js").read_text(encoding="utf-8")
    js = ("const document = { createElement: () => ({}) };\n" + src +
          "\nconsole.log(JSON.stringify([...BZ_BRANCHES].map((a) => [...BZ_BRANCHES].map((b) => taisuiOf(a, b)))))")
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [[taisui(a, b) for b in E.BRANCHES] for a in E.BRANCHES]
    assert taisui_text("子", "午") == "沖太歲"
