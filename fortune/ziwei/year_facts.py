"""某一年的紫微運限細項（使用者 2027-01-02：複製給 AI 選別年時，也要有和今年一樣齊全的細項）。

做法：把「排盤當下」設成那一年（農曆年）裡、還在指定大限內的某一天，照常排一次紫微，
只留運限事實：大限（ziwei.daxian.*、ziwei.shaji.大限.*）與那一年（流年、小限、疊宮、煞忌、引動、忌夾、健康）。
不含流月清單（流月另外疊）；本命事實網頁已經有，不重送。只排盤、不叫 AI、不花錢。
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from fortune.birth import BirthInput
from fortune.chart import cast

YEAR_MIN, YEAR_MAX = 1900, 2100
# 候選「當時」：都落在農曆 year 年裡（農曆新年最晚 2/20，所以 2/21 起到 12/31 都算同一個農曆年）
_CANDIDATES = ((7, 1), (3, 1), (10, 1), (12, 31), (5, 1), (2, 21), (8, 31), (11, 15))
_YEAR_RE = re.compile(r"(?:^|\.)(\d{4})(?:小限|流年)?(?:\.|$)")


def _is_luck(fid: str, year: int) -> bool:
    if ".liuyue." in fid:
        return False
    m = _YEAR_RE.search(fid)
    if m:
        return int(m.group(1)) == year
    return ".daxian." in fid or ".大限." in fid


def _current_daxian(chart) -> dict | None:
    luck = (chart.payload or {}).get("luck") or {}
    return next((d for d in luck.get("daxian") or [] if d.get("current")), None)


def year_facts(birth: BirthInput, year: int, school=None, daxian_branch: str | None = None, on: date | None = None) -> dict[str, Any]:
    """回 {year, as_of, daxian:{branch, palace, gz}, facts:[...]}；daxian_branch 給了就挑那一年裡還在這個大限的日子。
    on＝疊流月、流日選的那一天（使用者 2027-01-02：流日也要那一年的細項）：先用這一天當「當時」，大限就是那天的大限。"""
    if not YEAR_MIN <= year <= YEAR_MAX:
        raise ValueError(f"年份要在 {YEAR_MIN}–{YEAR_MAX} 之間")
    born = birth.birth_date
    if year < born.year:
        raise ValueError("年份早於出生（成立）年")
    picked = None
    for d in ([on] if on else []) + [date(year, mo, dd) for mo, dd in _CANDIDATES]:
        if d < born:
            continue
        chart = cast("ziwei", birth, today=d, school=school, with_alternatives=False)
        cur = _current_daxian(chart)
        if daxian_branch is None or (cur and cur.get("branch") == daxian_branch):
            picked = (d, chart, cur)
            break
    if picked is None:
        raise ValueError("這一年不在這個大限裡")
    d, chart, cur = picked
    facts = []
    for f in chart.facts:
        if not _is_luck(f.id, year):
            continue
        label = f.label.replace("目前大限", f"{year} 年當時大限", 1) if f.label.startswith("目前大限") else f.label
        facts.append({"id": f.id, "group": f.group, "label": label,
                      "value": (f.value or "").replace("・今年（以農曆新年為界）", "").replace("・今年", ""),
                      "note": (f.note or "").replace("・今年（以農曆新年為界）", "").replace("・今年", "")})
    dx = {"branch": cur.get("branch"), "palace": cur.get("palace"), "gz": cur.get("gz")} if cur else None
    return {"year": year, "as_of": d.isoformat(), "daxian": dx, "facts": facts}
