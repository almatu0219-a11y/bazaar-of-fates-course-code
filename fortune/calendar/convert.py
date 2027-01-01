"""曆法小工具（使用者 2027-01-01，參考網站的陽曆陰曆換算與四柱反查）。

- solar_to_lunar / lunar_to_solar：國曆 ↔ 農曆（lunardate，1900–2099）。
- pillars_search：給年柱、月柱、日柱（時柱可省），找 1900–2100 之間符合的國曆日期與時段。
  年柱以立春換年、月柱以「節」換月（和八字排盤同一套節氣時刻，台灣 +8 時區）；
  時段是時鐘時間，沒有換算真太陽時、也沒有扣日光節約時間。
只做換算，不排盤、不判斷。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

UTC8 = timezone(timedelta(hours=8))
MIN_YEAR, MAX_YEAR = 1900, 2099          # lunardate 的範圍
SEARCH_MIN, SEARCH_MAX = 1900, 2100

_MONTH = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]
_HOURS = [("子", "23:00–00:59"), ("丑", "01:00–02:59"), ("寅", "03:00–04:59"), ("卯", "05:00–06:59"),
          ("辰", "07:00–08:59"), ("巳", "09:00–10:59"), ("午", "11:00–12:59"), ("未", "13:00–14:59"),
          ("申", "15:00–16:59"), ("酉", "17:00–18:59"), ("戌", "19:00–20:59"), ("亥", "21:00–22:59")]


class CalendarError(ValueError):
    """使用者給的日期或干支不成立（訊息是給人看的中文）。"""


def _gz_of_year(y: int) -> str:
    from fortune.bazi.engine import BRANCHES, STEMS
    return STEMS[(y - 4) % 10] + BRANCHES[(y - 4) % 12]


def leap_month_of(year: int) -> int:
    """農曆 year 年的閏月（0＝沒有閏月）。"""
    from lunardate import LunarDate
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise CalendarError(f"只能換算農曆 {MIN_YEAR}–{MAX_YEAR} 年")
    return LunarDate.leap_month_for_year(year) or 0


def solar_to_lunar(d: date) -> dict:
    from fortune.chart import lunar_text
    from lunardate import LunarDate
    if not (date(MIN_YEAR, 1, 31) <= d <= date(MAX_YEAR, 12, 31)):
        raise CalendarError(f"只能換算 {MIN_YEAR}/01/31 到 {MAX_YEAR}/12/31 之間的國曆日期")
    ld = LunarDate.from_solar_date(d.year, d.month, d.day)
    return {"solar": d.isoformat(), "year": ld.year, "month": ld.month, "day": ld.day,
            "leap": bool(getattr(ld, "is_leap_month", False)), "year_gz": _gz_of_year(ld.year), "text": lunar_text(d),
            "leap_month": leap_month_of(ld.year)}


def lunar_to_solar(year: int, month: int, day: int, leap: bool = False) -> dict:
    from lunardate import LunarDate
    if not (1 <= month <= 12 and 1 <= day <= 30):
        raise CalendarError("農曆月份要 1–12、日要 1–30")
    lm = leap_month_of(year)
    if leap and lm != month:
        raise CalendarError(f"農曆 {year} 年沒有閏{_MONTH[month - 1]}" + (f"（這一年閏的是{_MONTH[lm - 1]}）" if lm else "（這一年沒有閏月）"))
    try:
        s = LunarDate(year, month, day, leap).to_solar_date()
    except ValueError as e:
        raise CalendarError("這個農曆日期不存在") from e
    back = LunarDate.from_solar_date(s.year, s.month, s.day)      # 套件對「二月三十」這種不存在的日子不會報錯，換回去核對
    if (back.year, back.month, back.day, bool(getattr(back, "is_leap_month", False))) != (year, month, day, bool(leap)):
        raise CalendarError(f"農曆 {year} 年{'閏' if leap else ''}{_MONTH[month - 1]}沒有{'三十' if day == 30 else f'{day} 日'}（這個月只有 29 天）"
                            if day == 30 else "這個農曆日期不存在")
    return solar_to_lunar(s)


def _check_gz(gz: str, what: str) -> tuple[str, str]:
    from fortune.bazi.engine import BRANCHES, STEMS
    if not gz or len(gz) != 2 or gz[0] not in STEMS or gz[1] not in BRANCHES:
        raise CalendarError(f"{what}要寫成兩個字的干支，例如 甲子")
    if STEMS.index(gz[0]) % 2 != BRANCHES.index(gz[1]) % 2:
        raise CalendarError(f"{what}「{gz}」不是六十甲子裡的組合（陽干配陽支、陰干配陰支）")
    return gz[0], gz[1]


def pillars_search(year_gz: str, month_gz: str, day_gz: str, hour_gz: str | None = None,
                   start: int = SEARCH_MIN, end: int = SEARCH_MAX, tz: timezone = UTC8) -> dict:
    """四柱反查：回 {"matches": [{date, lunar, hour, time_range, note}], "notes": [...]}。"""
    from fortune.bazi import engine as E
    from fortune.chart import _bazi_month_starts, lunar_text
    ys, yb = _check_gz(year_gz, "年柱")
    ms, mb = _check_gz(month_gz, "月柱")
    ds, dbr = _check_gz(day_gz, "日柱")
    if E.month_pillar(ys, E.BRANCHES.index(mb)).stem != ms:
        right = E.month_pillar(ys, E.BRANCHES.index(mb)).stem + mb
        raise CalendarError(f"{year_gz}年的{mb}月是「{right}」，不會是「{month_gz}」（月干由年干決定），請再核對一次")
    hb = None
    if hour_gz:
        hs, hbr = _check_gz(hour_gz, "時柱")
        hb = E.BRANCHES.index(hbr)
        if E.hour_pillar(ds, hb).stem != hs:
            right = E.hour_pillar(ds, hb).stem + hbr
            raise CalendarError(f"{day_gz}日的{hbr}時是「{right}」，不會是「{hour_gz}」（時干由日干決定），請再核對一次")
    start, end = max(start, SEARCH_MIN), min(end, SEARCH_MAX)
    if start > end:
        raise CalendarError(f"年份範圍要在 {SEARCH_MIN}–{SEARCH_MAX} 之間")
    idx = (E.BRANCHES.index(mb) - 2) % 12              # 第幾個節月（寅月＝0）
    out = []
    for y in range(start - 1, end + 1):
        if E.year_pillar(y).gz != year_gz:
            continue
        st = _bazi_month_starts(y, tz)
        a, b = st[idx], st[idx + 1]                      # 這個節月的起點與下一節
        d = a.date()
        while d <= b.date():
            if E.day_pillar_of(datetime.combine(d, datetime.min.time())).gz == day_gz and start <= d.year <= end:
                day_a = datetime.combine(d, datetime.min.time(), tzinfo=tz)
                lo, hi = max(a, day_a), min(b, day_a + timedelta(days=1))
                if hb is None:
                    rng = ("整天" if (lo, hi) == (day_a, day_a + timedelta(days=1))
                           else (f"{lo:%H:%M} 以後（{_term_name(idx)}交節）" if lo > day_a else f"{hi:%H:%M} 以前（下一個節氣交節前）"))
                    out.append({"date": d.isoformat(), "lunar": lunar_text(d), "hour": None, "time_range": rng})
                else:
                    t0 = day_a + timedelta(hours=(-1 if hb == 0 else 2 * hb - 1))
                    t1 = t0 + timedelta(hours=2)
                    if hb == 0:                          # 子時只取當天 00:00–00:59（早子）；晚子 23:00 換不換日看流派
                        t0 = day_a
                    lo2, hi2 = max(lo, t0), min(hi, t1)
                    if lo2 < hi2:
                        full = (lo2, hi2) == (t0, t1)
                        rng = _HOURS[hb][1] if full and hb else ("00:00–00:59（早子時）" if full else f"{lo2:%H:%M}–{(hi2 - timedelta(minutes=1)):%H:%M}（只有這段還在同一個節月）")
                        out.append({"date": d.isoformat(), "lunar": lunar_text(d), "hour": _HOURS[hb][0] + "時", "time_range": rng})
            d += timedelta(days=1)
    notes = ["年柱以立春換年、月柱以節氣換月，時間是台灣時間（+8）的時鐘時間；沒有換算真太陽時，也沒有扣日光節約時間。"]
    if hb == 0:
        notes.append("子時只列當天 00:00–00:59（早子時）；前一天 23:00 以後的晚子時算不算這一天，看流派的晚子時設定。")
    return {"matches": out, "notes": notes, "range": [start, end]}


def _term_name(idx: int) -> str:
    return ["立春", "驚蟄", "清明", "立夏", "芒種", "小暑", "立秋", "白露", "寒露", "立冬", "大雪", "小寒"][idx]
