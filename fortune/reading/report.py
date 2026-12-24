"""解讀報告（第 5、6 章）— 組 prompt → 叫 LLM（或離線版）→ 解析成六段 → 跑查核。

離線版（mock）不是隨便塞字：它照同一個格式、同一套事實與卡、同一個方向規則，用模板把句子組出來，
所以沒有金鑰也能示範「每段有依據、可查核」的整條流程。
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from fortune.birth import BirthInput
from fortune.chart import ChartData, cast
from fortune.config import get_settings
from fortune.knowledge.store import Card, select_cards
from fortune.reading import llm
from fortune.reading.persona import Persona, load_persona
from fortune.reading.prompt import system_prompt, user_prompt
from fortune.reading.sections import Direction, chart_kind, directions, is_minor, sections_for


class Section(BaseModel):
    key: str
    title: str
    direction: str = "平"
    direction_reason: str = ""
    text: str = ""
    evidence: list[str] = Field(default_factory=list)
    cards: list[str] = Field(default_factory=list)


class Reading(BaseModel):
    system: str
    system_zh: str
    subject: str
    persona: str
    sections: list[Section]
    disclaimer: str
    checks: dict[str, Any] = Field(default_factory=dict)
    raw_text: str = ""
    cost_usd: float = 0.0
    backend: str = "mock"
    model: str = ""
    byok: bool = False                                        # 使用者自帶金鑰
    usage: dict[str, int] = Field(default_factory=dict)      # input/output/cache_read tokens
    warnings: list[str] = Field(default_factory=list)
    health: list[dict[str, Any]] = Field(default_factory=list)   # 紫微健康提醒（程式依自訂健康表判定，不靠 AI）
    timing: list[dict[str, Any]] = Field(default_factory=list)
    question: dict[str, Any] = Field(default_factory=dict)       # 問題模式（紫微）：程式判斷的事項、主宮、一起看的宮、時間（2026-12-17）   # 紫微時機挑選（擇日精簡版，程式判定，不靠 AI；2026-12-16）
    period: str = ""                                          # 指定時段解讀才有：2027-03 或 2027-03-15（國曆）
    period_text: str = ""                                     # 給人看的時段，例如「國曆 2027/03/15」
    topic: str = ""                                           # 主題解讀才有：career／wealth／love／people／health／study
    # 引用到的事實內容（專業對照用）：指定時段的流月、流日、三層疊宮等不在畫面上的命盤裡，一併回傳才查得到
    evidence_facts: list[dict[str, Any]] = Field(default_factory=list)
    situation: str = ""                                       # 有帶「現況背景」才有：命主自己寫的狀況（不是盤面事實）


def attach_evidence(r: "Reading", *charts: ChartData) -> "Reading":
    """把各段引用的事實 id 對到盤上的內容，存進 r.evidence_facts；找不到的 id 不列（查核另外會標）。"""
    by_id = {f.id: f for c in charts if c for f in c.facts}
    ids = [e for s in r.sections for e in s.evidence]
    r.evidence_facts = [{"id": i, "label": by_id[i].label, "value": by_id[i].value, "note": by_id[i].note or "", "how": by_id[i].how or ""}
                        for i in dict.fromkeys(ids) if i in by_id]
    return r


# ---------------------------------------------------------------- 解析固定格式
_HEADING = re.compile(r"^\s*#{1,4}\s*(.+?)\s*#*\s*$")
_TITLE_NOISE = re.compile(r"[*_`#]|^(?:[（(][一二三四五六七八九十\d]+[）)]|[一二三四五六七八九十\d]+[、.．])\s*")   # 編號要帶「、」「.」或括號，「三宮走勢」的三不是編號


def _split_by_titles(text: str, title_to_key: dict[str, str]) -> list[tuple[str, str]]:
    """依段落標題切段。模型常把標題寫成「## **財運**」「## 五、財運」「### 財運：錢好不好存」，
    去掉粗體、編號後，以段名開頭就算；段內的小標題（例如「### 盤面分析」）不是段名，留在內文。"""
    title_to_key = dict(title_to_key)
    for t, k in list(title_to_key.items()):                 # 學業⇄事業 互為別名（未成年段名改了，模型常照舊寫「事業」）
        for a, b in (("學業", "事業"), ("事業", "學業")):
            if a in t:
                title_to_key.setdefault(t.replace(a, b), k)
    out: list[tuple[str, list[str]]] = []
    for line in text.strip().splitlines():
        m = _HEADING.match(line)
        key = None
        if m:
            t = _TITLE_NOISE.sub("", m.group(1)).strip()
            key = title_to_key.get(t) or next((k for title, k in title_to_key.items() if t.startswith(title)), None)
        if key:
            out.append((key, []))
        elif out:
            out[-1][1].append(line)
    return [(k, "\n".join(lines)) for k, lines in out]


def split_ids(s: str) -> list[str]:
    """「依據」「知識卡」那一行切成 id：先拿掉 AI 順手加的括號說明「（天機化忌）」、方括號與反引號，再依逗號、頓號、空白切開。"""
    s = re.sub(r"[（(][^）)]*[）)]", " ", s)
    s = re.sub(r"[\[\]`【】「」]", " ", s)
    return [x.strip() for x in re.split(r"[,，、;；\s]+", s) if x.strip() and x.strip() != "無"]


def parse_sections(text: str, dirs: list[Direction], system: str = "bazi", kind: str | None = None, minor: bool = False) -> list[Section]:
    """把「## 標題 / 方向：/ 內文 / 依據：/ 知識卡：」解析成 Section。缺段就補空段並標示。"""
    sections = sections_for(system, kind, minor)
    titles = dict(sections)
    title_to_key = {t: k for k, t in sections}
    dmap = {d.key: d for d in dirs}
    for k, _ in sections:                                    # 沒有方向的段（例如舊資料沒有健康段的方向）補中性空方向
        dmap.setdefault(k, Direction(k, "", "", []))
    found: dict[str, Section] = {}
    for key, body in _split_by_titles(text, title_to_key):
        if key in found:
            continue
        direction = re.search(r"^方向[：:]\s*([吉平凶])", body, re.M)
        ev = re.search(r"^依據[：:]\s*(.*)$", body, re.M)
        cd = re.search(r"^知識卡[：:]\s*(.*)$", body, re.M)
        content = re.sub(r"^(方向|依據|知識卡)[：:].*$", "", body, flags=re.M).strip()
        content = re.sub(r"^\s*#{1,6}\s*", "", content, flags=re.M)      # 段內小標題的 # 拿掉，只留文字
        content = re.sub(r"\n{3,}", "\n\n", content)
        split = split_ids
        found[key] = Section(
            key=key, title=titles[key],
            direction=(direction.group(1) if direction else dmap[key].direction) if dmap[key].direction else "",   # 不判吉凶：AI 寫了也不採用
            direction_reason=dmap[key].reason, text=content,
            evidence=split(ev.group(1)) if ev else [], cards=split(cd.group(1)) if cd else [],
        )
    out = []
    for key, title in sections:
        out.append(found.get(key) or Section(key=key, title=title, direction=dmap[key].direction,
                                             direction_reason=dmap[key].reason, text="（本段缺漏：模型未依格式輸出）"))
    return out


# ---------------------------------------------------------------- 離線版


def mock_reading(chart: ChartData, cards: list[Card], dirs: list[Direction], persona: Persona, focus: str | None = None) -> str:
    f = {x.id: x for x in chart.facts}
    cmap = {c.id: c for c in cards}
    company = chart_kind(chart) == "company"
    # 同一個關鍵字有多張卡時，原本是排後面的蓋前面；公司盤反過來，讓排在最前面的 qiye. 卡優先
    by_kw = {kw: c for c in (list(reversed(cards)) if company else cards) for kw in c.keywords}
    titles = dict(sections_for(chart.system, chart_kind(chart), is_minor(chart)))

    def card_for(*words: str) -> list[str]:
        return [by_kw[w].id for w in words if w in by_kw]

    def sec(key: str, body: str, ev: list[str], cd: list[str]) -> str:
        d = next(x for x in dirs if x.key == key)
        ev = [e for e in ev if e in f]
        cd = [c for c in dict.fromkeys(cd) if c in cmap]
        return (f"## {titles[key]}\n" + (f"方向：{d.direction}\n" if d.direction else "") + f"{body}\n"
                f"依據：{', '.join(ev) if ev else '無'}\n知識卡：{', '.join(cd) if cd else '無'}\n")

    tone = {"吉": "整體順勢", "平": "平穩中有起伏", "凶": "阻力較多，宜守不宜攻", "": "以下是程式整理的重點"}   # 不判吉凶時方向空白
    parts = [f"（離線示範解讀・{persona.name}）\n"]

    if chart.system == "bazi":
        dm, st, fav = f["bazi.day_master"], f["bazi.strength"], f["bazi.favourable"]
        present = f["bazi.gods.present"].value.split("、")
        absent = f["bazi.gods.absent"].value
        cur = f.get("bazi.dayun.current")
        ln = next((x for x in chart.facts if x.id.startswith("bazi.liunian.") and "今年" in x.note), None)
        strength_card = "wangshuai.shenqiang" if "身強" in st.value else "wangshuai.shenruo"
        d0 = next(x for x in dirs if x.key == "overview")
        parts.append(sec("overview",
            f"你的日主是{dm.value}，{st.value.split('（')[0]}，喜用五行為{fav.value}。"
            f"{('目前' + cur.value + '，') if cur and '尚未起運' in cur.value else ('目前走' + cur.value + '大運，') if cur and '資料不足' not in cur.value else ''}{tone[d0.direction]}。"
            f"{'這一段的方向來自' if d0.direction else '重點'}：{d0.reason}。",
            ["bazi.day_master", "bazi.strength", "bazi.favourable"] + (["bazi.dayun.current"] if cur else []),
            [strength_card]))
        gods_txt = "、".join(present[:4])
        if company:
            parts.append(sec("personality",
                f"公司的盤上出現的十神有{f['bazi.gods.present'].value}，未出現的是{absent}。"
                f"以{gods_txt}為主，經營風格可參考知識卡在公司盤的讀法；未出現的十神代表那一塊較不是公司天生的強項，要靠制度或找人補足。",
                ["bazi.gods.present", "bazi.gods.absent", "bazi.day_master"], card_for(*present[:4])))
        else:
            parts.append(sec("personality",
                f"命中出現的十神有{f['bazi.gods.present'].value}，未出現的是{absent}。"
                f"以{gods_txt}為主的組合，性格面向可參考知識卡所述的正面與負面特質；未出現的十神代表那一類經驗較少從內在自然生出，需要後天補足。",
                ["bazi.gods.present", "bazi.gods.absent", "bazi.day_master"], card_for(*present[:4])))
        off = [g for g in present if g in ("正官", "七殺")]
        seal = [g for g in present if g in ("正印", "偏印")]
        d = next(x for x in dirs if x.key == "career")
        parts.append(sec("career",
            f"{'營運管理' if company else '事業'}看官殺與印星：命中{'有' + '、'.join(off) if off else '沒有官殺'}，{'有' + '、'.join(seal) if seal else '沒有印星'}。"
            f"{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
            ["bazi.gods.present", "bazi.gods.absent"], card_for(*off, *seal)))
        g = chart.birth.get("gender")
        love_star = [x for x in present if x in (("正財", "偏財") if g == "male" else ("正官", "七殺") if g == "female" else ("正財", "偏財", "正官", "七殺"))]
        d = next(x for x in dirs if x.key == "love")
        team = [x for x in present if x in ("比肩", "劫財", "食神", "傷官")]
        if company:
            parts.append(sec("love",
                f"合作與團隊看比劫（合夥人、同業）與食傷（團隊產出）：盤上{'有' + '、'.join(team) if team else '這兩類都未出現'}。"
                f"{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
                ["bazi.gods.present", "bazi.day_master", "bazi.favourable"], card_for(*team)))
        else:
            parts.append(sec("love",
                f"感情通論{'男命看財星' if g == 'male' else '女命看官星' if g == 'female' else '看財官'}：命中{'有' + '、'.join(love_star) if love_star else '相關星曜未現，感情的課題較需主動經營'}。"
                f"{tone[d.direction]}。{'性別未填，此段僅以通論描述。' if not g else ''}",
                ["bazi.gods.present", "bazi.day_master"], card_for(*love_star)))
        wealth = [x for x in present if x in ("正財", "偏財")]
        outp = [x for x in present if x in ("食神", "傷官")]
        d = next(x for x in dirs if x.key == "wealth")
        parts.append(sec("wealth",
            f"{'財務' if company else '財運'}看財星與食傷：{'盤上' if company else '命中'}{'有' + '、'.join(wealth) if wealth else '財星未現'}，{'有' + '、'.join(outp) + '可生財' if outp else '食傷未現'}。"
            f"喜用五行為{fav.value}，遇到這些五行的大運流年較順。{tone[d.direction]}。",
            ["bazi.gods.present", "bazi.favourable"], card_for(*wealth, *outp)))
        d = next(x for x in dirs if x.key == "year")
        if ln:
            parts.append(sec("year",
                f"{ln.label}為{ln.value}，{ln.note.replace('・今年', '')}。{tone[d.direction]}。"
                f"{'大運' + cur.value + '疊加流年一起看。' if cur and '資料不足' not in cur.value and '尚未起運' not in cur.value else ''}",
                [ln.id, "bazi.favourable"] + (["bazi.dayun.current"] if cur else []),
                card_for(*[x for x in ln.value.split("・")[-1].split("/")])))
    elif chart.system == "meihua":
        first = len(parts)                                # 問事：下面組完再把說法換成占事的
        p, T = chart.payload, chart.payload["trigrams"]
        rel = p["relations"]
        ti, yong, hu, bian = p["ti"], p["yong"], p["hu"], p["bian"]
        bagua = lambda x: f"bagua.{T[x]['id']}"  # noqa: E731
        ty = lambda r: f"tiyong.{r['kind']}"  # noqa: E731
        rt = lambda r: r["text"] if r["label"] in r["text"] else f"{r['text']}，{r['label']}"  # noqa: E731
        d0 = next(x for x in dirs if x.key == "overview")
        parts.append(sec("overview",
            f"本卦{p['ben']['name']}，上{p['upper']}下{p['lower']}，動在{f['meihua.moving'].value.split('（')[0]}；"
            f"體卦{ti}（{T[ti]['wuxing']}）、用卦{yong}（{T[yong]['wuxing']}），{rt(rel['ben'])}。"
            f"互卦{hu['name']}看過程，變卦{bian['name']}看結局。{tone[d0.direction]}。{'這一段的方向來自' if d0.direction else '重點'}：{d0.reason}。",
            ["meihua.ben", "meihua.ti", "meihua.yong", "meihua.tiyong", "meihua.tiyong.hu", "meihua.tiyong.bian"],
            ["guafa.tiyong", ty(rel["ben"]), bagua(ti)]))
        parts.append(sec("personality",
            f"性格看體卦：體卦{ti}，五行屬{T[ti]['wuxing']}，性情是「{T[ti]['nature']}」。體卦代表自己，{ti}的正面與負面特質見知識卡；"
            "這是由卦象引申的描述，不判吉凶。",
            ["meihua.ti", "meihua.ben"], [bagua(ti)]))
        h1, h2 = rel["hu"]
        d = next(x for x in dirs if x.key == "career")
        parts.append(sec("career",
            f"事業看互卦，也就是事情的中段與經營過程：互卦{hu['name']}，上互{hu['upper']}、下互{hu['lower']}。{h1['text']}，{h2['text']}。"
            f"{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
            ["meihua.hu", "meihua.tiyong.hu", "meihua.ti"], ["guafa.hugua", ty(h1), ty(h2)]))
        d = next(x for x in dirs if x.key == "love")
        parts.append(sec("love",
            f"感情看本卦體用：體為自己、用為對方。用卦{yong}（{T[yong]['wuxing']}），{rt(rel['ben'])}。"
            f"{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
            ["meihua.tiyong", "meihua.yong", "meihua.ti"], [ty(rel["ben"]), bagua(yong), "guafa.tiyong"]))
        d = next(x for x in dirs if x.key == "wealth")
        parts.append(sec("wealth",
            f"財運看變卦，也就是事情的結局：變卦{bian['name']}，{p['yong_pos']}{yong}變成{p['bian_yong']}，{rt(rel['bian'])}。"
            f"{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
            ["meihua.bian", "meihua.tiyong.bian"], ["guafa.biangua", ty(rel["bian"]), bagua(p["bian_yong"])]))
        ln = f["meihua.liunian"]
        d = next(x for x in dirs if x.key == "year")
        parts.append(sec("year",
            f"{ln.label}：{ln.value}，{rel['liunian']['text']}。{tone[d.direction]}。"
            "今年的看法是比照體卦得不得時令，把今年的五行對照自己這一卦，看是幫助還是消耗。",
            ["meihua.liunian", "meihua.ti"], [ty(rel["liunian"]), bagua(ti)]))
        if chart_kind(chart) == "question":
            for a, b in (("性格看體卦", "自己看體卦"), ("事業看互卦，也就是事情的中段與經營過程", "過程看互卦，也就是事情的中段"),
                         ("感情看本卦體用", "雙方看本卦體用"), ("財運看變卦", "結果看變卦")):
                parts[first:] = [x.replace(a, b) for x in parts[first:]]
    elif chart.system == "xiaoliuren":
        parts += _mock_xiaoliuren(chart, cmap, dirs, sec, tone)
    elif chart.system == "liuren":                     # 大六壬（12-7）：占事，照起課順序讀這件事
        from fortune.liuren.engine import GENERAL_IDS, GENERALS, MEN_IDS
        p = chart.payload
        jiang = lambda g: f"tianjiang.{GENERAL_IDS[GENERALS.index(g)]}"   # noqa: E731
        lq_id = {"父母": "fumu", "兄弟": "xiongdi", "妻財": "qicai", "子孫": "zisun", "官鬼": "guangui"}
        men_card = f"kemen.{MEN_IDS[p['men']]}"
        ch = p["chuan"]
        d0 = next(x for x in dirs if x.key == "overview")
        parts.append(sec("overview",
            f"這一課在{f['liuren.moment'].value}起課：{p['day_gz']}日，{p['yuejiang']['branch']}將加{p['occupy']}時，"
            f"課體{p['kind']}，三傳{''.join(x['branch'] for x in ch)}（{'、'.join(x['general'] for x in ch)}）。"
            f"{tone[d0.direction]}。{'這一段的方向來自' if d0.direction else '重點'}：{d0.reason}。",
            ["liuren.moment", "liuren.day", "liuren.yuejiang", "liuren.occupy", "liuren.kind", "liuren.chuan.chu", "liuren.chuan.zhong", "liuren.chuan.mo"],
            [men_card]))
        parts.append(sec("personality",
            f"課體是{p['kind']}，{f['liuren.kind'].note}。課體說的是這件事的型態，不判吉凶；{p['men']}一門的傳統說法見知識卡。",
            ["liuren.kind", "liuren.plate", "liuren.ke.1", "liuren.ke.2", "liuren.ke.3", "liuren.ke.4"], [men_card]))
        k1, k3 = p["courses"][0], p["courses"][2]
        d = next(x for x in dirs if x.key == "career")
        parts.append(sec("career",
            f"干上神{k1['upper']}{k1['upper_elem']}乘{k1['general']}，代表問事的這一方；支上神{k3['upper']}{k3['upper_elem']}乘{k3['general']}，"
            f"代表對方或事情本身。{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
            ["liuren.ke.1", "liuren.ke.3", "liuren.day"], [jiang(k1["general"]), jiang(k3["general"])]))
        roles = {"love": "初傳是事情的起頭", "wealth": "中傳是事情的經過", "year": "末傳是事情的歸結"}
        for key, x in zip(("love", "wealth", "year"), ch):
            d = next(y for y in dirs if y.key == key)
            parts.append(sec(key,
                f"{x['pos']}{x['branch']}{x['elem']}乘{x['general']}：對日干{p['day_stem']}{p['day_elem']}是{x['relation']}，六親為{x['liuqin']}；"
                f"{x['general']}是{'吉' if x['good_general'] else '凶'}將。{roles[key]}。{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
                [x["id"], d.evidence[-1], "liuren.day"], [jiang(x["general"]), f"liuqin.{lq_id[x['liuqin']]}"]))
    else:
        life, soul, five = f["ziwei.palace.命宮"], f["ziwei.soul_star"], f["ziwei.five_class"]
        d0 = next(x for x in dirs if x.key == "overview")
        parts.append(sec("overview",
            f"命宮在{life.label.split('（')[1].rstrip('）')}，主星{life.value}（{life.note}）；{five.value}，命主星{soul.value}。"
            f"{tone[d0.direction]}。{'方向判定' if d0.direction else '重點'}：{d0.reason}。",
            ["ziwei.palace.命宮", "ziwei.five_class", "ziwei.soul_star"], card_for(*life.value.split("、"), "命宮")))
        body = f["ziwei.body_palace"]
        parts.append(sec("personality",
            (f"公司的經營體質以命宮主星{life.value}為主軸，身宮{body.value}是公司一直在意、站穩之後更會用力的地方（{body.note}）。宮位在公司盤的意思見公司對照卡。"
             if company else
             f"性格以命宮主星{life.value}為主軸，身宮{body.value}則是一輩子在意的地方，自己獨立以後開始起作用（{body.note}）。主星的正面與負面特質見知識卡。"),
            ["ziwei.palace.命宮", "ziwei.body_palace", "ziwei.soul_star"], card_for(*life.value.split("、"), *(["命宮"] if company else []))))
        for key, pname in (("career", "官祿宮"), ("love", "夫妻宮"), ("wealth", "財帛宮")):
            p = f[f"ziwei.palace.{pname}"]
            d = next(x for x in dirs if x.key == key)
            if key == "love" and company:
                q = f["ziwei.palace.交友宮"]
                parts.append(sec(key,
                    f"合作與團隊看兩個宮位。合作對象看夫妻宮，主星{p.value}，{p.note}。員工與客戶看交友宮，主星{q.value}，{q.note}。"
                    f"{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
                    [p.id, q.id], card_for(pname, "交友宮", *p.value.split("、"), *q.value.split("、"))))
                continue
            parts.append(sec(key,
                f"{pname}主星{p.value}，{p.note}。{tone[d.direction]}；{'判定規則' if d.direction else '重點'}：{d.reason}。",
                [p.id], card_for(pname, *p.value.split("、"))))
        if "health" in titles:
            from fortune.ziwei.health import DISCLAIMER, card_ids
            hf = [x for x in chart.facts if x.group == "健康"]
            told = [x for x in hf if ".alert." in x.id or ".watch." in x.id]
            lines = [next((n for n in x.note.split("；") if n.startswith("綜合傾向")), x.value) for x in told]
            natal = [x for x in hf if ".natal." in x.id]
            body = ("；".join(lines) + "。" if lines else "今年與明年沒有化忌引動或煞曜觀察的健康提醒。") \
                + (f"天生體質：{'；'.join(x.value.split('：', 1)[-1] for x in natal)}。" if natal else "") + DISCLAIMER
            parts.append(sec("health", body, [x.id for x in hf], card_ids(hf)))
        ln = next((x for x in chart.facts if x.id.startswith("ziwei.liunian.") and "今年" in x.note), None)
        d = next(x for x in dirs if x.key == "year")
        if ln:
            parts.append(sec("year", f"{ln.label}{ln.value}；{ln.note.replace('・今年', '')}。{tone[d.direction]}。",
                             [ln.id] + d.evidence[1:], card_for("化忌", "化祿")))
    # 擴充包・知識卡（調候、月令格局、紫微格局）：盤上有格局／調候事實，就在總論補一句、引用這些事實與挑到的卡；上面各段不動。
    gj = [x for x in chart.facts if x.group == "格局" or x.id == "bazi.tiaohou"] if chart.system in ("bazi", "ziwei") else []
    gi = next((n for n, s in enumerate(parts) if s.startswith(f"## {titles['overview']}\n")), None)
    if gj and gi is not None:
        gc = [c.id for c in cards if c.id.startswith(("tiaohou.", "geju.", "zwgeju."))
              and any(k and k in x.value + " " + x.note for x in gj for k in c.keywords)]
        if chart.system == "bazi":
            add = ("；".join([f"月令格局為{x.value}（{x.note.split(' → ')[0]}）" for x in gj if x.id == "bazi.pattern"]
                            + [f"調候：{x.note}" for x in gj if x.id == "bazi.tiaohou"])
                   + "。格局與調候的看法見知識卡；調候講寒暖，和扶抑的喜用是兩回事，分開讀。")
        else:
            add = ("盤上有這些格局或星曜組合：" + "、".join(x.value.split("：")[0] if x.label == "格局（三層條件）" else x.id.split(".", 2)[2]
                                                  + ("（另有煞曜條件）" if "煞曜條件" in x.value else "") for x in gj)
                   + "。格局只列成格、加分、破格條件有沒有出現，不判吉凶與上下格；組合的說明見知識卡。")
        merge = lambda line, more: ", ".join(dict.fromkeys([y.strip() for y in line.split(",") if y.strip() not in ("", "無")] + more)) or "無"  # noqa: E731
        parts[gi] = re.sub(r"\n依據：(.*)\n知識卡：(.*)\n$",
                           lambda m: f"\n{add}\n依據：{merge(m.group(1), [x.id for x in gj])}\n知識卡：{merge(m.group(2), gc)}\n", parts[gi])
    return "\n".join(parts)


def _mock_xiaoliuren(chart: ChartData, cmap: dict[str, Card], dirs: list[Direction], sec, tone: dict[str, str]) -> list[str]:
    """小六壬的離線解讀（12-2 加映）：三步落宮、本課吉凶、三宮走勢、問事讀法（知識卡「常見組合」）、宜忌。"""
    f = {x.id: x for x in chart.facts}
    p = chart.payload
    pid = {x["name"]: x["id"] for x in p["palaces"]}
    steps = p["steps"]
    d = {x.key: x for x in dirs}
    month, day = steps[0], steps[1]
    cards = [f"liugong.{pid[s['palace']]}" for s in steps]
    head = f"這一課以{f['xiaoliuren.moment'].value}起課，農曆{f['xiaoliuren.lunar'].value}"
    if not p.get("result"):
        why = "時辰不明，時上不猜，所以這一段不判吉凶"
        out = [sec("overview",
                   f"{head}，時辰不明。月上{month['palace']}、日上{day['palace']}照算，時上沒有落宮。"
                   f"十二時辰候選是{f['xiaoliuren.candidates'].value}，請對照實際時辰再起課。",
                   ["xiaoliuren.moment", "xiaoliuren.lunar", "xiaoliuren.step.month", "xiaoliuren.step.day", "xiaoliuren.candidates"], cards),
               sec("personality",
                   f"目前看得到的是月上{month['palace']}（{month['luck']}）、日上{day['palace']}（{day['luck']}），時上待定。"
                   "讀法是月上看起頭、日上看經過、時上看結果，結果要等時辰確定才知道。",
                   ["xiaoliuren.path", "xiaoliuren.step.month", "xiaoliuren.step.day"], cards)]
        for key in ("career", "love", "wealth", "year"):
            out.append(sec(key, f"{why}；各類事情都要等時上落宮才能查六宮表。", ["xiaoliuren.result", "xiaoliuren.candidates"], []))
        return out

    hour, res, luck = steps[2], p["result"], p["luck"]
    rcard = f"liugong.{pid[res]}"
    combos = {}
    for line in (cmap[rcard].sections.get("常見組合", "") if rcard in cmap else "").splitlines():
        m = re.match(r"-\s*「(.+?)」[：:]\s*(.+)", line.strip())
        if m:
            combos[m.group(1)] = m.group(2).rstrip("。")
    result = f["xiaoliuren.result"]
    out = [sec("overview",
               f"{head}，時辰{f['xiaoliuren.hour'].value.split('（')[0]}。月上{month['palace']}、日上{day['palace']}，時上落在{res}，"
               f"{res}在六宮表屬{luck}（{result.note}）。{tone[d['overview'].direction]}。這一段的方向來自：{d['overview'].reason}。",
               ["xiaoliuren.moment", "xiaoliuren.lunar", "xiaoliuren.hour", "xiaoliuren.step.hour", "xiaoliuren.result"], [rcard]),
           sec("personality",
               f"三宮走勢是{f['xiaoliuren.path'].value}。讀法是月上看起頭、日上看經過、時上看結果："
               f"起頭{month['palace']}（{month['luck']}），經過{day['palace']}（{day['luck']}），結果{hour['palace']}（{hour['luck']}）。"
               f"{tone[d['personality'].direction]}；判定規則：三宮皆吉為吉、三宮皆凶為凶、吉凶互見為平。各宮的意思見知識卡。",
               ["xiaoliuren.path", "xiaoliuren.step.month", "xiaoliuren.step.day", "xiaoliuren.step.hour"], cards)]
    for key, ask in (("career", "問事業"), ("love", "問感情"), ("wealth", "問財")):
        out.append(sec(key,
                       f"{ask}一樣看時上落宮：{res}（{luck}）。{res}的問事讀法：{combos.get(ask, result.note.split('：')[-1])}。"
                       f"{tone[d[key].direction]}。小六壬一課只落一宮，事業、感情、財運同一個吉凶，差別在讀法。",
                       ["xiaoliuren.result", "xiaoliuren.step.hour"], [rcard]))
    adv = f["xiaoliuren.advice"]
    out.append(sec("year",
                   f"時機與宜忌看時上{res}：{adv.value}（{adv.note}）。{tone[d['year'].direction]}。"
                   "小六壬一課只管眼前這件事，不隨年份推算，所以這一段看的是宜忌，不是流年。",
                   ["xiaoliuren.advice", "xiaoliuren.result"], [rcard]))
    return out


# ---------------------------------------------------------------- 主流程
def _prepare(system: str, birth: BirthInput, focus: str | None, today: date | None, school=None):
    from fortune.ziwei.layers import filter_chart
    from fortune.ziwei import star_traits as ST
    chart = ST.add_to(filter_chart(cast(system, birth, today=today, school=school), "liunian"))   # 紫微只疊本命、大限、流年；附星曜特性（2026-12-24）
    cards = select_cards(chart)
    dirs = directions(chart)
    persona = load_persona()
    sp = system_prompt(persona, chart.system, chart_kind(chart), is_minor(chart))
    if chart.system == "ziwei":
        sp = ST.with_rule(sp)
    return chart, cards, dirs, persona, sp, user_prompt(chart, cards, dirs, focus)


def _finish(chart: ChartData, cards: list[Card], dirs: list[Direction], persona: Persona, res: llm.LLMResult,
            focus: str | None = None) -> Reading:
    from fortune.reading.checks import run_checks
    sections = parse_sections(res.text, dirs, chart.system, chart_kind(chart), is_minor(chart))
    r = Reading(system=chart.system, system_zh=chart.system_zh, subject=chart.subject, persona=persona.name,
                sections=sections, disclaimer=persona.disclaimer, raw_text=res.text,
                cost_usd=res.cost_usd, backend=res.backend, model=res.model, byok=res.byok,
                usage={"input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cache_read_tokens": res.cache_read_tokens},
                warnings=chart.warnings)
    if res.truncated:
        r.warnings = r.warnings + [f"模型輸出達 token 上限被截斷（已重試一次），缺漏段落請提高 READING_MAX_TOKENS（目前 {get_settings().reading_max_tokens}）"]
    elif res.retried:
        r.warnings = r.warnings + ["模型第一次輸出被 token 上限截斷，已自動加倍重試成功"]
    r.checks = run_checks(r, chart)
    from fortune.ziwei.health import reminders, wants_health
    if chart.system == "ziwei" and wants_health(focus):       # 完整解讀，或問題和健康／流年有關：一定附上
        r.health = reminders(chart.facts)
    return attach_evidence(r, chart)


def with_situation(r: Reading, situation: str | None) -> Reading:
    from fortune.reading.prompt import clean_situation
    r.situation = clean_situation(situation)
    return r


def _question(system: str, birth: BirthInput, focus: str | None, topic: str | None, question_mode: bool, matter: str | None):
    """問題模式（紫微，2026-12-17）：要走 → (Matter, None)；判斷不出事項 → (None, 提示)；不走 → (None, None)。"""
    if not (question_mode and system == "ziwei" and not topic and (focus or "").strip() and birth.kind in (None, "person", "company")):
        return None, None
    from fortune.reading.question_reading import UNKNOWN_NOTE, classify
    m = classify(focus, birth.kind or "person", matter)
    return (m, None) if m else (None, UNKNOWN_NOTE)


def _note(r: Reading, note: str | None) -> Reading:
    if note:
        r.warnings = [note] + list(r.warnings)
    return r


def make_reading(system: str, birth: BirthInput, *, focus: str | None = None, today: date | None = None, school=None,
                 period: str | None = None, situation: str | None = None, topic: str | None = None,
                 brief: bool = False, question_mode: bool = False, matter: str | None = None,
                 owner: str | None = None) -> tuple[Reading, ChartData]:
    if system == "zizhan":                                    # 紫占（2026-12-17）：問事當下排占盤（fortune/reading/zizhan_reading.py）
        from fortune.reading.zizhan_reading import make as make_zizhan
        return make_zizhan(birth, focus or "", school=school, situation=situation, owner=owner, matter=matter)
    m, note = _question(system, birth, focus, topic, question_mode, matter)
    if m:                                                     # 問題模式：只回答這件事（fortune/reading/question_reading.py）
        from fortune.reading.question_reading import make as make_question
        return make_question(birth, focus, m, period=period, today=today, school=school, situation=situation)
    if note:
        r, c = make_reading(system, birth, focus=focus, today=today, school=school, period=period, situation=situation)
        return _note(r, note), c
    if topic:                                                 # 主題解讀（只寫一個主題）：fortune/reading/topic_reading.py
        from fortune.reading.topic_reading import make_topic_reading
        return make_topic_reading(system, birth, topic, period=period, focus=focus, today=today, school=school, situation=situation, brief=brief)
    if period:                                                # 指定時段（國曆某月或某天）：另一條流程（fortune/reading/period_reading.py）
        from fortune.reading.period_reading import make_period_reading
        return make_period_reading(system, birth, period, focus=focus, school=school, situation=situation)
    from fortune.reading.prompt import situation_block
    chart, cards, dirs, persona, sp, up = _prepare(system, birth, focus, today, school)
    res = llm.complete(sp, up + situation_block(situation), fallback=lambda: mock_reading(chart, cards, dirs, persona, focus))
    return with_situation(_finish(chart, cards, dirs, persona, res, focus), situation), chart


def stream_reading(system: str, birth: BirthInput, *, focus: str | None = None, today: date | None = None, school=None,
                   provider=None, period: str | None = None, situation: str | None = None,
                   topic: str | None = None, brief: bool = False, question_mode: bool = False,
                   matter: str | None = None, owner: str | None = None) -> Iterator[str | tuple[Reading, ChartData]]:
    """逐字 yield 文字；最後 yield (Reading, ChartData)。provider：自帶金鑰時明確傳入（串流跨執行緒，不能靠 contextvar）。"""
    if system == "zizhan":                                    # 紫占（2026-12-17）
        from fortune.reading.zizhan_reading import stream as stream_zizhan
        yield from stream_zizhan(birth, focus or "", school=school, provider=provider, situation=situation, owner=owner, matter=matter)
        return
    m, note = _question(system, birth, focus, topic, question_mode, matter)
    if m:
        from fortune.reading.question_reading import stream as stream_question
        yield from stream_question(birth, focus, m, period=period, today=today, school=school, provider=provider, situation=situation)
        return
    if note:
        for item in stream_reading(system, birth, focus=focus, today=today, school=school, provider=provider, period=period, situation=situation):
            yield (_note(item[0], note), item[1]) if isinstance(item, tuple) else item
        return
    if topic:
        from fortune.reading.topic_reading import stream_topic_reading
        yield from stream_topic_reading(system, birth, topic, period=period, focus=focus, today=today, school=school, provider=provider,
                                        situation=situation, brief=brief)
        return
    if period:
        from fortune.reading.period_reading import stream_period_reading
        yield from stream_period_reading(system, birth, period, focus=focus, school=school, provider=provider, situation=situation)
        return
    from fortune.reading.prompt import situation_block
    chart, cards, dirs, persona, sp, up = _prepare(system, birth, focus, today, school)
    for item in llm.stream(sp, up + situation_block(situation), fallback=lambda: mock_reading(chart, cards, dirs, persona, focus), provider=provider):
        if isinstance(item, llm.LLMResult):
            yield with_situation(_finish(chart, cards, dirs, persona, item, focus), situation), chart
        else:
            yield item
