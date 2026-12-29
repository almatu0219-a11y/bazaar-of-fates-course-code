"""主題解讀（使用者 2026-12-13：解讀太籠統 → 選一個主題、一個時間，整篇只寫那一件事）。

- 個人盤主題：事業、財運、感情、人際、健康（只有紫微）、學業（不限年齡：讀書、考試、證照、進修都算）。
- 公司盤主題：營運管理、財務、合作與團隊（宮位、十神照公司的意思）。
- 時間：整體（一生＋今年）、指定年份、月份、日期、期間、大限（紫微）；盤面照一般解讀或指定時段的排法。
- 段落：天生底子（公司：公司的底子）→ 這十年的大環境 → 指定時間的變化 → 具體建議（公司：經營建議）。
  紫微問流月、流日時只疊三層、沒有本命層，改成「這段時間的大背景」→ 變化 → 建議。一次 AI 呼叫，整篇 1,500～2,500 字。
- 程式先挑出這個主題的必寫重點（keypoints.topic_points）；不判吉凶。
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from typing import Any

from fortune.birth import BirthInput
from fortune.chart import ChartData, cast
from fortune.knowledge.store import Card, select_cards
from fortune.period import Period, parse_period, period_chart
from fortune.reading import llm
from fortune.reading import prompt as P
from fortune.reading.keypoints import COMPANY_TOPICS, TOPICS, topic_block, topic_names
from fortune.reading.persona import Persona, load_persona
from fortune.reading.sections import chart_kind

NO_JUDGE = "這一段不判吉凶：照盤面事實說明哪裡要留意、哪裡可以把握"
LENGTH = {"base": "400–600", "decade": "300–500", "timing": "500–800", "advice": "300–500"}
BRIEF_TIMING = "800–1200"          # 只看時段變化：時間點這段寫長一點
BRIEF_RULE = ("- 這次只看時段變化：不要另外談天生的個性、底子或這十年的大環境；需要時只用一兩句帶出背景，"
              "把篇幅放在指定時間裡哪些日子（月份、年份）要留意、可以把握，以及為什麼，日期照事實寫。"
              "說「為什麼」時，要依疊宮、飛化（誰飛忌進來、飛忌到哪裡）或十神與合沖的事實，說明變化是從哪一方面引起或牽動的"
              "（例如工作、另一半、家人、朋友合夥、健康）；盤面沒有這種線索就不要自己推測原因。\n")

TOPIC_LOOK = {
    "career": {"ziwei": "官祿宮為主，搭配三方四正的命宮、財帛宮、遷移宮",
               "bazi": "官殺（壓力、上司、規範）、印（專業與支持）、食傷（技術與產出），以及大運、流年怎麼引動它們"},
    "wealth": {"ziwei": "財帛宮為主，田宅宮（存錢、房產）與福德宮（花錢的心態）輔助",
               "bazi": "財星在哪裡、財是不是喜用、食傷生財、比劫分財，以及大運、流年怎麼引動"},
    "love": {"ziwei": "夫妻宮為主，對宮官祿宮與福德宮（感情裡的心境）輔助",
             "bazi": "日支（配偶宮）、夫星（女命看官殺、男命看財星）、日支的合沖，以及大運、流年怎麼引動"},
    "people": {"ziwei": "交友宮（朋友、同事、部屬）與兄弟宮（兄弟姊妹、合夥）為主，遷移宮（在外的人緣）輔助",
               "bazi": "比劫（朋友、同儕、競爭）、官殺（上司）、印（長輩貴人），以及原局與流年的合沖"},
    "health": {"ziwei": "疾厄宮與命宮，以及「健康」組事實（照健康規則寫，不可自己判部位或程度）"},
    "study": {"ziwei": "官祿宮（學業與學習表現）、父母宮（考試、文書、師長），以及文昌、文曲與化科",
              "bazi": "印星（學習、考試、證照）、食傷（理解、表達與發揮）、官殺（考試壓力與紀律）"},
}
COMPANY_LOOK = {
    "career": {"ziwei": "官祿宮（營運、本業）為主，命宮（公司本體、品牌形象）與三方四正輔助",
               "bazi": "官殺（規範、主管機關與經營壓力）、印（資源、證照、品牌）、食傷（產品、服務與創新），以及大運、流年怎麼引動"},
    "wealth": {"ziwei": "財帛宮（營收、現金流）為主，田宅宮（廠房、辦公室、資產）輔助",
               "bazi": "財星（營收與資源）、財是不是喜用、食傷生財（產品帶來營收）、比劫分財（同業競爭、合夥分利）"},
    "people": {"ziwei": "夫妻宮（合作對象、重要客戶）的三方四正為主，兄弟宮（合夥人、股東、同業）、交友宮（員工、客戶群）輔助",
               "bazi": "比劫（合夥人、股東、同業）、官殺（主管機關、管理制度）、印（上游、銀行與支持者），以及原局與流年的合沖"},
}
STUDY_NOTE = ("- 「學業」不限年齡：命主可能是學生，也可能在職進修、考證照、讀研究所。只談讀書、考試、證照、進修、適合的科目與學習方法，"
              "不談升遷與收入。\n")


def _look(kind: str | None) -> dict[str, dict[str, str]]:
    return COMPANY_LOOK if kind == "company" else TOPIC_LOOK


def check_topic(system: str, topic: str, kind: str | None = "person", period: str | None = None) -> str:
    """看不懂或不支援就丟 ValueError；回中文主題名。kind：person／company；period：原始字串。"""
    if system not in ("bazi", "ziwei"):
        raise ValueError("主題解讀只支援八字、紫微斗數")
    if kind not in (None, "person", "company"):
        raise ValueError("主題解讀只支援個人盤與公司盤")
    names = topic_names(kind)
    if topic not in names:
        if kind == "company" and topic in TOPICS:
            raise ValueError(f"公司盤的主題只有：{'、'.join(COMPANY_TOPICS.values())}")
        raise ValueError(f"主題請選：{'、'.join(names.values())}")
    if system not in _look(kind)[topic]:
        raise ValueError(f"{names[topic]}主題只支援紫微斗數（八字盤沒有健康的判定）")
    return names[topic]


def _timing_title(period: Period | None) -> str:
    if period is None:
        return "今年的變化"
    if period.daxian:
        return "十年裡的關鍵年份"
    if period.year:
        return "這一年的變化"
    if period.span:
        return "這段期間的變化"
    return "這一天的變化" if period.day else "這個月的變化"


def sections(system: str, period: Period | None, kind: str | None = "person", brief: bool = False,
             topic: str | None = None) -> list[tuple[str, str]]:
    """brief（使用者 2026-12-13「只看時段變化」）：不寫天生底子與大環境，只寫時間點的變化與建議。"""
    group = period.group if period is not None else "liunian"
    timing = ("timing", _timing_title(period))
    advice = ("advice", "經營建議" if kind == "company" else HEALTH_ADVICE_TITLE if topic == "health" else "具體建議")
    if brief:
        return [timing, advice]
    if system == "ziwei" and group in ("liuyue", "liuri"):      # 紫微流月、流日組沒有本命層：不談天生底子
        return [("decade", "這段時間的大背景"), timing, advice]
    decade = ("decade", "這個大限的大環境" if period is not None and period.daxian else "這十年的大環境")
    return [("base", "公司的底子" if kind == "company" else "天生底子"), decade, timing, advice]


# ---------------------------------------------------------------- prompt
# 使用者 2026-12-15：健康專題不寫建議，最後一段只整理要注意的部分
HEALTH_ADVICE_TITLE = "要留意的重點"
HEALTH_ADVICE_JOB = "把前面提到要留意的年份、部位與狀況（重點關注、正式提醒、觀察）整理成幾條，只寫要注意的部分，不寫保養方法、生活建議或該怎麼做"

SECTION_JOB = {
    "base": "本命盤：這件事天生的樣子與一輩子的傾向",
    "decade": "目前（或指定時間所在）的大運／大限：這十年這件事的大環境",
    "timing": "指定時間（沒有指定就是今年）的具體變化：哪些月份、日子或年份要留意、可以把握，日期照事實寫",
    "advice": "依前面幾段整理出 3～5 條做得到的建議：做什麼、什麼時候、怎麼做",
}


def _time_rule(system: str, period: Period | None) -> str:
    from fortune.ziwei import layers as LY
    if period is None:
        return P._LIUYUE_RULE if system == "bazi" else P._OVERLAY_RULE + LY.rule_text("liunian")
    zw = ""
    if system == "ziwei":
        zw = LY.rule_text(period.group) + (P._OVERLAY_RULE.replace("今年", "這一年") if period.group == "liunian" else "")
    if period.daxian:
        return zw + ("- 指定的是一個大限（十年）：依大限十二宮疊本命、大限四化與生年四化；小限只用來指出十年裡哪幾年特別被引動，"
                     "小限四化照盤面小限事實寫（依小限命宮宮干），不要自己推算。\n")
    if period.year:
        return zw + ("- 指定的是一個流年（盤面事實的「指定時段」寫明國曆起訖）。八字的十二個流月已算好，點出較順與要留意的月份並寫出國曆起訖；"
                     "紫微這次不談流月、流日。\n") if system == "bazi" else zw + "- 指定的是一個流年（盤面事實的「指定時段」寫明國曆起訖）；紫微這次不談流月、流日。\n"
    return zw + ("- 指定的是國曆的一段時間（盤面事實的「指定時段」寫明日期）：以流月（指定日期或短期間再加流日）為主，"
                 "日期照事實寫，不要自己換算農曆或節氣；一個國曆月跨兩個流月時，分前後兩段說清楚。"
                 "流日的算法：八字是那一天的日柱；紫微照文墨天機的取法，程式已算好，不要自己推算。\n")


def output_format(system: str, period: Period | None, kind: str | None = "person", brief: bool = False, topic: str | None = None) -> str:
    secs = sections(system, period, kind, brief, topic)
    job = lambda k: HEALTH_ADVICE_JOB if topic == "health" and k == "advice" else SECTION_JOB[k]  # noqa: E731
    body = "\n\n".join(f"## {t}\n（內文 {BRIEF_TIMING if brief and k == 'timing' else LENGTH[k]} 字：{job(k)}）\n依據：事實id, 事實id, ...\n知識卡：卡id, 卡id（沒有就寫「無」）"
                       for k, t in secs)
    return f"""輸出格式（嚴格遵守，{len(secs)} 段都要有，段名照下面一字不改，順序固定，不加其他標題）：

{body}
"""


def _company_rules(system: str) -> str:
    return P.company_rule(system) + "\n" + P.COMPANY_ADVICE_RULE + "\n"


def system_prompt(persona: Persona, system: str, topic: str, period: Period | None, kind: str | None = "person", brief: bool = False) -> str:
    rules = "\n".join(f"- {r}" for r in persona.tone_rules) or "- 只根據提供的事實與知識卡說話"
    avoid = persona.avoid({"醫療": "醫療診斷", "投資": "投資標的或進出時機", "法律": "法律結論", "生死": "壽命生死"})
    name = topic_names(kind)[topic]
    company = _company_rules(system) + "- 公司盤的主題解讀：「天生底子」改叫「公司的底子」（成立盤的經營體質），「具體建議」改叫「經營建議」。\n" if kind == "company" else ""
    zw = (P.BRIGHTNESS_RULE + (P.HEALTH_RULE + "- 本篇就是健康專題：上面說要寫在「健康」段的內容，照段落分工寫在本篇各段。\n" if topic == "health" else "")) if system == "ziwei" else ""
    return f"""你是命理師「{persona.name}」。{persona.style}

硬規則：
{rules}
- 你不會排盤。盤面已由程式算好，列在「盤面事實」裡，每條前面有 [id]。你只能解讀這些事實，不可自行推算干支、十神、星曜、宮位、流月或流日。
- 每一段的「依據」只能寫出現在盤面事實裡的 id；「知識卡」只能寫我提供的卡 id。沒有依據的句子不要寫。
- 不判吉凶：不寫「吉」「凶」「大吉」「不利」這類定論，也不打分數；只說哪裡可以把握、哪裡要留意，並寫出依據。
- 不談{avoid}；不說「保證」「百分之百」「一定會」。
- 資料不足（時辰不明、性別未填）時，相關判斷要明說「資料不足」，不要補猜。
- 這是「{name}」專題解讀：整篇只談{name}。其他方面（例如家庭、健康、錢）只有在直接影響{name}時才一兩句帶過，不要另外展開。
- 看盤重點：{_look(kind)[topic][system]}。
{STUDY_NOTE if topic == "study" else ""}{company}{BRIEF_RULE if brief else ""}{_time_rule(system, period)}{zw}{P.depth_rule(system)}- 盤面事實末尾列出的「流派歧見」是換一派會得到的不同結果；提到那些格子時要說明本盤依哪一派，不可自行換派。
- 用繁體中文，口語但不輕浮，每段獨立成文。

{output_format(system, period, kind, brief, topic)}"""


def _when_text(chart: ChartData, period: Period | None) -> str:
    if period is not None:
        return period.text
    ln = next((f for f in chart.facts if re.match(r"(bazi|ziwei)\.liunian\.\d{4}$", f.id) and "今年" in f.note), None)
    return f"整體（一生＋今年{' ' + ln.id.rsplit('.', 1)[-1] + ' 年' if ln else ''}）"


def user_prompt(chart: ChartData, topic: str, period: Period | None, cards: list[Card], focus: str | None, brief: bool = False) -> str:
    kind = chart_kind(chart)
    secs = sections(chart.system, period, kind, brief)
    kp = topic_block(chart, topic, secs, period)
    kp_text = f"\n=== 各段必寫重點（程式依重要性排好；每段先把這些逐條寫透）===\n{kp}\n" if kp else ""
    cards_text = "\n\n".join(c.brief() for c in cards) or "（無）"
    focus_line = f"\n\n{P.ai_subject(chart)}特別想問：{focus}（請在相關段落多著墨，但仍只用上面的事實與卡）" if focus else ""
    return f"""命主：{P.ai_subject(chart)}
系統：{chart.system_zh}
流派：{chart.school.get('summary', '課程預設')}
主題：{topic_names(kind)[topic]}
時間：{_when_text(chart, period)}

=== 盤面事實（唯一可用的依據）===
{chart.facts_text()}
{kp_text}
=== 知識卡（唯一可引用的卡）===
{cards_text}{focus_line}

請依格式輸出「{topic_names(kind)[topic]}」專題的解讀。"""


# ---------------------------------------------------------------- 解析
def parse(text: str, system: str, period: Period | None, kind: str | None = "person", brief: bool = False, topic: str | None = None):
    from fortune.reading.report import Section, _split_by_titles
    from fortune.reading.report import split_ids as split
    secs = sections(system, period, kind, brief, topic)
    found: dict[str, Any] = {}
    for key, body in _split_by_titles(text, {t: k for k, t in secs}):
        if key in found:
            continue
        ev = re.search(r"^\s*依據[：:]\s*(.*)$", body, re.M)
        cd = re.search(r"^\s*知識卡[：:]\s*(.*)$", body, re.M)
        content = re.sub(r"^\s*(方向|依據|知識卡)[：:].*$", "", body, flags=re.M)
        content = re.sub(r"^\s*#{1,6}\s*", "", content, flags=re.M)
        content = re.sub(r"\n{3,}", "\n\n", content).strip()
        found[key] = Section(key=key, title=dict(secs)[key], direction="", direction_reason=NO_JUDGE,
                             text=content, evidence=split(ev.group(1)) if ev else [], cards=split(cd.group(1)) if cd else [])
    return [found.get(k) or Section(key=k, title=t, direction="", direction_reason=NO_JUDGE, text="（本段缺漏：模型未依格式輸出）")
            for k, t in secs]


# ---------------------------------------------------------------- 離線示範
def mock_text(chart: ChartData, topic: str, period: Period | None, persona: Persona, brief: bool = False) -> str:
    from fortune.reading.keypoints import topic_points
    try:
        pts = topic_points(chart, topic, period)
    except Exception:
        pts = {}
    have = set(chart.fact_ids())
    kind = chart_kind(chart)
    name = topic_names(kind)[topic]
    out = [f"（離線示範・{name}專題・{persona.name}）\n"]
    for k, t in sections(chart.system, period, kind, brief, topic):
        cited = lambda p: [i.strip() for m in re.findall(r"（事實：(.*?)）$", p) for i in m.split(",") if i.strip() in have]  # noqa: E731
        lines = [p for p in (pts.get(k) or []) if cited(p)]         # 和 topic_block 一樣：事實已被篩掉的重點不用
        ids = [i for p in lines for i in cited(p)]
        ids = ids or [f.id for f in chart.facts[:2]]
        body = ("；".join(re.sub(r"（事實：.*?）$", "", p) for p in lines[:3]) or f"{name}方面，照盤面事實整理重點。") \
            if k != "advice" else ("依前面幾段，整理要留意的年份與部位。" if topic == "health" else
                                   "依前面幾段，在較順的時候推動重要的事，要留意的時候放慢腳步、多做準備。")
        out.append(f"## {t}\n{body}\n依據：{', '.join(dict.fromkeys(ids))}\n知識卡：無\n")
    return "\n".join(out)


# ---------------------------------------------------------------- 流程
from fortune.school import resolve as _resolve_school


def _prepare(system: str, birth: BirthInput, topic: str, period_s: str | None, focus, today: date | None, school, brief: bool = False):
    from fortune.ziwei.layers import filter_chart
    check_topic(system, topic, birth.kind, period_s)
    note = None
    if system == "ziwei":                        # 紫微流年＋問時間點：自動改看全年各月（使用者 2026-12-16）
        from fortune.period import timing_period
        period_s, note = timing_period(period_s, focus, birth)
    period = parse_period(period_s, birth) if period_s else None
    from fortune.ziwei.shiji import purposes_for                 # 月份看主題對應的宮（使用者 2026-12-17 選 A）
    chart = period_chart(system, birth, period, school=school,
                         purposes=purposes_for(focus, topic, birth.is_company) if system == "ziwei" else None) if period else \
        filter_chart(cast(system, birth, today=today, school=school), "liunian")
    if note:
        chart = chart.model_copy(update={"warnings": [note] + list(chart.warnings)})
    xref = False
    if system == "ziwei" and topic in ("love", "health") and not birth.is_company and (period is None or period.year):   # 感情（2026-12-23）、健康（2026-12-29）主題問某一年：另附小限
        from fortune.chart import _lunar_year_of
        from fortune.ziwei.layers import xiaoxian_ref_fact
        y = period.label_year if period else _lunar_year_of(today or date.today())
        xf = xiaoxian_ref_fact(birth, y, topic, school or _resolve_school(), date(y, 7, 1) if period else (today or date.today()))
        if xf:
            chart, xref = chart.model_copy(update={"facts": chart.facts + [xf]}), True
    from fortune.ziwei import star_traits as ST
    chart = ST.add_to(chart)                      # 星曜特性（2026-12-24 使用者要求）
    cards = select_cards(chart)
    persona = load_persona()
    sp = system_prompt(persona, system, topic, period, chart_kind(chart), brief)
    if system == "ziwei":
        sp = ST.with_rule(sp)
    if xref:
        from fortune.ziwei.layers import XIAOXIAN_REF_RULE
        sp = sp.replace("\n輸出格式", "\n" + XIAOXIAN_REF_RULE + "\n輸出格式", 1) if "\n輸出格式" in sp else sp + "\n" + XIAOXIAN_REF_RULE
    fallback = lambda: mock_text(chart, topic, period, persona, brief)  # noqa: E731
    return chart, period, cards, persona, sp, user_prompt(chart, topic, period, cards, focus, brief), fallback


def _finish(chart: ChartData, topic: str, period: Period | None, persona, res: llm.LLMResult, brief: bool = False):
    from fortune.config import get_settings
    from fortune.reading.checks import run_checks
    from fortune.reading.report import Reading, attach_evidence
    from fortune.ziwei.health import reminders
    kind = chart_kind(chart)
    name = topic_names(kind)[topic]
    r = Reading(system=chart.system, system_zh=f"{chart.system_zh}・{name}專題", subject=chart.subject, persona=persona.name,
                sections=parse(res.text, chart.system, period, kind, brief, topic), disclaimer=persona.disclaimer, raw_text=res.text,
                cost_usd=res.cost_usd, backend=res.backend, model=res.model, byok=res.byok,
                usage={"input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cache_read_tokens": res.cache_read_tokens},
                warnings=list(chart.warnings), period=period.key if period else "",
                period_text=f"{name}・{_when_text(chart, period)}{'・只看變化' if brief else ''}", topic=topic)
    if res.truncated:
        r.warnings = r.warnings + [f"模型輸出達 token 上限被截斷（已重試一次），缺漏段落請提高 READING_MAX_TOKENS（目前 {get_settings().reading_max_tokens}）"]
    elif res.retried:
        r.warnings = r.warnings + ["模型第一次輸出被 token 上限截斷，已自動加倍重試成功"]
    r.checks = run_checks(r, chart)
    if chart.system == "ziwei" and topic == "health" and kind != "company":
        r.health = reminders(chart.facts)
    if chart.system == "ziwei":                  # 時機挑選：程式直接列出，不靠 AI 寫（使用者 2026-12-16）
        from fortune.ziwei.shiji import block
        r.timing = block(chart.facts)
    return attach_evidence(r, chart)


def make_topic_reading(system: str, birth: BirthInput, topic: str, *, period: str | None = None, focus: str | None = None,
                       today: date | None = None, school=None, situation: str | None = None, brief: bool = False) -> tuple[Any, ChartData]:
    from fortune.reading.report import with_situation
    chart, per, cards, persona, sp, up, fallback = _prepare(system, birth, topic, period, focus, today, school, brief)
    res = llm.complete(sp, up + P.situation_block(situation), fallback=fallback)
    return with_situation(_finish(chart, topic, per, persona, res, brief), situation), chart


def stream_topic_reading(system: str, birth: BirthInput, topic: str, *, period: str | None = None, focus: str | None = None,
                         today: date | None = None, school=None, provider=None, situation: str | None = None,
                         brief: bool = False) -> Iterator[Any]:
    from fortune.reading.report import with_situation
    chart, per, cards, persona, sp, up, fallback = _prepare(system, birth, topic, period, focus, today, school, brief)
    for item in llm.stream(sp, up + P.situation_block(situation), fallback=fallback, provider=provider):
        if isinstance(item, llm.LLMResult):
            yield with_situation(_finish(chart, topic, per, persona, item, brief), situation), chart
        else:
            yield item
