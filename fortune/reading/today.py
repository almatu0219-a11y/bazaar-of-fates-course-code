"""今日卡片（使用者 2027-01-01 同意的計畫）：照目前排盤的那個人，程式算一天的重點，不呼叫 AI、不花錢。

1. 今天順不順：八字流日綜合判定（較順／平／要留意，fortune/chart.py bazi_liuri_facts 的同一套）。
2. 今天的焦點：紫微流日命宮落在本命哪一宮，翻成生活領域。
3. 順的事：流日化祿、化權、化科落在流日哪一宮（流日組只疊流年、流月、流日三層，宮名用流日那一層），附星曜特性。
4. 要留意的一件事：流日化忌落在流日哪一宮，附星曜特性。
5. 穿搭顏色：八字用神的五行。
不做「幾點做什麼」（要流時，使用者決定暫緩）。另有選用的 AI 白話按鈕（ai_text），用自己的金鑰。
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from fortune.birth import BirthInput

# 宮位 → 生活領域（使用者 2027-01-01 審定）
AREA = {
    "命宮": "自己的狀態、想法", "兄弟宮": "兄弟姐妹、好朋友、工作搭檔", "夫妻宮": "另一半、感情", "子女宮": "孩子、學生、作品、合作",
    "財帛宮": "錢、收入、花費", "疾厄宮": "身體、體力", "遷移宮": "出門、外地、對外表現", "交友宮": "同事、朋友、客戶",
    "官祿宮": "工作、學業", "田宅宮": "家裡、房子、存款", "福德宮": "心情、興趣、休閒", "父母宮": "父母、長輩、主管、文書",
}
# 公司盤的生活領域
AREA_COMPANY = {
    "命宮": "公司整體、負責人的判斷", "兄弟宮": "合夥人、同業", "夫妻宮": "合作夥伴、客戶關係", "子女宮": "投資、分支、產品",
    "財帛宮": "現金、營收、支出", "疾厄宮": "營運體質、員工負荷", "遷移宮": "對外拓展、市場", "交友宮": "員工、客戶",
    "官祿宮": "業務、營運", "田宅宮": "廠房、資產、準備金", "福德宮": "經營心態、企業文化", "父母宮": "主管機關、銀行、文書",
}
# 用神五行 → 顏色（使用者 2027-01-01 審定）
COLOR = {"木": "綠、青", "火": "紅、紫", "土": "黃、咖啡", "金": "白、金、銀", "水": "黑、藍"}
GRADE_RE = re.compile(r"綜合判定：(較順|平|要留意)（([^：]*)：(.*)）$")


def _bazi_part(birth: BirthInput, day: date, school) -> dict[str, Any]:
    from fortune.bazi import engine as E
    from fortune.chart import bazi_liuri_facts
    f = bazi_liuri_facts(birth, day, school)[0]
    m = GRADE_RE.search(f.note or "")
    c = E.cast(birth, school=school)
    ys = str(c.strength.get("yongshen") or "")
    elems = [e for e in "木火土金水" if e in ys]
    return {"gz": f.value.split("・")[0], "grade": m.group(1) if m else None, "score": m.group(2) if m else None,
            "why": m.group(3).split("、") if m else [], "yongshen": ys,
            "color": [{"element": e, "colors": COLOR[e]} for e in elems]}


def _ziwei_part(birth: BirthInput, day: date, school) -> dict[str, Any]:
    from lunardate import LunarDate

    from fortune.bazi import engine as E
    from fortune.chart import _ziwei_doujun, ziwei_month_of
    from fortune.ziwei import engine as Z, star_traits as ST
    rules = school.ziwei
    c = Z.cast(birth, school=school)
    ly, n = ziwei_month_of(day, rules.leap_month)
    lday = LunarDate.from_solar_date(day.year, day.month, day.day).day
    mb = (_ziwei_doujun(c, ly, rules) + n - 1) % 12          # 流月命宮
    db = (mb + lday - 1) % 12                                  # 流日命宮（同 ziwei_liuri_facts）
    stem = E.day_pillar_of(datetime.combine(day, datetime.min.time())).stem
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    area = AREA_COMPANY if birth.is_company else AREA
    focus = natal_at[db]
    out: dict[str, Any] = {"stem": stem, "focus": {"palace": focus.name, "branch": focus.branch, "area": area[focus.name],
                                                   "stars": focus.major or []},
                           "good": [], "bad": None}
    for s, h in zip(Z.sihua_for(stem, rules.sihua_variant), Z.HUA_NAMES):
        if s not in star_b:
            continue
        pname = Z.PALACE_NAMES[(db - star_b[s]) % 12]          # 流日那一層的宮名
        item = {"hua": h, "star": s, "palace": pname, "area": area[pname], "trait": ST.phrase(s, h)}
        if h == "化忌":
            out["bad"] = item
        else:
            out["good"].append(item)
    return out


def card(birth: BirthInput, day: date, school=None) -> dict[str, Any]:
    """一天的今日卡片資料；紫微排不出來（沒時辰）時 ziwei 是 None、ziwei_error 說明原因。"""
    from fortune.chart import lunar_text
    from fortune.ziwei.engine import NeedsBirthTime
    from fortune.school import resolve as _resolve_school
    school = school or _resolve_school()
    out: dict[str, Any] = {"date": day.isoformat(), "lunar": lunar_text(day), "company": birth.is_company,
                           "bazi": _bazi_part(birth, day, school), "ziwei": None, "ziwei_error": None}
    if not birth.birth_time:
        out["ziwei_error"] = "紫微需要出生時辰"
        return out
    try:
        out["ziwei"] = _ziwei_part(birth, day, school)
    except NeedsBirthTime:
        out["ziwei_error"] = "紫微需要出生時辰"
    return out


def lines(d: dict[str, Any]) -> list[str]:
    """卡片資料 → 幾行白話重點（畫面與 AI 都用這幾行）。"""
    out = []
    bz = d.get("bazi") or {}
    if bz.get("grade"):
        out.append(f"今天整體：{bz['grade']}（{'、'.join(bz.get('why') or [])}）")
    zw = d.get("ziwei")
    if zw:
        f = zw["focus"]
        out.append(f"今天的焦點：{f['area']}")
        for g in zw["good"]:
            out.append(f"比較順：{g['area']}" + (f"（{g['trait']}）" if g.get("trait") else f"（{g['star']}{g['hua']}）"))
        if zw.get("bad"):
            b = zw["bad"]
            out.append(f"要留意：{b['area']}" + (f"（{b['trait']}）" if b.get("trait") else f"（{b['star']}化忌）"))
    if bz.get("color"):
        out.append("穿搭顏色：" + "；".join(f"{c['element']}（{c['colors']}）" for c in bz["color"]))
    return out


AI_SYSTEM = """你是命理師「{name}」。{style}
硬規則：
- 下面是程式依命盤算好的今天重點，你只能把它們改寫成一段白話，不可加入清單裡沒有的判斷、事件、時辰或數字，也不可改變「較順／平／要留意」的判定。
- 內文不寫命理術語（星曜、宮位、四化、十神、干支、流日這類字眼都不寫），用生活的例子說。
- 缺點直接說清楚是哪方面、什麼情況會出現，不委婉、不包裝成優點；但不用「必定」「一定」「保證」。
- 不談醫療診斷、投資標的、法律結論、壽命生死。
- 用繁體中文與台灣日常用語，用「你」對話；寫成一段 150–250 字，先說今天整體，再說順的事、要留意的一件事，最後一句說穿搭顏色。不要標題、不要條列。"""


def ai_text(d: dict[str, Any], day_word: str) -> Any:
    """選用的 AI 白話（一次呼叫）；回傳 llm.LLMResult。"""
    from fortune.reading import llm
    from fortune.reading.persona import load_persona
    p = load_persona()
    pts = lines(d)
    system = AI_SYSTEM.format(name=p.name, style=p.style.strip())
    user = f"日期：{d['date']}（{day_word}）\n今天的重點（程式算好的）：\n" + "\n".join(f"- {x}" for x in pts)
    return llm.complete(system, user, fallback=lambda: "；".join(pts) + "。", max_tokens=900)
