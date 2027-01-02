"""統一命盤格式（4-1）— 八字與紫微共用同一套介面。

核心是 `facts`：一張盤被拆成一條條「事實」，每條有固定的 id。
之後的解讀（引用 id）、畫面（顯示）、合盤（比對）、查核（對照）都從這份資料出發，不會各算各的。
`payload` 保留系統原生的結構（四柱 / 十二宮）給畫面畫圖用。
"""

from __future__ import annotations

import functools
from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from fortune.birth import BirthInput


class Fact(BaseModel):
    id: str                      # 穩定 id，例如 bazi.day_master、ziwei.palace.命宮
    group: str                   # 分組：四柱 / 十神 / 旺衰 / 大運 / 流年 / 宮位 / 四化 …
    label: str                   # 人看的名稱
    value: str                   # 人看的值
    note: str = ""               # 補充（藏干、依據的規則…）
    how: str = ""                # 這條事實是怎麼算出來的（查哪張表、哪條規則）— 「查得到」做到底
    alternatives: list[dict[str, Any]] = Field(default_factory=list)   # 換一派會得到什麼：[{switch, option, label, value}]


class ChartData(BaseModel):
    system: Literal["bazi", "ziwei", "meihua", "xiaoliuren", "liuren"]
    system_zh: str
    subject: str
    birth: dict[str, Any]
    cast_at: datetime
    facts: list[Fact] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)   # 流派差異、資料不足等，解讀時要帶給使用者
    missing: list[str] = Field(default_factory=list)    # hour / gender
    school: dict[str, Any] = Field(default_factory=dict)  # 本盤採用的流派（name/title/summary/settings）

    def fact(self, fid: str) -> Fact | None:
        return next((f for f in self.facts if f.id == fid), None)

    def fact_ids(self) -> set[str]:
        return {f.id for f in self.facts}

    def facts_text(self) -> str:
        """給 AI 讀的純文字版：一行一條事實，前面帶 id。"""
        lines = []
        for f in self.facts:
            line = f"[{f.id}] {f.label}：{f.value}"
            if f.note:
                line += f"（{f.note}）"
            lines.append(line)
        alts = [f"[{f.id}] 另一派：" + "；".join(f"{a['label']}→{a['value']}" for a in f.alternatives) for f in self.facts if f.alternatives]
        if alts:
            lines.append("")
            lines.append("流派歧見（本盤採 " + self.school.get("title", "課程預設") + "）：")
            lines.extend(alts)
        if self.warnings:
            lines.append("")
            lines.append("注意事項：" + "；".join(self.warnings))
        return "\n".join(lines)


_HOW_PILLAR = {
    "year": "年柱：以立春（太陽黃經 315°）的精確時刻換年，1984 年＝甲子年，依序推算。",
    "month": "月柱：月支以十二「節」的精確時刻換月（太陽黃經每 30°）；月干用五虎遁（年干定寅月天干）。",
    "day": "日柱：以儒略日數推算，2000-01-07＝甲子日；23 時後依「晚子時換日」派算隔日（可設定）。",
    "hour": "時柱：先把手錶時間換成真太陽時（經度差＋均時差）定時支；時干用五鼠遁（日干定子時天干）。",
}



_AGE_WORD = {"shisui": "實歲", "xusui": "虛歲"}

# 身宮落宮的意思（使用者流派・讀書筆記 2026-12-13）：一生追求、放不下的價值，不是「中年以後才看」
_BODY_MEANING = {
    "命宮": "重視自我價值與信念，堅持度高，常靠自己打拚或扛起家裡的責任",
    "福德宮": "重視精神層面的實踐，照自己內心的想法做選擇，不太跟著世俗眼光走",
    "官祿宮": "追求工作上的成就，要看星曜搭配，留意眼高手低",
    "遷移宮": "重視內心深處的感受、對外關係與形象，比較愛面子，或帶點固執",
    "財帛宮": "重視對金錢的掌握，包括怎麼賺、怎麼花，實際樣子看宮內星曜",
    "夫妻宮": "重視感情，對感情有比較多的想法與期待",
}
# 和這種人相處、請他幫忙時從哪裡下手（使用者流派・課堂筆記整理，改寫；2026-12-23 使用者同意）
_BODY_GETALONG = {
    "命宮": "很在意自己的個性與想法，相處時多順著他、聽他說",
    "福德宮": "多聊價值觀、品味、藝術與興趣這些精神層面的事，少談物質",
    "官祿宮": "很拚事業、重成就感，從肯定他的成績、幫上他的事業下手",
    "遷移宮": "重視在外形象、愛惜羽毛，幫他宣傳、介紹人脈，在他朋友面前稱讚他",
    "財帛宮": "重視錢，直接談怎麼賺錢或幫他賺錢最有效",
    "夫妻宮": "很在意伴侶的看法，從他的另一半那裡下手比較有效",
}

def birthday_in(birth_date: date, year: int) -> date:
    """那一年的國曆生日（2/29 出生遇平年用 2/28）。"""
    try:
        return birth_date.replace(year=year)
    except ValueError:
        return date(year, 2, 28)


def daxian_age(birth_date: date, when: date, school) -> int:
    """紫微找大限用的歲數：實歲（過國曆生日加一，使用者流派預設）或虛歲（依 xusui_boundary）。"""
    if school.ziwei.daxian_age == "xusui":
        return _age_on(birth_date, when, school.bazi.xusui_boundary)
    return when.year - birth_date.year - ((when.month, when.day) < (birth_date.month, birth_date.day))


def _age_on(birth_date: date, today: date, boundary: str = "lunar_new_year") -> int:
    """虛歲（命理慣用）：出生算 1 歲，每過一個農曆新年（或依流派：立春）加 1。"""
    if boundary == "lichun":
        return _bazi_year_of(today) - _bazi_year_of(birth_date) + 1
    from lunardate import LunarDate
    ly_birth = LunarDate.from_solar_date(birth_date.year, birth_date.month, birth_date.day).year
    ly_today = LunarDate.from_solar_date(today.year, today.month, today.day).year
    return ly_today - ly_birth + 1


def _bazi_year_of(today: date) -> int:
    """八字的「今年」：立春為界（1 月、2 月初仍算前一年）。"""
    from datetime import datetime, timedelta, timezone
    from fortune.calendar.solar_terms import bazi_year_at
    return bazi_year_at(datetime.combine(today, datetime.min.time().replace(hour=12), tzinfo=timezone(timedelta(hours=8))))


def _lunar_year_of(today: date) -> int:
    """紫微的「今年」：農曆新年為界。"""
    from lunardate import LunarDate
    return LunarDate.from_solar_date(today.year, today.month, today.day).year


# ---------------------------------------------------------------- 八字 → ChartData
def bazi_chart(birth: BirthInput, *, today: date | None = None, years_ahead: int = 2, school=None, _no_alt: bool = False) -> ChartData:
    from fortune.bazi import engine as E
    from fortune.school import resolve as _resolve_school

    school = school or _resolve_school()
    today = today or date.today()
    c = E.cast(birth, school=school)
    dm = c.day_master
    facts: list[Fact] = []
    dm_elem = E.STEM_ELEM[E.STEMS.index(dm)]

    for key in ("year", "month", "day", "hour"):
        if key not in c.pillars:
            facts.append(Fact(id="bazi.pillar.hour", group="四柱", label="時柱", value="資料不足（時辰不明）"))
            continue
        p = c.pillars[key]
        d = p.as_dict(dm)
        facts.append(Fact(
            id=f"bazi.pillar.{key}", group="四柱", label=p.name, value=p.gz,
            note=f"{d['stem_elem']}{d['branch_elem']}・{d['zodiac']}・藏干 {'、'.join(d['hidden_stems'])}",
            how=_HOW_PILLAR[key],
        ))
        if key != "day":
            facts.append(Fact(id=f"bazi.god.{key}_stem", group="十神", label=f"{p.name}天干 {p.stem}",
                              value=d["stem_god"]))
        facts.append(Fact(id=f"bazi.god.{key}_branch", group="十神", label=f"{p.name}地支 {p.branch} 藏干",
                          value="、".join(f"{h}{g}" for h, g in zip(d["hidden_stems"], d["hidden_gods"]))))

    g = {"male": "男命", "female": "女命"}.get(birth.gender or "", "未填（大運／大限方向與男女命論法無法判定）")
    facts.append(Fact(id="bazi.gender", group="基本", label="性別", value=g))
    facts.append(Fact(id="bazi.day_master", group="日主", label="日主", value=f"{dm}{dm_elem}",
                      note=f"{'陽' if E.STEM_YANG[E.STEMS.index(dm)] else '陰'}{dm_elem}"))
    gods = sorted({f.value for f in facts if f.id.endswith("_stem")} |
                  {g for f in facts if f.id.endswith("_branch") for g in [x[1:] for x in f.value.split("、")]})
    absent = [g for g in E.TEN_GODS if g not in gods]
    facts.append(Fact(id="bazi.gods.present", group="十神", label="命中出現的十神", value="、".join(gods)))
    facts.append(Fact(id="bazi.gods.absent", group="十神", label="命中未出現的十神", value="、".join(absent) or "無"))

    s = c.strength
    if s.get("method") in ("score_v2", "score_v3"):
        facts.append(Fact(id="bazi.strength", group="旺衰", label="日主旺衰", value=s["label"],
                          note=f"生扶 {s['support']}（比劫 {s['support_by']['比劫']}、印 {s['support_by']['印']}）vs 耗洩 {s['drain']}"
                               f"（食傷 {s['drain_by']['食傷']}、財 {s['drain_by']['財']}、官殺 {s['drain_by']['官殺']}），比例 {s['ratio']}；" + "；".join(s["notes"]),
                          how="月令旺相休囚死（+3/+2/−1/−2/−3）；四柱藏干通根（本氣 1.0、中氣 0.5、餘氣 0.3；月令 ×1.5、日支 ×1.2）；年月時干透出 ±1；生扶÷(生扶＋耗洩) ≥0.58 身強、≤0.42 身弱、其間中和；無根且 <0.22 疑從格。"
                              + ("v3 先做原局合沖結算：三會 +3、三合 +2、相鄰半合 +1；相鄰六合、天干五合化神得月令才合化，否則羈絆打折；相鄰六沖兩支根氣 ×0.5，沖月支則月令分數 ×2/3。"
                                 if s.get("method") == "score_v3" else "")))
        facts.append(Fact(id="bazi.favourable", group="旺衰", label="喜用五行", value="、".join(s["favourable"]),
                          note=f"忌 {'、'.join(s['avoid'])}", how="身強喜洩剋耗（食傷、財、官殺）；身弱喜生扶（印、比劫）；從格順勢。"))
        facts.append(Fact(id="bazi.yongshen", group="旺衰", label="用神", value=s["yongshen"], note=s["yongshen_why"],
                          how="扶抑：身強看比劫與印何者旺（比劫旺取官殺、印旺取財）；身弱看耗洩最重的一類（財多取比劫、官殺旺取印、食傷旺取印）。"))
        facts.append(Fact(id="bazi.tiaohou", group="旺衰", label="調候", value=s["tiaohou"] or "不急", note=s["tiaohou_note"],
                          how="冬月（亥子丑）喜火、夏月（巳午未）喜水，春秋不急。"))
        facts.append(Fact(id="bazi.pattern", group="格局", label="月令格局", value=s["pattern"], note=s["pattern_note"],
                          how="以月支本氣對日主的十神取格；比肩為建祿格，劫財陽干為羊刃格、陰干為月劫格。"))
        if s.get("structure"):                      # v3 第二階段：特殊格局關卡
            g, alt = s["structure"], s.get("alt")
            val = ("不成立（一般格局，照扶抑取用）" if g["status"] == "不成立"
                   else f"{g['status']}：{g['name'] if g['kind'] != '化氣' else '化氣格（' + g['name'] + '）'}")
            note = "；".join(g["reasons"]) + "。" + g["why"]
            if alt:
                note += (f"。另一種看法（{alt['label']}，待人工確認）：喜 {'、'.join(alt['favourable'])}、忌 {'、'.join(alt['avoid'])}、"
                         f"用神 {alt['yongshen']}；主要仍照上面扶抑的喜用")
            facts.append(Fact(id="bazi.structure", group="格局", label="特殊格局檢核", value=val, note=note,
                              how="合沖結算後先檢核特殊格局：專旺格（得令、成方局或土支三個以上、官殺無力、生扶 ≥0.75，四項全中成立、前兩項加後兩項之一為疑似）；"
                                  "從格（生扶 <0.22、無根、印比無力透干、最重一類佔耗洩一半以上，四項全中成立、前兩項中為疑似）；"
                                  "化氣格只標疑似（日干與相鄰月時干合、化神得月令、無剋化神透干、日主比劫根 <1.5）。成立才改用神。"))
    else:
        facts.append(Fact(id="bazi.strength", group="旺衰", label="日主旺衰", value=s["label"],
                          note="；".join(s["notes"]) + "。" + s["disclaimer"],
                          how="簡化計分：月令得令 +3／生日主 +2／失令 -2；其他三柱天干生扶 +1、耗洩 -1；地支藏干通根 +1。總分 ≥0 身強，否則身弱。"))
        facts.append(Fact(id="bazi.favourable", group="旺衰", label="喜用五行", value="、".join(s["favourable"]),
                          how="身強取剋洩耗（官殺、食傷、財）；身弱取生扶（印、比劫）。流派差異大，僅為課程示範規則。"))

    age = _age_on(birth.birth_date, today, school.bazi.xusui_boundary)
    this_year = _bazi_year_of(today)
    for dy in c.dayun:
        cur = date.fromisoformat(dy["start_date"]) <= today < date.fromisoformat(dy["start_date"]).replace(year=date.fromisoformat(dy["start_date"]).year + 10)
        facts.append(Fact(
            id=f"bazi.dayun.{dy['index']}", group="大運", label=f"第{dy['index']}大運",
            value=f"{dy['gz']}（{dy['start_year']}–{dy['start_year'] + 9} 年，虛歲 {dy['xusui']}–{dy['xusui'] + 9}）",
            note=f"天干{dy['stem_god']}、地支本氣{dy['branch_god']}" + ("・目前所在" if cur else ""),
            how="大運從月柱的下一個（順行）或上一個（逆行）干支起，每運十年；順逆由年干陰陽×性別決定。",
        ))
        if cur:
            facts.append(Fact(id="bazi.dayun.current", group="大運", label="目前大運", value=dy["gz"],
                              note=f"{dy['stem_god']}/{dy['branch_god']}"))
    if not c.dayun:
        facts.append(Fact(id="bazi.dayun.current", group="大運", label="目前大運", value="資料不足（性別未填）"))
    elif today < date.fromisoformat(c.dayun[0]["start_date"]):
        d0 = c.dayun[0]
        facts.append(Fact(id="bazi.dayun.current", group="大運", label="目前大運",
                          value=f"尚未起運（{d0['start_date']} 交運，虛歲 {d0['xusui']}，第一步大運 {d0['gz']}）",
                          note="起運前傳統以小運或月令論，本課程不另算"))

    from fortune.bazi.extras import taisui_text as X_taisui
    fav = set(s["favourable"])
    for y in range(this_year, this_year + years_ahead + 1):
        ln = E.liunian(y, dm)
        se = E.STEM_ELEM[E.STEMS.index(ln["stem"])]
        be = E.BRANCH_ELEM[E.BRANCHES.index(ln["branch"])]
        tone = "喜用到位" if se in fav and be in fav else ("部分喜用" if se in fav or be in fav else "非喜用")
        # 犯太歲（使用者 2026-12-18）：出生年支（生肖）對流年地支；公司盤不標
        yb = c.pillars["year"].branch
        ts = "" if birth.is_company else X_taisui(yb, ln["branch"])
        facts.append(Fact(
            id=f"bazi.liunian.{y}", group="流年", label=f"{y} 流年", value=f"{ln['gz']}・{ln['stem_god']}/{ln['branch_god']}",
            note=f"流年五行 {se}{be}，對喜用 {'、'.join(s['favourable'])} 而言：{tone}"
                 + (f"・犯太歲：{ts}（生肖屬{E.ZODIAC[E.BRANCHES.index(yb)]}）" if ts else "") + ("・今年" if y == this_year else ""),
            how="流年干支＝(年−4) mod 10、mod 12（立春後算該年）；十神以流年天干與地支本氣對日主。"
                "犯太歲：出生年支（年柱，以立春為界）對流年地支，同支為值、六沖為沖、三刑與自刑為刑、六害為害、六破為破。",
        ))
    facts += _bazi_liuyue_facts(c, birth, this_year, s["favourable"], today)
    facts.append(Fact(id="bazi.liunian.current", group="流年", label="今年流年", value=E.liunian(this_year, dm)["gz"],
                      note="以立春為界" + (f"（今天尚未立春，仍算 {this_year} 年）" if this_year != today.year else "")))

    # 詳細盤面（納音、空亡、胎元、命宮、長生、神煞、關係、大運流年、流月、稱骨）
    from fortune.bazi import extras as X
    ex = X.build(c, birth, today=today)
    facts.append(Fact(id="bazi.relations", group="刑沖合會", label="盤內合沖",
                      value="、".join(r["text"] for r in ex.relations) or "無明顯合沖"))
    facts.append(Fact(id="bazi.lunar", group="基本", label="農曆生日", value=ex.lunar["text"]))
    facts.append(Fact(id="bazi.terms", group="基本", label="節氣",
                      value=f"{ex.terms['prev']['name']} {ex.terms['prev']['time'][5:].replace('T', ' ')} ～ {ex.terms['next']['name']} {ex.terms['next']['time'][5:].replace('T', ' ')}"))
    if c.qiyun:
        facts.append(Fact(id="bazi.qiyun", group="大運", label="起運", value=c.qiyun["text"],
                          how="陽男陰女順行數到下一個節、陰男陽女逆行數到上一個節；三天折一年（一天＝四個月、一時辰＝十天），交節時刻用手錶時間比。"))
    facts.append(Fact(id="bazi.taiyuan", group="基本", label="胎元", value=f"{ex.taiyuan['gz']}（{ex.taiyuan['nayin']}）"))
    if ex.minggong:
        facts.append(Fact(id="bazi.minggong", group="基本", label="命宮", value=f"{ex.minggong['gz']}（{ex.minggong['nayin']}）", note="生月以節為準，另一派以中氣為準"))
    for key, zh in (("year", "年柱"), ("month", "月柱"), ("day", "日柱"), ("hour", "時柱")):
        if key in ex.pillar_extra:
            e = ex.pillar_extra[key]
            facts.append(Fact(id=f"bazi.nayin.{key}", group="納音", label=f"{zh}納音", value=e["nayin"]))
            facts.append(Fact(id=f"bazi.kongwang.{key}", group="空亡", label=f"{zh}空亡", value=e["kongwang"]))
            facts.append(Fact(id=f"bazi.changsheng.{key}", group="長生", label=f"日主在{zh}地支", value=e["changsheng"]))
    facts.append(Fact(id="bazi.shensha", group="神煞", label="神煞",
                      value="、".join(f"{x['name']}（{x['where']}）" for x in ex.shensha) or "無",
                      note="；".join(f"{x['name']}：{x['basis']}" for x in ex.shensha),
                      how="全部查表：以年干／日干查貴人、祿刃；以年支／日支的三合局查將星、驛馬、桃花、華蓋、劫煞、亡神；紅鸞天喜、孤辰寡宿依年支；天醫依月支。表見 fortune/bazi/extras.py。"))
    facts.append(Fact(id="bazi.chenggu", group="稱骨", label="稱骨", value=ex.chenggu["text"], note=ex.chenggu["verse"] or ex.chenggu["note"],
                      how=f"袁天罡稱骨：年柱干支 {ex.chenggu['parts']['year']/10:.1f} 兩＋農曆月 {ex.chenggu['parts']['month']/10:.1f} 兩＋農曆日 {ex.chenggu['parts']['day']/10:.1f} 兩＋時辰 {ex.chenggu['parts']['hour']/10:.1f} 兩。"))

    pillars_payload = []
    for k in ("year", "month", "day", "hour"):
        if k in c.pillars:
            d = c.pillars[k].as_dict(dm)
            d.update(ex.pillar_extra.get(k, {}))
            pillars_payload.append(d)
    dayun_payload = [{**dy, **xd} for dy, xd in zip(c.dayun, ex.dayun_extra)]
    payload = {
        "pillars": pillars_payload,
        "day_master": dm, "strength": s, "dayun": dayun_payload, "age": age,
        "true_solar_time": c.true_solar_dt.strftime("%H:%M") if c.true_solar_dt else None,
        "solar_correction_min": c.solar_correction_min, "month_term": c.month_term,
        "lunar": ex.lunar, "terms": ex.terms, "qiyun": c.qiyun or None, "taiyuan": ex.taiyuan, "minggong": ex.minggong,
        "relations": ex.relations, "shensha": ex.shensha, "liuyue": ex.liuyue, "chenggu": ex.chenggu,
        "almanac": __import__("fortune.bazi.almanac", fromlist=["build"]).build(birth.birth_date, birth.birth_time.hour if birth.birth_time else None),
    }
    return ChartData(system="bazi", system_zh="八字", subject=birth.label(), birth=birth.model_dump(mode="json"),
                     cast_at=datetime.now(), facts=facts, payload=payload, warnings=c.warnings, missing=c.missing,
                     school=_school_info(school, "bazi"))


# ---------------------------------------------------------------- 紫微 → ChartData
_HOW_ZIHUA = ("每一宮的宮干也照四化表化出祿權科忌（庚、壬干照流派設定）。化出的星就在本宮，叫離心自化；化到對宮的星，"
              "那一宮等於收到對宮射入的四化，叫向心自化（也有人稱視同自化）。這是飛星派（欽天四化／北派）的看法，三合派一般不論，各派細節也不一致。")


def ziwei_chart(birth: BirthInput, *, today: date | None = None, years_ahead: int = 2, school=None, _no_alt: bool = False) -> ChartData:
    from fortune.ziwei import engine as Z
    from fortune.school import resolve as _resolve_school

    school = school or _resolve_school()
    today = today or date.today()
    c = Z.cast(birth, school=school)        # 無時辰會丟 NeedsBirthTime，由上層接住
    facts: list[Fact] = []
    lunar = c.lunar
    g = {"male": "男命", "female": "女命"}.get(birth.gender or "", "未填（大運／大限方向與男女命論法無法判定）")
    facts.append(Fact(id="ziwei.gender", group="基本", label="性別", value=g))
    facts.append(Fact(id="ziwei.lunar", group="基本", label="農曆生日",
                      value=f"{lunar['year_gz']}年{'閏' if lunar['is_leap'] else ''}{lunar['raw_month']}月{lunar['day']}日 {c.hour_branch}時",
                      note=lunar["note"]))
    life = c.palace("命宮")
    body = next(p for p in c.palaces if p.is_body)
    twin = birth.twin_second
    facts.append(Fact(id="ziwei.life_palace", group="基本", label="命宮", value=f"{life.stem}{life.branch}",
                      note=(f"雙胞胎後出生：以原盤兄弟宮（{life.branch}）立太極為命宮；" if twin else "") + _stars_text(life),
                      how="寅宮起正月順數到生月，再從該宮起子時逆數到生時；宮干用五虎遁。生月以農曆為準（閏月規則可設定）。"
                          + ("雙胞胎後出生依本流派以原盤兄弟宮立太極：十二宮宮名、大限起點、命主星從新命宮起，星曜位置與五行局照原盤。" if twin else "")))
    if birth.birth_order == 1 and birth.kind == "person":
        facts.append(Fact(id="ziwei.twin", group="基本", label="雙胞胎", value="先出生，用原盤",
                          note="本流派：雙胞胎先出生用原盤，後出生以原盤兄弟宮立太極"))
    elif twin:
        facts.append(Fact(id="ziwei.twin", group="基本", label="雙胞胎", value="後出生，以原盤兄弟宮立太極為命宮",
                          note="星曜位置、五行局、身宮地支照原盤；十二宮宮名、大限、命主星從新命宮起"))
    meaning = _BODY_MEANING.get(body.name, "") if birth.kind == "person" else ""
    facts.append(Fact(id="ziwei.body_palace", group="基本", label="身宮", value=f"在{body.name}（{body.branch}）",
                      note=_stars_text(body) + (f"；身宮在{body.name}：{meaning}；相處建議：{_BODY_GETALONG[body.name]}"
                                                 "（本流派：一生追求、在意、放不下的事，要等能自己做決定、獨立之後才明顯，早熟早當家的人會早一點；"
                                                 "實際怎麼發揮、用什麼方式在意，看宮內星曜）" if meaning else "")))
    # 隔角（使用者流派・讀書筆記整理（改寫），2026-12-16 使用者同意）：命宮與夫妻宮中間的兄弟宮落在盤的轉角（寅巳申亥），
    # 兩宮分在盤的不同邊，像同桌卻分坐兩邊；只溫和提醒聚少離多、需要經營
    xd = c.palace("兄弟宮")
    if birth.kind == "person" and xd.branch in "寅巳申亥":
        fq = c.palace("夫妻宮")
        facts.append(Fact(id="ziwei.gejiao", group="基本", label="隔角",
                          value=f"命宮（{life.branch}）與夫妻宮（{fq.branch}）隔著轉角",
                          note=f"兩宮中間的兄弟宮在{xd.branch}，正好是盤的轉角，命宮與夫妻宮分在盤的不同邊；本流派稱隔角，"
                               "感情上容易聚少離多、感覺有些距離，即使感情好也像同桌分坐兩邊，需要多經營、多溝通（不代表感情不好）",
                          how="隔角（使用者流派）：命宮與夫妻宮中間的兄弟宮落在寅、巳、申、亥四個轉角時成立（也就是命宮在子、午、卯、酉）。"))
    laiyin = next(p for p in c.palaces if p.is_laiyin)
    facts.append(Fact(id="ziwei.laiyin_palace", group="基本", label="來因宮", value=f"在{laiyin.name}（{laiyin.stem}{laiyin.branch}）",
                      note=f"生年天干{lunar['year_gz'][0]}，宮干也是{laiyin.stem}的那一宮；欽天四化／北派認為生年四化由這一宮發出，三合派一般不論",
                      how="十二宮的宮干用五虎遁排出，宮干與生年天干相同的那一宮就是來因宮。子、丑兩宮的宮干與寅、卯重複，傳統不作來因宮，所以只在寅到亥十宮裡找。"))
    facts.append(Fact(id="ziwei.five_class", group="基本", label="五行局", value=c.five_class, how="命宮干支的納音五行：水二、木三、金四、土五、火六局。"))
    facts.append(Fact(id="ziwei.soul_star", group="基本", label="命主星", value=c.soul_star, note="依命宮地支而定，不是命宮裡的星"))
    facts.append(Fact(id="ziwei.body_star", group="基本", label="身主星", value=c.body_star, note="依生年地支而定"))

    for name in Z.PALACE_NAMES:
        p = c.palace(name)
        majors = "、".join(p.major) if p.major else "空宮"
        opp = c.palaces[(Z.BRANCHES.index(p.branch) + 6) % 12]
        note = _stars_text(p)
        if not p.major and Z.borrow_blockers(p):        # 使用者流派：空宮有四煞或昌曲就不借對宮
            note += f"；空宮內有{'、'.join(Z.borrow_blockers(p))}，不借對宮（本流派：空宮有四煞或文昌、文曲不借），以宮內的星論"
        elif not p.major:
            note += f"；對宮{opp.name}主星 {'、'.join(opp.major) or '亦空'}，借對宮看"
            hua = [f"{s}{h}" for s, h in opp.hua.items() if s in opp.major]
            if hua:
                note += f"（主星的四化跟著借：{'、'.join(hua)}）"
            from fortune.ziwei import brightness as _BR
            lv = [f"{s}在本宮{p.branch}論{_BR.level(s, p.branch)}" for s in opp.major if s in _BR.STARS and _BR.level(s, p.branch)]
            if lv:
                note += f"；借來的日月亮度依本宮地支重看：{'、'.join(lv)}（使用者流派）"
        from fortune.ziwei.judge import element_lines
        el = element_lines(p.major, p.branch)
        if el:
            note += "；五行：" + "、".join(el)
        facts.append(Fact(id=f"ziwei.palace.{name}", group="宮位", label=f"{name}（{p.stem}{p.branch}）", value=majors, note=note))

    # 三方四正：每一宮的本宮、對宮、兩個三合宮（使用者流派：談任何一宮都要對照）
    from fortune.ziwei.judge import sanfang
    from fortune.ziwei import feixing as _FX
    at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    for name in Z.PALACE_NAMES:
        p = c.palace(name)
        b = Z.BRANCHES.index(p.branch)
        opp, h1, h2 = (at[x] for x in sanfang(b))
        ah = at[_FX.anhe(b)]
        facts.append(Fact(id=f"ziwei.sanfang.{name}", group="三方四正", label=f"{name}的三方四正",
                          value=f"本宮{name}＋對宮{opp.name}＋三合{h1.name}、{h2.name}；暗合{ah.name}",
                          note="；".join(f"{tag}{q.name}（{q.branch}）：{_stars_text(q)}" for tag, q in (("本宮", p), ("對宮", opp), ("三合", h1), ("三合", h2), ("暗合", ah))),
                          how="三方四正：本宮、對宮（相隔六宮）與三合的兩宮（相隔四宮）。本流派談任何一宮都要對照這四宮的星與四化。" + _FX.HOW_ANHE))

    for star, hua in sorted(((s, h) for p in c.palaces for s, h in p.hua.items()), key=lambda x: Z.HUA_NAMES.index(x[1])):
        p = next(p for p in c.palaces if star in p.hua)
        facts.append(Fact(id=f"ziwei.hua.{hua}", group="四化", label=f"生年{hua}", value=f"{star}（在{p.name}）"))

    # 自化：離心（本宮宮干化本宮的星）與向心（對宮宮干化入本宮的星），只列有的宮
    for name in Z.PALACE_NAMES:
        p = c.palace(name)
        if p.self_hua:
            row = "、".join(f"{s}{h[-1]}" for s, h in zip(Z.sihua_for(p.stem, school.ziwei.sihua_variant), Z.HUA_NAMES))
            facts.append(Fact(id=f"ziwei.zihua.{name}", group="自化", label=f"{name}自化",
                              value="、".join(f"{s}自{h}" for s, h in p.self_hua.items()),
                              note=f"{name}宮干{p.stem}，{p.stem}干四化：{row}；化出的星就在本宮，是離心自化", how=_HOW_ZIHUA))
        if p.inward_hua:
            opp = c.palaces[(Z.BRANCHES.index(p.branch) + 6) % 12]
            facts.append(Fact(id=f"ziwei.xiangxin.{name}", group="自化", label=f"{name}・對宮化入",
                              value="、".join(f"{s}{h}" for s, h in p.inward_hua.items()),
                              note=f"對宮{opp.name}宮干{opp.stem}化出，落在{name}的星上，是向心自化（也有人稱視同自化）", how=_HOW_ZIHUA))

    facts += _FX.palace_facts(c, school.ziwei.sihua_variant, Fact)   # 宮干飛化：飛出、忌轉忌、祿隨忌走、飛入

    age = daxian_age(birth.birth_date, today, school)
    cur = c.current_daxian(age)
    from fortune.ziwei import luck as L
    male = {"male": True, "female": False}.get(birth.gender or "")
    luck = L.build(c, male, today, sihua_variant=school.ziwei.sihua_variant, xusui=age,
                   shisui_birth=birth.birth_date if school.ziwei.daxian_age == "shisui" else None)
    if cur:
        dx = next((d for d in (luck or {}).get("daxian", []) if d["current"]), None)
        note = _stars_text(cur)
        if dx:
            note += f"；大限四化（{dx['stem']}干）：" + "、".join(f"{h}入{dx['sihua_landing'][h[-2:]]}" for h in dx["sihua"]) + f"；大限十二長生 {dx['changsheng']}"
        facts.append(Fact(id="ziwei.daxian.current", group="大限", label=f"目前大限（{_AGE_WORD[school.ziwei.daxian_age]} {age} 歲）",
                          value=f"{cur.name}（{cur.daxian[0]}–{cur.daxian[1]} 歲）", note=note,
                          how="第一大限從命宮起、以局數為起歲，每宮十年；陽男陰女順行（往父母宮）、陰男陽女逆行（往兄弟宮）。大限四化以大限宮干起。"
                              + ("本流派大限歲數用實歲，過國曆生日換限。" if school.ziwei.daxian_age == "shisui" else "大限歲數用虛歲。")))
    elif "gender" in c.missing:
        facts.append(Fact(id="ziwei.daxian.current", group="大限", label="目前大限", value="資料不足（性別未填）"))
    else:
        first = min((p for p in c.palaces if p.daxian), key=lambda p: p.daxian[0])
        facts.append(Fact(id="ziwei.daxian.current", group="大限", label=f"目前大限（{_AGE_WORD[school.ziwei.daxian_age]} {age} 歲）",
                          value=f"尚未起大限（{first.daxian[0]} 歲起第一大限，在{first.name}）", note="起限前傳統以童限論，本課程不另算"))

    lunar_this = _lunar_year_of(today)
    for y in range(lunar_this, lunar_this + years_ahead + 1):
        yb = (y - 4) % 12
        ys = Z.STEMS[(y - 4) % 10]
        p = c.palaces[yb]
        hua = "、".join(f"{s}{h}" for s, h in zip(Z.sihua_for(ys, school.ziwei.sihua_variant), Z.HUA_NAMES))   # 庚年照流派四化表
        ln = next((x for d in (luck or {}).get("daxian", []) for x in d["liunian"] if x["year"] == y), None)
        extra = ""
        if ln:
            land = "、".join(f"{h}入{ln['sihua_landing'][h[-2:]]}" for h in ln["sihua"])
            fs = "、".join(f"{k}{v}" for k, v in ln["flow_stars"].items())
            extra = f"；四化落宮：{land}；流曜：{fs}"
        facts.append(Fact(id=f"ziwei.liunian.{y}", group="流年", label=f"{y} 流年命宮",
                          value=f"落在本命{p.name}（{p.branch}）：{'、'.join(p.major) or '空宮'}",
                          note=f"流年四化（{ys}干）：{hua}" + extra + ("・今年" if y == lunar_this else "") + ("（以農曆新年為界）" if lunar_this != today.year and y == lunar_this else ""),
                          how="流年命宮＝該年地支所在的本命宮；流年四化以該年天干起；流祿羊陀依年干、流馬依年支三合、流鸞（卯宮起逆數到年支）與流喜（流鸞對宮）依年支（本流派：昌曲、左右、魁鉞只有本命，不列流昌、流魁、流鉞）。"))

    facts += _ziwei_overlay_facts(c, cur, lunar_this, school.ziwei.sihua_variant)
    from fortune.ziwei import shaji as _SJ          # 煞忌分級＋感情外來人事提醒（使用者流派・讀書筆記第四章）
    facts += [f for f in _SJ.facts(c, cur, lunar_this, school.ziwei.sihua_variant, Fact,
                                   male={"male": True, "female": False}.get(birth.gender or ""))
              if not (birth.is_company and f.id.startswith("ziwei.ganqing."))]
    if not birth.is_company:                         # 引動宮位（使用者流派・課堂筆記；雙只算大限＋流年，雙羊陀算一次）
        from fortune.ziwei import yindong as _YD
        facts += _YD.facts(c, cur, lunar_this, school.ziwei.sihua_variant, Fact,
                           male={"male": True, "female": False}.get(birth.gender or ""))
    facts += _ziwei_liuyue_facts(c, cur, lunar_this, school.ziwei, today, birth.tz)
    from fortune.ziwei import health as _H          # 健康提醒（自訂流派健康表；公司盤不套用）
    facts += _H.health_facts(c, cur, lunar_this, school.ziwei.sihua_variant, company=birth.is_company,
                             next_year=(lunar_this + 1, c.current_daxian(age + 1)))   # 明年也判定（大限依明年的歲數）

    from fortune.ziwei import brightness as _B     # 廟旺利陷：本流派只論太陽、太陰（本站亮度表）
    facts += _B.brightness_facts(c)

    from fortune.ziwei import patterns as _P       # 格局掃描（位置條件，不判成格與吉凶）：本命一次，忌夾看今年
    _v = school.ziwei.sihua_variant
    _ys = Z.STEMS[(c.lunar["year"] - 4) % 10]
    facts += _P.facts(c, year_stem=_ys, variant=_v, Fact=Fact)
    _ji = {"生年": Z.sihua_for(_ys, _v)[3], "流年": Z.sihua_for(Z.STEMS[(lunar_this - 4) % 10], _v)[3]}
    if cur:
        _ji = {"生年": _ji["生年"], "大限": Z.sihua_for(cur.stem, _v)[3], "流年": _ji["流年"]}
    facts += _P.jiji_facts(c, year=lunar_this, ji_sources=_ji, Fact=Fact)
    from fortune.ziwei import geju as _G           # 格局三層條件（成格／加分／破格，2026-12-19）：本站自己判斷，挑得到 zwgeju.* 卡
    facts += _G.facts(c, Fact)

    enrich = L.iztro_enrich(birth.birth_date, Z.BRANCHES.index(c.hour_branch), bool(male), school.ziwei.late_zi == "next_day") if male is not None else None
    # 擴充包・知識卡（紫微格局）：x-iztro 判定的格局變成事實 ziwei.geju.<格局名>，才挑得到 zwgeju.* 卡、能被引用與查核。
    # 可選：沒裝 x-iztro 就沒有這幾條；紫微的閏月、四化表、天馬開關跟 x-iztro 預設不同時也不列，免得格局和畫面星位對不上。
    # 四化表只看生年干：生年干的四化和通行表一樣（例如非庚年生），x-iztro 的格局就對得上，照列
    same_sihua = Z.sihua_for(Z.STEMS[(c.lunar["year"] - 4) % 10], school.ziwei.sihua_variant) == Z.sihua_for(Z.STEMS[(c.lunar["year"] - 4) % 10])
    if enrich and same_sihua and (school.ziwei.leap_month, school.ziwei.tianma_basis) == ("split", "year_branch"):
        geju_how = ("x-iztro（MIT，iztro 的 Rust 移植）列出的星曜組合：本命盤、預設口徑（日月明暗依亮度表、空宮借對宮主星）。宮位是組合所在的宮，"
                    "多半是命宮；「另有煞曜條件」是 x-iztro 標記的加煞條件成立，只作位置標記。本系統不判成格與吉凶（使用者決定），只說有這個組合。可選加值層：沒裝 x-iztro 就沒有這幾條事實；"
                    "x-iztro 用它自己的預設排盤（只有時辰與晚子時跟著本盤），所以本盤改了紫微的閏月、四化或天馬開關時不列格局。")
        geju_pal = lambda n: "交友宮" if n in ("僕役", "交友") else (n if not n or n.endswith("宮") else n + "宮")  # noqa: E731 — x-iztro 的宮名除命宮外不帶「宮」
        for gname in dict.fromkeys(pt["name"] for pt in enrich.get("patterns") or [] if pt.get("name") and pt["name"] not in ("日月並明", "日月反背")
                                   and pt["name"] not in _G.COVERED):   # 日月兩格改依本站亮度表；本站自己判斷的格局（geju.py）不再重複列
            hits = [pt for pt in enrich["patterns"] if pt.get("name") == gname]
            where = "；".join(dict.fromkeys((geju_pal(pt.get("palace") or "") or "宮位未標") + ("，另有煞曜條件" if pt.get("broken") else "") for pt in hits))
            stars = "、".join(dict.fromkeys(s for pt in hits for s in pt.get("stars") or []))
            facts.append(Fact(id=f"ziwei.geju.{gname}", group="格局", label="格局（x-iztro）", value=f"{gname}（{where}）",
                              note=f"組合星 {stars or '未列'}；x-iztro 列出（可選加值層）"
                                   + ("；另有煞曜條件：x-iztro 標記有煞曜加入，只作標記" if any(pt.get("broken") for pt in hits) else "")
                                   + "。只是星曜組合，未判成格與吉凶",
                              how=geju_how))
    pal_payload = []
    from fortune.ziwei import feixing as _FX2
    for bi, p in enumerate(c.palaces):
        d = p.as_dict()
        # 宮干飛化（畫面點宮看飛化用；和給 AI 的飛化事實同一套計算）：{化祿: {star, to(地支)}, …}
        d["fly"] = {h: {"star": s, "to": Z.BRANCHES[t] if t is not None else None}
                    for h, s, t in _FX2.flies(c.palaces, bi, school.ziwei.sihua_variant)}
        d["changsheng"] = getattr(p, "changsheng", None)
        d["boshi"] = getattr(p, "boshi", None)
        d["adjective_stars"] = list(p.minor)          # 雜曜：本引擎自己排（x-iztro 只拿來互證）
        d["brightness"] = _B.palace_brightness(p.branch, p.major)   # 只畫太陽、太陰的亮度，其他星不論
        pal_payload.append(d)
    payload = {
        "palaces": pal_payload, "life_branch": c.life_branch, "body_branch": c.body_branch, "laiyin_branch": c.laiyin_branch,
        "five_class": c.five_class, "soul_star": c.soul_star, "body_star": c.body_star, "lunar": lunar,
        "hour_branch": c.hour_branch, "age": age,
        "luck": luck, "enrich": ({"patterns": enrich["patterns"], "source": enrich["source"]} if enrich else None),
    }
    return ChartData(system="ziwei", system_zh="紫微斗數", subject=birth.label(), birth=birth.model_dump(mode="json"),
                     cast_at=datetime.now(), facts=facts, payload=payload, warnings=c.warnings, missing=c.missing,
                     school=_school_info(school, "ziwei"))


# ---------------------------------------------------------------- 梅花易數 → ChartData
_HOW_MEIHUA = {
    "lunar": "公曆換農曆（lunardate）；時辰依流派用真太陽時或手錶時間（23–1 時子、1–3 時丑……）；"
             "晚子時（23 時後）的農曆日依流派不換或算隔日；閏月照本月的月數。",
    "sum_upper": "上卦數＝年支數＋農曆月＋農曆日。年支數照農曆年的地支：子 1、丑 2……亥 12（不是八字以立春換年的年柱）。",
    "sum_lower": "下卦數＝上卦數＋時辰數（子 1、丑 2……亥 12）。",
    "trigram": "除以 8 取餘數，餘 0 當 8；對先天八卦數：乾 1、兌 2、離 3、震 4、巽 5、坎 6、艮 7、坤 8。",
    "moving": "下卦數除以 6 取餘數，餘 0 當 6；由下往上數：初、二、三、四、五、上爻。動爻在一到三爻，下卦是用卦；在四到六爻，上卦是用卦。",
    "ben": "上卦在上、下卦在下，查六十四卦表（文王卦序）。卦名＝上卦象＋下卦象＋卦名，上下同卦叫「某為某」。",
    "hu": "本卦去掉初爻與上爻：二、三、四爻組成下互卦，三、四、五爻組成上互卦，再查六十四卦表。互卦看事情的中段與過程。",
    "bian": "動爻陰陽互換（陽變陰、陰變陽），其餘五爻不動，再查六十四卦表。變卦看事情的結局。",
    "tiyong": "動爻所在的卦是用卦，另一卦是體卦。八卦五行：乾兌金、離火、震巽木、坎水、坤艮土。"
              "用生體、比和、體剋用為吉；體生用（耗洩）、用剋體（受制）為凶。",
    "hu_rel": "互卦上下兩卦各自對體卦論生剋：生體、比和、體剋 +1；體生（洩）、剋體 −1；合計 ≥1 吉、≤−1 凶、0 平（課程規則）。",
    "bian_rel": "看變卦裡由用卦變出來的那一卦（體卦不變）對體卦的生剋；判語同本卦體用。",
    "liunian": "課程延伸，不是《梅花易數》原文的流年法：比照梅花看體卦得不得時令的「卦氣」，把今年（農曆年）地支的五行對體卦論生剋。",
}


def meihua_chart(birth: BirthInput, *, today: date | None = None, years_ahead: int = 2, school=None, _no_alt: bool = False) -> ChartData:
    from fortune.meihua import engine as M
    from fortune.school import resolve as _resolve_school

    school = school or _resolve_school()
    today = today or date.today()
    c = M.cast(birth, M.Rules(**school.meihua.model_dump()))      # 沒有時辰丟 NeedsBirthHour，由上層接住
    n, lu, T = c.numbers, c.lunar, M.TRIGRAMS
    tg = lambda x: f"{x}{T[x]['symbol']}（{T[x]['image']}，五行{T[x]['wuxing']}）"  # noqa: E731
    ti_pos = "上卦" if c.yong_pos == "下卦" else "下卦"
    tone = lambda s: "吉" if s >= 1 else ("凶" if s <= -1 else "平")  # noqa: E731
    sgn = lambda s: f"{s:+d}".replace("-", "−")  # noqa: E731
    facts: list[Fact] = []
    facts.append(Fact(id="meihua.lunar", group="起卦", label="起卦時間（農曆）", value=lu["text"],
                      note=c.hour_note + (f"；農曆日依 {lu['solar_date']} 換算" if lu["solar_date"] != birth.birth_date.isoformat() else ""),
                      how=_HOW_MEIHUA["lunar"]))
    facts.append(Fact(id="meihua.sum.upper", group="起卦", label="上卦數（年＋月＋日）", value=str(n["upper_sum"]),
                      note=f"年支{lu['year_branch']} {n['year_branch']}＋{'閏' if lu['is_leap'] else ''}{M.LUNAR_MONTHS[n['month'] - 1]} {n['month']}"
                           f"＋{M.lunar_day_name(n['day'])} {n['day']}＝{n['upper_sum']}",
                      how=_HOW_MEIHUA["sum_upper"]))
    facts.append(Fact(id="meihua.sum.lower", group="起卦", label="下卦數（再加時辰）", value=str(n["lower_sum"]),
                      note=f"上卦數 {n['upper_sum']}＋{lu['hour_branch']}時 {n['hour']}＝{n['lower_sum']}", how=_HOW_MEIHUA["sum_lower"]))
    for key, zh, total, name in (("upper", "上卦", n["upper_sum"], c.upper), ("lower", "下卦", n["lower_sum"], c.lower)):
        facts.append(Fact(id=f"meihua.{key}", group="起卦", label=zh, value=tg(name),
                          note=f"{M.div_text(total, 8)} → 先天數 {M.ORDER.index(name) + 1}＝{name}", how=_HOW_MEIHUA["trigram"]))
    facts.append(Fact(id="meihua.moving", group="起卦", label="動爻", value=f"{M.YAO_NAMES[c.moving - 1]}（第 {c.moving} 爻）",
                      note=f"{M.div_text(n['lower_sum'], 6)} → 第 {c.moving} 爻；在{c.yong_pos}，所以{c.yong_pos}{c.yong}是用卦",
                      how=_HOW_MEIHUA["moving"]))
    ben, hu, bian = c.ben, c.hu, c.bian
    facts.append(Fact(id="meihua.ben", group="卦", label="本卦", value=f"{ben.name}（第 {ben.num} 卦）",
                      note=f"上{c.upper}下{c.lower}；六爻由下而上：{ben.lines_text()}", how=_HOW_MEIHUA["ben"]))
    facts.append(Fact(id="meihua.hu", group="卦", label="互卦", value=f"{hu.name}（第 {hu.num} 卦）",
                      note=f"二三四爻{ben.lines_text(1, 4)} → 下互{hu.lower}；三四五爻{ben.lines_text(2, 5)} → 上互{hu.upper}",
                      how=_HOW_MEIHUA["hu"]))
    facts.append(Fact(id="meihua.bian", group="卦", label="變卦", value=f"{bian.name}（第 {bian.num} 卦）",
                      note=f"第 {c.moving} 爻{'陽變陰' if ben.lines[c.moving - 1] else '陰變陽'}：{c.yong_pos}{c.yong}變{c.bian_yong}，{ti_pos}{c.ti}不動",
                      how=_HOW_MEIHUA["bian"]))
    facts.append(Fact(id="meihua.ti", group="體用", label="體卦", value=f"{c.ti}（{T[c.ti]['wuxing']}）",
                      note=f"{ti_pos}不含動爻 → 體卦，代表自己；{c.ti}的性情是「{T[c.ti]['nature']}」", how=_HOW_MEIHUA["tiyong"]))
    facts.append(Fact(id="meihua.yong", group="體用", label="用卦", value=f"{c.yong}（{T[c.yong]['wuxing']}）",
                      note=f"動爻在{c.yong_pos} → 用卦，代表所問之事、對方或環境", how=_HOW_MEIHUA["tiyong"]))
    rb, rv, (h1, h2) = c.rel_ben, c.rel_bian, c.rel_hu
    facts.append(Fact(id="meihua.tiyong", group="體用", label="體用生剋（本卦）", value=f"{rb['label']}・{rb['verdict']}",
                      note=f"{rb['text']}；{rb['why']}", how=_HOW_MEIHUA["tiyong"]))
    hs = h1["score"] + h2["score"]
    facts.append(Fact(id="meihua.tiyong.hu", group="體用", label="互卦對體（過程）", value=f"{h1['label']}、{h2['label']}・{tone(hs)}",
                      note=f"{h1['text']} {sgn(h1['score'])}；{h2['text']} {sgn(h2['score'])}；合計 {sgn(hs)}", how=_HOW_MEIHUA["hu_rel"]))
    facts.append(Fact(id="meihua.tiyong.bian", group="體用", label="變卦對體（結局）", value=f"{rv['label']}・{rv['verdict']}",
                      note=f"{rv['text']}；{rv['why']}", how=_HOW_MEIHUA["bian_rel"]))
    ln = M.liunian(today, c.ti)
    lr = ln["rel"]
    facts.append(Fact(id="meihua.liunian", group="流年", label=f"{ln['year']} 流年對體", value=f"{ln['gz']}年・{lr['label']}・{lr['verdict']}",
                      note=f"{lr['text']}・今年（以農曆新年為界）", how=_HOW_MEIHUA["liunian"]))

    involved = list(dict.fromkeys([c.upper, c.lower, hu.upper, hu.lower, bian.upper, bian.lower]))
    payload = {
        "numbers": n, "lunar": lu, "hour_note": c.hour_note,
        "upper": c.upper, "lower": c.lower, "moving": c.moving, "yong_pos": c.yong_pos,
        "ben": ben.as_dict(), "hu": hu.as_dict(), "bian": bian.as_dict(),
        "ti": c.ti, "yong": c.yong, "bian_yong": c.bian_yong,
        "relations": {"ben": rb, "hu": [h1, h2], "bian": rv, "liunian": lr},
        "liunian": {k: ln[k] for k in ("year", "gz", "branch", "element")},
        "trigrams": {x: {"number": M.ORDER.index(x) + 1, "symbol": T[x]["symbol"], "image": T[x]["image"], "wuxing": T[x]["wuxing"],
                         "nature": T[x]["nature"], "lines": list(T[x]["lines"]), "id": M.TRIGRAM_IDS[x]} for x in involved},
    }
    info = _school_info(school, "meihua")
    info["settings"]["meihua"] = school.meihua.model_dump()
    return ChartData(system="meihua", system_zh="梅花易數", subject=birth.label(), birth=birth.model_dump(mode="json"),
                     cast_at=datetime.now(), facts=facts, payload=payload, warnings=c.warnings, missing=[], school=info)


# ---------------------------------------------------------------- 大六壬 → ChartData（12-7）
def liuren_chart(birth: BirthInput, *, today: date | None = None, years_ahead: int = 2, school=None, _no_alt: bool = False) -> ChartData:
    """月將、占時、天地盤、四課、課體（九宗門）、三傳、貴人、十二天將，全是 liuren.* 事實；怎麼組的在 fortune/liuren/facts.py。
    課只看起課那一刻，today／years_ahead 用不到（留著是為了跟其他系統同一個介面）。沒有時辰丟 NeedsHour。"""
    from fortune.liuren.facts import build_chart
    from fortune.school import resolve as _resolve_school
    return build_chart(birth, school or _resolve_school())


def _stars_text(p) -> str:
    parts = []
    if p.major:
        parts.append("主星 " + "、".join(s + (f"({p.hua[s]})" if s in p.hua else "") for s in p.major))
    if p.lucky:
        parts.append("吉星 " + "、".join(s + (f"({p.hua[s]})" if s in p.hua else "") for s in p.lucky))
    if p.unlucky:
        parts.append("煞星 " + "、".join(p.unlucky))
    if p.other:
        parts.append("、".join(p.other))
    from fortune.ziwei.minor import CARD_STARS
    card_minor = [s for s in p.minor if s in CARD_STARS]          # 只給有知識卡的雜曜；其他雜曜只畫在盤上
    if card_minor:
        parts.append("雜曜 " + "、".join(card_minor))
    return "；".join(parts) or "無星"


def _school_info(school, system: str | None = None) -> dict[str, Any]:
    return {"name": school.name, "title": school.title, "source": school.source, "summary": school.summary(system),
            "settings": {"bazi": school.bazi.model_dump(), "ziwei": school.ziwei.model_dump()}}


# 哪些開關會影響哪個系統的盤；換一派重排一次、把值不同的事實標出來
_SWITCHES = {
    "bazi": [("bazi", k) for k in ("year_boundary", "month_stem_follows", "late_zi", "true_solar_time", "minggong_month", "yangren_yin_stems", "xusui_boundary", "chenggu_year")],
    "ziwei": [("ziwei", k) for k in ("leap_month", "sihua_variant", "hour_source", "late_zi", "tianma_basis", "daxian_age", "liuyue_stem")] + [("bazi", "xusui_boundary")],
}
_SWITCHES["meihua"] = [("meihua", k) for k in ("hour_source", "late_zi")]


_CHART_FN = {"bazi": bazi_chart, "ziwei": ziwei_chart}
_CHART_FN["meihua"] = meihua_chart
# 大六壬（12-7）：月將、貴人兩個開關，加上會改日干支（晚子時）與占時（真太陽時）的八字開關
_SWITCHES["liuren"] = [("liuren", "yuejiang"), ("liuren", "guiren"), ("bazi", "late_zi"), ("bazi", "true_solar_time")]
_CHART_FN["liuren"] = liuren_chart


def _attach_alternatives(chart: ChartData, birth: BirthInput, today: date, school, years_ahead: int) -> None:
    """對每個流派開關，用其他選項重排一次，值不一樣的事實記到 alternatives。"""
    from fortune.school import OPTION_LABELS, School
    from fortune.ziwei.engine import NeedsBirthTime
    base = {f.id: f for f in chart.facts}
    for sysname, key in _SWITCHES[chart.system]:
        current = getattr(getattr(school, sysname), key)
        for option in OPTION_LABELS[sysname][key]:
            if option == current:
                continue
            data = school.model_dump()
            data[sysname][key] = option
            alt_school = School.model_validate(data)
            try:
                alt = _CHART_FN[chart.system](birth, today=today, years_ahead=years_ahead, school=alt_school, _no_alt=True)
            except NeedsBirthTime:
                continue
            for f in alt.facts:
                b = base.get(f.id)
                if b and b.value != f.value and not f.id.startswith(("bazi.liunian.", "ziwei.liunian.", "bazi.dayun.", "bazi.liuyue.", "ziwei.overlay.", "ziwei.liuyue.")):
                    b.alternatives.append({"switch": f"{sysname}.{key}", "option": option,
                                           "label": OPTION_LABELS[sysname][key][option], "value": f.value})
    chart.payload["school_dependent"] = [f.id for f in chart.facts if f.alternatives]


COMPANY_SYSTEMS = ("bazi", "ziwei")


class CompanyBaziOnly(ValueError):
    """公司盤只排八字與紫微（紫微的十二宮改用公司的意思解讀）；錯誤代碼沿用舊名，前端與文件不用改。"""
    code = "company_bazi_only"

    def __init__(self, system: str = ""):
        super().__init__("公司命盤只支援八字與紫微；梅花、六壬等是為個人或占事設計的，請切回八字或紫微")
        self.system = system


_HOW_OVERLAY = ("疊宮：每一層都從自己的命宮起、往回數排十二宮（命宮、兄弟、夫妻…父母）。流年命宮在該年地支那一宮，大限命宮在目前大限那一宮，"
                "本命十二宮照原盤。同一個地支上，三層各是哪一宮，就是「流年某宮疊大限某宮、疊本命某宮」。四化：生年四化依生年干、"
                "大限四化依大限命宮的宮干、流年四化依流年天干，化到哪顆星就落在那顆星所在的宮。")


def _ziwei_overlay_facts(c, cur, year: int, variant: str) -> list[Fact]:
    """紫微疊宮（流年 → 大限 → 本命）：今年流年十二宮各疊到大限與本命的哪一宮，宮內主星與三層四化，以及流年四化飛入的三層宮位。"""
    from fortune.ziwei import engine as Z
    ys, yb = Z.STEMS[(year - 4) % 10], (year - 4) % 12
    star_branch = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    name_at = lambda life, b: Z.PALACE_NAMES[(life - b) % 12]   # noqa: E731 — 命宮在 life 時，地支 b 是哪一宮
    dl = Z.BRANCHES.index(cur.branch) if cur else None
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    hua_by_star: dict[str, list[str]] = {}
    for p in c.palaces:
        for s, h in p.hua.items():
            hua_by_star.setdefault(s, []).append(f"生年{h}")
    layers = [("流年", Z.sihua_for(ys, variant))] + ([("大限", Z.sihua_for(cur.stem, variant))] if cur else [])
    for label, row in layers:
        for s, h in zip(row, Z.HUA_NAMES):
            hua_by_star.setdefault(s, []).append(f"{label}{h}")

    def where(b: int) -> str:
        return f"流年{name_at(yb, b)}" + (f"＝大限{name_at(dl, b)}" if dl is not None else "") + f"＝本命{natal_at[b].name}"

    out = []
    no_dx = "" if cur else "（大限資料不足：性別未填或尚未起大限，只疊本命）"
    luck_at: dict[int, list[str]] = {}               # 大限、流年的擎羊陀羅（課堂第四課：落進空宮那段時間不借對宮）
    for title, stem in ([("大限", cur.stem)] if cur else []) + [("流年", ys)]:
        lu = Z._LUCUN[stem]
        luck_at.setdefault((lu + 1) % 12, []).append(f"{title}擎羊")
        luck_at.setdefault((lu - 1) % 12, []).append(f"{title}陀羅")
    for k, pname in enumerate(Z.PALACE_NAMES):
        b = (yb - k) % 12
        p = natal_at[b]
        stars = "、".join(f"{s}（{'、'.join(hua_by_star[s])}）" if s in hua_by_star else s for s in p.major + p.lucky + p.unlucky) or "空宮"
        bn = Z.borrow_note(p, natal_at[(b + 6) % 12], luck_at.get(b)) if not p.major and Z.luck_blockers(luck_at.get(b)) else ""
        out.append(Fact(
            id=f"ziwei.overlay.{year}.{pname}", group="疊宮", label=f"{year} 流年{pname}（{p.stem}{p.branch}）",
            value=(f"疊大限{name_at(dl, b)}、本命{p.name}" if dl is not None else f"疊本命{p.name}"),
            note=f"宮內：{stars}" + (f"；{bn}" if bn else "") + no_dx, how=_HOW_OVERLAY))
    fly = []
    for s, h in zip(Z.sihua_for(ys, variant), Z.HUA_NAMES):
        fly.append(f"{s}{h}入{where(star_branch[s])}" if s in star_branch else f"{s}{h}（盤上找不到這顆星）")
    from fortune.ziwei import feixing as _FX
    feiji, hit = _FX.overlay_feiji(c, cur, year, variant)
    out.append(Fact(id=f"ziwei.overlay.{year}.sihua", group="疊宮", label=f"{year} 流年四化飛入（{ys}干）", value="；".join(fly),
                    note="每一化寫出落在流年、大限、本命各是哪一宮；" + hit + no_dx, how=_HOW_OVERLAY))
    out.append(Fact(id=f"ziwei.overlay.{year}.feiji", group="疊宮", label=f"{year} 流年各宮宮干飛忌", value=feiji,
                    note="流年各宮沿用本命宮干；飛忌落點寫成流年＝大限＝本命" + no_dx, how=_FX.HOW))
    return out


_HOW_ZW_LIUYUE = {
    "doujun": ("流月（斗君法）：從流年命宮起正月，逆數到出生農曆月，再從那一宮起子時、順數到出生時辰，得到「斗君」＝流年正月的流月命宮；"
               "之後每個月順行一宮。流月天干用五虎遁從流年天干起（月支從寅月起），流月四化依流月天干。農曆月的國曆日期由萬年曆換算。"),
    "month_branch": ("流月（月建法）：流月命宮直接放在當月月支那一宮（正月寅、二月卯…臘月丑），每個人都一樣。"
                     "流月天干用五虎遁從流年天干起，流月四化依流月天干。農曆月的國曆日期由萬年曆換算。"),
}
_LUNAR_MONTH = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "臘月"]


def _lunar_month_ranges(year: int, leap_rule: str) -> dict[int, list[tuple[date, date]]]:
    """農曆 year 年的十二個月 → 國曆日期區間（含首日、含末日）。閏月依紫微的閏月設定：上半歸本月下半歸次月｜全算本月｜全算次月。"""
    from datetime import timedelta
    from lunardate import LunarDate
    leap = LunarDate.leap_month_for_year(year)
    seq = []                                              # (月, 是否閏月, 首日)
    for m in range(1, 13):
        seq.append((m, False, LunarDate(year, m, 1).to_solar_date()))
        if m == leap:
            seq.append((m, True, LunarDate(year, m, 1, True).to_solar_date()))
    nxt = LunarDate(year + 1, 1, 1).to_solar_date()
    out: dict[int, list[tuple[date, date]]] = {m: [] for m in range(1, 13)}
    for i, (m, is_leap, start) in enumerate(seq):
        end = (seq[i + 1][2] if i + 1 < len(seq) else nxt) - timedelta(days=1)
        if not is_leap:
            out[m].append((start, end))
            continue
        to = min(m + 1, 12)
        if leap_rule == "same":
            out[m].append((start, end))
        elif leap_rule == "next":
            out[to].insert(0, (start, end))
        else:                                             # split：閏月初一到十五歸本月，十六以後歸次月
            mid = start + timedelta(days=14)
            out[m].append((start, mid))
            out[to].insert(0, (mid + timedelta(days=1), end))
    return out


def _ziwei_doujun(c, year: int, rules) -> int:
    """農曆 year 年正月的流月命宮（地支 index）：斗君法＝流年命宮起正月逆數到生月、再起子時順數到生時；月建法＝寅。"""
    from fortune.ziwei import engine as Z
    if rules.liuyue_method != "doujun":
        return 2
    yb = (year - 4) % 12
    return (yb - (int(c.lunar["month"]) - 1) + Z.BRANCHES.index(c.hour_branch)) % 12


_HOW_ZW_STEM = {"jieqi": "（本流派：流月天干改照農民曆月柱，以節氣那天換干，流月命宮仍照農曆月。）",
                "lunar_month": ""}


def _ziwei_liuyue_facts(c, cur, year: int, rules, today: date, tz=None) -> list[Fact]:
    """紫微流月（今年農曆十二個月）：流月命宮疊流年、大限、本命，流月四化飛入的三層宮位，國曆起訖日期。"""
    from lunardate import LunarDate
    from fortune.ziwei import engine as Z
    ys, yb = (year - 4) % 10, (year - 4) % 12
    name_at = lambda life, b: Z.PALACE_NAMES[(life - b) % 12]   # noqa: E731
    dl = Z.BRANCHES.index(cur.branch) if cur else None
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_branch = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}

    def where(b: int) -> str:                      # 流月組只疊三層：流月、流年、大限（不接本命）
        return f"流年{name_at(yb, b)}" + (f"＝大限{name_at(dl, b)}" if dl is not None else "")

    doujun = _ziwei_doujun(c, year, rules)
    if rules.liuyue_method == "doujun":
        birth_month = int(c.lunar["month"])
        start_note = f"斗君在{Z.BRANCHES[doujun]}（{where(doujun)}）：流年命宮{Z.BRANCHES[yb]}起正月逆數到生月{birth_month}月，再起子時順數到{c.hour_branch}時"
    else:
        start_note = "月建法：流月命宮在當月月支宮（正月寅宮起）"
    yin_stem = (2 + 2 * (ys % 5)) % 10                     # 五虎遁：流年天干 → 正月（寅月）天干
    ranges = _lunar_month_ranges(year, rules.leap_month)
    leap = LunarDate.leap_month_for_year(year)
    no_dx = "" if cur else "（大限資料不足，只疊流年、本命）"
    out = [Fact(id=f"ziwei.liuyue.{year}.start", group="流月", label=f"{year} 流月起點",
                value=f"{'斗君法' if rules.liuyue_method == 'doujun' else '月建法'}・正月流月命宮在{Z.BRANCHES[doujun]}",
                note=start_note + (f"；今年有閏{_LUNAR_MONTH[leap - 1]}，依閏月設定分配日期" if leap else "") + no_dx,
                how=_HOW_ZW_LIUYUE[rules.liuyue_method])]
    tz = tz or timezone(timedelta(hours=8))
    for n in range(1, 13):
        b = (doujun + n - 1) % 12
        segs = ziwei_liuyue_segments(year, n, rules, tz) if rules.liuyue_stem == "jieqi" else \
            [(a, e, Z.STEMS[(yin_stem + n - 1) % 10], Z.BRANCHES[(n + 1) % 12]) for a, e in ranges[n]]

        def fly(stem: str) -> str:
            return "、".join(f"{s}{h}入{where(star_branch[s])}" if s in star_branch else f"{s}{h}（盤上找不到這顆星）"
                            for s, h in zip(Z.sihua_for(stem, rules.sihua_variant), Z.HUA_NAMES))
        rs = ranges[n]
        dates = "、".join(f"{a:%Y/%m/%d}–{e:%m/%d}" for a, e in rs)
        now = any(a <= today <= e for a, e in rs)
        pillars = list(dict.fromkeys(f"{s}{br}" for _, _, s, br in segs))
        if len(pillars) == 1:
            hua = f"流月四化（{segs[0][2]}干）：{fly(segs[0][2])}"
        else:                                          # 節氣落在這個農曆月中間：分段列流月四化
            hua = "流月天干照農民曆月柱，月中換干，分段：" + "；".join(
                f"國曆 {a:%m/%d}–{e:%m/%d}（{s}{br}）流月四化：{fly(s)}" for a, e, s, br in segs)
        out.append(Fact(
            id=f"ziwei.liuyue.{year}.{n:02d}", group="流月", label=f"{year} 流年・農曆{_LUNAR_MONTH[n - 1]}（{'→'.join(pillars)}）",
            value=f"流月命宮在{Z.BRANCHES[b]}＝{where(b)}",
            note=f"國曆 {dates}；宮內主星 {'、'.join(natal_at[b].major) or '空宮'}；{hua}" + ("・本月" if now else ""),
            how=_HOW_ZW_LIUYUE[rules.liuyue_method] + _HOW_ZW_STEM[rules.liuyue_stem]))
    return out


_HOW_LIUYUE = ("流月以「節」換月（立春寅月、驚蟄卯月…小寒丑月），月干用五虎遁從流年天干起；十神以流月天干與地支本氣對日主；"
               "與本命四柱、當時大運、流年的合沖刑害由程式比對（天干五合／相沖、地支六合／六沖／相刑／六害／相破／暗合）。"
               "綜合判定（程式，2026-12-15）：從 0 分起，五行干支都喜用 +2、一個喜用 0、都不是 −2；沖日支 −2，和日柱天剋地沖再 −1；"
               "沖月、年、時支各 −1；和本命刑、害各 −1；和日支六合、三合化出喜用 +1、非喜用 −1；沖大運 −1；沖流年 −1。"
               "總分 +1 以上較順、−3 以下要留意、其他平。權重依一般八字通論訂。")
_MONTH_NO = "正二三四五六七八九十冬臘"


def _wuhu_month_stem(year: int, idx: int) -> str:
    """五虎遁：year 年天干起寅月，第 idx 個月（0＝寅月／正月）的天干。"""
    from fortune.ziwei.engine import STEMS
    return STEMS[((2 + 2 * ((year - 4) % 10 % 5)) + idx) % 10]


def jie_month_pillar(d: date, tz) -> tuple[str, str]:
    """農民曆月柱（以「節」換月）：回 (天干, 地支)。和八字流月同一個判法：以當天中午落在哪個節月為準。"""
    from fortune.ziwei.engine import BRANCHES
    noon = datetime.combine(d, datetime.min.time().replace(hour=12), tzinfo=tz)
    for y in (d.year, d.year - 1):
        st = _bazi_month_starts(y, tz)
        if st[0] <= noon < st[12]:
            i = max(k for k in range(12) if st[k] <= noon)
            return _wuhu_month_stem(y, i), BRANCHES[(i + 2) % 12]
    raise ValueError(f"找不到 {d} 的節月")


def ziwei_liuyue_segments(year: int, n: int, rules, tz) -> list[tuple[date, date, str, str]]:
    """紫微流年 year 農曆 n 月的國曆日期，依流月天干分段：[(起, 訖, 天干, 月支)]。
    lunar_month：整月同一干（五虎遁）；jieqi：照農民曆月柱，節氣那天換干，一個農曆月可能分兩段。"""
    from fortune.ziwei.engine import BRANCHES
    out: list[tuple[date, date, str, str]] = []
    for a, e in _lunar_month_ranges(year, rules.leap_month)[n]:
        if rules.liuyue_stem == "lunar_month":
            out.append((a, e, _wuhu_month_stem(year, n - 1), BRANCHES[(n + 1) % 12]))
            continue
        d = a
        while d <= e:
            stem, br = jie_month_pillar(d, tz)
            if out and out[-1][2] == stem and out[-1][3] == br and out[-1][1] == d - timedelta(days=1):
                out[-1] = (out[-1][0], d, stem, br)
            else:
                out.append((d, d, stem, br))
            d += timedelta(days=1)
    return out


@functools.lru_cache(maxsize=256)
def _bazi_month_starts(year: int, tz) -> tuple[datetime, ...]:
    """八字 year 年（立春起）十二個節月的起點，最後再加下一年立春：共 13 個時刻（有快取，回 tuple 不可改）。"""
    from fortune.calendar.solar_terms import term_time
    order = ["立春", "驚蟄", "清明", "立夏", "芒種", "小暑", "立秋", "白露", "寒露", "立冬", "大雪", "小寒"]
    return tuple([term_time(year + (1 if t == "小寒" else 0), t, tz) for t in order] + [term_time(year + 1, "立春", tz)])


def _bazi_liuyue_facts(c, birth: BirthInput, year: int, favourable: list[str], today: date) -> list[Fact]:
    """今年（八字年，立春起）十二個流月：干支、十神、起訖日期、對喜用、與本命四柱的合沖。"""
    from fortune.bazi import engine as E
    from fortune.bazi import extras as X
    from fortune.calendar.solar_terms import term_time
    fav = set(favourable)
    natal = [(k, c.pillars[key].stem, c.pillars[key].branch) for k, key in (("年", "year"), ("月", "month"), ("日", "day"), ("時", "hour"))
             if key in c.pillars]
    from fortune.bazi import month_grade as MG
    months = X.liuyue(year, c.day_master)
    starts = _bazi_month_starts(year, birth.tz)
    ln = E.liunian(year, c.day_master)
    out = []
    for i, m in enumerate(months):
        s, b = m["gz"][0], m["gz"][1]
        se, be = E.STEM_ELEM[E.STEMS.index(s)], E.BRANCH_ELEM[E.BRANCHES.index(b)]
        tone = MG.element_tone(s, b, fav)
        start, end = starts[i], starts[i + 1]
        mid = (start + (end - start) / 2).date()
        dy = next((d for d in reversed(c.dayun or []) if date.fromisoformat(d["start_date"]) <= mid), None)
        rel = [r["text"] for r in X.relations(natal + ([("大運", dy["gz"][0], dy["gz"][1])] if dy else [])
                                              + [("流年", ln["stem"], ln["branch"]), ("流月", s, b)]) if "流月" in r["pillars"]]
        g, score, why = MG.grade(s, b, fav, natal, (dy["gz"][0], dy["gz"][1]) if dy else None, (ln["stem"], ln["branch"]))
        now = start.date() <= today < end.date()
        out.append(Fact(
            id=f"bazi.liuyue.{year}.{i + 1:02d}", group="流月", label=f"{year} 流年・{_MONTH_NO[i]}月（{b}月）",
            value=f"{m['gz']}・{m['stem_god']}/{m['branch_god']}",
            note=(f"{start:%Y/%m/%d}–{end:%m/%d}（{m['term']}起）；流月五行 {se}{be}，對喜用 {'、'.join(favourable)} 而言：{tone}"
                  f"；與本命、大運、流年：{'、'.join(rel) if rel else '無合沖'}"
                  f"；綜合判定：{g}（{MG._sign(score)}：{'、'.join(why)}）" + ("・本月" if now else "")),
            how=_HOW_LIUYUE,
        ))
    return out


_HOW_ZW_LIURI = ("流日（文墨天機的取法；只疊流日、流月、流年三層）：以當月的流月命宮為農曆初一，之後順行一日一宮（初二下一宮…），得到流日命宮；"
                 "流日天干照萬年曆的日干支，流日四化依流日天干。閏月依紫微的閏月設定先決定歸哪一個流月，日數照農曆的日。")
_LUNAR_DAY = ["初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
              "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
              "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十"]


def lunar_text(day: date) -> str:
    """國曆日期 → 「農曆丙午年二月初八」這樣的字（閏月寫「閏」）。"""
    from lunardate import LunarDate
    from fortune.ziwei import engine as Z
    ld = LunarDate.from_solar_date(day.year, day.month, day.day)
    gz = Z.STEMS[(ld.year - 4) % 10] + Z.BRANCHES[(ld.year - 4) % 12]
    return f"農曆{gz}年{'閏' if getattr(ld, 'is_leap_month', False) else ''}{_LUNAR_MONTH[ld.month - 1]}{_LUNAR_DAY[ld.day - 1]}"


def ziwei_month_of(day: date, leap_rule: str) -> tuple[int, int]:
    """國曆日期 → (農曆年, 歸屬的流月 1–12)；閏月依閏月設定分配。"""
    from lunardate import LunarDate
    ly = LunarDate.from_solar_date(day.year, day.month, day.day).year
    for n, rs in _lunar_month_ranges(ly, leap_rule).items():
        if any(a <= day <= e for a, e in rs):
            return ly, n
    raise ValueError(f"{day} 找不到所屬的農曆月")              # 不會發生：十二個月涵蓋整個農曆年


def ziwei_liuri_facts(birth: BirthInput, day: date, school=None) -> list[Fact]:
    """紫微流日（文墨天機取法）：流日命宮疊流月、流年、大限、本命，流日四化飛入的各層宮位。無時辰丟 NeedsBirthTime。"""
    from lunardate import LunarDate
    from fortune.bazi import engine as E
    from fortune.school import resolve as _resolve_school
    from fortune.ziwei import engine as Z
    school = school or _resolve_school()
    rules = school.ziwei
    c = Z.cast(birth, school=school)
    ly, n = ziwei_month_of(day, rules.leap_month)
    lday = LunarDate.from_solar_date(day.year, day.month, day.day).day
    yb = (ly - 4) % 12
    mb = (_ziwei_doujun(c, ly, rules) + n - 1) % 12          # 流月命宮
    db = (mb + lday - 1) % 12                                  # 流日命宮：流月命宮起初一，順行一日一宮
    dp = E.day_pillar_of(datetime.combine(day, datetime.min.time()))
    name_at = lambda life, b: Z.PALACE_NAMES[(life - b) % 12]   # noqa: E731
    natal_at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    star_branch = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}

    def where(b: int) -> str:                      # 流日組只疊三層：流日、流月、流年
        return f"流月{name_at(mb, b)}＝流年{name_at(yb, b)}"

    fly = "、".join(f"{s}{h}入{where(star_branch[s])}" if s in star_branch else f"{s}{h}（盤上找不到這顆星）"
                   for s, h in zip(Z.sihua_for(dp.stem, rules.sihua_variant), Z.HUA_NAMES))
    p = natal_at[db]
    stars = "、".join(p.major + p.lucky + p.unlucky) or "空宮"
    return [Fact(
        id=f"ziwei.liuri.{day.isoformat()}", group="流日",
        label=f"{day:%Y/%m/%d} 流日（{lunar_text(day)}・{dp.gz}日）",
        value=f"流日命宮在{Z.BRANCHES[db]}＝{where(db)}",
        note=(f"屬 {ly} 流年農曆{_LUNAR_MONTH[n - 1]}，流月命宮在{Z.BRANCHES[mb]}，初一起算順行到{_LUNAR_DAY[lday - 1]}；"
              f"宮內 {stars}；流日四化（{dp.stem}干）：{fly}"),
        how=_HOW_ZW_LIURI)]


_HOW_BZ_LIURI = ("流日＝萬年曆那一天的日柱干支（2000-01-07＝甲子日起算）；十神以流日天干與地支本氣對日主；"
                 "所在流月以「節」換月；合沖刑害由程式比對本命四柱、當時大運、流年、流月與流日。"
                 "綜合判定（程式，2026-12-15）：和流月同一套加減分（五行喜忌、沖刑害合本命、沖大運、沖流年），另外沖當月流月 −1；"
                 "總分 +1 以上較順、−3 以下要留意、其他平。")


def bazi_month_of(day: date, tz) -> tuple[int, int, datetime, datetime]:
    """國曆日期 → (八字年, 第幾個節月 1–12, 起點, 下一節)。以當天中午判斷。"""
    noon = datetime.combine(day, datetime.min.time().replace(hour=12), tzinfo=tz)
    for y in (day.year - 1, day.year):
        st = _bazi_month_starts(y, tz)
        for i in range(12):
            if st[i] <= noon < st[i + 1]:
                return y, i + 1, st[i], st[i + 1]
    raise ValueError(f"{day} 找不到所屬的節月")


def bazi_liuri_facts(birth: BirthInput, day: date, school=None) -> list[Fact]:
    """八字流日：那一天的日柱干支、十神、對喜用，以及與本命、大運、流年、流月的合沖。"""
    from fortune.bazi import engine as E
    from fortune.bazi import extras as X
    from fortune.school import resolve as _resolve_school
    school = school or _resolve_school()
    c = E.cast(birth, school=school)
    dm = c.day_master
    fav = list(c.strength.get("favourable", []))
    dp = E.day_pillar_of(datetime.combine(day, datetime.min.time()))
    by, mi, _, _ = bazi_month_of(day, birth.tz)
    mgz = X.liuyue(by, dm)[mi - 1]["gz"]
    ln = E.liunian(by, dm)
    slots = [(k, c.pillars[key].stem, c.pillars[key].branch) for k, key in (("年", "year"), ("月", "month"), ("日", "day"), ("時", "hour"))
             if key in c.pillars]
    dy = next((d for d in c.dayun if date.fromisoformat(d["start_date"]) <= day
               < date.fromisoformat(d["start_date"]).replace(year=date.fromisoformat(d["start_date"]).year + 10)), None)
    if dy:
        slots.append(("大運", dy["gz"][0], dy["gz"][1]))
    slots += [("流年", ln["stem"], ln["branch"]), ("流月", mgz[0], mgz[1]), ("流日", dp.stem, dp.branch)]
    rel = [r["text"] for r in X.relations(slots) if "流日" in r["pillars"]]
    from fortune.bazi import month_grade as MG
    se, be = E.STEM_ELEM[E.STEMS.index(dp.stem)], E.BRANCH_ELEM[E.BRANCHES.index(dp.branch)]
    tone = MG.element_tone(dp.stem, dp.branch, set(fav))
    natal4 = [(k, c.pillars[key].stem, c.pillars[key].branch) for k, key in (("年", "year"), ("月", "month"), ("日", "day"), ("時", "hour"))
              if key in c.pillars]
    g, score, why = MG.grade(dp.stem, dp.branch, set(fav), natal4, (dy["gz"][0], dy["gz"][1]) if dy else None,
                             (ln["stem"], ln["branch"]), (mgz[0], mgz[1]), me="流日")
    sg, bg = E.ten_god(dm, dp.stem), E.ten_god(dm, E.HIDDEN_STEMS[dp.branch][0])
    return [Fact(
        id=f"bazi.liuri.{day.isoformat()}", group="流日", label=f"{day:%Y/%m/%d} 流日（{dp.gz}日）",
        value=f"{dp.gz}・{sg}/{bg}",
        note=(f"屬 {by} 流年（{ln['gz']}）{_MONTH_NO[mi - 1]}月（{mgz}）" + (f"、大運 {dy['gz']}" if dy else "")
              + f"；流日五行 {se}{be}，對喜用 {'、'.join(fav)} 而言：{tone}；與本命、大運、流年、流月：{'、'.join(rel) if rel else '無合沖'}"
              + f"；綜合判定：{g}（{MG._sign(score)}：{'、'.join(why)}）"),
        how=_HOW_BZ_LIURI)]


QUESTION_SYSTEMS = ("meihua", "xiaoliuren", "liuren", "zizhan")   # 紫占 2026-12-17


class QuestionDivinationOnly(ValueError):
    """問事只能用占事的系統起卦（梅花、小六壬、大六壬、紫占）。"""
    code = "question_divination_only"

    def __init__(self, system: str = ""):
        super().__init__("問事只能用梅花易數、小六壬、大六壬、紫占起卦；八字、紫微等是看一個人的命盤")
        self.system = system


def cast(system: str, birth: BirthInput, *, school=None, school_name: str | None = None,
         overrides: dict[str, Any] | None = None, with_alternatives: bool = True, **kw) -> ChartData:
    """school（School 物件）或 school_name＋overrides 擇一；預設會附上「換一派會得到什麼」。"""
    from fortune.school import resolve as _resolve_school
    school = school or _resolve_school(school_name, overrides)
    birth = birth.with_geo()
    if system not in _CHART_FN:
        raise KeyError(f"未知系統：{system}（有 bazi / ziwei / meihua / xiaoliuren / liuren）")
    if birth.is_company and system not in COMPANY_SYSTEMS:
        raise CompanyBaziOnly(system)
    if birth.is_question and system not in QUESTION_SYSTEMS:
        raise QuestionDivinationOnly(system)
    chart = _CHART_FN[system](birth, school=school, **kw)
    if with_alternatives:
        _attach_alternatives(chart, birth, kw.get("today") or date.today(), school, kw.get("years_ahead", 2))
    return chart


# ---------------------------------------------------------------- 小六壬 → ChartData（12-2 加映）
# 查表型：每一步（起課時刻、時辰、農曆月日、月上、日上、時上）都是一條有 id 的事實，note 寫出這一步怎麼數的。
_HOW_XLR = {
    "moment": "小六壬是占事的術數：用哪個時刻起課，就看那一刻。填生辰就是以生辰起課；問事請填問事當下的日期時間。",
    "hour": "時辰：23–1 點子、1–3 點丑……21–23 點亥；子算第 1 位、亥算第 12 位。用真太陽時還是手錶時間，跟八字時柱同一個流派開關（bazi.true_solar_time），日光節約時間先扣回。",
    "lunar": "公曆換農曆查農曆表（lunardate，與紫微同一個來源）。小六壬只用農曆月和日，年不入課；閏月按本月數（閏二月當二月）。",
    "month": "月上：從大安起正月，順著六宮（大安、留連、速喜、赤口、小吉、空亡）數到農曆月；第七位又回到大安，所以只看 (月−1)÷6 的餘數。",
    "day": "日上：從月上那一宮起初一，順數到農曆日；只看 (日−1)÷6 的餘數。",
    "hour_step": "時上：從日上那一宮起子時，順數到時辰；只看 (時辰序−1)÷6 的餘數。時上那一宮就是這一課。",
    "result": "查六宮表：大安、速喜、小吉為吉，留連、赤口、空亡為凶；五行、方位、六神、斷語在同一張表（fortune/xiaoliuren/engine.py 的 PALACES）。",
    "path": "課程解讀規則（不是起課規則）：月上看起頭、日上看經過、時上看結果；三宮皆吉、三宮皆凶，或吉凶互見。",
    "advice": "課程依六宮斷語整理的宜忌，一宮一條，查 PALACES 表的 advice 欄。",
}


def xiaoliuren_chart(birth: BirthInput, *, today: date | None = None, years_ahead: int = 2, school=None, _no_alt: bool = False) -> ChartData:
    from fortune.school import resolve as _resolve_school
    from fortune.xiaoliuren import engine as XL

    school = school or _resolve_school()
    c = XL.cast(birth, school=school)
    lunar = c.lunar
    facts: list[Fact] = []
    when = birth.birth_date.isoformat() + (f" {birth.shichen_label}" if birth.shichen else f" {birth.birth_time.strftime('%H:%M')}" if birth.birth_time else "（時辰不明）")
    facts.append(Fact(id="xiaoliuren.moment", group="起課", label="起課時刻", value=when + (f"・{birth.place}" if birth.place else ""),
                      note="以輸入的日期時間起課：填生辰就是以生辰起課，問事請填問事當下", how=_HOW_XLR["moment"]))
    if c.hour_branch:
        t = c.hour_time.strftime("%H:%M")
        src = (f"依輸入的時辰 {birth.shichen_label}，未換算真太陽時" if birth.shichen else f"真太陽時 {t}（手錶 {birth.birth_time.strftime('%H:%M')}，修正 {c.correction_min:+.1f} 分）" if c.hour_source == "真太陽時"
               else f"手錶時間 {t}")
        facts.append(Fact(id="xiaoliuren.hour", group="起課", label="時辰", value=f"{c.hour_branch}時（第 {c.hour_index} 位）",
                          note=src + (f"；{c.late_zi}" if c.late_zi else ""), how=_HOW_XLR["hour"]))
    else:
        facts.append(Fact(id="xiaoliuren.hour", group="起課", label="時辰", value="資料不足（時辰不明）", how=_HOW_XLR["hour"]))
    lnote = f"農曆{lunar['year_gz']}年（{lunar['year']}）{lunar['text']}"
    if lunar["date"] != birth.birth_date.isoformat():
        lnote += f"；依 {lunar['date']} 換算（{'晚子時算隔日' if c.late_zi and 'next_day' == school.xiaoliuren.late_zi else '真太陽時跨日'}）"
    facts.append(Fact(id="xiaoliuren.lunar", group="起課", label="農曆月日", value=lunar["text"],
                      note=lnote + (f"；{lunar['note']}" if lunar["note"] else ""), how=_HOW_XLR["lunar"]))
    for s in c.steps:
        start = XL.PALACES[s.start].name
        if s.key == "month":
            note = "大安起正月順數：" + "、".join(f"{XL.LUNAR_MONTHS[i]}月{XL.PALACES[i % 6].name}" for i in range(s.count))
        elif s.key == "day":
            k, r = divmod(s.count - 1, 6)
            note = (f"從月上「{start}」起初一，初一就落在「{start}」" if s.count == 1 else
                    f"從月上「{start}」起初一，順數到{s.unit}：往後 {s.count - 1} 步，{s.count - 1}÷6 餘 {r}，"
                    + ("→".join(s.walk()) if r else f"繞{'一二三四五'[k - 1]}圈回到「{start}」"))
        else:
            note = f"從日上「{start}」起子時順數到{s.unit}（第 {s.count} 位）：" + "、".join(
                f"{b}{XL.PALACES[(s.start + i) % 6].name}" for i, b in enumerate(XL.BRANCHES[:s.count]))
        facts.append(Fact(id=f"xiaoliuren.step.{s.key}", group="起課", label=s.label, value=s.palace.name, note=note,
                          how=_HOW_XLR["hour_step" if s.key == "hour" else s.key]))
    if not c.hour_branch:
        facts.append(Fact(id="xiaoliuren.step.hour", group="起課", label="時上", value="資料不足（時辰不明）",
                          note="時辰不明不猜；十二個時辰各落哪一宮見「十二時辰候選」", how=_HOW_XLR["hour_step"]))
    r = c.result
    if r:
        facts.append(Fact(id="xiaoliuren.result", group="課", label="本課（時上落宮）", value=f"{r.name}（{r.luck}）",
                          note=f"五行{r.element}、方位{r.direction}、六神{r.god}；{r.omen}：{r.meaning}", how=_HOW_XLR["result"]))
    else:
        facts.append(Fact(id="xiaoliuren.result", group="課", label="本課（時上落宮）", value="資料不足（時辰不明）",
                          note="時上不猜，沒有落宮就不判吉凶", how=_HOW_XLR["result"]))
    pattern = XL.path_pattern(c.path) if r else "時上待定"
    facts.append(Fact(id="xiaoliuren.path", group="課", label="三宮走勢", value="→".join(p.name for p in c.path) + ("" if r else "→？") + f"（{pattern}）",
                      note="、".join(f"{s.label}{s.palace.name}（{s.palace.luck}）" for s in c.steps) + ("" if r else "、時上資料不足"),
                      how=_HOW_XLR["path"]))
    facts.append(Fact(id="xiaoliuren.advice", group="課", label="宜忌", value=r.advice if r else "資料不足（時辰不明）",
                      note=f"依時上{r.name}的斷語「{r.meaning}」整理" if r else "", how=_HOW_XLR["advice"]))
    if c.candidates:
        facts.append(Fact(id="xiaoliuren.candidates", group="課", label="十二時辰候選", value="、".join(f"{x['branch']}{x['palace']}" for x in c.candidates),
                          note=f"從日上「{c.steps[1].palace.name}」起子時，每六個時辰繞一圈；請對照實際時辰，不硬猜", how=_HOW_XLR["hour_step"]))

    payload = {
        "palaces": [{"name": p.name, "id": p.id, "element": p.element, "direction": p.direction, "luck": p.luck, "god": p.god,
                     "omen": p.omen, "meaning": p.meaning, "advice": p.advice} for p in XL.PALACES],
        "lunar": lunar,
        "hour": ({"branch": c.hour_branch, "index": c.hour_index, "time": c.hour_time.strftime("%H:%M"), "source": c.hour_source,
                  "correction_min": c.correction_min} if c.hour_branch else None),
        "steps": [{"key": s.key, "label": s.label, "unit": s.unit, "count": s.count, "from": XL.PALACES[s.start].name,
                   "palace": s.palace.name, "luck": s.palace.luck, "index": s.land} for s in c.steps],
        "result": r.name if r else None, "luck": r.luck if r else None, "pattern": pattern if r else None,
        "candidates": c.candidates or None,
    }
    info = _school_info(school, "xiaoliuren")
    info["settings"]["xiaoliuren"] = school.xiaoliuren.model_dump()
    return ChartData(system="xiaoliuren", system_zh="小六壬", subject=birth.label(), birth=birth.model_dump(mode="json"),
                     cast_at=datetime.now(), facts=facts, payload=payload, warnings=c.warnings, missing=c.missing, school=info)


_SWITCHES["xiaoliuren"] = [("xiaoliuren", "late_zi"), ("bazi", "true_solar_time")]


def _zizhan_chart(birth: BirthInput, **kw) -> ChartData:
    from fortune.ziwei.zizhan import zizhan_chart
    return zizhan_chart(birth, **kw)


# 紫占（2026-12-17）：問事當下的時間排一張紫微盤，只看占盤一層（fortune/ziwei/zizhan.py）；流派開關同紫微
_CHART_FN["zizhan"] = _zizhan_chart
_SWITCHES["zizhan"] = _SWITCHES["ziwei"]
_CHART_FN["xiaoliuren"] = xiaoliuren_chart
