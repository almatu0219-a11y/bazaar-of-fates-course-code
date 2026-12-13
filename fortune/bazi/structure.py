"""八字特殊格局關卡（旺衰 v3 第二階段；使用者 2026-12-13「照通行做法」）。

原局合沖結算（combine.py）之後、一般扶抑之前先檢核；成立就走特殊格局的取用法，不走身強身弱扶抑：

- 專旺格（一行得氣：木曲直、火炎上、土稼穡、金從革、水潤下），四個條件：
  ①日主得月令；②成勢：地支成日主五行的方或局（三會、三合），土則四支有三支以上是辰戌丑未；
  ③官殺無力：天干沒有有力的官殺透出，且官殺分數 < 1；④生扶比例 ≥ 0.75。
  四個都符合＝成立；①②符合、③④只符合一個＝疑似。順其旺勢：喜比劫、印、食傷（洩秀），忌官殺。
- 從格（從兒＝食傷、從財、從殺＝官殺），四個條件：
  ①生扶比例 < 0.22；②日主無根；③天干沒有有力的印、比劫透出；④耗洩最重的一類佔耗洩的一半以上。
  四個都符合＝成立；①②符合但③或④不符合＝疑似（從勢）。順其勢，忌比劫印綬生扶。
- 化氣格：各派爭議最大，只做「疑似」標記、不改用神——日干和相鄰的月干或時干五合、化神得月令、
  天干沒有剋化神的透出、日主比劫根弱（< 1.5）→「疑似化氣格（化某），待人工確認」。

成立：用神改照特殊格局；疑似：主要仍照扶抑，另附「另一種看法」（特殊格局的喜用），兩種都說明、標明待人工確認。
"""

from __future__ import annotations

from fortune.bazi.engine import BRANCHES, KE, SHENG, STEM_ELEM, STEMS

ZHUANWANG = {"木": "曲直格", "火": "炎上格", "土": "稼穡格", "金": "從革格", "水": "潤下格"}
CONG = {"食傷": "從兒格", "財": "從財格", "官殺": "從殺格"}
ZW_RATIO, CONG_RATIO, CONG_TOP, GUAN_WEAK, HUA_ROOT = 0.75, 0.22, 0.5, 1.0, 1.5
_STEM_HE = {frozenset(("甲", "己")): "土", frozenset(("乙", "庚")): "金", frozenset(("丙", "辛")): "水",
            frozenset(("丁", "壬")): "木", frozenset(("戊", "癸")): "火"}
_GEN_OF = {v: k for k, v in SHENG.items()}
_CTRL_OF = {v: k for k, v in KE.items()}


def _cat(de: str, elem: str) -> str:
    if elem == de:
        return "比劫"
    if SHENG[elem] == de:
        return "印"
    if SHENG[de] == elem:
        return "食傷"
    if KE[de] == elem:
        return "財"
    return "官殺"


def _ok(flag: bool) -> str:
    return "符合" if flag else "不符合"


def check(pillars: dict, stl, de: str, me: str, support: dict, drain: dict, ratio: float, has_root: bool) -> dict:
    """回傳 {kind, name, status（成立／疑似／不成立）, reasons, fav, avoid, primary, why}。fav 等只在成立或疑似時有值。"""
    from fortune.bazi.combine import stem_elem
    roles = [r for r in ("year", "month", "hour") if r in pillars]
    strong_stems = [(r, _cat(de, stem_elem(stl, r, pillars[r].stem))) for r in roles if stl.stem_w.get(r, 1.0) >= 1.0]
    guan_tou = [r for r, c in strong_stems if c == "官殺"]
    yinbi_tou = [r for r, c in strong_stems if c in ("印", "比劫")]
    bi, yin, shi, cai, guan = de, _GEN_OF[de], SHENG[de], KE[de], _CTRL_OF[de]
    d_sum = sum(drain.values())

    # ---- 專旺格
    a = me == de
    if de == "土":
        earth = sum(1 for r in ("year", "month", "day", "hour") if r in pillars and pillars[r].branch in "辰戌丑未")
        b, b_txt = earth >= 3, f"地支辰戌丑未 {earth} 支"
    else:
        b = any(e == de and v >= 2 for e, v in stl.bonus)
        b_txt = f"地支{'有' if b else '沒有'}成{de}的方或局"
    c = not guan_tou and drain["官殺"] < GUAN_WEAK
    d = ratio >= ZW_RATIO
    zw_reasons = [f"①日主得月令：{_ok(a)}", f"②成勢（{b_txt}）：{_ok(b)}",
                  f"③官殺無力（透干 {len(guan_tou)} 個、分數 {drain['官殺']:.2f}）：{_ok(c)}", f"④生扶比例 {ratio:.2f} ≥ {ZW_RATIO}：{_ok(d)}"]
    if a and b and (c or d):
        status = "成立" if (c and d) else "疑似"
        name = ZHUANWANG[de]
        return {"kind": "專旺", "name": name, "status": status, "reasons": zw_reasons,
                "fav": [bi, yin, shi], "avoid": [guan], "primary": bi,
                "why": f"專旺{name}：一行得氣，順其旺勢，喜比劫、印生扶與食傷洩秀，忌官殺逆勢"}

    # ---- 從格
    top = max(drain, key=drain.get)
    share = drain[top] / d_sum if d_sum else 0
    a, b, c, d = ratio < CONG_RATIO, not has_root, not yinbi_tou, share >= CONG_TOP
    cg_reasons = [f"①生扶比例 {ratio:.2f} < {CONG_RATIO}：{_ok(a)}", f"②日主無根：{_ok(b)}",
                  f"③印、比劫沒有有力透干：{_ok(c)}", f"④{top}佔耗洩 {share:.0%} ≥ 50%：{_ok(d)}"]
    if a and b:
        status = "成立" if (c and d) else "疑似"
        name = CONG[top] if d else "從勢"
        fav = {"食傷": [shi, cai], "財": [cai, shi], "官殺": [guan, cai]}[top]
        avoid = [bi, yin] + ([shi] if top == "官殺" else [])   # 從殺另忌食傷剋官殺
        return {"kind": "從", "name": name, "status": status, "reasons": cg_reasons,
                "fav": fav, "avoid": sorted(set(avoid)), "primary": fav[0],
                "why": f"{name}：日主無根，順從{top}之勢，喜 {'、'.join(fav)}，忌比劫印綬生扶"}

    # ---- 化氣格（只標疑似）
    dm = pillars["day"].stem
    for r in ("month", "hour"):
        if r not in pillars:
            continue
        hua = _STEM_HE.get(frozenset((dm, pillars[r].stem)))
        if not hua or pillars[r].stem == dm or me != hua:
            continue
        ke_hua = [x for x in ("year", "month", "hour") if x in pillars and x != r
                  and STEM_ELEM[STEMS.index(pillars[x].stem)] == _CTRL_OF[hua]]
        if not ke_hua and support["比劫"] < HUA_ROOT:
            return {"kind": "化氣", "name": f"化{hua}", "status": "疑似",
                    "reasons": [f"日干{dm}與{'月' if r == 'month' else '時'}干{pillars[r].stem}五合化{hua}", f"化神{hua}得月令",
                                f"天干沒有剋{hua}的透出", f"日主比劫根 {support['比劫']:.2f} < {HUA_ROOT}"],
                    "fav": [hua, _GEN_OF[hua]], "avoid": [_CTRL_OF[hua]], "primary": hua,
                    "why": f"疑似化氣格（化{hua}）：各派爭議大，只供參考，用神仍照扶抑；若老師認定成化，喜化神{hua}與生化神的{_GEN_OF[hua]}"}

    return {"kind": "", "name": "", "status": "不成立", "reasons": zw_reasons + cg_reasons,
            "fav": [], "avoid": [], "primary": "", "why": "專旺、從格條件都不足，照一般扶抑取用"}
