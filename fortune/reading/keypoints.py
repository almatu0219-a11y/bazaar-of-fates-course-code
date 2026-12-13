"""各段「必寫重點」（使用者 2026-12-13 選第 1 步：解讀太籠統 → 程式先挑每段最關鍵的 2～4 件事）。

原因：一篇解讀有上百條事實，AI 容易每件都碰一點、每件都講不深，甚至漏掉最關鍵的（例：流年忌疊大限忌）。
做法：程式依重要性排好每段的重點，附「白話＝…」提示與事實 id；AI 必須先把這些逐條寫透，再補其他事實。

紫微：本宮三方四正的四化（依紫微計分的分量排序：對宮沖 3、入本宮 2、三方三合 1）、六吉遇忌、煞星被引爆；
      本宮的宮干飛忌（前因後果）、誰飛忌進來；總論加大限命宮；流年加忌疊忌、流年命宮疊在哪裡；健康用綜合傾向。
八字：各段相關十神在哪一柱（透干或藏支）、日支（配偶宮）、大運與流年的十神和喜忌、流年和原局的沖合。
只整理程式已算好的事實，不判吉凶。
"""

from __future__ import annotations

import re

from fortune.chart import ChartData

HUA_PLAIN = {"化祿": "資源、機會、緣分進來", "化權": "主導、掌控，責任與壓力也大", "化科": "名聲、貴人、條理",
             "化忌": "執著、卡住、放不下，或虧欠與變動"}
ZW_PALACE = {"overview": "命宮", "personality": "命宮", "career": "官祿宮", "love": "夫妻宮", "wealth": "財帛宮"}
MAX_POINTS = 4


def _pts(line: str) -> int:
    m = re.findall(r"([+\-−])(\d+)", line)
    return int(m[-1][1]) if m else 0


def _strip_score(line: str) -> str:
    return re.sub(r"\s*[+\-−]\d+(?=（|$)", "", line).strip()


def _zw_plain(line: str, dx_txt: str, year: int | None) -> str:
    """把計分理由翻成白話提示。"""
    when = ("天生（一輩子的底色）" if line.startswith("生年") else f"這十年（{dx_txt}）" if line.startswith("大限")
            else f"{year} 年" if line.startswith("流年") else "")
    hua = next((v for k, v in HUA_PLAIN.items() if k in line), "")
    if "對宮" in line and "沖本宮" in line:
        where = "從外面衝擊進來（別人或環境帶來的變動），分量最重"
    elif "入本宮" in line:
        where = "直接落在這件事上（自己的心結或內部狀況）" if "化忌" in line else "直接落在這件事上"
    elif "三方" in line or "三合" in line:
        where = "從旁邊間接牽動"
    elif "六吉" in line and "遇" in line and "放大麻煩" in line:
        return "原本的幫手（文昌、文曲、左輔、右弼、天魁、天鉞）遇到忌或煞，反而把麻煩放大"
    elif "煞星" in line and "引爆" in line:
        return "突發、摩擦、意外被化忌引爆"
    elif "六吉" in line:
        return "幫手、貴人的力量"
    else:
        return ""
    return "，".join(x for x in (when, where) if x) + (f"；這一化的意思是{hua}" if hua else "")


def _zw_ctx(c: ChartData):
    from fortune.ziwei import judge as J
    from fortune.ziwei.engine import STEMS
    palaces = c.payload["palaces"]
    variant = (c.school.get("settings") or {}).get("ziwei", {}).get("sihua_variant", "standard")
    year_stem = str((c.payload.get("lunar") or {}).get("year_gz", "甲"))[0]
    dx = next((d for d in ((c.payload.get("luck") or {}).get("daxian") or []) if d.get("current")), None)
    dx_src = [("大限", dx["stem"])] if dx else []
    ln = next((x for x in c.facts if x.id.startswith("ziwei.liunian.") and "今年" in x.note), None)
    year = int(ln.id.rsplit(".", 1)[-1]) if ln else None
    dx_fact = next((x for x in c.facts if x.id == "ziwei.daxian.current"), None)
    dx_txt = dx_fact.value.split("（")[-1].rstrip("）") if dx_fact else "目前大限"
    return J, palaces, variant, year_stem, dx_src, year, dx_txt, STEMS, ln


def ziwei_points(c: ChartData) -> dict[str, list[str]]:
    from fortune.ziwei.engine import BRANCHES
    J, palaces, variant, year_stem, dx_src, year, dx_txt, STEMS, ln = _zw_ctx(c)
    f = {x.id: x for x in c.facts}
    by_name = {p["name"]: p for p in palaces}
    natal = J.placements(palaces, [("生年", year_stem)] + dx_src, variant)
    out: dict[str, list[str]] = {}

    def scored(name: str, hua) -> list[tuple[int, str]]:
        b = BRANCHES.index(by_name[name]["branch"])
        _, why = J.score(palaces, b, hua)
        res = []
        for w in why:
            hint = _zw_plain(w, dx_txt, year)
            if hint and not w.endswith(" 0") and "0（" not in w:
                res.append((_pts(w), f"{_strip_score(w)}——白話：{hint}"))
        return sorted(res, key=lambda x: -x[0])

    for key, name in ZW_PALACE.items():
        if key == "personality":
            p, body = f.get("ziwei.palace.命宮"), f.get("ziwei.body_palace")
            out[key] = [x for x in (
                f"命宮主星：{p.value}（{p.note}）——個性的主軸，用生活裡的樣子寫出來（事實：ziwei.palace.命宮）" if p else "",
                f"身宮：{body.value}（{body.note}）——後天、中年以後更在意、更用力的地方（事實：ziwei.body_palace）" if body else "") if x]
            continue
        pts = [f"{t}（事實：ziwei.palace.{name}, ziwei.sanfang.{name}）" for _, t in scored(name, natal)]
        fh = f.get(f"ziwei.feihua.{name}")
        if fh and "忌→" in fh.value:
            ji = fh.value.split("忌→", 1)[1]
            pts.append(f"{name}的宮干飛忌到{ji}——白話：這件事的後果會牽到那裡（前因後果）（事實：{fh.id}）")
        fr = f.get(f"ziwei.feiru.{name}")
        if fr and "飛忌入" in fr.value:
            pts.append(f"{fr.value}——白話：這件事的麻煩是從這些地方引起的（事實：{fr.id}）")
        if key == "overview" and "ziwei.daxian.current" in f:
            d = f["ziwei.daxian.current"]
            pts.insert(0, f"這十年的大限命宮落在本命{d.value}：{d.note[:120]}——白話：這十年的主題舞台（事實：{d.id}）")
        out[key] = pts[:MAX_POINTS]

    # 健康：綜合傾向
    told = [x for x in c.facts if x.group == "健康" and (".alert." in x.id or ".watch." in x.id)]
    told.sort(key=lambda x: (0 if ".alert." in x.id else 1, x.id))
    out["health"] = [next((n for n in x.note.split("；") if n.startswith("綜合傾向")), x.value) + f"（事實：{x.id}）" for x in told][:MAX_POINTS]
    if not out["health"]:
        out["health"] = [f"{x.label}：{x.value}（事實：{x.id}）" for x in c.facts if x.group == "健康" and ".natal." in x.id][:2]

    # 流年
    yp: list[str] = []
    if year:
        ov = f.get(f"ziwei.overlay.{year}.sihua")
        if ov and "忌疊" in ov.note:
            yp.append(f"{ov.note.split('；')[-1]}——白話：今年的卡點和這十年的卡點落在同一處，是今年最要寫清楚的事（事實：{ov.id}）")
        lm = f.get(f"ziwei.overlay.{year}.命宮")
        if lm:
            yp.append(f"{year} 流年命宮{lm.value}，宮內{lm.note.replace('宮內：', '')}——白話：今年的重心（事實：{lm.id}）")
        b = (year - 4) % 12
        p = next(p for p in palaces if p["branch"] == BRANCHES[b])
        hua = J.placements(palaces, [("流年", STEMS[(year - 4) % 10])] + dx_src, variant)
        yp += [f"{t}（事實：{ln.id}）" for _, t in scored(p["name"], hua)]
    out["year"] = yp[:MAX_POINTS]
    return out


# ---------------------------------------------------------------- 八字
_BZ_POS = (("year_stem", "年干"), ("month_stem", "月干"), ("hour_stem", "時干"),
           ("year_branch", "年支"), ("month_branch", "月支"), ("day_branch", "日支"), ("hour_branch", "時支"))
GODS = {"官殺": ("正官", "七殺"), "印": ("正印", "偏印"), "食傷": ("食神", "傷官"), "財": ("正財", "偏財"), "比劫": ("比肩", "劫財")}
GOD_PLAIN = {"官殺": "工作壓力、規範、上司或另一半（女命）", "印": "學習、長輩、貴人與保護", "食傷": "才華、表達、創意與產出",
             "財": "錢財、資源，也代表另一半（男命）", "比劫": "朋友、同儕、競爭與自主"}


def _where(f: dict, cat: str) -> list[str]:
    """某一類十神在哪裡：透干寫「月干七殺（透出）」，藏支只看本氣寫「日支本氣七殺」，中餘氣寫「藏」。"""
    out = []
    for fid, pos in _BZ_POS:
        x = f.get(f"bazi.god.{fid}")
        if not x:
            continue
        if fid.endswith("_stem"):
            if x.value in GODS[cat]:
                out.append(f"{pos}{x.value}（透出，力量明顯）")
        else:
            gods = [g[1:] for g in x.value.split("、") if g]
            for i, g in enumerate(gods):
                if g in GODS[cat]:
                    out.append(f"{pos}{'本氣' if i == 0 else '藏'}{g}")
    return out


def bazi_points(c: ChartData) -> dict[str, list[str]]:
    from fortune.bazi.engine import BRANCH_ELEM, BRANCHES, STEM_ELEM, STEMS
    f = {x.id: x for x in c.facts}
    out: dict[str, list[str]] = {}
    fav = f["bazi.favourable"].value.split("、") if "bazi.favourable" in f else []
    female = (c.birth or {}).get("gender") == "female"

    def god_line(cat: str, why: str) -> str | None:
        w = _where(f, cat)
        return f"{cat}（{GOD_PLAIN[cat]}）在：{'、'.join(w)}——白話：{why}（事實：{', '.join(sorted({'bazi.god.' + fid for fid, pos in _BZ_POS if any(s.startswith(pos) for s in w)}))}）" if w else None

    cur = f.get("bazi.dayun.current")
    dy = next((x for x in c.facts if x.id.startswith("bazi.dayun.") and "目前所在" in x.note), None)
    dy_line = None
    if cur and dy and len(cur.value) == 2:
        els = [STEM_ELEM[STEMS.index(cur.value[0])], BRANCH_ELEM[BRANCHES.index(cur.value[1])]]
        good = [e for e in els if e in fav]
        dy_line = (f"目前大運{dy.value}：{dy.note.replace('・目前所在', '')}；五行{''.join(els)}，"
                   f"{'都是喜用' if len(good) == 2 else '部分是喜用' if good else '不是喜用'}——白話：這十年的大環境（事實：{dy.id}, bazi.favourable）")
    st = f.get("bazi.strength")
    ys = f.get("bazi.yongshen")
    ov = []
    if st:
        ov.append(f"日主{f['bazi.day_master'].value if 'bazi.day_master' in f else ''}，{st.value}，喜用{'、'.join(fav)}，用神{ys.value if ys else ''}"
                  f"（{ys.note if ys else ''}）——白話：天生的底氣，需要什麼來平衡（事實：bazi.day_master, bazi.strength, bazi.favourable, bazi.yongshen）")
    if "bazi.structure" in f and f["bazi.structure"].value != "不成立（一般格局，照扶抑取用）":
        ov.append(f"特殊格局檢核：{f['bazi.structure'].value}（事實：bazi.structure）")
    if dy_line:
        ov.append(dy_line)
    out["overview"] = ov

    out["personality"] = [x for x in (
        f"月令格局：{f['bazi.pattern'].value}（{f['bazi.pattern'].note}）——白話：做事的基本模式（事實：bazi.pattern）" if "bazi.pattern" in f else None,
        god_line("食傷", "表達與才華的方式"), god_line("印", "思考、學習與依賴的方式")) if x]

    out["career"] = [x for x in (god_line("官殺", "工作上的壓力、責任、上司與規範"), god_line("印", "專業、證照、長輩或公司的支持"),
                                 god_line("食傷", "靠技術、創意或口才做出成果"),
                                 ("傷官和正官都在：傷官見官——白話：容易和上司、規則起衝突（事實：bazi.gods.present）"
                                  if {"傷官", "正官"} <= set(_present(f)) else None), dy_line) if x][:MAX_POINTS]

    spouse = "官殺" if female else "財"
    db = f.get("bazi.god.day_branch")
    rel = f.get("bazi.relations")
    day_rel = [r for r in (rel.value.split("、") if rel else []) if "日支" in r]
    out["love"] = [x for x in (
        god_line(spouse, "另一半的樣子與緣分（女命看官殺、男命看財）"),
        f"日支（配偶宮）藏{db.value}——白話：另一半與婚姻生活的樣子（事實：{db.id}, bazi.pillar.day）" if db else None,
        f"日支的合沖：{'、'.join(day_rel)}——白話：婚姻生活裡被牽動或拉扯的地方（事實：bazi.relations）" if day_rel else None) if x]

    cai_fav = "財是喜用" if any(e in fav for e in [_cai_elem(c)]) else "財不是喜用（錢來得辛苦或留不住）"
    out["wealth"] = [x for x in (
        god_line("財", f"錢從哪裡來；{cai_fav}"), god_line("食傷", "靠能力、技術、創意生財（食傷生財）"),
        (lambda w: f"比劫透出：{'、'.join(w)}——白話：朋友、合夥或競爭會分走錢（事實：bazi.god.year_stem, bazi.god.month_stem, bazi.god.hour_stem）"
         if w else None)([s for s in _where(f, "比劫") if "透出" in s])) if x][:MAX_POINTS]

    ln = next((x for x in c.facts if x.id.startswith("bazi.liunian.") and "今年" in x.note), None)
    yp = []
    if ln:
        yp.append(f"{ln.label if ln.label else ''}{ln.value}：{ln.note.replace('・今年', '')}——白話：今年的主題（事實：{ln.id}）")
        yrel = _liunian_relations(c, ln)
        if yrel:
            yp.append(f"今年和原局的合沖：{'、'.join(yrel)}——白話：今年被牽動的地方（事實：{ln.id}, bazi.relations）")
        mon = [x for x in c.facts if x.id.startswith(f"bazi.liuyue.{ln.id.rsplit('.', 1)[-1]}.")]
        if mon:
            yp.append(f"流月已經算好，挑 2～3 個最值得留意的月份寫出國曆起訖日期（事實：{', '.join(x.id for x in mon)}）")
    out["year"] = yp
    return out


def _present(f: dict) -> list[str]:
    x = f.get("bazi.gods.present")
    return x.value.split("、") if x else []


def _cai_elem(c: ChartData) -> str:
    from fortune.bazi.engine import KE, STEM_ELEM, STEMS
    dm = next((x.value for x in c.facts if x.id == "bazi.day_master"), "")
    stem = next((ch for ch in dm if ch in STEMS), None)
    return KE[STEM_ELEM[STEMS.index(stem)]] if stem else ""


def _liunian_relations(c: ChartData, ln) -> list[str]:
    from fortune.bazi.extras import relations
    slots = [(p["name"][0], p["stem"], p["branch"]) for p in (c.payload.get("pillars") or [])
             if p.get("stem") and p.get("branch")]                 # payload 的四柱是清單：{"name": "年柱", "stem", "branch", …}
    gz = ln.value.split("・")[0]
    if len(gz) != 2 or not slots:
        return []
    rs = relations(slots + [("流年", gz[0], gz[1])])
    return [r["text"] for r in rs if "流年" in r["pillars"]]


def points(c: ChartData) -> dict[str, list[str]]:
    if c.system == "ziwei":
        return ziwei_points(c)
    if c.system == "bazi":
        return bazi_points(c)
    return {}


def block(c: ChartData, titles: list[tuple[str, str]], label: str = "") -> str:
    """給 AI 的「各段必寫重點」文字區塊；沒有重點就回空字串。"""
    try:
        pts = points(c)
    except Exception:            # 重點只是輔助：任何意外都不能讓解讀失敗
        return ""
    have = set(c.fact_ids())

    def clean(p: str) -> str | None:
        """只留這張盤（篩選後）真的有的事實 id；一個都沒有就整條不給，免得 AI 引用不存在的 id。"""
        m = re.search(r"（事實：(.*?)）$", p)
        if not m:
            return p
        ids = [i.strip() for i in m.group(1).split(",") if i.strip() in have]
        return p[:m.start()] + f"（事實：{', '.join(ids)}）" if ids else None

    lines = []
    for k, t in titles:
        ps = [x for x in (clean(p) for p in pts.get(k, [])) if x]
        if ps:
            lines.append(f"- {t}（{k}）{label}：\n" + "\n".join(f"  {i}. {p}" for i, p in enumerate(ps, 1)))
    return "\n".join(lines)


KEYPOINT_RULE = ("- 「各段必寫重點」是程式從盤面事實依重要性挑出來的，每段一定要先把它們逐條寫透："
                 "每一條都要用白話說出它代表什麼、在生活裡可能是什麼樣子、什麼時候（有年份就寫），不可只用一句帶過或整條略過；"
                 "寫完必寫重點，再用其他事實補充。重點裡的術語只供你判斷，內文照樣換成生活化的話，事實 id 放進「依據」。\n")
