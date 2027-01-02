"""八字流月、流日綜合判定（使用者 2026-12-15 同意的計畫；流日多一項沖流月 −1）。

原本只看「流月干支五行對喜用」，喜用相同的人月份就完全一樣；改成從 0 分起加減：
  ① 五行喜忌：干支都喜用 +2／一個喜用 0／都不是 −2（原本的規則，當基礎）
  ② 流月沖日支 −2（日支是自己與伴侶的位置）
  ③ 和日柱天剋地沖（天干沖、地支也沖）再 −1
  ④ 沖月支、年支、時支 各 −1
  ⑤ 和本命刑、害 各 −1
  ⑥ 和日支六合、三合：合出的五行是喜用 +1，不是 −1
  ⑦ 沖當時大運 −1
  ⑧ 沖流年（歲月相沖）−1
總分 ≥ +1＝較順，≤ −3＝要留意，其他＝平（使用者 2027-01-02 放寬：原本 ≥ +2／≤ −2，一年只有 3–13% 的日子是較順、留意卻有 30–60%）。分數權重是程式依一般八字通論訂的，不是使用者老師的規則。
"""
from __future__ import annotations

import re

from fortune.bazi import engine as E
from fortune.bazi import extras as X

GOOD, FLAT, BAD = "較順", "平", "要留意"
NATAL = ("年", "月", "日", "時")
_HUA = re.compile(r"化(.)")
_JU = re.compile(r"三合(.)局")


def _sign(n: int) -> str:
    return f"+{n}" if n > 0 else (f"−{-n}" if n < 0 else "+0")


def element_tone(stem: str, branch: str, fav: set[str]) -> str:
    se, be = E.STEM_ELEM[E.STEMS.index(stem)], E.BRANCH_ELEM[E.BRANCHES.index(branch)]
    return "喜用到位" if se in fav and be in fav else ("部分喜用" if se in fav or be in fav else "非喜用")


def grade(stem: str, branch: str, fav: set[str], natal: list[tuple[str, str, str]],
          dayun: tuple[str, str] | None = None, liunian: tuple[str, str] | None = None,
          liuyue: tuple[str, str] | None = None, me: str = "流月") -> tuple[str, int, list[str]]:
    """回傳 (較順／平／要留意, 分數, 加減原因)。natal＝[(年/月/日/時, 干, 支)]。
    me＝要判定的是「流月」或「流日」；流日另外給 liuyue（當月流月），多一項「沖流月 −1」（2026-12-15）。"""
    tone = element_tone(stem, branch, fav)
    score = {"喜用到位": 2, "部分喜用": 0, "非喜用": -2}[tone]
    why = [f"五行{tone} {_sign(score)}"]
    slots = (list(natal) + ([("大運", *dayun)] if dayun else []) + ([("流年", *liunian)] if liunian else [])
             + ([("流月", *liuyue)] if liuyue and me != "流月" else []))
    rels = [r for r in X.relations(slots + [(me, stem, branch)]) if me in r["pillars"]]

    def other(r) -> str:
        return next((p for p in r["pillars"] if p != me), "")

    branch_chong = {other(r) for r in rels if r["kind"] == "沖" and "支" in r["text"] and "天干" not in r["text"]}
    stem_chong = {other(r) for r in rels if r["kind"] == "沖" and "天干" in r["text"]}
    if "日" in branch_chong:
        score -= 2
        why.append("沖日支 −2")
        if "日" in stem_chong:
            score -= 1
            why.append("和日柱天剋地沖 −1")
    for p in ("月", "年", "時"):
        if p in branch_chong:
            score -= 1
            why.append(f"沖{p}支 −1")
    hurt: set[str] = set()   # 同一柱只算一次：已被沖的柱不再算刑害；刑、害同時出現也只扣一次
    for r in rels:
        o = other(r)
        if r["kind"] in ("刑", "害") and o in NATAL:
            if o in branch_chong or o in hurt:
                continue
            hurt.add(o)
            score -= 1
            why.append(f"{o}支相{r['kind']} −1")
        elif r["kind"] == "合" and "六合" in r["text"] and o == "日":
            el = _HUA.search(r["text"]).group(1)
            d = 1 if el in fav else -1
            score += d
            why.append(f"六合日支化{el}{'喜用' if d > 0 else '非喜用'} {_sign(d)}")
        elif r["kind"] == "會" and "日" in r["pillars"] and (m := _JU.search(r["text"])):
            el = m.group(1)
            d = 1 if el in fav else -1
            score += d
            why.append(f"和日支三合{el}局{'喜用' if d > 0 else '非喜用'} {_sign(d)}")
    if "大運" in branch_chong:
        score -= 1
        why.append("沖大運 −1")
    if "流年" in branch_chong:
        score -= 1
        why.append("沖流年（歲月相沖）−1" if me == "流月" else "沖流年 −1")
    if me != "流月" and "流月" in branch_chong:
        score -= 1
        why.append("沖流月 −1")
    label = GOOD if score >= 1 else BAD if score <= -3 else FLAT
    return label, score, why


def tone_of(note: str) -> str:
    """流月、流日看「綜合判定」；舊資料照五行喜用換成 較順／平／要留意。"""
    if m := re.search(r"綜合判定：(較順|平|要留意)", note):
        return m.group(1)
    if "而言：喜用到位" in note:
        return GOOD
    if "而言：非喜用" in note:
        return BAD
    return FLAT
