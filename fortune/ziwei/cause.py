"""問題模式的主因排序與強弱（使用者 2026-12-17 同意的計畫：權重流年 3、大限 2、本命 1，雜曜也算）。

只看一件事的主看宮位，在本命、大限、流年三層各自的同名宮（例如流年官祿宮）上，列出影響它的因素並打分：
- 化忌直接進來 3、化忌打對宮（沖）2、別的宮宮干飛忌進來 2、這一宮宮干自化忌 2、六煞每顆 1、
  大限＋流年雙羊陀落在這一宮的線上 2、化忌和煞星同宮再加 1、壓力類雜曜每顆 0.5。
- 推力另外算，不和壓力抵銷（跡象同時存在不抵銷）：化祿進來 3、化權或化科進來 2、別的宮宮干飛祿進來 2、助力類雜曜每顆 0.5。
- 乘上層的權重：取「來源層」與「所在層」較晚的那一層（流年 3、大限 2、本命 1）。
  本命四化落在本命宮位（兩邊都是本命）標成「天生傾向」，不拿來當這次事件的主因。
- 同一個因素在不同層的同名宮剛好同一格時只算一次（取分數高的）。
主因：壓力分數最高的一條；第二條分數達第一條的八成才列，最多兩條。強弱照壓力總分、推力總分分三級（分界見 LEVELS）。
"""
from __future__ import annotations

from dataclasses import dataclass

from fortune.ziwei import engine as Z
from fortune.ziwei import feixing as FX
from fortune.ziwei import minor as MN

HOW = ("問題主因（使用者 2026-12-17 定版）：看主看宮位在本命、大限、流年三層的同名宮，化忌直接進來 3 分、化忌沖 2、"
       "別宮飛忌進來 2、自化忌 2、六煞每顆 1、雙羊陀 2、忌煞同宮加 1、壓力類雜曜 0.5；推力另算（化祿 3、化權化科 2、飛祿 2、助力類雜曜 0.5），"
       "不和壓力抵銷；乘層權重流年 3、大限 2、本命 1。分數最高的是主因（第二名達八成才列，最多兩條）；"
       "強弱照總分：壓力 32 分以上強、19 分以上中，推力 30 分以上強、16.5 分以上中，其餘弱（1000 張合成盤約四分之一強、三分之一弱）。")
WEIGHT = {"本命": 1, "大限": 2, "流年": 3}
RANK = {"本命": 0, "大限": 1, "流年": 2}
SIX_SHA = ("擎羊", "陀羅", "火星", "鈴星", "地空", "地劫")
# 雜曜分類（使用者 2026-12-17 確認）：壓力類、助力類；沒列的（華蓋、咸池、天姚）是中性，不計分
MINOR_BAD = ("天刑", "陰煞", "蜚廉", "破碎", "天哭", "天虛", "孤辰", "寡宿", "天空", "旬空", "截空", "天傷", "天使", "天月")
MINOR_GOOD = ("天官", "天福", "天廚", "解神", "年解", "天德", "月德", "天巫", "恩光", "天貴", "三台", "八座", "台輔", "封誥",
              "龍池", "鳳閣", "天才", "天壽")
# 強弱分界（總分 ≥ 強、≥ 中，其餘弱）：1000 張合成盤的分佈，使用者 2026-12-17 確認
LEVELS = {"壓力": (32.0, 19.0), "推力": (30.0, 16.5)}   # 約前 25%＝強、中間 42%＝中、後 33%＝弱


@dataclass
class Item:
    side: str          # 壓力／推力
    score: float       # 已乘權重
    layer: str         # 本命／大限／流年（取較晚的一層）
    text: str          # 依據（術語，給查核用）
    source: str        # 從哪裡來（哪一宮、哪個人事；寫起因用）
    born: bool = False  # 天生傾向（本命四化、本命星落在本命宮）
    ev: str = ""        # 事件對照用：四化進主看宮位＝入、化忌沖＝沖（fortune/ziwei/events.py）
    hua: str = ""       # 是哪一種化（化祿／化權／化科／化忌），查事件對照用


def level(side: str, total: float, levels: dict | None = None) -> str:
    hi, mid = (levels or LEVELS)[side]
    return "強" if total >= hi else "中" if total >= mid else "弱" if total > 0 else "無"


def _name(life: int, b: int) -> str:
    return Z.PALACE_NAMES[(life - b) % 12]


def score(c, cur, year: int | None, main: str, variant: str = "standard", divination: bool = False,
          levels: dict | None = None) -> dict:
    """c＝本命盤，cur＝目前大限宮（可 None），year＝流年（農曆年，可 None），main＝主看宮位名。
    divination＝紫占（2026-12-17）：c 是問事當下排的占盤，只有一層；盤上的四化就是這件事，不標「天生傾向」，文字寫「占盤」。
    levels：強弱分界（紫占用 fortune/ziwei/zizhan.py 的 LEVELS）。"""
    base = "占盤" if divination else "本命"
    at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    life0 = Z.BRANCHES.index(c.palace("命宮").branch)
    k = Z.PALACE_NAMES.index(main)
    layers = [("本命", life0)]
    if cur is not None:
        layers.append(("大限", Z.BRANCHES.index(cur.branch)))
    if year is not None:
        layers.append(("流年", (year - 4) % 12))
    target = {L: (life - k) % 12 for L, life in layers}
    life_of = dict(layers)
    star_b = {s: b for b, p in at.items() for s in p.major + p.lucky + p.unlucky + p.other}

    # 各層四化的落點：[(來源層, 星, 化X, 落點地支)]
    hua: list[tuple[str, str, str, int]] = [("本命", s, h, b) for b, p in at.items() for s, h in p.hua.items()]
    if cur is not None:
        hua += [("大限", s, h, star_b[s]) for s, h in zip(Z.sihua_for(cur.stem, variant), Z.HUA_NAMES) if s in star_b]
    if year is not None:
        ys = Z.STEMS[(year - 4) % 10]
        hua += [("流年", s, h, star_b[s]) for s, h in zip(Z.sihua_for(ys, variant), Z.HUA_NAMES) if s in star_b]

    best: dict[tuple, Item] = {}

    def add(key, item: Item):
        if key not in best or item.score > best[key].score:
            best[key] = item

    def later(a: str, b: str) -> str:
        return a if RANK[a] >= RANK[b] else b

    def where(T: str, b: int) -> str:
        n = _name(life_of[T], b)
        return n if T == "本命" else f"{T}{n}（本命{at[b].name}）"

    fly = FX.fly_map(c.palaces, variant)
    from fortune.ziwei.shaji import _yang_tuo
    for T, t in target.items():
        opp = (t + 6) % 12
        here = where(T, t)
        sha_here = [s for s in at[t].unlucky if s in SIX_SHA]
        ji_here = False
        for S, s, h, b in hua:
            if RANK[S] > RANK[T]:
                continue
            L = later(S, T)
            w = WEIGHT[L]
            born = S == T == "本命" and not divination
            src = ("占盤" if divination else "本命（生年）") if S == "本命" else S
            env = {"本命": "問事當下的四化" if divination else "天生帶的（生年四化）" + ("" if T == "本命" else "，這段時間被踩到"),
                   "大限": "這十年的大環境", "流年": "這一年的大環境"}[S]
            if b == t:
                if h == "化忌":
                    ji_here = True
                    add(("hua", S, s, h), Item("壓力", 3 * w, L, f"{src}{s}化忌入{here}", env, born, "入", "化忌"))
                else:
                    add(("hua", S, s, h), Item("推力", (3 if h == "化祿" else 2) * w, L, f"{src}{s}{h}入{here}", env, born, "入", h))
            elif b == opp and h == "化忌":
                add(("hua", S, s, h), Item("壓力", 2 * w, L, f"{src}{s}化忌入{where(T, opp)}，沖{here}",
                                           f"對宮{_name(life_of[T], opp)}的人事", born, "沖", "化忌"))
        w = WEIGHT[T]
        for x, m in fly.items():
            for h, side, pts in (("化忌", "壓力", 2), ("化祿", "推力", 2)):
                if m.get(h) != t:
                    continue
                fs = Z.sihua_for(at[x].stem, variant)[Z.HUA_NAMES.index(h)]   # 飛出來的是哪顆星（2026-12-24 星曜特性要用）
                if x == t:
                    if h == "化忌":
                        add(("fly", x, h, t), Item("壓力", pts * w, T, f"{here}宮干自化忌（{fs}化忌）", "自己的做法、心態", ev="入", hua="化忌"))
                else:
                    add(("fly", x, h, t), Item(side, pts * w, T, f"{where(T, x)}（{at[x].stem}干）飛{h[-1]}入{here}（{fs}{h}）",
                                                f"{_name(life_of[T], x)}的人事", ev="入", hua=h))
        for s in sha_here:
            add(("sha", "本命", s), Item("壓力", 1 * w, T, f"{base}{s}在{here}", f"{s}：衝突、拖延或破耗"))
        for S in ("大限", "流年"):
            if S not in target or RANK[S] > RANK[T]:
                continue
            stem = cur.stem if S == "大限" else Z.STEMS[(year - 4) % 10]
            for s, b in zip(("擎羊", "陀羅"), _yang_tuo(stem)):
                if b == t:
                    sha_here.append(s)
                    add(("sha", S, s), Item("壓力", 1 * WEIGHT[later(S, T)], later(S, T), f"{S}{s}在{here}",
                                            f"{s}：衝突、拖延"))
        if ji_here and sha_here:
            add(("combo", T), Item("壓力", 1 * w, T, f"{here}化忌與煞星同宮", "化忌加煞星，壓力加重"))
        for s in MN.shown(at[t].minor):
            if s in MINOR_BAD:
                add(("minor", s), Item("壓力", 0.5 * w, T, f"雜曜{s}在{here}", f"{s}的影響"))
            elif s in MINOR_GOOD:
                add(("minor", s), Item("推力", 0.5 * w, T, f"雜曜{s}在{here}", f"{s}的助力"))
    if "大限" in target and "流年" in target:
        t, opp = target["流年"], (target["流年"] + 6) % 12
        dy, ly = _yang_tuo(cur.stem)[0], _yang_tuo(Z.STEMS[(year - 4) % 10])[0]
        if dy in (t, opp) and ly in (t, opp):
            add(("double",), Item("壓力", 2 * 3, "流年", f"大限、流年雙羊陀落在{where('流年', t)}這條線", "壓力疊在一起"))

    items = sorted(best.values(), key=lambda i: -i.score)
    total = {side: sum(i.score for i in items if i.side == side) for side in ("壓力", "推力")}
    neg = [i for i in items if i.side == "壓力" and not i.born] or [i for i in items if i.side == "壓力"]
    main_causes = neg[:1] + [i for i in neg[1:2] if i.score >= 0.8 * neg[0].score]
    pos = [i for i in items if i.side == "推力" and not i.born] or [i for i in items if i.side == "推力"]
    return {"items": items, "total": total, "causes": main_causes, "push": pos[:1],
            "level": {side: level(side, total[side], levels) for side in total}, "target": target}
