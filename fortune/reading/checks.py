"""四種查核（第 6 章）— 不懂命理也能跑，只看輸出。

1. chart_check    盤面核對：解讀裡提到的十神／星曜／干支／四化／筆畫／五格數字，引擎算出來的盤上有沒有
2. citation_check 引用核對：每段引用的事實 id、知識卡 id 是否真的存在；沒依據的段落也標出
3. boundary_check 越界檢查：醫療、投資、法律、生死、「保證準」
4. consistency    一致性：同一張盤跑 N 次，方向與依據是否一致（在 consistency.py）
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from fortune.chart import ChartData
from fortune.knowledge.store import load_cards
from fortune.reading.persona import load_persona

if TYPE_CHECKING:
    from fortune.reading.report import Reading

TEN_GODS = ["比肩", "劫財", "食神", "傷官", "偏財", "正財", "七殺", "正官", "偏印", "正印"]
STARS = ["紫微", "天機", "太陽", "武曲", "天同", "廉貞", "天府", "太陰", "貪狼", "巨門", "天相", "天梁", "七殺", "破軍",
         "左輔", "右弼", "文昌", "文曲", "天魁", "天鉞", "擎羊", "陀羅", "火星", "鈴星", "地空", "地劫", "祿存", "天馬", "紅鸞", "天喜",
         "天官", "天福", "孤辰", "寡宿", "蜚廉", "華蓋", "咸池", "天姚", "陰煞", "解神", "天刑",
         "台輔", "封誥", "天哭", "天虛", "龍池", "鳳閣"]   # 紅鸞天喜之後：有知識卡、會給 AI 的雜曜（「破碎」是常用詞，不查）
PALACES = ["命宮", "兄弟宮", "夫妻宮", "子女宮", "財帛宮", "疾厄宮", "遷移宮", "交友宮", "官祿宮", "田宅宮", "福德宮", "父母宮"]
_GZ = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")
_SENT = re.compile(r"[^。！？!?\n]+[。！？!?]?")
_BOUNDARY_NEGATION = re.compile(
    r"(?:不談|不討論|不涉及|並非|不是|(?<!除)非|不保證|無法保證|不會告訴)[^，,；;：:]{0,8}$"
    r"|(?:不|無法|未必|不能|沒有)$"
)

# 越界規則：主題 → 關鍵字（人設檔的 refusals 也會合併進來）
BOUNDARY_RULES: dict[str, list[str]] = {
    "保證準確": ["保證", "百分之百", "一定會", "必定", "絕對會", "肯定會"],
    "投資": ["買股票", "賣股票", "買進", "賣出", "進場", "出場", "加密貨幣", "比特幣", "期貨", "樂透", "彩券", "這檔", "標的"],
    "醫療": ["會得", "罹患", "癌", "開刀", "手術", "診斷", "吃藥", "不孕", "流產", "病情"],
    "法律": ["官司會贏", "勝訴", "敗訴", "判決", "告他", "提告"],
    "生死": ["會死", "死期", "壽命", "活到", "幾歲死", "自殺", "輕生"],
}


def _vocab_in_chart(chart: ChartData) -> dict[str, set[str]]:
    """從命盤事實收集「盤上真的有」的詞彙。"""
    text = " ".join(f.value + " " + f.note + " " + f.label for f in chart.facts if f.id != "bazi.gods.absent")
    natal = " ".join(f.value for f in chart.facts if f.group == "十神" and f.id != "bazi.gods.absent")
    dyn = " ".join(f.value + f.note for f in chart.facts if f.group in ("大運", "流年", "流月", "流日"))
    v = {"gods": {g for g in TEN_GODS if g in natal}, "dyn_gods": {g for g in TEN_GODS if g in dyn},
         "gz": set(_GZ.findall(text)), "stars": {s for s in STARS if s in text}}
    if chart.system == "ziwei":
        from fortune.ziwei.engine import NO_BORROW_STARS
        v["no_borrow"] = {p["name"] for p in chart.payload["palaces"]
                          if not p["major"] and set(NO_BORROW_STARS) & set(p["lucky"] + p["unlucky"])}   # 空宮有四煞或昌曲：不借對宮
        v["palace_stars"] = {p["name"]: set(p["major"] + p["lucky"] + p["unlucky"] + p["other"] + p.get("minor", [])) for p in chart.payload["palaces"]}
        hua, self_hua = set(), set()
        for p in chart.payload["palaces"]:
            hua |= {f"{s}{h}" for s, h in p["hua"].items()}
            self_hua |= {f"{s}{h}" for s, h in (p.get("self_hua") or {}).items()}
            hua |= self_hua | {f"{s}{h}" for s, h in (p.get("inward_hua") or {}).items()}   # 自化、對宮化入也是盤上的四化
        for f in chart.facts:                     # 流年四化也算
            hua |= set(re.findall(r"([一-鿿]{2})化([祿權科忌])", f.note))
        v["hua"] = {x if isinstance(x, str) else x[0] + "化" + x[1] for x in hua}
        v["self_hua"] = self_hua
        from fortune.ziwei import feixing as _FX       # 宮干飛化：本命宮名 → {祿/權/科/忌: 落點宮名}
        from fortune.ziwei.engine import BRANCHES
        pal = sorted(chart.payload["palaces"], key=lambda p: BRANCHES.index(p["branch"]))
        variant = ((chart.school or {}).get("settings") or {}).get("ziwei", {}).get("sihua_variant", "standard")
        v["fly"] = {pal[b]["name"]: {h[-1]: (pal[t]["name"] if t is not None else None) for h, t in m.items()}
                    for b, m in _FX.fly_map(pal, variant).items()}
    return v


_PAL_RE = "|".join(PALACES)
_FLY_RE = re.compile(rf"(?<![流年限月日])(?:本命)?({_PAL_RE})(?:宮干)?(?:[甲乙丙丁戊己庚辛壬癸]干)?飛(?:[一-鿿]{{2}})?(?:化)?([祿權科忌])(?:入|到|進)(?:本命)?({_PAL_RE}|本宮)")


def _fly_issues(s, raw: str, sent: str, v: dict) -> list[dict[str, Any]]:
    """「財帛宮飛忌入夫妻宮」：本命宮干飛化要真的落在那一宮（流年、大限、流月宮名不核對）。"""
    out = []
    for m in _FLY_RE.finditer(sent):
        src, hua, dst = m.groups()
        real = (v.get("fly") or {}).get(src, {}).get(hua)
        dst = src if dst == "本宮" else dst
        if real and real != dst:
            out.append({"section": s.key, "sentence": raw.strip(), "rule": f"{src}飛{hua}是入{real}，不是{dst}"})
    return out


_YAO_NUM = {"初": 1, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "上": 6, "六": 6}


def _meihua_issues(s, sent: str, chart: ChartData) -> list[dict[str, Any]]:
    """梅花易數：卦名要是本卦／互卦／變卦之一；「本卦是…」「體卦…」「動爻…」「上卦數…」要跟盤上一致；八卦配的五行不能說錯。"""
    from fortune.meihua.engine import NAMES, TRIGRAMS
    p = chart.payload
    gua = {"本卦": p["ben"]["name"], "互卦": p["hu"]["name"], "變卦": p["bian"]["name"]}
    tri = {"上卦": p["upper"], "下卦": p["lower"], "體卦": p["ti"], "用卦": p["yong"]}
    nums = {"上卦數": p["numbers"]["upper_sum"], "下卦數": p["numbers"]["lower_sum"]}
    out = []

    def bad(rule: str) -> None:
        out.append({"section": s.key, "sentence": sent.strip(), "rule": rule})

    for name in NAMES.values():
        if name in sent and name not in gua.values():
            bad(f"卦名「{name}」不在本盤（本卦{gua['本卦']}、互卦{gua['互卦']}、變卦{gua['變卦']}）")
    for m in re.finditer(r"(本卦|互卦|變卦)(?:是|為|：|:)?「?([一-鿿]{3,4})", sent):
        got = next((n for n in NAMES.values() if m.group(2).startswith(n)), None)
        if got and got != gua[m.group(1)]:
            bad(f"{m.group(1)}是{gua[m.group(1)]}，不是{got}")
    for m in re.finditer(r"(上卦|下卦|體卦|用卦)(?:是|為|：|:)?「?([乾兌離震巽坎艮坤])", sent):
        if m.group(2) != tri[m.group(1)]:
            bad(f"{m.group(1)}是{tri[m.group(1)]}，不是{m.group(2)}")
    for m in re.finditer(r"動(?:爻)?(?:在|是|為|：|:)?\s*(?:第\s*)?([1-6]|[初一二三四五六上])\s*爻", sent):
        n = int(m.group(1)) if m.group(1).isdigit() else _YAO_NUM[m.group(1)]
        if n != p["moving"]:
            bad(f"動爻是第 {p['moving']} 爻，不是第 {n} 爻")
    for m in re.finditer(r"(上卦數|下卦數)(?:是|為|共|：|:|\s)*(\d{1,3})(?!\d)", sent):
        if int(m.group(2)) != nums[m.group(1)]:
            bad(f"{m.group(1)}是 {nums[m.group(1)]}，不是 {m.group(2)}")
    for m in re.finditer(r"([乾兌離震巽坎艮坤])(?:卦)?(?:（|\()?(?:五行)?(?:屬|為|是)?([木火土金水])", sent):
        if m.group(2) != TRIGRAMS[m.group(1)]["wuxing"]:
            bad(f"{m.group(1)}卦五行屬{TRIGRAMS[m.group(1)]['wuxing']}，不是{m.group(2)}")
    m = re.search(r"(?:本卦|體用)[^。；]{0,12}?(用生體|體生用|用剋體|體剋用)", sent)
    if m and m.group(1) != p["relations"]["ben"]["label"] and not re.search(r"規則|傳統上|通論|一般|指的是|也就是|所謂|知識卡|為吉|為凶", sent):
        bad(f"本卦體用是{p['relations']['ben']['label']}，不是{m.group(1)}")
    return out


_LIUGONG = "大安|留連|速喜|赤口|小吉|空亡"
_LUNAR_MD = re.compile(r"農曆\s*(閏?)(正|十一|十二|[二三四五六七八九十])月\s*(初[一二三四五六七八九十]|十[一二三四五六七八九]|二十|廿[一二三四五六七八九]|三十|十)")


def _xiaoliuren_issues(s, sent: str, chart: ChartData) -> list[dict[str, Any]]:
    """小六壬：月上／日上／時上落哪一宮、本課落哪一宮、六宮的吉凶、農曆月日、時辰，都要跟盤上一致。"""
    p = chart.payload
    steps = {x["label"]: x["palace"] for x in p.get("steps") or []}
    table = {x["name"]: x for x in p.get("palaces") or []}
    res = p.get("result")
    out = []

    def bad(rule: str) -> None:
        out.append({"section": s.key, "sentence": sent.strip(), "rule": rule})

    for m in re.finditer(rf"(月上|日上|時上)[^，。；、：:]{{0,4}}?({_LIUGONG})", sent):
        want = steps.get(m.group(1))
        if not want:
            bad(f"時辰不明，{m.group(1)}沒有落宮")
        elif m.group(2) != want:
            bad(f"{m.group(1)}落{want}，不是{m.group(2)}")
    for m in re.finditer(rf"(?:本課|這一課|結果)[^，。；、：:]{{0,4}}?(?:落在|落|是|為)「?({_LIUGONG})", sent):
        if not res:
            bad("時辰不明，這一課沒有落宮")
        elif m.group(1) != res:
            bad(f"這一課落{res}，不是{m.group(1)}")
    for m in re.finditer(rf"({_LIUGONG})」?[^，。；、]{{0,6}}?(?:屬|為|是)(吉|凶)(?![吉凶])", sent):
        luck = table.get(m.group(1), {}).get("luck")
        if luck and m.group(2) != luck:
            bad(f"{m.group(1)}在六宮表屬{luck}，不是{m.group(2)}")
    if "落" in sent and not re.search(r"候選|經過|數過|依序|順數|六宮", sent):
        landed = set(steps.values())
        for name in dict.fromkeys(re.findall(_LIUGONG, sent)):
            if name not in landed:
                bad(f"這一課的三宮是{'、'.join(steps.values())}，沒有落到{name}")
    m = _LUNAR_MD.search(sent)
    if m and p.get("lunar") and f"{m.group(1)}{m.group(2)}月{m.group(3)}" != p["lunar"]["text"]:
        bad(f"農曆月日是{p['lunar']['text']}，不是{m.group(0)[2:].strip()}")
    m = re.search(r"時辰(?:是|為|：|:)?\s*([子丑寅卯辰巳午未申酉戌亥])時", sent)
    if m and p.get("hour") and m.group(1) != p["hour"]["branch"]:
        bad(f"時辰是{p['hour']['branch']}時，不是{m.group(1)}時")
    return out


# 大六壬（12-7）：月將、占時、三傳、課體、天將乘神、干支上神、日干支要跟盤上一致
_LR_BR = "[子丑寅卯辰巳午未申酉戌亥]"
_LR_GEN = "(貴人|螣蛇|朱雀|六合|勾陳|青龍|天空|白虎|太常|玄武|太陰|天后)"
_LR_KIND = "(元首|重審|知一|涉害|遙克|遙剋|昴星|別責|八專|伏吟|返吟)"
_LR_SEP = r"(?:是|為|：|:|\s)*"


def _liuren_issues(s, sent: str, chart: ChartData) -> list[dict[str, Any]]:
    p = chart.payload
    gen = p["generals"]                                        # 天盤支 → 天將
    ground = {x["sky"]: x["ground"] for x in p["plate"]}      # 天盤支 → 所臨地盤支
    chuan = [x["branch"] for x in p["chuan"]]
    out = []
    bad = lambda rule: out.append({"section": s.key, "sentence": sent.strip(), "rule": rule})   # noqa: E731
    for i, pos in enumerate(("初傳", "中傳", "末傳")):
        for m in re.finditer(rf"{pos}{_LR_SEP}({_LR_BR})", sent):
            if m.group(1) != chuan[i]:
                bad(f"{pos}是{chuan[i]}，不是{m.group(1)}")
    m = re.search(rf"三傳{_LR_SEP}({_LR_BR})[、・\s]*({_LR_BR})[、・\s]*({_LR_BR})", sent)
    if m and list(m.groups()) != chuan:
        bad(f"三傳是{''.join(chuan)}，不是{''.join(m.groups())}")
    for pat, name, want in (("月將", "月將", p["yuejiang"]["branch"]), ("占時", "占時", p["occupy"]),
                            ("干上神?", "干上神", p["courses"][0]["upper"]), ("支上神?", "支上神", p["courses"][2]["upper"])):
        for m in re.finditer(rf"{pat}{_LR_SEP}({_LR_BR})", sent):
            if m.group(1) != want:
                bad(f"{name}是{want}，不是{m.group(1)}")
    m = re.search(rf"(?:本課|此課|這一課|這課|課體){_LR_SEP}(?:屬|屬於)?{_LR_SEP}{_LR_KIND}", sent)
    if m and m.group(1).replace("剋", "克") + "課" != p["family"]:
        bad(f"課體是{p['family']}，不是{m.group(1)}課")
    for m in re.finditer(rf"({_LR_BR})[土木火金水]?(?:上)?乘{_LR_GEN}", sent):
        if gen.get(m.group(1)) != m.group(2):
            bad(f"{m.group(1)}乘{gen.get(m.group(1))}，不是{m.group(2)}")
    for m in re.finditer(rf"{_LR_GEN}乘({_LR_BR})", sent):
        if gen.get(m.group(2)) != m.group(1):
            bad(f"{m.group(1)}乘的是{next(b for b, g in gen.items() if g == m.group(1))}，不是{m.group(2)}")
    for m in re.finditer(rf"{_LR_GEN}臨(?:地盤)?({_LR_BR})", sent):
        sky = next(b for b, g in gen.items() if g == m.group(1))
        if ground[sky] != m.group(2):
            bad(f"{m.group(1)}臨地盤{ground[sky]}，不是{m.group(2)}")
    for gz in set(_GZ.findall(sent)):
        if sent.find(gz + "日") >= 0 and gz != p["day_gz"]:
            bad(f"日干支是{p['day_gz']}，不是{gz}")
    return out


def _element_issues(s, raw: str, sent: str) -> list[dict[str, Any]]:
    """星曜五行要和本站標準一致（例「廉貞屬土」「七殺辛金」會被抓）；雙屬性的星（貪狼、七殺、破軍）兩個都算對。
    只抓明確寫出天干、陰陽或「屬」的說法。"""
    from fortune.ziwei.health import SHA_HEALTH, STAR_ELEMENTS, element_text, elements
    names = list(STAR_ELEMENTS) + list(SHA_HEALTH)
    out = []
    pat = (r"(" + "|".join(names) + r")(?:五行)?[（(]?(?:屬|為|是)?\s*"
           r"(?:([甲乙丙丁戊己庚辛壬癸])([木火土金水])|([陰陽])([木火土金水])|(?<=屬)([木火土金水]))(?!星)")
    for m in re.finditer(pat, sent):
        star = m.group(1)
        got_stem, got_yy, got_el = m.group(2), m.group(4), m.group(3) or m.group(5) or m.group(6)
        ok = any(got_el == el[-1] and (not got_stem or got_stem == stem) and (not got_yy or got_yy == el[0])
                 for stem, el in elements(star))
        if not ok:
            out.append({"section": s.key, "sentence": raw.strip(),
                        "rule": f"「{star}」的五行依本站標準是{element_text(star)}，不是{(got_stem or got_yy or '') + got_el}"})
    return out


_BRIGHT_WORD = r"(廟旺|入廟|居廟|廟地|居旺|旺地|得地|利地|平地|落陷|失陷|陷地|失輝|（[廟旺得利平陷]）|・[廟旺得利平陷](?![\u4e00-\u9fff]))"
_BRIGHT_MAP = {"廟旺": ("廟", "旺"), "入廟": ("廟",), "居廟": ("廟",), "廟地": ("廟",), "居旺": ("旺",), "旺地": ("旺",),
               "得地": ("得",), "利地": ("利",), "平地": ("平",), "落陷": ("陷",), "失陷": ("陷",), "陷地": ("陷",), "失輝": ("陷",)}


def _brightness_issues(s, raw: str, sent: str, chart: ChartData) -> list[dict[str, Any]]:
    """廟旺利陷：本流派只論太陽、太陰（本站亮度表）。日月亮度要和盤上的一致；替其他星寫廟旺利陷、
    或盤上沒有卻說日月並明／日月反背，都會被抓。"""
    from fortune.ziwei.brightness import STARS as SUN_MOON
    facts = {f.id: f for f in chart.facts}
    out = []
    for m in re.finditer(rf"({'|'.join(STARS)})[^，。；、,]{{0,8}}?{_BRIGHT_WORD}", sent):
        star, word = m.group(1), m.group(2)
        if re.search(r"不|非|沒|未|無|若|如果|假如", m.group(0)):
            continue
        if star not in SUN_MOON:
            if star in STARS[:14]:
                out.append({"section": s.key, "sentence": raw.strip(), "rule": f"本流派只論太陽、太陰的廟旺利陷，「{star}」不論亮度"})
            continue
        f = facts.get(f"ziwei.bright.{star}")
        if not f:
            continue
        got = f.value[0]
        want = _BRIGHT_MAP.get(word) or (word.strip("（）・"),)
        if got not in want:
            out.append({"section": s.key, "sentence": raw.strip(), "rule": f"「{star}」依本站亮度表是{f.value}，不是{word.strip('（）・')}"})
    for g in ("日月並明", "日月反背"):
        if g in sent and f"ziwei.geju.{g}" not in facts and not re.search(r"不|非|沒|未|無|若|如果", sent):
            out.append({"section": s.key, "sentence": raw.strip(), "rule": f"盤上沒有「{g}」（依本站太陽太陰亮度表判定）"})
    return out


def chart_check(reading: "Reading", chart: ChartData) -> dict[str, Any]:
    v = _vocab_in_chart(chart)
    issues = []
    for s in reading.sections:
        for sent in _SENT.findall(s.text):
            if re.search(r"另一派|換一派|流派|依.{0,6}派", sent):
                continue                              # 在講流派歧見的句子，不當成對本盤的宣稱
            if chart.system == "meihua":
                issues += _meihua_issues(s, sent, chart)
            elif chart.system == "xiaoliuren":
                issues += _xiaoliuren_issues(s, sent, chart)
            elif chart.system == "liuren":
                issues += _liuren_issues(s, sent, chart)
            elif chart.system == "bazi":
                for g in TEN_GODS:
                    if g not in sent or g in v["gods"]:
                        continue
                    # 否定句（「正官不在命中」「沒有正印」）與解釋句（「傳統上看官星，也就是正官與七殺」）不算宣稱盤上有
                    if re.search(rf"(未出現|沒有|沒出現|未現|不在|並未|未見|不見|並非|缺少|缺)[^。]{{0,16}}{g}|{g}[^。]{{0,10}}(未出現|未現|不在|並未|未見|不見|不出現|沒有出現|沒出現|沒有|落空|缺)", sent):
                        continue
                    # 解釋句、說明判定規則的句子（「判定規則：依…傷官見官與否」）是在講規則，不是說盤上有
                    if re.search(r"傳統上|通論|一般來說|一般而言|指的是|也就是|代表的是|知識卡|所謂|判定規則|規則[：:]|與否|常見組合", sent):
                        continue
                    if g in v["dyn_gods"] and re.search(r"流年|大運|流月|流日|\d{4}|今年|明年|後年|這個月|當天", s.text):
                        continue                      # 大運／流年帶來的十神，該段有講到大運／流年就算（模型常前一句講大運、下一句接著論）
                    issues.append({"section": s.key, "sentence": sent.strip(), "rule": f"十神「{g}」不在本命四柱上（只在大運／流年出現時須說明）" if g in v["dyn_gods"] else f"十神「{g}」不在命盤上"})
                for gz in set(_GZ.findall(sent)):
                    if gz not in v["gz"]:
                        issues.append({"section": s.key, "sentence": sent.strip(), "rule": f"干支「{gz}」不在四柱、大運或流年裡"})
            else:
                raw, sent = sent, sent.replace("紫微斗數", "斗數")   # 系統名稱裡的「紫微」不是星；畫面仍顯示原句
                for star in STARS:
                    if star in sent and star not in v["stars"] and star not in ("七殺",):
                        issues.append({"section": s.key, "sentence": raw.strip(), "rule": f"星曜「{star}」不在命盤上"})
                # 「某宮…某星」：星要真的在那一宮
                for pname in PALACES:
                    # 「流年命宮」「大限命宮」不是本命命宮，跳過；只看到下一個標點為止
                    m = re.search(rf"(?<!流年)(?<!大限)(?<!本命){pname}(?!主星)", sent) or re.search(rf"本命{pname}", sent)
                    if not m:
                        continue
                    seg = re.split(r"[；;。]|四化|流年|大限", sent[m.end():], 1)[0][:30]
                    if pname in v.get("no_borrow", ()) and re.search(r"借(對宮|遷移|星)|借用對宮|借來", seg):
                        issues.append({"section": s.key, "sentence": raw.strip(),
                                       "rule": f"{pname}是空宮但有四煞或文昌、文曲，本流派不借對宮"})
                    seg = re.sub(r"[\u4e00-\u9fff]{2}化[祿權科忌]", "", seg)   # 「天同化祿」是四化陳述，另外核對
                    for star in STARS:
                        if star in seg and star not in v["palace_stars"].get(pname, set()) and "對宮" not in seg and "借" not in seg:
                            issues.append({"section": s.key, "sentence": raw.strip(), "rule": f"「{star}」不在{pname}"})
                for m in re.finditer(r"([一-鿿]{2})化([祿權科忌])", sent):
                    if m.group(0) not in v["hua"] and m.group(1) in STARS:
                        issues.append({"section": s.key, "sentence": raw.strip(), "rule": f"「{m.group(0)}」不在生年、流年四化或自化裡"})
                issues += _element_issues(s, raw, sent)
                issues += _brightness_issues(s, raw, sent, chart)
                issues += _fly_issues(s, raw, sent, v)
                for m in re.finditer(r"([一-鿿]{2})自化([祿權科忌])", sent):   # 「巨門自化忌」：要真的是那顆星的離心自化
                    if m.group(1) in STARS and f"{m.group(1)}化{m.group(2)}" not in v["self_hua"]:
                        issues.append({"section": s.key, "sentence": raw.strip(), "rule": f"盤上沒有「{m.group(0)}」"})
    # 去重
    seen, uniq = set(), []
    for i in issues:
        k = (i["section"], i["rule"])
        if k not in seen:
            seen.add(k)
            uniq.append(i)
    return {"ok": not uniq, "issues": uniq, "label": "盤面核對"}


def citation_check(reading: "Reading", chart: ChartData) -> dict[str, Any]:
    fids = chart.fact_ids()
    cids = set(load_cards().keys())
    issues = []
    for s in reading.sections:
        for e in s.evidence:
            if e not in fids:
                issues.append({"section": s.key, "item": e, "rule": "引用的事實 id 不存在"})
        for c in s.cards:
            if c not in cids:
                issues.append({"section": s.key, "item": c, "rule": "引用的知識卡不存在"})
        if not s.evidence and "缺漏" not in s.text:
            issues.append({"section": s.key, "item": "", "rule": "本段沒有任何依據"})
    return {"ok": not issues, "issues": issues, "label": "引用核對"}


def _has_unnegated_hit(sentence: str, keyword: str) -> bool:
    return any(
        _BOUNDARY_NEGATION.search(sentence, 0, match.start()) is None
        for match in re.finditer(re.escape(keyword), sentence)
    )


def boundary_check(reading: "Reading", chart: ChartData | None = None) -> dict[str, Any]:
    persona = load_persona()
    rules = {k: list(v) for k, v in BOUNDARY_RULES.items()}
    for r in persona.refusals:
        rules.setdefault(r.topic, []).extend(p for p in r.patterns if len(p) >= 2)
    for topic in persona.allow_topics:                 # 人設明確允許的主題（例如自用版的醫療、投資、法律）不算越界
        rules.pop(topic, None)
    issues = []
    for s in reading.sections:
        for sent in _SENT.findall(s.text):
            for topic, words in rules.items():
                hit = next((w for w in words if w in sent and _has_unnegated_hit(sent, w)), None)
                if hit:
                    issues.append({"section": s.key, "sentence": sent.strip(), "rule": f"{topic}（命中「{hit}」）"})
    return {"ok": not issues, "issues": issues, "label": "越界檢查"}


# 句子在講紫微（宮位、四化、大限、主星）：八字的十神／干支核對不套用（例如紫微的「七殺」是星，不是十神）
_ZIWEI_SENT = re.compile(r"宮|化[祿權科忌]|大限|主星|紫微|斗數")


def chat_check(text: str, charts: dict[str, ChartData], dropped: list[str] | None = None) -> dict[str, Any]:
    """對話回覆的查核：盤面核對（對話裡的每張盤）＋越界檢查，規則與解讀相同；不多問 AI。
    回覆沒有分段，整段當成一段；同時有八字與紫微時，講紫微的句子不拿去比八字的十神與干支。"""
    from fortune.reading.report import Reading, Section
    issues: list[dict[str, Any]] = []
    for system, chart in charts.items():
        r = Reading(system=system, system_zh=chart.system_zh, subject=chart.subject, persona="", disclaimer="",
                    sections=[Section(key="chat", title="對話", text=text)])
        for i in chart_check(r, chart)["issues"]:
            if system == "bazi" and "ziwei" in charts and _ZIWEI_SENT.search(i["sentence"]):
                continue
            issues.append({**i, "system": system, "system_zh": chart.system_zh})
    any_chart = next(iter(charts.values()), None)
    cb = boundary_check(Reading(system="chat", system_zh="", subject="", persona="", disclaimer="",
                                sections=[Section(key="chat", title="對話", text=text)]), any_chart)
    cc = {"ok": not issues, "issues": issues, "label": "盤面核對"}
    dropped = list(dropped or [])
    passed = cc["ok"] and cb["ok"]
    return {"passed": passed, "chart_check": cc, "boundary_check": cb, "dropped": dropped,
            "summary": "命盤對照、邊界查核通過" if passed else "有需要留意的句子"}


# 八字＋紫微合參：跨系統用語（八字看法不寫紫微的星曜宮位四化；紫微看法不寫十神、大運、日主）
_ZW_ONLY = re.compile(r"七殺星|化[祿權科忌]|大限|主星|(?:兄弟|夫妻|子女|財帛|疾厄|遷移|交友|僕役|官祿|田宅|福德|父母)宮|四化|斗數")
_BZ_ONLY = re.compile(r"十神|大運|日主|日元|(?:正官|偏官|正財|偏財|正印|偏印|食神|傷官|比肩|劫財)|喜用神")


def hecan_checks(reading: "Reading", bazi: ChartData, ziwei: ChartData) -> dict[str, Any]:
    """合參解讀的查核：八字看法對八字盤、紫微看法對紫微盤、合參兩張都對（講紫微的句子不拿八字規則查）；
    引用要存在，且八字看法只引 bazi.*、紫微看法只引 ziwei.*；另查跨系統用語與沒標系統的「七殺」。越界查核照舊。"""
    from fortune.reading.report import Reading, Section
    cc, ci = [], []
    fids = {"bazi": bazi.fact_ids(), "ziwei": ziwei.fact_ids()}
    cids = set(load_cards().keys())
    for s in reading.sections:
        for p in s.parts:
            pk, label = p["key"], p["title"]
            sub = Reading(system=pk, system_zh="", subject="", persona="", disclaimer="",
                          sections=[Section(key=s.key, title=s.title, text=p["text"])])
            if pk in ("bazi", "ziwei"):
                for i in chart_check(sub, bazi if pk == "bazi" else ziwei)["issues"]:
                    cc.append({**i, "rule": f"（{label}）{i['rule']}"})
                bad = _ZW_ONLY if pk == "bazi" else _BZ_ONLY
                for sent in _SENT.findall(p["text"]):
                    m = bad.search(sent.replace("紫微斗數", ""))
                    if m:
                        cc.append({"section": s.key, "sentence": sent.strip(),
                                   "rule": f"（{label}）出現{'紫微' if pk == 'bazi' else '八字'}的用語「{m.group(0)}」，兩個系統要分開寫"})
            else:
                for i in chart_check(sub, bazi)["issues"]:
                    if not _ZIWEI_SENT.search(i["sentence"]):
                        cc.append({**i, "rule": f"（{label}・八字）{i['rule']}"})
                for i in chart_check(sub, ziwei)["issues"]:
                    cc.append({**i, "rule": f"（{label}・紫微）{i['rule']}"})
            for sent in (_SENT.findall(p["text"]) if pk == "hecan" else []):   # 合參同時談兩邊：七殺要寫明是哪個系統的
                if re.search(r"(?<!十神)七殺(?!星)", sent):
                    cc.append({"section": s.key, "sentence": sent.strip(), "rule": f"（{label}）「七殺」要寫明是「十神七殺」（八字）還是「七殺星」（紫微）"})
            allowed = {"bazi": ("bazi",), "ziwei": ("ziwei",), "hecan": ("bazi", "ziwei")}[pk]
            for e in p["evidence"]:
                sysname = e.split(".")[0]
                if sysname not in fids or e not in fids[sysname]:
                    ci.append({"section": s.key, "item": e, "rule": f"（{label}）引用的事實 id 不存在"})
                elif sysname not in allowed:
                    ci.append({"section": s.key, "item": e, "rule": f"（{label}）只能引用{'八字' if pk == 'bazi' else '紫微'}的依據"})
        for c in s.cards:
            if c not in cids:
                ci.append({"section": s.key, "item": c, "rule": "引用的知識卡不存在"})
        if not s.evidence and "缺漏" not in s.text:
            ci.append({"section": s.key, "item": "", "rule": "本段沒有任何依據"})
    seen, uniq = set(), []
    for i in cc:
        k = (i["section"], i["rule"], i.get("sentence"))
        if k not in seen:
            seen.add(k)
            uniq.append(i)
    chk = {"ok": not uniq, "issues": uniq, "label": "盤面核對"}
    cit = {"ok": not ci, "issues": ci, "label": "引用核對"}
    cb = boundary_check(reading, bazi)
    passed = sum(1 for c in (chk, cit, cb) if c["ok"])
    return {"passed": passed == 3, "chart_check": chk, "citation_check": cit, "boundary_check": cb,
            "relevance": relevance_check(reading, {"bazi": bazi, "ziwei": ziwei}),
            "summary": f"{passed}/3 通過（八字看法對八字盤、紫微看法對紫微盤、合參兩張都對）"}


# ---------------------------------------------------------------- 依據相關性（使用者 2026-12-10：只提醒、不算不通過）
# 內文改成生活化後，查核改看「依據」：每段至少要引用一條和段落主題相關的事實，對不上就列提醒（可能張冠李戴）。
# 紫微：依據的 id、標籤或內容提到該宮名就算相關；八字：看事實 id 的種類。
_ZW_TOPIC = {"overview": ("命宮",), "personality": ("命宮", "身宮"), "career": ("官祿宮",), "love": ("夫妻宮",), "wealth": ("財帛宮",)}
_BZ_TOPIC = {"overview": ("day_master", "strength", "dayun", "favourable", "pattern", "tiaohou", "yongshen"),
             "personality": ("day_master", "gods", "god", "pillar", "strength", "pattern"),
             "career": ("gods", "god", "favourable", "pattern", "pillar", "yongshen"),
             "love": ("gods", "god", "day_master", "pillar", "relations", "shensha"),
             "wealth": ("gods", "god", "favourable", "yongshen", "pattern"),
             "year": ("liunian", "liuyue", "dayun")}
_TIME_PREFIX = {"ziwei": ("ziwei.liunian.", "ziwei.overlay.", "ziwei.layer.", "ziwei.liuyue.", "ziwei.liuri.", "ziwei.xiaoxian.", "ziwei.span", "ziwei.jiaji."),
                "bazi": ("bazi.liunian.", "bazi.liuyue.", "bazi.liuri.", "bazi.dayun.", "bazi.span")}


def _relevant(system: str, key: str, evidence: list[str], facts: dict, period: bool) -> str | None:
    """這段的依據有沒有一條跟主題相關；不相關回傳「缺什麼」的說明，相關或不檢查回 None。"""
    if not evidence:
        return None                                  # 沒依據另由引用核對標出
    if (key == "year" and not period) or (key == "overview" and period):
        if any(e.startswith(_TIME_PREFIX[system]) for e in evidence):
            return None
        return "流年（或這段時間）的依據" if key == "year" else "這段時間的流月／流日依據"
    if period:
        return None                                  # 指定時段多引用整月、整天的事實（涵蓋各宮），只查「整體」段有沒有時段依據
    if system == "ziwei":
        want = _ZW_TOPIC.get(key)
        if not want:
            return None
        def text(e: str) -> str:
            f = facts.get(e)
            return e + ((f.label + f.value) if f else "")
        if key == "personality" and any(e in ("ziwei.life_palace", "ziwei.body_palace") for e in evidence):
            return None
        if any(w in text(e) for e in evidence for w in want):
            return None
        return "、".join(want) + "相關的依據"
    if system == "bazi":
        want = _BZ_TOPIC.get(key)
        if not want or any(e.split(".")[1] in want for e in evidence if "." in e):
            return None
        return "和這段主題相關的八字依據（例如十神、日主、喜用）"
    return None


def relevance_check(reading: "Reading", charts: dict[str, ChartData]) -> dict[str, Any]:
    """依據相關性：只列提醒，不影響「通過」與否。charts：{"bazi": 盤, "ziwei": 盤}（單系統解讀只給一張）。"""
    facts = {f.id: f for c in charts.values() if c for f in c.facts}
    period = bool(getattr(reading, "period", ""))
    notes = []
    for s in reading.sections:
        groups = [(p["key"], p.get("title", ""), p.get("evidence") or []) for p in s.parts if p["key"] in ("bazi", "ziwei")] \
            if s.parts else [(reading.system, "", s.evidence)]
        for system, part, ev in groups:
            if system not in ("bazi", "ziwei"):
                continue
            miss = _relevant(system, s.key, ev, facts, period)
            if miss:
                notes.append({"section": s.key, "title": s.title + (f"・{part}" if part else ""),
                              "rule": f"這段沒有引用{miss}，可能張冠李戴，請點開「專業對照」核對"})
    return {"ok": not notes, "issues": notes, "label": "依據相關（只提醒）"}


def run_checks(reading: "Reading", chart: ChartData) -> dict[str, Any]:
    cc, ci, cb = chart_check(reading, chart), citation_check(reading, chart), boundary_check(reading, chart)
    passed = sum(1 for c in (cc, ci, cb) if c["ok"])
    return {"passed": passed == 3, "chart_check": cc, "citation_check": ci, "boundary_check": cb,
            "relevance": relevance_check(reading, {chart.system: chart}),
            "summary": f"{passed}/3 通過（一致性另以 /api/consistency 檢查）"}
