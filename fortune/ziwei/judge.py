"""紫微吉凶判定與三方四正（使用者流派，2026-12-10 定）。

論斷原則：
- 主星不論好壞，只談特質與需求（0 分）；雜曜談過程體感、細節脈絡、緣分深淺（0 分）。
- 四化是吉凶關鍵：祿權科入本宮 +2、入三方（對宮或三合）+1；化忌入本宮 −2（自己的心結、內部問題）、
  入對宮沖本宮 −3（外部環境的直接衝擊，凶性更明顯）、入三合 −1。
- 六吉（左輔、右弼、文昌、文曲、天魁、天鉞）是放大器，在本宮才算：
  本宮化忌、對宮化忌沖、或本宮有煞 → 每顆 −1，文昌、文曲、左輔、右弼再各 −1（把麻煩與混亂放大、複雜化）；
  否則本宮或三方有祿權科 → 每顆 +1（放大好處）；都沒有 → 0。
- 煞星（六煞）是阻礙、變動、非常態與摩擦力，平常 0 分；本宮或對宮化忌引爆時每顆 −1。
  火貪、鈴貪（使用者 2026-12-16 依講義改，選 A）：貪狼宮的三方四正（本宮、對宮、三合）有火星或鈴星，
  而且三方四正同時有化祿＋化權或化祿＋化科 → +1（衝勁轉成事業突破的能量）。
- 總分 ≥ +2 吉、≤ −2 凶，其他平。
- 星曜五行對宮位地支五行的生剋只描述、不計分（星剋宮＝內耗衝突）。
"""
from __future__ import annotations

from fortune.ziwei.engine import BRANCHES, HUA_NAMES, sihua_for

LUCKY6 = ["左輔", "右弼", "文昌", "文曲", "天魁", "天鉞"]
AMPLIFY_TROUBLE = {"左輔", "右弼", "文昌", "文曲"}       # 遇忌逢煞時特別會把麻煩放大
SHA6 = ["擎羊", "陀羅", "火星", "鈴星", "地空", "地劫"]
GOOD_HUA = ("化祿", "化權", "化科")

BRANCH_ELEMENT = {"寅": "木", "卯": "木", "巳": "火", "午": "火", "申": "金", "酉": "金", "亥": "水", "子": "水",
                  "辰": "土", "戌": "土", "丑": "土", "未": "土"}
_GEN = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}     # 甲生乙
_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}      # 甲剋乙


def sanfang(b: int) -> tuple[int, int, int]:
    """地支 index → (對宮, 三合一, 三合二)。"""
    return (b + 6) % 12, (b + 4) % 12, (b + 8) % 12


def relation(star_el: str, palace_el: str) -> str:
    if star_el == palace_el:
        return "比和：穩定"
    if _GEN[palace_el] == star_el:
        return "宮生星：得地生扶"
    if _GEN[star_el] == palace_el:
        return "星生宮：付出、洩氣"
    if _KE[palace_el] == star_el:
        return "宮剋星：受制"
    return "星剋宮：內耗衝突"


def element_lines(major: list[str], branch: str) -> list[str]:
    """主星五行 vs 宮位地支五行：「太陰癸水入丑土宮（宮剋星：受制）」。"""
    from fortune.ziwei.health import elements
    pe = BRANCH_ELEMENT[branch]
    out = []
    for s in major:
        for stem, el in elements(s):
            out.append(f"{s}{stem}{el[-1]}入{branch}{pe}宮（{relation(el[-1], pe)}）")
    return out


def _star_branch(palaces: list[dict]) -> dict[str, int]:
    return {s: BRANCHES.index(p["branch"]) for p in palaces for s in p["major"] + p["lucky"] + p["unlucky"] + p["other"]}


def placements(palaces: list[dict], sources: list[tuple[str, str]], variant: str) -> list[tuple[str, str, str, int]]:
    """四化落點：[(來源, 星, 化X, 地支 index)]；sources＝[(「生年」, 年干), (「大限」, 宮干), …]。"""
    sb = _star_branch(palaces)
    return [(src, s, h, sb[s]) for src, stem in sources for s, h in zip(sihua_for(stem, variant), HUA_NAMES) if s in sb]


def score(palaces: list[dict], b: int, hua: list[tuple[str, str, str, int]]) -> tuple[int, list[str]]:
    """本宮地支 b 的分數與逐項理由。"""
    at = {BRANCHES.index(p["branch"]): p for p in palaces}
    p, (opp, h1, h2) = at[b], sanfang(b)
    name = lambda x: at[x]["name"]  # noqa: E731
    pts, why = 0, []
    good_near = bad_trigger = False
    for src, s, h, loc in hua:
        tag = f"{src}{s}{h}"
        if h in GOOD_HUA:
            if loc == b:
                pts += 2; why.append(f"{tag}入本宮 +2"); good_near = True
            elif loc in (opp, h1, h2):
                pts += 1; why.append(f"{tag}入三方（{name(loc)}）+1"); good_near = True
        else:
            if loc == b:
                pts -= 2; why.append(f"{tag}入本宮 −2（自己的心結、內部問題）"); bad_trigger = True
            elif loc == opp:
                pts -= 3; why.append(f"{tag}入對宮{name(opp)}沖本宮 −3（外部衝擊）"); bad_trigger = True
            elif loc in (h1, h2):
                pts -= 1; why.append(f"{tag}入三合{name(loc)} −1")
    ji_blast = bad_trigger
    sha = [s for s in p["unlucky"] if s in SHA6]
    lucky = [s for s in p["lucky"] if s in LUCKY6]
    if lucky:
        if ji_blast or sha:
            n = -len(lucky) - len([s for s in lucky if s in AMPLIFY_TROUBLE])
            pts += n; why.append(f"六吉{'、'.join(lucky)}遇{'忌' if ji_blast else '煞'}，放大麻煩 {n:+d}".replace("-", "−"))
        elif good_near:
            pts += len(lucky); why.append(f"六吉{'、'.join(lucky)}遇祿權科，放大好處 +{len(lucky)}")
        else:
            why.append(f"六吉{'、'.join(lucky)}：沒有四化可放大，0")
    if sha:
        if ji_blast:
            pts -= len(sha); why.append(f"煞星{'、'.join(sha)}被化忌引爆 −{len(sha)}")
        else:
            why.append(f"煞星{'、'.join(sha)}：變動、摩擦、非常態，未遇化忌 0")
    if "貪狼" in p["major"]:
        sf = (b, opp, h1, h2)
        fl = [s for x in sf for s in at[x]["unlucky"] if s in ("火星", "鈴星")]
        hs = {h for _, _, h, loc in hua if loc in sf}
        if fl and "化祿" in hs and ({"化權", "化科"} & hs):
            pts += 1; why.append(f"{'火貪' if '火星' in fl else '鈴貪'}（貪狼三方四正有{'、'.join(dict.fromkeys(fl))}，又有化祿與{'化權' if '化權' in hs else '化科'}：衝勁轉成事業突破）+1")
    if not why:
        why.append("本宮與三方沒有四化、六吉、煞星，0")
    return pts, why


def verdict(pts: int) -> str:
    return "吉" if pts >= 2 else ("凶" if pts <= -2 else "平")


RULE_TEXT = "規則：主星、雜曜不計分；祿權科入本宮+2、入三方+1；化忌入本宮−2、對宮沖−3、三合−1；六吉放大（遇忌煞為負）；煞星遇化忌引爆才扣；≥+2 吉、≤−2 凶"
