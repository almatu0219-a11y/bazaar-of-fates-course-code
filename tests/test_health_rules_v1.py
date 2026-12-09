"""健康提醒引動判定規則 V1.0：使用者給的八個驗收情境。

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


def test_1_ji_only_is_formal():
    c, sc = _clean()
    a = _run(c, sc)["ziwei.health.alert.2026.疾厄宮"]
    assert a.value.startswith("正式提醒：") and "提醒層級：正式提醒；" in a.note
    assert "煞曜加重證據：無（不加重）" in a.note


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


def test_5_liunian_qisha_huoxing_dikong_without_ji_is_watch():
    c, sc = _clean()
    _put(c, "午", "七殺", major=True)
    _put(c, "午", "火星", "地空")
    h = _run(c, sc)
    w = h["ziwei.health.watch.2026.交友宮"]
    assert w.value.startswith("觀察：") and "不利主星七殺" in w.value and "火星同宮" in w.value and "地空同宮" in w.value
    assert "2026 流年命宮" in w.value and "ziwei.health.alert.2026.交友宮" not in h


def test_6_same_ji_from_daxian_and_liunian_is_one_event_two_sources():
    c, sc = _clean()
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
    h = _run(c, sc)
    assert h["ziwei.health.pending"].value.startswith("待確認：") and "性別未填" in h["ziwei.health.pending"].value
    a = h["ziwei.health.alert.2026.疾厄宮"]
    assert "廉貞化忌（2026 流年）" in a.value and "大限" not in a.value.split("；")[0]
    assert "判定依據與資料完整性：性別未填" in a.note
