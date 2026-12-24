"""對話（7-1、7-2）— 命盤只算一次，追問時讓 AI 自己判斷要重算流年、查知識卡，還是直接回答。

- Session 存命盤與對話紀錄（記憶體＋可選的 data/sessions/*.json，依 SESSION_TTL_HOURS 過期）
- 越界問題先由人設的 refusals 擋下（不會送到模型）
- 離線模式用關鍵字決定動作；接 Anthropic 時由模型以 tool use 決定
"""

from __future__ import annotations

import json
import re
import time
import uuid
from datetime import date
from typing import Any

from fortune.birth import BirthInput
from fortune.chart import ChartData, cast
from fortune.config import get_settings
from fortune.knowledge.store import get_card, load_cards, select_cards
from fortune.reading import llm
from fortune.reading.persona import load_persona
from fortune.ziwei.engine import NeedsBirthTime

_SESSIONS: dict[str, dict[str, Any]] = {}

TOOLS = [
    {"name": "recast_year", "description": "重算某一年的流年（八字流年干支與十神、那一年的十二個流月；紫微流年命宮、四化、流年十二宮疊大限與本命——紫微只疊本命、大限、流年三層，不含月份）。使用者問到特定年份、明年、後年時用；若問的是那一年「哪個月、何時、撥款、開工」這類時間點，改呼叫 recast_date 查那一年整年（例：2027-01-01~2027-12-31）。",
     "input_schema": {"type": "object", "properties": {"year": {"type": "integer", "description": "公曆年"}}, "required": ["year"], "additionalProperties": False},
     "strict": True},
    {"name": "recast_date", "description": "重算國曆某個月或某一天（八字：那段時間的流月、流日日柱與合沖；紫微只疊三層：問某月疊大限、流年、流月，問某天疊流年、流月、流日（流日照文墨天機取法））。使用者問到某月、某天、下週幾、這個月，或一段期間（出國、搬家、計畫，例如 3/10 到 3/24）時用；日期一律換成國曆再呼叫。紫微會附「時機挑選」：逐月（或一個月以內逐日）列出對文書／撥款、開工、營運有利與要避開的時間；要挑哪一天時，先查整年挑月份，再查那個月挑日子。",
     "input_schema": {"type": "object", "properties": {"date": {"type": "string", "description": "國曆，整個月寫 2027-03，某一天寫 2027-03-15，一段期間寫 2027-03-10~2027-03-24（最長 12 個月）"}}, "required": ["date"], "additionalProperties": False},
     "strict": True},
    {"name": "recast_daxian", "description": "紫微：重算某一年所在的大限（十年），只疊本命、大限、小限三層：大限十二宮疊本命、大限四化與生年四化，以及這十年每一年的小限。使用者問到大限、這十年、某個十年運時用（八字的大運不用這個工具）。",
     "input_schema": {"type": "object", "properties": {"year": {"type": "integer", "description": "那個大限裡的任一個公曆年"}}, "required": ["year"], "additionalProperties": False},
     "strict": True},
    {"name": "lookup_card", "description": "查一張知識卡的完整內容（十神、宮位、主星、四化）。使用者問某個名詞是什麼意思時用。",
     "input_schema": {"type": "object", "properties": {"card_id": {"type": "string", "description": "知識卡 id，例如 shishen.zhengguan、star.ziwei"}}, "required": ["card_id"], "additionalProperties": False},
     "strict": True},
]


# ---------------------------------------------------------------- session
def _persist(sid: str) -> None:
    s = get_settings()
    if s.session_ttl_hours <= 0:
        return
    d = s.data_dir / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{sid}.json").write_text(json.dumps(_SESSIONS[sid], ensure_ascii=False, default=str), encoding="utf-8")


def _load(sid: str) -> dict[str, Any] | None:
    if sid in _SESSIONS:
        return _SESSIONS[sid]
    p = get_settings().data_dir / "sessions" / f"{sid}.json"
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        if time.time() - data.get("created", 0) < get_settings().session_ttl_hours * 3600:
            _SESSIONS[sid] = data
            return data
        p.unlink(missing_ok=True)
    return None


_last_purge = 0.0


def purge_expired(force: bool = False) -> int:
    """刪掉超過 SESSION_TTL_HOURS 的對話（8-3 個資「存多久」）：記憶體裡的，加上硬碟上的檔，
    包括程式重開前留下、記憶體裡已經沒有的。開新對話與 bot 啟動時呼叫；最多每 10 分鐘掃一次。
    SESSION_TTL_HOURS≤0 表示只放記憶體、不寫硬碟，不設期限。"""
    global _last_purge
    s = get_settings()
    if s.session_ttl_hours <= 0:
        return 0
    now = time.time()
    if not force and now - _last_purge < 600:
        return 0
    _last_purge = now
    ttl = s.session_ttl_hours * 3600
    gone = {k for k, v in _SESSIONS.items() if now - v.get("created", 0) > ttl}
    for k in gone:
        _SESSIONS.pop(k, None)
    d = s.data_dir / "sessions"
    for f in (d.glob("*.json") if d.exists() else []):
        try:
            created = json.loads(f.read_text(encoding="utf-8")).get("created", 0)
        except (OSError, ValueError):
            created = f.stat().st_mtime                  # 壞檔：照最後修改時間算
        if now - created > ttl or f.stem in gone:
            f.unlink(missing_ok=True)
            gone.add(f.stem)
    return len(gone)


def delete_session(sid: str) -> bool:
    """使用者要求刪除自己的資料（8-3）。"""
    existed = _SESSIONS.pop(sid, None) is not None
    p = get_settings().data_dir / "sessions" / f"{sid}.json"
    if p.exists():
        p.unlink()
        existed = True
    return existed


def _cast_pair(birth: BirthInput, today, school) -> dict[str, ChartData]:
    charts: dict[str, ChartData] = {"bazi": cast("bazi", birth, today=today, school=school)}
    try:
        from fortune.ziwei import star_traits as ST
        charts["ziwei"] = ST.add_to(cast("ziwei", birth, today=today, school=school))   # 公司盤也排紫微（宮位用公司的意思讀）；附星曜特性（2026-12-24）
    except NeedsBirthTime:
        pass
    return charts


# ---------------------------------------------------------------- 合盤對話（使用者 2026-12-11）
# 對方（乙方）的盤：事實 id 前面加「B.」，和命主的事實分開；只有本命與今年，工具（重算流年、流月）只算命主；不給對方的健康事實。
PARTNER = "B."


def _partner_data(birth: BirthInput, partner: BirthInput, today, school, mine: dict[str, ChartData]) -> dict[str, Any]:
    from fortune.bazi.synastry import compare, compare_ziwei
    theirs = _cast_pair(partner, today, school)
    items = compare(mine["bazi"], theirs["bazi"])
    if "ziwei" in mine and "ziwei" in theirs:
        items += compare_ziwei(mine["ziwei"], theirs["ziwei"])
    return {"birth": partner.model_dump(mode="json"),
            "charts": {k: v.model_dump(mode="json") for k, v in theirs.items()},
            "items": [{"kind": i.kind, "title": i.title, "text": i.text} for i in items]}


def _partner_charts(sess: dict[str, Any]) -> dict[str, ChartData]:
    """對方的盤（事實 id 加 B.、標籤加「對方・」；不含健康事實）；不是合盤對話回空。"""
    pt = sess.get("partner")
    if not pt:
        return {}
    out = {}
    for k, v in pt["charts"].items():
        c = ChartData.model_validate(v)
        facts = [f.model_copy(update={"id": PARTNER + f.id, "label": "對方・" + f.label}) for f in c.facts if f.group != "健康"]
        out[k] = c.model_copy(update={"facts": facts})
    return out


PARTNER_RULE = ("- 這是合盤對話：盤面事實有兩個人。命主（合盤比對裡的甲方）就是正在問問題的使用者，事實 id 照常；"
                "對方（乙方）的事實 id 前面都加了「B.」。談對方只能引用 B. 開頭的事實，談命主只能引用沒有 B. 的事實，不可混用，"
                "內文要講清楚是在說命主還是對方。「合盤比對」是程式算好的兩人比對結果，照著說，不要自己另外推。"
                "不判合不合、配不配，不打分數，不說「注定」「一定會分開」；只說哪裡容易契合、哪裡需要磨合、原因與可以怎麼做。"
                "對方只有本命與今年的資料：重算流年、流月、大限的工具只算命主，問到對方其他年份或月份，就說目前只有對方今年的資料。"
                "不談對方的健康。")


def start_session(birth: BirthInput, today: date | None = None, school=None, partner: BirthInput | None = None) -> dict[str, Any]:
    from fortune.school import resolve as _resolve_school
    purge_expired()                                       # 順手清掉過期的對話（含程式重開前留下的檔）
    school = school or _resolve_school()
    charts = _cast_pair(birth, today, school)
    sid = uuid.uuid4().hex[:12]
    _SESSIONS[sid] = {"id": sid, "created": time.time(), "birth": birth.model_dump(mode="json"),
                      "school": {"name": school.name, "settings": {"bazi": school.bazi.model_dump(), "ziwei": school.ziwei.model_dump()}},
                      "charts": {k: v.model_dump(mode="json") for k, v in charts.items()}, "history": []}
    if partner is not None:
        _SESSIONS[sid]["partner"] = _partner_data(birth, partner, today, school, charts)
    _persist(sid)
    return _SESSIONS[sid]


# ---------------------------------------------------------------- tools
def _charts(sess: dict[str, Any]) -> dict[str, ChartData]:
    return {k: ChartData.model_validate(v) for k, v in sess["charts"].items()}


def _session_school(sess: dict[str, Any]):
    from fortune.school import School, resolve as _resolve_school
    sc = sess.get("school")
    if not sc:
        return _resolve_school()
    return School.model_validate({"name": sc["name"], **sc["settings"]})


def tool_recast_year(sess: dict[str, Any], year: int) -> tuple[str, list[str]]:
    birth = BirthInput.model_validate(sess["birth"])
    lines, ev = [], []
    for system in sess["charts"]:
        c = cast(system, birth, today=date(year, 6, 1), years_ahead=0, school=_session_school(sess), with_alternatives=False)
        for f in c.facts:
            month = f.id.startswith(f"{system}.liuyue.{year}.") and system == "bazi"      # 紫微流年只疊三層，不帶流月
            if f.id == f"{system}.liunian.{year}" or month or f.id.startswith(f"{system}.overlay.{year}."):   # 流年＋疊宮（八字加流月）
                lines.append(f"[{f.id}] {f.label}：{f.value}（{f.note.replace('・今年', '')}）")
                ev.append(f.id)
                # 把新事實加進 session 的盤，之後引用核對才找得到
                if f.id not in {x["id"] for x in sess["charts"][system]["facts"]}:
                    sess["charts"][system]["facts"].append(f.model_dump())
    return "\n".join(lines) or f"查無 {year} 年的流年資料", ev


def tool_recast_date(sess: dict[str, Any], when: str) -> tuple[str, list[str]]:
    """國曆某月或某天：八字、紫微各自的流年、碰到的流月與流日（指定日期時）。"""
    from fortune.period import parse_period, period_chart
    birth = BirthInput.model_validate(sess["birth"])
    try:
        period = parse_period(when, birth)
    except ValueError as e:
        return str(e), []
    lines, ev = [f"指定時段：{period.text}"], []
    for system in sess["charts"]:
        if system not in ("bazi", "ziwei"):
            continue
        from fortune.ziwei.shiji import purposes_for                 # 月份看對話問題對應的宮（使用者 2026-12-17 選 A）
        c = period_chart(system, birth, period, school=_session_school(sess),
                         purposes=purposes_for(sess.get("_ask"), None, birth.is_company) if system == "ziwei" else None)
        for f in c.facts:
            if f.group in ("流年", "流月", "流日", "三層疊宮", "時機挑選") and not f.id.endswith(".current"):
                lines.append(f"[{f.id}] {f.label}：{f.value}（{f.note}）")
                ev.append(f.id)
                if f.id not in {x["id"] for x in sess["charts"][system]["facts"]}:
                    sess["charts"][system]["facts"].append(f.model_dump())
    return "\n".join(lines) if ev else f"{period.text}：這張盤沒有可算流月、流日的系統（只支援八字、紫微）", ev


def tool_recast_daxian(sess: dict[str, Any], year: int) -> tuple[str, list[str]]:
    """紫微：某一年所在的大限，只疊本命、大限、小限。"""
    from fortune.period import parse_period, period_chart
    if "ziwei" not in sess["charts"]:
        return "這張盤沒有紫微（缺出生時辰），無法看大限", []
    birth = BirthInput.model_validate(sess["birth"])
    try:
        period = parse_period(f"daxian:{year}", birth)
        c = period_chart("ziwei", birth, period, school=_session_school(sess))
    except ValueError as e:
        return str(e), []
    lines, ev = [f"指定大限：{period.text}"] + [f"（提醒）{w}" for w in c.warnings if "小限" in w or "大限" in w], []
    for f in c.facts:
        if f.group in ("三層疊宮", "小限") or f.id == "ziwei.daxian.current":
            lines.append(f"[{f.id}] {f.label}：{f.value}（{f.note}）")
            ev.append(f.id)
            if f.id not in {x["id"] for x in sess["charts"]["ziwei"]["facts"]}:
                sess["charts"]["ziwei"]["facts"].append(f.model_dump())
    return "\n".join(lines), ev


def tool_lookup_card(card_id: str) -> tuple[str, list[str]]:
    c = get_card(card_id)
    if not c:
        return f"知識庫裡沒有 {card_id} 這張卡", []
    return c.brief(), [c.id]


# ---------------------------------------------------------------- 主流程
def _facts_block(sess: dict[str, Any]) -> str:
    from fortune.ziwei.layers import keep_for
    out = []
    for c in _charts(sess).values():
        if c.system == "ziwei":          # 一開始給 AI 的紫微盤只疊本命、大限、流年；其他三層要用工具另算
            c = c.model_copy(update={"facts": [f for f in c.facts if keep_for("liunian", f.id)]})
        out.append(f"=== {c.system_zh} ===\n{c.facts_text()}")
    for c in _partner_charts(sess).values():           # 合盤對話：對方的盤（id 前加 B.）
        if c.system == "ziwei":
            c = c.model_copy(update={"facts": [f for f in c.facts if keep_for("liunian", f.id[len(PARTNER):])]})
        out.append(f"=== 對方的{c.system_zh}（id 前加 B.）===\n{c.facts_text()}")
    if (pt := sess.get("partner")) and pt.get("items"):
        out.append("=== 合盤比對（程式算好；甲方＝命主，乙方＝對方）===\n" + "\n".join(f"- [{i['kind']}] {i['title']}：{i['text']}" for i in pt["items"]))
    return "\n\n".join(out)


def _card_prose(c) -> str:
    """把知識卡的 Markdown 段落變成一段給人看的話（離線模式用）。"""
    def items(sec: str) -> list[str]:
        return [re.sub(r"^[-*・]\s*", "", ln).strip().rstrip("。") for ln in c.sections.get(sec, "").splitlines() if ln.strip()]
    out = [f"{c.name}（{c.type}）：{c.sections.get('意義', '').strip()}"]
    if items("正面"):
        out.append("正面：" + "；".join(items("正面")))
    if items("負面"):
        out.append("負面：" + "；".join(items("負面")))
    if items("常見組合"):
        out.append("常見組合：" + "；".join(items("常見組合")[:3]))
    return "\n".join(out)


# 離線模式的主題路由：問句含這些詞 → 回六段解讀裡對應的那一段
TOPIC_WORDS = {
    "love": ["桃花", "感情", "愛情", "戀愛", "結婚", "婚姻", "對象", "另一半", "伴侶", "姻緣", "脫單", "交往"],
    "career": ["工作", "事業", "升遷", "換工作", "轉職", "老闆", "創業", "考試", "讀書", "學業", "職場", "離職"],
    "wealth": ["錢", "財運", "財", "薪水", "收入", "理財", "存款", "買房", "偏財", "正財"],
    "personality": ["性格", "個性", "優點", "缺點", "什麼樣的人", "脾氣", "特質", "適合我"],
    "year": ["運勢", "流年", "最近", "這陣子", "近期"],
    "overview": ["整體", "總論", "命好", "命格", "大運", "格局"],
}


def _mock_section(chart: ChartData, key: str):
    """用離線解讀產生器組出六段，取 key 那一段（與 /api/reading 的離線版同一套規則與事實）。"""
    from fortune.reading.persona import load_persona as _lp
    from fortune.reading.report import mock_reading, parse_sections
    from fortune.reading.sections import chart_kind, directions
    dirs = directions(chart)
    text = mock_reading(chart, select_cards(chart), dirs, _lp())
    from fortune.reading.sections import is_minor
    return next((s for s in parse_sections(text, dirs, chart.system, chart_kind(chart), is_minor(chart)) if s.key == key), None)


def _mock_reply(sess: dict[str, Any], message: str) -> dict[str, Any]:
    charts = _charts(sess)
    persona = load_persona()
    today = date.today()
    md = re.search(r"((?:19|20)\d\d)\s*[-/.年]\s*(\d{1,2})\s*月?(?:\s*[-/.]?\s*(\d{1,2})\s*[日號]?)?", message)
    ymd = r"((?:19|20)\d\d)\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*[日號]?"
    span = re.search(ymd + r"\s*(?:~|～|至|到|—|–)\s*" + ymd, message)
    if span:                                               # 一段期間（出國、搬家、計畫）
        g = span.groups()
        when = f"{g[0]}-{int(g[1]):02d}-{int(g[2]):02d}~{g[3]}-{int(g[4]):02d}-{int(g[5]):02d}"
        text, ev = tool_recast_date(sess, when)
        return {"action": "recast", "reply": f"（離線示範）{when} 這段期間我重新算了一次：\n{text}\n\n{persona.closing}", "evidence": ev, "cards": []}
    dxm =re.search(r"((?:19|20)\d\d)?\s*年?.{0,6}(大限|這十年|十年運)", message)
    if dxm and "ziwei" in sess["charts"]:
        y = int(dxm.group(1)) if dxm.group(1) else today.year
        text, ev = tool_recast_daxian(sess, y)
        return {"action": "recast", "reply": f"（離線示範）{y} 年所在的大限我重新算了一次：\n{text}\n\n{persona.closing}", "evidence": ev, "cards": []}
    if md:
        when = f"{md.group(1)}-{int(md.group(2)):02d}" + (f"-{int(md.group(3)):02d}" if md.group(3) else "")
        text, ev = tool_recast_date(sess, when)
        return {"action": "recast", "reply": f"（離線示範）{when} 我重新算了一次：\n{text}\n\n{persona.closing}", "evidence": ev, "cards": []}
    m = re.search(r"(20\d\d)\s*年?", message)
    rel = {"今年": 0, "明年": 1, "後年": 2, "去年": -1}
    year = int(m.group(1)) if m else next((today.year + v for k, v in rel.items() if k in message), None)
    if year:
        _, ev = tool_recast_year(sess, year)
        lines = []
        for system, c in _charts(sess).items():
            f = c.fact(f"{system}.liunian.{year}")
            if f:
                lines.append(f"・{c.system_zh}：{f.value}。{f.note.replace('・今年', '')}")
        return {"action": "recast", "reply": f"（離線示範）{year} 年的流年我重新算了一次：\n" + "\n".join(lines) + f"\n\n{persona.closing}",
                "evidence": ev, "cards": []}
    # 查知識卡：只在「解釋型」問句（是什麼／什麼意思／代表／解釋）才觸發；「最近有桃花嗎」是問運勢，不是問名詞
    if re.search(r"是什麼|什麼是|意思|代表|解釋|怎麼看|指的是|何謂", message):
        for c in load_cards().values():
            if any(k and k in message for k in c.keywords):
                return {"action": "lookup", "reply": f"（離線示範）{_card_prose(c)}\n\n{persona.closing}", "evidence": [], "cards": [c.id]}
    # 合盤對話：問到兩人關係就列程式的合盤比對（離線不判合不合）
    pt = sess.get("partner")
    if pt and re.search(r"我們|對方|兩人|兩個人|合不合|相處|另一半|伴侶|他|她", message):
        good = [i for i in pt["items"] if i["kind"] in ("合", "生", "同", "祿", "科")]
        bad = [i for i in pt["items"] if i["kind"] in ("沖", "剋", "忌")]
        fmt = lambda xs: "\n".join(f"・{i['text']}" for i in xs) or "・沒有特別的項目"   # noqa: E731
        return {"action": "answer", "reply": f"（離線示範）合盤比對（甲方＝你、乙方＝對方）：\n容易契合的地方：\n{fmt(good)}\n需要磨合的地方：\n{fmt(bad)}\n\n{persona.closing}",
                "evidence": ["bazi.day_master", PARTNER + "bazi.day_master"], "cards": [], "topic": "synastry"}
    # 直接回答：依問題主題，從六段解讀裡挑對應的段落（八字＋紫微都有就兩段都給）
    key = next((k for k, words in TOPIC_WORDS.items() if any(w in message for w in words)), "overview")
    reply, ev, cd = [], [], []
    for system, c in charts.items():
        sec = _mock_section(c, key)
        if sec:
            reply.append(f"【{c.system_zh}・{sec.title}{'・' + sec.direction if sec.direction else ''}】\n{sec.text}")
            ev += sec.evidence
            cd += sec.cards
    if not reply:
        bz = charts.get("bazi")
        ev = [f.id for f in bz.facts if f.id in ("bazi.day_master", "bazi.strength", "bazi.favourable")] if bz else []
        reply = ["我只能依盤面事實回答。目前能確定的是：\n" + "\n".join(f"{bz.fact(i).label}：{bz.fact(i).value}" for i in ev)]
    return {"action": "answer", "reply": "（離線示範）" + "\n\n".join(reply) + f"\n\n{persona.closing}",
            "evidence": list(dict.fromkeys(ev)), "cards": list(dict.fromkeys(cd)), "topic": key}


def _run_tool(sess: dict[str, Any], name: str, args: dict[str, Any]) -> tuple[str, str, list[str], list[str]]:
    """執行一個工具 → (action, 給模型看的文字, evidence, cards)。"""
    if name == "recast_date":
        text, ev = tool_recast_date(sess, str(args.get("date", "")))
        return "recast", text, ev, []
    if name == "recast_daxian":
        text, ev = tool_recast_daxian(sess, int(args.get("year", date.today().year)))
        return "recast", text, ev, []
    if name == "recast_year":
        year = int(args.get("year", date.today().year))
        text, ev = tool_recast_year(sess, year)
        from fortune.period import wants_timing
        if "ziwei" in sess["charts"] and wants_timing(sess.get("_ask")):   # 問時間點：紫微自動補看全年各月（使用者 2026-12-16）
            t2, ev2 = tool_recast_date(sess, f"{year}-01-01~{year}-12-31")
            text += f"\n（問題問到時間點，已自動補看 {year} 年國曆 1–12 月的流月與時機挑選）\n" + t2
            ev += ev2
        return "recast", text, ev, []
    text, cd = tool_lookup_card(str(args.get("card_id", "")))
    return "lookup", text, [], cd


def _chat_system(sess: dict[str, Any], persona) -> tuple[str, str]:
    """(固定規則, 盤面與知識卡) 兩段：前者各家都一樣、可快取。"""
    from fortune.reading.prompt import company_rule
    from fortune.reading.sections import judging
    cards = []
    for c in _charts(sess).values():
        cards += select_cards(c, limit=CHAT_CARD_LIMIT)
    for c in _partner_charts(sess).values():             # 對方的盤也挑卡（名額減半），挑卡看的是去掉 B. 的原始事實
        raw = ChartData.model_validate(sess["partner"]["charts"][c.system])
        cards += [x for x in select_cards(raw, limit=CHAT_CARD_LIMIT // 2) if x.id not in {y.id for y in cards}]
    rules = "\n".join(f"- {r}" for r in persona.tone_rules)
    fixed = (f"你是命理師「{persona.name}」。{persona.style}\n硬規則：\n{rules}\n"
             + ("" if judging("bazi") else "- 不下吉凶結論（不寫「吉」「凶」「大吉」「不利」這類定論，也不打分數），只說明哪裡有利、哪裡要留意、原因與可以怎麼做（使用者 2026-12-11）。\n") +
             "- 只根據盤面事實與知識卡回答；程式算得出來的不要自己算，需要某年流年就呼叫 recast_year，問到某個月、某一天或一段期間（出國、搬家、計畫）就把日期換成國曆再呼叫 recast_date（流月、流日不要自己算；期間會逐日或逐月列出，問到車關、出行安全時只能依那些事實提醒，不可預言出事），問到紫微大限、這十年就呼叫 recast_daxian，需要名詞解釋就呼叫 lookup_card。\n"
             f"- 不談{persona.avoid({'醫療': '醫療', '投資': '投資標的', '法律': '法律結論', '生死': '生死'})}；不用「保證」「一定」。資料不足就說資料不足。\n"
             "- 內文不要夾帶任何 id；只在回答末尾用一行「依據：id, id」列出用到的事實 id，再一行「知識卡：id」列出用到的卡，沒有就寫無。繁體中文，400 字內。")
    from fortune.reading.prompt import PLAIN_RULE         # 生活化：內文不寫術語，專業根據放在「依據」
    fixed += "\n" + PLAIN_RULE.rstrip("\n")
    if sess.get("partner"):
        from fortune.bazi.synastry import FEIHUA_RULE
        fixed += "\n" + PARTNER_RULE + "\n" + FEIHUA_RULE.rstrip("\n")
    for name, c in _charts(sess).items():                 # 公司盤：八字、紫微各加一條公司規則
        if (c.birth or {}).get("kind") == "company" and company_rule(name):
            fixed += "\n" + company_rule(name)
    if "ziwei" in sess["charts"]:                         # 紫微三層疊宮：依問題時間範圍四組選一
        fixed += ("\n- 紫微每次只疊三層，依問題的時間範圍選一組：問大限（十年）看本命、大限、小限（recast_daxian）；問流年看本命、大限、流年"
                  "（盤面事實與 recast_year）；問某月看大限、流年、流月；問某天看流年、流月、流日（recast_date）。"
                  "回答時只用那一組三層的宮位名稱與四化，不可混用其他層；小限四化依小限命宮宮干，照工具結果寫，不要自己推算。")
    if "ziwei" in sess["charts"]:                         # 星曜特性（2026-12-24）：工具會重排流年流月，整張表一起給
        from fortune.ziwei import star_traits as ST
        fixed += "\n" + ST.chat_rule()
    if "bazi" in sess["charts"]:                          # 八字看盤固定順序（使用者指定：旺衰優先）
        from fortune.reading.prompt import BAZI_ORDER_RULE
        fixed += "\n" + BAZI_ORDER_RULE.rstrip("\n")
    if any(f.group == "亮度" for c in _charts(sess).values() for f in c.facts):   # 紫微：只論日月亮度
        from fortune.reading.prompt import BRIGHTNESS_RULE
        fixed += "\n" + BRIGHTNESS_RULE.rstrip("\n")
    if any(f.group == "健康" for c in _charts(sess).values() for f in c.facts):   # 紫微健康提醒（公司盤沒有健康事實）
        from fortune.reading.prompt import CHAT_HEALTH_RULE
        fixed += "\n" + CHAT_HEALTH_RULE
    wd = "一二三四五六日"[date.today().weekday()]
    context = f"今天是國曆 {date.today():%Y-%m-%d}（星期{wd}），使用者說「下週三」「這個月」時以此換算成國曆日期。\n\n" + "=== 盤面事實 ===\n" + _facts_block(sess) + "\n\n=== 知識卡 ===\n" + "\n\n".join(c.brief() for c in cards)
    from fortune.reading.prompt import minor_rule
    for ch in _charts(sess).values():                    # 未成年：八字、紫微的事業都看學業
        context += minor_rule(ch, date.today())
    return fixed, context


def _parse_tail(text: str) -> tuple[list[str], list[str]]:
    m1 = re.search(r"依據[：:]\s*(.*)", text)
    m2 = re.search(r"知識卡[：:]\s*(.*)", text)
    from fortune.reading.report import split_ids as split
    return (split(m1.group(1)) if m1 else []), (split(m2.group(1)) if m2 else [])


def _llm_reply(sess: dict[str, Any], message: str, situation: str | None = None, cancel=None) -> dict[str, Any]:
    from fortune.reading import providers
    p = providers.resolve()
    persona = load_persona()
    fixed, context = _chat_system(sess, persona)
    history = [{"role": h["role"], "content": h["content"]} for h in sess["history"][-10:]]
    from fortune.reading.prompt import situation_block      # 現況背景只附在這一句（不存進對話紀錄）
    history.append({"role": "user", "content": message + situation_block(situation, chat=True)})
    sess["_ask"] = message                      # 工具判斷「問時間點」用（recast_year 自動補看全年各月）
    if p.kind == "anthropic":
        out = _anthropic_loop(sess, p, fixed, context, history, cancel)
    else:
        out = _openai_loop(sess, p, fixed, context, history, cancel)
    _check(cancel)
    if out.get("action") == "refuse":
        return out
    ev, cd = _parse_tail(out["reply"])
    reply, inline_ev, inline_cd = _strip_ids(out["reply"])
    out["reply"] = reply
    out["evidence"] = list(dict.fromkeys(out["evidence"] + ev + inline_ev))
    out["cards"] = list(dict.fromkeys(out["cards"] + cd + inline_cd))
    return out


_ID = r"(?:B\.)?(?:bazi|ziwei)\.[\w.\u4e00-\u9fff]+|(?:shishen|wangshuai|gong|star|hua)\.[a-z_]+"   # B.＝合盤對話裡對方的事實


def _strip_ids(text: str) -> tuple[str, list[str], list[str]]:
    """把回覆裡的 id 拿掉（畫面只用下方的標籤顯示依據）：
    - 結尾的「依據：…」「知識卡：…」整行
    - 內文裡只含 id 的括號，例如「（wangshuai.shenqiang、shishen.bijian）」
    拿掉的 id 仍回傳，併進 evidence / cards。"""
    ev, cd = [], []
    def collect(ids: list[str]):
        for i in ids:
            (ev if i.startswith(("bazi.", "ziwei.", PARTNER)) else cd).append(i)
    # 內文括號
    def repl(m):
        ids = re.findall(_ID, m.group(0))
        if ids and not re.sub(_ID + r"|[（）()、,，\s]", "", m.group(0)):
            collect(ids)
            return ""
        return m.group(0)
    text = re.sub(r"[（(][^（）()]*[）)]", repl, text)
    # 結尾兩行
    lines = []
    for ln in text.splitlines():
        if re.match(r"^\s*(依據|知識卡)[：:]", ln):
            collect(re.findall(_ID, ln))
            continue
        lines.append(ln)
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text, ev, cd


# 對話每次回覆的 token 上限（含思考型模型的思考 token；1500 會讓 Gemini 回答寫到一半被截斷）
CHAT_MAX_TOKENS = 4000
CHAT_CARD_LIMIT = 20          # 每張盤帶進對話的知識卡張數（另加的擴充包、健康卡不佔名額）


class ChatCancelled(Exception):
    """使用者按了「停止」（連線中斷）：往模型的連線已關掉，這一句不存進對話紀錄。"""


def _check(cancel) -> None:
    if cancel is not None and cancel.is_set():
        raise ChatCancelled()


def _anthropic_loop(sess, p, fixed: str, context: str, messages: list[dict[str, Any]], cancel=None) -> dict[str, Any]:
    import anthropic
    client = anthropic.Anthropic(api_key=p.api_key)
    if cancel is not None:
        cancel.on_cancel(client.close)                    # 按停止：關掉連線，進行中的那一輪也立刻中斷
    system = [{"type": "text", "text": fixed, "cache_control": {"type": "ephemeral"}},
              {"type": "text", "text": context, "cache_control": {"type": "ephemeral"}}]
    action, ev, cd = "answer", [], []
    usage_in = usage_out = 0
    for _ in range(4):
        from fortune.reading.llm import _anthropic_extra, call_with_retry
        _check(cancel)
        resp = call_with_retry(lambda: client.messages.create(model=p.model, max_tokens=CHAT_MAX_TOKENS, system=system, tools=TOOLS,
                                                              messages=messages, **_anthropic_extra()))   # 太忙自動重試
        u = resp.usage
        usage_in += u.input_tokens + (getattr(u, "cache_read_input_tokens", 0) or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0)
        usage_out += u.output_tokens
        if resp.stop_reason == "refusal":
            persona = load_persona()
            return {"action": "refuse", "reply": persona.refusals[0].reply if persona.refusals else "這個問題我不方便回答。", "evidence": [], "cards": []}
        if resp.stop_reason != "tool_use":
            break
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for blk in resp.content:
            if blk.type != "tool_use":
                continue
            action, text, e, c = _run_tool(sess, blk.name, dict(blk.input))
            ev += e
            cd += c
            results.append({"type": "tool_result", "tool_use_id": blk.id, "content": text})
        messages.append({"role": "user", "content": results})
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    return {"action": action, "reply": text, "evidence": ev, "cards": cd,
            "usage": {"input_tokens": usage_in, "output_tokens": usage_out}, "backend": p.backend, "model": p.model}


def _openai_loop(sess, p, fixed: str, context: str, messages: list[dict[str, Any]], cancel=None) -> dict[str, Any]:
    """OpenAI / DeepSeek / Gemini / 本機模型：OpenAI 相容的 function calling。"""
    from fortune.reading import providers
    from fortune.reading.llm import call_with_retry
    client = providers.OpenAICompatible(p)
    if cancel is not None:
        cancel.on_cancel(client.client.close)             # 按停止：關掉連線，進行中的那一輪也立刻中斷
    system = fixed + "\n\n" + context
    action, ev, cd = "answer", [], []
    usage_in = usage_out = 0
    r = None
    for _ in range(4):
        _check(cancel)
        r = call_with_retry(lambda: client.complete(system, messages, max_tokens=CHAT_MAX_TOKENS, tools=TOOLS))   # 太忙自動重試
        usage_in += r.input_tokens
        usage_out += r.output_tokens
        if r.finish_reason == "length" and not r.tool_calls:      # 思考型模型的思考也算 token：被截斷就加倍重試一次
            _check(cancel)
            r = call_with_retry(lambda: client.complete(system, messages, max_tokens=CHAT_MAX_TOKENS * 2, tools=TOOLS))
            usage_in += r.input_tokens
            usage_out += r.output_tokens
        if not r.tool_calls:
            break
        messages.append(r.raw_message)
        for tc in r.tool_calls:
            action, text, e, c = _run_tool(sess, tc["name"], tc["arguments"])
            ev += e
            cd += c
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": text})
    return {"action": action, "reply": (r.text if r else ""), "evidence": ev, "cards": cd,
            "usage": {"input_tokens": usage_in, "output_tokens": usage_out}, "backend": p.backend, "model": p.model}


def chat(session_id: str | None, message: str, birth: BirthInput | None = None, school=None, situation: str | None = None,
         partner: BirthInput | None = None, cancel=None) -> dict[str, Any]:
    sess = _load(session_id) if session_id else None
    if sess is None:
        if birth is None:
            raise KeyError("session 不存在或已過期，請重新提供出生資料")
        sess = start_session(birth, school=school, partner=partner)
    persona = load_persona()
    refusal = persona.match_refusal(message)
    if refusal:
        out = {"action": "refuse", "reply": refusal.reply, "evidence": [], "cards": [], "topic": refusal.topic}
    elif get_settings().llm_ready:
        try:
            out = _llm_reply(sess, message, situation, cancel)
        except ChatCancelled:
            raise
        except Exception as e:  # noqa: BLE001
            if cancel is not None and cancel.is_set():        # 連線是我們按停止關掉的：不算失敗
                raise ChatCancelled() from e
            from fortune.reading import llm, providers
            p = providers.resolve()
            if p.byok:                                    # 自帶金鑰：不默默換成離線版，把原因告訴使用者
                print(f"[chat] 自帶金鑰呼叫失敗：{llm.explain_failure(e, p)}")
                raise llm.AIFailed(llm.explain_failure(e, p)) from e
            print(f"[chat] 退回離線模式：{e}")
            out = _mock_reply(sess, message)
    else:
        out = _mock_reply(sess, message)
    # 引用核對：回覆引用的 id 要真的存在
    pcharts = _partner_charts(sess)
    valid_f = {f["id"] for c in sess["charts"].values() for f in c["facts"]} | {f.id for c in pcharts.values() for f in c.facts}
    dropped = [e for e in out["evidence"] if e not in valid_f] + [c for c in out["cards"] if not get_card(c)]
    out["evidence"] = [e for e in out["evidence"] if e in valid_f]
    out["cards"] = [c for c in out["cards"] if get_card(c)]
    # 依據的內容（驗證日誌「加入追蹤」存快照用；重算年份的事實不在畫面上的命盤裡，所以一併回傳）
    by_id = {f["id"]: f for c in sess["charts"].values() for f in c["facts"]} | {f.id: f.model_dump() for c in pcharts.values() for f in c.facts}
    out["evidence_facts"] = [{"id": e, "label": by_id[e].get("label", ""), "value": by_id[e].get("value", ""), "note": by_id[e].get("note") or ""}
                             for e in out["evidence"]]
    card_only = out.get("action") == "lookup" and not out.get("backend")   # 離線的名詞解釋：整段是知識卡原文，不是對本盤的宣稱
    if out.get("action") != "refuse" and not card_only:  # 盤面核對＋越界檢查（與解讀同一套規則，不多問 AI）
        from fortune.reading.checks import chat_check
        out["checks"] = chat_check(out.get("reply", ""), _charts(sess), dropped)
        if pcharts:                                       # 合盤對話：講對方的句子會跟命主的盤對不上；兩張盤都對不上才算有問題
            raw = {k: ChartData.model_validate(v) for k, v in sess["partner"]["charts"].items()}
            other = {i["sentence"] for i in chat_check(out.get("reply", ""), raw, [])["chart_check"]["issues"]}
            cc = out["checks"]["chart_check"]
            cc["issues"] = [i for i in cc["issues"] if i["sentence"] in other]
            cc["ok"] = not cc["issues"]
            out["checks"]["passed"] = cc["ok"] and out["checks"]["boundary_check"]["ok"]
            out["checks"]["summary"] = "命盤對照、邊界查核通過" if out["checks"]["passed"] else "有需要留意的句子"
    from fortune.ziwei.health import HEALTH_ASK, reminders
    zw = _charts(sess).get("ziwei")
    if zw and out.get("action") != "refuse" and HEALTH_ASK.search(message):   # 問到健康、流年、整體運勢：一定附上健康提醒
        out["health"] = reminders(zw.facts)
    sess["history"] += [{"role": "user", "content": message}, {"role": "assistant", "content": out["reply"]}]
    _persist(sess["id"])
    charts = _charts(sess)
    out.update({"session_id": sess["id"], "persona": persona.name,
                "chart_summary": {k: (f"命宮{c.payload['life_branch']}・{c.fact('ziwei.palace.命宮').value}" if k == "ziwei"
                                      else f"日主{c.fact('bazi.day_master').value}・{c.fact('bazi.strength').value.split('（')[0]}") for k, c in charts.items()}})
    if sess.get("partner"):
        pb = ChartData.model_validate(sess["partner"]["charts"]["bazi"])
        out["chart_summary"]["partner"] = f"對方日主{pb.fact('bazi.day_master').value}（合盤對話）"
    return out
