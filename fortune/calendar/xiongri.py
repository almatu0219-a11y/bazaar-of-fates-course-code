"""大凶日（使用者 2027-01-02：挑日子要先排除）：歲破、月破、四絕、四離、楊公忌、正四廢。

一般通書擇日的通例，人人一樣、不看個人：
  歲破：當天日支沖當年太歲（年支以立春換年，立春當天整天算新的一年）。
  月破：當天日支沖當月月支（月支以節換月，節氣當天整天算新的月，和建除、董公同一套；也就是建除的「破日」）。
  四絕：立春、立夏、立秋、立冬的前一天。
  四離：春分、夏至、秋分、冬至的前一天。
  楊公忌：農曆正月十三、二月十一、三月初九、四月初七、五月初五、六月初三、七月初一、七月廿九、
          八月廿七、九月廿五、十月廿三、十一月廿一、十二月十九（閏月照同一個月份算）。
  正四廢：春（寅卯辰月）庚申、辛酉；夏（巳午未月）壬子、癸亥；秋（申酉戌月）甲寅、乙卯；冬（亥子丑月）丙午、丁巳。
節氣時刻照 lunar-python（東八區，與台灣同時區）。
"""
from __future__ import annotations

from datetime import date, timedelta

BR = "子丑寅卯辰巳午未申酉戌亥"
KINDS = ("歲破", "月破", "四絕", "四離", "楊公忌", "正四廢")
YANGGONG = {(1, 13), (2, 11), (3, 9), (4, 7), (5, 5), (6, 3), (7, 1), (7, 29), (8, 27), (9, 25), (10, 23), (11, 21), (12, 19)}
_JUE = {"立春", "立夏", "立秋", "立冬"}
_LI = {"春分", "夏至", "秋分", "冬至"}
_SEASON = {**dict.fromkeys("寅卯辰", ("春", ("庚申", "辛酉"))), **dict.fromkeys("巳午未", ("夏", ("壬子", "癸亥"))),
           **dict.fromkeys("申酉戌", ("秋", ("甲寅", "乙卯"))), **dict.fromkeys("亥子丑", ("冬", ("丙午", "丁巳")))}


def _clash(a: str, b: str) -> bool:
    return (BR.index(a) - BR.index(b)) % 12 == 6


def check(d: date) -> list[dict[str, str]]:
    """這天是哪幾種大凶日：[{kind, text}]；不是就空清單。"""
    from lunar_python import Solar
    l = Solar.fromYmd(d.year, d.month, d.day).getLunar()
    gz = l.getDayInGanZhi()
    day_br = gz[1]
    out: list[dict[str, str]] = []
    yb = l.getYearZhiByLiChun()
    if _clash(day_br, yb):
        out.append({"kind": "歲破", "text": f"歲破：{day_br}日沖太歲{yb}"})
    mb = l.getMonthZhi()
    if _clash(day_br, mb):
        out.append({"kind": "月破", "text": f"月破：{day_br}日沖月建{mb}"})
    nd = d + timedelta(days=1)
    nxt = Solar.fromYmd(nd.year, nd.month, nd.day).getLunar().getJieQi()
    if nxt in _JUE:
        out.append({"kind": "四絕", "text": f"四絕：明天{nxt}"})
    if nxt in _LI:
        out.append({"kind": "四離", "text": f"四離：明天{nxt}"})
    if (abs(l.getMonth()), l.getDay()) in YANGGONG:
        from fortune.calendar.month import _LUNAR_MONTH, _lunar_day
        out.append({"kind": "楊公忌", "text": f"楊公忌：農曆{'閏' if l.getMonth() < 0 else ''}{_LUNAR_MONTH[abs(l.getMonth()) - 1]}{_lunar_day(l.getDay())}"})
    season, bad = _SEASON[mb]
    if gz in bad:
        out.append({"kind": "正四廢", "text": f"正四廢：{season}天的{gz}日"})
    return out
