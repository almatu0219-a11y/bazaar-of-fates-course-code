"""紫微格局掃描（位置條件）：使用者 2026-12-11 要求從舊工具「星序 v14」搬過來，用 Python 重寫並套用本站流派。

- 只列「位置條件符合」，不判成格、上下格或吉凶（使用者：整個系統不判吉凶）。
- 星位、四化照本站排盤（流派四化表）；日月亮度照本站日月亮度表（日月並明／反背已由 brightness.py 給，這裡不重複）。
- 七類：夾宮（七組＋羊陀夾忌；忌夾另由 jiji 依年份算）、府相朝垣、日月（同宮、日麗中天、月朗天門）、煞星制化候選（同宮）、
  三奇嘉會、馬頭帶箭／雄宿朝元、空亡破庫候選。條件照星序 v14 README 第 06、07 節（較窄的寫法）。
"""
from __future__ import annotations

from fortune.ziwei import engine as Z

HOW = ("格局掃描（位置條件）：只檢查明列的星曜位置條件是否符合，不判成格、上下格與吉凶；"
       "完整成格還要合看主星、亮度、制化與其他條件。條件取自舊工具星序 v14 的整理，星位、四化照本站流派。")

JIA_PAIRS = [("左輔", "右弼", "輔弼夾"), ("文昌", "文曲", "昌曲夾"), ("天魁", "天鉞", "魁鉞夾"), ("擎羊", "陀羅", "羊陀夾"),
             ("火星", "鈴星", "火鈴夾"), ("地空", "地劫", "空劫夾"), ("太陽", "太陰", "日月夾")]
ZHIHUA = [("天府", ("擎羊", "陀羅", "火星", "鈴星")), ("紫微", ("火星", "鈴星")), ("貪狼", ("火星", "鈴星"))]
from fortune.ziwei.minor import CARD_STARS
# 空曜：星序另有天空、旬空、截路、空亡；本站規則是沒有知識卡的雜曜只畫在盤上、不給 AI，所以只取有卡的（補卡後自動加入）
KONG = ["地空", "地劫"] + [k for k in ("天空", "旬空", "截路", "空亡") if k in CARD_STARS]
MU = {"辰", "戌", "丑", "未"}


def _stars(p) -> set[str]:
    return set(p.major + p.lucky + p.unlucky + p.other + list(getattr(p, "minor", []) or []))


def _where(pal, star: str) -> int | None:
    hits = [b for b, p in enumerate(pal) if star in _stars(p)]
    return hits[0] if len(hits) == 1 else None


def _sizheng(b: int) -> list[int]:
    return [b, (b + 6) % 12, (b + 4) % 12, (b + 8) % 12]


def scan(c, *, year_stem: str, variant: str = "standard") -> list[dict]:
    """本命格局：回傳 [{id, name, palace, value, note}]。"""
    pal = c.palaces
    nm = lambda b: pal[b].name   # noqa: E731
    life = next(b for b, p in enumerate(pal) if p.name == "命宮")
    out: list[dict] = []

    # 1. 夾宮：兩顆星各在本宮前後一格（兩側互換也算）
    for b, p in enumerate(pal):
        l, r = _stars(pal[(b - 1) % 12]), _stars(pal[(b + 1) % 12])
        got = [name for a, bb, name in JIA_PAIRS if (a in l and bb in r) or (bb in l and a in r)]
        if "羊陀夾" in got and any(h == "化忌" for h in p.hua.values()):
            got.append("羊陀夾忌")
        if got:
            out.append({"id": f"jia.{p.name}", "name": "夾宮", "palace": p.name, "value": "、".join(got),
                        "note": f"前後兩鄰宮：{nm((b - 1) % 12)}（{pal[(b - 1) % 12].branch}）、{nm((b + 1) % 12)}（{pal[(b + 1) % 12].branch}）；同在一側、三合或對宮不算相夾"})

    # 2. 府相朝垣：天府、天相分居命宮四正（第一層）；天府在官祿、天相在財帛（第二層，作者正文的方向）
    fu, xiang = _where(pal, "天府"), _where(pal, "天相")
    if fu is not None and xiang is not None and fu != xiang and fu in _sizheng(life) and xiang in _sizheng(life):
        second = nm(fu) == "官祿宮" and nm(xiang) == "財帛宮"
        out.append({"id": "fuxiang", "name": "府相朝垣" if second else "府相之會", "palace": "命宮",
                    "value": f"天府在{nm(fu)}、天相在{nm(xiang)}，都在命宮三方四正" + ("；方向符合「府相朝垣」（府在官祿、相在財帛）" if second else ""),
                    "note": "第一層：府相分居命宮四正即為會照；第二層「朝垣」要天府在官祿、天相在財帛。命無主星、命坐寅申等古注條件未列入"})

    # 3. 日月（並明／反背另由亮度表事實給）
    sun, moon = _where(pal, "太陽"), _where(pal, "太陰")
    if sun is not None and sun == moon and pal[sun].branch in ("丑", "未"):
        out.append({"id": "riyue.tonggong", "name": "日月同宮", "palace": nm(sun), "value": f"太陽、太陰同在{pal[sun].branch}宮（{nm(sun)}）",
                    "note": "只看位置，不要求在命宮"})
    lp = pal[life]
    if lp.branch == "午" and lp.major == ["太陽"]:
        out.append({"id": "riyue.zhongtian", "name": "日麗中天", "palace": "命宮", "value": "命宮在午，太陽是唯一主星", "note": "又稱金燦光輝；日生夜生等條件未列入"})
    if lp.branch == "亥" and "太陰" in lp.major:
        out.append({"id": "riyue.tianmen", "name": "月朗天門", "palace": "命宮", "value": "太陰在亥守命宮", "note": "只守身宮不算；月相、生時等條件未列入"})

    # 4. 煞星制化候選：明列配對、限同宮
    for b, p in enumerate(pal):
        s = _stars(p)
        pairs = [f"{m}遇{'、'.join(x for x in shas if x in s)}" for m, shas in ZHIHUA if m in p.major and any(x in s for x in shas)]
        if pairs:
            out.append({"id": f"zhihua.{p.name}", "name": "煞星制化候選", "palace": p.name, "value": "；".join(pairs) + "（同宮）",
                        "note": "古籍明列的主星制煞配對，限同宮；廟旺、輔弼吉曜、年干等完整制化條件未列入，不代表已制化"})

    # 5. 三奇嘉會：生年祿權科都在命宮三方四正（可同宮）
    sheng = {h: next((b for b, p in enumerate(pal) if h in p.hua.values()), None) for h in ("化祿", "化權", "化科")}
    if all(v is not None for v in sheng.values()) and all(v in _sizheng(life) for v in sheng.values()):
        out.append({"id": "sanqi", "name": "三奇嘉會", "palace": "命宮",
                    "value": "生年" + "、".join(f"{h}在{nm(v)}" for h, v in sheng.items()) + "，都在命宮三方四正",
                    "note": "只用生年祿權科（祿存不能代替化祿，不混用飛化、大限、流年）；化忌落點、亮度等條件未列入"})

    # 6. 馬頭帶箭（命宮午＋擎羊同宮，兩支）／雄宿朝元（廉貞守命，兩說並列）
    opp = (life + 6) % 12
    if lp.branch == "午" and "擎羊" in _stars(lp):
        mo, cl = set(lp.major), lambda xs: all(_where(pal, x) is not None and _where(pal, x) not in (life, opp) for x in xs)   # noqa: E731
        if year_stem == "丙" and mo == {"天同", "太陰"} and not pal[opp].major and cl(["火星", "鈴星", "地空", "地劫"]):
            out.append({"id": "matou.tongyin", "name": "馬頭帶箭（同陰丙年）", "palace": "命宮",
                        "value": "丙年生，命宮午有天同、太陰與擎羊，對宮無主星，火鈴空劫不在命遷", "note": "馬頭指午宮，不要求天馬"})
        if year_stem == "戊" and mo == {"貪狼"} and "紫微" in pal[opp].major and cl(["地空", "地劫"]):
            out.append({"id": "matou.tanlang", "name": "馬頭帶箭（貪狼戊年）", "palace": "命宮",
                        "value": "戊年生，命宮午只有貪狼與擎羊，紫微在對宮，空劫不在命遷", "note": "馬頭指午宮，不要求天馬"})
    if "廉貞" in lp.major and _where(pal, "廉貞") == life:
        versions = [v for v, br in (("現代說法：寅或申", ("寅", "申")), ("古文：申或未", ("申", "未"))) if lp.branch in br]
        if versions:
            out.append({"id": "xiongsu", "name": "雄宿朝元", "palace": "命宮", "value": f"廉貞守命在{lp.branch}（符合{'、'.join(versions)}）",
                        "note": "兩說並列不合併；無煞會吉等完整條件未列入"})

    # 7. 空亡破庫候選：本命田宅、天府落宮、四墓宮，同宮有空曜才列
    cands: dict[int, list[str]] = {}
    tian = next(b for b, p in enumerate(pal) if p.name == "田宅宮")
    cands.setdefault(tian, []).append("本命田宅")
    if fu is not None:
        cands.setdefault(fu, []).append("天府落宮")
    for b, p in enumerate(pal):
        if p.branch in MU:
            cands.setdefault(b, []).append("四墓")
    for b in sorted(cands):
        same = [k for k in KONG if k in _stars(pal[b])]
        if same:
            around = sorted({k for x in _sizheng(b)[1:] for k in KONG if k in _stars(pal[x])} - set(same), key=KONG.index)
            out.append({"id": f"kongku.{pal[b].name}", "name": "空亡破庫候選", "palace": pal[b].name,
                        "value": f"{pal[b].name}（{pal[b].branch}，{'、'.join(cands[b])}）同宮有{'、'.join(same)}" + (f"；三方四正另有{'、'.join(around)}" if around else ""),
                        "note": "只列庫位與空曜位置；祿填空庫、破庫等完整判斷未做，看到空曜不等於破財"})
    return out


def facts(c, *, year_stem: str, variant: str, Fact) -> list:
    """本命格局（不含時間忌）：ziwei.pattern.*，跟本命事實一起給（大限組、流年組）。"""
    return [Fact(id=f"ziwei.pattern.{x['id']}", group="格局（位置）", label=f"{x['name']}（{x['palace']}）", value=x["value"],
                 note=x["note"] + "。只是位置條件，未判成格與吉凶", how=HOW)
            for x in scan(c, year_stem=year_stem, variant=variant)]


def jiji(c, ji_sources: dict[str, str]) -> list[dict]:
    """忌夾：ji_sources {"生年": 星, "大限": 星, "流年": 星} 的化忌星分在某宮前後兩鄰宮（兩側都要有）。"""
    pal = c.palaces
    out = []
    for b, p in enumerate(pal):
        lb, rb = (b - 1) % 12, (b + 1) % 12
        l, r = _stars(pal[lb]), _stars(pal[rb])
        jl = [f"{k}{s}忌" for k, s in ji_sources.items() if s and s in l]
        jr = [f"{k}{s}忌" for k, s in ji_sources.items() if s and s in r]
        if jl and jr:
            out.append({"palace": p.name, "value": f"忌夾：{pal[lb].name}有{'、'.join(jl)}，{pal[rb].name}有{'、'.join(jr)}"})
    return out


def jiji_facts(c, *, year: int, ji_sources: dict[str, str], Fact) -> list:
    """今年的忌夾：ziwei.jiaji.{年}.{宮}，只給流年組。"""
    return [Fact(id=f"ziwei.jiaji.{year}.{x['palace']}", group="格局（位置）", label=f"{year} 忌夾（{x['palace']}）", value=x["value"],
                 note="生年、大限、流年的化忌星分在本宮前後兩鄰宮。只是位置條件，未判吉凶", how=HOW)
            for x in jiji(c, ji_sources)]
