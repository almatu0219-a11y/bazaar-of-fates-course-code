"""萬年曆（使用者 2027-01-01 同意的畫面規劃）：一個月每天的國曆、農曆、日干支、節氣、黃道／黑道，點開看通用黃曆；
選了人再加「這天對他順不順」（八字流日綜合判定，和今日卡片同一套）。另有一整年 24 節氣的交節時刻表。
只顯示、不給 AI、不扣次數。黃曆是通用的、人人一樣，和個人的順不順分開標示。
日干支、農曆、節氣時刻用本站自己的算法（和排盤一致）；黃道黑道、建除、宜忌、沖煞、吉神凶煞、方位用 lunar-python（MIT）轉繁體。
節日只列農曆傳統節日和元旦（lunar-python 的國曆節日是中國大陸的，不用）。
"""
from __future__ import annotations

import calendar as _cal
from datetime import date, datetime, timedelta, timezone
from typing import Any

UTC8 = timezone(timedelta(hours=8))
WEEK = "一二三四五六日"
_LUNAR_MONTH = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "臘月"]
JIE = ["小寒", "立春", "驚蟄", "清明", "立夏", "芒種", "小暑", "立秋", "白露", "寒露", "立冬", "大雪"]   # 八字換月的「節」
YEAR_ORDER = ["小寒", "大寒", "立春", "雨水", "驚蟄", "春分", "清明", "穀雨", "立夏", "小滿", "芒種", "夏至",
              "小暑", "大暑", "立秋", "處暑", "白露", "秋分", "寒露", "霜降", "立冬", "小雪", "大雪", "冬至"]
ZODIAC = "鼠牛虎兔龍蛇馬羊猴雞狗豬"


class CalendarRangeError(ValueError):
    pass


def _check(year: int, month: int | None = None) -> None:
    if not 1901 <= year <= 2099 or (month is not None and not 1 <= month <= 12):
        raise CalendarRangeError("萬年曆只能看 1901–2099 年")


def year_terms(year: int) -> list[dict[str, Any]]:
    """國曆 year 年內的 24 節氣交節時刻（台灣 +8）；標出「節」（八字換月）與立春（八字換年）。"""
    from fortune.calendar.solar_terms import JIE_TO_BRANCH, term_time
    from fortune.ziwei.engine import BRANCHES
    _check(year)
    out = []
    for n in YEAR_ORDER:
        t = term_time(year, n, UTC8)
        jie = n in JIE_TO_BRANCH
        out.append({"name": n, "time": t.strftime("%Y-%m-%d %H:%M"), "date": t.date().isoformat(), "jie": jie,
                    "note": ("八字換年（年柱從這一刻起算新的一年），也是寅月開始" if n == "立春"
                             else (f"八字換月：{BRANCHES[JIE_TO_BRANCH[n]]}月開始" if jie else "中氣（不換月）"))})
    return out


def _terms_by_date(year: int, month: int) -> dict[str, dict]:
    return {t["date"]: t for t in year_terms(year) if t["date"].startswith(f"{year}-{month:02d}")}


def _festival(d: date, lunar) -> str:
    from fortune.bazi.almanac_zh_tw import tw
    names = [] if not (d.month == 1 and d.day == 1) else ["元旦"]
    names += [tw(x) for x in lunar.getFestivals()]
    return "、".join(dict.fromkeys(names))


def almanac_day(d: date) -> dict[str, Any]:
    """一天的通用黃曆（點開看的內容）。"""
    from lunar_python import Solar

    from fortune.bazi.almanac_zh_tw import tw
    l = Solar.fromYmd(d.year, d.month, d.day).getLunar()
    chong = tw(l.getDayChongDesc())                       # 例：(甲戌)狗
    return {
        "huangdao": tw(l.getDayTianShenType()), "tianshen": tw(l.getDayTianShen()),
        "zhixing": tw(l.getZhiXing()), "xiu": tw(f"{l.getXiu()}{l.getZheng()}{l.getAnimal()}"), "xiu_luck": tw(l.getXiuLuck()),
        "chong": f"沖{chong.split(')')[-1]}{chong.split(')')[0]})" if ")" in chong else f"沖{chong}",
        "sha": f"煞{tw(l.getDaySha())}",
        "yi": tw(l.getDayYi()), "ji": tw(l.getDayJi()),
        "jishen": tw(l.getDayJiShen()), "xiongsha": tw(l.getDayXiongSha()),
        "positions": {"財神": tw(l.getDayPositionCaiDesc()), "喜神": tw(l.getDayPositionXiDesc()), "福神": tw(l.getDayPositionFuDesc())},
        "pengzu": [tw(l.getPengZuGan()), tw(l.getPengZuZhi())],
        "taishen": tw(l.getDayPositionTai()),
        "year_zodiac": tw(l.getYearShengXiao()),
    }


def month_days(year: int, month: int, birth=None, school=None) -> dict[str, Any]:
    """一個月每天：國曆、星期、農曆、日干支、節氣、節日、黃道黑道（格子用）；birth 有給就加 grade（較順／平／要留意）。"""
    from lunar_python import Solar
    from lunardate import LunarDate

    from fortune.bazi import engine as E
    from fortune.bazi.almanac_zh_tw import tw
    from fortune.chart import jie_month_pillar
    _check(year, month)
    terms = _terms_by_date(year, month)
    n = _cal.monthrange(year, month)[1]
    grade_of = None
    if birth is not None:
        from fortune.reading.today import _bazi_part
        from fortune.school import resolve as _resolve
        sch = school or _resolve()
        born = date.fromisoformat(str(birth.birth_date))
        grade_of = lambda d: _bazi_part(birth, d, sch)["grade"] if d >= born else None   # noqa: E731
    days = []
    for i in range(1, n + 1):
        d = date(year, month, i)
        ld = LunarDate.from_solar_date(year, month, i)
        leap = bool(getattr(ld, "is_leap_month", False))
        l = Solar.fromYmd(year, month, i).getLunar()
        ms, mb = jie_month_pillar(d, UTC8)
        t = terms.get(d.isoformat())
        day = {
            "date": d.isoformat(), "day": i, "weekday": WEEK[d.weekday()],
            "lunar_day": ld.day, "lunar_month": ld.month, "lunar_leap": leap,
            "lunar_label": (f"{'閏' if leap else ''}{_LUNAR_MONTH[ld.month - 1]}" if ld.day == 1 else _lunar_day(ld.day)),
            "day_gz": E.day_pillar_of(datetime.combine(d, datetime.min.time())).gz, "month_gz": ms + mb,
            "term": t["name"] if t else None, "term_time": t["time"][11:] if t else None,
            "festival": _festival(d, l) or None,
            "huangdao": tw(l.getDayTianShenType()), "tianshen": tw(l.getDayTianShen()),
        }
        if grade_of:
            day["grade"] = grade_of(d)
        days.append(day)
    return {"year": year, "month": month, "first_weekday": date(year, month, 1).weekday(), "days": days}


_DAY = ["初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十", "十一", "十二", "十三", "十四", "十五",
        "十六", "十七", "十八", "十九", "二十", "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十"]


def _lunar_day(n: int) -> str:
    return _DAY[n - 1]


def day_detail(d: date) -> dict[str, Any]:
    """點開某一天：國曆、農曆全文、年月日干支、生肖、節氣、節日，加通用黃曆。"""
    from lunar_python import Solar

    from fortune.bazi import engine as E
    from fortune.chart import jie_month_pillar, lunar_text
    from fortune.calendar.solar_terms import bazi_year_at
    if not date(1901, 1, 1) <= d <= date(2099, 12, 31):
        raise CalendarRangeError("萬年曆只能看 1901–2099 年")
    by = bazi_year_at(datetime.combine(d, datetime.min.time().replace(hour=12), tzinfo=UTC8))
    ms, mb = jie_month_pillar(d, UTC8)
    t = next((x for x in year_terms(d.year) if x["date"] == d.isoformat()), None)
    return {
        "date": d.isoformat(), "weekday": WEEK[d.weekday()], "lunar": lunar_text(d),
        "year_gz": E.year_pillar(by).gz, "month_gz": ms + mb, "day_gz": E.day_pillar_of(datetime.combine(d, datetime.min.time())).gz,
        "zodiac": ZODIAC[(by - 4) % 12], "term": t, "festival": _festival(d, Solar.fromYmd(d.year, d.month, d.day).getLunar()) or None,
        "almanac": almanac_day(d), "donggong": _donggong(d), "xiong": _xiong(d),
        "note": "年柱以立春換年、月柱以節氣換月（以當天中午判斷）；黃曆是通用的，人人一樣。",
    }


def _xiong(d: date) -> list[dict[str, str]]:
    """大凶日（歲破、月破、四絕、四離、楊公忌、正四廢；使用者 2027-01-02）。"""
    from fortune.calendar.xiongri import check
    return check(d)


def _donggong(d: date) -> dict[str, Any]:
    """董公擇日（使用者 2027-01-02 同意）：這天 7 種事項的等第，通用、人人一樣；只有等第，不收原文後果描述。"""
    from fortune.calendar import donggong as DG
    r = DG.day_grades(d)
    return {"basis": r["basis"], "officer": r["officer"], "note": r["note"], "flag": r["flag"],
            "items": [{"act": a, "label": DG.ACT_LABEL[a], "grade": r["grades"][a]} for a in DG.ACTS]}


def day_hours_almanac(d: date) -> list[dict[str, Any]]:
    """十二時辰宜忌（通用黃曆，使用者 2027-01-02 同意）：一天 13 段（早子、丑…亥、晚子），lunar-python 轉繁體。"""
    from lunar_python import Solar

    from fortune.bazi.almanac_zh_tw import tw
    if not date(1901, 1, 1) <= d <= date(2099, 12, 31):
        raise CalendarRangeError("萬年曆只能看 1901–2099 年")
    out = []
    for i, t in enumerate(Solar.fromYmd(d.year, d.month, d.day).getLunar().getTimes()):
        chong = tw(t.getChongDesc())
        br = t.getGanZhi()[1]
        name = "早子時" if i == 0 else ("晚子時" if i == 12 else f"{tw(br)}時")
        out.append({"name": name, "range": f"{t.getMinHm()}–{t.getMaxHm()}", "gz": tw(t.getGanZhi()),
                    "huangdao": tw(t.getTianShenType()), "tianshen": tw(t.getTianShen()),
                    "chong": f"沖{chong.split(')')[-1]}" if ")" in chong else f"沖{chong}", "sha": f"煞{tw(t.getSha())}",
                    "yi": [x for x in tw(t.getYi()) if x != "無"], "ji": [x for x in tw(t.getJi()) if x != "無"]})
    return out
