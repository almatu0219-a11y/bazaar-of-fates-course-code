"""健康提醒引動判定規則 V1.0 的八個驗收情境，加上 V1.1 收緊（2026-12-15 方案 E）。

V1.1：化忌引動後，要「落宮同時是兩層以上的指定宮位且有煞曜（同宮或對宮）」或「落在疾厄宮且同宮有煞曜」才是正式提醒，
否則降為觀察。原本只碰到本命疾厄宮（申）一層的情境，要測正式提醒的分級時，改把廉貞移到丑（本命命宮＝流年疾厄宮，兩層）。

用小美的盤（2026 年、目前大限在子女宮戌、大限與流年都是丙干 → 廉貞化忌）當底，
先把所有煞曜、七殺、坐守化忌清掉，再依情境放星，一次只驗一件事。
指定宮位：本命命宮丑、疾厄申、父母寅；大限命宮戌、父母亥、疾厄巳；流年命宮午、父母未、疾厄丑。
疾厄申的對宮是寅、三合是子與辰。大限、流年羊陀（丙干祿存在巳）：擎羊午、陀羅辰。
"""

import copy

import pytest

from fortune.birth import BirthInput
from fortune.school import resolve
from fortune.ziwei import engine as Z
from fortune.ziwei import health as H

YEAR = 2026
MEI = dict(name="小美", birth_date="1990-06-15", birth_time="10:00", place="台北")


def _clean(gender="female"):
    sc = resolve()
    c = Z.cast(BirthInput(**MEI, gender=gender), school=sc)
    c = copy.deepcopy(c)
    for p in c.palaces:
        p.unlucky = [s for s in p.unlucky if s not in H.SHA_YAO]
        p.major = [s for s in p.major if s not in H.BAD_MAJOR]
        p.hua = {s: h for s, h in p.hua.items() if h != "化忌"}
        p.self_hua = {s: h for s, h in (p.self_hua or {}).items() if h != "化忌"}
    return c, sc


def _run(c, sc, age=37):
    cur = c.current_daxian(age) if "gender" not in c.missing else None
    return {f.id: f for f in H.health_facts(c, cur, YEAR, sc.ziwei.sihua_variant)}


def _put(c, branch, *stars, major=False):
    p = next(p for p in c.palaces if p.branch == branch)
    (p.major if major else p.unlucky).extend(stars)


def _lianzhen_to_chou(c):
    """把廉貞從申移到丑：丑是本命命宮，也是 2026 流年疾厄宮（兩層）；對宮未、三合巳與酉。"""
    next(p for p in c.palaces if p.branch == "申").major.remove("廉貞")
    next(p for p in c.palaces if p.branch == "丑").major.append("廉貞")


def test_1_ji_into_natal_jie_is_formal_even_without_sha():
    """R1（使用者 2026-12-15）：化忌飛進本命疾厄宮（申），沒有煞也列正式提醒。"""
    c, sc = _clean()
    a = _run(c, sc)["ziwei.health.alert.2026.疾厄宮"]
    assert a.value.startswith("正式提醒：") and "提醒層級：正式提醒；" in a.note
    assert "煞曜加重證據：無（不加重）" in a.note


def test_1b_one_layer_not_natal_self_without_sha_is_watch():
    """化忌只碰到本命父母宮（寅）一層、沒有煞 → 觀察（化忌引動），程度不寫成輕微。"""
    c, sc = _clean()
    _lianzhen_to_yin(c)
    h = _run(c, sc)
    assert "ziwei.health.alert.2026.父母宮" not in h
    w = h["ziwei.health.watch.2026.父母宮"]
    assert "化忌有引動但只碰到一層的指定宮位" in w.value and "不代表一定輕微" in w.note


def test_2_ji_with_lingxing_same_palace_is_focus():
    c, sc = _clean()
    _put(c, "申", "鈴星")
    a = _run(c, sc)["ziwei.health.alert.2026.疾厄宮"]
    assert a.value.startswith("重點關注：") and "強加重－鈴星同宮" in a.note


def test_3_sha_in_opposite_is_formal_plus_medium():
    c, sc = _clean()
    _put(c, "寅", "火星")
    a = _run(c, sc)["ziwei.health.alert.2026.疾厄宮"]
    assert a.value.startswith("正式提醒＋中度參考：") and "中度參考－火星會照（對宮父母宮）" in a.note
    assert "重點關注" not in a.value


def test_4_sha_in_sanhe_is_formal_plus_aux():
    c, sc = _clean()
    _put(c, "子", "地空")
    a = _run(c, sc)["ziwei.health.alert.2026.疾厄宮"]
    assert a.value.startswith("正式提醒＋輔助參考：") and "輔助參考－地空會照（三合兄弟宮）" in a.note
    assert "中度參考" not in a.value


def test_5_liunian_qisha_with_two_sha_without_ji_is_watch():
    """流年命宮（午）七殺＋大限、流年擎羊（2 顆煞）、沒有化忌 → 觀察。"""
    c, sc = _clean()
    _put(c, "午", "七殺", major=True)
    h = _run(c, sc)
    w = h["ziwei.health.watch.2026.交友宮"]
    assert w.value.startswith("觀察：") and "不利主星七殺" in w.value and "流年擎羊同宮" in w.value
    assert "2026 流年命宮" in w.value and "ziwei.health.alert.2026.交友宮" not in h


def test_5b_three_sha_in_liunian_ming_is_formal():
    """R2：再加一顆火星，流年命宮同宮 3 顆煞 → 正式提醒（煞曜集中）。"""
    c, sc = _clean()
    _put(c, "午", "火星")
    a = _run(c, sc)["ziwei.health.alert.2026.交友宮"]
    assert a.value.startswith("正式提醒：") and "煞曜集中 3 顆" in a.value


def test_6_same_ji_from_daxian_and_liunian_is_one_event_two_sources():
    c, sc = _clean()
    _put(c, "申", "鈴星")                                                  # V1.1：疾厄宮同宮煞才是正式提醒
    h = _run(c, sc)
    alerts = [f for f in h.values() if f.id.startswith("ziwei.health.alert.")]
    assert len(alerts) == 1
    assert "廉貞化忌（大限、2026 流年）" in alerts[0].value and "廉貞化忌來自大限與2026 流年" in alerts[0].note
    assert "大限與流年重疊：是，同一顆化忌由大限與流年同時引動，算同一事件" in alerts[0].note


def test_7_natal_sha_without_timed_ji_is_not_formal():
    c, sc = _clean()
    ji = next(p for p in c.palaces if p.branch == "申")
    ji.major.remove("廉貞")
    next(p for p in c.palaces if p.branch == "酉").major.append("廉貞")      # 化忌星移到非指定宮位（酉）
    _put(c, "丑", "擎羊")                                                    # 本命命宮有煞曜
    h = _run(c, sc)
    assert not [i for i in h if i.startswith("ziwei.health.alert.")]
    assert h["ziwei.health.natal.命宮"].value.startswith("天生體質：") and "擎羊同宮" in h["ziwei.health.natal.命宮"].value
    assert h["ziwei.health.watch.2026.命宮"].value.startswith("觀察：")            # 丑也是流年疾厄宮 → 觀察，仍不是正式提醒


def test_8_gender_missing_daxian_pending_liunian_judged():
    c, sc = _clean(gender=None)
    _put(c, "申", "鈴星")
    h = _run(c, sc)
    assert h["ziwei.health.pending"].value.startswith("待確認：") and "性別未填" in h["ziwei.health.pending"].value
    a = h["ziwei.health.alert.2026.疾厄宮"]
    assert "廉貞化忌（2026 流年）" in a.value and "大限" not in a.value.split("；")[0]
    assert "判定依據與資料完整性：性別未填" in a.note


def _lianzhen_to_yin(c):
    """把廉貞從申移到寅：寅只是本命父母宮（一層、不是疾厄），沒有大限流年羊陀。"""
    next(p for p in c.palaces if p.branch == "申").major.remove("廉貞")
    next(p for p in c.palaces if p.branch == "寅").major.append("廉貞")


def test_9_two_ji_with_sha_same_palace_stays_formal():
    """例外（使用者 2026-12-15）：同宮有煞，且大限、流年兩個化忌都飛進來 → 保留正式提醒（這裡是重點關注）。"""
    c, sc = _clean()
    _lianzhen_to_yin(c)
    assert "ziwei.health.alert.2026.父母宮" not in _run(c, sc)            # 沒有煞：觀察
    _put(c, "寅", "火星")
    a = _run(c, sc)["ziwei.health.alert.2026.父母宮"]
    assert a.value.startswith("重點關注：") and "廉貞化忌（大限、2026 流年）" in a.value


def test_9b_one_ji_with_sha_one_layer_is_watch():
    """只有流年一個化忌（性別未填、沒有大限）＋同宮煞、一層、不是疾厄 → 仍是觀察。"""
    c, sc = _clean(gender=None)
    _lianzhen_to_yin(c)
    _put(c, "寅", "火星")
    h = _run(c, sc)
    assert "ziwei.health.alert.2026.父母宮" not in h
    assert "也不是兩個化忌同時飛入且同宮有煞曜" in h["ziwei.health.watch.2026.父母宮"].value


def test_5c_four_sha_same_palace_is_focus():
    """使用者 2026-12-15：同宮 4 顆以上煞曜直接列重點關注。"""
    c, sc = _clean()
    _put(c, "午", "火星", "地空")                        # ＋大限、流年擎羊 → 4 顆
    a = _run(c, sc)["ziwei.health.alert.2026.交友宮"]
    assert a.value.startswith("重點關注：") and "煞曜集中 4 顆" in a.value and "程度：要認真留意" in a.note
