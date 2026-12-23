"""用大事紀比對出生時辰（定盤，使用者 2026-12-18 同意的計畫）。

12 個時辰各排一張紫微盤，拿這個人已選好「事項」與「性質」的大事紀，逐件問程式判斷（fortune/journal.py 的 judge，
和回測同一套）：壓力事件看那一年的壓力強弱、好事看推力強弱（兩者都有＝兩邊平均）；填到月份的，
再看那個月有沒有被列為最該注意（壓力）或最有利（推力）的月份。每個時辰加總成吻合分數排名。
只排盤、不呼叫 AI；只列結果，不改使用者的時辰。件數少時結果很容易是巧合，畫面另外提醒。
"""

from __future__ import annotations

from typing import Any

from fortune.birth import BirthInput
from fortune.journal import judge

NATURES = ("好事", "壓力事件", "兩者都有")
YEAR_POINTS = {"強": 2.0, "中": 1.0, "弱": 0.0, "無": 0.0}
MONTH_POINT = 1.0
ORDER = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
CLOCK = {"早子": "00:30", "晚子": "23:30", "丑": "02:00", "寅": "04:00", "卯": "06:00", "辰": "08:00", "巳": "10:00",
         "午": "12:00", "未": "14:00", "申": "16:00", "酉": "18:00", "戌": "20:00", "亥": "22:00"}
RANGE = {"早子": "0–1 點", "晚子": "23–24 點", "丑": "1–3 點", "寅": "3–5 點", "卯": "5–7 點", "辰": "7–9 點", "巳": "9–11 點",
         "午": "11–13 點", "未": "13–15 點", "申": "15–17 點", "酉": "17–19 點", "戌": "19–21 點", "亥": "21–23 點"}
MAX_EVENTS = 60


def current_shichen(birth: BirthInput, school=None) -> str | None:
    """使用者目前填的時間落在哪個時辰（照流派的真太陽時設定）；子時分早子、晚子；沒填時間回 None"""
    if birth.shichen:
        return birth.shichen
    if not birth.has_time:
        return None
    from fortune.ziwei import engine as Z
    c = Z.cast(birth, school=school)
    if c.hour_branch != "子":
        return c.hour_branch
    return "晚子" if any("晚子時" in w for w in c.warnings) else "早子"


def _sides(nature: str) -> list[tuple[str, str, str]]:
    """性質 → [(年的強弱欄, 月份是否列為重點的欄, 隨機機率欄)]"""
    bad = ("壓力", "is_bad_top", "chance_bad")
    good = ("推力", "is_good_top", "chance_good")
    return {"壓力事件": [bad], "好事": [good], "兩者都有": [bad, good]}[nature]


def score_event(j: dict, nature: str) -> dict[str, Any]:
    """一件大事紀在某個時辰的得分：年（強 2、中 1）＋月（列為重點 1）；兩者都有取兩邊平均"""
    sides = _sides(nature)
    year_pts = sum(YEAR_POINTS.get(j["year"]["level"].get(side) or "無", 0.0) for side, _, _ in sides) / len(sides)
    m = j.get("month")
    month_hit = month_chance = None
    if m:
        month_hit = sum(1.0 if m.get(flag) else 0.0 for _, flag, _ in sides) / len(sides)
        month_chance = sum(float(m.get(ch) or 0) for _, _, ch in sides) / len(sides)
    return {
        "year_level": "／".join(j["year"]["level"].get(side) or "無" for side, _, _ in sides),
        "year_points": year_pts,
        "year_hit": year_pts >= 1.0,                   # 強或中算對上
        "month_hit": month_hit, "month_chance": month_chance,
        "points": year_pts + (month_hit or 0.0) * MONTH_POINT,
        "max": YEAR_POINTS["強"] + (MONTH_POINT if m else 0.0),
    }


def rectify(birth: BirthInput, events: list[dict], school=None) -> dict[str, Any]:
    """events：[{year, when, matter, nature}]（when＝YYYY-MM 或 YYYY-MM-DD，可空）。
    回傳 {current, candidates[12]{shichen, label, clock, life_branch, score, max, rate, year_hit, month_hit, month_n,
    month_chance, rank, events[]}, used, skipped, mean}；candidates 依分數由高到低。"""
    from fortune.ziwei import engine as Z
    cur = current_shichen(birth, school)
    zi = "晚子" if cur == "晚子" else "早子"
    keys = [zi if b == "子" else b for b in ORDER]
    evs = [e for e in events if e.get("nature") in NATURES and e.get("matter")][:MAX_EVENTS]
    base = birth.model_dump()
    out_c: list[dict] = []
    usable: set[int] = set()
    per: dict[str, list] = {}
    for k in keys:
        b = BirthInput(**{**base, "shichen": k, "birth_time": None})     # 其他欄位（性別、雙胞胎…）照舊
        rows = []
        for i, e in enumerate(evs):
            try:
                j = judge(b, int(e["year"]), e.get("when") or None, e["matter"], school=school, with_xiaoxian=False)   # 比對時辰不看小限參考
            except (ValueError, KeyError):
                j = None
            if j is None:
                rows.append(None)
                continue
            usable.add(i)
            rows.append(score_event(j, e["nature"]))
        per[k] = rows
        c = Z.cast(b, school=school)
        out_c.append({"shichen": k, "label": f"{k}時（{RANGE[k]}）", "clock": CLOCK[k],
                      "life_branch": c.life_branch})
    idx = sorted(usable)
    for cand in out_c:
        rows = [per[cand["shichen"]][i] for i in idx]
        rows = [r for r in rows if r is not None]
        ms = [r for r in rows if r["month_hit"] is not None]
        cand.update({
            "score": round(sum(r["points"] for r in rows), 2),
            "max": round(sum(r["max"] for r in rows), 2),
            "year_hit": sum(1 for r in rows if r["year_hit"]), "year_n": len(rows),
            "month_hit": round(sum(r["month_hit"] for r in ms), 2), "month_n": len(ms),
            "month_chance": round(sum(r["month_chance"] for r in ms) / len(ms), 4) if ms else None,
            "events": [per[cand["shichen"]][i] for i in idx],
            "current": cand["shichen"] == cur,
        })
        cand["rate"] = round(cand["score"] / cand["max"], 4) if cand["max"] else None
    out_c.sort(key=lambda c: (-c["score"], ORDER.index("子" if c["shichen"] in ("早子", "晚子") else c["shichen"])))
    for c in out_c:
        c["rank"] = 1 + sum(1 for x in out_c if x["score"] > c["score"])
    mean = round(sum(c["score"] for c in out_c) / len(out_c), 2) if out_c else 0.0
    return {"current": cur, "candidates": out_c, "used": len(idx), "skipped": len(evs) - len(idx),
            "dropped": max(0, len([e for e in events if e.get("nature") in NATURES and e.get("matter")]) - MAX_EVENTS),
            "mean": mean}
