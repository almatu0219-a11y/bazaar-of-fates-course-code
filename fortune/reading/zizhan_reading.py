"""紫占解讀（使用者 2026-12-17 同意的計畫）：問事當下排占盤，程式判吉凶，AI 照判定寫四段。

1. 事項：問題模式的事項對照表（關鍵字比對）；使用者可手動選；看不出來就看命宮（整體）。上方資料是公司盤時用公司事項。
2. 占盤只看一層（fortune/ziwei/zizhan.py），只送和這件事有關的宮位（主宮、一起看的宮、主宮三方四正）。
3. 主看宮位的壓力、推力沿用問題模式計分（divination=True），強弱用紫占自己的分界，吉凶照使用者審定的表。
4. 五段：這件事的現況（帶吉凶）、助力與阻力、可能的發展（只能從宮位×四化事件表挑）、應期（程式排的月份，fortune/ziwei/yingqi.py）、建議。一次 AI 呼叫。
"""
from __future__ import annotations

import re
from typing import Any, Iterator

from fortune.birth import BirthInput
from fortune.chart import ChartData, Fact, cast
from fortune.knowledge.store import select_cards
from fortune.reading import llm
from fortune.reading import prompt as P
from fortune.reading.persona import Persona, load_persona
from fortune.reading.question_reading import Matter, classify, matters, palace_set, slim
from fortune.ziwei import yingqi as YQ, zizhan as ZZ

GENERAL = Matter("general", "整體", "命宮", (), ())
SECTIONS = [("now", "這件事的現況"), ("force", "助力與阻力"), ("outlook", "可能的發展"), ("timing", "應期"), ("advice", "建議")]
LENGTH = {"now": "120–200", "force": "200–350", "outlook": "200–350", "timing": "120–250", "advice": "120–250"}
JOB = {
    "now": "先用一句話照程式的判定回答（吉、凶、吉凶參半或平，用白話說，例如「這件事助力大於阻力，可以進行」），"
           "再說問事的人現在的狀態與這件事目前的樣子；依據一定要列 zizhan.吉凶",
    "force": "助力和阻力分開說：阻力只寫「程式判斷的主因」那條事實列的主因，推力也照那條事實；講清楚是哪個人事或領域在幫忙或卡住，"
             "兩邊都要讓問事的人知道，不互相抵銷；依據一定要列 zizhan.主因",
    "outlook": "最多三件最可能的發展，每件一行開頭寫「1.」「2.」，從「可能的樣子」挑情境寫，可以依盤上的星改寫得更貼切，"
               "但不可換成那裡沒有的事件類型；這一段不寫月份（月份在應期段）",
    "timing": "照「應期」那條事實（zizhan.應期）寫大概哪個時候會發生或有結果：只能寫它列出的月份或日子，不可自己推別的時間；"
              "每個時間附一句那時可能的樣子（從那條事實裡挑）；它寫「沒有特別集中」就照實說，並說明整段時間影響差不多；依據一定要列 zizhan.應期",
    "advice": "兩到三條做得到的建議：做什麼、什麼時候、怎麼做（時間只用應期段的月份）；判定是凶或吉凶參半時，先說怎麼避開卡點",
}


def matter_of(focus: str | None, owner: str | None, pick: str | None) -> Matter:
    kind = "company" if owner == "company" else "person"
    if pick:
        m = classify(None, kind, pick) or next((x for k in ("person", "company") for x in matters(k) if x.key == pick), None)
        if m:
            return m
    return classify(focus, kind) or GENERAL


def output_format() -> str:
    body = "\n\n".join(f"## {t}\n（內文 {LENGTH[k]} 字：{JOB[k]}）\n依據：事實id, 事實id, ...\n知識卡：卡id, 卡id（沒有就寫「無」）" for k, t in SECTIONS)
    return f"輸出格式（嚴格遵守，{len(SECTIONS)} 段都要有，段名照下面一字不改，順序固定，不加其他標題）：\n\n{body}\n"


ZIZHAN_RULE = (
    "- 這是「紫占」：用問事當下的時間排出的占盤來看一件事，不是問事人的本命盤。命宮代表問事的人，所問的事看程式判斷的主看宮位；"
    "不談性格、一生運勢，也不談大限、流年（占盤沒有這些）；時間只照程式排的應期（zizhan.應期）。\n"
    "- 吉凶由程式判定（zizhan.吉凶），照寫，不可改成別的、也不可自己另下判斷；用白話說，例如「助力大於阻力」「阻力明顯，先緩一緩」。\n"
    "- 主因、推力與強弱由程式算好（zizhan.主因）：只寫它列的主因與推力，不可換成別的；強的可以說「很明顯」，中的說「容易」，弱的說「有機會」。\n"
    "- 「可能的發展」只能從「可能的樣子」挑情境，可依盤上的星改寫，但不可換成那裡沒有的事件類型。\n"
    "- 應期由程式依之後各月（日）的四化打到主看宮位的輕重排出：只寫它列的時間，強弱照寫，不可說保證哪一天一定發生。\n")


def system_prompt(persona: Persona, m: Matter, company: bool) -> str:
    rules = "\n".join(f"- {r}" for r in persona.tone_rules) or "- 只根據提供的事實與知識卡說話"
    avoid = persona.avoid({"醫療": "醫療診斷", "投資": "投資標的或進出時機", "法律": "法律結論", "生死": "壽命生死"})
    comp = (P.company_rule("ziwei") + "\n") if company else ""
    from fortune.ziwei import star_traits as ST
    return f"""你是命理師「{persona.name}」。{persona.style}

硬規則：
{rules}
- 你不會排盤。占盤已由程式算好，列在「盤面事實」裡，每條前面有 [id]。你只能解讀這些事實，不可自行推算干支、星曜、宮位或四化。
- 每一段的「依據」只能寫出現在盤面事實裡的 id；「知識卡」只能寫我提供的卡 id。沒有依據的句子不要寫。
- 不談{avoid}；不說「保證」「百分之百」「一定會」。
{ZIZHAN_RULE}{ST.RULE.replace("（ziwei.question.星曜特性）", "（ziwei.star_traits）")}{comp}{P.BRIGHTNESS_RULE}{P.PLAIN_RULE}- 用繁體中文，口語但不輕浮。

{output_format()}"""


def user_prompt(chart: ChartData, cards, focus: str, m: Matter) -> str:
    cards_text = "\n\n".join(c.brief() for c in cards) or "（無）"
    related = "、".join(m.related) or "無"
    return f"""問事：{chart.subject}
系統：紫占（問事當下排的紫微占盤）
流派：{chart.school.get('summary', '課程預設')}

=== 問的事 ===
{focus}

=== 程式判斷 ===
事項：{m.name}；主看宮位：{m.main}；一起看：{related}（另含主看宮位的三方四正）

=== 盤面事實（唯一可用的依據，已只留和這件事有關的部分）===
{chart.facts_text()}

=== 知識卡（唯一可引用的卡）===
{cards_text}

請依格式回答這件事。"""


def judge_facts(birth: BirthInput, m: Matter, company: bool, school) -> tuple[list[Fact], dict]:
    """主看宮位的壓力、推力（紫占分界）與吉凶。"""
    from fortune.ziwei import cause as CZ, engine as Z, events as EV
    c = Z.cast(birth.model_copy(update={"kind": "person"}).with_geo(), school=school)
    r = CZ.score(c, None, None, m.main, school.ziwei.sihua_variant, divination=True, levels=ZZ.LEVELS)
    lv = r["level"]
    verdict = ZZ.judge(lv["壓力"], lv["推力"])
    seen: set[str] = set()

    from fortune.ziwei import star_traits as ST

    def look(i):
        e = EV.lookup(i.hua, i.ev, m.main, m.key, company) if i.ev and i.hua else None
        st = ST.tag(i.text)                              # 星曜特性（2026-12-24）
        if not e or e in seen:
            return ("；可能的樣子同上" if e else "") + st
        seen.add(e)
        return f"；可能的樣子：{e}" + st
    main = "；".join(f"{i.text}（從哪裡來：{i.source}{look(i)}）" for i in r["causes"]) or "沒有明顯的阻力來源"
    push = "；".join(f"{i.text}（從哪裡來：{i.source}{look(i)}）" for i in r["push"]) or "沒有明顯的助力"
    others = [i for i in r["items"] if i not in r["causes"] and i not in r["push"]][:6]
    # 沒有主因、推力可以對照時，給主看宮位化忌入、沖與化祿入的情境，讓「可能的發展」有東西挑
    extra = [(h, x, EV.lookup(h, x, m.main, m.key, company)) for h, x in (("化忌", "入"), ("化忌", "沖"), ("化祿", "入"))]
    extra = [f"{h}{'入' if x == '入' else '沖'}{m.main}時：{e}" for h, x, e in extra if e and e not in seen]
    cause = Fact(id=ZZ.CAUSE_ID, group="紫占判定", label=f"程式判斷的主因（{m.name}，看占盤{m.main}）",
                 value=f"阻力：{main}；壓力{lv['壓力']}（{r['total']['壓力']:g} 分）。助力：{push}；推力{lv['推力']}（{r['total']['推力']:g} 分）",
                 note=("其他因素（分數由高到低）：" + "；".join(f"{i.side}・{i.text}" for i in others) if others else "沒有其他因素")
                      + ("；其他可能的樣子（主看宮位）：" + "｜".join(extra) if extra else ""),
                 how=CZ.HOW.split("強弱照總分")[0] + "（紫占只有占盤一層，權重都是 1）。" + ZZ.HOW_LEVEL)
    jf = Fact(id=ZZ.JUDGE_ID, group="紫占判定", label=f"程式判定的吉凶（{m.name}）", value=f"{verdict}：{ZZ.PLAIN[verdict]}",
              note=f"壓力{lv['壓力']}、推力{lv['推力']}", how=ZZ.HOW_JUDGE)
    info = {"cause": [{"text": i.text, "source": i.source} for i in r["causes"]],
            "push": [{"text": i.text, "source": i.source} for i in r["push"]],
            "level": lv, "score": r["total"], "judge": verdict}
    return [cause, jf], info


def parse(text: str, verdict: str, reason: str):
    from fortune.reading.report import Section, _split_by_titles, split_ids
    found: dict[str, Any] = {}
    for key, body in _split_by_titles(text, {t: k for k, t in SECTIONS}):
        if key in found:
            continue
        ev = re.search(r"^\s*依據[：:]\s*(.*)$", body, re.M)
        cd = re.search(r"^\s*知識卡[：:]\s*(.*)$", body, re.M)
        content = re.sub(r"^\s*(方向|依據|知識卡)[：:].*$", "", body, flags=re.M)
        content = re.sub(r"^\s*#{1,6}\s*", "", content, flags=re.M)
        content = re.sub(r"\n{3,}", "\n\n", content).strip()
        found[key] = Section(key=key, title=dict(SECTIONS)[key], direction="", direction_reason="", text=content,
                             evidence=split_ids(ev.group(1)) if ev else [], cards=split_ids(cd.group(1)) if cd else [])
    out = [found.get(k) or Section(key=k, title=t, direction="", direction_reason="", text="（本段缺漏：模型未依格式輸出）")
           for k, t in SECTIONS]
    out[0].direction, out[0].direction_reason = verdict, reason        # 吉凶掛在第一段（問事紀錄的標籤也看第一段）
    return out


def mock_text(chart: ChartData, m: Matter, persona: Persona) -> str:
    have = {f.id: f for f in chart.facts}
    pick = lambda *ids: [i for i in ids if i in have] or [chart.facts[0].id]  # noqa: E731
    jv = have[ZZ.JUDGE_ID].value if ZZ.JUDGE_ID in have else "照程式判定。"
    parts = {
        "now": (f"（離線示範・{persona.name}）{m.name}這件事看占盤的{m.main}：{jv}", pick(ZZ.JUDGE_ID, f"ziwei.palace.{m.main}")),
        "force": (have[ZZ.CAUSE_ID].value if ZZ.CAUSE_ID in have else "照主因整理。", pick(ZZ.CAUSE_ID)),
        "outlook": ("照「可能的樣子」挑情境。", pick(ZZ.CAUSE_ID, f"ziwei.sanfang.{m.main}")),
        "timing": ((have[YQ.ID].value.split("｜")[0] if YQ.ID in have else "照應期整理。"), pick(YQ.ID)),
        "advice": ("先把最卡的地方處理好，再往下走。", pick(ZZ.JUDGE_ID)),
    }
    return "\n".join(f"## {t}\n{parts[k][0]}\n依據：{', '.join(parts[k][1])}\n知識卡：無\n" for k, t in SECTIONS)


def _yingqi(birth: BirthInput, focus: str, m: Matter, verdict: str, company: bool, school):
    """應期（使用者 2026-12-17 選 A）：算不出來時不讓整篇失敗。"""
    from datetime import timedelta, timezone
    from fortune.ziwei import engine as Z
    try:
        b = birth.model_copy(update={"kind": "person"}).with_geo()
        c = Z.cast(b, school=school)
        return YQ.facts(c, focus, birth.birth_date, m.main, m.key, verdict, company, school.ziwei,
                        birth.tz or timezone(timedelta(hours=8)), Fact)
    except Exception:                                    # noqa: BLE001
        return [], None


def _prepare(birth: BirthInput, focus: str, school, owner: str | None, pick: str | None):
    from fortune.school import resolve as _resolve_school
    school = school or _resolve_school()
    m = matter_of(focus, owner, pick)
    company = owner == "company" and m.key in {x.key for x in matters("company")}
    chart = cast("zizhan", birth, school=school)
    chart = slim(chart, m)
    jfacts, info = judge_facts(birth, m, company, school)
    yfacts, yinfo = _yingqi(birth, focus, m, info["judge"], company, school)
    info["yingqi"] = yinfo
    chart = chart.model_copy(update={"facts": chart.facts + jfacts + yfacts})
    from fortune.ziwei import star_traits as ST
    chart = ST.add_to(chart)                      # 星曜特性（2026-12-24）：占盤上所有四化的樣子
    S = palace_set(m)
    zw = ZZ.as_ziwei(chart)
    cards = [c for c in select_cards(zw, limit=10) if not c.id.startswith(("gong.", "qiye.gong.")) or any(p in (c.name + " ".join(c.keywords)) for p in S)]
    persona = load_persona()
    sp = system_prompt(persona, m, company)
    up = user_prompt(chart, cards, focus, m)
    return chart, m, info, persona, sp, up


def _finish(chart: ChartData, m: Matter, info: dict, persona: Persona, res: llm.LLMResult):
    from fortune.reading.checks import run_checks
    from fortune.reading.report import Reading, attach_evidence
    verdict = info["judge"]
    reason = f"壓力{info['level']['壓力']}、推力{info['level']['推力']}（{ZZ.HOW_JUDGE}）"
    r = Reading(system="zizhan", system_zh=f"紫占・{m.name}", subject=chart.subject, persona=persona.name,
                sections=parse(res.text, verdict, reason), disclaimer=persona.disclaimer, raw_text=res.text,
                cost_usd=res.cost_usd, backend=res.backend, model=res.model, byok=res.byok,
                usage={"input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cache_read_tokens": res.cache_read_tokens},
                warnings=list(chart.warnings), period_text=f"{m.name}（占盤{m.main}）")
    r.question = {"matter": m.key, "name": m.name, "main": m.main, "related": list(m.related), "when": "問事當下", **info}
    if res.truncated:
        r.warnings = r.warnings + ["模型輸出達 token 上限被截斷（已重試一次）"]
    r.checks = run_checks(r, ZZ.as_ziwei(chart))
    if m is GENERAL:
        r.warnings = ["看不出這個問題問的是哪件事，先看命宮（整體）；可以在「問題類型」選一個事項再問一次。"] + r.warnings
    force = r.sections[1]
    if ZZ.CAUSE_ID not in force.evidence and "本段缺漏" not in force.text:
        r.warnings = r.warnings + ["助力與阻力段沒有引用程式判斷的主因（zizhan.主因），內容可能是 AI 自己挑的，請以程式判斷為準"]
    timing = r.sections[3]
    if info.get("yingqi") and YQ.ID not in timing.evidence and "本段缺漏" not in timing.text:
        r.warnings = r.warnings + ["應期段沒有引用程式排的應期（zizhan.應期），月份可能是 AI 自己推的，請以上方的應期為準"]
    r.timing = [{"id": f.id, "label": f.label, "value": f.value, "note": f.note} for f in chart.facts if f.group == "紫占應期"]
    return attach_evidence(r, chart)


def make(birth: BirthInput, focus: str, *, school=None, situation: str | None = None, owner: str | None = None,
         matter: str | None = None):
    from fortune.reading.report import with_situation
    chart, m, info, persona, sp, up = _prepare(birth, focus, school, owner, matter)
    res = llm.complete(sp, up + P.situation_block(situation), fallback=lambda: mock_text(chart, m, persona))
    return with_situation(_finish(chart, m, info, persona, res), situation), chart


def stream(birth: BirthInput, focus: str, *, school=None, provider=None, situation: str | None = None,
           owner: str | None = None, matter: str | None = None) -> Iterator[Any]:
    from fortune.reading.report import with_situation
    chart, m, info, persona, sp, up = _prepare(birth, focus, school, owner, matter)
    for item in llm.stream(sp, up + P.situation_block(situation), fallback=lambda: mock_text(chart, m, persona), provider=provider):
        if isinstance(item, llm.LLMResult):
            yield with_situation(_finish(chart, m, info, persona, item), situation), chart
        else:
            yield item
