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


def year_basis(birth: BirthInput, year: int, school=None) -> dict[str, Any]:
    """以該年年中（7 月 1 日；出生在下半年就用出生日）為「當時」排八字與紫微，回傳那一年的流年、當時的大運／大限、紫微流年四化與健康提醒。"""
    if not YEAR_MIN <= year <= YEAR_MAX:
        raise ValueError(f"年份要在 {YEAR_MIN}–{YEAR_MAX} 之間")
    if year < birth.birth_date.year:
        raise ValueError("年份早於出生年")
    when = max(date(year, 7, 1), birth.birth_date)      # 出生（成立）在下半年：以出生日為「當時」，不要早於出生
    items: list[dict[str, str]] = []
    notes: list[str] = []
    for system in ("bazi", "ziwei"):
        try:
            chart = cast(system, birth, today=when, school=school)
        except NeedsBirthTime:
            notes.append("紫微需要出生時辰，這次只帶入八字的依據")
            continue
        for f in chart.facts:
            if _wanted(system, f.id, year):
                label = f.label.replace("目前", f"{year} 年當時", 1) if f.label.startswith("目前") else f.label
                note = (f.note or "").replace("・今年", "")     # 「今年」是排盤當下的說法，放進日誌會被誤解
                items.append({"system": system, "system_zh": chart.system_zh, "id": f.id,
                              "label": label, "value": f.value.replace("・今年", ""), "note": note})
    return {"year": year, "as_of": when.isoformat(), "items": items, "notes": notes}
