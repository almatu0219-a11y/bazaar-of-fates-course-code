"""太陽、太陰的廟旺利陷（本站標準：使用者提供的亮度表，2026-12）。

本流派只論太陽、太陰的亮度，其他星曜一律不算廟旺利陷（x-iztro 給的其他星亮度也不顯示、不給 AI）。
表上有兩說的三格（寅太陰、巳太陽、未太陰）以括號前的為準，另一說寫進說明。
"""
from __future__ import annotations

STARS = ("太陽", "太陰")
LEVELS = ("廟", "旺", "得", "利", "平", "陷")
BRIGHT = ("廟", "旺")          # 日月並明：都在廟或旺
DARK = ("陷",)                 # 日月反背：都落陷

# 地支 → (亮度, 另一說, 天象與狀態)
TABLE: dict[str, dict[str, tuple[str, str, str]]] = {
    "太陽": {
        "子": ("陷", "", "深夜子時，日沉海底，光熱盡失"),
        "丑": ("陷", "", "黎明前最黑暗，太陽無力"),
        "寅": ("旺", "", "旭日東昇，生氣勃發，漸入佳境"),
        "卯": ("廟", "", "日出扶桑，朝氣最盛，光芒萬丈"),
        "辰": ("旺", "", "朝陽普照，溫和有力，行事積極"),
        "巳": ("旺", "廟", "日近中天，光熱充足，主貴顯名"),
        "午": ("廟", "", "日麗中天，極盛之象，過剛易折"),
        "未": ("得", "", "午後太陽，光芒漸收，較午宮溫和"),
        "申": ("得", "", "夕陽西斜，雖有餘暉但後繼漸弱"),
        "酉": ("平", "", "日落西山，外強中乾，勞多獲少"),
        "戌": ("陷", "", "暮色全黑，日已西沉，奔波勞碌"),
        "亥": ("陷", "", "深夜無日，藏光於海，易感孤立"),
    },
    "太陰": {
        "子": ("廟", "", "深夜月朗，水澄桂萼，月華最盛"),
        "丑": ("廟", "", "夜深月明，光輝純粹，內斂深沉"),
        "寅": ("旺", "得", "黎明殘月，仍有餘輝，未全隱沒"),
        "卯": ("陷", "", "日出月隱，光華被奪，無力發揮"),
        "辰": ("陷", "", "上午白晝，月光不顯，易有勞碌"),
        "巳": ("陷", "", "日照強烈，太陰失輝，內心多慮"),
        "午": ("陷", "", "正午烈日，月星全隱，耗神費力"),
        "未": ("得", "平", "午後漸轉黃昏，月氣開始醞釀"),
        "申": ("利", "", "傍晚將至，月影初現，漸趨穩定"),
        "酉": ("旺", "", "月出東山，夜幕初垂，清輝漸起"),
        "戌": ("旺", "", "皓月當空，氣勢正盛，主富主藏"),
        "亥": ("廟", "", "月朗天門，水月相映，格局最清"),
    },
}

HOW = ("本流派只論太陽、太陰的廟旺利陷（依本站亮度表，按所在地支查），其他星曜不論亮度。"
       "日月並明＝命宮三方四正（命、財帛、官祿、遷移）見太陽、太陰且都在廟或旺；日月反背＝同樣範圍內兩顆都落陷。")


def level(star: str, branch: str) -> str:
    return TABLE[star][branch][0] if star in TABLE and branch in TABLE[star] else ""


def palace_brightness(branch: str, majors) -> dict[str, str]:
    """這一宮要畫在星名旁的亮度（只有太陽、太陰）。"""
    return {s: level(s, branch) for s in STARS if s in (majors or [])}


def _where(c, star):
    return next((p for p in c.palaces if star in p.major), None)


def brightness_facts(c) -> list:
    from fortune.chart import Fact
    out = []
    pos = {}
    for star in STARS:
        p = _where(c, star)
        if not p:
            continue
        lv, alt, desc = TABLE[star][p.branch]
        pos[star] = (p, lv)
        out.append(Fact(id=f"ziwei.bright.{star}", group="亮度", label=f"{star}亮度", value=f"{lv}（在{p.name}・{p.branch}）",
                        note=desc + (f"；另有一說為{alt}，本站以{lv}為準" if alt else ""), how=HOW))
    if len(pos) == 2:
        life = c.palace("命宮")
        idx = c.palaces.index(life)
        sfsz = {c.palaces[(idx + k) % 12].name for k in (0, 4, 6, 8)}          # 命、官祿、遷移、財帛
        inside = all(p.name in sfsz for p, _ in pos.values())
        lv = [lv for _, lv in pos.values()]
        where = "、".join(f"{s}{lv}在{p.name}" for s, (p, lv) in pos.items())
        if inside and all(x in BRIGHT for x in lv):
            out.append(Fact(id="ziwei.geju.日月並明", group="格局", label="格局（日月亮度）", value="日月並明（命宮三方四正）",
                            note=f"{where}，都在廟或旺；依本站太陽太陰亮度表判定", how=HOW))
        elif inside and all(x in DARK for x in lv):
            out.append(Fact(id="ziwei.geju.日月反背", group="格局", label="格局（日月亮度）", value="日月反背（命宮三方四正）",
                            note=f"{where}，都落陷；依本站太陽太陰亮度表判定", how=HOW))
    return out
