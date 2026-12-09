"""紫微雜曜（fortune/ziwei/minor.py）：位置對照 x-iztro 的輸出寫死；只有有知識卡的雜曜交給 AI；不影響健康判定。"""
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
    assert not any(s in text for s in ("恩光", "天廚", "台輔", "封誥", "截路"))   # 沒有知識卡的只畫在盤上
    pal = {p["branch"]: p for p in chart.payload["palaces"]}
    assert set(pal["午"]["adjective_stars"]) == WANT["午"]
    cards = load_cards()
    for s in CARD_STARS:
        assert any(c.id.startswith("zaiyao.") and s in c.keywords for c in cards.values()), s
    assert "zaiyao.tianxing" in {c.id for c in select_cards(chart)}            # 命宮有天刑 → 挑到天刑卡


def test_health_ignores_minor_stars():
    c = Z.cast(MEI)
    assert all(not set(p.minor) & set(p.other) for p in c.palaces)
