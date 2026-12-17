"""指定時段（國曆月份或國曆日期）的盤面：給「解讀・指定時段」、對話、驗證日誌用。

- 輸入一律是國曆：「2027-03」（整個國曆三月）或「2027-03-15」（那一天）。
- 以時段的第一天為「當時」排盤：大運／大限、流年都是那時候的；八字、紫微的流月只留下和這段國曆日期有重疊的月份
  （一個國曆月通常跨兩個農曆月、兩個節月），跨年就把另一年的流年與流月一起帶上。
- 指定日期再加流日：八字是那一天的日柱，紫微照文墨天機的取法（流月命宮起初一，順行一日一宮）。
- 指定期間（國曆起訖，最長 366 天）：31 天以內逐日列流日（紫微流日組：流年、流月、流日），
  超過就逐月列流月（紫微流月組：大限、流年、流月）。出國、搬家、短期計畫用。
- 只排盤、不呼叫 AI。
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta, timezone

from fortune.birth import BirthInput
from fortune.chart import (ChartData, Fact, _bazi_month_starts, _bazi_year_of, _lunar_month_ranges, _lunar_year_of,
                           bazi_liuri_facts, cast, lunar_text, ziwei_liuri_facts)

YEAR_MIN, YEAR_MAX = 1900, 2100
_PAT = re.compile(r"^\s*(\d{4})\s*[-/.年]\s*(\d{1,2})\s*(?:月)?\s*(?:[-/.]?\s*(\d{1,2})\s*(?:日)?)?\s*$")


_DAXIAN = re.compile(r"^\s*(?:daxian|大限)\s*[:：]?\s*(\d{4})\s*$", re.I)
_YEAR = re.compile(r"^\s*(?:year|流年)\s*[:：]?\s*(\d{4})\s*(?:年)?\s*$", re.I)
_RANGE_SEP = re.compile(r"\s*(?:~|～|至|到|—|–)\s*")
SPAN_DAYS_MAX = 366            # 指定期間最長 12 個月
SPAN_DAILY_MAX = 31            # 31 天以內逐日看流日，超過改逐月看流月


@dataclass
class Period:
    start: date
    end: date
    day: date | None              # 指定日期才有
    daxian: bool = False          # 指定大限（紫微）：start 是指定年份的年中，排盤時再換成那個大限的起訖
    label: str = ""               # 大限排完盤後填：「大限（2025–2034 年，虛歲 36–45）」
    span: bool = False            # 指定期間（國曆起訖）
    year: bool = False            # 指定年份（流年）：八字以立春、紫微以農曆新年為界，排盤時再換成那一年的國曆起訖

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def daily(self) -> bool:
        """要逐日列流日：指定日期，或 31 天以內的期間。"""
        return bool(self.day) or (self.span and self.days <= SPAN_DAILY_MAX)

    def each_day(self) -> list[date]:
        return [self.day] if self.day else [self.start + timedelta(days=i) for i in range(self.days)]

    @property
    def key(self) -> str:
        """2027-03、2027-03-15，或 daxian:2027。"""
        if self.daxian:
            return f"daxian:{self.start.year}"
        if self.year:
            return f"year:{self.label_year}"
        if self.span:
            return f"{self.start.isoformat()}~{self.end.isoformat()}"
        return self.day.isoformat() if self.day else f"{self.start:%Y-%m}"

    @property
    def label_year(self) -> int:
        """指定年份的那一年（排盤後 start 會換成流年第一天，仍是同一年）。"""
        return self.start.year

    @property
    def group(self) -> str:
        """紫微要疊的三層組：大限／流月／流日（fortune.ziwei.layers.GROUPS）。"""
        if self.year:                 # 問流年：本命、大限、流年（使用者流派：每次只疊三層）
            return "liunian"
        return "daxian" if self.daxian else ("liuri" if self.daily else "liuyue")

    @property
    def text(self) -> str:
        if self.daxian:
            return self.label or f"{self.start.year} 年所在的大限"
        if self.year:
            return self.label or f"{self.start.year} 年（流年）"
        if self.span:
            return f"國曆 {self.start:%Y/%m/%d}–{self.end:%Y/%m/%d}（{self.days} 天）"
        return f"國曆 {self.day:%Y/%m/%d}" if self.day else f"國曆 {self.start:%Y/%m/%d}–{self.end:%m/%d}（{self.start.year} 年 {self.start.month} 月）"


TIMING_WORDS = ("哪個月", "哪个月", "幾月", "几月", "哪一個月", "哪一个月", "月份", "何時", "何时", "什麼時候", "什么时候",
                "時間點", "时间点", "哪天", "哪一天", "日期", "撥款", "拨款", "開工", "开工", "動工", "动工", "動土", "动土", "擇日", "择日")


def wants_timing(text: str | None) -> bool:
    """問題問到時間點（哪個月、何時、撥款、開工……）：紫微的「流年」要自動改看全年各月（使用者 2026-12-16 決定）。"""
    return bool(text) and any(w in text for w in TIMING_WORDS)


def timing_period(period_s: str | None, focus: str | None, birth: BirthInput | None = None) -> tuple[str | None, str | None]:
    """紫微指定流年＋問題問時間點 → 改成國曆整年期間（逐月流月＋時機挑選）；回 (新時段字串, 給使用者的提醒)。"""
    if not period_s or not wants_timing(focus):
        return period_s, None
    try:
        p = parse_period(period_s, birth)
    except ValueError:
        return period_s, None
    if not p.year:
        return period_s, None
    y = p.label_year
    return f"{y}-01-01~{y}-12-31", f"問題問到時間點，已自動改看 {y} 年國曆 1–12 月的各個流月（只看流年整年看不出月份）"


def parse_period(s: str, birth: BirthInput | None = None) -> Period:
    """「2027-03」「2027/3」「2027年3月」→ 整個月；「2027-03-15」「2027/3/15」「2027年3月15日」→ 那一天。看不懂丟 ValueError。"""
    dx = _DAXIAN.match(s or "")
    if dx:
        y = int(dx.group(1))
        if not YEAR_MIN <= y <= YEAR_MAX:
            raise ValueError(f"年份要在 {YEAR_MIN}–{YEAR_MAX} 之間")
        if birth and y < birth.birth_date.year:
            raise ValueError("時段早於出生（成立）日期")
        return Period(date(y, 7, 1), date(y, 7, 1), None, daxian=True)
    yr = _YEAR.match(s or "")
    if yr:
        y = int(yr.group(1))
        if not YEAR_MIN <= y <= YEAR_MAX:
            raise ValueError(f"年份要在 {YEAR_MIN}–{YEAR_MAX} 之間")
        if birth and y < birth.birth_date.year:
            raise ValueError("時段早於出生（成立）日期")
        return Period(date(y, 7, 1), date(y, 7, 1), None, year=True)
    parts = _RANGE_SEP.split((s or "").strip())
    if len(parts) == 2:                                        # 指定期間：起訖都要寫到日
        a, b = (parse_period(x) for x in parts)
        if not (a.day and b.day):
            raise ValueError("指定期間的起訖都要寫到日，例：2027-03-10~2027-03-24")
        if b.day < a.day:
            raise ValueError("指定期間的訖日早於起日")
        if a.day == b.day:
            p = a
        else:
            p = Period(a.day, b.day, None, span=True)
            if p.days > SPAN_DAYS_MAX:
                raise ValueError("指定期間最長 12 個月；更長請看流年或指定大限")
        if birth and p.end < birth.birth_date:
            raise ValueError("時段早於出生（成立）日期")
        return p
    m = _PAT.match(s or "")
    if not m:
        raise ValueError("時段請寫成國曆「2027-03」（整個月）、「2027-03-15」（某一天）、「2027-03-10~2027-03-24」（一段期間），「year:2027」（2027 流年），或「daxian:2027」（2027 年所在的大限）")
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


def _years_in(p: Period, year_of) -> list[int]:
    """這段日期碰到的年份（農曆年或節氣年）：每 10 天取樣一次，加上最後一天。"""
    return sorted({year_of(p.start + timedelta(days=i)) for i in range(0, p.days, 10)} | {year_of(p.end)})


def _ziwei_months(p: Period, leap_rule: str) -> dict[int, list[int]]:
    """這段國曆日期碰到的紫微流月：{農曆年: [流月…]}。"""
    out: dict[int, list[int]] = {}
    for ly in _years_in(p, _lunar_year_of):
        for n, rs in _lunar_month_ranges(ly, leap_rule).items():
            if any(a <= p.end and p.start <= e for a, e in rs):
                out.setdefault(ly, []).append(n)
    return out


def _bazi_months(p: Period, tz) -> dict[int, list[int]]:
    """這段國曆日期碰到的八字節月：{八字年: [第幾月…]}（以當天中午判斷屬於哪個節月）。"""
    out: dict[int, list[int]] = {}
    for by in _years_in(p, _bazi_year_of):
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


def period_chart(system: str, birth: BirthInput, period: Period, school=None, purposes=None) -> ChartData:
    """排出「指定時段」用的盤：本命事實＋當時的大運／大限＋該年流年（紫微含疊宮）＋碰到的流月＋（指定日期時）流日。"""
    from fortune.school import resolve as _resolve_school
    if system not in ("bazi", "ziwei"):
        raise ValueError("指定時段只支援八字、紫微斗數")
    school = school or _resolve_school()
    if period.daxian:
        if system != "ziwei":
            raise ValueError("指定大限只支援紫微斗數（本命、大限、小限三層）")
        return _daxian_chart(birth, period, school)
    if period.year:
        months = _whole_year(period, system, birth, school)
    else:
        months = _bazi_months(period, birth.tz) if system == "bazi" else _ziwei_months(period, school.ziwei.leap_month)
    when = max(period.start, birth.birth_date)
    if system == "ziwei" and period.year and school.ziwei.daxian_age == "shisui":
        when = _year_daxian_when(birth, period, school, when)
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
    if period.daily:                                           # 指定日期，或 31 天以內的期間：逐日列流日
        for d in period.each_day():
            if d >= birth.birth_date:
                facts += (bazi_liuri_facts if system == "bazi" else ziwei_liuri_facts)(birth, d, school)
    covered = "、".join(f.label for f in facts if f.group == "流月" and not f.id.endswith(".start"))
    warnings: list[str] = []
    if system == "ziwei":                                      # 紫微只疊三層：流月組（大限、流年、流月）或流日組（流年、流月、流日）
        from fortune.ziwei import layers as LY
        if period.day:
            add, warn = LY.day_layers(birth, period.day, school)
            facts += add; warnings += warn
        elif not period.daily and not period.year:             # 指定年份用流年組（本命、大限、流年），不另疊流月；期間逐日時，每天的流日事實已寫明三層，不另列十二宮疊法
            from fortune.chart import ziwei_liuyue_segments
            jobs = []                                          # (年, 月, 當時, 天干分段, 段標記)
            for y, ns in months.items():
                for n in ns:
                    mid = max(_first_day_in(period, "ziwei", y), birth.birth_date)
                    if school.ziwei.liuyue_stem != "jieqi":
                        jobs.append((y, n, mid, None, ""))
                        continue
                    segs = [s for s in ziwei_liuyue_segments(y, n, school.ziwei, birth.tz)
                            if s[0] <= period.end and period.start <= s[1] and s[1] >= birth.birth_date]
                    for k, s in enumerate(segs):            # 節氣落在月中：每一段天干各疊一次
                        jobs.append((y, n, max(s[0], period.start, birth.birth_date), s, "abcd"[k] if len(segs) > 1 else ""))
            many = len({(y, n) for y, n, *_ in jobs}) > 2         # 以農曆月數判斷；同一個月分兩段天干不算多
            for y, n, when, seg, part in jobs:
                add, warn = LY.month_layers(birth, y, n, when, school, seg, part)
                facts += [f for f in add if not many or ".sihua." in f.id]   # 跨很多個月：只留四化落點，十二宮疊法太長
                warnings += warn
        facts = [f for f in facts if LY.keep_for(period.group, f.id)]
        if not period.year:                                    # 時機挑選（擇日精簡版）：逐月看流月四化，31 天以內再逐日看流日四化
            from fortune.ziwei import engine as _Z, shiji as _SJ
            zc = _Z.cast(birth, school=school)
            tz = birth.tz or timezone(timedelta(hours=8))
            facts += _SJ.month_facts(zc, months, max(period.start, birth.birth_date), period.end, school.ziwei, tz, Fact, purposes,
                                     cur_of=_SJ.cur_fn(birth, school), company=birth.is_company)   # purposes：主題或問題對應的宮（使用者 2026-12-17 選 A）
            if period.daily or not period.span:                # 指定某月或 31 天內的期間：逐日擇日（精簡版）
                facts += _SJ.day_facts(zc, [d for d in period.each_day() if d >= birth.birth_date], school.ziwei, Fact, purposes)
    target = Fact(id=f"{system}.period.target", group="指定時段", label="指定時段",
                  value=period.text + (f"（{lunar_text(period.day)}）" if period.day else ""),
                  note=f"涵蓋流月：{covered or '無'}" + (f"；另有流日 {sum(f.group == '流日' for f in facts)} 條（逐日）" if period.daily else ""),
                  how="使用者以國曆指定的時段；流月依節氣（八字）或農曆月（紫微）換算，程式只留下和這段日期重疊的月份。")
    return base.model_copy(update={"facts": [target] + facts, "warnings": list(dict.fromkeys(base.warnings + warnings))})


def _year_daxian_when(birth: BirthInput, period: Period, school, when: date) -> date:
    """紫微指定年份＋實歲：這一年中間過國曆生日換了大限，就以生日後的大限為主，標籤加註生日前仍是上一個大限。"""
    from fortune.chart import birthday_in, daxian_age
    from fortune.ziwei import engine as Z
    c = Z.cast(birth, school=school)
    a, b = (c.current_daxian(daxian_age(birth.birth_date, d, school)) for d in (when, period.end))
    if a is b or b is None:
        return when
    bd = next(d for d in (birthday_in(birth.birth_date, y) for y in (period.start.year, period.start.year + 1)) if when <= d <= period.end)
    period.label = (period.label or "") + f"；這一年 {bd:%m/%d}（國曆生日）換大限，以新大限為主" + (
        f"，生日前仍是上一個大限（{a.daxian[0]}–{a.daxian[1]} 歲，在{a.name}）" if a else "，生日前尚未起大限")
    return bd


def _whole_year(period: Period, system: str, birth: BirthInput, school) -> dict[int, list[int]]:
    """指定年份（流年）：八字從立春到下一個立春前一天、紫微從正月初一到除夕；十二個流月全看（紫微含閏月）。
    會把 period 的國曆起訖改成這一年的實際範圍，並寫好標籤。"""
    y = period.start.year
    if system == "bazi":
        st = _bazi_month_starts(y, birth.tz)
        a, e, ns = st[0].date(), (st[12] - timedelta(days=1)).date(), list(range(1, 13))
    else:
        rs = _lunar_month_ranges(y, school.ziwei.leap_month)
        a, e, ns = min(x for v in rs.values() for x, _ in v), max(x for v in rs.values() for _, x in v), sorted(rs)
    period.start, period.end = a, e
    period.label = f"{y} 年流年（國曆 {a:%Y/%m/%d}–{e:%Y/%m/%d}，{'立春到下一個立春前' if system == 'bazi' else '農曆正月初一到除夕'}）"
    return {y: ns}


def _daxian_chart(birth: BirthInput, period: Period, school) -> ChartData:
    """指定大限（紫微）：本命、大限、小限三層。以指定年份年中為「當時」找出所在的大限。"""
    from fortune.chart import birthday_in
    from fortune.ziwei import layers as LY
    when = max(period.start, birth.birth_date)
    if school.ziwei.daxian_age == "shisui":                    # 實歲：以那一年過完國曆生日後的大限為準
        when = max(birthday_in(birth.birth_date, period.start.year), birth.birth_date)
    base = cast("ziwei", birth, today=when, school=school, years_ahead=0)
    add, warnings, years = LY.daxian_layers(birth, when, school)
    if not years:
        raise ValueError("；".join(warnings) or "這一年沒有大限可看")
    dx = base.fact("ziwei.daxian.current")
    ages = dx.value.split("（", 1)[-1].rstrip("）") if dx else ""
    period.label = f"大限（{years[0]}–{years[1]} 年，{ages}）" + (
        f"；實歲換限：{years[0]} 年國曆生日起進入、{years[1] + 1} 年國曆生日起換下一個大限" if school.ziwei.daxian_age == "shisui" else "")
    facts = [_clean(f, f"{period.start.year} 年") for f in base.facts if LY.keep_for("daxian", f.id)] + add
    target = Fact(id="ziwei.period.target", group="指定時段", label="指定時段", value=period.label,
                  note=f"只疊本命、大限、小限三層；小限列出這個大限十年每一年的位置",
                  how="使用者指定某一年，程式找出那一年所在的大限（虛歲依流派設定），看本命、大限、小限三層。")
    return base.model_copy(update={"facts": [target] + facts, "warnings": list(dict.fromkeys(base.warnings + warnings))})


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
