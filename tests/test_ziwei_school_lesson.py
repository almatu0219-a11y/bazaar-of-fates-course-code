"""使用者流派・紫微課堂筆記（2026-12-13）：宮位卡補充、看盤方法規則、身宮說法。"""
from fortune.knowledge.store import get_card
from fortune.reading.prompt import BRIGHTNESS_RULE

KEYS = ["ming", "xiongdi", "fuqi", "zinv", "qianyi", "jiaoyou", "guanlu", "tianzhai", "fude"]


def test_palace_cards_carry_school_notes():
    for k in KEYS:
        c = get_card(f"gong.{k}")
        assert "使用者流派補充" in c.sections["意義"], k
        assert "使用者流派補充" in c.brief(), k   # AI 讀得到
    assert "母親" in get_card("gong.xiongdi").sections["意義"]
    assert "財庫" in get_card("gong.zinv").sections["意義"]
    assert "人生的重心" in get_card("gong.guanlu").sections["意義"]


def test_reading_method_rules_in_ziwei_prompt():
    for s in ("本命盤只看態度", "六親宮", "對宮（命遷", "財帛為養命之源", "官祿為榮身之本", "夾宮是間接"):
        assert s in BRIGHTNESS_RULE, s


def test_body_palace_wording():
    import inspect
    from fortune.reading import keypoints, report
    assert "獨立以後開始起作用" in inspect.getsource(keypoints)
    assert "中年以後" not in inspect.getsource(keypoints)
    assert "獨立以後開始起作用" in inspect.getsource(report)


def test_book_notes_ch1_rules():
    for s in ("談運勢不可只看本命盤", "宮位是要面對的環境", "過旺則不佳", "一起做決定的團隊"):
        assert s in BRIGHTNESS_RULE, s


def test_body_palace_meaning_in_fact():
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import _BODY_MEANING, cast
    assert set(_BODY_MEANING) == {"命宮", "福德宮", "官祿宮", "遷移宮", "財帛宮", "夫妻宮"}
    c = cast("ziwei", BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北"),
             today=date(2026, 12, 13))
    f = {x.id: x for x in c.facts}["ziwei.body_palace"]
    assert "一生追求" in f.note and "福德宮" in f.value   # 丑時 → 身宮在福德宮


def test_book_notes_ch2():
    assert "使用者流派補充" in get_card("star.tuoluo").brief()
    assert "己心" in get_card("hua.ji").brief()
    assert "地圖與功課表" in BRIGHTNESS_RULE


def test_book_notes_ch3():
    for k in ("hua.lu", "hua.quan", "hua.ke"):
        assert "使用者流派補充" in get_card(k).brief(), k
    assert "這十年最重視" in BRIGHTNESS_RULE and "小限與流年的分工" in BRIGHTNESS_RULE
