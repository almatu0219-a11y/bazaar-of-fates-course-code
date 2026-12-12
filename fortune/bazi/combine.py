"""八字原局合沖結算（旺衰 v3 的前置步驟；使用者 2026-12-12 選「照通行做法」，第一階段）。

在算旺衰之前，先把原局四柱的合、會、沖對力量的影響結算出來，交給 strength.analyze(combine=True)：

| 結構       | 做法（通行子平）                                                                 |
|------------|----------------------------------------------------------------------------------|
| 地支三會   | 三支都在（不論相鄰）→ 該五行 +3                                                    |
| 地支三合   | 三支都在（不論相鄰）→ 成局，該五行 +2；半合（相鄰、含子午卯酉中神）→ +1               |
| 地支六合   | 相鄰才算；化神得月令（月支五行＝化神）→ 合化，兩支原本的根氣 ×0.5、化神 +1；否則羈絆 ×0.7 |
| 天干五合   | 相鄰才算；化神得月令 → 合化，兩干改作化神五行；否則合而不化，兩干力量 ×0.5            |
|            | 日干參與的合：日主不變（日主合化屬化氣格，第二階段再判），只把對方 ×0.5               |
|            | 一干同時被兩干合（爭合、妒合）→ 不化，該干 ×0.5                                    |
| 六沖       | 相鄰才算；兩支的根氣 ×0.5；月支被沖（沖提綱）→ 月令旺衰分數 ×2/3                    |
| 合沖並見   | 同一支相鄰既合又沖 → 合不能化（只算羈絆），沖的損傷減輕（×0.75 代替 ×0.5）            |

優先：三會 > 三合 > 六合、半合（已入三會的支不再算三合；已入三合或三會的支不再算六合、半合）。
大運、流年的合沖不在這裡算（那是應期，不回頭改原局旺衰）。每一項都寫進 lines，可逐條稽核。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fortune.bazi.engine import BRANCH_ELEM, BRANCHES, STEM_ELEM, STEMS

ROLES = ("year", "month", "day", "hour")
ROLE_ZH = {"year": "年", "month": "月", "day": "日", "hour": "時"}

_STEM_HE = {frozenset(("甲", "己")): "土", frozenset(("乙", "庚")): "金", frozenset(("丙", "辛")): "水",
            frozenset(("丁", "壬")): "木", frozenset(("戊", "癸")): "火"}
_LIUHE = {frozenset(("子", "丑")): "土", frozenset(("寅", "亥")): "木", frozenset(("卯", "戌")): "火",
          frozenset(("辰", "酉")): "金", frozenset(("巳", "申")): "水", frozenset(("午", "未")): "土"}
_LIUCHONG = {frozenset(p) for p in (("子", "午"), ("丑", "未"), ("寅", "申"), ("卯", "酉"), ("辰", "戌"), ("巳", "亥"))}
_SANHUI = (("寅卯辰", "木"), ("巳午未", "火"), ("申酉戌", "金"), ("亥子丑", "水"))
_SANHE = (("申子辰", "水"), ("亥卯未", "木"), ("寅午戌", "火"), ("巳酉丑", "金"))   # 中間那支是中神

SANHUI_BONUS, SANHE_BONUS, BANHE_BONUS, LIUHE_BONUS = 3.0, 2.0, 1.0, 1.0
HE_FAIL, LIUHE_FAIL, CHONG, CHONG_SOFT, TIGANG = 0.5, 0.7, 0.5, 0.75, 2 / 3


@dataclass
class Settlement:
    stem_elem: dict[str, str] = field(default_factory=dict)      # 合化成功的干改作的五行
    stem_w: dict[str, float] = field(default_factory=dict)       # 天干力量倍數（預設 1）
    branch_w: dict[str, float] = field(default_factory=dict)     # 地支根氣倍數（預設 1）
    month_w: float = 1.0                                         # 月令旺衰分數倍數
    bonus: list[tuple[str, float]] = field(default_factory=list)  # (五行, 加分)
    lines: list[str] = field(default_factory=list)


def _adjacent(roles: list[str]) -> list[tuple[str, str]]:
    return [(roles[i], roles[i + 1]) for i in range(len(roles) - 1)]


def settle(pillars: dict) -> Settlement:
    roles = [r for r in ROLES if r in pillars]
    st = {r: pillars[r].stem for r in roles}
    br = {r: pillars[r].branch for r in roles}
    month_elem = BRANCH_ELEM[BRANCHES.index(br["month"])]
    out = Settlement()

    def mul(d: dict, k: str, v: float):
        d[k] = round(d.get(k, 1.0) * v, 3)

    # ---- 地支：三會 → 三合（全）→ 六合、半合；用掉的支不再參與較弱的合
    used: set[str] = set()
    for trio, elem in _SANHUI:
        got = [r for r in roles if br[r] in trio]
        if {br[r] for r in got} == set(trio):
            used |= set(got)
            out.bonus.append((elem, SANHUI_BONUS))
            out.lines.append(f"合沖結算：{'、'.join(ROLE_ZH[r] + '支' + br[r] for r in got)} 三會{elem}方，{elem} +{SANHUI_BONUS:g}")
    for trio, elem in _SANHE:
        got = [r for r in roles if br[r] in trio and r not in used]
        if {br[r] for r in got} == set(trio):
            used |= set(got)
            out.bonus.append((elem, SANHE_BONUS))
            out.lines.append(f"合沖結算：{'、'.join(ROLE_ZH[r] + '支' + br[r] for r in got)} 三合{elem}局，{elem} +{SANHE_BONUS:g}")

    pairs = _adjacent(roles)
    chong_pairs = [(a, b) for a, b in pairs if frozenset((br[a], br[b])) in _LIUCHONG]
    in_chong = {r for p in chong_pairs for r in p}
    he_pairs = [(a, b) for a, b in pairs if frozenset((br[a], br[b])) in _LIUHE and a not in used and b not in used]
    in_he = {r for p in he_pairs for r in p}

    for a, b in he_pairs:
        elem = _LIUHE[frozenset((br[a], br[b]))]
        name = f"{ROLE_ZH[a]}支{br[a]}、{ROLE_ZH[b]}支{br[b]} 六合（化{elem}）"
        if {a, b} & in_chong:
            mul(out.branch_w, a, LIUHE_FAIL); mul(out.branch_w, b, LIUHE_FAIL)
            out.lines.append(f"合沖結算：{name}，但同時逢沖，合而不化，兩支根氣 ×{LIUHE_FAIL:g}")
        elif month_elem == elem:
            mul(out.branch_w, a, 0.5); mul(out.branch_w, b, 0.5)
            out.bonus.append((elem, LIUHE_BONUS))
            out.lines.append(f"合沖結算：{name}，化神得月令，合化成功，兩支原根氣 ×0.5、{elem} +{LIUHE_BONUS:g}")
        else:
            mul(out.branch_w, a, LIUHE_FAIL); mul(out.branch_w, b, LIUHE_FAIL)
            out.lines.append(f"合沖結算：{name}，化神不得月令，合而不化（羈絆），兩支根氣 ×{LIUHE_FAIL:g}")

    for a, b in pairs:
        if a in used or b in used or a in in_he or b in in_he:
            continue
        for trio, elem in _SANHE:
            pair = {br[a], br[b]}
            if pair <= set(trio) and len(pair) == 2 and trio[1] in pair:
                out.bonus.append((elem, BANHE_BONUS))
                out.lines.append(f"合沖結算：{ROLE_ZH[a]}支{br[a]}、{ROLE_ZH[b]}支{br[b]} 半合{elem}局，{elem} +{BANHE_BONUS:g}")

    for a, b in chong_pairs:
        k = CHONG_SOFT if {a, b} & in_he else CHONG
        mul(out.branch_w, a, k); mul(out.branch_w, b, k)
        soft = "（同時有合，沖的損傷減輕）" if k == CHONG_SOFT else ""
        out.lines.append(f"合沖結算：{ROLE_ZH[a]}支{br[a]}、{ROLE_ZH[b]}支{br[b]} 相沖，兩支根氣 ×{k:g}{soft}")
        if "month" in (a, b):
            out.month_w = round(out.month_w * TIGANG, 3)
            out.lines.append(f"合沖結算：月支被沖（沖提綱），月令旺衰分數 ×{TIGANG:.2f}")

    # ---- 天干五合（相鄰）
    he = [(a, b) for a, b in _adjacent(roles) if st[a] != st[b] and frozenset((st[a], st[b])) in _STEM_HE]
    count: dict[str, int] = {}
    for a, b in he:
        count[a] = count.get(a, 0) + 1
        count[b] = count.get(b, 0) + 1
    contested = {r for r, n in count.items() if n > 1}
    reported: set[str] = set()
    for a, b in he:
        elem = _STEM_HE[frozenset((st[a], st[b]))]
        name = f"{ROLE_ZH[a]}干{st[a]}、{ROLE_ZH[b]}干{st[b]} 五合（化{elem}）"
        if {a, b} & contested:
            for r in sorted({a, b} & contested):
                if r in reported:
                    continue
                reported.add(r)
                if r != "day":
                    mul(out.stem_w, r, HE_FAIL)
                out.lines.append(f"合沖結算：{ROLE_ZH[r]}干{st[r]} 同時被兩邊的干合（爭合），都不化"
                                 + (f"，{ROLE_ZH[r]}干 ×{HE_FAIL:g}" if r != "day" else "，日主不變"))
        elif "day" in (a, b):
            other = b if a == "day" else a
            mul(out.stem_w, other, HE_FAIL)
            out.lines.append(f"合沖結算：{name}，日干參與，日主不變（化氣格第二階段再判），{ROLE_ZH[other]}干被合住 ×{HE_FAIL:g}")
        elif month_elem == elem:
            out.stem_elem[a] = out.stem_elem[b] = elem
            out.lines.append(f"合沖結算：{name}，化神得月令，合化成功，兩干改作{elem}")
        else:
            mul(out.stem_w, a, HE_FAIL); mul(out.stem_w, b, HE_FAIL)
            out.lines.append(f"合沖結算：{name}，化神不得月令，合而不化，兩干 ×{HE_FAIL:g}")

    if not out.lines:
        out.lines.append("合沖結算：原局沒有影響力量的相鄰合沖或成局")
    return out


def stem_elem(st: Settlement, role: str, stem: str) -> str:
    return st.stem_elem.get(role) or STEM_ELEM[STEMS.index(stem)]
