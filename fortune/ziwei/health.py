"""紫微健康提醒（自訂流派・使用者提供的表，2026-12）：星曜陰陽五行 → 臟腑歸屬與病理傾向。

固定的檢驗方式（程式判斷，每張盤結果一樣）：
- 看哪裡：本命的命宮、疾厄宮、父母宮（父疾線）；目前大限、今年流年各自的命宮、疾厄宮、父母宮；
  以及大限、流年化忌飛入本命這三宮（「引動」）。
- 化忌來源：生年化忌、本宮自化忌；大限層加大限化忌；流年層加流年化忌。四化表照流派設定（庚干站台預設「陽武同相」）。
- 等級：宮內有化忌「而且」有煞星（擎羊、陀羅、火星、鈴星、地空、地劫）→ 重點提醒；只有其中一樣 → 一般提醒；都沒有 → 不提醒。
- 組合：武曲化忌＋擎羊、天機化忌＋鈴星、太陰化忌＋地劫（＋文曲化忌）、廉貞貪狼同宮逢化忌，另外加註。
- 人形盤：宮位地支 → 身體部位，用老師版本（《紫微攻略3》第七章，2026-12-16 使用者換上）；只當依據，和星曜衝突時以星曜為準，全身性疾病不套部位。
- 加強觀察：大限或流年命宮走到本命疾厄宮，宮內有煞星、化忌或四化，列「加強觀察」（已有提醒則加註，不降級）。
- 綜合傾向（程式判定）：每則正式提醒與觀察附一行，部位（人形盤）＋類型（同宮煞曜優先，其次對宮、三合；沒有煞曜＝內在調養類）
  ＋程度（觀察＝輕微、正式提醒＝小傷可恢復、重點關注＝要認真留意），讓 AI 寫具體、不寫大範圍的「注意交通」。
公司盤不套用（公司盤的疾厄宮是內部制度，不是身體）。

這是傳統命理的傾向，不是醫學診斷；每則提醒都附「以醫師檢查為準」。
"""

from __future__ import annotations

import re

from dataclasses import dataclass

# 主星：(天干, 陰陽五行, 補充, 對應身體器官與系統, 常見病症與病理傾向)；天干與陰陽五行是第一屬性，雙屬性的星另見 STAR_ELEMENTS
STAR_HEALTH: dict[str, tuple[str, str, str, str, str]] = {
    "紫微": ("己", "陰土", "", "脾胃、頭部、神經中樞、全身氣血總樞",
           "消化不良、胃脹氣、高血壓、腦神經衰弱；土過旺無制時易有體內增生、息肉或腫瘤傾向"),
    "天機": ("乙", "陰木", "", "肝膽、四肢神經、肌腱、腦部神經傳導",
           "偏頭痛、失眠多夢、自律神經失調、手腳抽筋、筋膜炎、肝火旺或眼睛酸澀"),
    "太陽": ("丙", "陽火", "左眼為傳統說法，男女派別不一", "心臟、眼睛（尤其左眼）、腦血管、大腸",
           "高血壓、心律不整、偏頭痛、視力退化（青光眼、白內障、乾眼）、心血管阻塞或中風風險"),
    "武曲": ("辛", "陰金", "", "肺部、氣管、鼻腔、骨骼、牙齒、皮膚",
           "支氣管炎、過敏性鼻炎、氣喘、骨折、牙痛、皮膚乾燥或開刀血光（金屬創傷）"),
    "天同": ("壬", "陽水", "", "腎臟、膀胱、泌尿系統、耳朵、淋巴、脂肪",
           "泌尿道感染、水腫、耳鳴、聽力減退、內分泌失調、肥胖或代謝症候群（水濕停聚）"),
    "廉貞": ("丁", "陰火", "", "血液循環、心包絡、免疫系統、黏膜組織",
           "血液病變、發炎感染、口腔潰瘍、過敏性皮膚炎、婦科或泌尿生殖系統發炎、腫瘤病變"),
    "天府": ("戊", "陽土", "", "胃部、消化道、脾臟、肌肉組織",
           "胃潰瘍、胃食道逆流、消化吸收障礙、水腫、血糖偏高（糖尿病體質）或肌肉勞損"),
    "太陰": ("癸", "陰水", "右眼為傳統說法，男女派別不一", "腎陰、眼睛（尤其右眼）、內分泌、婦科、神經",
           "內分泌失調、月經不調、子宮卵巢問題、腎虛腰痠、神經衰弱、憂鬱傾向或視力模糊"),
    "貪狼": ("癸", "陰水", "", "肝臟、腎臟、生殖系統、感官神經、皮膚",
           "肝功能異常（熬夜或飲酒所致）、泌尿生殖系統感染、性病、過敏性蕁麻疹或神經痛"),
    "巨門": ("癸", "陰水", "", "口腔、咽喉、食道、胃部、呼吸道黏膜",
           "慢性咽喉炎、扁桃腺發炎、食道逆流、腸胃潰瘍、口角炎，或因思慮鬱結導致的氣滯胸悶"),
    "天相": ("壬", "陽水", "", "膀胱、腎臟、皮膚表層、臉部、體液平衡",
           "皮膚過敏、濕疹、泌尿系統結石或發炎、水分代謝失調，且易受同宮或對宮星曜影響而病變"),
    "天梁": ("戊", "陽土", "", "脾胃、脊椎、筋骨、胸膈、免疫防禦系統",
           "胃下垂、慢性腸胃炎、脊椎側彎或骨刺、胸悶、頑固性慢性病（通常病程較長但遇難呈祥）"),
    "七殺": ("丁", "陰火", "", "肺臟、大腸、骨骼、筋骨關節、外傷部位",
           "急性肺炎、大腸息肉或腸躁症、嚴重骨折、韌帶斷裂、意外外傷或大型外科手術"),
    "破軍": ("癸", "陰水", "", "腎水、生殖系統、血液、皮膚、牙齒與消耗性疾病",
           "體力過度透支、免疫系統崩潰、皮膚頑疾、牙周病、婦科腫瘤，或突發性的器官功能衰退"),
}

# 十四主星陰陽五行・標準（使用者 2026-12 指定，以此為準）：雙屬性的星照使用者寫的順序列出
STAR_ELEMENTS: dict[str, list[tuple[str, str]]] = {
    "紫微": [("己", "陰土")], "天機": [("乙", "陰木")], "太陽": [("丙", "陽火")], "武曲": [("辛", "陰金")],
    "天同": [("壬", "陽水")], "廉貞": [("丁", "陰火")], "天府": [("戊", "陽土")], "太陰": [("癸", "陰水")],
    "貪狼": [("癸", "陰水"), ("甲", "陽木")], "巨門": [("癸", "陰水")], "天相": [("壬", "陽水")], "天梁": [("戊", "陽土")],
    "七殺": [("丁", "陰火"), ("庚", "陽金")], "破軍": [("癸", "陰水"), ("辛", "陰金")],
}


def elements(star: str) -> list[tuple[str, str]]:
    """星曜的陰陽五行（主星照標準，可能有兩個；煞星一個）。"""
    if star in STAR_ELEMENTS:
        return STAR_ELEMENTS[star]
    return [SHA_HEALTH[star][:2]] if star in SHA_HEALTH else []


def element_text(star: str) -> str:
    """例：「七殺丁火（陰火）、庚金（陽金）」的後半段 →「丁火（陰火）、庚金（陽金）」。"""
    return "、".join(f"{stem}{el[-1]}（{el}）" for stem, el in elements(star))


# 六煞：(天干, 陰陽五行, 病理性質與破壞機制, 常見病症與外顯特徵)
SHA_HEALTH: dict[str, tuple[str, str, str, str]] = {
    "擎羊": ("庚", "陽金", "銳利、切割、急性外傷、血光", "刀傷、車禍外傷、外科手術、骨折、急性盲腸炎、肌腱撕裂、身體留疤"),
    "陀羅": ("辛", "陰金", "糾纏、磨損、暗疾、久治不癒", "慢性關節炎、骨刺、牙周病、舊傷反覆發作、肌肉沾黏、結石或長期找不出病因的暗病"),
    "火星": ("丙", "陽火", "爆發、高熱、急性發炎、燒燙", "急性高燒、蜂窩性組織炎、急性腸胃炎、燙傷、血壓驟升、心血管急症"),
    "鈴星": ("丁", "陰火", "悶燒、內耗、神經焦慮、慢性發炎", "帶狀皰疹（皮蛇）、偏頭痛、長期失眠、自律神經失調、慢性胃炎、隱性內分泌發炎"),
    # 原表寫「丙火（陰火屬性）」自相矛盾（丙是陽火），依常見說法改為丁火陰火
    "地空": ("丁", "陰火", "氣血虛損、機能衰退、中氣不足", "低血壓、貧血、營養吸收不良、暈眩、免疫力低下、腦神經衰弱或精神恍惚"),
    "地劫": ("丙", "陽火", "能量流失、代謝失衡、突發性虛脫", "過度勞累導致的虛脫、自律神經失調、心律不整、術後恢復慢，或體內無形的氣血耗損"),
}

# 人形盤：宮位地支 → 身體部位（使用者流派・讀書筆記《紫微攻略3》第七章的老師版本，2026-12-16 使用者決定換上；
# 舊的通行版本已停用）。部位只放在「依據」，不寫入健康判定的核心；和星曜說法衝突時以星曜為準。
BODY_BY_BRANCH = {
    "午": "頭部、右眼", "未": "臉部、左眼（也指頸椎）", "申": "左手、左肩", "酉": "左胸", "戌": "左腹（女性含卵巢）",
    "亥": "左腳", "子": "生殖、泌尿", "丑": "肛門（骨盆與脊椎銜接處）", "寅": "右腳", "卯": "右腹、右腰",
    "辰": "右胸", "巳": "右手、右肩",
}


def body_part(branch: str) -> str:
    """人形盤部位（老師版本已寫明左右），例：辰 →「右胸」；申 →「左手、左肩」。"""
    return BODY_BY_BRANCH[branch]


# 綜合傾向（使用者 2026-12-12 要求健康寫具體）：類型看煞曜（同宮優先，其次對宮、三合），程度看提醒等級
SHA_KIND = {"擎羊": "外傷類：刀割、金屬、車禍碰撞或需要外科處理", "陀羅": "撞擊、扭拉，或舊傷反覆、拖延難好",
            "火星": "燙傷或急性發炎、突發高燒", "鈴星": "悶著累積的慢性發炎、神經緊繃",
            "地空": "體力虛耗、過勞或氣血不足", "地劫": "體力虛耗、過勞或氣血不足",
            "七殺": "筋骨外傷或需要處理的急性狀況"}
NO_SHA_KIND = "內在調養類：沒有煞曜，偏向作息、體質或慢性的身體狀況，而不是外傷"
DEGREE = {"觀察": "輕微（多半是小狀況、有驚無險）",
          "觀察（化忌引動）": "需要留意（有化忌引動，只是沒達到正式提醒的條件，不代表一定輕微）",
          "正式提醒": "小傷或需要處理的狀況（通常可以恢復）",
          "重點關注": "要認真留意（可能需要就醫處理）"}   # 使用者 2026-12-15：不寫建議
# 好幾顆煞曜同時在時，先講最急、最外顯的那一類（主要），其他列「其次」
KIND_PRIORITY = ("擎羊", "火星", "陀羅", "七殺", "鈴星", "地劫", "地空")


def _kind(names: list[str]) -> str:
    kinds = list(dict.fromkeys(SHA_KIND[n] for n in sorted((n for n in names if n in SHA_KIND), key=KIND_PRIORITY.index)))
    if not kinds:
        return ""
    return kinds[0] + (f"（其次：{'／'.join(kinds[1:])}）" if kinds[1:] else "")


# 自己還是長輩（使用者 2026-12-12 要分）：被引動的宮在任何一層是命宮或疾厄宮 → 自己；每一層都只是父母宮 → 以長輩為主
ELDER = "elder"
SELF = "self"


def whose(roles: list[str]) -> str:
    """roles 例：「本命父母宮」「大限（64–73 歲）疾厄宮」「2026 流年父母宮」。"""
    return SELF if any(r.endswith(("命宮", "疾厄宮")) for r in roles) else ELDER


def who_line(roles: list[str]) -> str:
    if whose(roles) == SELF:
        return "對象：自己（此宮在" + "、".join(r for r in roles if r.endswith(("命宮", "疾厄宮"))) + "，是自己的身體）"
    return ("對象：長輩為主（此宮在各層都是父母宮，主要指父母、長輩的健康或與長輩有關的事；"
            "父母宮和疾厄宮一線，對自己只是輕度牽動，不套人形盤部位）")


# 使用者 2026-12-15：被化忌的星本身帶「金屬創傷、開刀血光」意思時，類型優先寫可能需要外科處理
CUT_JI_STARS = {"武曲": "被化忌的武曲帶金屬創傷、開刀血光的意思"}
CUT_KIND = "可能需要外科處理"


def body_system(ji: list[str], major: list[str], weak: str = "", sha: list[str] | None = None) -> str:
    """身體系統（使用者 2026-12-15）：依序 化忌的星 → 天生弱點（本命疾厄宮）→ 同宮煞星的常見病症 → 被引動宮內的其他主星。
    主星用健康表的「對應身體器官與系統」，煞星用「常見病症」。人形盤不放這裡（使用者：人形盤不寫入健康判定的核心）。"""
    parts, seen = [], set()
    for s in ji:
        if s in STAR_HEALTH and s not in seen:
            seen.add(s)
            parts.append(f"化忌的星{s}：{STAR_HEALTH[s][3]}")
    if weak:
        parts.append(weak)
    for s in dict.fromkeys(sha or []):
        if s in SHA_HEALTH and s not in seen:
            seen.add(s)
            parts.append(f"同宮煞星{s}：{SHA_HEALTH[s][3]}")
    for s in major:
        if s in STAR_HEALTH and s not in seen:
            seen.add(s)
            parts.append(f"宮內主星{s}：{STAR_HEALTH[s][3]}")
    return "；".join(parts)


def natal_weak(c) -> str:
    """天生弱點（使用者 2026-12-15）：本命疾厄宮的主星（空宮照借對宮規則）與煞星對應的系統、病症。"""
    from fortune.ziwei import engine as Z
    p = c.palace("疾厄宮")
    major = list(p.major)
    if not major and not Z.borrow_blockers(p):
        major = list(c.palaces[(c.palaces.index(p) + 6) % 12].major) if len(c.palaces) == 12 else []
    bits = [f"{s}（{STAR_HEALTH[s][3]}）" for s in major if s in STAR_HEALTH]
    bits += [f"{s}（{SHA_HEALTH[s][3]}）" for s in p.unlucky if s in SHA_HEALTH]
    return f"天生弱點（本命疾厄宮）{'、'.join(bits)}" if bits else ""


CHANGQU_HOW = "昌曲（使用者流派・課堂筆記整理，改寫）：文昌文曲是思慮的星，五行屬金"


def changqu_natal(c) -> dict[str, list[str]]:
    """本命昌曲的健康說法（課堂第四課，使用者 2026-12-29 同意）：
    疾厄宮有昌曲＝肺、呼吸道、皮膚（昌曲屬金，中醫肺主皮毛）；再加煞＝神經方面（神經衰弱、神經性頭痛），有鈴星更重；
    昌曲在丑未同宮又有太陽或太陰：在命宮、福德宮＝情緒與思慮的問題多半會有，在疾厄宮＝運限走到時容易有情緒狀況。"""
    out: dict[str, list[str]] = {}
    four = ("擎羊", "陀羅", "火星", "鈴星", "地空", "地劫")

    def has(p, *names):
        return [s for s in names if s in p.major + p.lucky + p.unlucky]

    ji = c.palace("疾厄宮")
    cq = has(ji, "文昌", "文曲")
    if cq:
        out.setdefault("疾厄宮", []).append(f"疾厄宮有{'、'.join(cq)}（昌曲屬金）：肺、呼吸道、皮膚要多照顧（中醫說肺主皮毛）")
        sha = has(ji, *four)
        if sha:
            out["疾厄宮"].append(f"昌曲加{'、'.join(sha)}：神經方面要注意，例如神經衰弱、神經性頭痛"
                                 + ("；鈴星讓思慮更重，這一點會更明顯" if "鈴星" in sha else ""))
    for name in ("命宮", "福德宮", "疾厄宮"):
        p = c.palace(name)
        if p.branch in ("丑", "未") and len(has(p, "文昌", "文曲")) == 2 and has(p, "太陽", "太陰"):
            txt = ("昌曲在丑未同宮又遇日月：理性感性都要、想很多，情緒與思慮的問題多半會有，要主動找方法紓解"
                   if name != "疾厄宮" else "昌曲在丑未同宮又遇日月：運限走到時容易有情緒狀況")
            out.setdefault(name, []).append(txt + ("；鈴星會讓這點更重" if "鈴星" in p.unlucky else ""))
    return out


def tendency(year: int, branch: str, head: str, same: list[str], medium: list[str], aux: list[str], who: str = SELF,
             ji: list[str] | None = None, major: list[str] | None = None, weak: str = "") -> str:
    """綜合傾向（程式判定）：年份＋部位（人形盤含左右）＋類型（同宮煞曜優先）＋程度（提醒等級）。
    same／medium／aux 是煞曜或七殺的名字（已去掉「大限」「流年」前綴）。who＝ELDER 時對象是長輩，不給人形盤部位。"""
    level = head.split("＋")[0]
    ji, major = list(ji or []), list(major or [])
    cut = [s for s in ji if s in CUT_JI_STARS]
    if cut:
        rest = _kind(same) or _kind(medium)
        kind = f"{CUT_KIND}（{CUT_JI_STARS[cut[0]]}）" + (f"（其次：{rest}）" if rest else "")
    elif _kind(same):
        kind = _kind(same) + "，依同宮煞曜"
    elif _kind(medium):
        kind = _kind(medium) + "，依對宮會照的煞曜，力道較同宮輕"
    elif _kind(aux):
        kind = _kind(aux) + "，依三合會照的煞曜，只是輔助參考"
    else:
        kind = NO_SHA_KIND
    degree = DEGREE.get(level, DEGREE["正式提醒"])
    if level == "正式提醒" and "＋" in head:
        degree += "，周圍有煞曜牽動，比單純提醒多留意一些"
    if who == ELDER:
        return (f"綜合傾向（程式判定）：{year} 年，對象以長輩（父母）為主，要多關心長輩的身體狀況（長輩不細分受傷類型，使用者 2026-12-15）"
                f"／程度：{degree}；對自己只是輕度牽動")
    system = body_system(ji, major, weak, [s for s in same if s in SHA_HEALTH])
    return (f"綜合傾向（程式判定）：{year} 年，" + (f"身體系統：{system}（依序是化忌的星、天生弱點、同宮煞星、宮內主星）／" if system else "")
            + f"類型偏向{kind}／程度：{degree}")   # 用／分隔；人形盤部位不放綜合傾向（使用者 2026-12-15），只留在後面的依據


def place_label(roles: list[str], natal: str, branch: str) -> str:
    """健康提醒標籤（使用者 2026-12-15）：先寫這一格在流年（再來大限）是哪一宮，再附本命宮名當位置。
    例：「2026 流年父母宮（本命財帛宮的位置，未）」；只有本命身分時寫「本命疾厄宮（申）」。"""
    timed_roles = sorted((r for r in roles if not r.startswith("本命")), key=lambda r: 0 if "流年" in r else 1)
    if not timed_roles:
        return f"本命{natal}（{branch}）"
    timed_roles = [re.sub(r"^\d{4} 流年", "流年", r) for r in timed_roles]   # 前面已寫「2026 年・」，不重複年份
    return f"{'、'.join(timed_roles)}（本命{natal}的位置，{branch}）"


def _sha_name(tag: str) -> str:
    """「2026 流年擎羊同宮」「陀羅會照（對宮…）」「不利主星七殺同宮」→ 星名。"""
    return next((s for s in (*SHA_KIND,) if s in tag), "")

STAR_IDS = {"紫微": "ziwei", "天機": "tianji", "太陽": "taiyang", "武曲": "wuqu", "天同": "tiantong", "廉貞": "lianzhen",
            "天府": "tianfu", "太陰": "taiyin", "貪狼": "tanlang", "巨門": "jumen", "天相": "tianxiang", "天梁": "tianliang",
            "七殺": "qisha", "破軍": "pojun", "擎羊": "qingyang", "陀羅": "tuoluo", "火星": "huoxing", "鈴星": "lingxing",
            "地空": "dikong", "地劫": "dijie"}

DISCLAIMER = "以上是傳統命理的傾向，不是醫學診斷；身體有狀況請以醫師檢查為準。"
TARGETS = ("命宮", "疾厄宮", "父母宮")


@dataclass
class Combo:
    id: str
    name: str
    text: str


def _combos(stars: set[str], ji: set[str], sha: set[str], branch: str) -> list[Combo]:
    out = []
    if "武曲" in ji and "擎羊" in sha:
        where = ("落在申、酉宮，多主肺部、支氣管開刀或鼻中膈手術" if branch in "申酉"
                 else "落在寅、戌宮（人形盤的下肢），極易發生腿部骨折、半月板破裂或需植入鋼釘的外科手術" if branch in "寅戌"
                 else "雙金相剋，留意金屬創傷、開刀與骨骼")
        out.append(Combo("jk.combo.wuqu_qingyang", "武曲化忌＋擎羊",
                         f"武曲辛金（肺、骨、金屬）遇擎羊庚金（利器、血光），雙金相剋且化忌；{where}"))
    if "天機" in ji and "鈴星" in sha:
        out.append(Combo("jk.combo.tianji_lingxing", "天機化忌＋鈴星",
                         "天機乙木（神經、肝膽、筋脈）遇鈴星丁火（陰火內耗），木生火過度成「木焚火燥」：不是外傷，"
                         "而是神經系統過度緊繃，表現為嚴重失眠、偏頭痛、頸肩筋膜長期僵硬，甚至因情緒壓抑導致的甲狀腺機能異常"))
    if "太陰" in ji and "地劫" in sha:
        extra = "；又逢文曲化忌，要留意情緒憂鬱與睡眠障礙" if "文曲" in ji else ""
        out.append(Combo("jk.combo.taiyin_dijie", "太陰化忌＋地劫",
                         "太陰癸水（陰血、內分泌、婦科）遇地劫虛耗，水氣被劫奪，屬「虛證」而非「實邪」：女性常見經血過少、"
                         f"荷爾蒙提早衰退、更年期症候群提前或嚴重貧血{extra}"))
    if {"廉貞", "貪狼"} <= stars and ({"廉貞", "貪狼"} & ji):
        out.append(Combo("jk.combo.lianzhen_tanlang", "廉貞貪狼同宮逢化忌",
                         "廉貞屬陰火，貪狼兼具陽木與陰水；同宮逢化忌時，貪狼的木生廉貞的火、火旺又耗貪狼的水，往往不是單一器官問題，而是肝（木）火過旺燒灼腎水，"
                         "常見於長期熬夜引發的肝炎、免疫系統紊亂或荷爾蒙失調"))
    return out


def _star_line(s: str) -> str:
    if s in STAR_HEALTH:
        _, _, extra, organs, sym = STAR_HEALTH[s]
        return f"{s}{element_text(s)}{'（' + extra + '）' if extra else ''}主{organs}，逢煞忌引動常見{sym}"
    _, _, mech, sym = SHA_HEALTH[s]
    return f"{s}{element_text(s)}主{mech}，常見{sym}"


SHA_YAO = tuple(SHA_HEALTH)            # 煞曜：四煞（羊陀火鈴）與空劫；只作加重或觀察，不算化忌引動
BAD_MAJOR = ("七殺",)                  # 不利主星：不等同四煞空劫，獨立判斷（被引動宮位有它＝中度參考）
LEVEL_ORDER = ("重點關注", "正式提醒", "觀察", "天生體質", "待確認")
RULES_VERSION = "健康提醒引動判定規則 V1.1"   # V1.1（2026-12-15 使用者選方案 E）：正式提醒要再過收緊門檻


def health_facts(c, cur, year: int, variant: str, *, company: bool = False, next_year=None) -> list:
    """回傳 ziwei.health.* 事實（group「健康」），依「健康提醒引動判定規則」V1.0（使用者 2026-12 定版）＋V1.1 收緊（2026-12-15）：
    - 化忌決定是否成立：大限或流年化忌實際飛入本命、大限、流年的命宮、疾厄宮、父母宮 → 正式提醒。
      單純坐守的生年化忌、自化忌不算飛宮引動，只記錄。
    - 煞曜決定關注程度（引動成立後才判斷）：
      A 強加重：煞曜（含大限、流年羊陀）在化忌落宮同宮；大限、流年疊宮且有煞曜同宮；多項不利結構集中同一宮。
      B 中度參考：對宮煞曜會照；被引動宮位有不利主星（七殺）。
      C 輔助參考：三合宮煞曜會照；相關的健康組合。
      D 不加重：與被引動宮位無直接關聯的煞曜。
      有 A ＝重點關注；沒有 A 時是正式提醒，有 B、C 就標「正式提醒＋中度參考」「正式提醒＋輔助參考」。
    - V1.1 收緊（2026-12-15 使用者選方案 E；原本約八成的盤每年都有正式提醒）：化忌引動後還要符合其一才列正式提醒——
      ① 落宮同時是兩層以上（本命、大限、流年）的指定宮位，且有煞曜（同宮煞曜、大限流年羊陀同宮，或對宮煞曜會照）；
      ② 落宮是任一層的疾厄宮，且同宮有煞曜（含大限、流年羊陀）；
      ③ 例外（使用者 2026-12-15 加）：同宮有煞曜，且大限、流年兩個化忌都飛進來（同一顆星由兩層引動也算）；
      ④ R1（使用者 2026-12-15 加）：化忌飛進本命命宮或本命疾厄宮（不論有沒有煞）。不符合的降為「觀察（化忌引動）」，說明寫出原因。
    - R2（使用者 2026-12-15 加）：流年命宮或流年疾厄宮同宮有 3 顆以上煞曜（含大限、流年羊陀），沒有化忌也列正式提醒（標「煞曜集中」）；
      大限、流年任一指定宮位同宮 4 顆以上煞曜，直接列重點關注（化忌引動的同宮煞本來就是重點關注）。
    - 長輩的提醒不細分受傷類型，只寫多關心長輩的身體狀況。
    - 觀察：大限、流年的命疾父三宮只有煞曜或不利主星，沒有化忌引動，不列入正式提醒。
    - 天生體質：本命命疾父三宮獨立呈現（疾厄宮一定列，命宮、父母宮有化忌、煞曜或不利主星才列）。
    - 重複：同一顆化忌被大限、流年同時引動只建一個事件，分列兩個來源；同宮多顆煞曜是同一事件的多項證據；
      不同化忌星落在同一宮，各自保留原始紀錄，合成同一宮位事件。
    - 資料完整性：性別未填 → 大限待確認；尚未起大限不算缺漏；化忌星不在盤上 → 不推定引動。公司盤不套用。
    - 年份：今年（year、cur）一定判定；next_year＝(明年, 明年的大限宮) 時，明年用同一套規則另外判定（流年四化、羊陀、大限都換成明年的）。
      事實 id 帶年份：ziwei.health.alert.<年>.<本命宮>、ziwei.health.watch.<年>.<本命宮>；天生體質只列一次。"""
    from fortune.chart import Fact
    from fortune.ziwei import engine as Z
    if company:
        return []
    at = {Z.BRANCHES.index(p.branch): p for p in c.palaces}
    weak_all = natal_weak(c)                                             # 天生弱點：自己的提醒都連回本命疾厄宮（2026-12-15）
    jie_b = Z.BRANCHES.index(c.palace("疾厄宮").branch)
    weak_for = lambda b: "" if b == jie_b else weak_all                  # noqa: E731 — 被引動的就是本命疾厄宮時不重複寫
    star_b = {s: Z.BRANCHES.index(p.branch) for p in c.palaces for s in p.major + p.lucky + p.unlucky + p.other}
    birth_ji = {s for p in c.palaces for s, h in p.hua.items() if h == "化忌"}
    life_b = Z.BRANCHES.index(c.palace("命宮").branch)
    name_at = lambda life, b: Z.PALACE_NAMES[(life - b) % 12]           # noqa: E731 — 命宮在 life 時，地支 b 是哪一宮
    how = (f"{RULES_VERSION}：化忌決定是否成立（大限或流年化忌飛入本命、大限、流年的命宮、疾厄宮、父母宮）；"
           "正式提醒還要落宮同時是兩層以上的指定宮位且有煞曜（同宮或對宮），或落在疾厄宮且同宮有煞曜，或同宮有煞曜且大限、流年兩個化忌都飛進來，或化忌飛進本命命宮、本命疾厄宮，否則降為觀察；流年命宮或疾厄宮同宮 3 顆以上煞曜也列正式提醒；"
           "煞曜決定關注程度（同宮為強加重、對宮為中度、三合為輔助）；只有煞曜列為觀察；本命另列天生體質；"
           "同一顆化忌被大限、流年同時引動只算一件。僅作傳統命理觀察，不是疾病診斷、發病時間或必然災厄。")

    def stars_of(p) -> set[str]:
        return set(p.major + p.lucky + p.unlucky + p.other)

    def sha_in(p) -> list[str]:
        return [s for s in p.unlucky if s in SHA_YAO]

    def bad_in(p) -> list[str]:
        return [s for s in p.major if s in BAD_MAJOR]

    def sit_ji(p) -> list[str]:
        """坐守的化忌（生年、自化）：只記錄，不算飛宮引動。"""
        return [f"{s}生年化忌" for s in sorted(stars_of(p) & birth_ji)] + [f"{s}自化忌" for s, h in (p.self_hua or {}).items() if h == "化忌"]

    def health_lines(p, ji_stars: set[str], luck=None) -> list[str]:
        major = p.major
        borrow = ""
        if not major and Z.borrow_blockers(p):               # 使用者流派：空宮有四煞或文昌、文曲就不借對宮
            borrow = f"空宮，內有{'、'.join(Z.borrow_blockers(p))}，不借對宮"
        elif not major and Z.luck_blockers(luck):            # 課堂第四課：運限羊陀落進空宮，那段時間也不借
            borrow = f"空宮，{'、'.join(Z.luck_blockers(luck))}進來，{Z.LUCK_BORROW_WORD}"
        elif not major:
            opp = at[(Z.BRANCHES.index(p.branch) + 6) % 12]
            major, borrow = opp.major, f"空宮，借對宮{opp.name}"
        hs = [s for s in major if s in STAR_HEALTH] + [s for s in ji_stars if s in STAR_HEALTH and s not in major]
        hs += [s for s in p.unlucky if s in SHA_HEALTH]
        lines = ([borrow] if borrow else []) + [_star_line(s) for s in dict.fromkeys(hs)]
        lines.append(f"人形盤：{p.branch}宮對應{body_part(p.branch)}")
        lines += [f"組合「{k.name}」：{k.text}" for k in _combos(stars_of(p) | set(major), ji_stars, set(sha_in(p)), p.branch)]
        return lines

    out: list = []
    pending_all: list[str] = []

    def timed(year: int, cur) -> list:
        """某一年（流年＋當年的大限）的正式提醒與觀察。"""
        ys = Z.STEMS[(year - 4) % 10]
        yb = (year - 4) % 12
        yr_title = f"{year} 流年"
        out: list = []
        # ---- 資料完整性
        pending = []
        if cur is None and "gender" in (c.missing or []):
            pending.append("性別未填，大限方向無法判定，大限化忌與大限三宮標示待確認（流年照常判定）")
        # ---- 指定宮位：本命、大限、流年各自的命疾父三宮（地支 → 角色）
        roles: dict[int, list[str]] = {}
        layers = [("本命", life_b)] + ([(f"大限（{cur.daxian[0]}–{cur.daxian[1]} 歲）", Z.BRANCHES.index(cur.branch))] if cur else []) \
            + [(yr_title, yb)]
        for title, lb in layers:
            for name in TARGETS:
                roles.setdefault((lb - Z.PALACE_NAMES.index(name)) % 12, []).append(f"{title}{name}")
        # ---- 化忌原始紀錄：每顆化忌星一筆，大限、流年是同一顆就合成一筆、分列來源
        sources: dict[str, list[str]] = {}
        if cur:
            sources.setdefault(Z.sihua_for(cur.stem, variant)[3], []).append("大限")
        sources.setdefault(Z.sihua_for(ys, variant)[3], []).append(yr_title)
        for star, src in list(sources.items()):
            if star not in star_b:
                pending.append(f"{'、'.join(src)}化忌星「{star}」不在盤上，缺少飛宮資料，不推定引動")
                del sources[star]
        # ---- 大限、流年的羊陀（依宮干／年干的祿存起），落在哪一宮
        flow_sha: dict[int, list[str]] = {}
        for title, stem in ([("大限", cur.stem)] if cur else []) + [(yr_title, ys)]:
            lu = Z._LUCUN[stem]
            flow_sha.setdefault((lu + 1) % 12, []).append(f"{title}擎羊")
            flow_sha.setdefault((lu - 1) % 12, []).append(f"{title}陀羅")
        # ---- 正式提醒／重點關注：依飛入宮位合成宮位事件，各化忌保留原始紀錄
        hit: dict[int, list[tuple[str, list[str]]]] = {}
        for star, src in sources.items():
            if star_b[star] in roles:
                hit.setdefault(star_b[star], []).append((star, src))
        for b, recs in hit.items():
            p = at[b]
            natal = name_at(life_b, b)
            ji_stars = {s for s, _ in recs}
            opp, tri = at[(b + 6) % 12], [at[(b + 4) % 12], at[(b + 8) % 12]]
            layer_roles = [r for r in roles[b] if not r.startswith("本命")]
            overlap = any(r.startswith("大限") for r in layer_roles) and any(r.startswith(yr_title) for r in layer_roles)
            same = [f"{s}同宮" for s in sha_in(p)] + [f"{s}同宮" for s in flow_sha.get(b, [])]
            strong = list(same)
            if overlap and same:
                strong.append("大限、流年疊宮且有煞曜同宮")
            if len(same) + len(bad_in(p)) >= 2:
                strong.append("多項不利結構集中於此宮")
            medium = [f"{s}會照（對宮{opp.name}）" for s in sha_in(opp)] + [f"不利主星{s}同宮" for s in bad_in(p)]
            aux = [f"{s}會照（三合{q.name}）" for q in tri for s in sha_in(q)]
            aux += [f"組合「{k.name}」" for k in _combos(stars_of(p), ji_stars, set(sha_in(p)), p.branch)]
            n_layers = len({"本命" if r.startswith("本命") else "大限" if r.startswith("大限") else "流年" for r in roles[b]})
            opp_sha = sha_in(opp)
            two_ji = sum(len(src) for _, src in recs) >= 2     # 大限、流年兩個化忌都飛進來（同一顆星兩個來源也算）
            passed = ((n_layers >= 2 and (same or opp_sha)) or (any(r.endswith("疾厄宮") for r in roles[b]) and same)
                      or (two_ji and same)                      # 例外（使用者 2026-12-15）：同宮有煞且兩個化忌都飛進來
                      or any(r in ("本命命宮", "本命疾厄宮") for r in roles[b]))   # R1（使用者 2026-12-15）：化忌飛進本命命宮或疾厄宮
            if not passed:   # V1.1：化忌有引動，但沒過收緊門檻 → 降為觀察
                why_not = ("只碰到一層的指定宮位" if n_layers < 2 else "碰到兩層以上但同宮、對宮都沒有煞曜") + \
                          ("，也不是疾厄宮同宮有煞曜" if not (any(r.endswith("疾厄宮") for r in roles[b]) and same) else "") + \
                          ("、也不是兩個化忌同時飛入且同宮有煞曜" if not same or not two_ji else "")
                ji_txt = "、".join(f"{s}化忌（{'、'.join(src)}）" for s, src in recs)
                found = [x for x in same] + [f"對宮{s}" for s in opp_sha] + [f"不利主星{s}" for s in bad_in(p)]
                out.append(Fact(id=f"ziwei.health.watch.{year}.{natal}", group="健康", label=f"{year} 年・觀察・{place_label(roles[b], natal, p.branch)}",
                                value=f"觀察：{'、'.join(p.major) or '空宮'}（{p.stem}{p.branch}）＋{ji_txt}飛入；宮位：{'、'.join(roles[b])}；"
                                      f"化忌有引動但{why_not}，不列入正式提醒" + ("；對象：長輩為主" if whose(roles[b]) == ELDER else ""),
                                note="；".join([tendency(year, p.branch, "觀察（化忌引動）", [_sha_name(x) for x in found], [], [], whose(roles[b]),
                                                         sorted(ji_stars), p.major, weak_for(b)),
                                               who_line(roles[b])] + health_lines(p, ji_stars, flow_sha.get(b))) + "。" + DISCLAIMER, how=how))
                continue
            level = "重點關注" if strong else "正式提醒"          # 只有強加重才升級；中度、輔助參考附在正式提醒後面
            head = level + ("" if strong else ("＋中度參考" if medium else "") + ("＋輔助參考" if aux else ""))
            ji_txt = "、".join(f"{s}化忌（{'、'.join(src)}）" for s, src in recs)
            sit = sit_ji(p)
            structure = [
                f"提醒層級：{head}",
                f"引動原因：{ji_txt}飛入此宮" + (f"（另有坐守{'、'.join(sit)}，坐守不算飛宮引動）" if sit else ""),
                "化忌來源：" + "、".join(f"{s}化忌來自{'與'.join(src)}" for s, src in recs),
                f"飛入宮位：{p.stem}{p.branch}宮，為{'、'.join(roles[b])}，對應本命{natal}",
                who_line(roles[b]),
                "煞曜加重證據：" + ("／".join(x for x in (
                    "強加重－" + "、".join(strong) if strong else "", "中度參考－" + "、".join(medium) if medium else "",
                    "輔助參考－" + "、".join(aux) if aux else "") if x) or "無（不加重）"),
                f"三方四正關係：對宮{opp.name}{('有' + '、'.join(sha_in(opp))) if sha_in(opp) else '無煞曜'}，"
                f"三合{tri[0].name}{('有' + '、'.join(sha_in(tri[0]))) if sha_in(tri[0]) else '無煞曜'}、"
                f"三合{tri[1].name}{('有' + '、'.join(sha_in(tri[1]))) if sha_in(tri[1]) else '無煞曜'}",
                "大限與流年重疊：" + ("是，同一顆化忌由大限與流年同時引動，算同一事件" if any(len(src) > 1 for _, src in recs)
                                  else "是，此宮同時是大限與流年的指定宮位" if overlap else "否"),
                "判定依據與資料完整性：" + ("本命、大限、流年資料完整" if not pending else "；".join(pending)),
                tendency(year, p.branch, head, [_sha_name(x) for x in same] + bad_in(p),
                         [_sha_name(x) for x in medium], [_sha_name(x) for x in aux if "會照" in x], whose(roles[b]),
                         sorted(ji_stars), p.major, weak_for(b)),
            ]
            value = (f"{head}：{'、'.join(p.major) or '空宮'}（{p.stem}{p.branch}）＋{ji_txt}；宮位：{'、'.join(roles[b])}"
                     + (f"；強加重：{'、'.join(strong)}" if strong else "") + (f"；中度參考：{'、'.join(medium)}" if medium else "")
                     + (f"；輔助參考：{'、'.join(aux)}" if aux else "")
                     + ("；對象：長輩為主" if whose(roles[b]) == ELDER else ""))
            out.append(Fact(id=f"ziwei.health.alert.{year}.{natal}", group="健康", label=f"{year} 年・化忌引動・{place_label(roles[b], natal, p.branch)}",
                            value=value, note="；".join(structure + health_lines(p, ji_stars, flow_sha.get(b))) + "。" + DISCLAIMER, how=how))
        # ---- 觀察區：大限、流年的命疾父三宮只有煞曜或不利主星，沒有化忌引動
        for b, rs in roles.items():
            time_roles = [r for r in rs if not r.startswith("本命")]
            if b in hit or not time_roles:
                continue
            p = at[b]
            found = [f"{s}同宮" for s in sha_in(p)] + [f"{s}同宮" for s in flow_sha.get(b, [])] + [f"不利主星{s}" for s in bad_in(p)]
            n_sha = len(sha_in(p)) + len(flow_sha.get(b, []))
            ln_self = [r for r in time_roles if r in (f"{yr_title}命宮", f"{yr_title}疾厄宮")]
            if (ln_self and n_sha >= 3) or n_sha >= 4:   # R2（使用者 2026-12-15）：流年命疾同宮 3 顆以上煞曜＝正式提醒；任一指定宮同宮 4 顆以上＝重點關注
                lv = "重點關注" if n_sha >= 4 else "正式提醒"
                natal = name_at(life_b, b)
                sha_list = [f"{s}同宮" for s in sha_in(p)] + [f"{s}同宮" for s in flow_sha.get(b, [])]
                opp = at[(b + 6) % 12]
                structure = [
                    f"提醒層級：{lv}" + ("（同宮 4 顆以上煞曜，直接列重點關注）" if lv == "重點關注" else ""),
                    f"引動原因：煞曜集中（{'、'.join(ln_self or time_roles)}同宮 {n_sha} 顆煞曜：{'、'.join(sha_list)}），沒有化忌飛入",
                    f"飛入宮位：{p.stem}{p.branch}宮，為{'、'.join(rs)}，對應本命{natal}",
                    who_line(rs),
                    "煞曜加重證據：同宮－" + "、".join(sha_list) + (f"／不利主星{'、'.join(bad_in(p))}同宮" if bad_in(p) else ""),
                    f"三方四正關係：對宮{opp.name}{('有' + '、'.join(sha_in(opp))) if sha_in(opp) else '無煞曜'}",
                    "判定依據與資料完整性：" + ("本命、大限、流年資料完整" if not pending else "；".join(pending)),
                    tendency(year, p.branch, lv, [_sha_name(x) for x in sha_list], [], [], whose(rs), [], p.major, weak_for(b)),
                ]
                out.append(Fact(id=f"ziwei.health.alert.{year}.{natal}", group="健康",
                                label=f"{year} 年・煞曜集中・{place_label(rs, natal, p.branch)}",
                                value=f"{lv}：{'、'.join(p.major) or '空宮'}（{p.stem}{p.branch}）＋煞曜集中 {n_sha} 顆（{'、'.join(sha_list)}）；"
                                      f"宮位：{'、'.join(rs)}" + ("；對象：長輩為主" if whose(rs) == ELDER else ""),
                                note="；".join(structure + health_lines(p, set(), flow_sha.get(b))) + "。" + DISCLAIMER, how=how))
                continue
            if found:
                natal = name_at(life_b, b)
                out.append(Fact(id=f"ziwei.health.watch.{year}.{natal}", group="健康", label=f"{year} 年・觀察・{place_label(time_roles, natal, p.branch)}",
                                value=f"觀察：{'、'.join(p.major) or '空宮'}（{p.stem}{p.branch}）＋{'、'.join(found)}；"
                                      f"宮位：{'、'.join(time_roles)}；沒有大限或流年化忌引動，不列入正式提醒"
                                      + ("；對象：長輩為主" if whose(time_roles) == ELDER else ""),
                                note="；".join([tendency(year, p.branch, "觀察", [_sha_name(x) for x in found], [], [], whose(time_roles), [], p.major, weak_for(b)),
                                               who_line(time_roles)]
                                              + health_lines(p, set(), flow_sha.get(b))) + "。" + DISCLAIMER, how=how))
        # ---- 加強觀察（使用者流派・讀書筆記《紫微攻略3》第七章，使用者 2026-12-16）：大限或流年命宮走到本命疾厄宮，
        #      而且宮內有煞星（含大限、流年羊陀）、化忌或四化（生年、大限、流年）→ 身體比較容易出狀況的時段
        jb = (life_b - Z.PALACE_NAMES.index("疾厄宮")) % 12
        walk = [title + "命宮" for title, lb in layers[1:] if lb == jb]
        if walk:
            p = at[jb]
            sha_here = [f"{s}同宮" for s in sha_in(p)] + [f"{s}同宮" for s in flow_sha.get(jb, [])]
            in_p = stars_of(p)
            hua_here, ji_here = [], set()
            for title, pairs in [("生年", list(p.hua.items()))] + [
                    (t, list(zip(Z.sihua_for(st, variant), ("化祿", "化權", "化科", "化忌"))))
                    for t, st in ([("大限", cur.stem)] if cur else []) + [(yr_title, ys)]]:
                for s, h in pairs:
                    if s in in_p and h in ("化祿", "化權", "化科", "化忌"):
                        hua_here.append(f"{s}{title}{h}")
                        if h == "化忌":
                            ji_here.add(s)
            if sha_here or hua_here:
                why = f"{'、'.join(walk)}走到本命疾厄宮（{p.stem}{p.branch}），宮內有" + "、".join(sha_here + hua_here)
                fid_a, fid_w = f"ziwei.health.alert.{year}.疾厄宮", f"ziwei.health.watch.{year}.疾厄宮"
                done = False
                for k, f in enumerate(out):
                    if f.id in (fid_a, fid_w):      # 這一年已經有本命疾厄宮的提醒或觀察：附上加強觀察的理由，等級不降
                        lab = f.label.replace("年・觀察・", "年・加強觀察・") if f.id == fid_w else f.label
                        out[k] = f.model_copy(update={"label": lab, "value": f.value + f"；加強觀察：{why}",
                                                      "note": f"加強觀察：{why}，是身體比較容易出狀況的時段；" + f.note})
                        done = True
                if not done:
                    rs = roles.get(jb, [])
                    out.append(Fact(id=fid_w, group="健康", label=f"{year} 年・加強觀察・{place_label(rs, '疾厄宮', p.branch)}",
                                    value=f"加強觀察：{'、'.join(p.major) or '空宮'}（{p.stem}{p.branch}）；{why}；身體比較容易出狀況的時段",
                                    note="；".join([tendency(year, p.branch, "加強觀察", [_sha_name(x) for x in sha_here], [], [], whose(rs),
                                                             sorted(ji_here), p.major, weak_for(jb)), who_line(rs)]
                                                   + health_lines(p, ji_here, flow_sha.get(jb))) + "。" + DISCLAIMER, how=how))
        pending_all.extend(x for x in pending if x not in pending_all)
        return out

    out += timed(year, cur)
    if next_year:
        out += timed(*next_year)
    # ---- 天生體質：本命疾厄宮一定列，命宮、父母宮有坐守化忌、煞曜或不利主星才列；
    #      昌曲（課堂第四課）：命宮、福德宮昌曲加日月也列（福德宮只在這時列）
    cq = changqu_natal(c)
    for name in TARGETS + ("福德宮",):
        p = c.palace(name)
        trig = sit_ji(p) + [f"{s}同宮" for s in sha_in(p)] + [f"不利主星{s}" for s in bad_in(p)]
        if name == "福德宮":
            if name not in cq:
                continue
            trig = []
        if name != "疾厄宮" and not trig and name not in cq:
            continue
        ji = {t.split("生年化忌")[0].split("自化忌")[0] for t in sit_ji(p)}
        lines = (health_lines(p, ji) if name != "福德宮" else []) + cq.get(name, [])
        out.append(Fact(id=f"ziwei.health.natal.{name}", group="健康", label=f"天生體質・本命{name}（{p.branch}）",
                        value=f"天生體質：{'、'.join(p.major) or '空宮'}（{p.stem}{p.branch}）" + (f"＋{'、'.join(trig)}" if trig else "")
                              + ("＋文昌文曲" if name in cq and not trig else ""),
                        note="；".join(lines) + "。" + DISCLAIMER, how=how))
    if pending_all:
        out.append(Fact(id="ziwei.health.pending", group="健康", label="健康判定・待確認", value="待確認：" + "；".join(pending_all),
                        note="資料不完整的部分不做正式判定，也不自行推論或補盤。", how=how))
    return out


COMBO_IDS = {"武曲化忌＋擎羊": "jk.combo.wuqu_qingyang", "天機化忌＋鈴星": "jk.combo.tianji_lingxing",
             "太陰化忌＋地劫": "jk.combo.taiyin_dijie", "廉貞貪狼同宮逢化忌": "jk.combo.lianzhen_tanlang"}


def card_ids(facts: list) -> list[str]:
    """健康事實用到的卡：星曜健康卡（jk.star.*）、組合卡（jk.combo.*）與人形盤卡（jk.renxing）。"""
    ids: list[str] = []
    for f in facts:
        if f.group != "健康":
            continue
        for line in f.note.split("；"):
            cid = next((f"jk.star.{sid}" for s, sid in STAR_IDS.items() if line.startswith(s)), None) \
                or next((v for k, v in COMBO_IDS.items() if line.startswith(f"組合「{k}」")), None)
            if cid and cid not in ids:
                ids.append(cid)
    if ids:
        ids.append("jk.renxing")
    return ids


# 什麼時候一定要附健康提醒：沒有特定問題（完整解讀）、或問題和健康／流年／整體運勢有關
import re as _re

HEALTH_ASK = _re.compile(r"健康|身體|身体|疾|病|痛|醫|医|開刀|手術|手术|睡|失眠|體質|体质|流年|大限|今年|明年|後年|后年|\d{4}|運勢|运势|整體|整体|全盤|總論|總體")


def wants_health(question: str | None) -> bool:
    return not question or bool(HEALTH_ASK.search(question))


def reminders(facts: list) -> list[dict]:
    """畫面用的健康提醒：正式清單（今年、明年各自重點關注在前）→ 觀察 → 天生體質 → 待確認；每則附年份與對應的卡。"""
    out = []
    for f in facts:
        if f.group != "健康":
            continue
        head = f.value.split("：", 1)[0]                      # 例「正式提醒＋中度參考」
        level = head.split("＋")[0]
        y = _re.search(r"\.(\d{4})\.", f.id)
        out.append({"id": f.id, "level": level if level in LEVEL_ORDER else "正式提醒", "level_text": head, "label": f.label,
                    "year": int(y.group(1)) if y else None, "value": f.value.split("：", 1)[-1], "note": f.note, "cards": card_ids([f])})
    group = lambda r: 0 if r["level"] in ("重點關注", "正式提醒") else LEVEL_ORDER.index(r["level"])   # noqa: E731
    out.sort(key=lambda r: (group(r), r["year"] or 0, LEVEL_ORDER.index(r["level"])))   # 正式清單先今年後明年
    return out
