"""紫微飛星（宮干飛化、忌轉忌、祿隨忌走、暗合宮）：fortune/ziwei/feixing.py。"""
from datetime import date

from fortune.birth import BirthInput
from fortune.chart import ziwei_chart
from fortune.reading import checks as K
from fortune.ziwei import engine as Z
from fortune.ziwei import feixing as FX
from fortune.ziwei import layers as LY

TODAY = date(2026, 12, 10)
B = BirthInput(birth_date=date(1985, 11, 2), birth_time="10:30", gender="male")


def _c():
    return ziwei_chart(B, today=TODAY)


def test_anhe_pairs():
    pairs = {("子", "丑"), ("寅", "亥"), ("卯", "戌"), ("辰", "酉"), ("巳", "申"), ("午", "未")}
    for b in range(12):
        a = FX.anhe(b)
        assert FX.anhe(a) == b
        assert tuple(sorted((Z.BRANCHES[b], Z.BRANCHES[a]), key=Z.BRANCHES.index)) in pairs


def test_flies_follow_stem_and_star_position():
    pal = sorted(_c().payload["palaces"], key=lambda p: Z.BRANCHES.index(p["branch"]))
    for b, p in enumerate(pal):
        for (h, s, t), (s2, h2) in zip(FX.flies(pal, b), zip(Z.sihua_for(p["stem"]), Z.HUA_NAMES)):
            assert (h, s) == (h2, s2)
            assert s in set(pal[t]["major"] + pal[t]["lucky"] + pal[t]["unlucky"] + pal[t]["other"])


def test_feihua_fact_chain():
    c = _c()
    f = c.fact("ziwei.feihua.夫妻宮")
    # 夫妻宮己干：武曲祿、貪狼權、天梁科、文曲忌；文曲在官祿宮 → 忌入官祿、沖夫妻；官祿宮乙干再飛太陰忌入遷移
    assert f.value == "祿→子女宮、權→疾厄宮、科→本宮（自化）、忌→官祿宮（沖夫妻宮）"
    # 追 3 站：官祿（乙）太陰忌→遷移；遷移（丁）巨門忌→財帛；財帛（己）文曲忌→官祿＝飛回走過的宮，停止
    assert "忌轉忌：忌落官祿宮後，第1站：官祿宮宮干乙飛太陰化忌入遷移宮（沖命宮）→第2站：遷移宮宮干丁飛巨門化忌入財帛宮（沖福德宮）→第3站：財帛宮宮干己飛文曲化忌入官祿宮（沖夫妻宮）（飛回走過的宮，停止" in f.note
    assert "祿隨忌走：祿入子女宮，最後跟著忌落到官祿宮" in f.note
    assert c.fact("ziwei.feiru.官祿宮").value == "財帛宮飛忌入、夫妻宮飛忌入"


def test_sanfang_has_anhe():
    c = _c()
    assert c.fact("ziwei.sanfang.官祿宮").value.endswith("；暗合兄弟宮")   # 官祿酉、兄弟辰：辰酉合
    assert "暗合兄弟宮（辰）" in c.fact("ziwei.sanfang.官祿宮").note


def test_overlay_feiji_and_clash():
    c = _c()
    f = c.fact("ziwei.overlay.2026.feiji")
    assert f.value.startswith("流年命宮（壬干）飛忌入流年財帛宮＝大限命宮＝本命子女宮")
    assert "流年忌" in c.fact("ziwei.overlay.2026.sihua").note


def test_layers_keep_feihua_only_with_natal():
    assert LY.keep_for("liunian", "ziwei.feihua.命宮") and LY.keep_for("daxian", "ziwei.feiru.命宮")
    assert not LY.keep_for("liuyue", "ziwei.feihua.命宮") and not LY.keep_for("liuri", "ziwei.feiru.命宮")


def test_check_flags_wrong_fly():
    c = _c()
    v = K._vocab_in_chart(c)

    class S:
        key = "love"
    ok = K._fly_issues(S, "x", "夫妻宮飛忌入官祿宮，工作牽動感情。", v)
    bad = K._fly_issues(S, "x", "夫妻宮飛忌入財帛宮。", v)
    flow = K._fly_issues(S, "x", "流年夫妻宮飛忌入財帛宮。", v)     # 流年宮名不核對
    assert ok == [] and flow == []
    assert bad and bad[0]["rule"] == "夫妻宮飛忌是入官祿宮，不是財帛宮"


def test_payload_fly_matches_facts():
    """畫面點宮看飛化（palaces[].fly）和給 AI 的飛化事實同一套。"""
    c = _c()
    pal = {p["name"]: p for p in c.payload["palaces"]}
    br = {p["branch"]: p["name"] for p in c.payload["palaces"]}
    f = pal["夫妻宮"]["fly"]
    assert (f["化祿"]["star"], br[f["化祿"]["to"]]) == ("武曲", "子女宮")
    assert br[f["化忌"]["to"]] == "官祿宮" and f["化科"]["to"] == pal["夫妻宮"]["branch"]


def test_ji_chain_stop_rules():
    pal = sorted(_c().payload["palaces"], key=lambda p: Z.BRANCHES.index(p["branch"]))
    for b in range(12):
        first, hops, why = FX.ji_chain(pal, b)
        assert len(hops) <= FX.JI_STEPS
        if hops:
            assert hops[0][0] == first
            assert why in ("已追 3 站", "自化忌，停在此宮", "飛回走過的宮，停止", "忌星不在盤上，停止")
            for (fr, _, to), nxt in zip(hops, hops[1:]):
                assert nxt[0] == to                   # 每一站從上一站的落點起飛
