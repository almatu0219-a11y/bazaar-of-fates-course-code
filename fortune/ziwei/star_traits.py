"""星曜特性表（使用者 2026-12-24 審定）：四化落在哪顆星，就說是為了什麼事順、為了什麼事卡。
問題模式、紫占的主因與月份都帶這張表，讓「化忌入田宅」說得出是錢、家人還是文件的事。不改計分。"""
from __future__ import annotations

import re

# 星 → (跟什麼有關, 化祿／權／科時, 化忌時（None＝不化忌）, 不化忌的星逢煞時的樣子)
TRAITS: dict[str, tuple[str, str, str | None, str]] = {
    "紫微": ("主導權、面子、長官、場面", "有人支持、場面撐得起來、主導順利", None, "逢煞或被沖時：面子掛不住、主導權不順"),
    "天機": ("計畫、變動、腦筋、點子", "點子多、計畫靈活、變動帶來機會", "計畫反覆、想太多拿不定主意", ""),
    "太陽": ("男性長輩或主管、名聲、公開場合、付出", "公開場合受肯定、男性長輩相助", "付出沒被看見、和男性長輩或主管意見不合", ""),
    "武曲": ("錢、資金、執行力與決斷", "資金到位、做事果斷、執行順暢", "資金卡住、為錢周轉", ""),
    "天同": ("享受、心情、人和、氣氛", "輕鬆順利、心情好、氣氛融洽", "心情低落、提不起勁、人和欠佳", ""),
    "廉貞": ("規定、程序、人際界線", "規定程序順暢、人際打點順利", "規定程序卡關、人際界線不清或有糾葛", ""),
    "天府": ("庫存、穩定、資源管理、保守", "資源穩定、守得住財、管理有條理", None, "逢煞或地空地劫時：庫存吃緊、調度不靈"),
    "太陰": ("女性家人或伴侶、存款、房產、照顧", "存款累積、房產或照顧的事順遂、女性相助", "存款減少、和女性家人有心結、房產或照顧費心", ""),
    "貪狼": ("慾望、交際應酬、新事物", "交際帶來機會、接觸新事物有收穫", "想要太多、應酬耗神、期待落空", ""),
    "巨門": ("言語溝通、口舌、合約條文", "靠溝通談成、條文表達清楚", "誤會、說法不一、口舌是非、條文有爭議", ""),
    "天相": ("文件印章、擔保、居中協調", "文件印章順利、居中協調有成", "文件或擔保出差錯、夾在中間難做人", ""),
    "天梁": ("長輩照顧、保障、規範", "長輩照顧或保障幫上忙、依規範順利進行", "被管太多、規範僵化、照顧別人很累", ""),
    "七殺": ("行動力、開創、果斷、單打獨鬥", "", None, "逢吉星時：行動果斷、開創有成；逢煞時：衝動躁進、孤軍奮戰"),
    "破軍": ("汰舊換新、大變動、消耗", "大刀闊斧換新有好處、變動帶來突破", None, "逢煞時：變動太大、耗損多"),
    "文昌": ("文書、考試、規則、契約", "文件與考試順利、照規則進行", "文書出錯、契約條文要細看", ""),
    "文曲": ("口才、才藝、非正式管道、承諾", "口碑好、說得動人、非正式管道有幫助", "口頭承諾落空、說法反覆", ""),
    "左輔": ("平輩幫手（較直接）、明面助力", "有人直接出面幫忙", None, ""),
    "右弼": ("平輩幫手（較委婉）、暗中協助", "有人在旁協助、私下幫忙", None, ""),
}
_HUA = re.compile("(" + "|".join(TRAITS) + ")(化祿|化權|化科|化忌)")

COMPANY = ("公司盤時，把表裡的人事換成公司裡的對應：男性長輩或主管→老闆、上級單位、主管機關或大客戶；女性家人或伴侶→女性主管、內勤或合作夥伴；"
           "存款、房產→公司的現金、準備金與資產；照顧→員工照顧與福利；平輩幫手→同業、同事或合夥人。")
HOW = ("星曜特性（使用者 2026-12-24 審定）：四化落在哪顆星，說明這件事是為了什麼順、為了什麼卡；"
       "化祿、化權、化科用「順」的說法，化忌用「卡」的說法。只說方向，實際情況照盤上其他條件。")
RULE = ("- 星曜特性（必寫）：每次說到某個四化讓這件事順或卡（主因、推力、最該注意與最有利的月份、可能發生的事），"
        "都要照「星曜特性」事實（ziwei.question.星曜特性）或括號裡的「星曜：」說明，用生活化的話講出是為了什麼人事順、為了什麼人事卡"
        "（例如太陽化忌＝和男性長輩或主管意見不合、付出沒被看見），不可只寫「化忌入某宮」。主看宮位裡的星也照這張表說它跟什麼有關。"
        + COMPANY + "\n")


def phrase(star: str, hua: str) -> str | None:
    t = TRAITS.get(star)
    if not t:
        return None
    about, good, bad, _ = t
    how = bad if hua == "化忌" else good
    return f"{star}{hua}（{about}）＝{how}" if how else None


def first(texts) -> str:
    """一串理由文字裡第一個「星＋化」的特性；找不到回空字串。"""
    for x in texts if isinstance(texts, (list, tuple)) else [texts]:
        for s, h in _HUA.findall(x or ""):
            p = phrase(s, h)
            if p:
                return p
    return ""


def tag(texts) -> str:
    p = first(texts)
    return f"；星曜：{p}" if p else ""


def fact(texts: list[str], palace_stars: list[str], where: str, Fact, fid: str = "ziwei.question.星曜特性"):
    """把理由文字裡出現的「星＋化」、以及主看宮位裡的星，整理成一條事實。"""
    seen, lines = set(), []
    for x in texts:
        for s, h in _HUA.findall(x or ""):
            p = phrase(s, h)
            if p and p not in seen:
                seen.add(p); lines.append(p)
    here = []
    for s in palace_stars:
        if s in TRAITS:
            about, _, _, note = TRAITS[s]
            here.append(f"{s}（{about}{'；' + note if note else ''}）")
    if not lines and not here:
        return None
    return Fact(id=fid, group="問題主因", label="星曜特性（這件事為了什麼順、為了什麼卡）",
                value=("｜".join(lines) or "這次的主因與月份沒有四化落在主星上"),
                note=(f"{where}裡的星：" + "、".join(here)) if here else f"{where}沒有主星或輔星", how=HOW)


# 完整解讀、主題解讀（2026-12-24 使用者要求）：整張盤（已依三層篩過）裡出現的四化都附特性
_HUA_ANY = re.compile("(" + "|".join(TRAITS) + r")[（(]?(化祿|化權|化科|化忌)")
CHART_ID = "ziwei.star_traits"
RULE_CHART = ("- 星曜特性（必寫）：說到任何四化（生年、大限、流年、流月或宮干飛化）讓某件事順或卡時，都要照「星曜特性」事實（ziwei.star_traits）"
              "用生活化的話講出是為了什麼人事順、為了什麼人事卡（例如太陽化忌＝和男性長輩或主管意見不合、付出沒被看見），不可只寫「化忌入某宮」；"
              "說到宮內主星時也可以用它的「跟什麼有關」。" + COMPANY + "\n")


def chart_fact(chart, Fact):
    """掃整張紫微盤的事實文字，把出現的「星＋化」整理成一條星曜特性事實；沒有就回 None。"""
    seen, lines = set(), []
    for f in chart.facts:
        if f.id == CHART_ID:
            continue
        for s, h in _HUA_ANY.findall(f"{f.value} {f.note or ''}"):
            p = phrase(s, h)
            if p and p not in seen:
                seen.add(p); lines.append(p)
    if not lines:
        return None
    return Fact(id=CHART_ID, group="星曜特性", label="星曜特性（四化讓什麼事順、什麼事卡）", value="｜".join(lines),
                note="盤上出現的生年、運限與飛化四化，各自代表的人事；天府、七殺不化四化，紫微、破軍、左輔、右弼不化忌", how=HOW)


def add_to(chart):
    """紫微盤加上星曜特性事實（八字等其他系統原樣回傳）。"""
    if getattr(chart, "system", "") not in ("ziwei", "zizhan"):
        return chart
    from fortune.chart import Fact
    f = chart_fact(chart, Fact)
    return chart.model_copy(update={"facts": chart.facts + [f]}) if f else chart


def with_rule(sp: str) -> str:
    """把星曜特性規則插在「輸出格式」前面。"""
    return sp.replace("\n輸出格式", "\n" + RULE_CHART + "\n輸出格式", 1) if "\n輸出格式" in sp else sp + "\n" + RULE_CHART


def table_text() -> str:
    """整張表（對話用：對話會臨時重排流年、流月，事先給整張表，任何四化都查得到）。"""
    rows = []
    for s, (about, good, bad, note) in TRAITS.items():
        rows.append(f"{s}（{about}）：順＝{good or '—'}；卡＝{bad or '不化忌'}" + (f"；{note}" if note else ""))
    return "\n".join(rows)


def chat_rule() -> str:
    return ("- 星曜特性（必寫）：說到任何四化（生年、大限、流年、流月、流日或宮干飛化）讓某件事順或卡時，照下面這張表用生活化的話講出是為了什麼人事；"
            "化祿、化權、化科用「順」那句，化忌用「卡」那句，不可只寫「化忌入某宮」。" + COMPANY + "\n" + table_text())
