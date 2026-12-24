"""時機挑選（擇日精簡版，使用者 2026-12-16 同意）：在指定時段裡，逐月（流月）或逐日（流日）看四化對三種用途的影響。

用途與宮位（使用者確認的對應；公司盤、個人盤都適用，宮名用流年的宮名）：
- 文書、申請、貸款、撥款 → 父母宮（公司盤：銀行、主管機關、上游）
- 開工、動土、廠房或居家 → 田宅宮、官祿宮
- 營運、業績、收入 → 官祿宮、財帛宮
判定：化祿、化權、化科飛入這些宮＝有利（化科偏文書順利、化祿偏資源進來）；化忌飛入或飛到對宮沖＝要避開；
兩種都有＝好壞並存（跡象同時存在，不抵銷）；都沒有＝平。只說時機傾向，不保證哪一天一定撥款或開工。
"""
from __future__ import annotations

from datetime import date

from fortune.ziwei import engine as Z

PURPOSES = [("文書", "文書、申請、貸款、撥款", ("父母宮",)),
            ("開工", "開工、動土、廠房或居家", ("田宅宮", "官祿宮")),
            ("營運", "營運、業績、收入", ("官祿宮", "財帛宮"))]
HOW = ("時機挑選（擇日精簡版，使用者 2026-12-16 同意）：每個流月（或流日）的天干四化飛入流年的哪一宮；"
       "化祿、化權、化科入用途對應的宮＝有利，化忌入該宮或沖該宮（入對宮）＝要避開，兩者都有＝好壞並存，都沒有＝平。"
       "文書、申請、貸款看父母宮；開工、動土看田宅宮與官祿宮；營運看官祿宮與財帛宮。只說時機傾向，不保證結果。")


def judge(c, stem: str, year: int, variant: str, targets: tuple[str, ...]) -> tuple[list[str], list[str]]:
    """某個天干的四化，對流年 year 的 targets 宮：(有利理由, 避開理由)。"""
    yb = (year - 4) % 12
    name = lambda b: Z.PALACE_NAMES[(yb - b) % 12]  # noqa: E731
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    good, bad = [], []
    for s, h in zip(Z.sihua_for(stem, variant), Z.HUA_NAMES):
        if s not in star_b:
            continue
        b = star_b[s]
        if h != "化忌" and name(b) in targets:
            good.append(f"{s}{h}入流年{name(b)}")
        elif h == "化忌" and name(b) in targets:
            bad.append(f"{s}化忌入流年{name(b)}")
        elif h == "化忌" and name((b + 6) % 12) in targets:
            bad.append(f"{s}化忌入流年{name(b)}、沖{name((b + 6) % 12)}")
    return good, bad


def _sort(rows: list[tuple[str, list[str], list[str]]]) -> str:
    """rows＝[(時間文字, 有利, 避開)] → 「有利：…｜好壞並存：…｜要避開：…｜其他平」。"""
    good = [f"{w}（{'、'.join(g)}）" for w, g, b in rows if g and not b]
    mixed = [f"{w}（{'、'.join(g + b)}）" for w, g, b in rows if g and b]
    bad = [f"{w}（{'、'.join(b)}）" for w, g, b in rows if b and not g]
    parts = [f"有利：{'；'.join(good)}" if good else "有利：沒有",
             *([f"好壞並存：{'；'.join(mixed)}"] if mixed else []),
             f"要避開：{'；'.join(bad)}" if bad else "要避開：沒有"]
    if len(good) + len(mixed) + len(bad) < len(rows):
        parts.append("其他時間平")
    return "｜".join(parts)


def month_facts(c, months: dict[int, list[int]], start: date, end: date, rules, tz, Fact, purposes=None,
                cur_of=None, company: bool = False) -> list:
    """逐月：months＝{流年: [農曆月]}，只看和 start–end 重疊的日期段（流月天干在節氣換干時分段）。
    purposes：[(id 尾碼, 用途名, 宮名組[, 事項 key])]，預設三種用途；問題模式、主題解讀等傳對應的宮（事項 key 用來附事件對照）。
    cur_of：日期 → 當時的大限宮（疊忌用；None 時不看大限）。另列「最該注意與最有利的月份」（month_score 排序）。"""
    segs = segments(months, start, end, rules, tz)
    if not segs:
        return []
    out = []
    for key, title, targets, *rest in purposes or PURPOSES:
        rows = [(f"國曆 {a:%Y/%m/%d}–{e:%m/%d}（{stem}干）", *judge(c, stem, y, rules.sihua_variant, targets)) for y, a, e, stem, _ in segs]
        out.append(Fact(id=f"ziwei.shiji.month.{key}", group="時機挑選", label=f"逐月時機・{title}（{'、'.join(targets)}）",
                        value=_sort(rows), note="依流月天干四化飛入流年宮位判定；同一個農曆月若在節氣換干，分段列出", how=HOW))
        scored = [(f"國曆 {a:%Y/%m/%d}–{e:%m/%d}（{stem}干）", a, *month_score(c, stem, y, ns, targets, cur_of(a) if cur_of else None, rules))
                  for y, a, e, stem, ns in segs]
        f = focus_fact(key, title, targets, scored, (rest[0] if rest else None), company, Fact)
        if f is not None:
            out.append(f)
    return out


def segments(months: dict[int, list[int]], start: date, end: date, rules, tz) -> list[tuple[int, date, date, str, set]]:
    """流月日期段：[(流年, 起, 訖, 天干, {農曆月})]，只留和 start–end 重疊的部分；相鄰、同流年、同天干的段落合併。"""
    from fortune.chart import ziwei_liuyue_segments
    segs = []                                      # (年, 起, 訖, 天干, {農曆月})
    for y, ns in months.items():
        for n in ns:
            for a, e, stem, _ in ziwei_liuyue_segments(y, n, rules, tz):
                if a <= end and start <= e:
                    segs.append((y, max(a, start), min(e, end), stem, {n}))
    segs.sort(key=lambda x: x[1])
    merged: list[tuple[int, date, date, str, set]] = []
    for y, a, e, stem, ns in segs:                 # 相鄰、同一流年、同一天干的段落合併（農曆月分界不影響天干時）
        if merged and merged[-1][0] == y and merged[-1][3] == stem and (a - merged[-1][2]).days <= 1:
            merged[-1] = (y, merged[-1][1], e, stem, merged[-1][4] | ns)
        else:
            merged.append((y, a, e, stem, ns))
    return merged


def day_facts(c, days: list[date], rules, Fact, purposes=None) -> list:
    """逐日（擇日精簡版）：每天的流日天干四化對三種用途。"""
    from fortune.bazi import engine as E
    from fortune.chart import ziwei_month_of
    from datetime import datetime
    if not days:
        return []
    out = []
    info = []
    for d in days:
        dp = E.day_pillar_of(datetime.combine(d, datetime.min.time()))
        ly, _ = ziwei_month_of(d, rules.leap_month)
        info.append((d, dp.gz, dp.stem, ly))
    for key, title, targets, *_ in purposes or PURPOSES:
        rows = [(f"{d:%m/%d}（{gz}日）", *judge(c, stem, ly, rules.sihua_variant, targets)) for d, gz, stem, ly in info]
        out.append(Fact(id=f"ziwei.shiji.day.{key}", group="時機挑選", label=f"逐日時機・{title}（{'、'.join(targets)}）",
                        value=_sort(rows), note=f"{days[0]:%Y/%m/%d}–{days[-1]:%m/%d} 依流日天干四化飛入流年宮位判定（擇日精簡版，只看四化，不看時辰與個人沖煞）",
                        how=HOW))
    return out


# ---------------------------------------------------------------- 月份輕重（使用者 2026-12-17 同意：疊忌、流月羊陀、流月命宮引動都算；宮名照流年）
HOW_FOCUS = ("月份輕重（使用者 2026-12-17 定版）：每個流月對主看宮位（流年宮名）計分，壓力與推力分開、不抵銷。"
             "壓力：流月化忌入 3、化忌沖 2、流月化忌和流年或大限化忌在同一條線（疊忌）再加 2、流月擎羊或陀羅在主看宮位每顆 1、流月命宮走到主看宮位 1；"
             "推力：流月化祿入 3、化權或化科入 2、流月命宮走到主看宮位 1。分數最高的月份是最該注意（壓力）與最有利（推力），第二名達八成才列，同分的其他月份註明個數；強弱：壓力 5 分以上強、3 分以上中，推力 4 分以上強、3 分以上中，其餘弱。")
# 強弱分界（≥ 強、≥ 中，其餘弱；使用者 2026-12-17 確認）：1000 張合成盤 × 6 宮的分佈（最該注意那個月壓力 5 分以上約 28%、2 分以下約 25%；最有利那個月推力 4 分以上約 25%、2 分以下約 29%）
MONTH_LEVELS = {"壓力": (5.0, 3.0), "推力": (4.0, 3.0)}   # 最該注意、最有利那個月：約四分之一強、三分之一弱


def month_level(side: str, n: float) -> str:
    hi, mid = MONTH_LEVELS[side]
    return "強" if n >= hi else "中" if n >= mid else "弱"


def month_score(c, stem: str, year: int, ns, targets: tuple[str, ...], cur, rules):
    """一個流月（天干 stem、流年 year、農曆月 ns）對 targets（流年宮名）的 (壓力分, 推力分, 壓力理由, 推力理由, 壓力事件, 推力事件)；
    事件＝(化, 入／沖)，給事件對照用（取分數最高的那一項）。"""
    from fortune.chart import _ziwei_doujun
    from fortune.ziwei.shaji import _yang_tuo
    yb = (year - 4) % 12
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    variant = rules.sihua_variant
    ji_y = star_b.get(Z.sihua_for(Z.STEMS[(year - 4) % 10], variant)[3])
    ji_d = star_b.get(Z.sihua_for(cur.stem, variant)[3]) if cur is not None else None
    doujun = _ziwei_doujun(c, year, rules)
    lives = {(doujun + n - 1) % 12 for n in ns}
    neg = pos = 0
    why_n, why_p = [], []
    ev_n = ev_p = None
    best_n = best_p = 0
    for T in targets:
        t = (yb - Z.PALACE_NAMES.index(T)) % 12
        line = {t, (t + 6) % 12}
        month_ji = False
        for s, h in zip(Z.sihua_for(stem, variant), Z.HUA_NAMES):
            b = star_b.get(s)
            if b is None:
                continue
            if b == t and h == "化忌":
                neg += 3; why_n.append(f"{s}化忌入流年{T}"); month_ji = True
                if 3 > best_n: best_n, ev_n = 3, ("化忌", "入")
            elif b == t:
                pts = 3 if h == "化祿" else 2
                pos += pts; why_p.append(f"{s}{h}入流年{T}")
                if pts > best_p: best_p, ev_p = pts, (h, "入")
            elif b == (t + 6) % 12 and h == "化忌":
                neg += 2; why_n.append(f"{s}化忌入流年{Z.PALACE_NAMES[(yb - b) % 12]}、沖{T}"); month_ji = True
                if 2 > best_n: best_n, ev_n = 2, ("化忌", "沖")
        if month_ji and (ji_y in line or ji_d in line):
            neg += 2; why_n.append("疊" + "、".join(x for x, j in (("流年化忌", ji_y), ("大限化忌", ji_d)) if j in line))
        for s, b in zip(("擎羊", "陀羅"), _yang_tuo(stem)):
            if b == t:
                neg += 1; why_n.append(f"流月{s}在流年{T}")
        if t in lives:
            neg += 1; pos += 1
            why_n.append(f"流月命宮走到流年{T}（這件事被引動）"); why_p.append(f"流月命宮走到流年{T}")
    return neg, pos, why_n, why_p, ev_n, ev_p


def _top(rows: list, i: int) -> list:
    """rows 依第 i 欄分數排序，取最高的一個；第二名達八成才列。"""
    xs = sorted((r for r in rows if r[i] > 0), key=lambda r: (-r[i], r[1]))
    return xs[:1] + [r for r in xs[1:2] if r[i] >= 0.8 * xs[0][i]] if xs else []


def focus_fact(key: str, title: str, targets, scored: list, matter: str | None, company: bool, Fact):
    """scored＝[(時間文字, 起日, 壓力, 推力, 壓力理由, 推力理由, 壓力事件, 推力事件)] → 「最該注意與最有利的月份」事實。"""
    if not scored:
        return None
    from fortune.ziwei import events as EV
    bad, good = _top(scored, 2), _top(scored, 3)
    if not bad and not good:
        return None
    tgt = targets[0] if len(targets) == 1 else None

    seen: set[str] = set()

    from fortune.ziwei import star_traits as ST

    def look(ev, why=()):
        st = ST.tag([w for w in why if "化" in w])          # 星曜特性（2026-12-24）：每個月都說是哪顆星、為了什麼
        return look0(ev) + st

    def look0(ev):
        if not (ev and tgt and matter):
            return ""
        e = EV.lookup(ev[0], ev[1], tgt, matter, company)
        if not e:
            return ""
        if e in seen:
            return "；可能的樣子同上"
        seen.add(e)
        return f"；可能的樣子：{e}"
    def more(top, i):                              # 同分但沒列出的月份數（不讓同樣重的月份被藏起來）
        n = sum(1 for r in scored if r[i] == top[0][i]) - sum(1 for r in top if r[i] == top[0][i]) if top else 0
        return f"（另有 {n} 個月同分，見逐月清單）" if n > 0 else ""
    b_txt = ("；".join(f"{r[0]}，壓力{month_level('壓力', r[2])}（{r[2]:g} 分：{'、'.join(r[4])}{look(r[6], r[4])}）" for r in bad) + more(bad, 2)
             if bad else "沒有明顯要注意的月份")
    g_txt = ("；".join(f"{r[0]}，推力{month_level('推力', r[3])}（{r[3]:g} 分：{'、'.join(r[5])}{look(r[7], r[5])}）" for r in good) + more(good, 3)
             if good else "沒有明顯有利的月份")
    return Fact(id=f"ziwei.shiji.focus.{key}", group="時機挑選", label=f"最該注意與最有利的月份・{title}（{'、'.join(targets)}）",
                value=f"最該注意：{b_txt}｜最有利：{g_txt}",
                note="依月份輕重計分排出；同一個月可能同時有壓力與推力，兩邊分開看、不抵銷", how=HOW_FOCUS)


# 主題解讀、對話、完整解讀問時間點：看哪一宮（使用者 2026-12-17 選 A，全部套用）
TOPIC_MATTER = {"person": {"career": "work", "wealth": "money", "love": "love", "people": "people", "health": "health", "study": "study"},
                "company": {"career": "ops", "wealth": "finance", "people": "partner"}}


def purposes_for(focus: str | None = None, topic: str | None = None, company: bool = False):
    """主題或問題 → [(id 尾碼, 名稱, (主看宮位,), 事項 key)]；看不出來回 None（照舊三種用途）。"""
    from fortune.reading.question_reading import classify, matters
    kind = "company" if company else "person"
    m = None
    if topic:
        key = TOPIC_MATTER[kind].get(topic)
        m = next((x for x in matters(kind) if x.key == key), None)
    if m is None and focus:
        m = classify(focus, kind)
    return [("問題", m.name, (m.main,), m.key)] if m else None


def cur_fn(birth, school):
    """日期 → 當時的大限宮（月份輕重的疊忌用）。"""
    from fortune.chart import daxian_age
    c = Z.cast(birth, school=school)
    if "gender" in c.missing:
        return None
    return lambda d: c.current_daxian(daxian_age(birth.birth_date, d, school))


def block(facts) -> list[dict]:
    """解讀結果直接顯示的時機挑選清單（不靠 AI 寫）：[{id, label, value, note}]，逐月在前、逐日在後。"""
    return [{"id": f.id, "label": f.label, "value": f.value, "note": f.note}
            for f in sorted((f for f in facts if f.group == "時機挑選"), key=lambda f: (".day." in f.id, f.id))]
