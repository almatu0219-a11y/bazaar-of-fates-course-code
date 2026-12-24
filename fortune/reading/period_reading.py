"""指定時段解讀：針對國曆某個月或某一天，專門解讀那段時間（八字或紫微，一次 AI 呼叫）。

- 盤面由 fortune.period 排出：本命＋當時的大運／大限、流年、碰到的流月，指定日期再加流日。
- 段落：整體、事業財務、人際感情、（紫微個人盤）健康提醒、宜忌建議；公司盤改成整體、營運財務、合作人際、宜忌建議。
- 方向：只有八字的「整體」由程式判定：流月、流日看綜合判定（五行喜忌＋和本命、大運、流年〔流日再加流月〕的沖合刑害）；全部較順＝吉、全部要留意＝凶、其他＝平；
  其他段與紫微不判吉凶（方向空白），AI 只能照事實說「要留意」「可以把握」。
- 查核照一般解讀（盤面、引用、越界）。
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from fortune.birth import BirthInput
from fortune.chart import ChartData
from fortune.knowledge.store import Card, select_cards
from fortune.period import Period, parse_period, period_chart
from fortune.reading import llm
from fortune.reading import prompt as P
from fortune.reading.persona import Persona, load_persona
from fortune.reading.sections import Direction, chart_kind, is_minor

PERSON = [("overview", "整體"), ("career", "事業財務"), ("love", "人際感情"), ("health", "健康提醒"), ("advice", "宜忌建議")]
COMPANY = [("overview", "整體"), ("career", "營運財務"), ("love", "合作人際"), ("advice", "宜忌建議")]
NO_JUDGE = "這一段不判吉凶：照盤面事實說明哪裡要留意、哪裡可以把握"


SAFETY = ("safety", "出行安全")      # 指定期間（出國、搬家、計畫）：車關、意外、出行要留意的地方（個人盤）


def sections(system: str, kind: str, span: bool = False, minor: bool = False) -> list[tuple[str, str]]:
    if kind == "company":
        return COMPANY
    out = PERSON if system == "ziwei" else [s for s in PERSON if s[0] != "health"]   # 八字盤沒有健康事實
    if minor:                                                  # 未成年：事業財務改「學業財務」
        out = [(k, "學業財務" if k == "career" else t) for k, t in out]
    return out[:-1] + [SAFETY] + out[-1:] if span else out


def _tone_dir(tones: list[str]) -> str:
    if tones and all(t == "較順" for t in tones):
        return "吉"
    if tones and all(t == "要留意" for t in tones):
        return "凶"
    return "平"


def directions(chart: ChartData, period: Period) -> list[Direction]:
    from fortune.reading.sections import unjudge
    return unjudge(_judged(chart, period), chart.system, chart_kind(chart))


def _judged(chart: ChartData, period: Period) -> list[Direction]:
    kind = chart_kind(chart)
    out = []
    what = "流日" if period.daily else "流月"
    targets = [f for f in chart.facts if f.group == what and not f.id.endswith(".start")]
    if period.daxian:
        targets = []
    for key, _ in sections(chart.system, kind, period.span, is_minor(chart, period.start)):
        if key == "overview" and chart.system == "bazi":
            from fortune.bazi.month_grade import tone_of
            pairs = [(f, tone_of(f.note)) for f in targets]
            tones = [t for _, t in pairs]
            d = _tone_dir(tones)
            rule = (f"{what}綜合判定（五行喜忌，加上和本命、大運、流年{'、流月' if period.daily else ''}的沖合刑害，說明裡有加減原因）"
                    "——全部較順為吉、全部要留意為凶、其他為平")
            if period.span or period.year:                    # 期間、整年：列出較順與要留意的日子（月份）
                name = lambda f: f.label.split(" ", 1)[0][5:] if period.daily else f.label  # noqa: E731 — 日子寫 03/15，月份寫完整標籤
                good = "、".join(name(f) for f, t in pairs if t == "較順") or "無"
                bad = "、".join(name(f) for f, t in pairs if t == "要留意") or "無"
                reason = f"規則：{rule}；較順的{'日子' if period.daily else '月份'}：{good}；要留意的：{bad}"
            else:
                reason = f"規則：{rule}；本段{what}：" + "、".join(f"{f.label.split(' ', 1)[-1]}{t}" for f, t in pairs)
            out.append(Direction(key, d, reason, [f.id for f in targets]))
        else:
            out.append(Direction(key, "", NO_JUDGE, []))
    return out


# ---------------------------------------------------------------- prompt
PERIOD_RULE = (
    "- 這是「指定時段」解讀：只談使用者指定的那段國曆時間（盤面事實的「指定時段」一條寫明日期），不要談一生的性格與命運，也不要談其他年份或月份。\n"
    "- 依據以該時段的流月（指定日期時再加流日）為主，搭配當時的大運／大限、流年與本命盤說明它怎麼被引動；"
    "日期照事實寫（流月事實裡有國曆起訖），不要自己換算農曆或節氣。一個國曆月跨兩個流月時，要分前後兩段說清楚各自的日期。\n"
    "- 「方向」空白的段落不判吉凶，不可寫「吉」「凶」「大吉」之類的定論，只能說哪裡要留意、哪裡可以把握，並寫出依據。"
    "有方向的段落照抄方向。\n"
    "- 流日的算法：八字是那一天的日柱；紫微照文墨天機的取法（流月命宮起初一、順行一日一宮），程式已算好，不要自己推算。\n"
)
SPAN_RULE = (
    "- 這是「指定期間」（例如出國、搬家、一段計畫）：盤面事實逐日（31 天以內）或逐月列出，"
    "請點出期間裡較順、可以安排重要事情的日子（月份），以及要留意的日子（月份），日期照事實寫。"
    "「整體」段有方向時，照方向理由裡程式列出的「較順」「要留意」日子寫，不要自己另判。\n"
)
SAFETY_RULE = (
    "- 「出行安全」段談車關、意外、出行與交通要留意的地方：只依盤面事實（例如煞星、化忌落在命宮、遷移、疾厄，"
    "或八字流日與本命、大運的沖刑），點出哪幾天要多留意交通、行程與身體，給具體的預防建議（行程留餘裕、不趕路、注意交通安全等）。"
    "這是提醒不是預言：不可說「一定出事」「有血光之災」之類的話，不談生死；盤面沒有明顯的訊號就說「沒有特別的警訊，照一般安全習慣即可」。\n"
)
YEAR_RULE = (
    "- 這是「指定年份」解讀：只談這一個流年（盤面事實的「指定時段」一條寫明國曆起訖；八字以立春、紫微以農曆新年為界），"
    "不要談一生的性格，也不要談其他年份。\n"
    "- 八字：依據以流年為主，搭配當時的大運與本命；十二個流月已算好，點出較順、可以安排重要事情的月份與要留意的月份，"
    "寫出國曆起訖（照事實寫）。「整體」段有方向時，照方向理由裡程式列出的月份寫，不要自己另判。\n"
    "- 紫微：這次只疊本命、大限、流年三層，依疊宮與流年四化說明；不談流月、流日，不要自己推算月份。\n"
    "- 「方向」空白的段落不判吉凶，不可寫「吉」「凶」「大吉」之類的定論，只能說哪裡要留意、哪裡可以把握，並寫出依據。\n"
)
DAXIAN_RULE = (
    "- 這是「指定大限」解讀：只談這個大限的十年（盤面事實的「指定時段」一條寫明起訖），不要談一生的性格，也不要逐月逐日談。\n"
    "- 依據以大限十二宮疊本命、大限四化與生年四化為主，小限用來指出十年裡哪幾年特別被引動，小限四化與小限祿羊陀照盤面小限事實寫（依小限命宮宮干），不要自己推算。\n"
    "- 「方向」空白的段落不判吉凶，不可寫「吉」「凶」「大吉」之類的定論，只能說哪裡要留意、哪裡可以把握，並寫出依據。\n"
)


def output_format(system: str, kind: str, span: bool = False, minor: bool = False) -> str:
    secs = sections(system, kind, span, minor)
    first, rest = secs[0][1], "\n".join(f"## {t}\n...（同上）" for _, t in secs[1:])
    from fortune.reading.sections import judging
    head = "方向：吉／平／凶（照我給的；我給的方向是空白就不要寫這一行）\n" if judging(system, kind) else ""   # 不判吉凶時整行拿掉（和一般解讀一致）
    return f"""輸出格式（嚴格遵守，{len(secs)} 段都要有，順序固定，不加其他標題）：

## {first}
{head}（內文 300–500 字，生活化、不寫術語：結論 → 原因 → 生活情境 → 日期或年份 → 具體建議）
依據：事實id, 事實id, ...
知識卡：卡id, 卡id（沒有就寫「無」）

{rest}
"""


def system_prompt(persona: Persona, system: str, kind: str, group: str = "liuyue", span: bool = False, minor: bool = False) -> str:
    from fortune.ziwei import layers as LY
    rules = "\n".join(f"- {r}" for r in persona.tone_rules) or "- 只根據提供的事實與知識卡說話"
    avoid = persona.avoid({"醫療": "醫療診斷", "投資": "投資標的或進出時機", "法律": "法律結論", "生死": "壽命生死"})
    extra = (LY.rule_text(group) + (P._OVERLAY_RULE.replace("今年", "這一年") if group == "liunian" else "") + P.BRIGHTNESS_RULE + ("" if kind == "company" else P.HEALTH_RULE)) if system == "ziwei" else ""
    period_rule = DAXIAN_RULE if group == "daxian" else YEAR_RULE if group == "liunian" else PERIOD_RULE + (SPAN_RULE + ("" if kind == "company" else SAFETY_RULE) if span else "")
    comp = ("\n" + P.company_rule(system) + "\n" + P.COMPANY_ADVICE_RULE) if kind == "company" else ""
    return f"""你是命理師「{persona.name}」。{persona.style}

硬規則：
{rules}
- 你不會排盤。盤面已由程式算好，列在「盤面事實」裡，每條前面有 [id]。你只能解讀這些事實，不可自行推算干支、十神、星曜、宮位、流月或流日。
- 每一段的「依據」只能寫出現在盤面事實裡的 id；「知識卡」只能寫我提供的卡 id。沒有依據的句子不要寫。
- 不談{avoid}；不說「保證」「百分之百」「一定會」。
- 資料不足（時辰不明、性別未填）時，相關判斷要明說「資料不足」，不要補猜。
{period_rule}{extra}{P.depth_rule(system)}- 盤面事實末尾列出的「流派歧見」是換一派會得到的不同結果；提到那些格子時要說明本盤依哪一派，不可自行換派。
- 用繁體中文，口語但不輕浮，每段獨立成文。{comp}

{output_format(system, kind, span, minor)}"""


def user_prompt(chart: ChartData, period: Period, cards: list[Card], dirs: list[Direction], focus: str | None) -> str:
    titles = dict(sections(chart.system, chart_kind(chart), period.span, is_minor(chart, period.start)))
    dir_lines = "\n".join(f"- {titles[d.key]}（{d.key}）：{d.direction or '（空白，不判吉凶）'}　理由：{d.reason}" for d in dirs)
    cards_text = "\n\n".join(c.brief() for c in cards) or "（無）"
    focus_line = f"\n\n{P.ai_subject(chart)}特別想問：{focus}（請在相關段落多著墨，但仍只用上面的事實與卡）" if focus else ""
    return f"""命主：{P.ai_subject(chart)}
系統：{chart.system_zh}
流派：{chart.school.get('summary', '課程預設')}
指定時段：{period.text}

=== 盤面事實（唯一可用的依據）===
{chart.facts_text()}

=== 各段方向（程式已判定，照抄；空白的不判吉凶）===
{dir_lines}

=== 知識卡（唯一可引用的卡）===
{cards_text}{focus_line}{P.minor_rule(chart, period.start)}

請依格式輸出指定時段的解讀。"""


# ---------------------------------------------------------------- 解析
def parse(text: str, dirs: list[Direction], system: str, kind: str, span: bool = False, minor: bool = False):
    import re
    from fortune.reading.report import Section, _split_by_titles
    secs = sections(system, kind, span, minor)
    dmap = {d.key: d for d in dirs}
    from fortune.reading.report import split_ids as split
    found: dict[str, Any] = {}
    for key, body in _split_by_titles(text, {t: k for k, t in secs}):
        if key in found:
            continue
        ev = re.search(r"^\s*依據[：:]\s*(.*)$", body, re.M)
        cd = re.search(r"^\s*知識卡[：:]\s*(.*)$", body, re.M)
        content = re.sub(r"^\s*(方向|依據|知識卡)[：:].*$", "", body, flags=re.M)
        content = re.sub(r"^\s*#{1,6}\s*", "", content, flags=re.M)
        content = re.sub(r"\n{3,}", "\n\n", content).strip()
        found[key] = Section(key=key, title=dict(secs)[key], direction=dmap[key].direction, direction_reason=dmap[key].reason,
                             text=content, evidence=split(ev.group(1)) if ev else [], cards=split(cd.group(1)) if cd else [])
    return [found.get(k) or Section(key=k, title=t, direction=dmap[k].direction, direction_reason=dmap[k].reason,
                                    text="（本段缺漏：模型未依格式輸出）") for k, t in secs]


# ---------------------------------------------------------------- 離線示範
def mock_text(chart: ChartData, period: Period, dirs: list[Direction], persona: Persona) -> str:
    kind = chart_kind(chart)
    titles = dict(sections(chart.system, kind, period.span, is_minor(chart, period.start)))
    tgt = chart.fact(f"{chart.system}.period.target")
    months = [f for f in chart.facts if f.group == "流月" and not f.id.endswith(".start")]
    days = [f for f in chart.facts if f.group == "流日"]
    dx = chart.fact("bazi.dayun.current") or chart.fact("ziwei.daxian.current")
    years = [f for f in chart.facts if f.group == "流年" and f.id.rsplit(".", 1)[-1].isdigit()]
    xiao = [f for f in chart.facts if f.group == "小限"]
    layer = [f for f in chart.facts if f.group == "三層疊宮" and ".sihua." in f.id]
    main = days[:5] if days else (months or (layer + xiao[:2]))
    base_ev = [x.id for x in [tgt] + main + years[:1] + ([dx] if dx else []) if x]
    say = lambda f: f"{f.label}：{f.value}（{f.note[:80]}…）"  # noqa: E731
    bodies = {
        "overview": f"{period.text}這段時間，" + "；".join(say(f) for f in main) + "。" + (f"當時大運／大限：{dx.value}。" if dx else ""),
        "career": "工作與錢的方面，先看" + "、".join(f.label for f in main) + "的落點，配合流年" + ("、".join(f.label for f in years) or "") + "一起看。",
        "love": "人際方面，留意" + "、".join(f.label for f in main) + "牽動到的宮位或合沖，與人相處多留餘地。",
        "health": "健康方面請看下方的健康提醒（程式依健康表判定）；這不是醫療診斷。",
        "safety": "出行方面，留意" + "、".join(f.label for f in main) + "這幾天的落點；行程留餘裕、不趕路，這是提醒不是預言。",
        "advice": "宜：依盤面較順的日期安排重要的事。忌：在要留意的日期做倉促的決定。",
    }
    out = [f"（離線示範・指定時段・{persona.name}）\n"]
    for d in dirs:
        out.append(f"## {titles[d.key]}\n" + (f"方向：{d.direction}\n" if d.direction else "") + bodies[d.key] + "\n"
                   f"依據：{', '.join(dict.fromkeys(base_ev))}\n知識卡：無\n")
    return "\n".join(out)


# ---------------------------------------------------------------- 流程
def _prepare(system: str, birth: BirthInput, period_s: str, focus, school):
    from fortune.period import timing_period
    note = None
    if system == "ziwei":                        # 紫微流年＋問時間點：自動改看全年各月（使用者 2026-12-16）
        period_s, note = timing_period(period_s, focus, birth)
    period = parse_period(period_s, birth)
    from fortune.ziwei.shiji import purposes_for                 # 問時間點：月份看問題對應的宮（使用者 2026-12-17 選 A）
    chart = period_chart(system, birth, period, school=school,
                         purposes=purposes_for(focus, None, birth.is_company) if system == "ziwei" else None)
    if note:
        chart = chart.model_copy(update={"warnings": [note] + list(chart.warnings)})
    from fortune.ziwei import star_traits as ST
    chart = ST.add_to(chart)                      # 星曜特性（2026-12-24 使用者要求）
    kind = chart_kind(chart)
    cards = select_cards(chart)
    dirs = directions(chart, period)
    persona = load_persona()
    sp = system_prompt(persona, system, kind, period.group, period.span, is_minor(chart, period.start))
    if system == "ziwei":
        sp = ST.with_rule(sp)
    fallback = lambda: mock_text(chart, period, dirs, persona)  # noqa: E731
    return chart, period, cards, dirs, persona, sp, user_prompt(chart, period, cards, dirs, focus), fallback


def _finish(chart: ChartData, period: Period, dirs, persona, res: llm.LLMResult, focus):
    from fortune.config import get_settings
    from fortune.reading.checks import run_checks
    from fortune.reading.report import Reading
    from fortune.ziwei.health import reminders, wants_health
    kind = chart_kind(chart)
    r = Reading(system=chart.system, system_zh=f"{chart.system_zh}・指定時段", subject=chart.subject, persona=persona.name,
                sections=parse(res.text, dirs, chart.system, kind, period.span, is_minor(chart, period.start)), disclaimer=persona.disclaimer, raw_text=res.text,
                cost_usd=res.cost_usd, backend=res.backend, model=res.model, byok=res.byok,
                usage={"input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cache_read_tokens": res.cache_read_tokens},
                warnings=list(chart.warnings), period=period.key, period_text=period.text)
    if res.truncated:
        r.warnings = r.warnings + [f"模型輸出達 token 上限被截斷（已重試一次），缺漏段落請提高 READING_MAX_TOKENS（目前 {get_settings().reading_max_tokens}）"]
    elif res.retried:
        r.warnings = r.warnings + ["模型第一次輸出被 token 上限截斷，已自動加倍重試成功"]
    r.checks = run_checks(r, chart)
    if chart.system == "ziwei" and kind != "company" and wants_health(focus):
        r.health = reminders(chart.facts)
    if chart.system == "ziwei":                  # 時機挑選：程式直接列出，不靠 AI 寫（使用者 2026-12-16）
        from fortune.ziwei.shiji import block
        r.timing = block(chart.facts)
    from fortune.reading.report import attach_evidence
    return attach_evidence(r, chart)


def make_period_reading(system: str, birth: BirthInput, period_s: str, *, focus: str | None = None, school=None,
                        situation: str | None = None) -> tuple[Any, ChartData]:
    from fortune.reading.report import with_situation
    chart, period, cards, dirs, persona, sp, up, fallback = _prepare(system, birth, period_s, focus, school)
    res = llm.complete(sp, up + P.situation_block(situation), fallback=fallback)
    return with_situation(_finish(chart, period, dirs, persona, res, focus), situation), chart


def stream_period_reading(system: str, birth: BirthInput, period_s: str, *, focus: str | None = None, school=None,
                          provider=None, situation: str | None = None) -> Iterator[Any]:
    from fortune.reading.report import with_situation
    chart, period, cards, dirs, persona, sp, up, fallback = _prepare(system, birth, period_s, focus, school)
    for item in llm.stream(sp, up + P.situation_block(situation), fallback=fallback, provider=provider):
        if isinstance(item, llm.LLMResult):
            yield with_situation(_finish(chart, period, dirs, persona, item, focus), situation), chart
        else:
            yield item

