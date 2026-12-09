"""指定時段（國曆月份或國曆日期）的盤面：給「解讀・指定時段」、對話、驗證日誌用。

- 輸入一律是國曆：「2027-03」（整個國曆三月）或「2027-03-15」（那一天）。
- 以時段的第一天為「當時」排盤：大運／大限、流年都是那時候的；八字、紫微的流月只留下和這段國曆日期有重疊的月份
  （一個國曆月通常跨兩個農曆月、兩個節月），跨年就把另一年的流年與流月一起帶上。
- 指定日期再加流日：八字是那一天的日柱，紫微照文墨天機的取法（流月命宮起初一，順行一日一宮）。
- 只排盤、不呼叫 AI。
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from fortune.birth import BirthInput
from fortune.chart import (ChartData, Fact, _bazi_month_starts, _bazi_year_of, _lunar_month_ranges, _lunar_year_of,
                           bazi_liuri_facts, cast, lunar_text, ziwei_liuri_facts)

YEAR_MIN, YEAR_MAX = 1900, 2100
_PAT = re.compile(r"^\s*(\d{4})\s*[-/.年]\s*(\d{1,2})\s*(?:月)?\s*(?:[-/.]?\s*(\d{1,2})\s*(?:日)?)?\s*$")


@dataclass
class Period:
    start: date
    end: date
    day: date | None              # 指定日期才有

    @property
    def key(self) -> str:
        """2027-03 或 2027-03-15。"""
        return self.day.isoformat() if self.day else f"{self.start:%Y-%m}"

    @property
    def text(self) -> str:
        return f"國曆 {self.day:%Y/%m/%d}" if self.day else f"國曆 {self.start:%Y/%m/%d}–{self.end:%m/%d}（{self.start.year} 年 {self.start.month} 月）"


def parse_period(s: str, birth: BirthInput | None = None) -> Period:
    """「2027-03」「2027/3」「2027年3月」→ 整個月；「2027-03-15」「2027/3/15」「2027年3月15日」→ 那一天。看不懂丟 ValueError。"""
    m = _PAT.match(s or "")
    if not m:
        raise ValueError("時段請寫成國曆「2027-03」（整個月）或「2027-03-15」（某一天）")
    y, mo = int(m.group(1)), int(m.group(2))
    if not YEAR_MIN <= y <= YEAR_MAX:
        raise ValueError(f"年份要在 {YEAR_MIN}–{YEAR_MAX} 之間")
    if not 1 <= mo <= 12:
        raise ValueError("月份要在 1–12 之間")
    if m.group(3):
        try:
            d = date(y, mo, int(m.group(3)))
        except ValueError:
            raise ValueError(f"{y} 年 {mo} 月沒有 {m.group(3)} 日") from None
        p = Period(d, d, d)
    else:
        p = Period(date(y, mo, 1), date(y, mo, calendar.monthrange(y, mo)[1]), None)
    if birth and p.end < birth.birth_date:
        raise ValueError("時段早於出生（成立）日期")
    return p


def _clean(f: Fact, label_when: str) -> Fact:
    """拿掉排盤當下的「今年」「本月」「目前」說法，改成指定時段的「當時」。"""
    label = f.label.replace("目前", f"{label_when}當時", 1) if f.label.startswith("目前") else f.label
    return f.model_copy(update={"label": label,
                                "value": f.value.replace("・今年", "").replace("・本月", ""),
                                "note": (f.note or "").replace("・今年", "").replace("・本月", "").replace("・目前所在", "・當時所在")})


def _ziwei_months(p: Period, leap_rule: str) -> dict[int, list[int]]:
    """這段國曆日期碰到的紫微流月：{農曆年: [流月…]}。"""
    out: dict[int, list[int]] = {}
    for ly in sorted({_lunar_year_of(p.start), _lunar_year_of(p.end)}):
        for n, rs in _lunar_month_ranges(ly, leap_rule).items():
            if any(a <= p.end and p.start <= e for a, e in rs):
                out.setdefault(ly, []).append(n)
    return out


def _bazi_months(p: Period, tz) -> dict[int, list[int]]:
    """這段國曆日期碰到的八字節月：{八字年: [第幾月…]}（以當天中午判斷屬於哪個節月）。"""
    out: dict[int, list[int]] = {}
    for by in sorted({_bazi_year_of(p.start), _bazi_year_of(p.end)}):
        st = _bazi_month_starts(by, tz)
        for i in range(12):
            a, e = st[i].date(), (st[i + 1] - timedelta(days=1)).date()
            if a <= p.end and p.start <= e:
                out.setdefault(by, []).append(i + 1)
    return out


def _first_day_in(p: Period, system: str, year: int) -> date:
    """時段裡第一個屬於該年（八字以立春、紫微以農曆新年為界）的國曆日。"""
    d = p.start
    year_of = _bazi_year_of if system == "bazi" else _lunar_year_of
    while year_of(d) != year and d < p.end:
        d += timedelta(days=1)
    return d


def period_chart(system: str, birth: BirthInput, period: Period, school=None) -> ChartData:
    """排出「指定時段」用的盤：本命事實＋當時的大運／大限＋該年流年（紫微含疊宮）＋碰到的流月＋（指定日期時）流日。"""
    from fortune.school import resolve as _resolve_school
    if system not in ("bazi", "ziwei"):
        raise ValueError("指定時段只支援八字、紫微斗數")
    school = school or _resolve_school()
    when = max(period.start, birth.birth_date)
    months = _bazi_months(period, birth.tz) if system == "bazi" else _ziwei_months(period, school.ziwei.leap_month)
    base = cast(system, birth, today=when, school=school, years_ahead=0)
    label_when = period.key
    facts: list[Fact] = []
    years = list(months)
    for f in base.facts:
        if _drop(system, f.id, years, months):
            continue
        facts.append(_clean(f, label_when))
    for y in years:                                            # 跨年的另一年：補上那一年的流年、疊宮與流月
        if any(f.id == f"{system}.liunian.{y}" for f in facts):
            continue
        other = cast(system, birth, today=_first_day_in(period, system, y), school=school, years_ahead=0, with_alternatives=False)
        for f in other.facts:
            if (f.id == f"{system}.liunian.{y}" or f.id.startswith(f"{system}.overlay.{y}.")
                    or (f.id.startswith(f"{system}.liuyue.{y}.") and not _drop(system, f.id, years, months))):
                facts.append(_clean(f, label_when))
    if period.day:
        facts += (bazi_liuri_facts if system == "bazi" else ziwei_liuri_facts)(birth, period.day, school)
    covered = "、".join(f.label for f in facts if f.group == "流月" and not f.id.endswith(".start"))
    target = Fact(id=f"{system}.period.target", group="指定時段", label="指定時段",
                  value=period.text + (f"（{lunar_text(period.day)}）" if period.day else ""),
                  note=f"涵蓋流月：{covered or '無'}" + ("；另有流日一條" if period.day else ""),
                  how="使用者以國曆指定的時段；流月依節氣（八字）或農曆月（紫微）換算，程式只留下和這段日期重疊的月份。")
    return base.model_copy(update={"facts": [target] + facts})


def _drop(system: str, fid: str, years: list[int], months: dict[int, list[int]]) -> bool:
    """指定時段用不到的事實：其他年的流年、今年流年的重複條、沒碰到的流月、明年的健康判定。"""
    if fid == "bazi.liunian.current":
        return True
    if fid.startswith(f"{system}.liunian.") and fid.rsplit(".", 1)[-1].isdigit():
        return int(fid.rsplit(".", 1)[-1]) not in years
    if fid.startswith(f"{system}.liuyue."):
        _, _, y, n = fid.split(".")
        return n != "start" and not (int(y) in months and int(n) in months[int(y)]) or int(y) not in months
    if fid.startswith(("ziwei.health.alert.", "ziwei.health.watch.")):
        return int(fid.split(".")[3]) not in years
    return False
