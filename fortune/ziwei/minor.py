"""紫微雜曜（2026-12 使用者要求「文墨天機裡的雜曜都要填入」）：通行起法，地支 index 子＝0…亥＝11。

- 只放在每宮的 minor（雜曜）一列，不進 other：健康提醒（使用者定版 V1.0）用到的星不受影響。
- 給 AI 的只有有知識卡的雜曜（CARD_STARS，使用者提供關鍵詞）；其他雜曜只畫在盤上。
- 已與 x-iztro（iztro 的 Rust 移植，MIT）逐格比對：python -m fortune.tools.oracle_check。
"""
from __future__ import annotations

# 盤上的排列順序（依起例：年干、年支、月、日、時、命身宮、固定宮）
ORDER = ["天官", "天福", "天廚", "截路", "空亡", "旬空",
         "天哭", "天虛", "龍池", "鳳閣", "孤辰", "寡宿", "蜚廉", "破碎", "華蓋", "咸池", "天德", "月德", "年解", "天空",
         "天刑", "天姚", "天巫", "天月", "陰煞", "解神",
         "三台", "八座", "恩光", "天貴", "台輔", "封誥", "天才", "天壽", "天傷", "天使"]
# 盤上與給 AI 的名稱：截路、空亡合稱「截空」（使用者 2026-12-11 指定；兩宮都標截空，陽支正截、陰支傍截）。
# 起法仍分兩顆算（和 x-iztro 逐格比對時換回截路／空亡）。
DISPLAY = {"截路": "截空", "空亡": "截空"}


def shown(names) -> list[str]:
    """雜曜名換成盤上名稱並去重（截路、空亡 → 截空）。"""
    return list(dict.fromkeys(DISPLAY.get(s, s) for s in names))


# 有知識卡、可以交給 AI 的雜曜（使用者 2026-12 提供關鍵詞與實務提醒）
CARD_STARS = ["天官", "天福", "孤辰", "寡宿", "蜚廉", "華蓋", "咸池", "天姚", "陰煞", "解神", "天刑",
              "台輔", "封誥", "破碎", "天哭", "天虛", "龍池", "鳳閣",        # 第二批（同月提供）
              "天空", "旬空", "截空"]                                          # 第三批（2026-12-11）

_STEM = "甲乙丙丁戊己庚辛壬癸"
_TIANGUAN = dict(zip(_STEM, (7, 4, 5, 2, 3, 9, 11, 9, 10, 6)))
_TIANFU = dict(zip(_STEM, (9, 8, 0, 11, 3, 2, 6, 5, 6, 5)))
_TIANCHU = dict(zip(_STEM, (5, 6, 0, 5, 6, 8, 2, 6, 9, 11)))
_FEILIAN = (8, 9, 10, 5, 6, 7, 2, 3, 4, 11, 0, 1)
_TIANYUE = (10, 5, 4, 2, 7, 3, 11, 7, 2, 6, 10, 2)


def _triad(yb: int, table: dict[str, int]) -> int:
    for k, v in table.items():
        if "子丑寅卯辰巳午未申酉戌亥"[yb] in k:
            return v
    raise ValueError(yb)


def positions(*, year_stem: str, year_branch: int, month: int, day: int, hour: int, life: int, body: int,
              zuofu: int, youbi: int, wenchang: int, wenqu: int) -> dict[str, int]:
    """雜曜 → 地支 index。month、day 為農曆（月已依閏月規則歸屬），hour 為時支 index。"""
    s, yb, m = _STEM.index(year_stem), year_branch, month
    jie = ((8, 9), (6, 7), (4, 5), (2, 3), (0, 1))[s % 5]          # 截空：甲己申酉、乙庚午未、丙辛辰巳、丁壬寅卯、戊癸子丑
    yang = s % 2 == 0
    xun_head = (yb - s) % 12                                       # 年干支所在旬的旬首地支
    xun = ((xun_head + 10) % 12, (xun_head + 11) % 12)             # 旬空兩宮
    return {
        "天官": _TIANGUAN[year_stem], "天福": _TIANFU[year_stem], "天廚": _TIANCHU[year_stem],
        "截路": jie[0], "空亡": jie[1],                                  # 截空兩宮：前一宮截路、後一宮空亡（與 iztro 同）
        "旬空": xun[0] if yang else xun[1],
        "天哭": (6 - yb) % 12, "天虛": (6 + yb) % 12,
        "龍池": (4 + yb) % 12, "鳳閣": (10 - yb) % 12,
        "孤辰": _triad(yb, {"寅卯辰": 5, "巳午未": 8, "申酉戌": 11, "亥子丑": 2}),
        "寡宿": _triad(yb, {"寅卯辰": 1, "巳午未": 4, "申酉戌": 7, "亥子丑": 10}),
        "蜚廉": _FEILIAN[yb],
        "破碎": _triad(yb, {"子午卯酉": 5, "寅申巳亥": 9, "辰戌丑未": 1}),
        "華蓋": _triad(yb, {"寅午戌": 10, "申子辰": 4, "巳酉丑": 1, "亥卯未": 7}),
        "咸池": _triad(yb, {"寅午戌": 3, "申子辰": 9, "巳酉丑": 6, "亥卯未": 0}),
        "天德": (9 + yb) % 12, "月德": (5 + yb) % 12, "年解": (10 - yb) % 12, "天空": (yb + 1) % 12,
        "天刑": (9 + m - 1) % 12, "天姚": (1 + m - 1) % 12,
        "天巫": (5, 8, 2, 11)[(m - 1) % 4], "天月": _TIANYUE[m - 1],
        "陰煞": (2 - 2 * (m - 1)) % 12, "解神": (8 + 2 * ((m - 1) // 2)) % 12,
        "三台": (zuofu + day - 1) % 12, "八座": (youbi - day + 1) % 12,
        "恩光": (wenchang + day - 2) % 12, "天貴": (wenqu + day - 2) % 12,
        "台輔": (6 + hour) % 12, "封誥": (2 + hour) % 12,
        "天才": (life + yb) % 12, "天壽": (body + yb) % 12,
        "天傷": (life - 7) % 12, "天使": (life - 5) % 12,             # 交友宮、疾厄宮
    }
