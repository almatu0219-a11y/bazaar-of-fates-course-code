"""紫微吉凶判定（使用者流派 2026-12-10，fortune/ziwei/judge.py）：以合成的十二宮逐條驗規則。"""
import re
from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.reading.sections import directions
from fortune.ziwei import judge as J
from fortune.ziwei.engine import BRANCHES, PALACE_NAMES


def _pal(**stars):
    """子宮＝命宮的十二宮；stars={地支: dict(major=…, lucky=…, unlucky=…)}。"""
    out = []
    for b, br in enumerate(BRANCHES):
        s = stars.get(br, {})
        out.append({"name": PALACE_NAMES[(0 - b) % 12], "branch": br, "major": s.get("major", []),
                    "lucky": s.get("lucky", []), "unlucky": s.get("unlucky", []), "other": [], "hua": {}})
    return out


def test_sanfang_and_relation():
    assert J.sanfang(0) == (6, 4, 8)                                   # 子：對午、三合辰申
    assert J.relation("水", "火") == "星剋宮：內耗衝突" and J.relation("木", "水") == "宮生星：得地生扶"
    assert J.relation("火", "土") == "星生宮：付出、洩氣" and J.relation("木", "金") == "宮剋星：受制" and J.relation("土", "土") == "比和：穩定"


def test_hua_weights():
    pal = _pal()
    assert J.score(pal, 0, [("生年", "甲", "化祿", 0)])[0] == 2
    assert J.score(pal, 0, [("生年", "甲", "化祿", 4)])[0] == 1          # 三合
    assert J.score(pal, 0, [("生年", "甲", "化權", 6)])[0] == 1          # 對宮也算三方
    assert J.score(pal, 0, [("生年", "甲", "化忌", 0)])[0] == -2
    assert J.score(pal, 0, [("生年", "甲", "化忌", 6)])[0] == -3         # 對宮沖
    assert J.score(pal, 0, [("生年", "甲", "化忌", 8)])[0] == -1


def test_lucky_amplifies_and_sha_needs_ji():
    pal = _pal(子={"lucky": ["文昌", "天魁"], "unlucky": ["擎羊"]})
    assert J.score(pal, 0, [])[0] == -3                               # 逢煞：文昌 −2、天魁 −1；擎羊沒化忌 0
    pal = _pal(子={"lucky": ["左輔", "天鉞"]})
    assert J.score(pal, 0, [("生年", "甲", "化祿", 4)])[0] == 1 + 2      # 祿入三方 +1，六吉放大 +2
    assert J.score(pal, 0, [])[0] == 0                                 # 沒有四化可放大
    pal = _pal(子={"unlucky": ["陀羅", "地空"]})
    assert J.score(pal, 0, [("生年", "甲", "化忌", 6)])[0] == -3 - 2     # 對宮忌沖 −3，煞被引爆 −2


def test_huotan_bonus():
    """火貪、鈴貪依講義（使用者 2026-12-16 選 A）：貪狼三方四正有火鈴，且三方四正有祿＋權或祿＋科才 +1。"""
    pal = _pal(子={"major": ["貪狼"], "unlucky": ["火星"]})
    assert J.score(pal, 0, [])[0] == 0                                  # 只有同宮、沒有祿權科：不加
    assert J.score(pal, 0, [("生年", "甲", "化祿", 4), ("生年", "乙", "化權", 8)])[0] == 1 + 1 + 1   # 祿、權入三合各 +1，火貪 +1
    assert J.score(pal, 0, [("生年", "甲", "化祿", 4), ("生年", "乙", "化忌", 0)])[0] == 1 - 2 - 1   # 只有祿沒有權科：不加；化忌引爆煞 −1
    pal = _pal(子={"major": ["貪狼"]}, 午={"unlucky": ["鈴星"]})      # 鈴星在對宮會照
    total, why = J.score(pal, 0, [("生年", "甲", "化祿", 0), ("生年", "乙", "化科", 6)])
    assert total == 2 + 1 + 1 and any(w.startswith("鈴貪") for w in why)
    pal = _pal(子={"major": ["貪狼"]}, 卯={"unlucky": ["火星"]})       # 卯不在子的三方四正
    assert J.score(pal, 0, [("生年", "甲", "化祿", 0), ("生年", "乙", "化科", 6)])[0] == 2 + 1


def test_verdict_threshold_and_facts(judged):
    assert [J.verdict(x) for x in (2, 1, 0, -1, -2)] == ["吉", "平", "平", "平", "凶"]
    c = cast("ziwei", BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female"))
    assert c.fact("ziwei.sanfang.命宮").value == "本宮命宮＋對宮遷移宮＋三合官祿宮、財帛宮；暗合兄弟宮"
    assert "五行：太陽丙火入丑土宮（星生宮：付出、洩氣）" in c.fact("ziwei.palace.命宮").note
    ov = next(d for d in directions(c) if d.key == "overview")
    assert ov.direction == "吉" and "生年太陽化祿入本宮 +2" in ov.reason and "ziwei.sanfang.命宮" in ov.evidence


def test_no_judgement_by_default():
    """使用者 2026-12-11：整個系統不判吉凶（問事除外）。方向留空、理由變中性重點（沒有分數與門檻），prompt 不要求照抄方向。"""
    from fortune.reading.persona import load_persona
    from fortune.reading.prompt import system_prompt, user_prompt
    from fortune.reading.sections import neutral
    for system in ("bazi", "ziwei"):
        c = cast(system, BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female"))
        ds = directions(c)
        assert all(d.direction == "" for d in ds)
        assert not any(re.search(r"總分|[+−-]\d|≥|≤|規則：", d.reason) for d in ds)
        sp, up = system_prompt(load_persona(), system), user_prompt(c, [], ds)
        assert "不下吉凶結論" in sp and "方向：吉／平／凶" not in sp and "程式整理的重點" in up
    assert neutral("命宮三方四正，總分 -4：生年天機化祿入本宮 +2；生年太陰化忌入對宮遷移宮沖本宮 −3（外部衝擊）（規則：≥+2 吉）") == \
        "命宮三方四正：生年天機化祿入本宮；生年太陰化忌入對宮遷移宮沖本宮（外部衝擊）"


def test_question_keeps_judgement():
    """問事（梅花、小六壬、大六壬）照舊判吉凶。"""
    from fortune.reading.sections import judging
    assert judging("meihua") and judging("xiaoliuren") and judging("bazi", "question")
    assert not judging("bazi") and not judging("ziwei") and not judging("hecan")
