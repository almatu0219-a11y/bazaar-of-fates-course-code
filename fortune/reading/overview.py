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

# 流年化祿／化忌／流年命宮落在本命哪一宮（使用者 2027-01-02 審定草稿：流年四化人人同一組星，改以「落在哪一宮」為主句，星曜特性縮成小字）
LU_IN = {
    "命宮": "自己狀態好、人緣佳，主動出擊容易有收穫；也容易想犒賞自己、多花錢。",
    "兄弟宮": "兄弟姐妹、好朋友、工作搭檔帶來幫助或合作機會；彼此之間也可能有資金往來。",
    "夫妻宮": "感情加溫：單身的人有認識對象的機會，有伴的人另一半對你的助力變大。",
    "子女宮": "孩子、學生或作品有好消息；合作、投資類的事比較有進展。",
    "財帛宮": "收入管道變多、進帳機會增加；手頭鬆了也容易多花。",
    "疾厄宮": "身體較穩、體力恢復快；要留意吃太好、應酬多帶來的負擔。",
    "遷移宮": "出門、外地、對外發展有機會，在外面比在家裡順；適合跑業務、出差、拓展。",
    "交友宮": "同事、朋友、客戶帶來機會，人脈能轉成實際好處；也容易為朋友花錢、被拜託。",
    "官祿宮": "工作容易被看見，適合爭取新案子或升遷；學生讀書效率好。",
    "田宅宮": "家裡氣氛好，有添購、裝修、換屋的機會；存款或資產有機會增加。",
    "福德宮": "心情放鬆、興趣帶來樂趣；判斷偏樂觀，花錢要有節制。",
    "父母宮": "長輩、主管照顧你；文書、申請、考試比較順，跟公家單位打交道容易過關。",
}
JI_IN = {
    "命宮": "容易想太多、鑽牛角尖，壓力感重；做事常卡在自己這一關，步調要放慢。",
    "兄弟宮": "跟兄弟姐妹、好朋友、搭檔之間容易有摩擦或金錢糾葛；借錢、合夥要謹慎。",
    "夫妻宮": "感情容易有誤會、計較，對另一半的期待落差大；多溝通，不要悶著。",
    "子女宮": "為孩子、學生操心；合作、投資容易卡關或虧損，不適合加碼。",
    "財帛宮": "錢進來得慢、周轉緊，容易有預期外的支出；避免衝動花錢和高風險的事。",
    "疾厄宮": "疲勞容易累積、小毛病變多；作息要顧好，不舒服就早點看醫生。",
    "遷移宮": "出門、外地、對外事務容易不順，交通和行程多留意；在外面話少說為妙。",
    "交友宮": "同事、朋友、客戶之間容易有是非，或被別人拖累；幫人作保、借錢要三思。",
    "官祿宮": "工作壓力大、事情多又容易卡關；不適合衝動換工作，先把手上的事顧好。",
    "田宅宮": "家裡事情多、家人之間容易有摩擦；房子、修繕、存款容易有額外支出。",
    "福德宮": "心情容易煩躁、睡不好、想太多；要給自己留休息時間。",
    "父母宮": "跟長輩、主管溝通容易卡；文書、合約、申請要細看，容易出錯或延誤。",
}
# 公司版（使用者 2027-01-02 審定草稿）：宮位意思照 AREA_COMPANY；公司盤不附星曜特性
LU_IN_CO = {
    "命宮": "公司整體氣勢好，負責人判斷順手，適合主動推新計畫。",
    "兄弟宮": "合夥人、同業帶來合作或資源，有機會一起接案、分工。",
    "夫妻宮": "合作夥伴、主要客戶關係加溫，容易談成長期合作。",
    "子女宮": "新產品、分店或轉投資有進展，適合推出新東西。",
    "財帛宮": "營收和現金流入增加，收款比較順；錢多時也容易多花。",
    "疾厄宮": "內部運作順、員工狀態穩，適合整頓流程。",
    "遷移宮": "對外拓展、跑市場、參展、外地業務有機會。",
    "交友宮": "員工、客戶帶來生意，口碑或介紹能轉成實際訂單。",
    "官祿宮": "業務量上升、接案順，公司表現容易被看見。",
    "田宅宮": "適合添購設備、擴點、整修；資產或準備金有機會增加。",
    "福德宮": "團隊氣氛好、經營心態樂觀；擴張時要記得控管成本。",
    "父母宮": "銀行、主管機關比較好溝通，貸款、申請、標案、文書比較順。",
}
JI_IN_CO = {
    "命宮": "負責人壓力大、容易判斷過度保守或固執，重大決定多聽幾方意見。",
    "兄弟宮": "跟合夥人、同業之間容易有摩擦或分帳問題，合約要講清楚。",
    "夫妻宮": "合作夥伴、主要客戶容易有糾紛或流失，重要合作要簽好、常聯繫。",
    "子女宮": "新產品、分店或轉投資容易卡關或虧損，不適合加碼。",
    "財帛宮": "收款慢、周轉緊，容易有預期外的支出；現金要多留一些。",
    "疾厄宮": "內部運作容易出狀況，員工負荷重、容易流動，留意勞務與安全。",
    "遷移宮": "對外拓展容易不順，外地業務、出差、物流多留意。",
    "交友宮": "員工或客戶之間容易有是非、客訴或呆帳，應收帳款要盯緊。",
    "官祿宮": "業務壓力大、案子多又容易卡，交期和品質要顧好。",
    "田宅宮": "廠房、設備、租約容易有額外支出，準備金要顧。",
    "福德宮": "團隊士氣容易低落、負責人心煩，步調放慢，先穩住。",
    "父母宮": "銀行、主管機關、文書手續容易卡或延誤，合約、申請、稅務要細看。",
}
FOCUS_IN_CO = {
    "命宮": "今年重心在公司本身：調整方向、建立形象。",
    "兄弟宮": "今年跟合夥人、同業往來多，很多事要靠合作。",
    "夫妻宮": "今年重心在合作夥伴和主要客戶的關係。",
    "子女宮": "今年重心在新產品、分店或轉投資。",
    "財帛宮": "今年很在意現金流、營收和成本。",
    "疾厄宮": "今年重心在內部體質：流程、人力、員工負荷。",
    "遷移宮": "今年重心在對外拓展、開發新市場。",
    "交友宮": "今年員工和客戶的事佔掉不少心思。",
    "官祿宮": "今年重心在業務量和營運表現。",
    "田宅宮": "今年重心在廠房、設備、資產和準備金。",
    "福德宮": "今年比較在意經營心態和團隊氣氛。",
    "父母宮": "今年跟銀行、主管機關、文書手續打交道的事多。",
}
FOCUS_IN = {
    "命宮": "今年重心回到自己身上：想改變、想證明自己。",
    "兄弟宮": "今年常跟兄弟姐妹、好朋友、搭檔互動，很多事要靠身邊的人。",
    "夫妻宮": "今年心思放在感情和另一半，關係的變化是重點。",
    "子女宮": "今年重心在孩子、學生、作品或合作計畫。",
    "財帛宮": "今年很在意錢，收入、花費、理財都會多花心思。",
    "疾厄宮": "今年身體和體力是重點，容易覺得累，要顧好作息。",
    "遷移宮": "今年常往外跑：出差、旅行、對外發展的機會多。",
    "交友宮": "今年人際往來多，同事、朋友、客戶的事會佔掉不少心思。",
    "官祿宮": "今年重心在工作或學業，事業上的變動和表現是主軸。",
    "田宅宮": "今年心思放在家裡：房子、家人、存款。",
    "福德宮": "今年比較在意心情和生活品質，想多留點時間給自己。",
    "父母宮": "今年跟長輩、主管、文書手續打交道的事多。",
}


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
    focus = {"palace": fp.name, "area": area[fp.name],
             "text": (FOCUS_IN_CO if company else FOCUS_IN)[fp.name]}
    basis.append(f"{year}流年{gz}，流年命宮在本命{fp.name}")
    smooth, watch = [], []
    variant = school.ziwei.sihua_variant
    for s, h in zip(Z.sihua_for(stem, variant), Z.HUA_NAMES):
        if s not in star_b or h not in ("化祿", "化忌"):
            continue
        p = at[star_b[s]]
        t = None if company else ST.TRAITS.get(s)          # 星曜特性是個人的說法；公司盤只說哪一塊
        why = f"{year}流年{s}{h}入本命{p.name}"
        if h == "化祿":
            trait = t[1] if t and t[1] else None
            text = (LU_IN_CO if company else LU_IN)[p.name]
            smooth.append({"palace": p.name, "area": area[p.name], "text": text, "trait": trait, "star": s, "hua": h, "basis": why})
        else:
            trait = t[2] if t and t[2] else None
            text = (JI_IN_CO if company else JI_IN)[p.name]
            watch.append({"palace": p.name, "area": area[p.name], "text": text, "trait": trait, "star": s, "hua": h, "basis": why})
        basis.append(f"流年{s}{h}入{p.name}")
    lu = Z._LUCUN[stem]
    for name, b, word in (("擎羊", (lu + 1) % 12, YANG_WATCH), ("陀羅", (lu - 1) % 12, TUO_WATCH)):
        p = at[b]
        watch.append({"palace": p.name, "area": area[p.name], "text": f"{area[p.name]}這塊{word}。", "trait": None, "star": name, "hua": None,
                      "basis": f"{year}流年{name}在本命{p.name}"})
        basis.append(f"流年{name}在{p.name}")
    return {"year": year, "year_gz": gz, "company": company, "personality": personality, "focus": focus,
            "smooth": smooth, "watch": watch, "basis": "；".join(basis)}
