"""紫微三層疊宮：每次看盤只疊三層，依問題的時間範圍四組選一（使用者的流派口徑，2026-12）。

| 問到   | 三層               |
|--------|--------------------|
| 大限   | 本命、大限、小限   |
| 流年   | 本命、大限、流年   |（流年組沿用 chart.py 的疊宮 ziwei.overlay.*）
| 流月   | 大限、流年、流月   |
| 流日   | 流年、流月、流日   |

- 星曜位置都是本命盤排好的；「疊宮」只是同一個地支在三層各叫哪一宮。
- 四化：本命用生年四化、大限用大限宮干、流年用年干、流月用流月干（本流派照農民曆月柱、節氣換干；可切回五虎遁）、流日用萬年曆日干；小限用小限命宮的宮干（使用者流派・讀書筆記 2026-12-13）。
- 祿羊陀：大限、小限、流月、流日也依各自的天干另起祿存、擎羊、陀羅（前擎羊後陀羅），和流年的流祿流羊流陀一樣只標位置。
- 給 AI 的盤面只放那三層：不在這三層的宮位名稱與四化都不給，AI 也就不能引用。
- 小限（通行起法）：生年地支三合定起點——寅午戌年生辰宮起、申子辰戌宮、巳酉丑未宮、亥卯未丑宮，虛歲一歲一宮，男順女逆。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from fortune.chart import Fact

GROUPS: dict[str, tuple[str, str, str]] = {
    "daxian": ("本命", "大限", "小限"),
    "liunian": ("本命", "大限", "流年"),
    "liuyue": ("大限", "流年", "流月"),
    "liuri": ("流年", "流月", "流日"),
}
GROUP_ZH = {"daxian": "大限（十年）", "liunian": "流年", "liuyue": "流月", "liuri": "流日"}

_XIAOXIAN_START = {"寅": 4, "午": 4, "戌": 4, "申": 10, "子": 10, "辰": 10, "巳": 7, "酉": 7, "丑": 7, "亥": 1, "卯": 1, "未": 1}   # 辰、戌、未、丑

HOW_LAYERS = ("三層疊宮：每次看盤只疊三層，依問題的時間範圍選一組——問大限看本命、大限、小限；問流年看本命、大限、流年；"
              "問流月看大限、流年、流月；問流日看流年、流月、流日。每一層從自己的命宮起排十二宮，同一個地支在三層各是哪一宮就是疊宮。"
              "四化：生年四化依生年干、大限依大限宮干、流年依年干、流月依流月干、流日依當天日干；小限依小限命宮的宮干。"
              "大限、小限也依各自的宮干起祿存、擎羊（祿存順一格）、陀羅（祿存逆一格）。")
HOW_XIAOXIAN = ("小限（通行起法）：依生年地支的三合定起點——寅午戌年生從辰宮起、申子辰從戌宮、巳酉丑從未宮、亥卯未從丑宮，"
                "虛歲一歲走一宮，男命順行、女命逆行。"
                "小限四化依小限命宮的宮干起（使用者流派）；小限祿存、擎羊、陀羅也依這個宮干起。")


@dataclass
class Layer:
    name: str                 # 本命／大限／小限／流年／流月／流日
    life: int                 # 這一層命宮的地支 index
    stem: str | None          # 起四化的天干（小限＝小限命宮宮干）
    note: str = ""


def xiaoxian_branch(year_branch: str, xusui: int, male: bool) -> int:
    start = _XIAOXIAN_START[year_branch]
    step = (xusui - 1) % 12
    return (start + step) % 12 if male else (start - step) % 12


def _palace_name(life: int, b: int) -> str:
    from fortune.ziwei.engine import PALACE_NAMES
    return PALACE_NAMES[(life - b) % 12]


def chain(layers: list[Layer], b: int) -> str:
    """地支 b 在三層各叫哪一宮：「流月疾厄宮＝流年子女宮＝大限遷移宮」。"""
    return "＝".join(f"{ly.name}{_palace_name(ly.life, b)}" for ly in layers)


def layer_facts(c, layers: list[Layer], key: str, variant: str, flow_stars: dict[str, str] | None = None) -> list[Fact]:
    """第一層（最細的那層）的十二宮各疊到另外兩層哪一宮、宮內星曜帶這三層的四化；再列每層四化飛入的三層宮位。"""
    from fortune.ziwei import engine as Z
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_branch = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    tag = {"本命": "生年"}
    hua_by_star: dict[str, list[str]] = {}
    for ly in layers:
        if ly.stem:
            for s, h in zip(Z.sihua_for(ly.stem, variant), Z.HUA_NAMES):
                hua_by_star.setdefault(s, []).append(f"{tag.get(ly.name, ly.name)}{h}")
    flow_at: dict[int, list[str]] = {}
    for name, br in (flow_stars or {}).items():
        flow_at.setdefault(Z.BRANCHES.index(br), []).append(name)
    focus, rest = layers[0], layers[1:]
    group = "、".join(ly.name for ly in layers)
    out = []
    for k, pname in enumerate(Z.PALACE_NAMES):
        b = (focus.life - k) % 12
        p = natal_at[b]
        stars = "、".join(f"{s}（{'、'.join(hua_by_star[s])}）" if s in hua_by_star else s for s in p.major + p.lucky + p.unlucky) or "空宮"
        extra = f"；流曜：{'、'.join(flow_at[b])}" if b in flow_at else ""
        if not p.major:                                   # 空宮借不借（運限羊陀進來那段時間不借，課堂第四課）
            extra += "；" + Z.borrow_note(p, natal_at[(b + 6) % 12], flow_at.get(b))
        out.append(Fact(id=f"ziwei.layer.{key}.{pname}", group="三層疊宮", label=f"{focus.name}{pname}（{p.stem}{p.branch}）",
                        value="疊" + "、".join(f"{ly.name}{_palace_name(ly.life, b)}" for ly in rest),
                        note=f"宮內：{stars}{extra}（本次只疊{group}三層）", how=HOW_LAYERS))
    for ly in layers:
        if not ly.stem:
            continue
        fly = "；".join(f"{s}{h}入{chain(layers, star_branch[s])}" if s in star_branch else f"{s}{h}（盤上找不到這顆星）"
                       for s, h in zip(Z.sihua_for(ly.stem, variant), Z.HUA_NAMES))
        out.append(Fact(id=f"ziwei.layer.{key}.sihua.{ly.name}", group="三層疊宮",
                        label=f"{tag.get(ly.name, ly.name)}四化（{ly.stem}干）飛入", value=fly, note=ly.note, how=HOW_LAYERS))
    return out


# ---------------------------------------------------------------- 依時間範圍組出三層
def _setup(birth, when: date, school):
    from fortune.chart import daxian_age
    from fortune.ziwei import engine as Z
    c = Z.cast(birth, school=school)
    age = daxian_age(birth.birth_date, when, school)
    cur = c.current_daxian(age)
    return c, age, cur


def _natal(c) -> Layer:
    from fortune.ziwei import engine as Z
    return Layer("本命", Z.BRANCHES.index(c.palace("命宮").branch), c.lunar["year_gz"][0])


def _daxian(cur) -> Layer | None:
    from fortune.ziwei import engine as Z
    return Layer("大限", Z.BRANCHES.index(cur.branch), cur.stem, f"大限 {cur.daxian[0]}–{cur.daxian[1]} 歲，大限命宮在本命{cur.name}") if cur else None


def _liunian(year: int) -> Layer:
    from fortune.ziwei import engine as Z
    return Layer("流年", (year - 4) % 12, Z.STEMS[(year - 4) % 10], f"{year} 年")


def _liuyue(c, year: int, n: int, rules, stem: str | None = None, span: str = "") -> Layer:
    """流月層：命宮照農曆月（斗君起）；天干預設五虎遁，農民曆月柱（節氣）由呼叫端給 stem。"""
    from fortune.chart import _LUNAR_MONTH, _wuhu_month_stem, _ziwei_doujun
    return Layer("流月", (_ziwei_doujun(c, year, rules) + n - 1) % 12, stem or _wuhu_month_stem(year, n - 1),
                 f"{year} 流年農曆{_LUNAR_MONTH[n - 1]}{span}")


def _lu_yang_tuo(stem: str, prefix: str) -> dict[str, str]:
    """依某一層的天干起祿存、擎羊（祿存順一格）、陀羅（祿存逆一格）：{「大限祿存」: 地支, …}。"""
    from fortune.ziwei import luck as L
    from fortune.ziwei.engine import BRANCHES, STEMS
    lu = L._LUCUN[STEMS.index(stem)]
    return {f"{prefix}祿存": BRANCHES[lu], f"{prefix}擎羊": BRANCHES[(lu + 1) % 12], f"{prefix}陀羅": BRANCHES[(lu - 1) % 12]}


def _flow_stars(year: int) -> dict[str, str]:
    from fortune.ziwei import luck as L
    from fortune.ziwei.engine import BRANCHES
    lys = (year - 4) % 10
    lu = L._LUCUN[lys]
    yb = (year - 4) % 12
    return {"流祿": BRANCHES[lu], "流羊": BRANCHES[(lu + 1) % 12], "流陀": BRANCHES[(lu - 1) % 12],
            "流鸞": BRANCHES[(3 - yb) % 12], "流喜": BRANCHES[(9 - yb) % 12]}   # 流年紅鸞、天喜


def month_layers(birth, year: int, n: int, when: date, school, seg: tuple | None = None, part: str = "") -> tuple[list[Fact], list[str]]:
    """流月組（大限、流年、流月）。seg＝(起, 訖, 天干, 月支)：流月天干照農民曆月柱時，這個農曆月的其中一段。"""
    c, age, cur = _setup(birth, when, school)
    dx = _daxian(cur)
    span = f"（國曆 {seg[0]:%m/%d}–{seg[1]:%m/%d}，{seg[2]}{seg[3]}月柱）" if seg and part else ""
    m = _liuyue(c, year, n, school.ziwei, seg[2] if seg else None, span)
    layers = [m, _liunian(year)] + ([dx] if dx else [])
    notes = [] if dx else ["大限資料不足，只疊流月與流年"]
    return layer_facts(c, layers, f"{year}.{n:02d}{part}", school.ziwei.sihua_variant,
                       {**_flow_stars(year), **_lu_yang_tuo(m.stem, "流月")}), notes


def _day_parts(birth, day: date, school):
    """某一天的各層：(本命盤, 當時大限, 流年農曆年, 流月層, 流日層)。流日組與排盤疊盤共用，算法只有這一份。"""
    from lunardate import LunarDate
    from fortune.bazi import engine as E
    from fortune.chart import jie_month_pillar, ziwei_month_of
    c, age, cur = _setup(birth, day, school)
    ly, n = ziwei_month_of(day, school.ziwei.leap_month)
    m = _liuyue(c, ly, n, school.ziwei, jie_month_pillar(day, birth.tz)[0] if school.ziwei.liuyue_stem == "jieqi" else None)
    lday = LunarDate.from_solar_date(day.year, day.month, day.day).day
    dp = E.day_pillar_of(datetime.combine(day, datetime.min.time()))
    d = Layer("流日", (m.life + lday - 1) % 12, dp.stem, f"{day:%Y/%m/%d}（{dp.gz}日）")
    return c, cur, ly, m, d


def day_layers(birth, day: date, school) -> tuple[list[Fact], list[str]]:
    """流日組（流年、流月、流日）。"""
    c, cur, ly, m, d = _day_parts(birth, day, school)
    return layer_facts(c, [d, m, _liunian(ly)], day.isoformat(), school.ziwei.sihua_variant,
                       {**_flow_stars(ly), **_lu_yang_tuo(m.stem, "流月"), **_lu_yang_tuo(d.stem, "流日")}), []


def date_overlay(birth, day: date, school) -> dict:
    """排盤疊流月／流日（網頁，使用者 2026-12-18）：某一天的大限、流年、流月、流日各層的命宮地支、天干、四化與祿羊陀。
    和給 AI 的流月組、流日組同一套算法（_day_parts）；只排盤，不叫 AI。
    流月組＝大限、流年、流月；流日組＝流年、流月、流日（照本站每次只疊三層的口徑，由網頁依 groups 疊）。"""
    from fortune.ziwei import engine as Z
    c, cur, ly, m, d = _day_parts(birth, day, school)
    y = _liunian(ly)
    dx = _daxian(cur)
    variant = school.ziwei.sihua_variant

    def pack(L: Layer | None, flow: dict[str, str] | None = None, **extra) -> dict | None:
        if L is None:
            return None
        sihua = [f"{s}{h}" for s, h in zip(Z.sihua_for(L.stem, variant), Z.HUA_NAMES)] if L.stem else []
        return {"name": L.name, "life_branch": Z.BRANCHES[L.life], "stem": L.stem, "sihua": sihua, "note": L.note, "flow": flow or {}, **extra}

    return {
        "daxian": pack(dx, gz=f"{cur.stem}{cur.branch}", ages=list(cur.daxian)) if dx else None,
        "liunian": pack(y, _flow_stars(ly), year=ly),
        "liuyue": pack(m, _lu_yang_tuo(m.stem, "流月")),
        "liuri": pack(d, _lu_yang_tuo(d.stem, "流日")),
        "groups": {"liuyue": list(GROUPS["liuyue"]), "liuri": list(GROUPS["liuri"])},
        "notes": [] if dx else ["大限資料不足（可能還沒起大限或沒填性別），流月組只疊流年與流月"],
    }


def daxian_layers(birth, when: date, school) -> tuple[list[Fact], list[str], tuple[int, int] | None]:
    """大限組（本命、大限、小限）：大限十二宮疊本命，大限與生年四化；這個大限十年每一年的小限疊大限、本命。
    回 (事實, 提醒, 大限的公曆起訖年)。"""
    from fortune.ziwei import engine as Z
    c, age, cur = _setup(birth, when, school)
    if not cur:
        return [], ["大限資料不足（性別未填或尚未起大限），無法看大限"], None
    nat, dx = _natal(c), _daxian(cur)
    facts = layer_facts(c, [dx, nat], f"daxian.{cur.daxian[0]}", school.ziwei.sihua_variant, _lu_yang_tuo(cur.stem, "大限"))
    male = {"male": True, "female": False}.get(birth.gender or "")
    shisui = school.ziwei.daxian_age == "shisui"
    # 實歲：滿 a 歲那年＝出生國曆年＋a（過國曆生日換限）；虛歲：虛歲 a 歲那年＝出生農曆年＋a－1
    y0 = birth.birth_date.year + cur.daxian[0] if shisui else int(c.lunar["year"]) + cur.daxian[0] - 1
    years = (y0, y0 + cur.daxian[1] - cur.daxian[0])
    notes = []
    if male is None:
        notes.append("性別未填，小限方向無法判定，不列小限")
    else:
        natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
        star_branch = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
        yb = c.lunar["year_gz"][1]
        for y in range(years[0], years[1] + 1):
            a = y - int(c.lunar["year"]) + 1                     # 小限照舊用虛歲（農曆年）
            b = xiaoxian_branch(yb, a, male)
            p = natal_at[b]
            fly = "、".join(f"{s}{h}入{chain([dx, nat], star_branch[s])}" if s in star_branch else f"{s}{h}（盤上找不到這顆星）"
                           for s, h in zip(Z.sihua_for(p.stem, school.ziwei.sihua_variant), Z.HUA_NAMES))
            lyt = "、".join(f"{k}在{v}" for k, v in _lu_yang_tuo(p.stem, "小限").items())
            facts.append(Fact(id=f"ziwei.xiaoxian.{y}", group="小限", label=f"{y} 小限（虛歲 {a}）",
                              value=f"小限命宮在{Z.BRANCHES[b]}＝{chain([dx, nat], b)}",
                              note=f"宮內：{'、'.join(p.major + p.lucky + p.unlucky) or '空宮'}；小限四化（{p.stem}干）：{fly}；{lyt}",
                              how=HOW_XIAOXIAN))
    return facts, notes, years


# ---------------------------------------------------------------- 給 AI 的盤：只留這一組三層
_NATAL_PREFIX = ("ziwei.palace.", "ziwei.hua.", "ziwei.zihua.", "ziwei.xiangxin.", "ziwei.geju.", "ziwei.sanfang.", "ziwei.feihua.", "ziwei.feiru.", "ziwei.pattern.")
_NATAL_IDS = {"ziwei.life_palace", "ziwei.body_palace", "ziwei.laiyin_palace"}


def _layer_group(fid: str) -> str:
    """ziwei.layer.{key}.… 的 key 判斷是哪一組：daxian.N＝大限、YYYY.MM＝流月、YYYY-MM-DD＝流日。"""
    key = fid.split(".")[2]
    return "daxian" if key == "daxian" else ("liuri" if "-" in key else "liuyue")


def keep_for(group: str, fid: str) -> bool:
    """這條紫微事實在這一組三層裡能不能給 AI。基本資料、日月亮度、健康提醒、指定時段一律保留。"""
    layers = GROUPS[group]
    if fid.startswith("ziwei.layer."):
        return _layer_group(fid) == group
    if fid.startswith("ziwei.xiaoxian."):
        return group == "daxian"
    if fid.startswith("ziwei.liuyue."):
        return group == "liuyue"                       # 流月事實寫成 流月＝流年＝大限
    if fid.startswith("ziwei.liuri."):
        return group == "liuri"                        # 流日事實寫成 流日＝流月＝流年
    if fid.startswith(("ziwei.liunian.", "ziwei.overlay.", "ziwei.jiaji.", "ziwei.yindong.")):
        return group == "liunian"
    if fid.startswith("ziwei.shaji.") or fid.startswith("ziwei.ganqing."):   # 煞忌分級：本命／大限／流年／小限各一組
        tier = "流年" if fid.startswith("ziwei.ganqing.") else fid.split(".")[2]
        if tier.endswith("小限"):
            return group == "daxian"                   # 小限組＝本命、大限、小限
        return ("本命" in layers) if tier == "本命" else ("大限" in layers) if tier == "大限" else group == "liunian"
    if fid == "ziwei.daxian.current":
        return "本命" in layers and "大限" in layers   # 這條用本命宮名寫大限位置；流月組的大限改看三層疊宮
    if fid.startswith(_NATAL_PREFIX) or fid in _NATAL_IDS:
        return "本命" in layers
    return True


def filter_chart(chart, group: str):
    """紫微盤只留 group 那三層的事實（八字或其他系統原樣回傳）。"""
    if chart.system != "ziwei":
        return chart
    return chart.model_copy(update={"facts": [f for f in chart.facts if keep_for(group, f.id)]})


def rule_text(group: str) -> str:
    a, b, c = GROUPS[group]
    return (f"- 紫微這次只疊三層：{a}、{b}、{c}（問到{GROUP_ZH[group]}）。宮位只能用這三層的名稱說，"
            f"不可提其他層的宮位或四化；盤面沒給的層不要自己推算。\n")


# ---------------------------------------------------------------- 感情、子女、健康另附當年小限（使用者 2026-12-23 依課堂說法同意，照建議：只當參考、不計分；
#                                                                   健康 2026-12-29 依課堂第四課加入：結婚、生子、生病參看小限，工作、理財看流年）
XIAOXIAN_REF_MATTERS = {"love": "夫妻宮", "kids": "子女宮", "health": "疾厄宮"}
XIAOXIAN_REF_RULE = ("- 感情、子女、健康這類和自己身體、自己選擇關係很大的事，盤面事實另附一條「小限參考」（ziwei.xiaoxian_ref.…）：小限看的是自己這一年的狀況與選擇（健康就是自己身體這一年的狀況），"
                     "流年看外在環境給的機會。可以照那條事實提小限（這是三層之外唯一可以提的一層，不要自己推算小限的其他宮）："
                     "小限那邊有煞忌或化忌打到，說成「多半和自己這一年的選擇有關」；只有流年有、小限沒有，說成「外在環境帶來的機會或考驗」，"
                     "本命、大限、小限都沒有明顯缺陷的人通常守得住。小限只當參考，不改變程式判斷的主因與強弱。\n")
HOW_XIAOXIAN_REF = ("小限參考（使用者流派・課堂筆記整理，改寫）：結婚、懷孕生子、生病這類和自己狀況、自己決定關係很大的事，小限的影響仍然很大，所以問到某一年時另附當年小限；"
                    "小限命宮依生年三合定起點、虛歲一歲一宮、男順女逆，小限四化依小限命宮宮干；煞忌分級的小限組＝本命＋大限＋小限。"
                    "只當參考，不疊成第四層、不計入主因分數。")


def xiaoxian_ref(birth, year: int, matter: str, school, ref: date | None = None) -> dict | None:
    """事項是感情、子女或健康時，那一年（流年農曆年 year）的小限狀況；性別未填、沒有時辰、公司盤或不是這兩類回 None。"""
    main = XIAOXIAN_REF_MATTERS.get(matter)
    if not main or birth.is_company:
        return None
    male = {"male": True, "female": False}.get(birth.gender or "")
    if male is None:
        return None
    from fortune.chart import daxian_age
    from fortune.ziwei import engine as Z, shaji as SH
    ref = ref or date(year, 7, 1)
    try:
        c = Z.cast(birth, school=school, today=ref)
    except Exception:                                    # 沒有時辰等：不附小限
        return None
    cur = c.current_daxian(daxian_age(birth.birth_date, ref, school))
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    xusui = year - int(c.lunar["year"]) + 1
    xb = xiaoxian_branch(c.lunar["year_gz"][1], xusui, male)
    k = Z.PALACE_NAMES.index(main)
    mb = (xb - k) % 12                                   # 小限的「夫妻宮／子女宮」
    nb = (Z.BRANCHES.index(c.palace("命宮").branch) - k) % 12   # 本命的同名宮
    stem = natal_at[xb].stem
    fly, hit = [], []
    for s, h in zip(Z.sihua_for(stem, school.ziwei.sihua_variant), Z.HUA_NAMES):
        if s not in star_b:
            continue
        b = star_b[s]
        fly.append(f"{s}{h}入本命{natal_at[b].name}")
        if b == mb:
            hit.append(f"{h}入小限{main}")
        elif b == nb and nb != mb:
            hit.append(f"{h}入本命{main}")
        elif b == (mb + 6) % 12:
            hit.append(f"{h}沖小限{main}" if h == "化忌" else f"{h}在小限{main}對宮")
    sj = next((f for f in SH.facts(c, cur, year, school.ziwei.sihua_variant, Fact, male) if f.id == f"ziwei.shaji.{year}小限.{main}"), None)
    n = int(sj.label.split("煞忌")[-1].replace("個", "").strip()) if sj else 0
    return {"year": year, "xusui": xusui, "main": main, "stem": stem, "fly": fly, "hit": hit, "shaji": n, "level": sj.value if sj else "平穩",
            "life": f"{Z.BRANCHES[xb]}＝本命{natal_at[xb].name}", "palace": f"{Z.BRANCHES[mb]}＝本命{natal_at[mb].name}"}


def xiaoxian_ref_fact(birth, year: int, matter: str, school, ref: date | None = None):
    """小限參考事實（給 AI）；條件同 xiaoxian_ref。"""
    x = xiaoxian_ref(birth, year, matter, school, ref)
    if not x:
        return None
    main = x["main"]
    grade = f"小限{main}三方四正煞忌：{x['shaji']} 個，{x['level']}" if x["shaji"] else f"小限{main}三方四正沒有煞忌：平穩"
    return Fact(id=f"ziwei.xiaoxian_ref.{main}", group="小限參考", label=f"{year} 小限參考（{main}，自己這一年的選擇；虛歲 {x['xusui']}）",
                value=f"小限命宮在{x['life']}；小限{main}在{x['palace']}；四化打到{main}：{'、'.join(x['hit']) or '沒有'}；{grade}",
                note=f"小限四化（{x['stem']}干）：{'、'.join(x['fly'])}。只當參考，不改變程式判斷的主因與強弱", how=HOW_XIAOXIAN_REF)
