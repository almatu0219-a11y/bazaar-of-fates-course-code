"""紫微「先看這張盤說什麼」（使用者 2027-01-01 審定，參考網站的排盤概況）：程式照盤寫，不叫 AI、不扣次數。

- 個性：命宮主星（14 主星個性表，使用者審定）；空宮照本流派借對宮（宮內有四煞或昌曲不借）；
  命宮有四煞加「注意力放在哪」（課堂第四課，知識卡同一套說法）；命宮有生年化忌加一句。
- 今年的重心：流年命宮落在本命哪一宮（宮位→生活領域表，今日卡片已審定）。
- 今年比較順：流年化祿落在本命哪一宮，配星曜特性表（2026-12-24 審定）。
- 今年要留意：流年化忌、流年擎羊、流年陀羅落在本命哪一宮。只疊流年＋本命兩層。
內文白話，術語只放在 basis（依據）一行。缺點直說（使用者 2026-12-29）。
"""
from __future__ import annotations

from typing import Any

from fortune.birth import BirthInput
from fortune.reading.today import AREA, AREA_COMPANY

# 14 主星個性（使用者 2027-01-01 審定）
PERSONALITY = {
    "紫微": "有主見、愛面子，習慣自己作主；缺點是耳根子軟又不愛認錯，沒人捧場時容易悶",
    "天機": "腦筋快、點子多、反應靈活；缺點是想太多、容易反覆，計畫常改來改去",
    "太陽": "熱心大方、願意付出，喜歡被看見；缺點是好面子、容易付出過頭，累了也不說",
    "武曲": "務實果斷、重執行，看重錢和結果；缺點是說話直、不夠圓融，感情表達偏硬",
    "天同": "隨和好相處、重視心情；缺點是怕麻煩、容易拖延，壓力來時想躲",
    "廉貞": "有原則、懂人際分寸；缺點是心思複雜、好勝，容易鑽牛角尖",
    "天府": "穩重保守、會管理資源；缺點是太求穩、不愛冒險，有時顯得固執或小氣",
    "太陰": "細心溫和、重感受、會照顧人；缺點是想法藏在心裡、敏感多慮",
    "貪狼": "多才多藝、好交際、愛新鮮事；缺點是想要的多、三分鐘熱度，容易分心",
    "巨門": "觀察細、分析力強；缺點是容易懷疑，說話直接容易得罪人或引起誤會",
    "天相": "熱心助人、重公平、擅長協調；缺點是容易沒主見、被環境左右，夾在中間難做人",
    "天梁": "愛照顧人、講道理、有長者風範；缺點是愛管事、愛說教，顯得老成固執",
    "七殺": "行動力強、敢衝敢拚；缺點是急躁衝動、不愛聽勸，容易單打獨鬥",
    "破軍": "敢改變、不怕從頭來；缺點是耐性不足、變動多，花錢也多",
}
# 命宮四煞：注意力放在哪（課堂第四課，和 star.qingyang 等知識卡同一套比喻）
SHA_ATTENTION = {
    "擎羊": "注意力都放在自己：想到就做、不聽勸",
    "陀羅": "注意力放在外面、在意別人怎麼看：瞻前顧後、容易拖",
    "火星": "情緒往上衝，忍到某個點就爆發",
    "鈴星": "情緒往下埋，低調盤算、心事不說",
}
EMPTY_LIFE = "個性比較有彈性，受身邊的人和環境影響大，跟什麼人在一起就顯出不一樣的一面"
LIFE_JI = "對自己要求多，容易跟自己過不去"
YANG_WATCH = "容易衝動、硬碰硬，先想清楚再動"
TUO_WATCH = "容易拖、反覆糾結，進度慢"


def _join_personality(stars: list[str]) -> str:
    parts = [PERSONALITY[s] for s in stars if s in PERSONALITY]
    return "；另一面是".join(parts) if parts else ""


def overview(birth: BirthInput, year: int, school=None) -> dict[str, Any]:
    """回 {year, year_gz, personality[], focus, smooth[], watch[], basis}。無時辰丟 NeedsBirthTime。"""
    from fortune.school import resolve as _resolve_school
    from fortune.ziwei import engine as Z, star_traits as ST
    school = school or _resolve_school()
    c = Z.cast(birth, school=school)
    company = birth.is_company
    area = AREA_COMPANY if company else AREA
    at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    life_b = Z.BRANCHES.index(c.life_branch)
    life = at[life_b]
    basis: list[str] = []

    # 個性（公司盤不寫個性）
    personality: list[str] = []
    if not company:
        if life.major:
            personality.append(_join_personality(life.major) + "。")
            basis.append(f"命宮{'、'.join(life.major)}")
        else:
            opp = at[(life_b + 6) % 12]
            blk = Z.borrow_blockers(life)
            if opp.major and not blk:
                personality.append(f"{EMPTY_LIFE}；底子偏向：{_join_personality(opp.major)}。")
                basis.append(f"命宮空宮，借對宮{opp.name}{'、'.join(opp.major)}")
            else:
                personality.append(f"{EMPTY_LIFE}，更容易隨環境變。")
                basis.append(f"命宮空宮{'，宮內有' + '、'.join(blk) + '不借對宮' if blk else '，對宮也沒有主星'}")
        for s in ("擎羊", "陀羅", "火星", "鈴星"):
            if s in life.unlucky:
                personality.append(f"{SHA_ATTENTION[s]}。")
                basis.append(f"命宮{s}")
        if "化忌" in life.hua.values():
            star = next(k for k, v in life.hua.items() if v == "化忌")
            personality.append(f"{LIFE_JI}。")
            basis.append(f"命宮{star}化忌（生年）")

    # 流年：流年命宮＝年支那一宮；四化、羊陀依年干
    stem, br = Z.STEMS[(year - 4) % 10], (year - 4) % 12
    gz = stem + Z.BRANCHES[br]
    fp = at[br]
    focus = {"palace": fp.name, "area": area[fp.name], "text": f"心思多半放在{area[fp.name]}。"}
    basis.append(f"{year}流年{gz}，流年命宮在本命{fp.name}")
    smooth, watch = [], []
    variant = school.ziwei.sihua_variant
    for s, h in zip(Z.sihua_for(stem, variant), Z.HUA_NAMES):
        if s not in star_b or h not in ("化祿", "化忌"):
            continue
        p = at[star_b[s]]
        t = None if company else ST.TRAITS.get(s)          # 星曜特性是個人的說法；公司盤只說哪一塊
        if h == "化祿":
            smooth.append({"palace": p.name, "area": area[p.name],
                           "text": f"{area[p.name]}這塊比較順" + (f"：{t[1]}" if t and t[1] else "") + "。"})
        else:
            bad = t[2] if t and t[2] else ""
            watch.append({"palace": p.name, "area": area[p.name],
                          "text": f"{area[p.name]}這塊容易卡" + (f"：{bad}" if bad else "") + "。"})
        basis.append(f"流年{s}{h}入{p.name}")
    lu = Z._LUCUN[stem]
    for name, b, word in (("擎羊", (lu + 1) % 12, YANG_WATCH), ("陀羅", (lu - 1) % 12, TUO_WATCH)):
        p = at[b]
        watch.append({"palace": p.name, "area": area[p.name], "text": f"{area[p.name]}這塊{word}。"})
        basis.append(f"流年{name}在{p.name}")
    return {"year": year, "year_gz": gz, "company": company, "personality": personality, "focus": focus,
            "smooth": smooth, "watch": watch, "basis": "；".join(basis)}
