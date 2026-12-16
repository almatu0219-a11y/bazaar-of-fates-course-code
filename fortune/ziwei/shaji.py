"""紫微煞忌分級＋感情外來人事提醒（使用者流派・讀書筆記第四章，2026-12-13 使用者確認照書寫成判斷）。

煞忌分級：每一宮的三方四正（本宮、對宮、兩個三合宮）裡，四煞（擎羊、陀羅、火星、鈴星，不含地空地劫）加化忌共幾個——
- 0 個：平穩；1 個：可以承受，有時是動力；
- 2 個：不同宮問題較小；同一宮比較麻煩，但本宮主星是天府或天梁時通常不算被破壞；
- 3 個（含忌）：這組宮位多半受到破壞（天府也一樣）；集中在同一宮或本宮加對宮時，這組宮位狀況不佳；
- 4 個以上：人生要面對的重大考驗。
分組（每組只疊三層）：本命（本命四煞＋生年忌）、大限（再加大限忌與大限羊陀）、流年（本命＋大限＋流年忌與流年羊陀）、
小限（本命＋大限＋小限忌與小限羊陀，小限四化與羊陀依小限命宮宮干；使用者 2026-12-16 依老師方式加入）；
每一組的宮名從那一組的命宮起算。流年、小限兩組各另列「最要注意的宮」（三方四正煞忌最多的宮，同數並列）。

感情外來人事（中性提醒，不寫「外遇」）：流年夫妻宮或流年田宅宮有流年或大限的化祿、化權；
或流年夫妻宮太陽、太陰同宮；或流年夫妻宮左輔、右弼同在。
"""
from __future__ import annotations

from fortune.ziwei import engine as Z
from fortune.ziwei.judge import sanfang

SHA = ("擎羊", "陀羅", "火星", "鈴星")
HOW = ("煞忌分級（使用者流派）：數本宮、對宮、兩個三合宮裡的四煞（擎羊、陀羅、火星、鈴星）與化忌。0 個平穩；1 個可承受；"
       "2 個不同宮問題較小、同宮較麻煩（本宮主星天府或天梁通常不算被破壞）；3 個多半受破壞（天府也一樣），集中在同一宮或本宮加對宮時狀況不佳；"
       "4 個以上是人生重大考驗。本命只算本命四煞與生年忌；大限再加大限忌與大限羊陀；流年再加流年忌與流年羊陀；"
       "小限是本命＋大限＋小限忌與小限羊陀（小限四化、羊陀依小限命宮宮干），每組只疊三層。")
HOW_WORST = ("最要注意的宮（使用者流派）：把三層的四煞與化忌擺上去，數每一宮三方四正的煞忌，最多的那一宮（同數並列）就是這一年最要注意的事；"
             "小限看自己這一年的選擇與容易犯錯的地方，流年看外在大環境。")
HOW_OUTSIDE = ("感情外來人事（使用者流派，中性提醒）：流年夫妻宮或流年田宅宮有流年或大限的化祿、化權；"
               "或流年夫妻宮太陽、太陰同宮；或流年夫妻宮左輔、右弼同在。")


def _yang_tuo(stem: str) -> tuple[int, int]:
    from fortune.ziwei import luck as L
    lu = L._LUCUN[Z.STEMS.index(stem)]
    return (lu + 1) % 12, (lu - 1) % 12


def _items(c, layers: list[tuple[str, str | None]], variant: str) -> dict[int, list[str]]:
    """地支 → 這幾層的煞忌清單；layers＝[(層名, 天干)]，本命層天干給 None（用盤上的四煞與生年忌）。"""
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    out: dict[int, list[str]] = {b: [] for b in range(12)}
    for name, stem in layers:
        if stem is None:
            for p in c.palaces:
                b = Z.BRANCHES.index(p.branch)
                out[b] += [s for s in p.unlucky if s in SHA]
                out[b] += [f"{s}生年化忌" for s, h in p.hua.items() if h == "化忌"]
            continue
        ji = Z.sihua_for(stem, variant)[3]
        if ji in star_b:
            out[star_b[ji]].append(f"{ji}{name}化忌")
        yang, tuo = _yang_tuo(stem)
        out[yang].append(f"{name}擎羊")
        out[tuo].append(f"{name}陀羅")
    return out


def grade(c, items: dict[int, list[str]], b: int) -> tuple[int, str, list[str]]:
    """一宮（地支 b）的煞忌數、分級說法、明細（宮名用本命宮名，呼叫端再換）。"""
    opp, h1, h2 = sanfang(b)
    group = [b, opp, h1, h2]
    n = sum(len(items[x]) for x in group)
    major = next(p for p in c.palaces if Z.BRANCHES.index(p.branch) == b).major
    hit = [x for x in group if items[x]]
    if n == 0:
        level = "平穩"
    elif n == 1:
        level = "可以承受，有時反而是動力"
    elif n == 2:
        if len(hit) == 1:
            level = ("兩個煞忌同在一宮，但本宮主星有" + "、".join(s for s in major if s in ("天府", "天梁")) + "，通常不算被破壞"
                     if any(s in major for s in ("天府", "天梁")) else "兩個煞忌同在一宮，比較麻煩")
        else:
            level = "兩個煞忌分在不同宮，問題較小"
    else:
        concentrated = len(hit) == 1 or set(hit) <= {b, opp}
        level = ("人生要面對的重大考驗" if n >= 4 else "這組宮位多半受到破壞") + (
            "；煞忌集中在" + ("同一宮" if len(hit) == 1 else "本宮與對宮") + "，這組宮位狀況不佳" if concentrated else "")
    return n, level, [(x, items[x]) for x in hit]


def facts(c, cur, year: int | None, variant: str, Fact, male: bool | None = None) -> list:
    """本命、大限（有 cur 時）、流年（有 year 時）、小限（有 year 且性別已知時）的煞忌分級；只列有煞忌的宮，另一條列出平穩的宮；
    流年與小限另列「最要注意的宮」。"""
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    life_n = Z.BRANCHES.index(c.palace("命宮").branch)
    tiers: list[tuple[str, int, list[tuple[str, str | None]]]] = [("本命", life_n, [("本命", None)])]
    if cur:
        tiers.append(("大限", Z.BRANCHES.index(cur.branch), [("本命", None), ("大限", cur.stem)]))
    if year is not None:
        ys = Z.STEMS[(year - 4) % 10]
        tiers.append((f"{year}流年", (year - 4) % 12, [("本命", None)] + ([("大限", cur.stem)] if cur else []) + [("流年", ys)]))
        if male is not None:
            from fortune.ziwei.layers import xiaoxian_branch
            xb = xiaoxian_branch(c.lunar["year_gz"][1], year - int(c.lunar["year"]) + 1, male)   # 小限用虛歲
            tiers.append((f"{year}小限", xb, [("本命", None)] + ([("大限", cur.stem)] if cur else []) + [("小限", natal_at[xb].stem)]))
    out = []
    for tier, life, layers in tiers:
        items = _items(c, layers, variant)
        calm, scored = [], []
        for k, pname in enumerate(Z.PALACE_NAMES):
            b = (life - k) % 12
            n, level, detail = grade(c, items, b)
            scored.append((n, pname, b))
            if n == 0:
                calm.append(pname)
                continue
            where = "；".join(f"{natal_at[x].name}（{Z.BRANCHES[x]}）：{'、'.join(v)}" for x, v in detail)
            label = f"{tier}{pname}" + ("" if tier == "本命" else f"（本命{natal_at[b].name}）")
            out.append(Fact(id=f"ziwei.shaji.{tier}.{pname}", group="煞忌分級", label=f"{label}煞忌 {n} 個",
                            value=level, note=f"三方四正裡的煞忌：{where}", how=HOW))
        if calm:
            out.append(Fact(id=f"ziwei.shaji.{tier}.平穩", group="煞忌分級", label=f"{tier}三方四正沒有煞忌的宮",
                            value="、".join(calm), note="這幾宮的三方四正沒有四煞與化忌：平穩", how=HOW))
        top = max(n for n, _, _ in scored)
        if tier != "本命" and tier != "大限" and top > 0:
            worst = [f"{tier}{p}（本命{natal_at[b].name}）" for n, p, b in scored if n == top]
            kind = "自己這一年的選擇與容易犯錯的地方" if tier.endswith("小限") else "這一年外在大環境的影響"
            out.append(Fact(id=f"ziwei.shaji.{tier}.最要注意", group="煞忌分級", label=f"{tier}最要注意的宮",
                            value="、".join(worst) + f"（三方四正煞忌 {top} 個）",
                            note=f"三層疊起來煞忌最多的宮，看的是{kind}；說法照該宮的煞忌分級事實", how=HOW_WORST))
    if year is not None:
        out += _outside(c, cur, year, variant, Fact)
        out += _attract(c, cur, year, variant, Fact)
    return out


HOW_ATTRACT = ("今年遇到的對象自己會不會也欣賞（使用者流派・讀書筆記）：①流年官祿宮（感情的內心）的主星和自己的命宮、本命或大限夫妻宮、福德宮有相同的星；"
               "②流年官祿宮的宮干化祿或化忌飛進流年或本命的命宮、子女宮、遷移宮、福德宮。任一成立＝這一年遇到的對象比較容易吸引自己。"
               "兩個都不成立，而流年夫妻宮有陀羅（本命、大限或流年），或流年命宮有流年紅鸞、天喜但流年夫妻宮三方四正沒有化祿，"
               "提醒可能是單方面的欣賞或遇到不合適的人。")


def _attract(c, cur, year: int, variant: str, Fact) -> list:
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    yb = (year - 4) % 12
    at = lambda life, k: (life - k) % 12   # noqa: E731  第 k 個宮（命0、兄1、夫2、子3、財4、疾5、遷6、友7、官8、田9、福10、父11）
    life_n = Z.BRANCHES.index(c.palace("命宮").branch)
    guan = at(yb, 8)
    guan_major = natal_at[guan].major or natal_at[(guan + 6) % 12].major   # 空宮看對宮
    why = []
    mine = {"命宮": natal_at[life_n].major, "本命夫妻宮": natal_at[at(life_n, 2)].major, "福德宮": natal_at[at(life_n, 10)].major}
    if cur:
        mine["大限夫妻宮"] = natal_at[at(Z.BRANCHES.index(cur.branch), 2)].major
    for k, stars in mine.items():
        same = [s for s in guan_major if s in stars]
        if same:
            why.append(f"流年官祿宮（本命{natal_at[guan].name}）的{'、'.join(same)}也在你的{k}")
    targets = {}
    for k, nm in ((0, "命宮"), (3, "子女宮"), (6, "遷移宮"), (10, "福德宮")):
        targets.setdefault(at(yb, k), f"流年{nm}")
        targets.setdefault(at(life_n, k), f"本命{nm}")
    row = Z.sihua_for(natal_at[guan].stem, variant)
    for s, h in ((row[0], "化祿"), (row[3], "化忌")):
        b = star_b.get(s)
        if b is not None and b in targets:
            why.append(f"流年官祿宮宮干{natal_at[guan].stem}使{s}{h}入{targets[b]}（本命{natal_at[b].name}）")
    if why:
        return [Fact(id=f"ziwei.ganqing.attract.{year}", group="煞忌分級", label=f"{year} 遇到的對象會不會吸引自己",
                     value="這一年遇到的對象比較容易吸引自己", note="；".join(why), how=HOW_ATTRACT)]
    fuqi = at(yb, 2)
    tuo = []
    if "陀羅" in natal_at[fuqi].unlucky:
        tuo.append("本命陀羅")
    if cur and _yang_tuo(cur.stem)[1] == fuqi:
        tuo.append("大限陀羅")
    if _yang_tuo(Z.STEMS[(year - 4) % 10])[1] == fuqi:
        tuo.append("流年陀羅")
    luan = [n for n, b in (("流年紅鸞", (3 - yb) % 12), ("流年天喜", (9 - yb) % 12)) if b == yb]
    lu_rows = [Z.sihua_for(Z.STEMS[(year - 4) % 10], variant)[0], Z.sihua_for(Z.STEMS[(int(c.lunar["year"]) - 4) % 10], variant)[0]]
    if cur:
        lu_rows.append(Z.sihua_for(cur.stem, variant)[0])
    grp = set(sanfang(fuqi)) | {fuqi}
    has_lu = any(star_b.get(s) in grp for s in lu_rows)
    note = []
    if tuo:
        note.append(f"流年夫妻宮（本命{natal_at[fuqi].name}）有{'、'.join(tuo)}")
    if luan and not has_lu:
        note.append(f"流年命宮有{'、'.join(luan)}，但流年夫妻宮三方四正沒有化祿")
    if not note:
        return []
    return [Fact(id=f"ziwei.ganqing.attract.{year}", group="煞忌分級", label=f"{year} 遇到的對象會不會吸引自己",
                 value="可能是單方面的欣賞，或遇到不合適的人，宜多觀察", note="；".join(note), how=HOW_ATTRACT)]


def _outside(c, cur, year: int, variant: str, Fact) -> list:
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    yb = (year - 4) % 12
    fuqi, tianzhai = (yb - 2) % 12, (yb - 9) % 12
    hua = [("流年", Z.sihua_for(Z.STEMS[(year - 4) % 10], variant))] + ([("大限", Z.sihua_for(cur.stem, variant))] if cur else [])
    why = []
    for name, row in hua:
        for s, h in zip(row[:2], ("化祿", "化權")):
            for b, pal in ((fuqi, "流年夫妻宮"), (tianzhai, "流年田宅宮")):
                if star_b.get(s) == b:
                    why.append(f"{name}{s}{h}入{pal}（本命{natal_at[b].name}）")
    p = natal_at[fuqi]
    stars = set(p.major + p.lucky)
    if {"太陽", "太陰"} <= stars:
        why.append(f"流年夫妻宮（本命{p.name}）太陽、太陰同宮")
    if {"左輔", "右弼"} <= stars:
        why.append(f"流年夫妻宮（本命{p.name}）左輔、右弼同在")
    if not why:
        return []
    return [Fact(id=f"ziwei.ganqing.outside.{year}", group="煞忌分級", label=f"{year} 感情外來人事提醒",
                 value="感情裡可能有外來的人事介入，宜多溝通", note="；".join(why), how=HOW_OUTSIDE)]
