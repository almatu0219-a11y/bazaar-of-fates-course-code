"""引動宮位（使用者流派・課堂筆記整理，2026-12-16 使用者決定口徑）。

以「線」為單位（一宮加它的對宮）：命遷、兄友、夫官、子田、財福、父疾，宮名用本命宮名。
這一年的引動有五種，各自落在本命哪一條線：
- 流命、小命、大命：流年命宮、小限命宮、大限命宮踩在本命哪一宮。
- 雙羊陀：大限擎羊與流年擎羊落在同一條線（擎羊、陀羅永遠夾著祿存，兩顆擎羊同線時兩顆陀羅一定也同線，
  所以只算一次，寫成「雙羊陀」，避免重複計分——使用者 2026-12-16 決定）。
- 雙忌：大限化忌與流年化忌落在同一條線。
「雙」只算大限＋流年這兩層（使用者 2026-12-16 決定；四層版本幾乎每年每人都有，分辨力低）。
統計每條線被引動幾次，次數多的就是這一年的核心議題；只描述，不加減吉凶分數。
"""
from __future__ import annotations

from fortune.ziwei import engine as Z

LINES = ["命遷", "兄友", "夫官", "子田", "財福", "父疾"]
TOPIC = {"命遷": "自己的狀態與外出、外在環境", "兄友": "朋友、平輩與手足", "夫官": "感情，也牽動工作與生活重心",
         "子田": "財與家庭（破財、孩子或家裡的事）", "財福": "錢財與來財方式", "父疾": "規範或法律方面的麻煩、心情與身體"}
HOW = ("引動宮位（使用者流派・課堂筆記整理）：以本命的六條線（一宮加對宮）為單位，數這一年流年命宮、小限命宮、大限命宮踩在哪條線，"
       "以及大限與流年的擎羊（雙羊陀，只算一次）、化忌（雙忌）落在同一條線；被引動越多次的線就是這一年的核心議題。"
       "「雙」只算大限＋流年（使用者 2026-12-16 決定）。只描述，不加減吉凶分數。")


def line_of(life: int, b: int) -> str:
    """命宮地支 life、某宮地支 b → 它在本命的哪一條線。"""
    return LINES[((life - b) % 12) % 6]


def facts(c, cur, year: int | None, variant: str, Fact, male: bool | None = None) -> list:
    if year is None or cur is None:
        return []
    from fortune.ziwei.layers import xiaoxian_branch
    from fortune.ziwei.shaji import _yang_tuo
    at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    life = Z.BRANCHES.index(c.palace("命宮").branch)
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    name = lambda b: f"{at[b].name}（{Z.BRANCHES[b]}）"  # noqa: E731
    ys = Z.STEMS[(year - 4) % 10]
    events: dict[str, list[str]] = {ln: [] for ln in LINES}

    walks = [("流命", (year - 4) % 12), ("大命", Z.BRANCHES.index(cur.branch))]
    if male is not None:
        walks.insert(1, ("小命", xiaoxian_branch(c.lunar["year_gz"][1], year - int(c.lunar["year"]) + 1, male)))
    for tag, b in walks:
        events[line_of(life, b)].append(f"{tag}踩本命{name(b)}")

    (dy, _), (ly, _) = _yang_tuo(cur.stem), _yang_tuo(ys)
    if line_of(life, dy) == line_of(life, ly):
        events[line_of(life, dy)].append(f"雙羊陀（大限擎羊在{name(dy)}、{year}流年擎羊在{name(ly)}）")
    dj, lj = Z.sihua_for(cur.stem, variant)[3], Z.sihua_for(ys, variant)[3]
    if dj in star_b and lj in star_b and line_of(life, star_b[dj]) == line_of(life, star_b[lj]):
        events[line_of(life, star_b[dj])].append(
            f"雙忌（{dj}大限化忌在{name(star_b[dj])}、{lj}{year}流年化忌在{name(star_b[lj])}）")

    out = []
    hit = sorted(((len(v), ln) for ln, v in events.items() if v), key=lambda x: (-x[0], LINES.index(x[1])))
    for n, ln in hit:
        out.append(Fact(id=f"ziwei.yindong.{year}.{ln}", group="引動宮位", label=f"{year} 引動宮位・{ln}線 {n} 次",
                        value="；".join(events[ln]), note=f"{ln}線的課題：{TOPIC[ln]}", how=HOW))
    top = hit[0][0]
    main = [ln for n, ln in hit if n == top]
    out.append(Fact(id=f"ziwei.yindong.{year}.重點", group="引動宮位", label=f"{year} 引動最多的線",
                    value="、".join(f"{ln}線（{top} 次）" for ln in main),
                    note="；".join(f"{ln}：{TOPIC[ln]}" for ln in main)
                         + ("" if top > 1 else "；每條線都只被引動 1 次，沒有特別集中的議題")
                         + "。要再看小限、流年的同一條線有沒有煞忌破損來交叉驗證；沒有的話，可能是流年財福線有破而連帶影響",
                    how=HOW))
    return out
