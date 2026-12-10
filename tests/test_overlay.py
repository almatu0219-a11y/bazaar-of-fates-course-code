"""紫微疊宮（流年 → 大限 → 本命）：程式算出今年流年十二宮各疊到大限、本命的哪一宮，AI 只解讀。"""

from datetime import date

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.knowledge.store import select_cards
from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt
from fortune.reading.report import make_reading
from fortune.ziwei.engine import PALACE_NAMES

TODAY = date(2026, 12, 6)


def _ov(c):
    return {f.id: f for f in c.facts if f.group == "疊宮"}


def test_overlay_facts(mei):
    c = cast("ziwei", mei, today=TODAY)
    ov = _ov(c)
    assert list(ov) == [f"ziwei.overlay.2026.{n}" for n in PALACE_NAMES] + ["ziwei.overlay.2026.sihua", "ziwei.overlay.2026.feiji"]
    f = {x.id: x for x in c.facts}
    # 流年命宮所在的本命宮，跟原本的流年事實一致
    assert ov["ziwei.overlay.2026.命宮"].value.endswith("本命" + f["ziwei.liunian.2026"].value.split("本命")[1].split("（")[0])
    # 疊到「大限命宮」的那一宮，本命就是目前大限所在的宮
    dx_palace = f["ziwei.daxian.current"].value.split("（")[0]
    hit = [x for x in ov.values() if "疊大限命宮" in x.value]
    assert len(hit) == 1 and hit[0].value.endswith(f"本命{dx_palace}")
    # 小美（1990-06-15 14:30 女）2026：流年財帛疊大限遷移、本命田宅；流年四化丙干天同化祿入本命官祿
    assert ov["ziwei.overlay.2026.財帛宮"].value == "疊大限遷移宮、本命田宅宮"
    assert "天同化祿入流年子女宮＝大限疾厄宮＝本命官祿宮" in ov["ziwei.overlay.2026.sihua"].value
    assert "天同（生年化科、流年化祿）" in ov["ziwei.overlay.2026.子女宮"].note          # 庚干站台預設：天同化科


def test_overlay_without_daxian():
    c = cast("ziwei", BirthInput(birth_date="1990-06-15", birth_time="14:30", longitude=121.5), today=TODAY)   # 沒填性別
    ov = _ov(c)
    assert all(x.value.startswith("疊本命") for k, x in ov.items() if not k.endswith(("sihua", "feiji")))
    assert "大限資料不足" in ov["ziwei.overlay.2026.命宮"].note


def test_card_prompt_and_reading(mei):
    c = cast("ziwei", mei, today=TODAY)
    assert "gong.diegong" in [x.id for x in select_cards(c)]
    p = load_persona()
    assert "「疊宮」是程式算好的" in system_prompt(p, "ziwei") and "「疊宮」是程式算好的" not in system_prompt(p, "bazi")
    r, _ = make_reading("ziwei", mei, focus="今年財運如何？", today=TODAY)
    assert r.checks["passed"], r.checks


def test_chat_recast_year_includes_overlay(mei):
    from fortune.chat.session import start_session, tool_recast_year
    sess = start_session(mei, today=TODAY)
    _, ev = tool_recast_year(sess, 2028)
    assert "ziwei.overlay.2028.財帛宮" in ev and "ziwei.overlay.2028.sihua" in ev
