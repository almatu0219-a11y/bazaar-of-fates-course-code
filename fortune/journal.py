"""驗證日誌：某一年盤上的相關依據（大事紀、問事追蹤自動帶入用）。

只排盤、挑出那一年的事實，不呼叫 AI、不花額度。日誌本身存在使用者的瀏覽器，伺服器不保存。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from fortune.birth import BirthInput
from fortune.chart import cast
from fortune.ziwei.engine import NeedsBirthTime

YEAR_MIN, YEAR_MAX = 1900, 2100


def _wanted(system: str, fid: str, year: int) -> bool:
    if system == "bazi":
        return fid in (f"bazi.liunian.{year}", "bazi.dayun.current")
    return (fid in (f"ziwei.liunian.{year}", "ziwei.daxian.current", f"ziwei.overlay.{year}.sihua")
            or fid.startswith((f"ziwei.health.alert.{year}.", f"ziwei.health.watch.{year}.")))


def year_basis(birth: BirthInput, year: int, school=None, when: str | None = None) -> dict[str, Any]:
    """以該年年中（7 月 1 日；出生在下半年就用出生日）為「當時」排八字與紫微，回傳那一年的流年、當時的大運／大限、紫微流年四化與健康提醒。
    when＝國曆「2020-10」或「2020-10-15」（大事紀填到月或日）：再加上那個月碰到的流月，填到日就再加流日。"""
    if not YEAR_MIN <= year <= YEAR_MAX:
        raise ValueError(f"年份要在 {YEAR_MIN}–{YEAR_MAX} 之間")
    if year < birth.birth_date.year:
        raise ValueError("年份早於出生年")
    period = None
    if when:
        from fortune.period import parse_period
        period = parse_period(when, birth)
        if period.start.year != year:
            raise ValueError("日期和年份不一致")
    as_of = max(date(year, 7, 1), birth.birth_date)     # 出生（成立）在下半年：以出生日為「當時」，不要早於出生
    items: list[dict[str, str]] = []
    notes: list[str] = []
    for system in ("bazi", "ziwei"):
        try:
            chart = cast(system, birth, today=as_of, school=school)
        except NeedsBirthTime:
            notes.append("紫微需要出生時辰，這次只帶入八字的依據")
            continue
        for f in chart.facts:
            if _wanted(system, f.id, year):
                label = f.label.replace("目前", f"{year} 年當時", 1) if f.label.startswith("目前") else f.label
                note = (f.note or "").replace("・今年", "")     # 「今年」是排盤當下的說法，放進日誌會被誤解
                items.append({"system": system, "system_zh": chart.system_zh, "id": f.id,
                              "label": label, "value": f.value.replace("・今年", ""), "note": note})
    if period:
        items += _period_items(birth, period, school, notes)
    return {"year": year, "as_of": as_of.isoformat(), "items": items, "notes": notes}


def _period_items(birth: BirthInput, period, school, notes: list[str]) -> list[dict[str, str]]:
    from fortune.period import period_chart
    out = []
    for system in ("bazi", "ziwei"):
        try:
            chart = period_chart(system, birth, period, school=school)
        except NeedsBirthTime:
            continue                                   # 上面已經提醒過紫微要時辰
        for f in chart.facts:
            layer_hua = f.group == "三層疊宮" and ".sihua." in f.id      # 紫微三層的四化落點（十二宮疊法太長，不存）
            if (f.group in ("流月", "流日") and not f.id.endswith(".start")) or layer_hua:
                out.append({"system": system, "system_zh": chart.system_zh, "id": f.id, "label": f.label, "value": f.value, "note": f.note or ""})
    return out


# ---------------------------------------------------------------- 程式判斷回測（使用者 2026-12-17 同意：只看紫微；20 件以上才提修改）
def judge(birth: BirthInput, year: int, when: str | None, matter: str | None, school=None, with_xiaoxian: bool = True) -> dict[str, Any] | None:
    """那件事（事項 matter）在那一年、那個月，程式當時會怎麼判斷：
    year：主因、壓力與推力的強弱（第 2 項計分）；month（填到月或日才有）：那個月的壓力分、推力分、全年排名、
    有沒有被列為最該注意或最有利（第 4 項月份輕重），以及全年列了幾個月（算隨機猜中的比例用）。
    只排盤、不呼叫 AI；看不出事項或紫微排不出來回 None。"""
    from datetime import timedelta, timezone
    from fortune.chart import _lunar_year_of, daxian_age, ziwei_liuyue_segments
    from fortune.reading.question_reading import matters
    from fortune.school import resolve as _resolve_school
    from fortune.ziwei import cause as CZ, engine as Z, shiji as SJ
    kind = "company" if birth.is_company else "person"
    m = next((x for x in matters(kind) if x.key == matter), None)
    if m is None:
        return None
    school = school or _resolve_school()
    d = None
    if when:
        ym = when[:7]
        d = date.fromisoformat(when) if len(when) == 10 else date.fromisoformat(ym + "-15")
    ref = d or max(date(year, 7, 1), birth.birth_date)
    ly = _lunar_year_of(ref) if d else year
    try:
        c = Z.cast(birth, school=school, today=ref)
    except NeedsBirthTime:
        return None
    cur_of = SJ.cur_fn(birth, school)
    cur = cur_of(ref) if cur_of else None
    r = CZ.score(c, cur, ly, m.main, school.ziwei.sihua_variant)
    out: dict[str, Any] = {
        "system": "ziwei", "matter": m.key, "name": m.name, "main": m.main, "lunar_year": ly,
        "year": {"level": r["level"], "score": r["total"],
                 "cause": [{"text": i.text, "source": i.source} for i in r["causes"]],
                 "push": [{"text": i.text, "source": i.source} for i in r["push"]]},
        "month": None,
    }
    from fortune.ziwei.layers import XIAOXIAN_REF_MATTERS, xiaoxian_ref
    if with_xiaoxian and m.key in XIAOXIAN_REF_MATTERS:   # 感情、子女：另記當年小限有沒有打到（2026-12-23，只記錄、不計分）
        x = xiaoxian_ref(birth, ly, m.key, school, ref)
        if x:
            out["xiaoxian"] = {"hit": x["hit"], "shaji": x["shaji"], "life": x["life"], "palace": x["palace"]}
    if d is None:
        return out
    tz = birth.tz or timezone(timedelta(hours=8))
    segs: list = []                                    # 相鄰同干的段落合併（和時機挑選的逐月清單一致）
    for n in range(1, 13):
        for a, e, stem, _ in ziwei_liuyue_segments(ly, n, school.ziwei, tz):
            if segs and segs[-1][3] == stem and (a - segs[-1][2]).days <= 1:
                segs[-1] = (segs[-1][0] | {n}, segs[-1][1], e, stem)
            else:
                segs.append(({n}, a, e, stem))
    rows = []
    for ns, a, e, stem in segs:
        neg, pos, wn, wp, _, _ = SJ.month_score(c, stem, ly, ns, (m.main,), cur_of(a) if cur_of else None, school.ziwei)
        rows.append((f"國曆 {a:%Y/%m/%d}–{e:%m/%d}（{stem}干）", a, neg, pos, wn, wp, e))
    hit = next((r_ for r_ in rows if r_[1] <= d <= r_[6]), None)
    if hit is None:
        return out
    bad, good = SJ._top(rows, 2), SJ._top(rows, 3)
    days = sum((r_[6] - r_[1]).days + 1 for r_ in rows)

    def flagged(top, i):                               # 列出的月份＋同分沒列出的（畫面上註明同分，也算列為重點）
        return [r_ for r_ in rows if top and r_[i] > 0 and (r_ in top or r_[i] == top[0][i])]
    fb, fg = flagged(bad, 2), flagged(good, 3)
    out["month"] = {
        "label": hit[0], "neg": hit[2], "pos": hit[3], "why_neg": hit[4], "why_pos": hit[5],
        "rank_neg": 1 + sum(1 for r_ in rows if r_[2] > hit[2]), "rank_pos": 1 + sum(1 for r_ in rows if r_[3] > hit[3]),
        "months": len(rows), "flag_bad": len(fb), "flag_good": len(fg),
        # 隨機猜中的比例：被列為重點的日數 ÷ 全年日數（各段長短不一，用日數比較公平）
        "chance_bad": round(sum((r_[6] - r_[1]).days + 1 for r_ in fb) / days, 4),
        "chance_good": round(sum((r_[6] - r_[1]).days + 1 for r_ in fg) / days, 4),
        "is_bad_top": hit in fb, "is_good_top": hit in fg,
        "level_neg": SJ.month_level("壓力", hit[2]) if hit[2] > 0 else "無",
        "level_pos": SJ.month_level("推力", hit[3]) if hit[3] > 0 else "無",
    }
    return out
