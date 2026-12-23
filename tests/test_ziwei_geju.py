"""紫微格局三層條件（2026-12-19，第一組 17 個＋第二組 14 個）：fortune/ziwei/geju.py。用假盤測每一格的成格、加分、破格條件。"""
from types import SimpleNamespace as NS

from fortune.ziwei import brightness as B
from fortune.ziwei import geju as G
from tests.test_ziwei_patterns import fake


def got(c):
    return {x["name"]: x for x in G.scan(c)}


def test_zifu_and_kongjie_breaking():
    x = got(fake("寅", {"寅": ["紫微", "天府", "地空"], "午": ["左輔"], "戌": ["右弼"]}))["紫府同宮"]
    assert x["palace"] == "命宮" and "命宮三方見左輔、右弼" in x["bonus_hit"] and "同宮有地空或地劫" in x["break_hit"]
    assert "紫府同宮" not in got(fake("午", {"寅": ["紫微", "天府"]}))       # 不在命宮不列（2026-12-20 改）


def test_yangliang_changlu_needs_all_four():
    stars = {"午": ["太陽"], "戌": ["天梁"], "申": ["文昌"], "寅": ["祿存"]}      # 命寅：三方 寅午戌申
    x = got(fake("寅", stars))["陽梁昌祿"]
    assert ("太陽廟旺（本站亮度表）" in x["bonus_hit"]) == (B.level("太陽", "午") in B.BRIGHT)
    stars["申"] = []
    stars["卯"] = ["文昌"]
    assert "陽梁昌祿" not in got(fake("寅", stars))


def test_huotan_lingtan():
    g = got(fake("寅", {"寅": ["貪狼"], "戌": ["火星"], "申": ["鈴星"]}, hua={"寅": {"貪狼": "化祿"}}))
    assert g["火貪"]["palace"] == "命宮" and g["火貪"]["bonus_hit"] == ["貪狼化祿或化權"]
    assert "鈴貪" in g                                             # 鈴星在貪狼對宮也算會照
    assert "火貪" not in got(fake("寅", {"寅": ["貪狼"], "卯": ["火星"]}))   # 不在貪狼三方
    assert "火貪" not in got(fake("寅", {"午": ["貪狼"], "戌": ["火星"]}))   # 貪狼在命宮三方但沒坐命（2026-12-20 改）


def test_shapolang_and_qisha_chaodou():
    g = got(fake("寅", {"寅": ["七殺", "擎羊"]}))
    assert "殺破狼" in g and g["七殺朝斗"]["break_hit"] == ["命宮有四煞"]
    assert "七殺朝斗" not in got(fake("卯", {"卯": ["七殺"]}))


def test_jiyue_tongliang_and_wenxing():
    g = got(fake("寅", {"寅": ["天機", "文昌", "文曲"], "午": ["太陰"], "戌": ["天同"], "申": ["天梁"]}, hua={"寅": {"文曲": "化忌"}}))
    assert "機月同梁" in g and "命宮三方見文昌或文曲" in g["機月同梁"]["bonus_hit"]
    assert "文昌、文曲同在命宮" in g["文星朝命"]["bonus_hit"] and "文昌或文曲生年化忌" in g["文星朝命"]["break_hit"]


def test_lu_patterns():
    g = got(fake("寅", {"申": ["天馬", "祿存"]}))
    assert g["祿馬交馳"]["palace"] == "遷移宮" and g["祿馬交馳"]["bonus_hit"]
    g = got(fake("寅", {"申": ["祿存"], "寅": ["武曲"]}, hua={"寅": {"武曲": "化祿"}}))
    assert "祿合鴛鴦" in g                                         # 化祿在命宮、祿存在遷移宮對拱
    assert "祿合鴛鴦" not in got(fake("寅", {"午": ["祿存"], "子": ["武曲"]}, hua={"子": {"武曲": "化祿"}}))   # 不在命遷（2026-12-20 改）
    g = got(fake("寅", {"寅": ["武曲"], "亥": ["祿存"]}, hua={"寅": {"武曲": "化祿"}}))
    assert "明祿暗祿" in g                                         # 寅的暗合宮是亥
    assert "明祿暗祿" not in got(fake("寅", {"寅": ["武曲"], "子": ["祿存"]}, hua={"寅": {"武曲": "化祿"}}))


def test_gui_and_zuoyou():
    assert "坐貴向貴" in got(fake("寅", {"寅": ["天魁"], "申": ["天鉞"]}))
    assert "坐貴向貴" not in got(fake("寅", {"寅": ["天魁"], "午": ["天鉞"]}))
    assert "左右同宮" in got(fake("寅", {"寅": ["左輔", "右弼"]}))
    assert "左右同宮" not in got(fake("寅", {"午": ["左輔", "右弼"]}))     # 不在命宮也不在身宮（假盤沒有身宮）


def test_jia_ming():
    g = got(fake("寅", {"丑": ["文昌"], "卯": ["文曲"], "寅": ["天魁"]}))
    assert g["昌曲夾命"]["bonus_hit"] == ["命宮本身有吉星或生年祿權科"]
    g = got(fake("寅", {"丑": ["陀羅"], "卯": ["擎羊"], "寅": ["武曲"]}, hua={"寅": {"武曲": "化忌"}}))
    assert "羊陀夾忌" in g["羊陀夾命"]["required"] and not g["羊陀夾命"]["bonus_miss"]


def test_facts_and_text():
    c = fake("寅", {"寅": ["紫微", "天府"], "申": ["天馬", "祿存"]})
    fs = G.facts(c, Fact=lambda **k: NS(**k))
    ids = {f.id for f in fs}
    assert {"ziwei.geju.紫府同宮", "ziwei.geju.祿馬交馳"} <= ids
    f = next(f for f in fs if f.id == "ziwei.geju.祿馬交馳")
    assert f.group == "格局" and f.label == "格局（三層條件）" and "成格條件符合" in f.value
    assert f.note.startswith("加分條件：有（落在命宮、遷移宮或財帛宮）") and f.note.endswith("不判吉凶、不分上下格")


def test_web_covered_list_matches_backend():
    import re
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "web" / "render.js").read_text(encoding="utf-8")
    body = js[js.index("const GEJU_COVERED"):js.index("]);", js.index("const GEJU_COVERED"))]
    assert set(re.findall(r"'([^']+)'", body)) == G.COVERED


# ---------------------------------------------------------------- 第二組（命寅：三方 寅午戌申；丑兄弟、卯父母、巳田宅、午官祿）
def test_junchen_and_fubi():
    # 只有左右不算君臣慶會（2026-12-23 照課堂：要集全左右、魁鉞、府相）
    g = got(fake("寅", {"寅": ["紫微"], "午": ["左輔", "地空"], "戌": ["右弼", "地劫", "文昌"]}, hua={"寅": {"紫微": "化權"}}))
    assert "君臣慶會" not in g and "輔弼拱主" in g
    g = got(fake("寅", {"寅": ["紫微", "天府"], "午": ["左輔", "地空", "天魁"], "戌": ["右弼", "地劫", "文昌", "天相"], "申": ["天鉞"]},
                 hua={"寅": {"紫微": "化權"}}))
    assert "天府、天相" in g["君臣慶會"]["required"]
    assert {"命宮三方見文昌或文曲", "紫微生年化權"} <= set(g["君臣慶會"]["bonus_hit"])
    assert g["君臣慶會"]["break_hit"] == ["命宮三方地空、地劫兩顆都在"] and "輔弼拱主" in g
    g = got(fake("寅", {"寅": ["紫微"], "丑": ["左輔"], "卯": ["右弼"]}))
    assert "君臣慶會" not in g and "夾命" in g["輔弼拱主"]["required"]
    assert "輔弼拱主" not in got(fake("寅", {"寅": ["天機"], "午": ["左輔"], "戌": ["右弼"]}))


def test_shizhong_and_ju_patterns():
    g = got(fake("子", {"子": ["巨門", "擎羊"]}, hua={"子": {"巨門": "化忌"}}))
    assert g["石中隱玉"]["break_hit"] == ["巨門生年化忌", "命宮有四煞"]
    assert "石中隱玉" not in got(fake("辰", {"辰": ["巨門"]}))
    g = got(fake("寅", {"寅": ["巨門", "太陽"]}))
    assert "在寅" in g["巨日同宮"]["bonus_hit"]
    assert "機巨居卯" in got(fake("卯", {"卯": ["天機", "巨門"]}))
    assert "機巨居卯" not in got(fake("酉", {"酉": ["天機", "巨門"]}))


def test_mingzhu_chuhai():
    assert "明珠出海" in got(fake("未", {"卯": ["太陽"], "亥": ["太陰"]}))
    assert "明珠出海" not in got(fake("未", {"未": ["天同"], "卯": ["太陽"], "亥": ["太陰"]}))   # 命宮有主星
    assert "明珠出海" not in got(fake("未", {"丑": ["太陽", "太陰"]}))


def test_wutan_tongxing():
    g = got(fake("丑", {"丑": ["武曲", "貪狼", "陀羅"], "巳": ["火星"]}))
    assert g["武貪同行"]["bonus_hit"] == ["命宮三方見火星或鈴星"] and g["武貪同行"]["break_hit"]
    assert "武貪同行" in got(fake("辰", {"辰": ["貪狼"], "戌": ["武曲"]}))
    assert "武貪同行" not in got(fake("寅", {"辰": ["貪狼"], "戌": ["武曲"]}))   # 都不在命宮


def test_shuanglu_and_sun_moon():
    assert "雙祿朝垣" in got(fake("寅", {"午": ["祿存"], "戌": ["武曲"]}, hua={"戌": {"武曲": "化祿"}}))
    assert "雙祿朝垣" not in got(fake("寅", {"午": ["祿存"], "卯": ["武曲"]}, hua={"卯": {"武曲": "化祿"}}))
    g = got(fake("卯", {"卯": ["太陽"]}, hua={"卯": {"太陽": "化忌"}}))
    assert g["日照雷門"]["break_hit"] == ["太陽生年化忌"]
    assert "日照雷門" not in got(fake("寅", {"卯": ["太陽"]}))      # 卯是父母宮
    assert got(fake("子", {"子": ["太陰"]}))["月生滄海"]["palace"] == "命宮"
    assert got(fake("寅", {"丑": ["太陽", "太陰"]})).get("日月照璧") is None     # 丑是兄弟宮
    assert "日月照璧" in got(fake("戌", {"丑": ["太陽", "太陰"]}))           # 命戌：丑是田宅宮


def test_riyue_jiaming():
    g = got(fake("寅", {"丑": ["太陽"], "卯": ["太陰"]}))
    x = g["日月夾命"]
    assert ("太陽或太陰落陷（本站亮度表）" in x["break_hit"]) == (B.level("太陽", "丑") in B.DARK or B.level("太陰", "卯") in B.DARK)


def test_yangren_and_cailu_jiama():
    assert "羊刃入廟" in got(fake("辰", {"辰": ["擎羊", "文昌"]}))
    assert "羊刃入廟" not in got(fake("辰", {"辰": ["擎羊"]}))           # 命宮沒有吉星
    assert "羊刃入廟" not in got(fake("寅", {"寅": ["擎羊", "文昌"]}))
    g = got(fake("寅", {"寅": ["天馬", "地劫"], "丑": ["武曲"], "卯": ["祿存"]}))
    assert g["財祿夾馬"]["break_hit"] == ["命宮有地空或地劫"]


# ---------------------------------------------------------------- AI 查核（2026-12-20）：盤上沒有的格局、拿格局論吉凶
import pytest  # noqa: E402

from fortune.birth import BirthInput  # noqa: E402
from fortune.chart import cast  # noqa: E402
from fortune.reading.checks import chat_check  # noqa: E402


@pytest.fixture(scope="module")
def mei_zw():
    from datetime import date
    c = cast("ziwei", BirthInput(birth_date="1990-06-15", birth_time="14:30", gender="female", place="台北", longitude=121.5),
             today=date(2026, 10, 8), with_alternatives=False)
    assert {"ziwei.geju.文星朝命", "ziwei.geju.祿馬交馳"} <= {f.id for f in c.facts}
    return c


def rules(text, c):
    return [i["rule"] for i in chat_check(text, {"ziwei": c})["chart_check"]["issues"]]


@pytest.mark.parametrize("text, want", [
    ("你的命盤有君臣慶會，身邊常有人幫忙。", "盤上沒有「君臣慶會」格局"),
    ("這是巨機同臨的組合，腦筋動得快。", "盤上沒有「巨機同臨」（本站叫「機巨居卯」）格局"),
    ("祿馬交馳是上格，一生富貴。", "格局只列條件，不判吉凶、不分上下格（寫到「上格」）"),
    ("你的格局很高，天生好命。", "格局只列條件，不判吉凶、不分上下格（寫到「格局很高」）"),
    ("祿馬交馳出現破格條件，所以這個格局沒用了。", "格局只列條件，不判吉凶、不分上下格（寫到「破格條件，所以這個格局沒用」）"),
])
def test_check_catches_geju(mei_zw, text, want):
    assert want in rules(text, mei_zw)


@pytest.mark.parametrize("text", [
    "文星朝命讓你重視表達，祿馬交馳代表在變動中找機會。",
    "你沒有君臣慶會，但身邊仍有朋友支持。",
    "所謂君臣慶會，是指紫微坐命、左右會照。",
    "格局只列條件，不分上下格，也不代表好命或壞命。",
    "這個大限走到殺破狼的位置，變動會比較多。",
])
def test_check_allows_geju(mei_zw, text):
    assert not [r for r in rules(text, mei_zw) if "格局" in r], rules(text, mei_zw)


def test_zizhan_board_hides_geju_rows():
    """紫占的占盤不列格局（2026-12-20 使用者決定）：三列格局膠囊都要看 payload.zizhan。"""
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "web" / "render.js").read_text(encoding="utf-8")
    for fn in ("renderGeju(chart)", "renderPatterns(p.enrich)", "renderPosPatterns(chart)"):
        assert f"!p.zizhan && {fn}" in js, fn


def test_sanqi_ji_not_break_and_best_positions_20261223():
    """課堂第二課（2026-12-23）：三奇加會仍只看命宮；命宮有化忌不算破格；三奇放對位置（祿財帛、權官祿、科命遷）加分。"""
    g = got(fake("寅", {"寅": ["紫微", "天府", "文曲"], "戌": ["武曲"], "午": ["太陽"]},
                 hua={"寅": {"紫微": "化科", "文曲": "化忌"}, "戌": {"武曲": "化祿"}, "午": {"太陽": "化權"}}))
    s = g["三奇加會"]
    assert s["break_hit"] == []
    assert {"生年化祿在財帛宮", "生年化權在官祿宮", "生年化科在命宮或遷移宮"} <= set(s["bonus_hit"])
