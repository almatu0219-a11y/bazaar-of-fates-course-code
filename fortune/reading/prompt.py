"""組 prompt（5-2）：AI 拿到的只有「引擎算好的盤面事實」和「查到的知識卡」。
程式算得出來的東西一律不問 AI；方向也由程式先定。"""

from __future__ import annotations

from fortune.chart import ChartData
from fortune.knowledge.store import Card
from fortune.reading.persona import Persona
from fortune.reading.sections import Direction, chart_kind, sections_for


def output_format(system: str = "bazi", kind: str | None = None) -> str:
    titles = [t for _, t in sections_for(system, kind)]
    rest = "\n".join(f"## {t}" for t in titles[2:])
    return f"""輸出格式（嚴格遵守，六段都要有，順序固定，不加其他標題）：

## {titles[0]}
方向：吉／平／凶（照我給的方向，不可自行更改）
（內文 300–500 字，依「寫法」的四步：白話結論 → 盤面分析 → 時間點 → 具體建議）
依據：事實id, 事實id, ...
知識卡：卡id, 卡id（沒有就寫「無」）

## {titles[1]}
...（同上）
{rest}
"""


OUTPUT_FORMAT = output_format()

# 「不可自行推算」的範圍，依系統而定
_NO_CAST = {"bazi": "干支、十神、星曜或宮位", "ziwei": "干支、十神、星曜或宮位"}
_NO_CAST["meihua"] = "起卦數、上下卦、動爻、本卦互卦變卦或體用生剋"
_NO_CAST["xiaoliuren"] = "農曆月日、時辰或六宮落點"
_NO_CAST["liuren"] = "月將、天地盤、四課、課體、三傳或天將"     # 大六壬（12-7）


# 八字流月（今年十二個月）：程式已算好，AI 只挑重點月份講
_LIUYUE_RULE = ("- 盤面事實的「流月」是程式算好的今年十二個月（八字以節氣換月）。「流年」段可點出 2～3 個最值得留意的月份，"
                "寫出國曆起訖日期（照事實寫，不要自己換算），並在「依據」列出該流月的事實 id；其他段落用到也照樣引用。沒有列出的年份或月份不要編造。\n")

# 紫微疊宮（流年 → 大限 → 本命）：程式算好，AI 只解讀
_OVERLAY_RULE = ("- 盤面事實的「疊宮」是程式算好的今年流年十二宮，各疊到大限與本命的哪一宮，以及宮內的星與生年、大限、流年四化。"
                 "談某個主題（例如今年的財運）時，可以說明那一宮疊到哪裡、因此和哪些人事有關（例如疊到父母宮，和父母、長輩、上司有關），"
                 "引用該疊宮事實的 id 與知識卡 gong.diegong；疊宮只說明關聯，吉凶仍看宮內的星與四化。不要自己推算疊宮。\n")

# 紫微三層疊宮：一般解讀＝問流年，只疊本命、大限、流年（fortune/ziwei/layers.py）
from fortune.ziwei.layers import rule_text as _layer_rule  # noqa: E402

_ZW_LIUYUE_RULE = (_layer_rule("liunian")
                   + "- 一般解讀不談流月、流日、小限；命主想看某個月、某一天或某個大限，請他改用「時段」選單的指定時段解讀。\n")

# 紫微廟旺利陷：本流派只論太陽、太陰（fortune/ziwei/brightness.py 本站亮度表）
BRIGHTNESS_RULE = ("- 廟旺利陷只論太陽、太陰：亮度照盤面事實「亮度」組（ziwei.bright.太陽／ziwei.bright.太陰）寫，引用該 id；"
                   "其他星曜一律不談廟旺利陷，也不要自己判斷亮度。日月並明、日月反背只有盤面事實有列（ziwei.geju.*）才可以說。\n"
                   # 空宮借對宮的例外（使用者流派）：跟著所有紫微規則一起給（一般、合參、指定時段、對話）
                   "- 空宮借對宮：本流派規定空宮裡有四煞（擎羊、陀羅、火星、鈴星）或文昌、文曲就不借對宮主星，只以宮內的星論；"
                   "宮位事實寫「不借對宮」的宮，不可說借對宮或用對宮主星來論，知識卡寫的通論借法在這些宮不適用。\n")

# 紫微健康提醒（自訂流派健康表，fortune/ziwei/health.py）：程式判定，AI 照事實說明
HEALTH_RULE = ("- " + "盤面事實的「健康」組（ziwei.health.*）是程式依自訂健康表與引動規則判定的："
               "「重點關注」「正式提醒」是大限或流年化忌飛入命宮、疾厄宮、父母宮（只有強加重才是重點關注；「正式提醒＋中度參考」「正式提醒＋輔助參考」仍是正式提醒，"
               "說明時照這個輕重，三合會照只是輔助參考，不要說成和同宮一樣嚴重）；"
               "「觀察」只有煞曜、沒有化忌引動，不是正式提醒，只能說「可以多觀察」；「天生體質」是本命的體質傾向，不是提醒；"
               "「待確認」是資料不足，照實說明，不要自行推論。煞曜（羊陀火鈴空劫）不可說成化忌引動；七殺是不利主星，不等同四煞空劫。"
               "坐守的生年化忌、自化忌不是飛宮引動。不可把命理結構說成疾病診斷、發病時間或必然災厄。"
               "同一顆化忌被大限、流年同時引動是同一件事，不要說成兩件。"
               "完整解讀時，天生體質在「總論」段帶到，重點關注與正式提醒在「流年」段說明要留意的年份；命主問到健康時，"
               "要詳細說明觸發的宮位、化忌來源、星曜陰陽五行、對應臟腑與病症傾向、人形盤部位與組合。病症只能照事實與 jk. 開頭的卡寫，"
               "不可自行增加；寫成「傳統上容易與…相關、宜多留意或定期檢查」，不要斷言一定會得；提到健康的段落最後要說"
               "「以醫師檢查為準」，並在「依據」列出該健康事實 id、在「知識卡」列出對應的 jk. 卡。\n")
CHAT_HEALTH_RULE = ("- " + "盤面事實的「健康」組（ziwei.health.*）是程式依自訂健康表與引動規則判定的："
               "「重點關注」「正式提醒」是大限或流年化忌飛入命宮、疾厄宮、父母宮（只有強加重才是重點關注；「正式提醒＋中度參考」「正式提醒＋輔助參考」仍是正式提醒，"
               "說明時照這個輕重，三合會照只是輔助參考，不要說成和同宮一樣嚴重）；"
               "「觀察」只有煞曜、沒有化忌引動，不是正式提醒，只能說「可以多觀察」；「天生體質」是本命的體質傾向，不是提醒；"
               "「待確認」是資料不足，照實說明，不要自行推論。煞曜（羊陀火鈴空劫）不可說成化忌引動；七殺是不利主星，不等同四煞空劫。"
               "坐守的生年化忌、自化忌不是飛宮引動。不可把命理結構說成疾病診斷、發病時間或必然災厄。"
               "同一顆化忌被大限、流年同時引動是同一件事，不要說成兩件。"
                    "問到健康、流年或整體運勢，而盤上有重點關注或正式提醒時，一定要提醒：說明宮位、化忌來源與年份、星曜陰陽五行、"
                    "對應臟腑與病症傾向、人形盤部位；問到體質時說明天生體質。病症只能照事實與 jk. 開頭的卡寫，"
                    "用「傳統上容易與…相關」的說法，最後說「以醫師檢查為準」。這類回答可以寫到 600 字。")


# 公司命盤：多加這條硬規則（解讀與對話共用）
COMPANY_RULE = ("- 這張八字盤的主角是一間公司（以成立或開幕的時間排盤，性別欄是負責人的性別、只用來決定大運方向）。"
                "請從經營角度解讀：「經營體質」講公司的風格與強弱項，「營運管理」講制度、管理與資源，"
                "「合作與團隊」講合夥人、同業與員工，「財務」講營收、成本與現金流；不談感情、婚姻、身體健康。"
                "十神在公司盤的意思請優先引用 qiye. 開頭的知識卡。")

# 公司紫微：盤面宮名不變，解讀時換成公司的意思（課程示範對照，流派說法不一）
COMPANY_PALACES = {"命宮": "公司本體、品牌形象", "兄弟宮": "合夥人、股東、同業", "夫妻宮": "合作對象、重要客戶",
                   "子女宮": "分公司、新產品、投資", "財帛宮": "營收、現金流", "疾厄宮": "內部體質、設備、制度隱患",
                   "遷移宮": "對外市場、展店、外地發展", "交友宮": "員工、客戶群", "官祿宮": "營運、本業",
                   "田宅宮": "廠房、辦公室、資產", "福德宮": "負責人心態、企業文化", "父母宮": "主管機關、銀行、上游、總公司"}
COMPANY_ZIWEI_RULE = ("- 這張紫微盤的主角是一間公司（以成立或開幕的時間排盤，性別欄是負責人的性別、只用來決定大限方向）。"
                      "盤面宮名照舊，解讀時換成公司的意思：" + "；".join(f"{k}＝{v}" for k, v in COMPANY_PALACES.items()) + "。"
                      "請從經營角度解讀：「經營體質」看命宮，「營運管理」看官祿宮，「合作與團隊」看夫妻宮（合作對象）與交友宮（員工、客戶），"
                      "「財務」看財帛宮；疊宮、流月也照這套意思說（例如疊到父母宮，和主管機關、銀行或上游有關）；不談感情、婚姻、身體健康。"
                      "宮位在公司盤的意思請優先引用 qiye.gong. 開頭的知識卡，並說明這是課程示範的對照。")


COMPANY_ADVICE_RULE = ("- 公司盤每段最後要給 1～2 條可以執行的經營建議（例如哪幾年適合擴張或保守、合作與用人要留意什麼、"
                       "現金流怎麼準備），時間要照盤面事實寫，並把決定交回負責人。")

# 加深解讀：每段固定四步，分析要談到盤上的組合與互動，不只講單一顆星或單一十神
_DEPTH_COMMON = ("- 每段內文照四步寫：①一兩句白話結論與生活（或經營）上的影響；②盤面分析：說明是盤上哪些事實互相作用造成這個結論，"
                 "專業術語可以用，但每個術語第一次出現時要在後面用括號附白話解釋；③時間點：有大運、大限、流年、流月事實時寫出年份或月份；"
                 "④一兩條做得到的具體建議。四步都只能用盤面事實與知識卡，事實不夠就少寫，不要湊字。\n")
_DEPTH_RULE = {
    "bazi": ("- 八字分析要有深度：談日主旺衰與喜忌、十神之間的組合與生剋（例如食神生財、官印相生、比劫奪財），"
             "天干合沖、地支刑沖合害、格局，以及大運、流年怎麼引動原局；只談盤面事實裡有的組合。\n"),
    "ziwei": ("- 紫微分析要有深度：談主星與輔星、煞星的組合，生年與大限、流年四化飛入哪一宮、造成什麼影響，"
              "三方四正（本宮、對宮、三合宮）的互相照應，以及疊宮；只談盤面事實裡有的星與四化。\n"),
}


def depth_rule(system: str) -> str:
    """八字、紫微的加深解讀規則；其他系統只用共通四步。"""
    return _DEPTH_COMMON + _DEPTH_RULE.get(system, "")


def company_rule(system: str) -> str:
    """公司盤的硬規則：八字、紫微各一條；其他系統沒有公司盤。"""
    return {"bazi": COMPANY_RULE, "ziwei": COMPANY_ZIWEI_RULE}.get(system, "")


# 問事（占事）：起卦時刻是問事當下，六段都圍繞所問的那件事
QUESTION_RULE = ("- 這是「占事」：起卦的時刻是命主問事的當下，不是生辰。六段都要圍繞命主問的那一件事回答"
                 "（這件事會怎麼發展、對方或環境如何、結果與時機、可以怎麼做），不要談命主一生的性格與命運。")


def system_prompt(persona: Persona, system: str = "bazi", kind: str | None = None) -> str:
    """固定不變的部分（人設、規則、格式）放 system，可被快取。"""
    rules = "\n".join(f"- {r}" for r in persona.tone_rules) or "- 只根據提供的事實與知識卡說話"
    avoid = persona.avoid({"醫療": "醫療診斷", "投資": "投資標的或進出時機", "法律": "法律結論", "生死": "壽命生死"})
    return f"""你是命理師「{persona.name}」。{persona.style}

硬規則：
{rules}
- 你不會排盤。盤面已由程式算好，列在「盤面事實」裡，每條前面有 [id]。你只能解讀這些事實，不可自行推算{_NO_CAST.get(system, _NO_CAST["bazi"])}。
- 每一段的「依據」只能寫出現在盤面事實裡的 id；「知識卡」只能寫我提供的卡 id。沒有依據的句子不要寫。
- 每段的「方向」我已經先判定好，照抄，不可改。你可以在內文裡用措辭表達程度，但結論方向必須一致。
- 不談{avoid}；不說「保證」「百分之百」「一定會」。
- 資料不足（時辰不明、性別未填）時，相關判斷要明說「資料不足」，不要補猜。
{_LIUYUE_RULE if system == "bazi" else ""}{_OVERLAY_RULE + _ZW_LIUYUE_RULE + BRIGHTNESS_RULE if system == "ziwei" else ""}{HEALTH_RULE if system == "ziwei" and kind != "company" else ""}{depth_rule(system)}- 盤面事實末尾列出的「流派歧見」是換一派會得到的不同結果；提到那些格子時要說明本盤依哪一派，不可自行換派。
- 用繁體中文，口語但不輕浮，每段獨立成文。{chr(10) + company_rule(system) + chr(10) + COMPANY_ADVICE_RULE if kind == "company" and company_rule(system) else ""}{chr(10) + QUESTION_RULE if kind == "question" else ""}

{output_format(system, kind)}"""


def ai_subject(chart: ChartData) -> str:
    """送給 AI 的「命主」：不帶稱呼、姓名、出生地（個資不外送；畫面上的 subject 照舊顯示）。"""
    return {"company": "本公司", "question": "問事人"}.get(chart_kind(chart), "命主")


ADULT_AGE = 18      # 台灣民法：滿 18 歲成年


def minor_age(chart: ChartData, when=None) -> int | None:
    """個人盤命主在 when（預設排盤當天）未滿 18 歲時回實歲，否則 None。"""
    from datetime import date as _date
    b = chart.birth or {}
    if (b.get("kind") or "person") != "person" or not b.get("birth_date"):
        return None
    bd = _date.fromisoformat(str(b["birth_date"])[:10])
    when = when or (chart.cast_at.date() if chart.cast_at else _date.today())
    age = when.year - bd.year - ((when.month, when.day) < (bd.month, bd.day))
    return age if 0 <= age < ADULT_AGE else None


def minor_rule(chart: ChartData, when=None) -> str:
    """紫微未成年（使用者流派 2026-12）：官祿宮一律解讀成在學校的表現。八字、公司盤、成年人回空字串。"""
    age = minor_age(chart, when)
    if age is None or chart.system != "ziwei":
        return ""
    return (f"\n\n=== 未成年規則 ===\n命主當時未成年（實歲 {age} 歲）：紫微官祿宮看的是學業。凡是談到官祿宮（「事業」段、事業財務段等），"
            "都要解讀在學校的表現——學習態度、成績與考試、和老師同學的相處、適合發展的科目或才藝方向；"
            "不要談職場、升遷、創業、收入。")


def user_prompt(chart: ChartData, cards: list[Card], dirs: list[Direction], focus: str | None = None) -> str:
    dir_lines = "\n".join(f"- {t}（{d.key}）：{d.direction}　理由：{d.reason}　相關事實：{', '.join(d.evidence)}"
                          for (k, t), d in zip(sections_for(chart.system, chart_kind(chart)), dirs))
    cards_text = "\n\n".join(c.brief() for c in cards) or "（無）"
    if focus and chart_kind(chart) == "question":
        focus_line = f"\n\n所問之事：{focus}（六段都圍繞這件事回答，仍只用上面的事實與卡）"
    else:
        focus_line = f"\n\n命主特別想問：{focus}（請在相關段落多著墨，但仍只用上面的事實與卡）" if focus else ""
    return f"""命主：{ai_subject(chart)}
系統：{chart.system_zh}
流派：{chart.school.get('summary', '課程預設')}

=== 盤面事實（唯一可用的依據）===
{chart.facts_text()}

=== 各段方向（程式已判定，照抄）===
{dir_lines}

=== 知識卡（唯一可引用的卡）===
{cards_text}{focus_line}{minor_rule(chart)}

請依格式輸出六段解讀。"""
