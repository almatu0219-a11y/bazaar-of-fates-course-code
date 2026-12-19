"""紫微格局掃描（位置條件，不判吉凶）：fortune/ziwei/patterns.py。用假盤測每一類條件，再用真盤測接線。"""
from datetime import date
from types import SimpleNamespace as NS

from fortune.birth import BirthInput
from fortune.chart import ziwei_chart
from fortune.ziwei import engine as Z
from fortune.ziwei import layers as LY
from fortune.ziwei import geju as G
from fortune.ziwei import patterns as P

NAMES = ["命宮", "兄弟宮", "夫妻宮", "子女宮", "財帛宮", "疾厄宮", "遷移宮", "交友宮", "官祿宮", "田宅宮", "福德宮", "父母宮"]


def fake(life: str = "寅", stars: dict | None = None, hua: dict | None = None):
    """life：命宮地支；stars：{地支: [星…]}（主星自動分到 major）；hua：{地支: {星: 化X}}。宮名逆行排。"""
    li = Z.BRANCHES.index(life)
    majors = {"紫微", "天機", "太陽", "武曲", "天同", "廉貞", "天府", "太陰", "貪狼", "巨門", "天相", "天梁", "七殺", "破軍"}
    pal = []
    for b, br in enumerate(Z.BRANCHES):
        ss = (stars or {}).get(br, [])
        pal.append(NS(name=NAMES[(li - b) % 12], branch=br, stem="甲", major=[s for s in ss if s in majors],
                      lucky=[], unlucky=[], other=[s for s in ss if s not in majors], minor=[], hua=(hua or {}).get(br, {})))
    return NS(palaces=pal)


def names(c, ys="甲"):
    return {(x["name"], x["palace"]) for x in P.scan(c, year_stem=ys)}


def test_jia_pairs_both_sides_and_not_same_side():
    c = fake("寅", {"丑": ["左輔"], "卯": ["右弼"], "子": ["文昌", "文曲"]})
    got = {x["palace"]: x["value"] for x in P.scan(c, year_stem="甲")}
    assert got["命宮"] == "輔弼夾"
    assert all("昌曲夾" not in v for v in got.values())       # 同在一側不算


def test_yangtuo_jia_ji():
    c = fake("寅", {"丑": ["陀羅"], "卯": ["擎羊"], "寅": ["武曲"]}, hua={"寅": {"武曲": "化忌"}})
    assert next(x for x in P.scan(c, year_stem="甲") if x["palace"] == "命宮")["value"] == "羊陀夾、羊陀夾忌"


def test_jiji_needs_both_sides():
    c = fake("寅", {"丑": ["太陽"], "卯": ["廉貞"], "辰": ["文曲"]})
    got = P.jiji(c, {"生年": "太陽", "大限": "廉貞", "流年": "文曲"})
    assert [x["palace"] for x in got] == ["命宮"]                # 卯宮兩鄰是寅（沒忌）和辰，不算夾
    assert got[0]["value"] == "忌夾：兄弟宮有生年太陽忌，父母宮有大限廉貞忌"
    assert P.jiji(c, {"生年": "太陽"}) == []


def gnames(c):
    return {(x["name"], x["palace"]) for x in G.scan(c)}


def test_fuxiang_two_layers():
    # 2026-12-19 移到 geju.py（三層條件）；命寅（宮名逆行）：財帛在戌、官祿在午
    assert ("府相朝垣", "命宮") in gnames(fake("寅", {"午": ["天府"], "戌": ["天相"]}))
    assert ("府相之會", "命宮") in gnames(fake("寅", {"戌": ["天府"], "午": ["天相"]}))
    assert not any(n.startswith("府相") for n, _ in gnames(fake("寅", {"卯": ["天府"], "戌": ["天相"]})))
    assert not any(n.startswith("府相") for n, _ in names(fake("寅", {"午": ["天府"], "戌": ["天相"]})))   # 位置掃描不再重複列


def test_riyue():
    assert ("日月同宮", "財帛宮") in names(fake("巳", {"丑": ["太陽", "太陰"]}))
    assert ("日麗中天", "命宮") in names(fake("午", {"午": ["太陽"]}))
    assert ("日麗中天", "命宮") not in names(fake("午", {"午": ["太陽", "天梁"]}))
    assert ("月朗天門", "命宮") in names(fake("亥", {"亥": ["太陰"]}))


def test_zhihua_same_palace_only():
    assert ("煞星制化候選", "命宮") in names(fake("寅", {"寅": ["天府", "擎羊"]}))
    assert ("煞星制化候選", "命宮") not in names(fake("寅", {"寅": ["天府"], "申": ["擎羊"]}))
    assert ("煞星制化候選", "命宮") not in names(fake("寅", {"寅": ["紫微", "擎羊"]}))   # 紫微只配火鈴


def test_sanqi_birth_sihua_in_sizheng():
    hua = {"寅": {"武曲": "化祿"}, "午": {"太陽": "化權"}, "戌": {"天同": "化科"}}
    assert ("三奇加會", "命宮") in gnames(fake("寅", hua=hua))     # 2026-12-19 移到 geju.py，名稱照知識卡
    hua["午"] = {}
    hua["卯"] = {"太陽": "化權"}
    assert ("三奇加會", "命宮") not in gnames(fake("寅", hua=hua))


def test_matou_and_xiongsu():
    c = fake("午", {"午": ["天同", "太陰", "擎羊"], "寅": ["火星", "鈴星", "地空", "地劫"]})
    assert ("馬頭帶箭（同陰丙年）", "命宮") in names(c, "丙")
    assert ("馬頭帶箭（同陰丙年）", "命宮") not in names(c, "甲")
    c = fake("午", {"午": ["貪狼", "擎羊"], "子": ["紫微"], "寅": ["地空", "地劫"]})
    assert ("馬頭帶箭（貪狼戊年）", "命宮") in names(c, "戊")
    v = next(x for x in P.scan(fake("申", {"申": ["廉貞"]}), year_stem="甲") if x["name"] == "雄宿朝元")["value"]
    assert "現代說法" in v and "古文" in v
    assert ("雄宿朝元", "命宮") not in names(fake("子", {"子": ["廉貞"]}))


def test_kongku():
    c = fake("寅", {"辰": ["地空"], "子": ["天府"]})
    got = {x["palace"]: x for x in P.scan(c, year_stem="甲") if x["name"] == "空亡破庫候選"}
    assert "四墓" in got[c.palaces[4].name]["value"]
    assert c.palaces[0].name not in got                          # 天府落宮沒有空曜就不列


def test_real_chart_wiring():
    b = BirthInput(birth_date=date(1985, 11, 2), birth_time="10:30", gender="male")
    ch = ziwei_chart(b, today=date(2026, 12, 11))
    pats = [f for f in ch.facts if f.id.startswith(("ziwei.pattern.", "ziwei.jiaji."))]
    for f in pats:
        assert "未判" in f.note and f.group == "格局（位置）"
    for f in pats:
        if f.id.startswith("ziwei.pattern."):
            assert LY.keep_for("daxian", f.id) and LY.keep_for("liunian", f.id)
        else:
            assert LY.keep_for("liunian", f.id) and not LY.keep_for("daxian", f.id)
