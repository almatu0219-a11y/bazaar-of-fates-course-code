"""知識卡倉庫 — 讀 cards/*.md，依命盤事實挑出相關的卡（5-1、5-2）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import yaml

from fortune.chart import ChartData
from fortune.config import get_settings


@dataclass
class Card:
    id: str
    name: str
    type: str
    system: str
    keywords: list[str]
    source: str
    body: str                       # frontmatter 之後的 Markdown
    sections: dict[str, str] = field(default_factory=dict)   # 意義/正面/負面/常見組合/出處
    kind: str = ""                  # 空＝通用；company＝只給公司命盤用（qiye. 卡）
    # 「宮位」欄（十二宮作用，雜曜卡才有）：挑卡時填這顆星在本盤落的宮，brief 只給那幾宮的那一行（使用者 2026-12-11 選 A）；
    # None＝沒有指定盤（例如對話查名詞），十二宮整張給
    where: tuple[str, ...] | None = None

    def palace_rows(self) -> list[str]:
        """「宮位」欄的每一行（「命宮：…」）；沒有這欄回空。"""
        return [ln.strip().lstrip("-").strip() for ln in self.sections.get("宮位", "").splitlines() if "：" in ln]

    def brief(self) -> str:
        """給 AI 讀的精簡版：意義＋正面＋負面＋常見組合＋實務提醒；雜曜卡另加本盤所在宮的十二宮作用。"""
        parts = [f"【{self.id}】{self.name}（{self.type}）"]
        for k in ("意義", "正面", "負面", "常見組合", "實務提醒"):
            if k in self.sections:
                parts.append(f"{k}：{self.sections[k].strip()}")
                if k == "意義" and (rows := self.palace_rows()) and self.type in ("主星", "煞星"):
                    # 主星、煞星卡的入十二宮（讀書與課堂筆記整理，2026-12-16）：本命看態度與傾向，只給本盤這顆星所在的宮
                    if self.where is None:
                        parts.append("入十二宮（本命看態度與傾向）：" + "；".join(rows))
                    elif picked := [r for r in rows if r.split("：", 1)[0] in self.where]:
                        parts.append("本盤這顆星所在宮的意思（只看這一宮，本命看態度與傾向）：" + "；".join(picked))
                elif k == "意義" and rows:
                    if self.where is None:
                        parts.append("十二宮作用（C 級事件映射）：" + "；".join(rows))
                    elif picked := [r for r in rows if r.split("：", 1)[0] in self.where]:
                        parts.append("本盤所在宮的作用（C 級事件映射，只看這一宮）：" + "；".join(picked))
        return "\n".join(parts)

    def as_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "type": self.type, "system": self.system,
                "keywords": self.keywords, "source": self.source, "sections": self.sections, "body": self.body}


_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.S)


def parse_card(path: Path) -> Card:
    text = path.read_text(encoding="utf-8")
    m = _FM.match(text)
    if not m:
        raise ValueError(f"{path.name}: 缺少 frontmatter")
    meta = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)
    sections: dict[str, str] = {}
    for sec in re.split(r"^## ", body, flags=re.M)[1:]:
        title, _, content = sec.partition("\n")
        sections[title.strip()] = content.strip()
    kws = meta.get("keywords") or [meta.get("name", "")]
    return Card(id=str(meta["id"]), name=str(meta.get("name", "")), type=str(meta.get("type", "")),
                system=str(meta.get("system", "")), keywords=[str(k) for k in kws],
                source=str(meta.get("source", "")), body=body, sections=sections, kind=str(meta.get("kind") or ""))


@lru_cache
def load_cards(cards_dir: str | None = None) -> dict[str, Card]:
    d = Path(cards_dir) if cards_dir else get_settings().cards_dir
    cards: dict[str, Card] = {}
    for p in sorted(d.glob("*.md")):
        c = parse_card(p)
        cards[c.id] = c
    return cards


def get_card(card_id: str) -> Card | None:
    return load_cards().get(card_id)


def select_cards(chart: ChartData, limit: int = 30) -> list[Card]:
    """依命盤事實的 value/note 裡出現的關鍵字，挑出這張盤用得到的卡。
    八字：十神與旺衰；紫微：命宮／夫妻／官祿／財帛／遷移／福德的主星、吉煞、四化、自化，以及來因宮。"""
    company = (chart.birth or {}).get("kind") == "company"
    # 公司專用卡（kind: company）只給公司盤；個人盤挑卡的結果跟原本一樣
    cards = [c for c in load_cards().values() if c.system == chart.system and (not c.kind or (company and c.kind == "company"))]
    if company and chart.system == "ziwei":
        # 公司紫微：宮位改用公司對照卡（qiye.gong.），個人宮位卡（兄弟＝手足等）不給；疊宮讀法卡照舊
        cards = [c for c in cards if not c.id.startswith("gong.") or c.id == "gong.diegong"]
    if chart.system == "bazi":
        text = " ".join(f.value + " " + f.note for f in chart.facts
                        if (f.group in ("十神", "旺衰", "神煞") and f.id != "bazi.gods.absent") or f.id in ("bazi.dayun.current", "bazi.liunian.current")
                        or f.id.startswith("bazi.liunian.") or f.id in ("bazi.changsheng.day", "bazi.changsheng.month"))
    elif chart.system == "meihua":           # 梅花：體用、互變、流年的生剋關係，加上盤上出現的八卦（體、用、互、變）
        text = " ".join(f.label + " " + f.value + " " + f.note for f in chart.facts if f.group in ("卦", "體用", "流年"))
    elif chart.system == "xiaoliuren":
        # 小六壬：只挑三步實際落到的宮（月上、日上、時上），數的過程經過的宮不算
        text = " ".join(f.value for f in chart.facts if f.id.startswith("xiaoliuren.step."))
    elif chart.system == "liuren":
        # 大六壬：課體（九宗門）、四課與三傳乘的天將、三傳的六親；十二天將全表不算（不然十二張卡全進來）
        text = " ".join(f.value + " " + f.note for f in chart.facts
                        if f.id == "liuren.kind" or f.id.startswith(("liuren.ke.", "liuren.chuan.")) or f.id == "liuren.guiren")
    else:
        keys = ("ziwei.palace.命宮", "ziwei.palace.夫妻宮", "ziwei.palace.官祿宮", "ziwei.palace.財帛宮",
                "ziwei.palace.遷移宮", "ziwei.palace.福德宮", "ziwei.daxian.current", "ziwei.body_palace", "ziwei.laiyin_palace")
        text = " ".join(f.value + " " + f.note for f in chart.facts
                        if f.id in keys or f.group in ("四化", "自化") or f.id.startswith("ziwei.liunian."))
        text += " 命宮 夫妻宮 官祿宮 財帛宮 遷移宮 福德宮"
        if company:                              # 公司盤：十二宮都帶上公司對照卡（qiye.gong.），解讀時換成公司的意思
            text += " 兄弟宮 子女宮 疾厄宮 交友宮 田宅宮 父母宮"
        if any(f.group == "疊宮" for f in chart.facts):
            text += " 疊宮"                      # 有疊宮事實就帶上「疊宮讀法」卡（gong.diegong）
        if any(f.id == "ziwei.laiyin_palace" for f in chart.facts):
            text += " 來因宮"                    # 來因宮落在哪一宮（例「在交友宮（庚辰）」）也一起挑進來
    # 健康卡（jk.*）不走關鍵字：只看健康事實（ziwei.health.*）用到哪些星與組合，另加名額
    health_ids = []
    if chart.system == "ziwei" and not company:
        from fortune.ziwei.health import card_ids
        health_ids = card_ids(chart.facts)
    cards = [c for c in cards if not c.id.startswith("jk.")]
    hits: list[tuple[int, Card]] = []
    # 雜曜卡（zaiyao.）另加名額、排在最後：盤面事實寫了「雜曜 某星」才挑，不擠掉原本的卡
    # 祿存、天馬卡（fuxing.）同樣另加名額
    zaiyao = [c for c in cards if c.id.startswith(("zaiyao.", "fuxing.")) and any(k in text for k in c.keywords)]
    cards = [c for c in cards if not c.id.startswith(("zaiyao.", "fuxing."))]
    for c in cards:
        n = sum(text.count(k) for k in c.keywords if k)
        if n:
            hits.append((n, c))
    # 擴充包・知識卡（調候、月令格局、紫微格局）：另看「格局」組與 bazi.tiaohou 事實，命中的 tiaohou.／geju.／zwgeju. 卡
    # 排在最前面、另外加名額（不佔 limit，不擠掉原本的卡）；上面十神、主星等卡的計分不變。
    addon = (("tiaohou.", "geju.", "zwgeju."),
             " ".join(f.value + " " + f.note for f in chart.facts if f.group == "格局" or f.id == "bazi.tiaohou"))
    for c in cards:
        if c.id.startswith(addon[0]) and all(c is not h for _, h in hits) and any(k and k in addon[1] for k in c.keywords):
            hits.append((1, c))
    extra = lambda c: c.id.startswith(addon[0]) or c.kind == "company" or c.id == "gong.diegong"   # noqa: E731 — 擴充包、公司卡、疊宮卡：排最前、另加名額
    hits = [(n + (500 if c.id == "gong.diegong" else 1000) if extra(c) else n, c) for n, c in hits]   # 疊宮卡排在擴充包之後
    limit += sum(1 for _, c in hits if extra(c))
    hits.sort(key=lambda x: -x[0])
    allc = load_cards()
    if chart.system == "ziwei":                  # 雜曜卡：記下這顆星在本盤落在哪幾宮（brief 只給那一宮的十二宮作用）
        zaiyao = [replace(c, where=_star_palaces(chart, c.keywords)) if c.palace_rows() else c for c in zaiyao]
        hits = [(n, replace(c, where=_star_palaces(chart, c.keywords)) if c.id.startswith("star.") and c.palace_rows() else c)
                for n, c in hits]                # 主星卡同樣只給本盤所在宮那一行（2026-12-16）
    return [c for _, c in hits[:limit]] + zaiyao + [allc[i] for i in health_ids if i in allc]


def _star_palaces(chart: ChartData, stars: list[str]) -> tuple[str, ...]:
    """星曜在本盤落的宮名（依 payload 十二宮；沒有 payload 時看宮位事實 note 的「雜曜 …」）。"""
    pals = (chart.payload or {}).get("palaces") or []
    if pals:
        return tuple(p["name"] for p in pals
                     if any(s in (p.get("minor") or []) + (p.get("adjective_stars") or []) + (p.get("major") or []) + (p.get("lucky") or [])
                            + (p.get("unlucky") or []) + (p.get("other") or []) for s in stars))
    return tuple(f.id.split(".", 2)[2] for f in chart.facts
                 if f.id.startswith("ziwei.palace.") and any(s in (f.note or "") for s in stars))
