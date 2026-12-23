"""紫微格局三層條件（使用者 2026-12-19 同意的計畫，第一組 17 個＋第二組 14 個）：成格條件、加分條件、破格條件。

- 只列條件：成格條件符合才列出這個格局，再逐條寫加分條件、破格條件哪些有、哪些沒有；不判吉凶、不分上下格（使用者決定整個系統不判吉凶）。
- 本站流派：亮度只論太陽、太陰（brightness.py）；其他星的廟旺利陷條件一律不用。四化只用生年四化（盤上的 p.hua）。
- 條件整理自古籍通行說法（《紫微斗數全書》、《紫微斗數骨髓賦》等），分類方式參考開源格局庫的「必要／加分／破格」三層，
  條件用自己的話重寫；名稱照本站知識卡（zwgeju.*），事實 id 是 ziwei.geju.<格局名>，挑得到同名知識卡。
- 這些格局原本只靠選用套件 x-iztro 列出（正式網站沒裝），改由本站自己判斷；x-iztro 有裝時，同名的不再重複列（見 COVERED）。
"""
from __future__ import annotations

from fortune.ziwei import brightness as B
from fortune.ziwei import engine as Z

SHA4 = ("擎羊", "陀羅", "火星", "鈴星")
KONGJIE = ("地空", "地劫")
HOW = ("格局三層條件：成格條件符合才列出，另逐條列加分條件、破格條件有沒有出現；只列條件，不判吉凶、不分上下格。"
       "四化只用生年四化；亮度只論太陽、太陰（本站亮度表），其他星不論廟旺。三方＝命宮的三方四正（本宮、對宮、兩個三合宮）。"
       "條件整理自古籍通行說法（《紫微斗數全書》、《骨髓賦》等），由本站程式判斷（fortune/ziwei/geju.py）。")
# 本站自己判斷的格局名（x-iztro 同名的不再列）；文星暗拱各派口徑不一，常見說法就是昌曲夾命，併入昌曲夾命不另列
COVERED = {"紫府同宮", "陽梁昌祿", "火貪", "鈴貪", "殺破狼", "七殺朝斗", "機月同梁", "文星朝命", "祿馬交馳", "祿合鴛鴦",
           "明祿暗祿", "坐貴向貴", "左右同宮", "府相朝垣", "府相之會", "三奇加會", "三奇嘉會", "昌曲夾命", "魁鉞夾命",
           "左右夾命", "羊陀夾命", "劫空夾命", "文星暗拱",
           # 第二組（2026-12-19）：名稱照 x-iztro 的寫法（日照雷門＝日出扶桑、機巨居卯＝巨機同臨、武貪同行＝武貪格）；後三個是本站自己加的
           "君臣慶會", "輔弼拱主", "石中隱玉", "明珠出海", "巨日同宮", "機巨居卯", "武貪同行", "日照雷門", "月生滄海",
           "日月照璧", "日月夾命", "雙祿朝垣", "羊刃入廟", "財祿夾馬"}
JIA = [("文昌", "文曲", "昌曲夾命", True), ("天魁", "天鉞", "魁鉞夾命", True), ("左輔", "右弼", "左右夾命", True),
       ("擎羊", "陀羅", "羊陀夾命", False), ("地空", "地劫", "劫空夾命", False)]
LUCKY = ("左輔", "右弼", "文昌", "文曲", "天魁", "天鉞", "祿存")
LIUHE = {0: 1, 1: 0, 2: 11, 11: 2, 3: 10, 10: 3, 4: 9, 9: 4, 5: 8, 8: 5, 6: 7, 7: 6}   # 子丑、寅亥、卯戌、辰酉、巳申、午未


class _Chart:
    def __init__(self, c):
        self.pal = c.palaces
        self.life = next(b for b, p in enumerate(self.pal) if p.name == "命宮")
        self.body = Z.BRANCHES.index(c.body_branch) if getattr(c, "body_branch", None) else None
        self.s4 = self.sizheng(self.life)

    @staticmethod
    def sizheng(b: int) -> list[int]:
        return [b, (b + 4) % 12, (b + 8) % 12, (b + 6) % 12]

    def stars(self, b: int) -> set[str]:
        p = self.pal[b]
        return set(p.major + p.lucky + p.unlucky + p.other + list(getattr(p, "minor", []) or []))

    def where(self, star: str) -> int | None:
        hits = [b for b in range(12) if star in self.stars(b)]
        return hits[0] if len(hits) == 1 else None

    def hua_at(self, b: int, h: str) -> list[str]:
        return [s for s, x in self.pal[b].hua.items() if x == h]

    def hua_where(self, h: str) -> list[int]:
        return [b for b in range(12) if self.hua_at(b, h)]

    def star_hua(self, star: str) -> str | None:
        b = self.where(star)
        return self.pal[b].hua.get(star) if b is not None else None

    def count(self, bs, names) -> int:
        return sum(1 for b in set(bs) for n in names if n in self.stars(b))

    def has(self, b: int, names) -> list[str]:
        return [n for n in names if n in self.stars(b)]

    def any_in(self, bs, names) -> bool:
        return any(n in self.stars(b) for b in set(bs) for n in names)

    def name(self, b: int) -> str:
        return self.pal[b].name


def _item(name, palace, required, bonus, breaking):
    """bonus / breaking：[(條件文字, 是否出現)]"""
    return {"name": name, "palace": palace, "required": required,
            "bonus_hit": [t for t, ok in bonus if ok], "bonus_miss": [t for t, ok in bonus if not ok],
            "break_hit": [t for t, ok in breaking if ok], "break_miss": [t for t, ok in breaking if not ok]}


def scan(c, **_) -> list[dict]:
    """本命格局（第一組 17 個＋第二組 14 個）：成格條件符合的才回傳 [{name, palace, required, bonus_hit, bonus_miss, break_hit, break_miss}]。"""
    g = _Chart(c)
    L, S4 = g.life, g.s4
    out: list[dict] = []
    sha_s4 = g.count(S4, SHA4)

    # 紫府同宮（只會在寅申）：要同守命宮（2026-12-20 使用者決定，和古書、x-iztro 一致）
    zw = g.where("紫微")
    if zw == L and "天府" in g.stars(zw):
        out.append(_item("紫府同宮", "命宮", f"紫微、天府同守命宮（{g.pal[zw].branch}）",
                         [("命宮三方見左輔、右弼", g.any_in(S4, ["左輔"]) and g.any_in(S4, ["右弼"])),
                          ("命宮三方見文昌或文曲", g.any_in(S4, ["文昌", "文曲"]))],
                         [("同宮有地空或地劫", bool(g.has(zw, KONGJIE))), ("同宮有兩顆以上四煞", len(g.has(zw, SHA4)) >= 2)]))

    # 陽梁昌祿
    if all(g.any_in(S4, [s]) for s in ("太陽", "天梁", "文昌", "祿存")):
        sun = g.where("太陽")
        lv = B.level("太陽", g.pal[sun].branch) if sun is not None else ""
        out.append(_item("陽梁昌祿", "命宮", "命宮三方見太陽、天梁、文昌、祿存",
                         [("太陽廟旺（本站亮度表）", lv in B.BRIGHT), ("命宮三方有生年化科", any(g.hua_at(b, "化科") for b in S4))],
                         [("太陽落陷（本站亮度表）", lv in B.DARK), ("命宮三方四煞兩顆以上", sha_s4 >= 2)]))

    # 火貪、鈴貪：貪狼坐命（2026-12-20 使用者決定，和古書、x-iztro 一致；空宮不借星），火星或鈴星在貪狼的三方四正
    tl = g.where("貪狼")
    if tl == L:
        for fire, nm in (("火星", "火貪"), ("鈴星", "鈴貪")):
            fb = g.where(fire)
            if fb is not None and fb in g.sizheng(tl):
                out.append(_item(nm, "命宮", f"貪狼坐命，{fire}{'同宮' if fb == tl else '在' + g.name(fb) + '會照'}",
                                 [("貪狼化祿或化權", g.star_hua("貪狼") in ("化祿", "化權"))],
                                 [("貪狼宮有擎羊或陀羅", bool(g.has(tl, ("擎羊", "陀羅")))), ("貪狼宮有地空或地劫", bool(g.has(tl, KONGJIE)))]))

    # 殺破狼
    spl = g.has(L, ("七殺", "破軍", "貪狼"))
    if spl:
        out.append(_item("殺破狼", "命宮", f"{'、'.join(spl)}坐命（七殺、破軍、貪狼永遠在三方相會）",
                         [("命宮三方有生年化祿或化權", any(g.hua_at(b, "化祿") or g.hua_at(b, "化權") for b in S4)),
                          ("命宮三方見左輔、右弼", g.any_in(S4, ["左輔"]) and g.any_in(S4, ["右弼"]))],
                         [("命宮三方四煞三顆以上", sha_s4 >= 3), ("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))

    # 七殺朝斗
    if "七殺" in g.pal[L].major and g.pal[L].branch in ("子", "午", "寅", "申"):
        out.append(_item("七殺朝斗", "命宮", f"七殺坐命在{g.pal[L].branch}",
                         [("命宮三方見祿存或生年化祿", g.any_in(S4, ["祿存"]) or any(g.hua_at(b, "化祿") for b in S4)),
                          ("命宮三方見左輔、右弼、天魁、天鉞其中之一", g.any_in(S4, ["左輔", "右弼", "天魁", "天鉞"]))],
                         [("命宮有四煞", bool(g.has(L, SHA4))), ("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))

    # 機月同梁
    if all(g.any_in(S4, [s]) for s in ("天機", "太陰", "天同", "天梁")):
        out.append(_item("機月同梁", "命宮", "天機、太陰、天同、天梁都在命宮三方",
                         [("命宮三方見文昌或文曲", g.any_in(S4, ["文昌", "文曲"])), ("命宮三方有生年化科", any(g.hua_at(b, "化科") for b in S4))],
                         [("命宮三方四煞三顆以上", sha_s4 >= 3), ("命宮有四煞", bool(g.has(L, SHA4)))]))

    # 文星朝命
    if g.any_in(S4, ["文昌"]) and g.any_in(S4, ["文曲"]):
        out.append(_item("文星朝命", "命宮", "文昌、文曲都在命宮三方",
                         [("文昌、文曲同在命宮", bool(g.has(L, ("文昌",))) and bool(g.has(L, ("文曲",)))),
                          ("命宮三方有生年化科", any(g.hua_at(b, "化科") for b in S4))],
                         [("文昌或文曲生年化忌", "化忌" in (g.star_hua("文昌"), g.star_hua("文曲"))),
                          ("命宮三方有地空或地劫", g.any_in(S4, KONGJIE))]))

    # 祿馬交馳：祿存或化祿與天馬同宮
    ma = g.where("天馬")
    if ma is not None and ("祿存" in g.stars(ma) or g.hua_at(ma, "化祿")):
        lu = "、".join((["祿存"] if "祿存" in g.stars(ma) else []) + [f"{s}化祿" for s in g.hua_at(ma, "化祿")])
        out.append(_item("祿馬交馳", g.name(ma), f"天馬與{lu}同在{g.name(ma)}",
                         [("落在命宮、遷移宮或財帛宮", g.name(ma) in ("命宮", "遷移宮", "財帛宮"))],
                         [("同宮有地空或地劫", bool(g.has(ma, KONGJIE)))]))

    # 祿合鴛鴦：化祿與祿存同守命宮，或一在命宮、一在遷移宮對拱（2026-12-20 使用者決定只看命宮）
    lc = g.where("祿存")
    ming_qian = (L, (L + 6) % 12)
    for hb in g.hua_where("化祿"):
        if lc is not None and hb in ming_qian and lc in ming_qian and L in (hb, lc):
            out.append(_item("祿合鴛鴦", "命宮", f"{'、'.join(g.hua_at(hb, '化祿'))}化祿在{g.name(hb)}，祿存{'同宮' if lc == hb else '在' + g.name(lc)}"
                             + ("" if lc == hb else "（命宮、遷移宮對拱）"),
                             [("化祿、祿存同守命宮", hb == lc == L)],
                             [("化祿那一宮有地空或地劫", bool(g.has(hb, KONGJIE))), ("化祿那一宮有生年化忌", bool(g.hua_at(hb, "化忌")))]))

    # 明祿暗祿：命宮有化祿（或祿存），暗合宮（六合位）有祿存（或化祿）
    an = LIUHE[L]
    ming_lu = bool(g.hua_at(L, "化祿")) and "祿存" in g.stars(an)
    an_lu = "祿存" in g.stars(L) and bool(g.hua_at(an, "化祿"))
    if ming_lu or an_lu:
        out.append(_item("明祿暗祿", "命宮", f"命宮有{'化祿' if ming_lu else '祿存'}，暗合宮{g.name(an)}（{g.pal[an].branch}）有{'祿存' if ming_lu else '化祿'}",
                         [], [("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))

    # 坐貴向貴：魁鉞一坐命、一在遷移
    opp = (L + 6) % 12
    for a, b in (("天魁", "天鉞"), ("天鉞", "天魁")):
        if a in g.stars(L) and b in g.stars(opp):
            out.append(_item("坐貴向貴", "命宮", f"{a}坐命、{b}在遷移宮",
                             [("命宮或遷移宮有生年化科", bool(g.hua_at(L, "化科") or g.hua_at(opp, "化科")))],
                             [("命宮有地空或地劫", bool(g.has(L, KONGJIE))), ("命宮有生年化忌", bool(g.hua_at(L, "化忌")))]))

    # 左右同宮：同守命宮或身宮
    zf = g.where("左輔")
    if zf is not None and "右弼" in g.stars(zf) and (zf == L or zf == g.body):
        out.append(_item("左右同宮", "命宮" if zf == L else g.name(zf), f"左輔、右弼同守{'命宮' if zf == L else '身宮（' + g.name(zf) + '）'}",
                         [], [("同宮有地空或地劫", bool(g.has(zf, KONGJIE)))]))

    # 府相朝垣（府在官祿、相在財帛）／府相之會（分居命宮三方的其他方向）
    fu, xi = g.where("天府"), g.where("天相")
    if fu is not None and xi is not None and fu != xi and fu in S4 and xi in S4:
        chao = g.name(fu) == "官祿宮" and g.name(xi) == "財帛宮"
        out.append(_item("府相朝垣" if chao else "府相之會", "命宮", f"天府在{g.name(fu)}、天相在{g.name(xi)}，都在命宮三方"
                         + ("（府在官祿、相在財帛，朝垣）" if chao else "（朝垣要府在官祿、相在財帛）"),
                         [("命宮有祿存或生年化祿", "祿存" in g.stars(L) or bool(g.hua_at(L, "化祿"))),
                          ("命宮三方見左輔或右弼", g.any_in(S4, ["左輔", "右弼"]))],
                         [("命宮有四煞", bool(g.has(L, SHA4))), ("命宮三方四煞三顆以上", sha_s4 >= 3)]))

    # 三奇加會：生年祿權科都在命宮三方
    pos = {h: g.hua_where(h) for h in ("化祿", "化權", "化科")}
    if all(pos[h] and pos[h][0] in S4 for h in pos):
        out.append(_item("三奇加會", "命宮", "生年" + "、".join(f"{h}在{g.name(pos[h][0])}" for h in pos) + "，都在命宮三方",
                         # 2026-12-23 照課堂：三奇放對位置加分（祿在財帛、權在官祿、科在命宮或遷移）；化忌同時存在、不抵銷，不算破格
                         [("生年化祿在財帛宮", any(g.name(b) == "財帛宮" for b in pos["化祿"])),
                          ("生年化權在官祿宮", any(g.name(b) == "官祿宮" for b in pos["化權"])),
                          ("生年化科在命宮或遷移宮", any(g.name(b) in ("命宮", "遷移宮") for b in pos["化科"]))],
                         [("命宮三方有地空或地劫", g.any_in(S4, KONGJIE))]))

    # 夾命五種
    lb, rb = (L - 1) % 12, (L + 1) % 12
    for a, b, nm, lucky in JIA:
        if (a in g.stars(lb) and b in g.stars(rb)) or (b in g.stars(lb) and a in g.stars(rb)):
            req = f"{a}、{b}分在命宮前後的{g.name(lb)}、{g.name(rb)}"
            if lucky:
                out.append(_item(nm, "命宮", req,
                                 [("命宮本身有吉星或生年祿權科", bool(g.has(L, LUCKY)) or any(g.hua_at(L, h) for h in ("化祿", "化權", "化科")))],
                                 [("命宮有生年化忌", bool(g.hua_at(L, "化忌"))), ("命宮有兩顆以上四煞", len(g.has(L, SHA4)) >= 2)]))
            else:
                extra = "；命宮有生年化忌（羊陀夾忌）" if nm == "羊陀夾命" and g.hua_at(L, "化忌") else ""
                out.append(_item(nm, "命宮", req + extra, [], []))

    out += _group2(g)
    return out


JUNCHEN = ("左輔", "右弼", "天魁", "天鉞", "天府", "天相")   # 君臣慶會要集全的六顆（使用者流派・課堂）


def _group2(g: "_Chart") -> list[dict]:
    """第二組 14 個（2026-12-19）。"""
    L, S4 = g.life, g.s4
    lp = g.pal[L]
    out: list[dict] = []
    sha_s4 = g.count(S4, SHA4)
    lb, rb = (L - 1) % 12, (L + 1) % 12
    jia = lambda a, b: (a in g.stars(lb) and b in g.stars(rb)) or (b in g.stars(lb) and a in g.stars(rb))   # noqa: E731
    both = lambda a, b: g.any_in(S4, [a]) and g.any_in(S4, [b])   # noqa: E731
    lv = lambda star: B.level(star, g.pal[g.where(star)].branch) if g.where(star) is not None else ""   # noqa: E731

    # 君臣慶會／輔弼拱主：紫微坐命，左輔右弼會照或夾命
    if "紫微" in lp.major:
        # 2026-12-23 使用者決定照課堂：三方四正要集全左輔、右弼、天魁、天鉞、天府、天相才成立
        if all(g.any_in(S4, [s]) for s in JUNCHEN):
            out.append(_item("君臣慶會", "命宮", "紫微坐命，左輔、右弼、天魁、天鉞、天府、天相都在命宮三方四正",
                             [("命宮三方見文昌或文曲", g.any_in(S4, ["文昌", "文曲"])),
                              ("紫微生年化權", g.star_hua("紫微") == "化權")],
                             [("命宮三方地空、地劫兩顆都在", both("地空", "地劫"))]))
        if both("左輔", "右弼") or jia("左輔", "右弼"):
            out.append(_item("輔弼拱主", "命宮", "紫微坐命，左輔、右弼" + ("分在命宮前後夾命" if jia("左輔", "右弼") else "都在命宮三方"),
                             [], [("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))

    # 石中隱玉：巨門坐命子午
    if "巨門" in lp.major and lp.branch in ("子", "午"):
        out.append(_item("石中隱玉", "命宮", f"巨門坐命在{lp.branch}",
                         [("巨門生年化祿或化權", g.star_hua("巨門") in ("化祿", "化權")), ("命宮三方見文昌", g.any_in(S4, ["文昌"]))],
                         [("巨門生年化忌", g.star_hua("巨門") == "化忌"), ("命宮有四煞", bool(g.has(L, SHA4)))]))

    # 明珠出海：命在未、沒有主星，太陽在卯、太陰在亥（三合拱照）；這種盤遷移宮一定是天同巨門，和使用者流派「遷移天同巨門、命宮空宮」是同一張盤
    sun, moon = g.where("太陽"), g.where("太陰")
    if lp.branch == "未" and not lp.major and sun is not None and moon is not None \
            and g.pal[sun].branch == "卯" and g.pal[moon].branch == "亥":
        out.append(_item("明珠出海", "命宮", "命宮在未、沒有主星，太陽在卯、太陰在亥，從三合宮照命（遷移宮是天同巨門）",
                         [("命宮三方有生年化祿或化權（使用者流派的條件）", any(g.hua_at(b, "化祿") or g.hua_at(b, "化權") for b in S4)),
                          ("命宮三方見文昌或文曲", g.any_in(S4, ["文昌", "文曲"])), ("命宮三方見左輔或右弼", g.any_in(S4, ["左輔", "右弼"]))],
                         [("命宮三方四煞兩顆以上", sha_s4 >= 2), ("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))

    # 巨日同宮：巨門、太陽同守命宮（只會在寅申）
    if "巨門" in lp.major and "太陽" in lp.major:
        out.append(_item("巨日同宮", "命宮", f"巨門、太陽同守命宮（{lp.branch}）",
                         [("在寅", lp.branch == "寅"), ("巨門生年化祿或化權", g.star_hua("巨門") in ("化祿", "化權"))],
                         [("巨門生年化忌", g.star_hua("巨門") == "化忌"), ("太陽生年化忌", g.star_hua("太陽") == "化忌")]))

    # 機巨居卯（又稱巨機同臨）
    if lp.branch == "卯" and "天機" in lp.major and "巨門" in lp.major:
        out.append(_item("機巨居卯", "命宮", "天機、巨門同守命宮在卯",
                         [("天機或巨門生年化祿或化權", g.star_hua("天機") in ("化祿", "化權") or g.star_hua("巨門") in ("化祿", "化權"))],
                         [("天機或巨門生年化忌", "化忌" in (g.star_hua("天機"), g.star_hua("巨門"))), ("命宮有四煞", bool(g.has(L, SHA4)))]))

    # 武貪同行：武曲、貪狼同宮在丑未，或分在辰戌對拱；其中一顆坐命
    wq, tl = g.where("武曲"), g.where("貪狼")
    if wq is not None and tl is not None and L in (wq, tl) and (
            (wq == tl and g.pal[wq].branch in ("丑", "未")) or (tl == (wq + 6) % 12 and g.pal[wq].branch in ("辰", "戌"))):
        how = f"武曲、貪狼同守命宮（{lp.branch}）" if wq == tl else f"{'武曲' if wq == L else '貪狼'}坐命在{lp.branch}，{'貪狼' if wq == L else '武曲'}在對宮"
        out.append(_item("武貪同行", "命宮", how,
                         [("命宮三方見火星或鈴星", g.any_in(S4, ["火星", "鈴星"])), ("武曲生年化祿", g.star_hua("武曲") == "化祿")],
                         [("武曲那一宮有擎羊、陀羅、地空或地劫", bool(g.has(wq, ("擎羊", "陀羅") + KONGJIE)))]))

    # 雙祿朝垣：命宮三方同時見生年化祿與祿存
    lc = g.where("祿存")
    hl = [b for b in g.hua_where("化祿") if b in S4]
    if lc is not None and lc in S4 and hl:
        out.append(_item("雙祿朝垣", "命宮", f"祿存在{g.name(lc)}、生年化祿在{g.name(hl[0])}，都在命宮三方",
                         [], [("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))

    # 日照雷門（又稱日出扶桑）：太陽在卯，落在命宮或官祿宮
    if sun is not None and g.pal[sun].branch == "卯" and g.name(sun) in ("命宮", "官祿宮"):
        out.append(_item("日照雷門", g.name(sun), f"太陽在卯，落在{g.name(sun)}",
                         [("太陽生年化祿或化權", g.star_hua("太陽") in ("化祿", "化權"))],
                         [("太陽生年化忌", g.star_hua("太陽") == "化忌")]))

    # 月生滄海：太陰在子，落在命宮或田宅宮
    if moon is not None and g.pal[moon].branch == "子" and g.name(moon) in ("命宮", "田宅宮"):
        out.append(_item("月生滄海", g.name(moon), f"太陰在子，落在{g.name(moon)}",
                         [("太陰生年化祿、化權或化科", g.star_hua("太陰") in ("化祿", "化權", "化科"))],
                         [("太陰生年化忌", g.star_hua("太陰") == "化忌")]))

    # 日月照璧：太陽、太陰同在田宅宮（丑未）
    if sun is not None and sun == moon and g.name(sun) == "田宅宮":
        out.append(_item("日月照璧", "田宅宮", f"太陽、太陰同在田宅宮（{g.pal[sun].branch}）",
                         [], [("田宅宮有地空或地劫", bool(g.has(sun, KONGJIE)))]))

    # 日月夾命
    if jia("太陽", "太陰"):
        out.append(_item("日月夾命", "命宮", f"太陽、太陰分在命宮前後的{g.name(lb)}、{g.name(rb)}",
                         [("太陽、太陰都廟旺（本站亮度表）", lv("太陽") in B.BRIGHT and lv("太陰") in B.BRIGHT)],
                         [("太陽或太陰落陷（本站亮度表）", lv("太陽") in B.DARK or lv("太陰") in B.DARK)]))

    # 羊刃入廟：命在辰戌丑未、擎羊坐命，命宮另有吉星或生年祿權科
    if lp.branch in ("辰", "戌", "丑", "未") and "擎羊" in g.stars(L) and (
            g.has(L, LUCKY) or any(g.hua_at(L, h) for h in ("化祿", "化權", "化科"))):
        good = g.has(L, LUCKY) + [f"{s}{h}" for h in ("化祿", "化權", "化科") for s in g.hua_at(L, h)]
        out.append(_item("羊刃入廟", "命宮", f"擎羊坐命在{lp.branch}，命宮另有{'、'.join(good)}",
                         [], [("命宮有生年化忌", bool(g.hua_at(L, "化忌")))]))

    # 財祿夾馬：天馬坐命，武曲、祿存分在前後
    if "天馬" in g.stars(L) and jia("武曲", "祿存"):
        out.append(_item("財祿夾馬", "命宮", f"天馬坐命，武曲、祿存分在命宮前後的{g.name(lb)}、{g.name(rb)}",
                         [], [("命宮有地空或地劫", bool(g.has(L, KONGJIE)))]))
    return out


def text(x: dict) -> str:
    """note：加分、破格條件逐條寫出有沒有"""
    parts = []
    if x["bonus_hit"] or x["bonus_miss"]:
        parts.append("加分條件：" + "；".join([f"有（{t}）" for t in x["bonus_hit"]] + [f"沒有（{t}）" for t in x["bonus_miss"]]))
    if x["break_hit"] or x["break_miss"]:
        parts.append("破格條件：" + "；".join([f"出現（{t}）" for t in x["break_hit"]] + [f"沒有（{t}）" for t in x["break_miss"]]))
    return "。".join(parts) + ("。" if parts else "") + "只列條件，不判吉凶、不分上下格"


def facts(c, Fact) -> list:
    """ziwei.geju.<格局名>（同名多處時加宮名），group「格局」：挑得到同名知識卡（zwgeju.*）"""
    out, seen = [], {}
    for x in scan(c):
        seen[x["name"]] = seen.get(x["name"], 0) + 1
    used: set[str] = set()
    for x in scan(c):
        fid = f"ziwei.geju.{x['name']}" + (f".{x['palace']}" if seen[x["name"]] > 1 else "")
        if fid in used:
            continue
        used.add(fid)
        out.append(Fact(id=fid, group="格局", label="格局（三層條件）", value=f"{x['name']}（{x['palace']}）：成格條件符合——{x['required']}",
                        note=text(x), how=HOW))
    return out
