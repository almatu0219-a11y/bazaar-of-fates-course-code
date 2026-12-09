"""加深解讀：字數、四步寫法、八字／紫微的分析深度、公司盤的經營建議。"""

from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt


def test_longer_sections_and_four_steps():
    sp = system_prompt(load_persona(), "bazi")
    assert "300–500 字" in sp and "120–200" not in sp
    assert "白話結論" in sp and "盤面分析" in sp and "時間點" in sp and "具體建議" in sp
    assert "括號附白話解釋" in sp


def test_depth_rule_per_system():
    p = load_persona()
    bazi, ziwei = system_prompt(p, "bazi"), system_prompt(p, "ziwei")
    assert "日主旺衰" in bazi and "三方四正" not in bazi
    assert "三方四正" in ziwei and "日主旺衰" not in ziwei
    assert "日主旺衰" not in system_prompt(p, "meihua")          # 其他系統只有共通四步


def test_company_gets_business_advice_only_for_company():
    p = load_persona()
    assert "經營建議" in system_prompt(p, "ziwei", "company") and "經營建議" in system_prompt(p, "bazi", "company")
    assert "可以執行的經營建議" not in system_prompt(p, "ziwei")


def test_personal_persona_allows_terms_with_explanation():
    p = load_persona("persona/personal.yaml")
    assert "一段最多一兩個術語" not in p.style
    assert "白話解釋" in p.style


def test_reading_token_budget_default_is_16000():
    from fortune.config import Settings
    assert Settings.model_fields["reading_max_tokens"].default == 16000


def test_render_blueprint_uses_personal_persona():
    """Render 重新套用 render.yaml 時，不會悄悄換回網站版人設。"""
    from pathlib import Path
    text = Path("render.yaml").read_text(encoding="utf-8")
    assert "- key: PERSONA\n        value: personal" in text


def test_chat_allows_400_chars_and_20_cards():
    from fortune.birth import BirthInput
    from fortune.chat import session
    sess = session.start_session(BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北"))
    fixed, context = session._chat_system(sess, load_persona())
    assert "400 字內" in fixed and "200 字內" not in fixed
    assert session.CHAT_CARD_LIMIT == 20
    assert context.count("【") > 20                      # 八字＋紫微各最多 20 張，另加健康卡


def test_ai_prompt_has_no_name_or_place():
    """送給 AI 的 prompt 不帶稱呼、姓名、出生地（姓名學除外：字本身是排盤資料）。"""
    from datetime import date as _d
    from fortune.birth import BirthInput as _B
    from fortune.chart import cast as _cast
    from fortune.knowledge.store import select_cards as _sel
    from fortune.reading import hecan as _H
    from fortune.reading.prompt import user_prompt as _up
    from fortune.reading.sections import directions as _dirs
    b = _B(name="阿美姐", full_name="王小美", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台中")
    for sys in ("bazi", "ziwei", "meihua", "astrology"):
        c = _cast(sys, b, today=_d(2026, 12, 9))
        up = _up(c, _sel(c), _dirs(c), "明年財運")
        assert "阿美姐" not in up and "王小美" not in up and "命主：命主" in up
        assert sys == "astrology" or "台中" not in up                 # 占星要出生地的經緯度排上升與宮位，是排盤資料
        assert c.subject.startswith("阿美姐")                       # 畫面上照舊顯示稱呼
    bz, zw = _cast("bazi", b, today=_d(2026, 12, 9)), _cast("ziwei", b, today=_d(2026, 12, 9))
    hp = _H.user_prompt(bz, zw, [], _dirs(bz), _dirs(zw), None)
    assert "阿美姐" not in hp and "台中" not in hp
    co = _B(name="耀盛", kind="company", birth_date="2020-10-15", birth_time="09:00", gender="male")
    assert "命主：本公司" in _up(_cast("bazi", co), [], _dirs(_cast("bazi", co)))
