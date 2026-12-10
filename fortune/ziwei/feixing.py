"""紫微飛星（宮干飛化）：使用者的老師屬占驗派、兼用飛星（2026-12-10 使用者確認）。

- 宮干飛化：每一宮用自己的宮干（五虎遁）照四化表化出祿權科忌，化到哪顆星、那顆星在哪一宮，就是「飛入」哪一宮；
  飛忌入某宮，同時「沖」它的對宮（入＝執著、卡住的地方；沖＝實際被破壞、失去的東西）。
- 前因（飛入）：哪些宮的宮干把祿、忌飛進這一宮。
- 後果（忌轉忌）：忌落在某宮後，再看落點那一宮的宮干把忌飛到哪裡——只追一站（使用者確認）。
- 祿隨忌走：同一宮飛出的祿與忌一起看，好處最後跟著忌走，落到忌的那一宮。
- 暗合宮（六合）：子丑、寅亥、卯戌、辰酉、巳申、午未，檯面下的牽動。
- 大限、流年的宮位沿用本命宮干（使用者確認）：流年某宮在哪個地支，就用那一宮原本的宮干飛。
- 只交給 AI 解釋前因後果，不計入吉平凶分數（使用者確認，日後依驗證日誌再議）。
"""
from __future__ import annotations

from fortune.ziwei import engine as Z

HOW = ("宮干飛化（飛星派）：每一宮用自己的宮干（五虎遁）照四化表化出祿權科忌，化到的星在哪一宮就是飛入哪一宮；"
       "飛忌入某宮也沖它的對宮（入＝執著卡住、沖＝實際受損）。忌轉忌：忌落點那一宮的宮干再飛忌，只追一站。"
       "祿隨忌走：同一宮飛出的祿最後跟著忌走。大限、流年沿用本命宮干。飛化只說明前因後果，不計入吉凶分數。")
HOW_ANHE = "暗合宮（六合）：子丑、寅亥、卯戌、辰酉、巳申、午未兩兩相合，代表檯面下的牽動、私下的人事。"


def anhe(b: int) -> int:
    """地支 index 的六合（暗合）宮：子丑、寅亥、卯戌、辰酉、巳申、午未。"""
    return (1 - b) % 12


def _stars(p) -> set[str]:
    if isinstance(p, dict):
        return set(p["major"] + p["lucky"] + p["unlucky"] + p["other"])
    return set(p.major + p.lucky + p.unlucky + p.other)


def _stem(p) -> str:
    return p["stem"] if isinstance(p, dict) else p.stem


def flies(palaces, b: int, variant: str = "standard") -> list[tuple[str, str, int | None]]:
    """地支 b 那一宮的宮干飛出的四化：[(化X, 星, 落點地支 or None)]。palaces 依地支 index 排（engine 或 payload 皆可）。"""
    where = {s: i for i, p in enumerate(palaces) for s in _stars(p)}
    return [(h, s, where.get(s)) for s, h in zip(Z.sihua_for(_stem(palaces[b]), variant), Z.HUA_NAMES)]


def target(palaces, b: int, hua: str, variant: str = "standard") -> int | None:
    return next((t for h, _, t in flies(palaces, b, variant) if h == hua), None)


def fly_map(palaces, variant: str = "standard") -> dict[int, dict[str, int | None]]:
    """每一宮（地支）→ {化祿: 落點地支, …}。"""
    return {b: {h: t for h, _, t in flies(palaces, b, variant)} for b in range(12)}


def palace_facts(c, variant: str, Fact) -> list:
    """本命十二宮的飛化事實：ziwei.feihua.{宮}（飛出、忌轉忌、祿隨忌走）與 ziwei.feiru.{宮}（被哪些宮飛祿、飛忌進來）。"""
    pal = c.palaces
    name = lambda b: pal[b].name   # noqa: E731
    fm = fly_map(pal, variant)
    out = []
    for pname in Z.PALACE_NAMES:
        b = next(i for i, p in enumerate(pal) if p.name == pname)
        parts, notes = [], []
        for h, s, t in flies(pal, b, variant):
            if t is None:
                parts.append(f"{h[-1]}→（{s}不在盤上）")
                continue
            dest = "本宮（自化）" if t == b else name(t)
            parts.append(f"{h[-1]}→{dest}" + (f"（沖{name((t + 6) % 12)}）" if h == "化忌" else ""))
            notes.append(f"{s}{h}在{name(t)}")
        tj = fm[b]["化忌"]
        if tj is not None and tj != b:
            t2 = fm[tj]["化忌"]
            if t2 is not None:
                s2 = next(s for h, s, _ in flies(pal, tj, variant) if h == "化忌")
                notes.append(f"忌轉忌：忌落{name(tj)}，{name(tj)}宮干{pal[tj].stem}再飛{s2}化忌入{'本宮（自化）' if t2 == tj else name(t2)}"
                             f"（沖{name((t2 + 6) % 12)}）＝這件事最後的落點")
        tl = fm[b]["化祿"]
        if tl is not None and tj is not None and tl != tj:
            notes.append(f"祿隨忌走：祿入{name(tl)}，最後跟著忌落到{name(tj)}")
        out.append(Fact(id=f"ziwei.feihua.{pname}", group="飛化", label=f"{pname}（{pal[b].stem}干）飛化",
                        value="、".join(parts), note="；".join(notes), how=HOW))
    for pname in Z.PALACE_NAMES:
        b = next(i for i, p in enumerate(pal) if p.name == pname)
        got = [f"{name(src)}飛{h[-1]}入" for src in range(12) for h in ("化祿", "化忌") if src != b and fm[src][h] == b]
        if got:
            out.append(Fact(id=f"ziwei.feiru.{pname}", group="飛化", label=f"{pname}的來因（飛入）",
                            value="、".join(got), note="誰把祿、忌飛進這一宮＝這一宮的事由哪裡引起", how=HOW))
    return out


def overlay_feiji(c, cur, year: int, variant: str) -> tuple[str, str]:
    """流年十二宮各自的宮干飛忌（沿用本命宮干），寫成流年＝大限＝本命；以及流年化忌疊、沖生年忌與大限忌。"""
    pal = c.palaces
    yb = (year - 4) % 12
    dl = Z.BRANCHES.index(cur.branch) if cur else None
    nm = lambda life, b: Z.PALACE_NAMES[(life - b) % 12]   # noqa: E731

    def where(b: int) -> str:
        return f"流年{nm(yb, b)}" + (f"＝大限{nm(dl, b)}" if dl is not None else "") + f"＝本命{pal[b].name}"

    fm = fly_map(pal, variant)
    lines = []
    for k, pname in enumerate(Z.PALACE_NAMES):
        b = (yb - k) % 12
        t = fm[b]["化忌"]
        if t is not None:
            lines.append(f"流年{pname}（{pal[b].stem}干）飛忌入{'本宮（自化）' if t == b else where(t)}")
    star_b = {s: i for i, p in enumerate(pal) for s in _stars(p)}
    ji = {"流年": star_b.get(Z.sihua_for(Z.STEMS[(year - 4) % 10], variant)[3])}
    ji["生年"] = star_b.get(Z.sihua_for(Z.STEMS[(c.lunar["year"] - 4) % 10], variant)[3])
    if cur:
        ji["大限"] = star_b.get(Z.sihua_for(cur.stem, variant)[3])
    hit = []
    if ji["流年"] is not None:
        for other in ("大限", "生年"):
            if ji.get(other) is None:
                continue
            if ji[other] == ji["流年"]:
                hit.append(f"流年忌疊{other}忌（同在{where(ji['流年'])}）")
            elif (ji[other] + 6) % 12 == ji["流年"]:
                hit.append(f"流年忌沖{other}忌（流年忌在{where(ji['流年'])}，{other}忌在對宮）")
    return "；".join(lines), "；".join(hit) or "流年忌沒有疊或沖大限忌、生年忌"
