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


def month_facts(c, months: dict[int, list[int]], start: date, end: date, rules, tz, Fact, purposes=None) -> list:
    """逐月：months＝{流年: [農曆月]}，只看和 start–end 重疊的日期段（流月天干在節氣換干時分段）。
    purposes：[(id 尾碼, 用途名, 宮名組)]，預設三種用途；問題模式傳問題對應的宮。"""
    from fortune.chart import ziwei_liuyue_segments
    segs = []                                      # (年, 起, 訖, 天干)
    for y, ns in months.items():
        for n in ns:
            for a, e, stem, _ in ziwei_liuyue_segments(y, n, rules, tz):
                if a <= end and start <= e:
                    segs.append((y, max(a, start), min(e, end), stem))
    if not segs:
        return []
    segs.sort(key=lambda x: x[1])
    merged: list[tuple[int, date, date, str]] = []
    for y, a, e, stem in segs:                     # 相鄰、同一流年、同一天干的段落合併（農曆月分界不影響天干時）
        if merged and merged[-1][0] == y and merged[-1][3] == stem and (a - merged[-1][2]).days <= 1:
            merged[-1] = (y, merged[-1][1], e, stem)
        else:
            merged.append((y, a, e, stem))
    segs = merged
    out = []
    for key, title, targets in purposes or PURPOSES:
        rows = [(f"國曆 {a:%Y/%m/%d}–{e:%m/%d}（{stem}干）", *judge(c, stem, y, rules.sihua_variant, targets)) for y, a, e, stem in segs]
        out.append(Fact(id=f"ziwei.shiji.month.{key}", group="時機挑選", label=f"逐月時機・{title}（{'、'.join(targets)}）",
                        value=_sort(rows), note="依流月天干四化飛入流年宮位判定；同一個農曆月若在節氣換干，分段列出", how=HOW))
    return out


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
    for key, title, targets in purposes or PURPOSES:
        rows = [(f"{d:%m/%d}（{gz}日）", *judge(c, stem, ly, rules.sihua_variant, targets)) for d, gz, stem, ly in info]
        out.append(Fact(id=f"ziwei.shiji.day.{key}", group="時機挑選", label=f"逐日時機・{title}（{'、'.join(targets)}）",
                        value=_sort(rows), note=f"{days[0]:%Y/%m/%d}–{days[-1]:%m/%d} 依流日天干四化飛入流年宮位判定（擇日精簡版，只看四化，不看時辰與個人沖煞）",
                        how=HOW))
    return out


def block(facts) -> list[dict]:
    """解讀結果直接顯示的時機挑選清單（不靠 AI 寫）：[{id, label, value, note}]，逐月在前、逐日在後。"""
    return [{"id": f.id, "label": f.label, "value": f.value, "note": f.note}
            for f in sorted((f for f in facts if f.group == "時機挑選"), key=lambda f: (".day." in f.id, f.id))]
