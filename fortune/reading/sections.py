"""六段固定段落（5-3）與「結論方向」規則（6-5）。

方向（吉／平／凶）由程式依規則先判定，AI 只負責措辭。這是「同一張盤問三次，
結論方向不能變」的來源：措辭可以不同，方向由這裡決定。

使用者 2026-12-11：整個系統不判吉凶（問事除外）。設定 judge_directions=False 時，
方向留空、理由改成中性重點（unjudge／neutral）；計分規則保留，改 True 就恢復。
"""

from __future__ import annotations

from dataclasses import dataclass

from fortune.chart import ChartData

SECTIONS = [
    ("overview", "總論"), ("personality", "性格"), ("career", "事業"),
    ("love", "感情"), ("wealth", "財運"), ("year", "流年"),
]
SECTION_TITLES = dict(SECTIONS)
SECTIONS_BY_SYSTEM: dict[str, list[tuple[str, str]]] = {}
# 小六壬是占事、不是本命：第二段不論性格，改看月上→日上→時上的三宮走勢；第六段不推流年（一課只管眼前這件事），改看時機宜忌
SECTIONS_BY_SYSTEM["xiaoliuren"] = [(k, {"personality": "三宮走勢", "year": "時機宜忌"}.get(k, t)) for k, t in SECTIONS]
# 大六壬是占事：六段照起課的順序讀「這件事」——總論、課體（事情的型態）、人我（干上／支上）、初傳發端、中傳經過、末傳結果。
# key 不變（畫面、查核、一致性照常運作），只換標題
SECTIONS_BY_SYSTEM["liuren"] = [("overview", "總論"), ("personality", "課體"), ("career", "人我"),
                                ("love", "發端"), ("wealth", "經過"), ("year", "結果")]


# 紫微個人盤：多一段「健康」放在流年之前（使用者 2026-12-13：解讀都要有健康）；公司盤不加（疾厄宮是內部制度）
ZIWEI_PERSON = [s for s in SECTIONS if s[0] != "year"] + [("health", "健康"), ("year", "流年")]

# 公司命盤（八字）：把公司當一個「人」看，六段換成經營角度；key 不變（畫面、查核、一致性照常運作）
COMPANY_SECTIONS = [("overview", "總論"), ("personality", "經營體質"), ("career", "營運管理"),
                    ("love", "合作與團隊"), ("wealth", "財務"), ("year", "流年")]


# 問事（占事）的梅花：吉凶規則不變（本卦、互卦、變卦怎麼看照舊），只把六段換成占事的說法；key 不變
QUESTION_MEIHUA = [("overview", "總論"), ("personality", "自己（體卦）"), ("career", "過程（互卦）"),
                   ("love", "雙方（本卦體用）"), ("wealth", "結果（變卦）"), ("year", "時機")]


def chart_kind(chart: ChartData) -> str:
    """person｜company（舊資料沒有 kind 就是 person）。"""
    return (chart.birth or {}).get("kind") or "person"


ADULT_AGE = 18      # 台灣民法：滿 18 歲成年


def minor_age(chart: ChartData, when=None) -> int | None:
    """個人盤命主在 when（預設排盤當天）未滿 18 歲時回實歲，否則 None。"""
    from datetime import date as _date
    b = chart.birth or {}
    if (b.get("kind") or "person") != "person" or not b.get("birth_date"):
        return None
    bd = _date.fromisoformat(str(b["birth_date"])[:10])
    when = when or (chart.cast_at.date() if chart.cast_at else _date.today())
    age = when.year - bd.year - ((when.month, when.day) < (bd.month, bd.day))
    return age if 0 <= age < ADULT_AGE else None


def is_minor(chart: ChartData, when=None) -> bool:
    """未成年（八字、紫微個人盤）：「事業」段改名「學業」、解讀在學校的表現（使用者流派 2026-12）。"""
    return chart.system in ("bazi", "ziwei") and minor_age(chart, when) is not None


def sections_for(system: str, kind: str | None = None, minor: bool = False) -> list[tuple[str, str]]:
    if kind == "company" and system in ("bazi", "ziwei"):
        return COMPANY_SECTIONS
    if kind == "question" and system == "meihua":
        return QUESTION_MEIHUA
    secs = ZIWEI_PERSON if system == "ziwei" else SECTIONS_BY_SYSTEM.get(system, SECTIONS)
    return [(k, "學業" if k == "career" else t) for k, t in secs] if minor else secs


@dataclass
class Direction:
    key: str
    direction: str          # 吉 | 平 | 凶
    reason: str             # 規則說明（給畫面與 AI）
    evidence: list[str]     # 判定用到的事實 id


def _d(score: int) -> str:
    return "吉" if score >= 1 else ("凶" if score <= -1 else "平")


# ---------------------------------------------------------------- 八字
_OFFICER = {"正官", "七殺"}
_WEALTH = {"正財", "偏財"}
_SEAL = {"正印", "偏印"}
_OUTPUT = {"食神", "傷官"}


def _bazi_directions(c: ChartData) -> list[Direction]:
    f = {x.id: x for x in c.facts}
    fav_list = [x for x in (f["bazi.favourable"].value if "bazi.favourable" in f else "").split("、") if x]   # 照事實的順序顯示
    fav = set(fav_list)
    present = set((f["bazi.gods.present"].value if "bazi.gods.present" in f else "").split("、"))
    out: list[Direction] = []

    # 總論：目前大運天干／地支十神是否屬喜用
    cur = f.get("bazi.dayun.current")
    score, why = 0, []
    if cur and "尚未起運" in cur.value:
        out.append(Direction("overview", "平", "尚未起運，總論以日主與旺衰描述為主：" + cur.value, ["bazi.dayun.current", "bazi.day_master", "bazi.strength"]))
    elif cur and "資料不足" not in cur.value:
        from fortune.bazi.engine import BRANCH_ELEM, BRANCHES, STEM_ELEM, STEMS
        se, be = STEM_ELEM[STEMS.index(cur.value[0])], BRANCH_ELEM[BRANCHES.index(cur.value[1])]
        score = (1 if se in fav else -1) + (1 if be in fav else -1)
        why.append(f"目前大運{cur.value}五行{se}{be}，喜用為{'、'.join(fav_list)}")
        out.append(Direction("overview", _d(score), "；".join(why), ["bazi.dayun.current", "bazi.favourable", "bazi.strength"]))
    else:
        out.append(Direction("overview", "平", "大運資料不足，總論以日主與旺衰描述為主", ["bazi.day_master", "bazi.strength"]))

    out.append(Direction("personality", "平", "性格段為描述，不判吉凶", ["bazi.day_master", "bazi.gods.present"]))

    # 事業：官殺或印有無、與喜用
    s = 0
    if present & _OFFICER:
        s += 1
    if present & _SEAL:
        s += 1
    if not (present & _OFFICER) and not (present & _SEAL):
        s -= 1
    if "傷官" in present and "正官" in present:
        s -= 1
    out.append(Direction("career", _d(s - 1 if s >= 2 else s), "依官殺、印星是否在命中出現，及傷官見官與否",
                         ["bazi.gods.present", "bazi.gods.absent"]))

    if chart_kind(c) == "company":
        # 合作與團隊（公司盤）：比劫＝合夥人、同業；食傷＝團隊的產出與執行。比劫是喜用 +1、是忌神 -1；有食傷 +1
        dm_elem = f["bazi.day_master"].value[-1] if "bazi.day_master" in f else ""
        peers = present & {"比肩", "劫財"}
        s = (1 if dm_elem in fav else -1) if peers else 0
        s += 1 if present & _OUTPUT else 0
        why = (f"公司盤：比劫（合夥人、同業）{'出現且' + ('屬喜用' if dm_elem in fav else '不屬喜用') if peers else '未出現'}，"
               f"食傷（團隊產出）{'出現' if present & _OUTPUT else '未出現'}（課程示範規則）")
        out.append(Direction("love", _d(s), why, ["bazi.gods.present", "bazi.day_master", "bazi.favourable"]))
        return _bazi_wealth_year(c, f, present, out)

    # 感情：男看財、女看官（通論）；缺則平
    g = (c.birth.get("gender") or "")
    star = _WEALTH if g == "male" else (_OFFICER if g == "female" else _WEALTH | _OFFICER)
    s = 1 if present & star else -1
    if "正官" in present and "七殺" in present and g == "female":
        s -= 1
    if "正財" in present and "偏財" in present and g == "male":
        s -= 1
    out.append(Direction("love", _d(s), "通論：男命看財星、女命看官星是否出現、是否混雜（流派差異大，僅示範）",
                         ["bazi.gods.present", "bazi.day_master"]))
    return _bazi_wealth_year(c, f, present, out)


def _bazi_wealth_year(c: ChartData, f: dict, present: set, out: list[Direction]) -> list[Direction]:
    """八字的財運、流年兩段（個人盤與公司盤共用同一套規則）。"""
    # 財運：財星 + 食傷生財 + 今年流年
    s = (1 if present & _WEALTH else -1) + (1 if present & _OUTPUT else 0)
    out.append(Direction("wealth", _d(min(s, 1)), "依財星與食傷是否出現", ["bazi.gods.present", "bazi.favourable"]))

    # 流年：今年流年五行對喜用
    ln = next((x for x in c.facts if x.id.startswith("bazi.liunian.") and "今年" in x.note), None)
    if ln:
        d = "吉" if "喜用到位" in ln.note else ("平" if "部分喜用" in ln.note else "凶")
        out.append(Direction("year", d, "今年流年五行對喜用神：" + ln.note.split("：")[-1].replace("・今年", ""), [ln.id, "bazi.favourable"]))
    else:
        out.append(Direction("year", "平", "無流年資料", []))
    return out


# ---------------------------------------------------------------- 紫微
def _ziwei_directions(c: ChartData) -> list[Direction]:
    """紫微吉凶（使用者流派 2026-12-10，fortune/ziwei/judge.py）：本命各段看生年＋目前大限四化，流年段看流年＋大限四化；
    每一段都以本宮的三方四正計分。公司盤「合作與團隊」也只看夫妻宮的三方四正。"""
    from fortune.ziwei import judge as J
    from fortune.ziwei.engine import BRANCHES, STEMS
    palaces = c.payload["palaces"]
    variant = (c.school.get("settings") or {}).get("ziwei", {}).get("sihua_variant", "standard")
    year_stem = str((c.payload.get("lunar") or {}).get("year_gz", "甲"))[0]
    dx = next((d for d in ((c.payload.get("luck") or {}).get("daxian") or []) if d.get("current")), None)
    dx_src = [("大限", dx["stem"])] if dx else []
    natal_hua = J.placements(palaces, [("生年", year_stem)] + dx_src, variant)
    note = "" if dx else "（性別未填或未起大限：只看生年四化）"
    out: list[Direction] = []
    by_name = {p["name"]: p for p in palaces}
    for key, name in (("overview", "命宮"), ("career", "官祿宮"), ("love", "夫妻宮"), ("wealth", "財帛宮")):
        b = BRANCHES.index(by_name[name]["branch"])
        pts, why = J.score(palaces, b, natal_hua)
        label = "公司盤合作對象（夫妻宮）" if key == "love" and chart_kind(c) == "company" else name
        out.append(Direction(key, J.verdict(pts), f"{label}三方四正，總分 {pts:+d}：{'；'.join(why)}{note}（{J.RULE_TEXT}）".replace("+-", "−"),
                             [f"ziwei.palace.{name}", f"ziwei.sanfang.{name}"]))
    out.insert(1, Direction("personality", "平", "性格段為描述，不判吉凶（主星只談特質與需求）", ["ziwei.palace.命宮", "ziwei.soul_star"]))
    if chart_kind(c) != "company":
        hids = [x.id for x in c.facts if x.group == "健康"]
        out.append(Direction("health", "平", "健康段為描述，不判吉凶：照程式的健康提醒（綜合傾向、對象、等級）與天生體質寫", hids))
    ln = next((x for x in c.facts if x.id.startswith("ziwei.liunian.") and "今年" in x.note), None)
    if ln:
        year = int(ln.id.rsplit(".", 1)[-1])
        b = (year - 4) % 12
        hua = J.placements(palaces, [("流年", STEMS[(year - 4) % 10])] + dx_src, variant)
        pts, why = J.score(palaces, b, hua)
        p = next(p for p in palaces if p["branch"] == BRANCHES[b])
        out.append(Direction("year", J.verdict(pts), f"{year} 流年命宮（本命{p['name']}）三方四正，總分 {pts:+d}：{'；'.join(why)}（{J.RULE_TEXT}）".replace("+-", "−"),
                             [ln.id, f"ziwei.palace.{p['name']}", f"ziwei.sanfang.{p['name']}"]))
    else:
        out.append(Direction("year", "平", "無流年資料", []))
    return out


# ---------------------------------------------------------------- 梅花易數
# 六段對應（課程規則）：梅花以體為自己、用為所問之事與對方；本卦看現況、互卦看過程、變卦看結局。
#   總論＝本卦體用為主（兩票）＋互卦＋變卦（各一票）　性格＝體卦（描述）　事業＝互卦對體　感情＝本卦體用
#   財運＝變卦對體　流年＝今年地支五行對體卦（課程延伸，比照卦氣）
# 每一組生剋：生體、比和、體剋 +1；體生（洩）、剋體 −1。
def _sgn(n: int) -> int:
    return (n > 0) - (n < 0)


def _pm(n: int) -> str:
    return f"{n:+d}".replace("-", "−") if n else "0"


def _rel_text(r: dict) -> str:
    """「用坤土生體兌金，用生體」；比和的句子本身就有「比和」，不重複。"""
    return r["text"] if r["label"] in r["text"] else f"{r['text']}，{r['label']}"


def _meihua_directions(c: ChartData) -> list[Direction]:
    r = c.payload["relations"]
    rb, (h1, h2), rv, rl = r["ben"], r["hu"], r["bian"], r["liunian"]
    hu = h1["score"] + h2["score"]
    ov = 2 * _sgn(rb["score"]) + _sgn(hu) + _sgn(rv["score"])
    rule = "生體、比和、體剋 +1，體生（洩）、剋體 −1"
    q = chart_kind(c) == "question"                        # 問事：說法換成占事（過程、雙方、結果），規則不變
    return [
        Direction("overview", _d(ov),
                  f"本卦{rb['label']}（{_d(rb['score'])}，算兩票）、互卦{_d(hu)}、變卦{_d(rv['score'])}，合計 {_pm(ov)}"
                  "（規則：本卦體用為主算兩票，互卦、變卦各一票；吉 +1、平 0、凶 −1，合計 ≥1 吉、≤−1 凶）",
                  ["meihua.tiyong", "meihua.tiyong.hu", "meihua.tiyong.bian", "meihua.ben"]),
        Direction("personality", "平", "自己（體卦）為描述，不判吉凶" if q else "性格段為描述，不判吉凶（看體卦）", ["meihua.ti", "meihua.ben"]),
        Direction("career", _d(hu), f"{'過程' if q else '事業'}看互卦（事情的中段與過程）：{h1['text']}、{h2['text']}，合計 {_pm(hu)}（規則：{rule}）",
                  ["meihua.tiyong.hu", "meihua.hu"]),
        Direction("love", _d(rb["score"]), f"{'雙方' if q else '感情'}看本卦體用（體為自己、用為對方）：{_rel_text(rb)}（規則：{rule}）",
                  ["meihua.tiyong", "meihua.yong", "meihua.ti"]),
        Direction("wealth", _d(rv["score"]), f"{'結果' if q else '財運'}看變卦（事情的結局）：{_rel_text(rv)}（規則：{rule}）",
                  ["meihua.tiyong.bian", "meihua.bian"]),
        Direction("year", _d(rl["score"]), f"今年流年地支對體卦：{_rel_text(rl)}（課程延伸，比照卦氣；規則：{rule}）",
                  ["meihua.liunian", "meihua.ti"]),
    ]


# ---------------------------------------------------------------- 小六壬（12-2 加映）
_XLR_RULE = "規則：大安、速喜、小吉為吉；留連、赤口、空亡為凶"


def _xiaoliuren_directions(c: ChartData) -> list[Direction]:
    """小六壬一課只落一宮：總論與事業、感情、財運、時機都看時上落宮的吉凶（主專案問事也是不分主題、只看落宮）；
    只有三宮走勢看月上、日上、時上三宮的組合。時辰不明時上不猜，六段都是平。"""
    p = c.payload
    res, luck = p.get("result"), p.get("luck")
    if not res:
        why = "時辰不明，時上沒有落宮，不判吉凶（十二時辰各落哪一宮見十二時辰候選）"
        out = [Direction("overview", "平", why, ["xiaoliuren.result", "xiaoliuren.candidates"]),
               Direction("personality", "平", "時辰不明，三宮走勢只看得到月上、日上，時上待定",
                         ["xiaoliuren.path", "xiaoliuren.step.month", "xiaoliuren.step.day"])]
        return out + [Direction(k, "平", why, ["xiaoliuren.result", "xiaoliuren.candidates"]) for k in ("career", "love", "wealth", "year")]
    d = "吉" if luck == "吉" else "凶"
    seq = "、".join(f"{s['label']}{s['palace']}（{s['luck']}）" for s in p["steps"])
    out = [Direction("overview", d, f"時上落{res}，六宮表中{res}為{luck}（{_XLR_RULE}）", ["xiaoliuren.result", "xiaoliuren.step.hour"]),
           Direction("personality", {"三宮皆吉": "吉", "三宮皆凶": "凶"}.get(p["pattern"], "平"),
                     f"{seq}：{p['pattern']}（規則：三宮皆吉為吉、三宮皆凶為凶、吉凶互見為平）",
                     ["xiaoliuren.path", "xiaoliuren.step.month", "xiaoliuren.step.day", "xiaoliuren.step.hour"])]
    for key, topic in (("career", "事業"), ("love", "感情"), ("wealth", "財運")):
        out.append(Direction(key, d, f"問{topic}一樣看時上落宮：{res}（{luck}）；一課只落一宮，各類事情同一個吉凶，差別在知識卡的問事讀法",
                             ["xiaoliuren.result"]))
    out.append(Direction("year", d, f"時上{res}（{luck}），宜忌：{c.fact('xiaoliuren.advice').value}；一課只管眼前這件事，不推流年",
                         ["xiaoliuren.advice", "xiaoliuren.result"]))
    return out


# ---------------------------------------------------------------- 大六壬（12-7）
# 傳神（或上神）五行對日干：沿用主專案 liuren_regime 的規則——生我、比和、我剋為順（+1），我生（洩）、剋我為逆（−1）
_LR_REL = {"生我": 1, "比和": 1, "我剋": 1, "我生": -1, "剋我": -1}
_LR_RULE = "規則：傳神對日干 生我、比和、我剋 +1，我生、剋我 −1；吉將（貴人、六合、青龍、太常、太陰、天后）+1、凶將 −1"
_sg = lambda n: f"{n:+d}".replace("-", "−")   # noqa: E731


def _liuren_directions(c: ChartData) -> list[Direction]:
    from fortune.liuren.engine import GENERAL_IDS, GENERALS, liqin_of_branch
    p = c.payload
    out: list[Direction] = []
    chuan = []
    for x in p["chuan"]:
        r, g = _LR_REL[x["relation"]], (1 if x["good_general"] else -1)
        chuan.append((r + g, f"{x['pos']}{x['branch']}：{x['liuqin']}（{x['relation']}）{_sg(r)}、{x['general']}{_sg(g)}",
                      [x["id"], f"liuren.jiang.{GENERAL_IDS[GENERALS.index(x['general'])]}"]))
    total = sum(s for s, _w, _e in chuan)
    out.append(Direction("overview", _d(total), f"三傳神將合計 {_sg(total)}：" + "；".join(w for _s, w, _e in chuan) + f"（{_LR_RULE}）",
                         ["liuren.chuan.chu", "liuren.chuan.zhong", "liuren.chuan.mo", "liuren.kind"]))
    out.append(Direction("personality", "平", f"課體段描述事情的型態（{p['kind']}，九宗門「{p['men']}」），不判吉凶", ["liuren.kind", "liuren.plate"]))
    k1, k3 = p["courses"][0], p["courses"][2]
    _lq1, r1 = liqin_of_branch(p["day_elem"], k1["upper"])
    _lq3, r3 = liqin_of_branch(k3["lower_elem"], k3["upper"])
    s = _LR_REL[r1] + _LR_REL[r3]
    out.append(Direction("career", _d(s), f"干上神{k1['upper']}對日干{p['day_stem']}：{r1}{_sg(_LR_REL[r1])}；支上神{k3['upper']}對日支{p['day_branch']}：{r3}{_sg(_LR_REL[r3])}"
                         "（干上是問事的人，支上是對方或事情本身；生我、比和、我剋 +1，我生、剋我 −1）",
                         ["liuren.ke.1", "liuren.ke.3", "liuren.day"]))
    for key, (sc, why, ev) in zip(("love", "wealth", "year"), chuan):
        out.append(Direction(key, _d(sc), f"{why}（{_LR_RULE}）", ev))
    return out


def judging(system: str, kind: str | None = None) -> bool:
    """這張盤要不要判吉凶：使用者 2026-12-11 定「整個系統不判吉凶」（設定 judge_directions），問事（占事）照舊判。"""
    if system not in ("bazi", "ziwei", "hecan") or kind == "question":
        return True
    from fortune.config import get_settings
    return get_settings().judge_directions


def neutral(reason: str) -> str:
    """把判定理由裡的分數、總分與門檻拿掉，只留中性的重點（哪個化祿入本宮、哪個忌沖…）。"""
    import re
    r = re.sub(r"（規則：.*?）\s*$", "", reason)
    r = re.sub(r"，?總分 [+\-−]?\d+[：:]", "：", r)
    r = re.sub(r"\s*[+\-−]\d+(?=[（；]|$)", "", r)
    r = re.sub(r"\s+0(?=[（；]|$)", "", r)
    r = r.replace("，不判吉凶", "").replace("不判吉凶", "描述")
    return r.strip()


def unjudge(dirs: list[Direction], system: str, kind: str | None) -> list[Direction]:
    """不判吉凶時：方向留空、理由改成中性重點（計分程式照跑，只是不給結論；改設定就能恢復）。"""
    if judging(system, kind):
        return dirs
    return [Direction(d.key, "", neutral(d.reason), d.evidence) for d in dirs]


def directions(chart: ChartData) -> list[Direction]:
    return unjudge(_judged_directions(chart), chart.system, chart_kind(chart))


def _judged_directions(chart: ChartData) -> list[Direction]:
    if chart.system == "meihua":
        return _meihua_directions(chart)
    if chart.system == "xiaoliuren":
        return _xiaoliuren_directions(chart)
    if chart.system == "liuren":
        return _liuren_directions(chart)
    return {"bazi": _bazi_directions, "ziwei": _ziwei_directions}[chart.system](chart)
