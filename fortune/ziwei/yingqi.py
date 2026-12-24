"""紫占應期（使用者 2026-12-17 同意的計畫，推算方法選 A、分界直接用校正結果）。

從問事當下往後，逐月（範圍在 31 天以內時逐日）看那個月（日）的天干四化有沒有打到占盤的主看宮位：
- 壓力：化忌入 3、化忌沖 2、這個月的化忌和占盤化忌在同一條線（疊占盤化忌）再加 2、流月（流日）擎羊或陀羅在主看宮位每顆 1、
  流月命宮走到主看宮位 1（逐日不看命宮）。
- 推力：化祿入 3、化權或化科入 2、流月命宮走到主看宮位 1。壓力和推力分開，不抵銷。
宮名照占盤自己的宮位（不是流年宮名：占盤只有一層）。
應期照吉凶：吉看最有利、凶看最該注意、吉凶參半兩邊都列、平列分數較高的一邊（都弱就寫沒有特別集中）。
第一名一定列，第二名達八成才列，同分的其他月份註明個數。
範圍：問題裡有寫時間（下個月、這個月、年底前、今年、某年某月、某年）照寫的，沒寫就看問事當下起 12 個月。
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from fortune.ziwei import engine as Z

ID = "zizhan.應期"
LIST_ID = "zizhan.逐月"
# 強弱分界（≥ 強、≥ 中，其餘弱）：1000 個合成問事時間 × 十二宮，12 個月內分數最高那個月的分佈（逐日用其中 300 個時間 × 30 天）；
# 使用者 2026-12-17 同意直接用校正結果。分數是整數跳動，逐月壓力的「強」約 38%（4 分）、改 5 分會掉到 16%，取較接近四分之一的 4 分；
# 其餘：逐月推力 強 25%／中 45%／弱 30%，逐日壓力 28／45／27，逐日推力 14／52／34
LEVELS = {"月": {"壓力": (4.0, 3.0), "推力": (4.0, 3.0)}, "日": {"壓力": (4.0, 3.0), "推力": (4.0, 3.0)}}
HOW = ("紫占應期（使用者 2026-12-17 同意，方法 A）：從問事當下往後，逐月（31 天以內逐日）看那個月（日）的天干四化打到占盤主看宮位的輕重；"
       "壓力：化忌入 3、化忌沖 2、疊占盤化忌再加 2、流月（流日）擎羊或陀羅在主看宮位每顆 1、流月命宮走到主看宮位 1；"
       "推力：化祿入 3、化權或化科入 2、流月命宮走到主看宮位 1；壓力和推力分開、不抵銷。宮名照占盤自己的宮位。"
       "應期照吉凶：吉看最有利、凶看最該注意、吉凶參半兩邊都列、平列分數較高的一邊；第一名一定列，第二名達八成才列。強弱：4 分以上強、3 分以上中，其餘弱（逐月、逐日相同；1000 個合成問事時間校正）。")


def level(unit: str, side: str, n: float) -> str:
    hi, mid = LEVELS[unit][side]
    return "強" if n >= hi else "中" if n >= mid else "弱"


# ---------------------------------------------------------------- 範圍
def window(focus: str | None, ask: date) -> tuple[date, date, str]:
    """問題裡的時間 → (起, 訖, 說明)；起日不早於問事當天。"""
    from fortune.reading.question_reading import when_of
    t = focus or ""
    def month_range(y: int, m: int) -> tuple[date, date]:
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        return date(y, m, 1), nxt - timedelta(days=1)
    if re.search(r"下個月|下个月|下月", t):
        a, e = month_range(ask.year + (ask.month == 12), ask.month % 12 + 1)
        return a, e, f"下個月（國曆 {a:%Y/%m}）"
    if re.search(r"這個月|这个月|本月", t):
        a, e = month_range(ask.year, ask.month)
        return max(a, ask), e, f"這個月（國曆 {a:%Y/%m}）"
    w = when_of(t, ask)
    if w and re.match(r"^\d{4}-\d{2}$", w):
        a, e = month_range(int(w[:4]), int(w[5:]))
        if e >= ask:
            return max(a, ask), e, f"國曆 {a:%Y/%m}"
    if w and w.startswith("year:"):
        y = int(w[5:])
        a, e = date(y, 1, 1), date(y, 12, 31)
        if e >= ask:
            return max(a, ask), e, f"{y} 年"
    if re.search(r"年底|年末|今年|年內|年内", t):
        return ask, date(ask.year, 12, 31), f"到今年年底（國曆 {ask:%Y/%m/%d}–{ask.year}/12/31）"
    end = ask + timedelta(days=364)
    return ask, end, f"問事當下起 12 個月（國曆 {ask:%Y/%m/%d}–{end:%Y/%m/%d}）"


# ---------------------------------------------------------------- 計分
def score(c, stem: str, year: int, ns, main: str, rules):
    """一個流月（ns＝農曆月；逐日傳 None）或流日的天干，對占盤主看宮位：(壓力, 推力, 壓力理由, 推力理由, 壓力事件, 推力事件)。"""
    from fortune.chart import _ziwei_doujun
    from fortune.ziwei.shaji import _yang_tuo
    life = Z.BRANCHES.index(c.palace("命宮").branch)
    name = lambda b: Z.PALACE_NAMES[(life - b) % 12]  # noqa: E731
    t = Z.BRANCHES.index(c.palace(main).branch)
    opp = (t + 6) % 12
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    variant = rules.sihua_variant
    ji0 = next((Z.BRANCHES.index(p.branch) for p in c.palaces for s, h in p.hua.items() if h == "化忌"), None)
    unit = "流月" if ns else "流日"
    neg = pos = 0.0
    why_n, why_p = [], []
    ev_n = ev_p = None
    best_n = best_p = 0
    ji = False
    for s, h in zip(Z.sihua_for(stem, variant), Z.HUA_NAMES):
        b = star_b.get(s)
        if b is None:
            continue
        if b == t and h == "化忌":
            neg += 3; why_n.append(f"{s}化忌入占盤{main}"); ji = True
            if 3 > best_n: best_n, ev_n = 3, ("化忌", "入")
        elif b == t:
            pts = 3 if h == "化祿" else 2
            pos += pts; why_p.append(f"{s}{h}入占盤{main}")
            if pts > best_p: best_p, ev_p = pts, (h, "入")
        elif b == opp and h == "化忌":
            neg += 2; why_n.append(f"{s}化忌入占盤{name(b)}、沖{main}"); ji = True
            if 2 > best_n: best_n, ev_n = 2, ("化忌", "沖")
    if ji and ji0 in (t, opp):
        neg += 2; why_n.append("疊占盤化忌")
    for s, b in zip(("擎羊", "陀羅"), _yang_tuo(stem)):
        if b == t:
            neg += 1; why_n.append(f"{unit}{s}在占盤{main}")
    if ns:
        doujun = _ziwei_doujun(c, year, rules)
        if t in {(doujun + n - 1) % 12 for n in ns}:
            neg += 1; pos += 1
            why_n.append(f"流月命宮走到占盤{main}（這件事被引動）"); why_p.append(f"流月命宮走到占盤{main}")
    return neg, pos, why_n, why_p, ev_n, ev_p


def rows_for(c, start: date, end: date, main: str, rules, tz) -> tuple[str, list]:
    """範圍內逐月（31 天以內逐日）的分數：(單位「月」／「日」, [(文字, 起, 訖, 壓力, 推力, 壓力理由, 推力理由, 壓力事件, 推力事件)])。"""
    from fortune.period import Period, _ziwei_months
    from fortune.ziwei.shiji import segments
    if (end - start).days + 1 <= 31:
        from fortune.bazi import engine as E
        from fortune.chart import ziwei_month_of
        out = []
        d = start
        while d <= end:
            dp = E.day_pillar_of(datetime.combine(d, datetime.min.time()))
            ly, _ = ziwei_month_of(d, rules.leap_month)
            out.append((f"國曆 {d:%Y/%m/%d}（{dp.gz}日）", d, d, *score(c, dp.stem, ly, None, main, rules)))
            d += timedelta(days=1)
        return "日", out
    months = _ziwei_months(Period(start, end, None, span=True), rules.leap_month)
    segs = segments(months, start, end, rules, tz)
    return "月", [(f"國曆 {a:%Y/%m/%d}–{e:%m/%d}（{stem}干）", a, e, *score(c, stem, y, ns, main, rules)) for y, a, e, stem, ns in segs]


def _top(rows: list, i: int) -> list:
    xs = sorted((r for r in rows if r[i] > 0), key=lambda r: (-r[i], r[1]))
    return xs[:1] + [r for r in xs[1:2] if r[i] >= 0.8 * xs[0][i]] if xs else []


def pick(rows: list, verdict: str, unit: str) -> list[tuple[str, list]]:
    """照吉凶挑應期：[(壓力／推力, 那幾列)]。"""
    bad, good = _top(rows, 3), _top(rows, 4)
    if verdict == "吉":
        return [("推力", good)]
    if verdict == "凶":
        return [("壓力", bad)]
    if verdict == "吉凶參半":
        return [("壓力", bad), ("推力", good)]
    nb, ng = (bad[0][3] if bad else 0), (good[0][4] if good else 0)
    if level(unit, "壓力", nb) == "弱" and level(unit, "推力", ng) == "弱":
        return []
    return [("壓力", bad)] if nb >= ng else [("推力", good)]


def _merge(picked: list, unit: str) -> list[dict]:
    """同一段同時是最該注意與最有利（吉凶參半時）只列一次，side 寫「兩者都有」。"""
    out: dict = {}
    for side, r in picked:
        n = r[3] if side == "壓力" else r[4]
        lv = f"{side}{level(unit, side, n)}"
        if r[1] in out:
            out[r[1]].update(side="兩者都有", level=out[r[1]]["level"] + "、" + lv, score=max(out[r[1]]["score"], n))
        else:
            out[r[1]] = {"text": r[0], "start": r[1].isoformat(), "end": r[2].isoformat(), "side": side, "level": lv, "score": n}
    return sorted(out.values(), key=lambda m: m["start"])


def facts(c, focus: str | None, ask: date, main: str, matter: str, verdict: str, company: bool, rules, tz, Fact):
    """應期與逐月清單兩條事實，另回傳給畫面與問事紀錄用的結構。"""
    from fortune.ziwei import events as EV
    from fortune.ziwei.shiji import _sort
    start, end, wtext = window(focus, ask)
    unit, rows = rows_for(c, start, end, main, rules, tz)
    if not rows:
        return [], None
    seen: set[str] = set()

    def look(ev):
        e = EV.lookup(ev[0], ev[1], main, matter, company) if ev else None
        if not e:
            return ""
        if e in seen:
            return "；可能的樣子同上"
        seen.add(e)
        return f"；可能的樣子：{e}"

    from fortune.ziwei import star_traits as ST

    def line(r, side):
        i, why, ev = (3, 5, 7) if side == "壓力" else (4, 6, 8)
        return f"{r[0]}，{side}{level(unit, side, r[i])}（{r[i]:g} 分：{'、'.join(r[why])}{look(r[ev])}{ST.tag([w for w in r[why] if '化' in w])}）"

    def more(top, i):
        n = sum(1 for r in rows if r[i] == top[0][i]) - sum(1 for r in top if r[i] == top[0][i]) if top else 0
        return f"（另有 {n} 個{'月' if unit == '月' else '天'}同分，見逐{unit}清單）" if n > 0 else ""
    chosen = pick(rows, verdict, unit)
    ying = "；".join(line(r, side) for side, rs in chosen for r in rs) + "".join(more(rs, 3 if side == "壓力" else 4) for side, rs in chosen)
    word = {"吉": "最可能成事、有結果的時候", "凶": "最可能出狀況的時候", "吉凶參半": "有結果也可能出狀況的時候", "平": "分數最高的時候"}[verdict]
    bad, good = _top(rows, 3), _top(rows, 4)
    none_txt = "沒有特別集中的月份" if unit == "月" else "沒有特別集中的日子"
    value = (f"應期（{word}）：{ying or none_txt}"
             f"｜最該注意：{'；'.join(line(r, '壓力') for r in bad) or '沒有'}｜最有利：{'；'.join(line(r, '推力') for r in good) or '沒有'}")
    f1 = Fact(id=ID, group="紫占應期", label=f"應期（看占盤{main}・{wtext}）", value=value,
              note=f"程式照吉凶（{verdict}）挑出；逐{unit}輕重見逐{unit}清單；只說時間傾向，不保證哪一天一定發生", how=HOW)
    # 流月命宮引動在分數上兩邊都算；清單只寫一次（列在助力那邊、註明被引動）
    lst = [(r[0], [w + "（這件事被引動）" if w.startswith("流月命宮") else w for w in r[6]],
            [w for w in r[5] if not w.startswith("流月命宮")]) for r in rows]
    f2 = Fact(id=LIST_ID, group="紫占應期", label=f"逐{unit}清單（占盤{main}）", value=_sort(lst),
              note=f"{start:%Y/%m/%d}–{end:%Y/%m/%d}；有利＝四化進來的助力，要避開＝化忌入、沖或羊陀；流月命宮走到算引動（兩邊都有）", how=HOW)
    picked = [(side, r) for side, rs in chosen for r in rs]
    # 隨便猜也會中的比例（月份對照用）：應期碰到的國曆月份數 ÷ 範圍內的國曆月份數；逐日（一個月內）的不做月份對照
    ym = lambda d: (d.year, d.month)  # noqa: E731
    all_m = {ym(start + timedelta(days=i)) for i in range((end - start).days + 1)}
    hit_m = {ym(r[1] + timedelta(days=i)) for _, r in picked for i in range((r[2] - r[1]).days + 1)}
    info = {"unit": unit, "window": {"start": start.isoformat(), "end": end.isoformat(), "text": wtext},
            "months": _merge(picked, unit),
            "chance": round(len(hit_m) / len(all_m), 4) if unit == "月" and all_m else None}
    return [f1, f2], info
