"""挑日子（擇日第二步，使用者 2027-01-02 同意的畫面規劃）。程式算、不叫 AI、不扣次數、不進日誌計分。

輸入：事項（董公 7 種＋簽約）、主要當事人（要是「人」）、也要避開沖到的人（最多 4 位，可以是公司）、起日、1–3 個月。
每天分三層，不湊總分：
  recommend 推薦：董公大吉／上吉／吉／次吉（簽約看黃道日），沒沖到任何人，主要當事人這天不是「要留意」。
  caution 可用但要留意：董公原文沒提到或只寫「平」（簽約：黑道日）、只沖到其他勾的人、或主要當事人這天「要留意」。
  avoid 不建議：董公不宜、沖到主要當事人（使用者定案：沖到當事人直接不建議），
        或大凶日（歲破、月破、四絕、四離、楊公忌、正四廢，使用者 2027-01-02：先排除；見 xiongri.py）。
同一層依序比：董公等第 → 主要當事人順不順（較順＞平＞要留意）→ 黃道先於黑道 → 日期。
沖：這天的日支和某人的年支（生肖）或日柱地支六沖。推薦日另給主要當事人的好時段（八字，避開沖到他的時辰）。
"""

from __future__ import annotations

import calendar as _cal
from datetime import date, timedelta
from typing import Any

from fortune.birth import BirthInput
from fortune.calendar import donggong as DG
from fortune.calendar import xiongri as XR

ACTS = DG.ACTS + ("簽約",)
MAX_MONTHS = 3
MAX_OTHERS = 4
GOOD = ("大吉", "上吉", "吉", "次吉")
PERSONAL_RANK = {"較順": 0, "平": 1, None: 1, "要留意": 2}
ZODIAC = "鼠牛虎兔龍蛇馬羊猴雞狗豬"
BR = DG.BRANCHES


class ZeriError(ValueError):
    pass


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    return date(y, m + 1, min(d.day, _cal.monthrange(y, m + 1)[1]))


def _clash(a: str, b: str) -> bool:
    return (BR.index(a) - BR.index(b)) % 12 == 6


def _pillars(birth: BirthInput, school) -> dict[str, str]:
    from fortune.bazi import engine as E
    c = E.cast(birth, school=school)
    return {"year": c.pillars["year"].branch, "day": c.pillars["day"].branch, "day_gz": c.pillars["day"].stem + c.pillars["day"].branch}


def _clashes(day_branch: str, who: str, p: dict[str, str], company: bool) -> list[dict[str, str]]:
    out = []
    if _clash(day_branch, p["year"]):
        out.append({"who": who, "kind": "成立年" if company else "生肖",
                    "text": f"{day_branch}日沖{p['year']}（{'成立年支' if company else '屬' + ZODIAC[BR.index(p['year'])]}）"})
    if _clash(day_branch, p["day"]):
        out.append({"who": who, "kind": "日柱", "text": f"{day_branch}日沖日柱{p['day_gz']}"})
    return out


def pick(act: str, main: BirthInput, others: list[BirthInput], start: date, months: int, school=None) -> dict[str, Any]:
    from lunar_python import Solar

    from fortune.bazi.almanac_zh_tw import tw
    from fortune.calendar.month import _LUNAR_MONTH, WEEK, _lunar_day
    from fortune.reading.today import _bazi_part, hours
    from fortune.school import resolve as _resolve

    if act not in ACTS:
        raise ZeriError(f"事項只能選：{'、'.join(ACTS)}")
    if main.is_company or main.is_question:
        raise ZeriError("主要當事人要選「人」。開張、簽約以負責人的八字為主，請選負責人；公司可以勾在「也要避開沖到的人」。")
    if not 1 <= months <= MAX_MONTHS:
        raise ZeriError(f"一次最多挑 {MAX_MONTHS} 個月")
    if len(others) > MAX_OTHERS:
        raise ZeriError(f"「也要避開沖到的人」最多 {MAX_OTHERS} 位")
    end = _add_months(start, months) - timedelta(days=1)
    if start < date(1901, 1, 1) or end > date(2099, 12, 31):
        raise ZeriError("擇日只能挑 1901–2099 年")
    sch = school or _resolve()
    mp = _pillars(main, sch)
    ops = [(i, _pillars(b, sch), b.is_company) for i, b in enumerate(others)]
    born = date.fromisoformat(str(main.birth_date))

    days = []
    d = start
    while d <= end:
        l = Solar.fromYmd(d.year, d.month, d.day).getLunar()
        dg = DG.day_grades(d)
        gz = dg["day_gz"]
        huangdao = tw(l.getDayTianShenType())
        personal = _bazi_part(main, d, sch)["grade"] if d >= born else None
        main_cl = _clashes(gz[1], "main", mp, False)
        other_cl = [c for i, p, comp in ops for c in _clashes(gz[1], i, p, comp)]
        xiong = XR.check(d)
        reasons: list[str] = [f"大凶日・{x['text']}" for x in xiong]
        if act == "簽約":
            level = None
            base_ok = huangdao == "黃道"
            if not base_ok:
                reasons.append("黑道日")
        else:
            level = dg["grades"][act]
            base_ok = level in GOOD
            if level == "不宜":
                reasons.append(f"董公：不宜{DG.ACT_LABEL[act]}（{dg['officer']}日）")
            elif not base_ok:
                reasons.append("董公原文沒提到這件事" if level == "未提" else "董公：只宜小事（平）")
        if main_cl:
            reasons.append("沖到主要當事人：" + "、".join(c["text"] for c in main_cl))
        if other_cl:
            reasons.append("沖到其他人")
        if personal == "要留意":
            reasons.append("主要當事人這天要留意")
        if level == "不宜" or main_cl or xiong:
            tier = "avoid"
        elif base_ok and not other_cl and personal != "要留意":
            tier = "recommend"
        else:
            tier = "caution"
        days.append({
            "date": d.isoformat(), "weekday": WEEK[d.weekday()],
            "lunar": f"{'閏' if l.getMonth() < 0 else ''}{_LUNAR_MONTH[abs(l.getMonth()) - 1]}{_lunar_day(l.getDay())}", "day_gz": gz,
            "officer": dg["officer"], "huangdao": huangdao, "tianshen": tw(l.getDayTianShen()),
            "donggong": level, "basis": dg["basis"] if act != "簽約" else None,
            "flag": dg["flag"] if act != "簽約" else None, "note": dg["note"] if act != "簽約" else None,
            "personal": personal, "xiong": xiong, "clash_main": main_cl, "clash_others": other_cl,
            "tier": tier, "reasons": reasons, "best_hours": [],
        })
        d += timedelta(days=1)

    rank = {g: i for i, g in enumerate(DG.GRADES)}
    days.sort(key=lambda x: (rank.get(x["donggong"], 0), PERSONAL_RANK[x["personal"]], x["huangdao"] != "黃道", x["date"]))
    main_br = {mp["year"], mp["day"]}
    for x in days:
        if x["tier"] != "recommend":
            continue
        h = hours(main, date.fromisoformat(x["date"]), sch, with_ziwei=False)
        ok = [r for r in h["hours"] if r["grade"] == "較順" and not any(_clash(r["gz"][1], b) for b in main_br)]
        x["best_hours"] = [{"name": r["name"], "range": r["range"]} for r in sorted(ok, key=lambda r: -r["score"])[:3]]
    tiers = {t: [x for x in days if x["tier"] == t] for t in ("recommend", "caution", "avoid")}
    return {
        "act": act, "act_label": DG.ACT_LABEL.get(act, act), "start": start.isoformat(), "end": end.isoformat(),
        "total": len(days), "counts": {t: len(v) for t, v in tiers.items()}, **tiers,
        "main_zodiac": ZODIAC[BR.index(mp["year"])],
        "notes": ([] if act == "簽約" else ["董公擇日是通用的，人人一樣；本站再加上沖和個人順不順。"])
        + (["動土、起造、安葬：老師還會看房子或墓的座向，這裡沒有算座向。"] if act in ("動土", "起造", "安葬") else [])
        + (["簽約董公原文沒有，只看黃道黑道、沖和個人順不順。"] if act == "簽約" else [])
        + ["歲破、月破、四絕、四離、楊公忌、正四廢這幾種大凶日，不管事項和個人，一律列不建議。",
           "好時段只看主要當事人的八字，並避開沖到他的時辰。"],
    }
