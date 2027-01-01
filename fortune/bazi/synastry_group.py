"""多人合盤（使用者 2027-01-01 同意的計畫）：3–5 人，程式先算（免費），AI 整體互動選用。

- 人名不送伺服器：前端把每個人換成「成員A」「成員B」…代號，結果回來再換回名字。
- flows：每個人的生年化祿、化權、化科、化忌飛進其他每個人本命哪一宮（北派飛化，同兩人合盤 compare_ziwei 第 2 項），附星曜特性。
- pairs：每一對的比對項目（八字 compare ＋紫微 compare_ziwei），和兩人合盤看到的一樣；不打分數、不排名、不判合不合。
- AI（group_reading）：一次呼叫，只送飛化表，寫四段：整體互動、照顧者與凝聚的人、要多磨合的幾對、相處建議。
"""
from __future__ import annotations

import re
from datetime import date
from itertools import combinations
from typing import Any

from fortune.birth import BirthInput

GROUP_SECTIONS = ("整體互動", "照顧者與凝聚的人", "要多磨合的幾對", "相處建議")
HUAS = ("化祿", "化權", "化科", "化忌")


def _charts(people: list[tuple[str, BirthInput]], today: date | None, school):
    from fortune.chart import bazi_chart, ziwei_chart
    out = []
    for label, b in people:
        b = b.model_copy(update={"name": label})
        bz = bazi_chart(b, today=today, school=school)
        try:
            zw = ziwei_chart(b, today=today, school=school)
        except Exception:  # noqa: BLE001 — 缺時辰：這個人沒有紫微盤
            zw = None
        out.append((label, bz, zw))
    return out


def group(people: list[tuple[str, BirthInput]], *, today: date | None = None, school=None, relation: str = "family") -> dict[str, Any]:
    from fortune.bazi.synastry import compare, compare_ziwei
    from fortune.ziwei import star_traits as ST
    charts = _charts(people, today, school)
    members = [{"label": lb, "has_ziwei": zw is not None} for lb, _, zw in charts]
    flows: list[dict[str, Any]] = []
    for (ga, _, gz), (ra, _, rz) in ((g, r) for g in charts for r in charts if g[0] != r[0]):
        if gz is None or rz is None:
            continue
        for hua in HUAS:
            f = gz.fact(f"ziwei.hua.{hua}")
            if not f:
                continue
            star = f.value.split("（")[0]
            p = next((p for p in rz.payload["palaces"] if star in p["major"] + p["lucky"] + p["other"]), None)
            if not p:
                continue
            flows.append({"giver": ga, "receiver": ra, "hua": hua, "star": star, "palace": p["name"], "trait": ST.phrase(star, hua)})
    pairs = []
    for (la, ba, za), (lb, bb, zb) in combinations(charts, 2):
        items = [i.model_dump() for i in compare(ba, bb)]
        zitems = [i.model_dump() for i in compare_ziwei(za, zb)] if za is not None and zb is not None else []
        pairs.append({"a": la, "b": lb, "items": items, "ziwei_items": zitems})
    return {"relation": relation, "members": members, "flows": flows, "pairs": pairs}


def flow_lines(g: dict[str, Any]) -> list[str]:
    return [f"{f['giver']}的生年{f['hua']}（{f['star']}）飛入{f['receiver']}的本命{f['palace']}" + (f"；星曜：{f['trait']}" if f.get("trait") else "")
            for f in g["flows"]]


def group_reading(g: dict[str, Any]) -> Any:
    """AI 整體互動（一次呼叫）；回傳 (文字, LLMResult)。"""
    from fortune.bazi.synastry import FEIHUA_RULE, RELATION_RULE, RELATION_ZH, SYN_STAR_RULE
    from fortune.config import get_settings
    from fortune.reading import llm
    from fortune.reading.persona import load_persona
    persona = load_persona()
    rel = g.get("relation") or "family"
    labels = "、".join(m["label"] for m in g["members"])
    no_zw = [m["label"] for m in g["members"] if not m["has_ziwei"]]
    secs = "、".join(f"「{t}」" for t in GROUP_SECTIONS)
    avoid = persona.avoid({"醫療": "醫療", "投資": "投資", "法律": "法律", "生死": "生死"})
    sysmsg = (f"你是命理師「{persona.name}」。{persona.style}\n"
              "只根據下面列出的多人飛化表說話，不可自行推算干支、星曜或宮位；"
              f"不談{avoid}；不用「保證」「一定」。\n"
              "- 這是多人合盤：看這群人之間的互動。不判合不合、不打分數、不排名、不說誰好誰壞；只說誰在照顧誰、誰讓誰牽掛或有壓力、哪裡容易契合、哪裡要磨合、可以怎麼做。\n"
              "- 缺點和摩擦直接說清楚是哪兩個人、在什麼事上、什麼情況下會出現，不委婉。\n"
              "- 內文用生活化的話寫，不寫干支、十神、星曜、宮位這類術語；人一律用代號稱呼（成員A、成員B…），照代號原樣寫。\n"
              + FEIHUA_RULE + SYN_STAR_RULE + RELATION_RULE.get(rel, RELATION_RULE["family"]) +
              f"- 這次的關係：{RELATION_ZH.get(rel, rel)}。\n"
              f"- 用繁體中文，分 {secs} 四段，順序固定；每段 150–300 字，段名單獨一行、後接全形冒號，段與段之間空一行。"
              "「照顧者與凝聚的人」寫收到最多化祿、化科的人與給出最多化祿的人各是誰、為什麼；「要多磨合的幾對」寫化忌、化權往來集中的兩三對。"
              "每段最後另起一行寫「依據：」，列出這段用到的飛化條目（照清單原文，用頓號分隔；沒有就寫「無」）。不要用 Markdown。")
    lines = flow_lines(g)
    user = (f"成員：{labels}" + (f"（{'、'.join(no_zw)} 沒有出生時辰，沒有飛化資料）" if no_zw else "") +
            "\n\n=== 飛化表（誰的生年四化飛進誰的哪一宮）===\n" + ("\n".join(f"- {x}" for x in lines) or "（沒有飛化資料）"))

    def fallback() -> str:
        return "（離線示範）\n" + "\n\n".join(f"{t}：\n" + ("；".join(lines[:6]) if i == 0 else "（離線示範，接上 AI 後才會寫這段）") + "\n依據：無"
                                          for i, t in enumerate(GROUP_SECTIONS))
    res = llm.complete(sysmsg, user, fallback=fallback, max_tokens=get_settings().reading_max_tokens)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", res.text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    pat = "|".join(GROUP_SECTIONS)
    text = re.sub(rf"(?<!\n)({pat})[：:]", r"\n\1：", text).strip()
    if res.truncated:
        text += "\n（AI 這次輸出達到長度上限被截斷，內容可能不完整，請再按一次。）"
    return text, res
