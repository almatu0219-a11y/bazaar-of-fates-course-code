"""八字＋紫微合參解讀：兩套系統各自獨立判讀、不混用規則，再比較兩者。

- 六段的「八字方向」「紫微方向」各由程式依原本的規則判定；合參結論（一致／部分一致／分歧）也由程式判定，AI 照抄。
- 每段三小段：八字看法（只用 bazi.* 事實）、紫微看法（只用 ziwei.* 事實）、合參（兩邊都可引用）。
- 查核分小段：八字看法對八字盤、紫微看法對紫微盤、合參兩張都對；另查跨系統用語與引用的系統。
- 只呼叫 AI 一次；輸出較長，token 上限是單一系統的 1.5 倍（預設 24000）。
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from typing import Any

from fortune.birth import BirthInput
from fortune.chart import ChartData, cast
from fortune.config import get_settings
from fortune.knowledge.store import Card, select_cards
from fortune.reading import llm
from fortune.reading import prompt as P
from fortune.reading.keypoints import KEYPOINT_RULE, block
from fortune.reading.persona import Persona, load_persona
from fortune.reading.sections import Direction, chart_kind, directions, is_minor, sections_for, judging
from fortune.ziwei.layers import filter_chart

SYSTEM = "hecan"
SYSTEM_ZH = "八字＋紫微合參"
PARTS = (("bazi", "八字看法"), ("ziwei", "紫微看法"), ("hecan", "合參"))
PART_TITLE = dict(PARTS)


class HecanNeedsTime(Exception):
    """合參要紫微，紫微要出生時辰。"""

    def __init__(self, candidates=None):
        super().__init__("八字＋紫微合參需要出生時辰（紫微斗數要用時辰排命宮）。沒有時辰時，請改用單獨解八字。")
        self.candidates = candidates


def agreement(db: str, dz: str) -> str:
    """兩邊方向 → 一致（相同）、分歧（一吉一凶）、部分一致（其中一邊是平）；不判吉凶（方向空白）時回空字串。"""
    if not db and not dz:
        return ""
    if db == dz:
        return "一致"
    return "分歧" if {db, dz} == {"吉", "凶"} else "部分一致"


# 合參怎麼比較兩邊：判吉凶時照程式的一致／分歧；不判吉凶時（使用者 2026-12-11）只比較說法異同
HECAN_JUDGED = ("- 每段的八字方向、紫微方向與合參結論（一致／部分一致／分歧）我已經用程式判定好，照抄，不可改。\n"
                "- 一致：可以說「兩個系統都指向…，可信度較高」；部分一致：說明哪一邊比較明確、哪一邊持平；"
                "分歧：兩邊的看法都要寫出來，說明「兩個系統看法不同，建議觀察」，不可只挑一邊說，也不可硬湊成同一個結論。"
                "不論哪一種，都只能說傾向，不可寫成必然發生。\n")
HECAN_NEUTRAL = ("- 不下吉凶結論：不寫「吉」「凶」「大吉」「不利」這類定論，也不打分數、不寫一致／分歧的標籤；八字看法、紫微看法各自照「程式整理的重點」"
                 "說明哪裡有利、哪裡要留意、原因是什麼。「合參」比較兩邊說法哪裡相同、哪裡不同：相同處可以說兩個系統都這樣看、比較可信；"
                 "不同處兩邊都寫出來並建議觀察，不可只挑一邊說，也不可硬湊成同一個結論。都只能說傾向，不可寫成必然發生。\n")


def max_tokens() -> int:
    return max(24000, get_settings().reading_max_tokens * 3 // 2)


# ---------------------------------------------------------------- prompt
HECAN_RULE = (
    "- 這是八字與紫微斗數的合參解讀：兩套系統各自獨立判讀，不混用彼此的規則。每段分三小段："
    "「### 八字看法」只用八字的盤面事實（id 以 bazi. 開頭）；「### 紫微看法」只用紫微的盤面事實（id 以 ziwei. 開頭）；"
    "「### 合參」比較兩者，可以引用兩邊。\n"
    "{JUDGE}"
    "- 八字看法、紫微看法、合參的內文都不寫術語（照下面的生活化規則），八字和紫微的專業根據各自放在自己那一小段的「依據」。"
    "命主自己問到術語時，同名術語要標明系統：八字的七殺寫「十神七殺」，紫微的七殺寫「七殺星」。\n"
    "- 八字看法、紫微看法各寫：結論 → 原因（生活化，把相關因素怎麼互相牽動說清楚）→ 生活情境（這樣的盤在日常裡可能是什麼樣子，只描述、不判好壞）"
    "→ 時間點（有相關年份、月份就寫出來）；具體建議（兩三條，做什麼、什麼時候、怎麼做）寫在合參裡。"
    "只用盤面事實與知識卡；字數是上限參考，事實不夠就寫短一點，不要湊字、不要編造。\n"
    # 合參看盤順序（使用者 2026-12-10：合參也照八字、紫微兩個固定順序）
    "- 看盤順序：「八字看法」照八字固定順序（日主→月令→旺衰→喜用忌→格局→十神組合→干支刑沖合害→大運→流年），"
    "「紫微看法」照紫微固定順序（本宮→對宮→三合→暗合→四化→飛星）。「合參」也依這兩個順序一步一步對照："
    "①天生個性與底氣（八字日主、月令、旺衰 對 紫微本宮）→②需要的平衡、外在環境與支援（八字喜用忌、格局 對 紫微對宮、三合、暗合）"
    "→③做事模式與生活裡的拉扯變動（八字十神組合、刑沖合害 對 紫微四化）→④運勢與前因後果（八字大運、流年 對 紫微飛星與疊宮）"
    "→最後給一兩條具體建議。盤面沒給的那一步就跳過；寫出來一樣用生活化的話，不寫術語。\n"
)


def output_format(kind: str | None, minor: bool = False) -> str:
    titles = [t for _, t in sections_for("bazi", kind, minor)]
    rest = "\n".join(f"## {t}\n...（同上）" for t in titles[1:])
    head = ("八字方向：吉／平／凶（照我給的，不可改）\n紫微方向：吉／平／凶（照我給的，不可改）\n合參：一致／部分一致／分歧（照我給的，不可改）\n"
            if judging("hecan", kind) else "")
    return f"""輸出格式（嚴格遵守，六段都要有，段名照下面一字不改，順序固定，不加其他段落標題）：

## {titles[0]}
{head}### 八字看法
（250–400 字）
依據：bazi.開頭的事實id, ...
### 紫微看法
（250–400 字）
依據：ziwei.開頭的事實id, ...
### 合參
（200–300 字：兩者比較＋兩三條具體建議）
依據：事實id, ...（兩邊都可）
知識卡：卡id, 卡id（沒有就寫「無」）

{rest}
"""


def system_prompt(persona: Persona, kind: str | None, minor: bool = False) -> str:
    rules = "\n".join(f"- {r}" for r in persona.tone_rules) or "- 只根據提供的事實與知識卡說話"
    avoid = persona.avoid({"醫療": "醫療診斷", "投資": "投資標的或進出時機", "法律": "法律結論", "生死": "壽命生死"})
    company = kind == "company"
    extra = (P._LIUYUE_RULE + P._OVERLAY_RULE + P._ZW_LIUYUE_RULE + P.BRIGHTNESS_RULE
             + ("" if company else P.HEALTH_RULE) + P._DEPTH_RULE["bazi"] + P._DEPTH_RULE["ziwei"] + KEYPOINT_RULE)
    comp = ("\n" + P.COMPANY_RULE + "\n" + P.COMPANY_ZIWEI_RULE + "\n" + P.COMPANY_ADVICE_RULE) if company else ""
    return f"""你是命理師「{persona.name}」。{persona.style}

硬規則：
{rules}
- 你不會排盤。八字與紫微的盤面都已由程式算好，列在「盤面事實」裡，每條前面有 [id]。你只能解讀這些事實，不可自行推算干支、十神、星曜或宮位。
- 每一小段的「依據」只能寫出現在盤面事實裡的 id；「知識卡」只能寫我提供的卡 id。沒有依據的句子不要寫。
- 不談{avoid}；不說「保證」「百分之百」「一定會」。
- 資料不足（時辰不明、性別未填）時，相關判斷要明說「資料不足」，不要補猜。
{HECAN_RULE.replace("{JUDGE}", HECAN_JUDGED if judging("hecan", kind) else HECAN_NEUTRAL)}{extra}- 盤面事實末尾列出的「流派歧見」是換一派會得到的不同結果；提到那些格子時要說明本盤依哪一派，不可自行換派。
{P.PLAIN_RULE}- 用繁體中文，口語但不輕浮，每段獨立成文。{comp}

{output_format(kind, minor)}"""


def user_prompt(bz: ChartData, zw: ChartData, cards: list[Card], db: list[Direction], dz: list[Direction], focus: str | None) -> str:
    lines = []
    bm, zm = {d.key: d for d in db}, {d.key: d for d in dz}
    for key, title in sections_for("bazi", chart_kind(bz), is_minor(bz)):
        b, z = bm[key], zm[key]
        if b.direction or z.direction:
            lines.append(f"- {title}（{key}）：八字方向 {b.direction}（理由：{b.reason}）；紫微方向 {z.direction}（理由：{z.reason}）；"
                         f"合參：{agreement(b.direction, z.direction)}")
        else:
            lines.append(f"- {title}（{key}）：八字重點：{b.reason}；紫微重點：{z.reason}")
    cards_text = "\n\n".join(c.brief() for c in cards) or "（無）"
    secs = sections_for("bazi", chart_kind(bz), is_minor(bz))
    kp = "" if chart_kind(bz) == "company" else "\n".join(x for x in (block(bz, secs, "・八字看法"), block(zw, secs, "・紫微看法")) if x)
    kp_text = f"\n\n=== 各段必寫重點（程式依重要性排好；八字看法、紫微看法各自先把這些逐條寫透）===\n{kp}" if kp else ""
    focus_line = f"\n\n命主特別想問：{focus}（請在相關段落多著墨，但仍只用上面的事實與卡）" if focus else ""
    return f"""命主：{P.ai_subject(bz)}
系統：八字＋紫微斗數合參
流派：八字 {bz.school.get('summary', '課程預設')}；紫微 {zw.school.get('summary', '課程預設')}

=== 八字盤面事實（八字看法唯一可用的依據）===
{bz.facts_text()}

=== 紫微盤面事實（紫微看法唯一可用的依據）===
{zw.facts_text()}

=== {"各段方向與合參結論（程式已判定，照抄）" if any(d.direction for d in db + dz) else "各段程式整理的重點（中性，不是吉凶結論）"} ===
{chr(10).join(lines)}{kp_text}

=== 知識卡（唯一可引用的卡）===
{cards_text}{focus_line}{P.minor_rule(bz).replace("八字原本論事業", "八字看法、紫微看法（紫微官祿宮）原本論事業")}

請依格式輸出六段合參解讀。"""


# ---------------------------------------------------------------- 解析
_SUB = re.compile(r"^\s*#{0,6}\s*[*_]*\s*(八字看法|紫微看法|合參)\s*[*_]*\s*[：:]?\s*[*_]*\s*$")
def _SPLIT_IDS(s: str) -> list[str]:   # noqa: N802
    from fortune.reading.report import split_ids
    return split_ids(s)


def parse(text: str, db: list[Direction], dz: list[Direction], kind: str | None, minor: bool = False):
    from fortune.reading.report import Section, _split_by_titles
    sections = sections_for("bazi", kind, minor)
    title_to_key = {t: k for k, t in sections}
    bmap, zmap = {d.key: d for d in db}, {d.key: d for d in dz}
    found: dict[str, Section] = {}
    for key, body in _split_by_titles(text, title_to_key):
        if key in found:
            continue
        parts: dict[str, list[str]] = {}
        cur = None
        cards: list[str] = []
        for line in body.splitlines():
            m = _SUB.match(line)
            if m:
                cur = {v: k for k, v in PART_TITLE.items()}[m.group(1)]
                parts.setdefault(cur, [])
                continue
            if re.match(r"^\s*(八字方向|紫微方向|合參)[：:]", line):
                continue
            c = re.match(r"^\s*知識卡[：:]\s*(.*)$", line)
            if c:
                cards += _SPLIT_IDS(c.group(1))
                continue
            if cur:
                parts[cur].append(line)
        out_parts = []
        for pk, ptitle in PARTS:
            raw = "\n".join(parts.get(pk, []))
            ev = re.search(r"^\s*依據[：:]\s*(.*)$", raw, re.M)
            content = re.sub(r"^\s*依據[：:].*$", "", raw, flags=re.M)
            content = re.sub(r"^\s*#{1,6}\s*", "", content, flags=re.M)
            content = re.sub(r"\n{3,}", "\n\n", content).strip()
            out_parts.append({"key": pk, "title": ptitle, "text": content or "（本小段缺漏：模型未依格式輸出）",
                              "evidence": _SPLIT_IDS(ev.group(1)) if ev else []})
        found[key] = _section(key, dict(sections)[key], bmap[key], zmap[key], out_parts, list(dict.fromkeys(cards)))
    return [found.get(k) or _section(k, t, bmap[k], zmap[k], [{"key": pk, "title": pt, "text": "（本段缺漏：模型未依格式輸出）", "evidence": []} for pk, pt in PARTS], [])
            for k, t in sections]


def _section(key, title, b: Direction, z: Direction, parts, cards):
    from fortune.reading.report import Section
    ag = agreement(b.direction, z.direction)
    text = "\n\n".join(f"【{p['title']}】{p['text']}" for p in parts)
    return Section(key=key, title=title, direction=(b.direction if ag == "一致" else "平") if ag else "",
                   direction_reason=f"八字：{b.reason}／紫微：{z.reason}", text=text,
                   evidence=list(dict.fromkeys(e for p in parts for e in p["evidence"])), cards=cards,
                   parts=parts, directions={"bazi": b.direction, "ziwei": z.direction}, agreement=ag)


# ---------------------------------------------------------------- 離線示範
def mock_text(bz, zw, cards_b, cards_z, db, dz, persona, focus) -> str:
    from fortune.reading.report import mock_reading, parse_sections
    kind, minor = chart_kind(bz), is_minor(bz)
    sb = {s.key: s for s in parse_sections(mock_reading(bz, cards_b, db, persona, focus), db, "bazi", kind, minor)}
    sz = {s.key: s for s in parse_sections(mock_reading(zw, cards_z, dz, persona, focus), dz, "ziwei", kind, minor)}
    say = {"一致": "兩個系統的方向相同，可信度較高。", "部分一致": "一邊較明確、一邊持平，先以較明確的一方為參考，再觀察。",
           "分歧": "兩個系統看法不同，建議觀察，不要急著下定論。", "": "兩個系統各自的重點如上，相同的地方可以多參考，不同的地方再觀察。"}
    out = [f"（離線示範合參・{persona.name}）\n"]
    bm, zm = {d.key: d for d in db}, {d.key: d for d in dz}
    for key, title in sections_for("bazi", kind, minor):
        b, z = bm[key], zm[key]
        ag = agreement(b.direction, z.direction)
        out.append(f"## {title}\n" + (f"八字方向：{b.direction}\n紫微方向：{z.direction}\n合參：{ag}\n" if ag else "")
                   + f"### 八字看法\n{sb[key].text}\n依據：{', '.join(sb[key].evidence) or '無'}\n"
                   f"### 紫微看法\n{sz[key].text}\n依據：{', '.join(sz[key].evidence) or '無'}\n"
                   f"### 合參\n{(f'八字看{b.direction}、紫微看{z.direction}：') if ag else ''}{say[ag]}\n依據：{', '.join(dict.fromkeys(b.evidence[:2] + z.evidence[:2])) or '無'}\n"
                   f"知識卡：{', '.join(dict.fromkeys(sb[key].cards + sz[key].cards)) or '無'}\n")
    return "\n".join(out)


# ---------------------------------------------------------------- 流程
def _prepare(birth: BirthInput, focus, today, school):
    from fortune.ziwei.engine import NeedsBirthTime
    bz = cast("bazi", birth, today=today, school=school)
    try:
        zw = filter_chart(cast("ziwei", birth, today=today, school=school), "liunian")   # 紫微只疊本命、大限、流年
    except NeedsBirthTime as e:
        raise HecanNeedsTime(e.candidates) from e
    cards_b, cards_z = select_cards(bz), select_cards(zw)
    cards = list({c.id: c for c in cards_b + cards_z}.values())
    db, dz = directions(bz), directions(zw)
    persona = load_persona()
    kind = chart_kind(bz)
    fallback = lambda: mock_text(bz, zw, cards_b, cards_z, db, dz, persona, focus)  # noqa: E731
    return bz, zw, cards, db, dz, persona, system_prompt(persona, kind, is_minor(bz)), user_prompt(bz, zw, cards, db, dz, focus), fallback


def _finish(bz, zw, db, dz, persona, res: llm.LLMResult, focus):
    from fortune.reading.report import Reading
    from fortune.reading.checks import hecan_checks
    from fortune.ziwei.health import reminders, wants_health
    kind = chart_kind(bz)
    r = Reading(system=SYSTEM, system_zh=SYSTEM_ZH, subject=bz.subject, persona=persona.name,
                sections=parse(res.text, db, dz, kind, is_minor(bz)), disclaimer=persona.disclaimer, raw_text=res.text,
                cost_usd=res.cost_usd, backend=res.backend, model=res.model, byok=res.byok,
                usage={"input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cache_read_tokens": res.cache_read_tokens},
                warnings=list(dict.fromkeys(bz.warnings + zw.warnings)))
    if res.truncated:
        r.warnings = r.warnings + [f"模型輸出達 token 上限被截斷（已重試一次），合參的上限是 {max_tokens()}"]
    elif res.retried:
        r.warnings = r.warnings + ["模型第一次輸出被 token 上限截斷，已自動加倍重試成功"]
    r.checks = hecan_checks(r, bz, zw)
    if kind != "company" and wants_health(focus):
        r.health = reminders(zw.facts)
    from fortune.reading.report import attach_evidence
    return attach_evidence(r, bz, zw)


def make_hecan(birth: BirthInput, *, focus: str | None = None, today: date | None = None, school=None,
               situation: str | None = None) -> tuple[Any, ChartData]:
    from fortune.reading.report import with_situation
    bz, zw, cards, db, dz, persona, sp, up, fallback = _prepare(birth, focus, today, school)
    res = llm.complete(sp, up + P.situation_block(situation), fallback=fallback, max_tokens=max_tokens())
    return with_situation(_finish(bz, zw, db, dz, persona, res, focus), situation), zw


def stream_hecan(birth: BirthInput, *, focus: str | None = None, today: date | None = None, school=None,
                 provider=None, situation: str | None = None) -> Iterator[Any]:
    from fortune.reading.report import with_situation
    bz, zw, cards, db, dz, persona, sp, up, fallback = _prepare(birth, focus, today, school)
    for item in llm.stream(sp, up + P.situation_block(situation), fallback=fallback, max_tokens=max_tokens(), provider=provider):
        if isinstance(item, llm.LLMResult):
            yield with_situation(_finish(bz, zw, db, dz, persona, item, focus), situation), zw
        else:
            yield item
