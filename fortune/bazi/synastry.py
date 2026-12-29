"""八字合盤（4-5）— 兩張盤並排，比對日主五行、天干五合、地支合沖刑。
每一項結論都能追回兩張盤的哪一格（evidence 帶 who + fact_id）。"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from fortune.bazi.engine import BRANCH_ELEM, BRANCHES, KE, LIUCHONG, LIUHE, SANHE, SHENG, STEM_ELEM, STEM_HE, STEMS, XING
from fortune.birth import BirthInput
from fortune.chart import ChartData, bazi_chart


class SynastryItem(BaseModel):
    kind: str                     # 合 | 沖 | 生 | 剋 | 同
    title: str
    text: str
    evidence: list[dict[str, str]] = Field(default_factory=list)


class Synastry(BaseModel):
    a: ChartData
    b: ChartData
    items: list[SynastryItem]
    a_ziwei: ChartData | None = None
    b_ziwei: ChartData | None = None
    ziwei_items: list[SynastryItem] = Field(default_factory=list)
    score: dict[str, int] = Field(default_factory=dict)   # 2026-12-11 起不打分數（使用者：整個系統不判吉凶）；保留欄位相容舊畫面，一律空
    summary: str
    reading: str = ""
    relation: str = "love"        # 關係類型：love 情人伴侶｜friend 朋友｜family 家人｜work 工作朋友｜money 借錢投資｜team 夥伴下屬


_PILLAR_ZH = {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "時柱"}


def _pillars(c: ChartData) -> dict[str, tuple[str, str]]:
    return {p["name"][0]: (p["stem"], p["branch"]) for p in c.payload["pillars"]}   # 年/月/日/時 → (干, 支)


def compare(a: ChartData, b: ChartData) -> list[SynastryItem]:
    na, nb = a.birth.get("name") or "甲方", b.birth.get("name") or "乙方"
    pa, pb = _pillars(a), _pillars(b)
    items: list[SynastryItem] = []

    # 1. 日主五行生剋
    da, db = pa["日"][0], pb["日"][0]
    ea, eb = STEM_ELEM[STEMS.index(da)], STEM_ELEM[STEMS.index(db)]
    ev = [{"who": "a", "fact_id": "bazi.day_master"}, {"who": "b", "fact_id": "bazi.day_master"}]
    if ea == eb:
        items.append(SynastryItem(kind="同", title="日主同氣", text=f"{na}日主{da}{ea}、{nb}日主{db}{eb}，同屬{ea}，頻率相近，容易理解彼此，也容易在同一件事上固執。", evidence=ev))
    elif SHENG[ea] == eb:
        items.append(SynastryItem(kind="生", title="日主相生", text=f"{na}日主{da}{ea}生{nb}日主{db}{eb}：{na}較常付出、照顧對方。", evidence=ev))
    elif SHENG[eb] == ea:
        items.append(SynastryItem(kind="生", title="日主相生", text=f"{nb}日主{db}{eb}生{na}日主{da}{ea}：{nb}較常付出、照顧對方。", evidence=ev))
    elif KE[ea] == eb:
        items.append(SynastryItem(kind="剋", title="日主相剋", text=f"{na}日主{da}{ea}剋{nb}日主{db}{eb}：{na}在關係裡較強勢，需留意壓迫感。", evidence=ev))
    else:
        items.append(SynastryItem(kind="剋", title="日主相剋", text=f"{nb}日主{db}{eb}剋{na}日主{da}{ea}：{nb}在關係裡較強勢，需留意壓迫感。", evidence=ev))

    # 2. 日干五合（最直接的緣分訊號）
    key = tuple(sorted((da, db)))
    if key in STEM_HE:
        items.append(SynastryItem(kind="合", title="日干五合", text=f"{na}的{da}與{nb}的{db}天干五合（合{STEM_HE[key]}），彼此吸引、互補明顯。", evidence=ev))

    # 3. 地支關係：日支對日支最重要，其餘柱次之
    def branch_items(ka: str, kb: str, weight: str):
        ba, bb = pa[ka][1], pb[kb][1]
        evb = [{"who": "a", "fact_id": f"bazi.pillar.{_KEY[ka]}"}, {"who": "b", "fact_id": f"bazi.pillar.{_KEY[kb]}"}]
        pair = tuple(sorted((ba, bb)))
        label = f"{na}{ka}支{ba}與{nb}{kb}支{bb}"
        if pair in LIUHE or (pair[1], pair[0]) in LIUHE:
            items.append(SynastryItem(kind="合", title=f"{ka}支六合{weight}", text=f"{label}六合，相處自然、容易合拍。", evidence=evb))
        elif pair in LIUCHONG or (pair[1], pair[0]) in LIUCHONG:
            items.append(SynastryItem(kind="沖", title=f"{ka}支相沖{weight}", text=f"{label}相沖，{'日支代表配偶宮，' if ka == kb == '日' else ''}容易在生活節奏上起摩擦，要靠溝通化解。", evidence=evb))
        elif (ba, bb) in XING or (bb, ba) in XING:
            items.append(SynastryItem(kind="沖", title=f"{ka}支相刑{weight}", text=f"{label}相刑，互相挑剔的機率高。", evidence=evb))
        else:
            for x, y, z, elem in SANHE:
                if {ba, bb} <= {x, y, z} and ba != bb:
                    items.append(SynastryItem(kind="合", title=f"{ka}支半三合{weight}", text=f"{label}半三合{elem}局，目標一致時合作愉快。", evidence=evb))
                    break

    branch_items("日", "日", "（配偶宮）")
    branch_items("年", "年", "")
    branch_items("月", "月", "")
    if "時" in pa and "時" in pb:
        branch_items("時", "時", "")

    # 4. 喜用互補：對方日主五行是不是我的喜用
    fa = set(next(f.value for f in a.facts if f.id == "bazi.favourable").split("、"))
    fb = set(next(f.value for f in b.facts if f.id == "bazi.favourable").split("、"))
    evf = [{"who": "a", "fact_id": "bazi.favourable"}, {"who": "b", "fact_id": "bazi.day_master"}]
    if eb in fa:
        items.append(SynastryItem(kind="生", title="對方是你的喜用", text=f"{nb}的日主{eb}正是{na}的喜用五行，相處對{na}有補益。", evidence=evf))
    evf2 = [{"who": "b", "fact_id": "bazi.favourable"}, {"who": "a", "fact_id": "bazi.day_master"}]
    if ea in fb:
        items.append(SynastryItem(kind="生", title="你是對方的喜用", text=f"{na}的日主{ea}正是{nb}的喜用五行，相處對{nb}有補益。", evidence=evf2))
    return items


_KEY = {"年": "year", "月": "month", "日": "day", "時": "hour"}


def _luck_names(c: ChartData, branch: str) -> str:
    """地支 branch 在這張盤目前大限、今年流年各是哪一宮：「大限夫妻宮、2026 流年財帛宮」。"""
    from fortune.ziwei.engine import BRANCHES, PALACE_NAMES
    b = BRANCHES.index(branch)
    out = []
    dx = next((d for d in ((c.payload.get("luck") or {}).get("daxian") or []) if d.get("current")), None)
    if dx:
        out.append(f"大限{PALACE_NAMES[(BRANCHES.index(dx['branch']) - b) % 12]}")
    ln = next((x for x in c.facts if x.id.startswith("ziwei.liunian.") and "今年" in x.note), None)
    if ln:
        y = int(ln.id.rsplit(".", 1)[-1])
        out.append(f"{y} 流年{PALACE_NAMES[((y - 4) % 12 - b) % 12]}")
    return "、".join(out)


def compare_ziwei(a: ChartData, b: ChartData) -> list[SynastryItem]:
    """紫微合盤：對方命宮主星與我夫妻宮、他人生年四化飛入（北派，雙向、祿權科忌、本命與運限）、夫妻宮對照。"""
    na, nb = a.birth.get("name") or "甲方", b.birth.get("name") or "乙方"
    pa = {p["name"]: p for p in a.payload["palaces"]}
    pb = {p["name"]: p for p in b.payload["palaces"]}
    items: list[SynastryItem] = []

    def opp(pal: dict, name: str) -> dict:
        br = pal[name]["branch"]
        from fortune.ziwei.engine import BRANCHES
        ob = BRANCHES[(BRANCHES.index(br) + 6) % 12]
        return next(p for p in pal.values() if p["branch"] == ob)

    # 1. 對方命宮主星是否落在我夫妻宮（或其對宮）
    for me, other, pm, po, who in ((na, nb, pa, pb, ("a", "b")), (nb, na, pb, pa, ("b", "a"))):
        my_fuqi = set(pm["夫妻宮"]["major"]) | set(opp(pm, "夫妻宮")["major"])
        hit = [s for s in po["命宮"]["major"] if s in my_fuqi]
        if hit:
            items.append(SynastryItem(kind="合", title=f"{other}的命宮主星入{me}的夫妻宮",
                                      text=f"{other}命宮主星{'、'.join(hit)}，正是{me}夫妻宮（含對宮）的主星，傳統視為容易把對方當成「理想中的伴侶樣子」。",
                                      evidence=[{"who": who[1], "fact_id": "ziwei.palace.命宮"}, {"who": who[0], "fact_id": "ziwei.palace.夫妻宮"}]))
    # 2. 他人生年四化飛入（北派，使用者流派・讀書筆記第六章 2026-12-13）：對方生年祿權科忌四顆星落在我盤的哪一宮，
    #    雙向都算；本命宮位是長遠影響，目前大限、今年流年的宮位隨運限改變
    for giver, receiver, cg, cr, who in ((na, nb, a, b, ("a", "b")), (nb, na, b, a, ("b", "a"))):
        for hua in ("化祿", "化權", "化科", "化忌"):
            f = cg.fact(f"ziwei.hua.{hua}")
            if not f:
                continue
            star = f.value.split("（")[0]
            p = next((p for p in cr.payload["palaces"] if star in p["major"] + p["lucky"] + p["other"]), None)
            if not p:
                continue
            luck = _luck_names(cr, p["branch"])
            from fortune.ziwei import star_traits as ST
            st = ST.phrase(star, hua)                    # 星曜特性（2026-12-24 使用者要求）
            items.append(SynastryItem(
                kind=hua[-1], title=f"{giver}的生年{hua}飛入{receiver}的{p['name']}",
                text=f"{giver}生年{hua}在{star}，這顆星在{receiver}的本命{p['name']}（長遠的影響）" + (f"；在{receiver}目前的運限是{luck}（隨運限改變）" if luck else "") + "。"
                     + (f"星曜：{st}。" if st else ""),
                evidence=[{"who": who[0], "fact_id": f"ziwei.hua.{hua}"}, {"who": who[1], "fact_id": f"ziwei.palace.{p['name']}"}]))
    # 3. 兩人夫妻宮主星性質對照（煞星數）
    sa, sb = len(pa["夫妻宮"]["unlucky"]), len(pb["夫妻宮"]["unlucky"])
    kind = "同" if (sa == 0) == (sb == 0) else "沖"
    items.append(SynastryItem(kind=kind, title="夫妻宮對照",
                              text=f"{na}夫妻宮{'、'.join(pa['夫妻宮']['major']) or '空宮'}（煞星 {sa}）；{nb}夫妻宮{'、'.join(pb['夫妻宮']['major']) or '空宮'}（煞星 {sb}）。"
                                   + ("兩人對感情的期待型態相近。" if kind == "同" else "一方較能耐磨、一方較求平順，節奏要互相遷就。"),
                              evidence=[{"who": "a", "fact_id": "ziwei.palace.夫妻宮"}, {"who": "b", "fact_id": "ziwei.palace.夫妻宮"}]))
    return items


def synastry(a_in: BirthInput, b_in: BirthInput, *, today: date | None = None, school=None, relation: str = "love",
             cancel=None) -> Synastry:
    a, b = bazi_chart(a_in, today=today, school=school), bazi_chart(b_in, today=today, school=school)
    items = compare(a, b)
    az = bz = None
    zitems: list[SynastryItem] = []
    try:
        from fortune.chart import ziwei_chart
        az, bz = ziwei_chart(a_in, today=today, school=school), ziwei_chart(b_in, today=today, school=school)
        zitems = compare_ziwei(az, bz)
    except Exception:  # noqa: BLE001 — 任一方缺時辰就不做紫微合盤
        az = bz = None
    na, nb = a_in.name or "甲方", b_in.name or "乙方"
    # 不打分數、不算淨值（使用者 2026-12-11）：只說明比對項目怎麼分類
    summary = f"{na}與{nb}的合盤：下面列出兩張盤之間「容易契合」與「需要磨合」的地方，不打分數、不判合不合。"
    s = Synastry(a=a, b=b, items=items, a_ziwei=az, b_ziwei=bz, ziwei_items=zitems, summary=summary)
    s.relation = relation
    s.reading = _reading(s, relation, cancel)
    return s


SYN_SECTIONS = ("兩人的互動", "容易契合的地方", "需要磨合的地方", "相處建議")

# 他人生年四化飛入怎麼解讀（使用者流派・讀書筆記第六章 2026-12-13；合盤維持只說契合與磨合，不下判斷）
FEIHUA_RULE = (
    "- 「生年祿／權／科／忌飛入」是北派飛化：一方的生年四化星落在另一方盤上的哪一宮。落在本命宮位是長遠的影響，"
    "落在目前大限、今年流年的宮位會隨運限改變（現在契合，換運限後可能變成摩擦或疏離，反過來也一樣）。"
    "飛化只對實際有接觸、有往來的人有效；對方的化祿只是局部助力，仍要看自己盤上本來的狀況，不可只靠外力。\n"
    "- 化祿：多出來的緣分、付出、好處或機會。落命宮像照顧全局；落夫妻宮多關懷（同性則是工作、人脈上的幫忙）；"
    "落子女、財帛、田宅、福德多和進財、用錢、享樂或心靈契合有關（財帛也包含用錢與賺錢的機會）；落疾厄是關心你的身體、一起吃喝玩樂的享受與親密；"
    "落遷移是讓你在外開心、重視你內心的想法，是命宮之外最讓人開心的位置；落官祿、交友、兄弟、父母則是在那方面的人事物上表現善意。\n"
    "- 化權：加強、掌控、督促或壓力；看兩人親疏與互動多寡，在工作、財務、感情上可能是推動力，也可能帶來被干涉、被管的感覺。\n"
    "- 化科：名聲、面子、曝光、關注，或表面、口頭上的表現；落遷移、官祿、交友多和名望、人脈、形象有關；"
    "落財帛、田宅、子女可能是花錢講排場、口頭關心，或有點虛的感覺。\n"
    "- 化忌：空缺——因為有空缺才有需要與動力（可以變成拚勁或督促），也可能因為太在意、缺乏安全感而有摩擦、花費或牽掛。"
    "落命宮、夫妻宮、福德宮是情感與心靈上的需要與牽掛；落財帛、田宅、子女和金錢、財庫、家庭、親密關係有關，可能有花費壓力，也可能激發賺錢動力；"
    "落官祿是工作壓力或內心世界、交友是同事合夥的互動、遷移是心裡牽掛對方，也常在對方面前擔心自己表現不好、疾厄是對方的體力勞動要求難以拒絕，也可能是親密上的契合（互相化忌入疾厄不代表對身體不好）、兄弟看有沒有和母親或手足互動。"
    "一方化忌入另一方命宮，被飛入的人比較容易在意對方的要求、需要對方。\n")
SYN_STAR_RULE = ("- 星曜特性（必寫）：每條「生年祿／權／科／忌飛入」後面的「星曜：」說明這顆星代表的人事，寫兩人互動時要照它講出"
                 "是在什麼事上順、在什麼事上卡（例如對方的太陰化祿飛入＝在存款、照顧、家務上讓你覺得被照顧），不可只寫「化祿飛入某宮」。\n")
RELATION_RULE = {
    "love": "- 這次看的是情人、伴侶：化祿入命宮或夫妻宮的一方比較會照顧、疼愛對方（化科偏重面子與表面）；化祿之外又有化忌入命宮、夫妻宮或福德宮，"
            "感情容易升溫也容易牽掛；化忌在命宮、夫妻宮、福德宮或子女宮、疾厄宮，是心靈或親密上的需要，容易讓人深愛；"
            "彼此有忌也有祿，比較能兼顧深愛與溫柔；只有權與忌、沒有祿和科，容易一方牽腸掛肚或關係緊繃，要多磨合。"
            "提醒命主先分清楚自己真正在乎和可以不在乎的條件。簡單看法（課堂筆記）：我的化忌入對方、對方的化祿入我，比較容易成為伴侶。"
            "一方的生年四化飛入另一方的命宮或夫妻宮時，對被飛入的人的影響（課堂）：化忌是讓對方離不開、特別上心，化權是讓對方願意聽、關係比較穩，"
            "化科是讓對方覺得有面子，化祿是讓對方覺得舒服開心；黏著力依序是化忌＞化權＞化科＞化祿。互相化祿最理想，互相化忌是彼此離不開、也容易吵成歡喜冤家。"
            "飛入本命夫妻宮影響一輩子的感情感受，飛入流年夫妻宮只影響當年，飛入大限夫妻宮影響那十年。"
            "（課堂第四課）一方的化祿、化權、化科飛入另一方的父母宮＝容易讓對方的父母滿意、願意帶回家；化忌飛入另一方的交友宮＝交往後對方和朋友變疏遠、重心全放在感情上。"
            "飛入命宮、夫妻宮、子女宮、田宅宮、官祿宮這些感情婚姻的核心宮位，力量比飛入其他宮強。\n",
    "work": "- 這次看的是工作上的朋友：對方化祿或化科入命宮、官祿、遷移、財帛、福德、交友，在工作上容易得到幫忙（對外拓展看遷移、官祿，求財看財帛、福德）；"
            "化忌入命宮或官祿有時是壓力也是動力；化忌入財帛、田宅、子女，合作上要多磨合、多注意界線。"
            "找下屬、帶團隊（課堂）：上司的化權飛入下屬的命宮或官祿宮最好，對方比較願意聽、也比較穩；找客戶、合作夥伴：對方的化祿飛入自己的財帛宮最好，其次命宮；"
            "要有實際往來才算數，帶財的現象看當年流年，不是每年都有。\n",
    "money": "- 這次看的是借錢、投資的往來：資金上的幫助看對方化祿入命宮、遷移、財帛、福德，尤其入子女、田宅（財庫）比較有實質的資金往來；"
             "化科多半是口頭承諾、說得好聽但不一定真的出資；自己的財庫宮位煞忌多時，錢也不容易留住。不給投資建議，只說兩人在金錢往來上的契合與要注意的地方。\n",
    # 朋友、家人（使用者 2026-12-14 加；書上沒有專節，依 6-1、6-2 的四化落宮意思整理）
    "friend": "- 這次看的是朋友：對方化祿入命宮、遷移、交友、福德，比較合得來、願意付出與分享；化科入這些宮多是面子上、口頭上的關心，"
              "或一起出去時很有面子；化權入命宮、遷移是會督促你、帶著你走，也可能讓人覺得被管；化忌入命宮或福德是心裡在意、牽掛對方，"
              "也容易因為期待不同而有摩擦；化忌入財帛、田宅、子女要多注意金錢往來的界線。朋友是平輩，兩人的交友宮、兄弟宮也可以一起參考。"
              "簡單看法（課堂筆記）：找朋友、客戶看對方的化祿入我。\n",
    "family": "- 這次看的是家人（父母、兄弟姊妹、子女或其他家人）：對方化祿入命宮、田宅（家）、福德，多半是照顧、包容、讓家裡有溫暖；"
              "化祿入父母、兄弟、子女這些六親宮，是在那段家人關係上多付出、多緣分；化權是管教、要求或想替對方做主，也可能是撐起家裡的力量；"
              "化科是重視家裡的面子、口頭上的關心；化忌入命宮、福德是心裡放不下、牽掛對方，入田宅是為家裡的事操心，"
              "入財帛、子女可能有金錢上的付出或負擔。兄弟宮也看母親，長輩看出生時他們的狀態與怎麼對待你。"
              "家人是長期的關係，飛入本命的影響比運限更重；說的時候用家人相處的角度，不要寫成愛情。\n",
    "team": "- 這次看的是夥伴、下屬：對方化祿入命宮、遷移、官祿、交友（留意破軍化祿，或太陽在申酉戌亥子丑的限制），或化科入相關宮位，比較願意配合；"
            "命主自己的化權或化忌入對方的命宮、官祿、夫妻、遷移、福德，比較能帶動對方配合要求；宮內煞忌多時效果打折。"
            "簡單看法（課堂筆記）：找下屬看我的化權入對方。\n",
}
RELATION_ZH = {"love": "情人、伴侶", "friend": "朋友", "family": "家人", "work": "工作上的朋友", "money": "借錢、投資", "team": "夥伴、下屬"}


def person_brief(c: ChartData, z: ChartData | None, who: str) -> str:
    """合盤給 AI 的一個人摘要：八字日主、旺衰、喜用、日柱；紫微命宮、夫妻宮、福德宮（有時辰才有）。"""
    rows = [f"{who}："]
    for fid in ("bazi.day_master", "bazi.strength", "bazi.favourable", "bazi.pillar.day"):
        f = c.fact(fid)
        if f:
            rows.append(f"- {f.label}：{f.value}")
    if z:
        for pname in ("命宮", "夫妻宮", "福德宮"):
            f = z.fact(f"ziwei.palace.{pname}")
            if f:
                rows.append(f"- 紫微{pname}：{f.value}")
    return "\n".join(rows)


class SynastryCancelled(Exception):
    """使用者按了「停止合盤」（連線中斷）：往模型的串流已關掉。"""


def _reading(s: Synastry, relation: str = "love", cancel=None) -> str:
    from fortune.reading import llm
    from fortune.reading.persona import load_persona
    persona = load_persona()
    allitems = s.items + s.ziwei_items
    facts = "\n".join(f"- [{i.kind}] {i.title}：{i.text}" for i in allitems)
    avoid = persona.avoid({"醫療": "醫療", "投資": "投資", "法律": "法律", "生死": "生死"})
    secs = "、".join(f"「{t}」" for t in SYN_SECTIONS)
    # 加長（使用者 2026-12-11）：四段、生活化、不判吉凶；術語與比對項目放在每段的「依據」行
    sysmsg = (f"你是命理師「{persona.name}」。{persona.style}\n"
              "只根據下面列出的兩人摘要與合盤比對結果說話，不可自行推算干支、星曜或宮位；"
              f"不談{avoid}；不用「保證」「一定」。\n"
              "- 不判合不合、配不配，不打分數，不說「吉」「凶」「注定」「一定會分開」這類定論；只說哪裡容易契合、哪裡需要磨合、為什麼、可以怎麼做。\n"
              "- 內文用生活化的話寫，不寫干支、十神、星曜、宮位這類術語（例如不說「日支六合」，改說「生活步調很合得來」）；"
              "術語只放在每段最後的「依據」行。\n"
              + FEIHUA_RULE + SYN_STAR_RULE + RELATION_RULE.get(relation, RELATION_RULE["love"])
              + ("" if relation == "love" else
                 "- 比對結果裡和夫妻宮有關的項目（命宮主星入夫妻宮、夫妻宮對照）是感情面的通論；這次不是看感情，"
                 "只當兩人個性、相處節奏互不互補的背景，不要寫成愛情或伴侶。\n") +
              f"- 用繁體中文，分 {secs} 四段，順序固定；每段 150–300 字，段名單獨一行、後接全形冒號，段與段之間空一行。"
              "每段最後另起一行寫「依據：」，列出這段用到的比對項目標題（照下面清單的標題原文，用頓號分隔；沒有就寫「無」）。"
              "不要用 Markdown（不要 ** 或 #）。")
    user = f"{s.summary}\n\n=== 兩人摘要 ===\n{person_brief(s.a, s.a_ziwei, '甲方')}\n\n{person_brief(s.b, s.b_ziwei, '乙方')}\n\n=== 比對結果 ===\n{facts}"

    def fallback() -> str:
        good = [i for i in allitems if i.kind in ("合", "生", "同", "祿", "科")]
        bad = [i for i in allitems if i.kind in ("沖", "剋", "忌")]
        line = lambda xs: "；".join(i.text for i in xs) or "沒有特別的項目"   # noqa: E731
        ev = lambda xs: "、".join(i.title for i in xs) or "無"   # noqa: E731
        return ("（離線示範）\n兩人的互動：\n" + s.summary + "\n依據：無\n\n"
                f"容易契合的地方：\n{line(good)}\n依據：{ev(good)}\n\n"
                f"需要磨合的地方：\n{line(bad)}\n依據：{ev(bad)}\n\n"
                f"相處建議：\n磨合的地方靠溝通與分工，契合的地方多加運用。{persona.closing}\n依據：無")
    import re
    # 上限跟一般解讀一樣：思考型模型（例如 Gemini 2.5）的推理 token 也算在內，原本 800 常常寫到一半就被截斷（2026-12-11 修）
    from fortune.config import get_settings
    if cancel is None:
        res = llm.complete(sysmsg, user, fallback=fallback, max_tokens=get_settings().reading_max_tokens)
    else:                                                  # 可中途停止（使用者 2026-12-13）：用串流，按停止就關掉往模型的連線、不再計費
        gen = llm.stream(sysmsg, user, fallback=fallback, max_tokens=get_settings().reading_max_tokens)
        res = None
        try:
            for item in gen:
                if cancel.is_set():
                    raise SynastryCancelled()
                if isinstance(item, llm.LLMResult):
                    res = item
        finally:
            gen.close()
        if cancel.is_set():
            raise SynastryCancelled()
        if res is None:
            res = llm.LLMResult(text=fallback(), backend="mock")
    text = res.text + ("\n（AI 這次輸出達到長度上限被截斷，內容可能不完整，請再按一次「合盤」。）" if res.truncated else "")
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)          # 模型偶爾還是會加粗，拿掉
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    pat = "|".join(SYN_SECTIONS)
    return re.sub(rf"(?<!\n)({pat})[：:]", r"\n\1：", text).strip()
