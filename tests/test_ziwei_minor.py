"""紫微雜曜（fortune/ziwei/minor.py）：位置對照 x-iztro 的輸出寫死；只有有知識卡的雜曜交給 AI；不影響健康判定。"""
from pathlib import Path

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.knowledge.store import load_cards, select_cards
from fortune.ziwei import engine as Z
from fortune.ziwei.minor import CARD_STARS, ORDER

MEI = BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female")
# x-iztro 0.6（1990-06-15 巳時 女）的 adjective_stars，扣掉紅鸞、天喜（本站放在 other）
WANT = {"寅": {"恩光", "天廚", "蜚廉"}, "卯": {"咸池", "天德"}, "辰": {"鳳閣", "寡宿", "年解"},
        "巳": {"天姚", "天壽", "天巫", "破碎"}, "午": {"三台", "天貴", "天福", "截空", "陰煞", "天傷"},
        "未": {"天才", "封誥", "天月", "天空", "截空"}, "申": {"八座", "孤辰", "天使"}, "酉": set(),
        "戌": {"龍池", "華蓋", "旬空"}, "亥": {"台輔", "天官", "月德"}, "子": {"解神", "天哭", "天虛"}, "丑": {"天刑"}}


def test_minor_positions_match_iztro():
    c = Z.cast(MEI)
    assert {p.branch: set(p.minor) for p in c.palaces} == WANT
    from fortune.ziwei.minor import shown
    assert sorted(s for p in c.palaces for s in p.minor if s != "截空") == sorted(s for s in ORDER if s not in ("截路", "空亡"))
    assert sum(p.minor.count("截空") for p in c.palaces) == 2                 # 截路、空亡合稱截空，兩宮都標


def test_only_card_stars_go_to_ai_and_cards_exist():
    chart = cast("ziwei", MEI)
    text = chart.facts_text()
    assert "雜曜 天刑" in chart.fact("ziwei.palace.命宮").note
    assert "截路" not in text                                                    # 舊名截路已合稱截空
    from fortune.ziwei.minor import shown
    assert set(shown(ORDER)) <= set(CARD_STARS)                                 # 2026-12-11 第四批後雜曜全部有卡
    assert "空亡" not in text.replace("空亡破庫", "")                          # 舊名空亡已合稱截空
    assert "截空" in chart.fact("ziwei.palace.遷移宮").note                     # 第三批：天空、旬空、截空
    assert "台輔" in chart.fact("ziwei.palace.夫妻宮").note                     # 第二批有卡的雜曜會給 AI
    pal = {p["branch"]: p for p in chart.payload["palaces"]}
    assert set(pal["午"]["adjective_stars"]) == WANT["午"]
    cards = load_cards()
    for s in CARD_STARS:
        assert any(c.id.startswith("zaiyao.") and s in c.keywords for c in cards.values()), s
    picked = {c.id for c in select_cards(chart)}
    assert {"zaiyao.tianxing", "zaiyao.taifeng"} <= picked and "fuxing.lucun" not in picked   # 命宮天刑、夫妻宮台輔；祿存在疾厄宮（不在挑卡的六宮）
    assert "## 實務提醒" in (Path(__file__).parents[1] / "fortune/knowledge/cards/star.wenchang.md").read_text(encoding="utf-8")


def test_health_ignores_minor_stars():
    c = Z.cast(MEI)
    assert all(not set(p.minor) & set(p.other) for p in c.palaces)


# ---------------------------------------------------------------- 空宮借對宮的例外（使用者 2026-12）
def test_empty_palace_with_sha_or_changqu_does_not_borrow():
    chart = cast("ziwei", MEI)
    cai = chart.fact("ziwei.palace.財帛宮").note        # 空宮，有文曲、擎羊
    qian = chart.fact("ziwei.palace.遷移宮").note       # 空宮，有天鉞、陀羅
    assert "不借對宮" in cai and "借對宮看" not in cai and "文曲、擎羊" not in cai.split("空宮內有")[0]
    assert "空宮內有陀羅，不借對宮" in qian
    c = Z.cast(MEI)
    assert Z.borrow_blockers(c.palace("財帛宮")) == ["擎羊", "文曲"] and Z.borrow_blockers(c.palace("命宮")) == []


def test_check_flags_borrowing_a_blocked_palace():
    from fortune.reading.checks import chart_check
    from fortune.reading.report import Reading, Section
    chart = cast("ziwei", MEI)
    bad = Reading(system="ziwei", system_zh="紫微斗數", subject="x", persona="p", disclaimer="",
                  sections=[Section(key="wealth", title="財運", text="財帛宮是空宮，借對宮的天機巨門來看。")])
    assert any("不借對宮" in i["rule"] for i in chart_check(bad, chart)["issues"])


def test_health_does_not_borrow_blocked_empty_palace():
    from datetime import date
    c = cast("ziwei", BirthInput(birth_date="1972-01-20", birth_time="18:10", gender="male"), today=date(2026, 12, 10))
    notes = " ".join(f.note for f in c.facts if f.group == "健康")
    assert "空宮，內有陀羅，不借對宮" in notes


# ---------------------------------------------------------------- 雙胞胎（使用者流派 2026-12）：後出生以原盤兄弟宮立太極
def test_twin_second_uses_brother_palace_as_life():
    base = Z.cast(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="male"))
    first = Z.cast(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="male", birth_order=1))
    second = Z.cast(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="male", birth_order=2))
    assert first.life_branch == base.life_branch == "丑"
    assert second.life_branch == base.palace("兄弟宮").branch == "子"
    assert second.palace("命宮").major == ["武曲", "天府"] and second.soul_star == "貪狼"
    assert {p.branch: p.major + p.minor for p in second.palaces} == {p.branch: p.major + p.minor for p in base.palaces}   # 星曜不動
    assert second.five_class == base.five_class and second.body_branch == base.body_branch
    assert second.palace("命宮").daxian == (6, 15)                                       # 大限從新命宮起
    chart = cast("ziwei", BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="male", birth_order=2))
    assert chart.fact("ziwei.twin") and "立太極" in chart.fact("ziwei.life_palace").note
    co = Z.cast(BirthInput(kind="company", birth_date="1990-06-15", birth_time="10:00", gender="male", birth_order=2))
    assert co.life_branch == "丑"                                                         # 公司盤不適用


# ---------------------------------------------------------------- 未成年：紫微官祿宮解讀學校表現（使用者流派 2026-12）
def test_minor_rule_in_prompts():
    from datetime import date
    from fortune.reading.persona import load_persona
    from fortune.reading.prompt import minor_rule, user_prompt
    from fortune.reading.sections import directions
    kid = BirthInput(birth_date="2014-05-01", birth_time="10:00", gender="female")
    c = cast("ziwei", kid, today=date(2026, 12, 10))
    assert "實歲 12 歲" in minor_rule(c, date(2026, 12, 10)) and "學校的表現" in user_prompt(c, [], directions(c))
    assert minor_rule(c, date(2032, 5, 1)) == ""                                        # 滿 18 歲就不套
    assert "學業" in minor_rule(cast("bazi", kid, today=date(2026, 12, 10)), date(2026, 12, 10))   # 八字也比照
    assert minor_rule(cast("ziwei", MEI), date(2026, 12, 10)) == ""                     # 成年人
    co = cast("ziwei", BirthInput(kind="company", birth_date="2014-05-01", birth_time="10:00", gender="male"))
    assert minor_rule(co, date(2026, 12, 10)) == ""                                     # 公司盤不適用
    _ = load_persona()


def test_minor_section_titles():
    from datetime import date, timedelta
    from fortune.reading.hecan import make_hecan
    from fortune.reading.period_reading import make_period_reading
    from fortune.reading.report import make_reading
    kid = BirthInput(birth_date=(date.today() - timedelta(days=365 * 12)).isoformat(), birth_time="10:00", gender="female")
    for system in ("bazi", "ziwei"):
        r, _ = make_reading(system, kid)
        assert "學業" in [s.title for s in r.sections] and "事業" not in [s.title for s in r.sections], system
        assert r.sections[[s.key for s in r.sections].index("career")].text != "（本段缺漏：模型未依格式輸出）"
        p, _ = make_period_reading(system, kid, f"{date.today().year + 1}-03")
        assert "學業財務" in [s.title for s in p.sections], system
        later, _ = make_period_reading(system, kid, f"{date.today().year + 7}-03")      # 那時已成年
        assert "事業財務" in [s.title for s in later.sections], system
    h, _ = make_hecan(kid)
    assert "學業" in [s.title for s in h.sections]
    adult, _ = make_reading("ziwei", MEI)
    assert "事業" in [s.title for s in adult.sections]



def test_zaiyao_card_brief_only_gives_this_charts_palace():
    """十二宮作用（使用者 2026-12-11 選 A）：挑卡時只給這顆星在本盤所在宮的那一行；查名詞時才給整張表。"""
    from fortune.knowledge.store import get_card
    chart = cast("ziwei", MEI)
    pal = {p["name"]: p for p in chart.payload["palaces"]}
    for c in select_cards(chart):
        if not c.palace_rows() or c.type in ("主星", "煞星"):
            continue
        assert c.where and all(c.name in pal[w]["minor"] for w in c.where)
        b = c.brief()
        assert "本盤所在宮的作用" in b and all(f"{w}：" in b for w in c.where)
        assert sum(f"{p}：" in b for p in pal if p not in c.where) == 0
    full = get_card("zaiyao.tianchu").brief()
    assert "十二宮作用" in full and "父母宮：長輩飲食照顧" in full
    for cid in ("zaiyao.tianyue", "zaiyao.tianshi"):                            # 健康只照程式的健康提醒
        assert "不可自己升級成提醒" in get_card(cid).brief()
    for cid in ("zaiyao.tianshang", "zaiyao.tianshi"):                          # 本站沒有傷使夾宮事實
        assert "不可自己推算或引用傷使夾宮" in get_card(cid).brief()
