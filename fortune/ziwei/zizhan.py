"""紫占（使用者 2026-12-17 同意的計畫，起盤法選 A、判吉凶、性別用上方資料）。

- 把問事當下的年月日時當成出生時間排一張紫微盤（占盤），照使用者的流派設定；只看占盤本身一層（不疊大限、流年、流月，
  不給健康與時機挑選）。命宮代表問事的人，所問的事看主看宮位（事項對照表，和問題模式同一張）。
- 主看宮位的壓力、推力沿用問題模式的計分（fortune/ziwei/cause.py，divination=True：占盤上的四化就是這件事，不標天生傾向）。
- 強弱分界：1000 個合成問事時間 × 十二宮的分佈（約前 25% 強、中間 42% 中、後 33% 弱），使用者 2026-12-17 同意直接用校正結果。
- 吉凶照使用者審定的表：壓力弱或無＋推力中或強＝吉；壓力中或強＋推力弱或無＝凶；兩邊都中或強＝吉凶參半；兩邊都弱或無＝平。
"""
from __future__ import annotations

from datetime import date

from fortune.birth import BirthInput

LEVELS = {"壓力": (5.5, 2.5), "推力": (5.0, 2.0)}
# 談一生個性的事實不給（身宮、命主、身主、五行局、來因宮）：紫占只看這件事
DROP = {"ziwei.body_palace", "ziwei.soul_star", "ziwei.body_star", "ziwei.five_class", "ziwei.laiyin_palace"}
KEEP_GROUPS = ("基本", "宮位", "三方四正", "四化", "自化", "飛化", "亮度", "格局（位置）", "格局")
CAUSE_ID = "zizhan.主因"
JUDGE_ID = "zizhan.吉凶"
MATTER_ID = "zizhan.事項"
HOW_LEVEL = ("紫占強弱（使用者 2026-12-17 同意直接用校正結果）：占盤只有一層，分數比本命盤低，另訂分界——"
             "壓力 5.5 分以上強、2.5 分以上中，推力 5 分以上強、2 分以上中，其餘弱（1000 個合成問事時間 × 十二宮，約四分之一強、三分之一弱）。")
HOW_JUDGE = ("紫占吉凶（使用者 2026-12-17 審定）：壓力弱或無、推力中或強＝吉；壓力中或強、推力弱或無＝凶；"
             "兩邊都中或強＝吉凶參半；兩邊都弱或無＝平。壓力與推力分開算、不互相抵銷。")


class ZizhanNeedsGender(ValueError):
    """紫占要用上方出生資料的性別（排盤需要陰陽男女）。"""
    code = "zizhan_needs_gender"

    def __init__(self):
        super().__init__("紫占要用上方資料的性別，請先在上方出生資料填性別")


def judge(neg: str, pos: str) -> str:
    """壓力、推力的強弱（強／中／弱／無）→ 吉凶（照使用者審定的表）。"""
    hard, help_ = neg in ("中", "強"), pos in ("中", "強")
    if help_ and not hard:
        return "吉"
    if hard and not help_:
        return "凶"
    if hard and help_:
        return "吉凶參半"
    return "平"


PLAIN = {"吉": "助力大於阻力，可以進行", "凶": "阻力明顯，先緩一緩或做好準備",
         "吉凶參半": "有機會也有卡點，看怎麼處理", "平": "沒有明顯起伏，照常進行"}


def zizhan_chart(birth: BirthInput, *, today: date | None = None, years_ahead: int = 2, school=None, _no_alt: bool = False):
    """問事當下的時間排出的占盤：只留本命這一層的事實（id 照紫微的 ziwei.*，查核與知識卡沿用紫微）。"""
    from fortune.chart import ziwei_chart
    if not birth.gender:
        raise ZizhanNeedsGender()
    person = birth.model_copy(update={"kind": "person"})
    zw = ziwei_chart(person, today=birth.birth_date, years_ahead=0, school=school)
    facts = []
    for f in zw.facts:
        if f.group not in KEEP_GROUPS or f.id.startswith(("ziwei.jiaji.", "ziwei.daxian.")) or f.id in DROP:
            continue
        if f.group == "四化":                          # 占盤的四化是問事當下的年干，不叫「生年」
            f = f.model_copy(update={"label": f.label.replace("生年", "占盤")})
        if f.id == "ziwei.gender":
            f = f.model_copy(update={"label": "問事人性別", "value": f.value.replace("男命", "男").replace("女命", "女")})
        elif f.id == "ziwei.lunar":
            f = f.model_copy(update={"label": "起盤時間（農曆）",
                                     "note": f.note + "；紫占：問事當下的時間當成出生時間排盤，四化用問事當下的年干"})
        facts.append(f)
    payload = dict(zw.payload, luck=None, zizhan=True, age=None)
    warnings = [w for w in zw.warnings if not any(k in w for k in ("大限", "小限", "童限", "歲"))]   # 占盤沒有運限
    return zw.model_copy(update={"system": "zizhan", "system_zh": "紫占", "facts": facts, "payload": payload, "warnings": warnings,
                                 "subject": f"問事・{birth.birth_date:%Y-%m-%d} {birth.birth_time:%H:%M}" if birth.birth_time else "問事"})


def as_ziwei(chart):
    """查核、挑知識卡沿用紫微的規則：把占盤當成紫微盤看。"""
    return chart.model_copy(update={"system": "ziwei"})
