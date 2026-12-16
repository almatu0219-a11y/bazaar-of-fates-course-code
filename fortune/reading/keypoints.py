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



def _feihua_point(f: dict, name: str) -> tuple[int, str] | None:
    """這一宮的飛化重點（使用者 2026-12-14：每段保留一條，不被四化擠掉）。
    回傳 (優先度, 文字)：有《紫微攻略2》白話說明的（化忌入夫妻／官祿、夫妻化忌入他宮、官祿自化忌）優先度 0，其餘 1。
    化忌是空缺也是動力，白話寫「起因與動力」，不寫成麻煩。"""
    from fortune.ziwei import feixing as FX
    fr, fh = f.get(f"ziwei.feiru.{name}"), f.get(f"ziwei.feihua.{name}")
    srcs = [s.split("飛")[0] for s in fr.value.split("、") if s.endswith("飛忌入")] if fr else []
    table = {"夫妻宮": FX.JI_INTO_FUQI, "官祿宮": FX.JI_INTO_GUANLU, "財帛宮": FX.JI_INTO_CAIBO}.get(name, {})
    tail = ("；" + FX.GUANLU_CHONG) if name == "官祿宮" else ""
    known = [s for s in srcs if s in table]
    if known:
        why = "；".join(f"{s}：{table[s]}" for s in known)
        return 0, f"{'、'.join(srcs)}飛忌入{name}——白話：這件事的起因與動力來自這裡（空缺也是動力）：{why}{tail}（事實：{fr.id}）"
    ji = fh.value.split("忌→", 1)[1].split("、")[0] if fh and "忌→" in fh.value else ""
    if name == "官祿宮" and ji.startswith("本宮（自化）"):
        return 0, f"官祿宮自化忌——白話：{FX.GUANLU_SELF_JI.split('：', 1)[1]}{tail}（事實：{fh.id}）"
    dest = ji.split("（")[0]
    if name == "夫妻宮" and dest in FX.JI_FROM_FUQI:
        return 0, (f"夫妻宮的宮干飛忌到{dest}——白話：因為感情態度或感情上的空缺，帶動{dest}的需求與動力：{FX.JI_FROM_FUQI[dest]}"
                   f"（事實：{fh.id}）")
    if name == "官祿宮" and dest in FX.JI_FROM_GUANLU:
        return 0, (f"官祿宮的宮干飛忌到{dest}——白話：因為工作與人生追求，帶動{dest}的需求與動力：{FX.JI_FROM_GUANLU[dest]}"
                   f"（事實：{fh.id}）")
    parts, ids = [], []   # 沒有書中說明的宮：起因與後果合成一條
    if srcs:
        parts.append(f"{fr.value}——白話：這件事的起因與動力來自這些地方")
        ids.append(fr.id)
    if ji:
        parts.append(f"{name}的宮干飛忌到{ji}——白話：這件事的後果會牽到那裡（前因後果）")
        ids.append(fh.id)
    return (1, "；".join(parts) + f"（事實：{', '.join(ids)}）") if parts else None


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
                f"身宮：{body.value}（{body.note}）——一輩子在意的地方，自己獨立以後開始起作用，怎麼發揮看身宮裡的星（事實：ziwei.body_palace）" if body else "") if x]
            continue
        pts = [f"{t}（事實：ziwei.palace.{name}, ziwei.sanfang.{name}）" for _, t in scored(name, natal)]
        if key == "overview" and "ziwei.daxian.current" in f:
            d = f["ziwei.daxian.current"]
            pts.insert(0, f"這十年的大限命宮落在本命{d.value}：{d.note[:120]}——白話：這十年的主題舞台（事實：{d.id}）")
        fx = _feihua_point(f, name)
        out[key] = pts[:MAX_POINTS] + ([fx[1]] if fx else [])   # 飛化保留一條，最多 5 條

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


def _bz_ctx(c: ChartData):
    """八字重點共用的材料：事實表、喜用、性別、十神位置句、大運句、旺衰句。"""
    from fortune.bazi.engine import BRANCH_ELEM, BRANCHES, STEM_ELEM, STEMS
    f = {x.id: x for x in c.facts}
    fav = f["bazi.favourable"].value.split("、") if "bazi.favourable" in f else []
    female = (c.birth or {}).get("gender") == "female"

    def god_line(cat: str, why: str) -> str | None:
        w = _where(f, cat)
        return f"{cat}（{GOD_PLAIN[cat]}）在：{'、'.join(w)}——白話：{why}（事實：{', '.join(sorted({'bazi.god.' + fid for fid, pos in _BZ_POS if any(s.startswith(pos) for s in w)}))}）" if w else None

    cur = f.get("bazi.dayun.current")
    dy = next((x for x in c.facts if x.id.startswith("bazi.dayun.") and ("目前所在" in x.note or "當時所在" in x.note)), None)
    dy_line = None
    if cur and dy and len(cur.value) == 2:
        els = [STEM_ELEM[STEMS.index(cur.value[0])], BRANCH_ELEM[BRANCHES.index(cur.value[1])]]
        good = [e for e in els if e in fav]
        dy_line = (f"{'目前' if '目前所在' in dy.note else '當時'}大運{dy.value}：{dy.note.replace('・目前所在', '').replace('・當時所在', '')}；五行{''.join(els)}，"
                   f"{'都是喜用' if len(good) == 2 else '部分是喜用' if good else '不是喜用'}——白話：這十年的大環境（事實：{dy.id}, bazi.favourable）")
    st = f.get("bazi.strength")
    ys = f.get("bazi.yongshen")
    ov = []
    if st:
        ov.append(f"日主{f['bazi.day_master'].value if 'bazi.day_master' in f else ''}，{st.value}，喜用{'、'.join(fav)}，用神{ys.value if ys else ''}"
                  f"（{ys.note if ys else ''}）——白話：天生的底氣，需要什麼來平衡（事實：bazi.day_master, bazi.strength, bazi.favourable, bazi.yongshen）")
    if "bazi.structure" in f and f["bazi.structure"].value != "不成立（一般格局，照扶抑取用）":
        ov.append(f"特殊格局檢核：{f['bazi.structure'].value}（事實：bazi.structure）")
    return f, fav, female, god_line, dy_line, ov


def bazi_points(c: ChartData) -> dict[str, list[str]]:
    f, fav, female, god_line, dy_line, ov = _bz_ctx(c)
    out: dict[str, list[str]] = {}
    ov = list(ov)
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
    return _render(c, pts, titles, label)


def _render(c: ChartData, pts: dict[str, list[str]], titles: list[tuple[str, str]], label: str = "") -> str:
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


# ---------------------------------------------------------------- 主題解讀（使用者 2026-12-13：選一個主題、一個時間，整篇只寫那件事）
TOPICS = {"career": "事業", "wealth": "財運", "love": "感情", "people": "人際", "health": "健康", "study": "學業"}
TOPIC_PALACES = {"career": ["官祿宮"], "wealth": ["財帛宮", "田宅宮"], "love": ["夫妻宮"], "people": ["交友宮", "兄弟宮"],
                 "health": ["疾厄宮"], "study": ["官祿宮", "父母宮"]}
TOPIC_MAX = {"base": 5, "decade": 3, "timing": 5}           # 一題最多 13 條，三段分開放
# 公司盤（使用者 2026-12-13 加入主題選單）：只有營運管理、財務、合作與團隊三題；宮位照 prompt.COMPANY_PALACES 的公司意思
COMPANY_TOPICS = {"career": "營運管理", "wealth": "財務", "people": "合作與團隊"}
COMPANY_TOPIC_PALACES = {"career": ["官祿宮", "命宮"], "wealth": ["財帛宮", "田宅宮"], "people": ["夫妻宮", "兄弟宮", "交友宮"]}


def topic_names(kind: str | None) -> dict[str, str]:
    return COMPANY_TOPICS if kind == "company" else TOPICS


def _scored(c: ChartData, name: str, sources_extra: list, yr: int | None = None) -> list[tuple[int, str]]:
    from fortune.ziwei.engine import BRANCHES
    J, palaces, variant, year_stem, dx_src, year, dx_txt, STEMS, ln = _zw_ctx(c)
    by_name = {p["name"]: p for p in palaces}
    if name not in by_name:
        return []
    hua = J.placements(palaces, [("生年", year_stem)] + dx_src + sources_extra, variant)
    _, why = J.score(palaces, BRANCHES.index(by_name[name]["branch"]), hua)
    res = []
    for w in why:
        hint = _zw_plain(w, dx_txt, yr or year)
        if hint and not w.endswith(" 0") and "0（" not in w:
            res.append((_pts(w), f"{_strip_score(w)}——白話：{hint}"))
    return sorted(res, key=lambda x: -x[0])


def _zw_years(c: ChartData, period) -> list[int]:
    if period is not None and getattr(period, "year", False):
        return [period.label_year]
    if period is not None:
        return sorted({int(x.id.split(".")[2]) for x in c.facts if re.match(r"ziwei\.(liunian|layer)\.\d{4}", x.id)})[:2]
    _, _, _, _, _, year, _, _, _ = _zw_ctx(c)
    return [year] if year else []


def ziwei_topic_points(c: ChartData, topic: str, period=None) -> dict[str, list[str]]:
    from fortune.ziwei.engine import STEMS
    from fortune.reading.sections import chart_kind
    f = {x.id: x for x in c.facts}
    names = (COMPANY_TOPIC_PALACES if chart_kind(c) == "company" else TOPIC_PALACES)[topic]
    base: list[str] = []
    fxs: list[tuple[int, str]] = []
    decade: list[str] = []
    timing: list[str] = []
    group = getattr(period, "group", "liunian") if period is not None else "liunian"
    for name in names:
        p = f.get(f"ziwei.palace.{name}")
        if p:
            base.append(f"{name}：{p.value}（{p.note[:120]}）——白話：天生在這件事上的樣子（事實：{p.id}, ziwei.sanfang.{name}）")
        lines = _scored(c, name, [])
        base += [f"{t}（事實：ziwei.palace.{name}, ziwei.sanfang.{name}）" for _, t in lines if not t.startswith("大限")]
        decade += [f"{t}（事實：ziwei.daxian.current, ziwei.palace.{name}）" for _, t in lines if t.startswith("大限")]
        fx = _feihua_point(f, name)
        if fx:
            fxs.append(fx)
    if topic == "health":
        base = [f"{x.label}：{x.value}（事實：{x.id}）" for x in c.facts if x.group == "健康" and ".natal." in x.id][:2] + base
    d = f.get("ziwei.daxian.current")
    if d:
        decade.insert(0, f"這十年的大限命宮落在本命{d.value}：{d.note[:120]}——白話：這十年的主題舞台（事實：{d.id}）")
    # 時間點
    if group == "liunian":
        for y in _zw_years(c, period):
            ov = f.get(f"ziwei.overlay.{y}.sihua")
            if ov and "忌疊" in ov.note:
                timing.append(f"{ov.note.split('；')[-1]}——白話：{y} 年的卡點和這十年的卡點落在同一處（事實：{ov.id}）")
            for name in names:
                o = f.get(f"ziwei.overlay.{y}.{name}")
                if o:
                    timing.append(f"{y} 年流年{name}{o.value}，宮內{o.note.replace('宮內：', '')[:100]}——白話：{y} 年這件事的舞台在哪裡（事實：{o.id}）")
                timing += [f"{t}（事實：ziwei.liunian.{y}）" for _, t in _scored(c, name, [("流年", STEMS[(y - 4) % 10])], y) if t.startswith("流年")]
    elif group == "daxian":
        xs = [x.id for x in c.facts if x.group == "小限"]
        if xs:
            timing.append(f"小限已列出這十年每一年的位置：挑出牽動{'、'.join(names)}的年份，寫出是哪幾年（事實：{', '.join(xs)}）")
    else:
        ids = [x.id for x in c.facts if x.id.startswith("ziwei.layer.") and (x.id.rsplit(".", 1)[-1] in names or ".sihua." in x.id)]
        days = [x.id for x in c.facts if x.group == "流日"]
        if ids or days:
            timing.append(f"指定時段的{'流日' if days else '流月'}已算好：逐一看哪幾個{'日子' if days else '月份'}牽動{'、'.join(names)}，"
                          f"寫出日期（事實：{', '.join((days or ids)[:24])}）")
    if topic == "health":
        told = sorted((x for x in c.facts if x.group == "健康" and (".alert." in x.id or ".watch." in x.id)),
                      key=lambda x: (0 if ".alert." in x.id else 1, x.id))
        timing = [next((n for n in x.note.split("；") if n.startswith("綜合傾向")), x.value) + f"（事實：{x.id}）" for x in told] + timing
    out = {"base": base, "decade": decade, "timing": timing}
    res = {k: list(dict.fromkeys(v))[:TOPIC_MAX[k]] for k, v in out.items()}
    if fxs:   # 飛化保留一條（有書中白話說明的優先），不被四化擠掉
        res["base"] = res["base"][:TOPIC_MAX["base"] - 1] + [min(fxs, key=lambda x: x[0])[1]]
    return res


BZ_TOPIC_GODS = {
    "career": [("官殺", "工作上的壓力、責任、上司與規範"), ("印", "專業、證照、長輩或公司的支持"), ("食傷", "靠技術、創意或口才做出成果")],
    "wealth": [("財", "錢從哪裡來"), ("食傷", "靠能力、技術、創意生財（食傷生財）"), ("比劫", "朋友、合夥或競爭會分走錢")],
    "love": [],
    "people": [("比劫", "朋友、同事、同儕，以及彼此的競爭"), ("官殺", "上司、長官與規矩帶來的壓力"), ("印", "長輩、貴人與照顧你的人")],
    "study": [("印", "學習、考試、證照與讀書的耐性"), ("食傷", "理解、表達與發揮創意的方式"), ("官殺", "考試、名次與紀律的壓力")],
}
BZ_COMPANY_GODS = {
    "career": [("官殺", "規範、主管機關與經營壓力"), ("印", "資源、證照、品牌與靠山"), ("食傷", "產品、服務與創新")],
    "wealth": [("財", "營收與可運用的資源"), ("食傷", "靠產品、技術帶來營收"), ("比劫", "同業競爭或合夥分利")],
    "people": [("比劫", "合夥人、股東與同業"), ("官殺", "主管機關與管理制度"), ("印", "上游、銀行與支持者")],
}


def _bz_flow_line(c: ChartData) -> list[str]:
    """指定時段的流月／流日：依程式判定的喜用列出較順與要留意的。"""
    out = []
    for grp, unit in (("流日", "日子"), ("流月", "月份")):
        xs = [x for x in c.facts if x.group == grp and not x.id.endswith(".start")]
        if not xs:
            continue
        from fortune.bazi.month_grade import tone_of
        good = [x for x in xs if tone_of(x.note) == "較順"]
        bad = [x for x in xs if tone_of(x.note) == "要留意"]
        name = (lambda x: x.label.split(" ", 1)[0]) if grp == "流日" else (lambda x: x.label)
        out.append(f"{grp}已算好：較順的{unit}（綜合判定）{'、'.join(name(x) for x in good) or '無'}；要留意的{unit}（綜合判定）"
                   f"{'、'.join(name(x) for x in bad) or '無'}——白話：哪些時候適合推動這件事、哪些時候放慢（事實：{', '.join(x.id for x in (good + bad or xs)[:24])}）")
        break
    return out


def bazi_topic_points(c: ChartData, topic: str, period=None) -> dict[str, list[str]]:
    from fortune.reading.sections import chart_kind
    f, fav, female, god_line, dy_line, ov = _bz_ctx(c)
    base = list(ov[:1])
    company = chart_kind(c) == "company"
    if company:
        base += [x for x in (god_line(cat, why) for cat, why in BZ_COMPANY_GODS.get(topic, [])) if x]
        if topic == "people" and f.get("bazi.relations"):
            base.append(f"原局的合沖：{f['bazi.relations'].value}——白話：合作裡容易結盟或拉扯的地方（事實：bazi.relations）")
    elif topic == "love":
        spouse = "官殺" if female else "財"
        db = f.get("bazi.god.day_branch")
        rel = f.get("bazi.relations")
        day_rel = [r for r in (rel.value.split("、") if rel else []) if "日支" in r]
        base += [x for x in (god_line(spouse, "另一半的樣子與緣分（女命看官殺、男命看財）"),
                             f"日支（配偶宮）藏{db.value}——白話：另一半與婚姻生活的樣子（事實：{db.id}, bazi.pillar.day）" if db else None,
                             f"日支的合沖：{'、'.join(day_rel)}——白話：感情裡被牽動或拉扯的地方（事實：bazi.relations）" if day_rel else None) if x]
    else:
        base += [x for x in (god_line(cat, why) for cat, why in BZ_TOPIC_GODS.get(topic, [])) if x]
        if topic == "career" and {"傷官", "正官"} <= set(_present(f)):
            base.append("傷官和正官都在：傷官見官——白話：容易和上司、規則起衝突（事實：bazi.gods.present）")
        if topic == "wealth":
            base.insert(1, f"財{'是' if _cai_elem(c) in fav else '不是'}喜用——白話：{'錢來得比較順' if _cai_elem(c) in fav else '錢來得辛苦或留不住，要靠方法守'}（事實：bazi.favourable, bazi.day_master）")
        if topic == "people" and f.get("bazi.relations"):
            base.append(f"原局的合沖：{f['bazi.relations'].value}——白話：人際裡容易合作或拉扯的地方（事實：bazi.relations）")
    base += ov[1:]
    decade = [dy_line] if dy_line else []
    timing: list[str] = []
    years = [x for x in c.facts if re.match(r"bazi\.liunian\.\d{4}$", x.id)]
    if period is None:
        years = [x for x in years if "今年" in x.note][:1]
    for ln in years[:2]:
        timing.append(f"{ln.value}：{ln.note.replace('・今年', '')[:140]}——白話：這一年在這件事上的主題（事實：{ln.id}）")
        yrel = _liunian_relations(c, ln)
        if yrel:
            timing.append(f"這一年和原局的合沖：{'、'.join(yrel)}——白話：被牽動的地方（事實：{ln.id}, bazi.relations）")
    if period is not None:
        timing += _bz_flow_line(c)
    elif years:
        mon = [x for x in c.facts if x.id.startswith(f"bazi.liuyue.{years[0].id.rsplit('.', 1)[-1]}.")]
        if mon:
            timing.append(f"流月已經算好，挑 2～3 個和這件事最相關的月份寫出國曆起訖日期（事實：{', '.join(x.id for x in mon)}）")
    out = {"base": base, "decade": decade, "timing": timing}
    return {k: list(dict.fromkeys(v))[:TOPIC_MAX[k]] for k, v in out.items()}


def topic_points(c: ChartData, topic: str, period=None) -> dict[str, list[str]]:
    if c.system == "ziwei":
        return ziwei_topic_points(c, topic, period)
    if c.system == "bazi":
        return bazi_topic_points(c, topic, period)
    return {}


CAUSE_MARKS = ("引起", "牽到", "分走錢", "拉扯", "日支的合沖", "傷官見官",
               "起因與動力", "帶動", "自化忌——白話")   # 書中白話說明的飛化重點（2026-12-16 補）


def topic_block(c: ChartData, topic: str, titles: list[tuple[str, str]], period=None, label: str = "") -> str:
    """主題解讀的必寫重點；任何意外都回空字串（重點只是輔助）。
    只看時段變化（沒有 base 段）時：「原因從哪裡來」的重點（飛忌入、宮干飛忌、比劫分財、日支合沖…）移到時間點那段，
    讓 AI 照樣能說明變化是從工作、感情、家人或健康哪一方面引起的（使用者 2026-12-13）。"""
    try:
        pts = topic_points(c, topic, period)
    except Exception:
        return ""
    keys = {k for k, _ in titles}
    if "base" not in keys and "timing" in keys:
        cause = [p for p in pts.get("base", []) if any(m in p for m in CAUSE_MARKS)]
        pts = {**pts, "timing": list(dict.fromkeys(pts.get("timing", []) + cause))[:TOPIC_MAX["timing"] + 2]}
    return _render(c, pts, titles, label)
