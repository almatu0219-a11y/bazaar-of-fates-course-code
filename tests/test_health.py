"""紫微健康提醒（自訂健康表）：觸發規則、等級、組合、知識卡、解讀與對話一定附上、五行查核。"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.knowledge.store import load_cards, select_cards
from fortune.reading.checks import chat_check
from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt
from fortune.ziwei import health as H

TODAY = date(2026, 12, 8)
MEI = BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北")
CO = BirthInput(kind="company", name="測試公司", birth_date="2015-03-02", birth_time="10:00", gender="male", place="台北")


@pytest.fixture(scope="module")
def zw():
    return cast("ziwei", MEI, today=TODAY)


def _health(chart):
    return {f.id: f for f in chart.facts if f.group == "健康"}


def test_formal_reminder_needs_daxian_or_liunian_ji(zw):
    """規則 1、4：大限與 2026 流年的廉貞化忌都飛入本命疾厄宮 → 合成一件，分別記來源。"""
    h = _health(zw)
    alerts = [f for f in h.values() if f.id.startswith("ziwei.health.alert.2026.") and "煞曜集中" not in f.value]
    assert [f.id for f in alerts] == ["ziwei.health.alert.2026.疾厄宮"]          # 交友宮（流年命宮）另由 R2 煞曜集中列入
    v = alerts[0].value
    assert "廉貞化忌（大限、2026 流年）" in v and v.count("廉貞化忌") == 1
    # 規則 3：鈴星同宮、地劫會照 → 重點關注
    assert v.startswith("重點關注") and "鈴星同宮" in v
    note = alerts[0].note
    for k in ("提醒層級：", "引動原因：", "化忌來源：", "飛入宮位：", "煞曜加重證據：", "三方四正關係：", "大限與流年重疊：", "判定依據與資料完整性："):
        assert k in note                                     # V1.0 輸出格式八項
    assert "強加重－鈴星同宮" in note and "輔助參考－地劫會照（三合田宅宮）" in note   # 三合只列輔助，不等同同宮
    assert "人形盤：申宮" in alerts[0].note and H.DISCLAIMER in alerts[0].note


def test_sha_concentrated_in_liunian_ming_is_formal(zw):
    """R2（使用者 2026-12-15）：流年命宮同宮 3 顆以上煞曜（火星、地空、大限與流年擎羊），沒有化忌也列正式提醒。
    （原本 V1.0 只有煞曜＝觀察；煞曜不到 3 顆時仍是觀察，見 test_health_rules_v1 的情境 5。）"""
    h = _health(zw)
    assert "ziwei.health.watch.2026.交友宮" not in h
    a = h["ziwei.health.alert.2026.交友宮"]
    assert a.value.startswith("重點關注：") and "煞曜集中 4 顆" in a.value and "煞曜集中" in a.label   # 4 顆以上直接重點關注
    assert "流年擎羊同宮" in a.value and "沒有化忌飛入" in a.note


def test_aggravation_grades():
    """V1.0：三合會照只是輔助參考，不會讓正式提醒升成重點關注；七殺不等同四煞空劫。"""
    assert "七殺" not in H.SHA_YAO and H.BAD_MAJOR == ("七殺",)


def test_natal_is_constitution(zw):
    n = _health(zw)["ziwei.health.natal.疾厄宮"]
    assert n.value.startswith("天生體質") and "廉貞" in n.value and "鈴星同宮" in n.value


def test_pending_when_gender_missing():
    """規則 5：性別未填 → 大限部分待確認；流年照常判定。尚未起大限不算資料不足。"""
    h = _health(cast("ziwei", BirthInput(name="無", birth_date="1990-06-15", birth_time="10:00", place="台北"), today=TODAY))
    assert h["ziwei.health.pending"].value.startswith("待確認") and "性別未填" in h["ziwei.health.pending"].value
    assert "大限" not in h["ziwei.health.alert.2026.疾厄宮"].value.split("；")[0]
    kid = _health(cast("ziwei", BirthInput(name="小孩", birth_date="2024-03-01", birth_time="10:00", gender="male", place="台北"), today=TODAY))
    assert "ziwei.health.pending" not in kid


def test_reminders_order(zw):
    levels = [r["level"] for r in H.reminders(zw.facts)]
    formal = [x for x in levels if x in ("重點關注", "正式提醒")]
    assert levels[:len(formal)] == formal and levels[0] == "重點關注" and "天生體質" in levels   # 正式清單（依年份）在前


def test_company_has_no_health_facts():
    assert not _health(cast("ziwei", CO, today=TODAY))


def test_combos():
    assert [c.name for c in H._combos({"武曲", "擎羊"}, {"武曲"}, {"擎羊"}, "申")] == ["武曲化忌＋擎羊"]
    assert "腿部骨折" in H._combos({"武曲", "擎羊"}, {"武曲"}, {"擎羊"}, "寅")[0].text
    assert "肺部" in H._combos({"武曲", "擎羊"}, {"武曲"}, {"擎羊"}, "酉")[0].text
    assert H._combos({"天機", "鈴星"}, {"天機"}, {"鈴星"}, "子")[0].name == "天機化忌＋鈴星"
    c = H._combos({"太陰", "地劫", "文曲"}, {"太陰", "文曲"}, {"地劫"}, "子")
    assert c[0].name == "太陰化忌＋地劫" and "睡眠障礙" in c[0].text
    assert H._combos({"廉貞", "貪狼"}, {"貪狼"}, set(), "巳")[0].name == "廉貞貪狼同宮逢化忌"
    assert H._combos({"武曲", "擎羊"}, set(), {"擎羊"}, "申") == []          # 沒有化忌不算組合


def test_table_fixes():
    assert H.SHA_HEALTH["地空"][:2] == ("丁", "陰火") and H.SHA_HEALTH["地劫"][:2] == ("丙", "陽火")
    # 十四主星陰陽五行・標準（使用者 2026-12 指定）
    assert H.elements("七殺") == [("丁", "陰火"), ("庚", "陽金")]
    assert H.elements("貪狼") == [("癸", "陰水"), ("甲", "陽木")]
    assert H.elements("破軍") == [("癸", "陰水"), ("辛", "陰金")]
    assert H.elements("廉貞") == [("丁", "陰火")] and H.elements("天梁") == [("戊", "陽土")] and H.elements("巨門") == [("癸", "陰水")]
    assert {k: v[0][1] for k, v in H.STAR_ELEMENTS.items() if len(v) == 1} == {
        "紫微": "陰土", "天機": "陰木", "太陽": "陽火", "武曲": "陰金", "天同": "陽水", "廉貞": "陰火", "天府": "陽土",
        "太陰": "陰水", "巨門": "陰水", "天相": "陽水", "天梁": "陽土"}
    assert all(not H.STAR_HEALTH[s][2] or "眼" in H.STAR_HEALTH[s][2] for s in H.STAR_HEALTH)   # 五行附註都拿掉了，只留左右眼的說明
    assert len(H.STAR_HEALTH) == 14 and len(H.SHA_HEALTH) == 6 and len(H.BODY_BY_BRANCH) == 12


def test_cards_exist_and_are_selected(zw):
    cards = load_cards()
    for sid in H.STAR_IDS.values():
        assert f"jk.star.{sid}" in cards and "負面" in cards[f"jk.star.{sid}"].sections
    for cid in H.COMBO_IDS.values():
        assert cid in cards
    assert "jk.renxing" in cards
    picked = [c.id for c in select_cards(zw)]
    assert "jk.star.lianzhen" in picked and "jk.star.lingxing" in picked and "jk.renxing" in picked
    assert not any(i.startswith("jk.") for i in (c.id for c in select_cards(cast("bazi", MEI, today=TODAY))))
    assert not any(i.startswith("jk.") for i in (c.id for c in select_cards(cast("ziwei", CO, today=TODAY))))


def test_prompt_rule_only_for_personal_ziwei():
    p = load_persona()
    assert "ziwei.health" in system_prompt(p, "ziwei") and "以醫師檢查為準" in system_prompt(p, "ziwei")
    assert "ziwei.health" not in system_prompt(p, "bazi") and "ziwei.health" not in system_prompt(p, "ziwei", "company")


@pytest.mark.parametrize("focus,shown", [(None, True), ("我的健康如何", True), ("2027 年財運", True), ("我適合什麼工作", False)])
def test_reading_attaches_health(focus, shown):
    from fortune.reading.report import make_reading
    r, _ = make_reading("ziwei", MEI, focus=focus, today=TODAY)
    assert bool(r.health) is shown
    if shown:
        assert r.health[0]["level"] == "重點關注" and r.health[0]["cards"]


def test_bazi_reading_has_no_health_block():
    from fortune.reading.report import make_reading
    r, _ = make_reading("bazi", MEI, today=TODAY)
    assert r.health == []


def test_chat_attaches_health_when_asked():
    from fortune.api import limits
    from fortune.api.main import app
    limits._state.update({"day": "", "per_ip": {}, "total": 0, "cost_usd": 0.0})
    c = TestClient(app)
    birth = {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female", "place": "台北"}
    r = c.post("/api/chat", json={"birth": birth, "message": "我的身體要注意什麼"}).json()
    assert r.get("health") and any(h["level"] == "重點關注" for h in r["health"])
    r2 = c.post("/api/chat", json={"session_id": r["session_id"], "message": "我的個性如何"}).json()
    assert "health" not in r2


def test_element_check():
    ch = {"ziwei": cast("ziwei", MEI, today=TODAY)}
    rules = lambda t: [i["rule"] for i in chat_check(t, ch)["chart_check"]["issues"]]   # noqa: E731
    assert rules("廉貞屬丁火，對應血液循環。") == []
    assert rules("天府（陽土）主胃。") == []
    assert any("廉貞" in x and "丁火" in x for x in rules("廉貞屬土，主脾胃。"))
    assert any("七殺" in x for x in rules("七殺辛金主肺。"))
    assert rules("太陰火星同宮。") == []                     # 「火星」是星，不是太陰的五行
    assert rules("七殺屬火，也屬金。") == [] and rules("貪狼甲木主肝。") == [] and rules("破軍辛金主牙齒。") == []   # 雙屬性兩個都對
    assert any("廉貞" in x for x in rules("廉貞屬木，主肝。"))


def test_liunian_sihua_follows_school_variant():
    """流年四化（ziwei.liunian.*）照流派四化表：庚年天同化科、天相化忌（站台預設）。"""
    c = cast("ziwei", MEI, today=date(2030, 6, 1))
    assert "天相化忌" in c.fact("ziwei.liunian.2030").note and "天同化忌" not in c.fact("ziwei.liunian.2030").note


def test_next_year_is_judged_separately(zw):
    """健康提醒也看明年：明年用明年的流年四化與羊陀、明年歲數的大限，同一套規則另外判定。"""
    h = _health(zw)
    nxt = h["ziwei.health.alert.2027.疾厄宮"]
    # 2027 丁未年：流年化忌是巨門（不在指定宮位），只剩大限廉貞化忌 → 來源只有大限
    assert nxt.label.startswith("2027 年") and "廉貞化忌（大限）" in nxt.value and "2027 流年" in nxt.value
    assert "ziwei.health.watch.2027.遷移宮" in h and "2027 流年命宮" in h["ziwei.health.watch.2027.遷移宮"].value
    assert sum(1 for i in h if i.startswith("ziwei.health.natal.")) == 1          # 天生體質只列一次


def test_next_year_uses_next_daxian_when_it_changes():
    """明年跨進下一個大限時，明年改用新大限的宮干四化。"""
    from fortune.ziwei import engine as Z
    sc_c = Z.cast(MEI, school=__import__("fortune.school", fromlist=["resolve"]).resolve())
    first_next = min((p for p in sc_c.palaces if p.daxian and p.daxian[0] > 37), key=lambda p: p.daxian[0])
    age = first_next.daxian[0] - 1                   # 今年是舊大限最後一年，明年進新大限
    cur, nxt = sc_c.current_daxian(age), sc_c.current_daxian(age + 1)
    assert cur.name != nxt.name
    facts = H.health_facts(sc_c, cur, 2026, "tongke_xiangji", next_year=(2027, nxt))
    labels = " ".join(f.value for f in facts if f.id.startswith("ziwei.health.alert.2027."))
    dx_ji = Z.sihua_for(nxt.stem, "tongke_xiangji")[3]
    assert not labels or "大限" not in labels or f"{dx_ji}化忌" in labels


def test_reminders_sorted_this_year_first(zw):
    rs = [r for r in H.reminders(zw.facts) if r["level"] in ("重點關注", "正式提醒")]
    assert [r["year"] for r in rs] == sorted(r["year"] for r in rs) and rs[0]["year"] == 2026


def test_renxing_left_right():
    """使用者 2026-12-12：盤左（巳辰卯寅丑）＝身體右側，盤右（未申酉戌亥）＝身體左側，午、子在中線。"""
    # 2026-12-16 使用者換上老師版本（《紫微攻略3》第七章）
    assert H.body_part("辰") == "右胸" and H.body_part("酉") == "左胸"
    assert H.body_part("巳") == "右手、右肩" and H.body_part("申") == "左手、左肩"
    assert H.body_part("寅") == "右腳" and H.body_part("亥") == "左腳"
    assert H.body_part("午").startswith("頭部") and H.body_part("子") == "生殖、泌尿" and "骨盆" in H.body_part("丑")
    body = load_cards()["jk.renxing"].body
    assert "盤的左半邊（巳辰卯寅）是身體右側" in body and "以星曜為準" in body


def test_tendency_gives_part_kind_and_degree(zw):
    """綜合傾向（程式判定）：身體系統、類型依同宮煞曜、程度依等級；觀察＝輕微。人形盤部位不放綜合傾向（2026-12-15）。"""
    h = _health(zw)
    alert = h["ziwei.health.alert.2026.疾厄宮"].note
    assert "綜合傾向（程式判定）：2026 年，身體系統：化忌的星廉貞：血液循環" in alert       # 化忌的星排前面（2026-12-15）
    head = alert.split("綜合傾向")[1].split("；廉貞")[0]
    assert "部位以" not in head and "人形盤：申宮" in alert                                 # 人形盤只留在依據
    assert "類型偏向悶著累積的慢性發炎、神經緊繃，依同宮煞曜" in alert                                        # 鈴星同宮
    assert "程度：要認真留意" in alert                                                    # 重點關注
    r2 = h["ziwei.health.alert.2026.交友宮"].note                                  # R2 煞曜集中
    assert "程度：要認真留意" in r2                                               # 4 顆煞＝重點關注
    assert "類型偏向外傷類：刀割、金屬、車禍碰撞或需要外科處理（其次：" in r2    # 擎羊、火星、地空同宮：擎羊為主，其他列其次
    assert "程度：輕微" in H.tendency(2026, "午", "觀察", ["擎羊"], [], [])
    assert "不代表一定輕微" in H.tendency(2026, "午", "觀察（化忌引動）", [], [], [])


def test_tendency_kinds_and_degrees():
    t = H.tendency(2027, "辰", "正式提醒", [], [], [])
    assert "身體右側" not in t and H.NO_SHA_KIND in t and "通常可以恢復" in t and "多留意一些" not in t
    t = H.tendency(2027, "辰", "正式提醒＋中度參考", [], ["陀羅"], [])
    assert "撞擊" in t and "力道較同宮輕" in t and "多留意一些" in t
    assert "外傷類" in H.tendency(2027, "午", "重點關注", ["擎羊"], [], []) and "頭部" not in H.tendency(2027, "午", "觀察", [], [], [])


def test_prompt_requires_specific_health():
    for sp in (system_prompt(load_persona(), "ziwei"),):
        assert "綜合傾向（程式判定）" in sp and "不可只寫「注意交通」「注意視力」" in sp and "不可寫得更重或更輕" in sp


def test_parents_palace_self_or_elder():
    """使用者 2026-12-12：父母宮要分自己和長輩——任何一層是命宮或疾厄宮＝自己；各層都只是父母宮＝長輩為主。"""
    assert H.whose(["本命父母宮", "大限（65–74 歲）疾厄宮"]) == H.SELF
    assert H.whose(["2026 流年命宮"]) == H.SELF
    assert H.whose(["2026 流年父母宮"]) == H.ELDER and H.whose(["大限（66–75 歲）父母宮", "2026 流年父母宮"]) == H.ELDER
    t = H.tendency(2026, "辰", "正式提醒", ["擎羊"], [], [], H.ELDER)
    assert "對象以長輩（父母）為主" in t and "身體右側" not in t and "外傷類" not in t and "不細分受傷類型" in t
    assert "長輩為主" in H.who_line(["2026 流年父母宮"]) and "自己" in H.who_line(["本命疾厄宮"])
    b = BirthInput(name="x", birth_date="1960-01-15", birth_time="10:00", gender="male", place="台北")
    f = {x.id: x for x in cast("ziwei", b, today=TODAY).facts}["ziwei.health.alert.2026.兄弟宮"]     # 只在 2026 流年父母宮（V1.1 例外：同宮煞＋兩個化忌）
    assert f.value.endswith("對象：長輩為主") and "對象：長輩為主" in f.note and "部位以" not in f.note.split("綜合傾向")[1].split("；")[0]
    assert "不可寫成命主自己生病" in system_prompt(load_persona(), "ziwei")


def test_health_label_shows_time_layer_palace_first():
    """使用者 2026-12-15：標籤先寫流年（或大限）的宮名，本命宮名只當位置。"""
    assert H.place_label(["2026 流年父母宮"], "財帛宮", "未") == "流年父母宮（本命財帛宮的位置，未）"
    assert H.place_label(["本命命宮", "大限（36–45 歲）疾厄宮", "2026 流年父母宮"], "命宮", "丑") == \
        "流年父母宮、大限（36–45 歲）疾厄宮（本命命宮的位置，丑）"
    assert H.place_label(["本命疾厄宮"], "疾厄宮", "申") == "本命疾厄宮（申）"



def test_body_system_and_cut_kind_from_ji_star():
    """使用者 2026-12-15：化忌星的身體系統放前面；被化忌的武曲 → 類型優先寫可能需要外科處理。"""
    t = H.tendency(2022, "丑", "重點關注", ["鈴星"], [], [], H.SELF, ["武曲"], ["武曲", "貪狼"], "天生弱點（本命疾厄宮）火星（心血管急症）")
    assert "身體系統：化忌的星武曲：肺部" in t and "宮內主星貪狼：肝臟、腎臟、生殖系統" in t and "部位以" not in t
    assert t.index("化忌的星武曲") < t.index("天生弱點") < t.index("同宮煞星鈴星") < t.index("宮內主星貪狼")
    assert "類型偏向可能需要外科處理（被化忌的武曲帶金屬創傷、開刀血光的意思）（其次：悶著累積的慢性發炎" in t
    elder = H.tendency(2022, "丑", "正式提醒", ["鈴星"], [], [], H.ELDER, ["武曲"], ["武曲"])
    assert "身體系統" not in elder and "外科" not in elder                            # 長輩不細分


def test_health_rule_mentions_body_system():
    from fortune.reading import prompt as P
    for r in (P.HEALTH_RULE, P.CHAT_HEALTH_RULE):
        assert "身體系統" in r and "天生弱點" in r and "人形盤部位不是健康判定的核心" in r and "不可斷言一定會開刀" in r



def test_natal_weak_point_links_to_jie():
    """使用者 2026-12-15：自己的提醒連回本命疾厄宮的天生弱點；被引動的就是本命疾厄宮時不重複寫。"""
    from fortune.school import resolve
    from fortune.ziwei import engine as Z
    c = cast("ziwei", MEI, today=TODAY)
    w = H.natal_weak(Z.cast(MEI, school=resolve()))
    assert w.startswith("天生弱點（本命疾厄宮）") and "鈴星" in w
    h = _health(c)
    assert "天生弱點（本命疾厄宮）" not in h["ziwei.health.alert.2026.疾厄宮"].note   # 本身就是疾厄宮，不重複寫
    assert "天生弱點（本命疾厄宮）" in h["ziwei.health.alert.2026.交友宮"].note                       # 流年命宮的提醒連回去


def test_jiaqiang_guancha_when_luck_ming_on_natal_jie():
    """《紫微攻略3》第七章（使用者 2026-12-16）：流年或大限命宮走到本命疾厄宮，宮內有煞、忌或四化 → 加強觀察。"""
    c = cast("ziwei", BirthInput(name="測", birth_date="1986-02-08", birth_time="02:00", gender="female", place="台北"), today=TODAY)
    h = _health(c)
    f = h["ziwei.health.watch.2027.疾厄宮"]
    assert "加強觀察" in f.label and "流年命宮" in f.label and "本命疾厄宮的位置" in f.label
    assert f.value.startswith("觀察：") and "加強觀察：2027 流年命宮走到本命疾厄宮" in f.value   # 原有觀察加註，不另開一則


def test_jiaqiang_guancha_never_downgrades():
    """已有正式提醒時只加註，不改成觀察；同一年同一宮不會同時有提醒和觀察。"""
    for d, t, g in [("1963-10-04", "07:00", "male"), ("1964-02-09", "15:00", "male"), ("1986-02-08", "02:00", "female")]:
        h = _health(cast("ziwei", BirthInput(name="測", birth_date=d, birth_time=t, gender=g, place="台北"), today=TODAY))
        for y in (2026, 2027):
            a, w = f"ziwei.health.alert.{y}.疾厄宮", f"ziwei.health.watch.{y}.疾厄宮"
            assert not (a in h and w in h)
            if a in h and "加強觀察" in h[a].value:
                assert "提醒" in h[a].label
