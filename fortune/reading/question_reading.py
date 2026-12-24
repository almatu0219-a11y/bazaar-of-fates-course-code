"""問題模式（紫微，使用者 2026-12-17 同意的計畫）：問一個具體問題，只回答這件事。

流程：
1. 程式判斷問的是哪件事（事項對照表，關鍵字比對，不花 AI 費用）與時間（沒寫＝今年流年；寫了某年、某月照寫）。
   判斷不出來時（使用者選 A）：改用完整解讀，並在結果上方請使用者從「問題類型」選事項再問一次。
2. 只送相關資料：主宮與一起看的宮（含主宮三方四正）的宮位、飛化、疊宮、煞忌分級、引動宮位；健康事項才帶健康提醒；
   另加「月份定位」：逐月（指定某月時逐日）看四化有沒有打到主宮。
3. 回答固定四段：結論、可能發生的事（最多三件，附月份）、起因（一個主因，最多兩個）、最該注意的一件事；每段附依據。
八字、主題解讀、對話不走這裡（使用者決定先做紫微）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Iterator

from fortune.birth import BirthInput
from fortune.chart import ChartData, cast
from fortune.knowledge.store import Card, select_cards
from fortune.reading import llm
from fortune.reading import prompt as P
from fortune.reading.persona import Persona, load_persona
from fortune.reading.sections import chart_kind

PALACES = ["命宮", "兄弟宮", "夫妻宮", "子女宮", "財帛宮", "疾厄宮", "遷移宮", "交友宮", "官祿宮", "田宅宮", "福德宮", "父母宮"]


@dataclass(frozen=True)
class Matter:
    key: str
    name: str
    main: str                       # 主宮（本命宮名；問今年時看流年的同名宮）
    related: tuple[str, ...]        # 一起看的宮
    words: tuple[str, ...]          # 關鍵字（繁簡都放）


def _w(s: str) -> tuple[str, ...]:
    return tuple(x for x in s.split() if x)


PERSON = [
    Matter("docs", "文書申請", "父母宮", ("官祿宮", "交友宮"),
           _w("合約 合约 貸款 贷款 撥款 拨款 申請 申请 官司 訴訟 诉讼 簽約 签约 文件 證件 证件 核准 審核 审核 補助 补助 公文")),
    Matter("startup", "創業合夥", "官祿宮", ("命宮", "財帛宮", "兄弟宮", "田宅宮"),
           _w("創業 创业 開店 开店 合夥 合伙 合作 開公司 开公司 自己做 當老闆 当老板 做生意 開工 开工 動工 动工 開幕 开幕")),
    Matter("work", "工作", "官祿宮", ("命宮", "遷移宮", "財帛宮", "福德宮", "父母宮", "疾厄宮"),
           _w("換工作 换工作 離職 离职 辭職 辞职 升遷 升迁 升職 升职 求職 求职 找工作 面試 面试 上司 老闆 老板 主管 工作 職場 职场 "
              "轉職 转职 加薪 資遣 资遣 裁員 裁员 調職 调职 事業 事业")),
    Matter("love", "感情", "夫妻宮", ("官祿宮", "福德宮", "遷移宮", "子女宮", "田宅宮"),
           _w("感情 對象 对象 戀愛 恋爱 結婚 结婚 婚姻 分手 復合 复合 桃花 另一半 伴侶 伴侣 男友 女友 男朋友 女朋友 老公 老婆 離婚 离婚 "
              "相親 相亲 脫單 脱单 交往 喜歡的人 喜欢的人")),
    Matter("money", "錢財", "財帛宮", ("福德宮", "田宅宮", "子女宮"),
           _w("錢 钱 財運 财运 投資 投资 破財 破财 借錢 借钱 收入 存款 理財 理财 賺 赚 股票 負債 负债 欠債 欠债 財務 财务")),
    Matter("house", "房子", "田宅宮", ("子女宮", "遷移宮"),
           _w("買房 买房 房子 搬家 裝修 装修 租屋 租房 置產 置产 不動產 不动产 換屋 换屋 賣房 卖房")),
    Matter("study", "考試學業", "官祿宮", ("父母宮", "命宮"),
           _w("考試 考试 證照 证照 升學 升学 考上 學業 学业 讀書 读书 研究所 學校 学校 成績 成绩")),
    Matter("health", "健康", "疾厄宮", ("父母宮",),
           _w("健康 開刀 开刀 身體 身体 生病 住院 手術 手术 檢查 检查 病")),
    Matter("travel", "出外", "遷移宮", ("命宮", "疾厄宮"),
           _w("出國 出国 外派 出差 移民 旅行 旅遊 旅游 遠行 远行 外地 留學 留学")),
    Matter("people", "人際", "交友宮", ("兄弟宮",),
           _w("朋友 同事 小人 人際 人际 貴人 贵人 合不來 合不来 閨蜜 闺蜜")),
    Matter("parents", "父母長輩", "父母宮", ("疾厄宮", "兄弟宮"),
           _w("父母 爸爸 媽媽 妈妈 父親 父亲 母親 母亲 長輩 长辈 爸 媽 妈")),
    Matter("kids", "子女", "子女宮", ("田宅宮",),
           _w("孩子 小孩 子女 懷孕 怀孕 生子 兒子 儿子 女兒 女儿 求子 生小孩 寶寶 宝宝")),
]
COMPANY = [
    Matter("bank", "銀行與文書", "父母宮", ("官祿宮",),
           _w("銀行 银行 貸款 贷款 撥款 拨款 申請 申请 主管機關 主管机关 補助 补助 核准 審核 审核 合約 合约 簽約 签约 官司 公文 上游 總公司 总公司")),
    Matter("plant", "廠房與資產", "田宅宮", ("官祿宮",),
           _w("開工 开工 動工 动工 動土 动土 廠房 厂房 辦公室 办公室 店面 裝修 装修 搬遷 搬迁 買地 买地 資產 资产")),
    Matter("partner", "合作與客戶", "夫妻宮", ("兄弟宮", "交友宮"),
           _w("合作 客戶 客户 合夥 合伙 股東 股东 夥伴 伙伴 簽約對象")),
    Matter("staff", "員工", "交友宮", ("子女宮",),
           _w("員工 员工 招人 徵才 征才 離職 离职 人事 團隊 团队")),
    Matter("market", "市場與展店", "遷移宮", ("命宮",),
           _w("展店 市場 市场 外地 海外 出口 擴點 扩点 分店")),
    Matter("finance", "財務", "財帛宮", ("田宅宮", "福德宮"),
           _w("財務 财务 現金 现金 營收 营收 獲利 获利 成本 資金 资金 錢 钱")),
    Matter("ops", "營運", "官祿宮", ("命宮", "財帛宮"),
           _w("營運 营运 業績 业绩 生意 經營 经营 公司 擴張 扩张")),
]


def matters(kind: str | None) -> list[Matter]:
    return COMPANY if kind == "company" else PERSON


def classify(text: str | None, kind: str | None = "person", pick: str | None = None) -> Matter | None:
    """問題 → 事項；pick＝使用者手動選的事項 key（優先）。關鍵字命中最多的事項勝出，同分照表的順序。"""
    ms = matters(kind)
    if pick:
        return next((m for m in ms if m.key == pick), None)
    if not text:
        return None
    scored = [(sum(len(w) for w in m.words if w in text), -i, m) for i, m in enumerate(ms)]
    best = max(scored, key=lambda x: (x[0], x[1]))
    return best[2] if best[0] else None


_CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12, "正": 1, "冬": 11, "臘": 12, "腊": 12}


def when_of(text: str | None, today: date) -> str | None:
    """問題裡的時間 → 時段字串：某年某月→「2027-03」；某年→「year:2027」；沒寫時間→None（今年流年，月份看接下來 12 個月）。"""
    t = text or ""
    year, said, wrote = today.year, False, False          # said：指定了別的年份；wrote：有寫任何年份（含「今年」）
    if m := re.search(r"((?:19|20)\d\d)\s*年?", t):
        year, said, wrote = int(m.group(1)), True, True
    else:
        for k, v in {"今年": 0, "明年": 1, "後年": 2, "后年": 2, "去年": -1}.items():
            if k in t:
                year, said, wrote = today.year + v, k != "今年", True
                break
    mm = re.search(r"(?<!\d)(\d{1,2})\s*月", t) or re.search(r"(?:19|20)\d\d\s*[-/.]\s*(\d{1,2})(?!\d)", t)
    n = int(mm.group(mm.lastindex)) if mm else None
    if n is None and (m2 := re.search(r"(十[一二]?|[一二三四五六七八九])月", t)):
        n = _CN_NUM[m2.group(1)]
    if n and 1 <= n <= 12:
        if not wrote and n < today.month:                         # 完全沒寫年份、月份已經過去：指明年
            year += 1
        return f"{year}-{n:02d}"
    return f"year:{year}" if said else None


# ---------------------------------------------------------------- 只留相關資料
def palace_set(m: Matter) -> set[str]:
    """主宮、一起看的宮，加主宮的三方四正。"""
    i = PALACES.index(m.main)
    return {m.main, *m.related, *(PALACES[(i + k) % 12] for k in (4, 6, 8))}


_LINE = {p: ln for ln, ps in {"命遷": ("命宮", "遷移宮"), "兄友": ("兄弟宮", "交友宮"), "夫官": ("夫妻宮", "官祿宮"),
                              "子田": ("子女宮", "田宅宮"), "財福": ("財帛宮", "福德宮"), "父疾": ("父母宮", "疾厄宮")}.items() for p in ps}
_ALWAYS = ("基本", "四化", "大限", "流年", "亮度", "流月", "流日", "指定時段", "時機挑選", "三層疊宮", "小限")


def keep(f, m: Matter, S: set[str]) -> bool:
    tail = f.id.rsplit(".", 1)[-1]
    if f.group in _ALWAYS:
        return True
    if f.group == "健康":
        return m.key == "health"
    if f.id.startswith("ziwei.ganqing."):
        return m.key == "love"
    if f.id.startswith("ziwei.yindong."):
        return tail == "重點" or tail in {_LINE[p] for p in S}
    if f.id.startswith("ziwei.shaji."):
        return tail == "最要注意" or tail == m.main
    if f.id.startswith("ziwei.sanfang."):
        return tail == m.main
    if f.id.startswith("ziwei.overlay.") and tail in ("sihua", "feiji"):
        return True
    return tail in S or any(p in f.id for p in S if f.group in ("格局（位置）",))


def slim(chart: ChartData, m: Matter) -> ChartData:
    S = palace_set(m)
    return chart.model_copy(update={"facts": [f for f in chart.facts if keep(f, m, S)]})


def _timing(birth: BirthInput, chart: ChartData, period, m: Matter, school) -> list:
    """period＝None：從今天起接下來 12 個月（問今年、沒寫時間時，避免列出已經過去的月份）。"""
    """月份定位：逐月（指定某月、31 天內時再逐日）看四化有沒有打到主宮（流年的同名宮）。"""
    from datetime import timedelta, timezone
    from fortune.chart import Fact
    from fortune.period import _ziwei_months
    from fortune.ziwei import engine as Z, shiji as SJ
    zc = Z.cast(birth, school=school)
    tz = birth.tz or timezone(timedelta(hours=8))
    purpose = [("問題", f"{m.name}（問題模式）", (m.main,), m.key)]
    if period.span and period.days > 31:
        months, start, end = _ziwei_months(period, school.ziwei.leap_month), period.start, period.end
    elif period.year:
        y = period.label_year
        months, start, end = {y: list(range(1, 13))}, date(1900, 1, 1), date(2200, 1, 1)
    else:
        months, start, end = _ziwei_months(period, school.ziwei.leap_month), period.start, period.end
    out = SJ.month_facts(zc, months, max(start, birth.birth_date), end, school.ziwei, tz, Fact, purpose,
                         cur_of=SJ.cur_fn(birth, school), company=birth.is_company)
    if not period.year and (period.daily or not period.span):
        out += SJ.day_facts(zc, [d for d in period.each_day() if d >= birth.birth_date], school.ziwei, Fact, purpose)
    return out


# ---------------------------------------------------------------- 提示詞
SECTIONS = [("answer", "結論"), ("events", "可能發生的事"), ("cause", "起因"), ("watch", "最該注意的一件事")]
LENGTH = {"answer": "80–150", "events": "200–400", "cause": "150–250", "watch": "100–200"}
JOB = {
    "answer": "一兩句直接回答問的事（例如「今年換工作的條件比去年好，但年中以前先別動」），再用一句說最主要的理由",
    "events": "最多三件最可能發生的事，每件一行開頭寫「1.」「2.」，用「宮位＋星＋四化」講出具體情境（例如「主管交付新任務，壓力變大但有表現機會」），"
              "每件都寫大概的月份（照月份定位；沒有集中的月份就寫「整年都有影響」）和強弱（照程式判斷的主因那條事實）",
    "cause": "這件事主要是怎麼引起的：只寫「程式判斷的主因」那條事實裡的主因（一條或兩條），講清楚是哪個人事或哪個領域引起的、怎麼牽動到這件事；"
             "推力也在那條事實裡，可以一句帶過；依據一定要列 ziwei.question.主因",
    "watch": "只講一件最該注意的事，要具體到做什麼、什麼時候（例如「3 月和 8 月簽約前把條件寫清楚」），不可列一串注意事項；"
             "時間用「最該注意與最有利的月份」（ziwei.shiji.focus.問題）裡最該注意的月份，依據要列它",
}


def output_format() -> str:
    body = "\n\n".join(f"## {t}\n（內文 {LENGTH[k]} 字：{JOB[k]}）\n依據：事實id, 事實id, ...\n知識卡：卡id, 卡id（沒有就寫「無」）" for k, t in SECTIONS)
    return f"輸出格式（嚴格遵守，{len(SECTIONS)} 段都要有，段名照下面一字不改，順序固定，不加其他標題）：\n\n{body}\n"


QUESTION_MODE_RULE = (
    "- 這是「問題模式」：整篇只回答命主問的這一件事，不寫性格、一生總論或其他主題；其他宮只有在直接牽動這件事時才一句帶過。\n"
    "- 程式已經判斷好這件事看哪一宮（主宮）、一起看哪幾宮、看哪段時間，照它看，不要換宮；問今年時，主宮看的是流年的同名宮（照疊宮事實），本命同名宮是底子。\n"
    "- 精準優先：每件事都要講出具體會遇到的情境，不可只寫「留意變化」「注意人際」這種範圍很廣的話；"
    "月份照「時機挑選（問題模式）」那條事實的有利、要避開月份寫，它沒列的月份不可自己推。\n"
    "- 主因和強弱由程式算好，在「程式判斷的主因」那條事實（ziwei.question.主因）：起因段只寫它列的主因，不可換成別的、也不可把其他飛入來源並列；"
    "壓力、推力各自的強弱照寫，不可自己改；壓力和推力同時存在，兩邊都要讓命主知道，不互相抵銷。"
    "標「天生傾向」的是本來的個性或底子，不是這段時間的起因。\n"
    "- 「可能發生的事」要從「可能的樣子」（在 ziwei.question.主因、ziwei.question.月份事件 兩條事實裡）挑情境來寫，"
    "可以依盤上的星改寫得更貼切，但不可換成那裡沒有的事件類型；寫到要避開的月份時，依那個月是化忌入還是沖主宮用對應那一句；有利的月份依那個月是化祿、化權還是化科入主宮，用對應那一句。\n"
    "- 強弱的說法：強的可以說「最可能」「很明顯」，中的說「容易」，弱的說「有機會」「影響不大」；仍不可說保證、百分之百或一定會。\n")


def system_prompt(persona: Persona, kind: str | None, m: Matter) -> str:
    rules = "\n".join(f"- {r}" for r in persona.tone_rules) or "- 只根據提供的事實與知識卡說話"
    avoid = persona.avoid({"醫療": "醫療診斷", "投資": "投資標的或進出時機", "法律": "法律結論", "生死": "壽命生死"})
    company = (P.company_rule("ziwei") + "\n") if kind == "company" else ""
    health = P.HEALTH_RULE if m.key == "health" and kind != "company" else ""
    from fortune.ziwei.layers import XIAOXIAN_REF_MATTERS, XIAOXIAN_REF_RULE
    from fortune.ziwei import star_traits as ST
    if m.key in XIAOXIAN_REF_MATTERS and kind != "company":
        health += XIAOXIAN_REF_RULE
    return f"""你是命理師「{persona.name}」。{persona.style}

硬規則：
{rules}
- 你不會排盤。盤面已由程式算好，列在「盤面事實」裡，每條前面有 [id]。你只能解讀這些事實，不可自行推算干支、星曜、宮位、流月或流日。
- 每一段的「依據」只能寫出現在盤面事實裡的 id；「知識卡」只能寫我提供的卡 id。沒有依據的句子不要寫。
- 不判吉凶：不寫「吉」「凶」「大吉」「不利」這類定論，也不打分數。
- 不談{avoid}；不說「保證」「百分之百」「一定會」。
- 資料不足（時辰不明、性別未填）時，相關判斷要明說「資料不足」，不要補猜。
{QUESTION_MODE_RULE}{ST.RULE}{company}{P.BRIGHTNESS_RULE}{health}{P.PLAIN_RULE}- 用繁體中文，口語但不輕浮。

{output_format()}"""


def user_prompt(chart: ChartData, cards: list[Card], focus: str, m: Matter, when_text: str) -> str:
    cards_text = "\n\n".join(c.brief() for c in cards) or "（無）"
    return f"""命主：{P.ai_subject(chart)}
系統：{chart.system_zh}
流派：{chart.school.get('summary', '課程預設')}

=== 命主問的事 ===
{focus}

=== 程式判斷 ===
事項：{m.name}；主宮：{m.main}；一起看：{'、'.join(m.related)}（另含主宮的三方四正）；時間：{when_text}

=== 盤面事實（唯一可用的依據，已只留和這件事有關的部分）===
{chart.facts_text()}

=== 知識卡（唯一可引用的卡）===
{cards_text}

請依格式回答這個問題。"""


def parse(text: str):
    from fortune.reading.report import Section, _split_by_titles, split_ids
    found: dict[str, Any] = {}
    for key, body in _split_by_titles(text, {t: k for k, t in SECTIONS}):
        if key in found:
            continue
        ev = re.search(r"^\s*依據[：:]\s*(.*)$", body, re.M)
        cd = re.search(r"^\s*知識卡[：:]\s*(.*)$", body, re.M)
        content = re.sub(r"^\s*(方向|依據|知識卡)[：:].*$", "", body, flags=re.M)
        content = re.sub(r"^\s*#{1,6}\s*", "", content, flags=re.M)
        content = re.sub(r"\n{3,}", "\n\n", content).strip()
        found[key] = Section(key=key, title=dict(SECTIONS)[key], direction="", direction_reason="", text=content,
                             evidence=split_ids(ev.group(1)) if ev else [], cards=split_ids(cd.group(1)) if cd else [])
    return [found.get(k) or Section(key=k, title=t, direction="", direction_reason="", text="（本段缺漏：模型未依格式輸出）")
            for k, t in SECTIONS]


def mock_text(chart: ChartData, m: Matter, persona: Persona) -> str:
    """離線示範：照程式整理的事實拼出四段（不是真的解讀）。"""
    have = {f.id: f for f in chart.facts}
    pick = lambda *ids: [i for i in ids if i in have]  # noqa: E731
    timing = next((i for i in have if i.startswith("ziwei.shiji.month.問題")), None)
    feiru = f"ziwei.feiru.{m.main}"
    parts = {
        "answer": (f"（離線示範・{persona.name}）{m.name}這件事看{m.main}。", pick(f"ziwei.palace.{m.main}", f"ziwei.sanfang.{m.main}")),
        "events": ((have[timing].value if timing else "照月份定位整理。"), pick(*(x for x in [timing] if x))),
        "cause": ((have[CAUSE_ID].value if CAUSE_ID in have else "照飛入來源整理主因。"), pick(CAUSE_ID, feiru)),
        "watch": ("挑要避開的月份裡最近的一個，事先準備。", pick(*(x for x in [timing] if x))),
    }
    out = []
    for k, t in SECTIONS:
        text, ids = parts[k]
        ids = ids or [chart.facts[0].id]
        out.append(f"## {t}\n{text}\n依據：{', '.join(ids)}\n知識卡：無\n")
    return "\n".join(out)


# ---------------------------------------------------------------- 主因（程式排序，使用者 2026-12-17 同意）
CAUSE_ID = "ziwei.question.主因"


def _ref(period, today: date) -> tuple[int, date]:
    """這次看的流年（農曆年）與算大限用的日期。"""
    from fortune.chart import _lunar_year_of
    if period.year:
        y = period.label_year
        return y, date(y, 7, 1)
    if period.span and period.days > 31 and period.start <= today <= period.end:   # 沒寫時間：今年
        return _lunar_year_of(today), today
    mid = period.start + (period.end - period.start) / 2
    return _lunar_year_of(mid), mid


def cause_fact(birth: BirthInput, period, today: date, m: Matter, school):
    from fortune.chart import Fact, daxian_age
    from fortune.ziwei import cause as CZ, engine as Z
    try:
        year, ref = _ref(period, today)
        c = Z.cast(birth, school=school, today=ref)
        cur = c.current_daxian(daxian_age(birth.birth_date, ref, school)) if "gender" not in c.missing else None
        r = CZ.score(c, cur, year, m.main, school.ziwei.sihua_variant)
    except Exception:                                    # 主因算不出來時照舊（AI 照規則自己整理），不讓整篇失敗
        return [], None
    lv = r["level"]
    from fortune.ziwei import events as EV
    company = birth.is_company

    seen: set[str] = set()

    from fortune.ziwei import star_traits as ST

    def look(i):
        e = EV.lookup(i.hua, i.ev, m.main, m.key, company) if i.ev and i.hua else None
        st = ST.tag(i.text)                              # 星曜特性（2026-12-24）
        if not e or e in seen:
            return ("；可能的樣子同上" if e else "") + st
        seen.add(e)
        return f"；可能的樣子：{e}" + st
    main = "；".join(f"{i.text}（從哪裡來：{i.source}{look(i)}）" for i in r["causes"]) or "沒有明顯的壓力來源"
    push = "；".join(f"{i.text}（從哪裡來：{i.source}{look(i)}）" for i in r["push"]) or "沒有明顯的推力"
    others = [i for i in r["items"] if i not in r["causes"] and i not in r["push"]][:6]
    note = ("其他因素（分數由高到低）：" + "；".join(f"{i.side}・{i.text}" + ("（天生傾向）" if i.born else "") for i in others)
            if others else "沒有其他因素")
    fact = Fact(id=CAUSE_ID, group="問題主因", label=f"程式判斷的主因（{m.name}，看 {year} 流年{m.main}）",
                value=f"主因：{main}；壓力{lv['壓力']}（{r['total']['壓力']:g} 分）。推力：{push}；推力{lv['推力']}（{r['total']['推力']:g} 分）",
                note=note, how=CZ.HOW)
    month = EV_month(m, company)
    yb = (year - 4) % 12                                 # 流年主看宮位在本命哪一宮，宮內的星也照特性表說
    mp = next(p for p in c.palaces if Z.BRANCHES.index(p.branch) == (yb - Z.PALACE_NAMES.index(m.main)) % 12)

    info = {"cause": [{"text": i.text, "source": i.source} for i in r["causes"]],
            "push": [{"text": i.text, "source": i.source} for i in r["push"]],
            "level": lv, "score": r["total"], "year": year,
            "star_ctx": (mp.major + mp.lucky, f"流年{m.main}（本命{mp.name}）")}
    return [fact] + ([month] if month else []), info


EVENT_ID = "ziwei.question.月份事件"


def EV_month(m: Matter, company: bool):
    """時機挑選各月的原因（化忌入、沖，化祿、化權、化科入主看宮位）在這件事上可能的樣子（事件對照表）。"""
    from fortune.chart import Fact
    from fortune.ziwei import events as EV
    into, chong = (EV.lookup("化忌", x, m.main, m.key, company) for x in ("入", "沖"))
    good = [(h, EV.lookup(h, "入", m.main, m.key, company)) for h in ("化祿", "化權", "化科")]
    good = [(h, e) for h, e in good if e]
    if not (into or chong or good):
        return None
    return Fact(id=EVENT_ID, group="問題主因", label=f"各月可能的樣子（{m.name}）",
                value=(f"要避開・化忌入流年{m.main}的月份：{into}｜要避開・化忌入流年{EV.OPPOSITE[m.main]}、沖{m.main}的月份：{chong}"
                       + "".join(f"｜有利・{h}入流年{m.main}的月份：{e}" for h, e in good)),
                note="對照時機挑選（問題模式）那條事實裡各月的原因寫：要避開的月份看是化忌入還是沖；有利的月份看是化祿、化權還是化科入主宮，"
                     "同一個月有好幾種時挑最主要的一句、其他一句帶過", how=EV.HOW)


# ---------------------------------------------------------------- 流程
def _prepare(birth: BirthInput, focus: str, m: Matter, period_s: str | None, today: date | None, school):
    from fortune.period import parse_period, period_chart
    from fortune.school import resolve as _resolve_school
    from fortune.ziwei.layers import filter_chart
    from datetime import timedelta
    from fortune.period import Period
    school = school or _resolve_school()
    today = today or date.today()
    period_s = period_s or when_of(focus, today)
    if period_s is None:                                         # 沒寫時間：今年流年（和完整解讀同一份事實），月份看接下來 12 個月
        chart = filter_chart(cast("ziwei", birth, today=today, school=school), "liunian")
        period = Period(today, today + timedelta(days=364), None, span=True)
        when_text = f"今年流年；月份看接下來 12 個月（國曆 {today:%Y/%m/%d}–{period.end:%Y/%m/%d}）"
        period_key = ""
    else:
        period = parse_period(period_s, birth)
        chart = period_chart("ziwei", birth, period, school=school)
        when_text = period.text if not period.year else f"{period.label_year} 流年（國曆各月見月份定位）"
        period_key = period.key
    chart = chart.model_copy(update={"facts": chart.facts + _timing(birth, chart, period, m, school)})
    chart = slim(chart, m)
    cf, info = cause_fact(birth, period, today, m, school)
    if cf:
        chart = chart.model_copy(update={"facts": chart.facts + cf})
        from fortune.chart import Fact as _F
        from fortune.ziwei import star_traits as ST
        stars, where = info.pop("star_ctx", ([], m.main))
        texts = [f.value + " " + (f.note or "") for f in chart.facts if f.id.startswith(("ziwei.question.主因", "ziwei.shiji."))]
        sf = ST.fact(texts, stars, where, _F)
        if sf:
            chart = chart.model_copy(update={"facts": chart.facts + [sf]})
    from fortune.ziwei.layers import XIAOXIAN_REF_MATTERS, xiaoxian_ref_fact
    if m.key in XIAOXIAN_REF_MATTERS:                            # 感情、子女另附當年小限（2026-12-23，只當參考）
        y, ref = _ref(period, today)
        xf = xiaoxian_ref_fact(birth, y, m.key, school, ref)
        if xf:
            chart = chart.model_copy(update={"facts": chart.facts + [xf]})
    S = palace_set(m)
    cards = [c for c in select_cards(chart, limit=12) if not c.id.startswith(("gong.", "qiye.gong.")) or any(p in (c.name + " ".join(c.keywords)) for p in S)]
    persona = load_persona()
    period = period if period_key else None
    sp = system_prompt(persona, chart_kind(chart), m)
    up = user_prompt(chart, cards, focus, m, when_text)
    return chart, (period, period_key, info), cards, persona, sp, up, when_text


def _finish(chart: ChartData, per, m: Matter, persona: Persona, res: llm.LLMResult, when_text: str, focus: str):
    from fortune.reading.checks import run_checks
    from fortune.reading.report import Reading, attach_evidence
    from fortune.ziwei.health import reminders
    from fortune.ziwei.shiji import block
    r = Reading(system="ziwei", system_zh=f"{chart.system_zh}・問題解讀", subject=chart.subject, persona=persona.name,
                sections=parse(res.text), disclaimer=persona.disclaimer, raw_text=res.text,
                cost_usd=res.cost_usd, backend=res.backend, model=res.model, byok=res.byok,
                usage={"input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cache_read_tokens": res.cache_read_tokens},
                warnings=list(chart.warnings), period=per[1], period_text=f"{m.name}（{m.main}）・{when_text}")
    r.question = {"matter": m.key, "name": m.name, "main": m.main, "related": list(m.related), "when": when_text, **(per[2] or {})}
    if res.truncated:
        r.warnings = r.warnings + ["模型輸出達 token 上限被截斷（已重試一次）"]
    r.checks = run_checks(r, chart)
    cause = next((x for x in r.sections if x.key == "cause"), None)
    if per[2] and cause and CAUSE_ID not in cause.evidence and "本段缺漏" not in cause.text:
        r.warnings = r.warnings + ["起因段沒有引用程式判斷的主因（ziwei.question.主因），內容可能是 AI 自己挑的原因，請以上方的程式判斷為準"]
    if m.key == "health" and chart_kind(chart) != "company":
        r.health = reminders(chart.facts)
    r.timing = block(chart.facts)
    return attach_evidence(r, chart)


def make(birth: BirthInput, focus: str, m: Matter, *, period: str | None = None, today: date | None = None, school=None,
         situation: str | None = None):
    from fortune.reading.report import with_situation
    chart, per, cards, persona, sp, up, when_text = _prepare(birth, focus, m, period, today, school)
    res = llm.complete(sp, up + P.situation_block(situation), fallback=lambda: mock_text(chart, m, persona))
    return with_situation(_finish(chart, per, m, persona, res, when_text, focus), situation), chart


def stream(birth: BirthInput, focus: str, m: Matter, *, period: str | None = None, today: date | None = None, school=None,
           provider=None, situation: str | None = None) -> Iterator[Any]:
    from fortune.reading.report import with_situation
    chart, per, cards, persona, sp, up, when_text = _prepare(birth, focus, m, period, today, school)
    for item in llm.stream(sp, up + P.situation_block(situation), fallback=lambda: mock_text(chart, m, persona), provider=provider):
        if isinstance(item, llm.LLMResult):
            yield with_situation(_finish(chart, per, m, persona, item, when_text, focus), situation), chart
        else:
            yield item


UNKNOWN_NOTE = "看不出這個問題問的是哪件事，已先改用完整解讀；可以在「問題類型」選一個事項，再問一次就只回答這件事。"
