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
