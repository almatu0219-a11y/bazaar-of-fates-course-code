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
        "巳": {"天姚", "天壽", "天巫", "破碎"}, "午": {"三台", "天貴", "天福", "截路", "陰煞", "天傷"},
        "未": {"天才", "封誥", "天月", "天空", "空亡"}, "申": {"八座", "孤辰", "天使"}, "酉": set(),
        "戌": {"龍池", "華蓋", "旬空"}, "亥": {"台輔", "天官", "月德"}, "子": {"解神", "天哭", "天虛"}, "丑": {"天刑"}}


def test_minor_positions_match_iztro():
    c = Z.cast(MEI)
    assert {p.branch: set(p.minor) for p in c.palaces} == WANT
    assert sorted(s for p in c.palaces for s in p.minor) == sorted(ORDER)      # 36 顆各出現一次


def test_only_card_stars_go_to_ai_and_cards_exist():
    chart = cast("ziwei", MEI)
    text = chart.facts_text()
    assert "雜曜 天刑" in chart.fact("ziwei.palace.命宮").note
    assert not any(s in text for s in ("恩光", "天廚", "天巫", "三台", "截路"))   # 沒有知識卡的只畫在盤上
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
