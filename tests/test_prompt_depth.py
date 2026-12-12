"""加深解讀：字數、四步寫法、八字／紫微的分析深度、公司盤的經營建議。"""

from fortune.reading.persona import load_persona
from fortune.reading.prompt import system_prompt


def test_longer_sections_and_four_steps():
    sp = system_prompt(load_persona(), "bazi")
    assert "500–800 字" in sp and "300–500 字" not in sp
    assert "結論 → 原因 → 生活情境 → 時間點 → 具體建議" in sp
    assert "照五步寫" in sp and "③生活情境" in sp and "不判好壞" in sp     # 2026-12-12 加深：情境只描述樣子、不判吉凶
    assert "不要編造盤面沒有的內容" in sp                                   # 加長但不准編造
    assert "括號附白話解釋" not in sp and "內文不要出現命理術語" in sp     # 生活化：術語只放在依據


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


def test_personal_persona_plain_language():
    """使用者 2026-12-10：解讀與對話生活化，術語只放在「依據」供交叉驗證。"""
    p = load_persona("persona/personal.yaml")
    assert "括號附白話解釋" not in p.style and "內文不寫命理術語" in p.style
    assert "依據" in p.style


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
    assert "內文不要出現命理術語" in fixed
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
    b = _B(name="阿美姐", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台中")
    for sys in ("bazi", "ziwei", "meihua"):
        c = _cast(sys, b, today=_d(2026, 12, 9))
        up = _up(c, _sel(c), _dirs(c), "明年財運")
        assert "阿美姐" not in up and "命主：命主" in up
        assert "台中" not in up
        assert c.subject.startswith("阿美姐")                       # 畫面上照舊顯示稱呼
    bz, zw = _cast("bazi", b, today=_d(2026, 12, 9)), _cast("ziwei", b, today=_d(2026, 12, 9))
    hp = _H.user_prompt(bz, zw, [], _dirs(bz), _dirs(zw), None)
    assert "阿美姐" not in hp and "台中" not in hp
    co = _B(name="耀盛", kind="company", birth_date="2020-10-15", birth_time="09:00", gender="male")
    assert "命主：本公司" in _up(_cast("bazi", co), [], _dirs(_cast("bazi", co)))


def test_evidence_line_tolerates_ai_annotations():
    """AI 在依據行順手加括號說明、方括號、反引號時，仍切得出正確的 id（真的不存在的 id 照樣會被查核標出）。"""
    from fortune.reading.report import split_ids
    assert split_ids("ziwei.palace.命宮（天機化忌）, [ziwei.feihua.夫妻宮]、`bazi.day_master`；無") == \
        ["ziwei.palace.命宮", "ziwei.feihua.夫妻宮", "bazi.day_master"]
    assert split_ids("夫妻宮天機化忌") == ["夫妻宮天機化忌"]


def test_ziwei_palace_reading_order():
    """使用者 2026-12-10：看宮順序 本宮 → 對宮 → 三合 → 暗合 → 四化 → 飛星（解讀與對話都有）。"""
    from fortune.chat import session
    from fortune.birth import BirthInput
    order = "①本宮"
    zw = system_prompt(load_persona(), "ziwei")
    i = [zw.index(k) for k in ("①本宮", "②對宮", "③三合兩宮", "④暗合宮", "⑤四化", "⑥飛星")]
    assert i == sorted(i)
    assert order not in system_prompt(load_persona(), "bazi")
    sess = session.start_session(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female"))
    assert order in session._chat_system(sess, load_persona())[0]


def test_bazi_reading_order():
    """使用者 2026-12-10：八字旺衰優先的固定順序（解讀、指定時段、合參、對話都有；紫微單看不帶）。"""
    from fortune.chat import session
    from fortune.birth import BirthInput
    from fortune.reading import hecan, period_reading
    bz = system_prompt(load_persona(), "bazi")
    keys = ("①日主", "②月令", "③旺衰", "④喜用忌", "⑤格局", "⑥十神組合", "⑦干支刑沖合害", "⑧大運", "⑨流年")
    i = [bz.index(k) for k in keys]
    assert i == sorted(i)
    assert "①日主" not in system_prompt(load_persona(), "ziwei")
    assert "①日主" in hecan.system_prompt(load_persona(), None)
    assert "①日主" in period_reading.system_prompt(load_persona(), "bazi", None, "liuyue", False, False)
    sess = session.start_session(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female"))
    assert "①日主" in session._chat_system(sess, load_persona())[0]


def test_hecan_follows_both_orders():
    """使用者 2026-12-10：合參也照八字、紫微兩個固定順序，「合參」小段依序對照四步。"""
    from fortune.reading import hecan
    p = hecan.system_prompt(load_persona(), None)
    assert "①本宮" in p and "①日主" in p
    i = [p.index(k) for k in ("①天生個性與底氣", "②需要的平衡", "③做事模式", "④運勢與前因後果")]
    assert i == sorted(i)


def test_readings_carry_evidence_facts():
    """專業對照：解讀附帶引用事實的內容（指定時段的流月、流日不在畫面的盤上，也要查得到）。"""
    from datetime import date as _d
    from fortune.birth import BirthInput as _B
    from fortune.reading.report import make_reading
    b = _B(birth_date="1985-11-02", birth_time="10:30", gender="male")
    for system, period in (("ziwei", None), ("ziwei", "2027-03"), ("bazi", "2027-03-15"), ("hecan", None)):
        r, _ = make_reading(system, b, today=_d(2026, 12, 10), period=period)
        cited = {e for s in r.sections for e in s.evidence + [x for p in s.parts for x in (p.get("evidence") or [])]}
        got = {f["id"] for f in r.evidence_facts}
        assert got and got <= cited and all(f["label"] and "value" in f for f in r.evidence_facts)
        assert cited - got == set()                    # 離線示範只引用盤上有的事實：全部都要帶上
