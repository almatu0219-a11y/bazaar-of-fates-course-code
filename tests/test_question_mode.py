"""問題模式（紫微，使用者 2026-12-17 同意的計畫）：只回答問的那件事。"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fortune.birth import BirthInput
from fortune.reading import question_reading as Q
from fortune.reading.report import make_reading, stream_reading

TODAY = date(2026, 12, 17)
MEI = BirthInput(name="測", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北")
CO = BirthInput(kind="company", name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北")


@pytest.mark.parametrize("q,key", [
    ("今年換工作好嗎？", "work"), ("老闆會不會加薪", "work"), ("想跟朋友合夥開店", "startup"), ("今年感情如何", "love"),
    ("借钱给朋友好吗", "money"), ("明年3月搬家好嗎？", "house"), ("貸款什麼時候會過", "docs"), ("證照考得上嗎", "study"),
    ("開刀時間", "health"), ("今年適合出國嗎", "travel"), ("同事是不是小人", "people"), ("媽媽身體", "parents"), ("想懷孕", "kids")])
def test_classify_person(q, key):
    assert Q.classify(q).key == key


@pytest.mark.parametrize("q,key", [("銀行何時撥款", "bank"), ("哪個月開工", "plant"), ("客戶合作", "partner"),
                                   ("要不要招人", "staff"), ("海外展店", "market"), ("現金流", "finance"), ("今年業績", "ops")])
def test_classify_company(q, key):
    assert Q.classify(q, "company").key == key


def test_classify_unknown_and_manual_pick():
    assert Q.classify("你好嗎") is None
    assert Q.classify("你好嗎", pick="love").key == "love"
    assert Q.classify("今年業績", "company", pick="love") is None          # 手動選錯組（個人事項用在公司盤）不採用


@pytest.mark.parametrize("q,want", [("今年換工作", None), ("今年3月", "2026-03"), ("三月開刀", "2027-03"), ("明年3月", "2027-03"),
                                    ("2027年", "year:2027"), ("2027年5月簽約", "2027-05"), ("十二月搬家", "2026-12"), ("後年考試", "year:2028")])
def test_when_of(q, want):
    assert Q.when_of(q, TODAY) == want


def test_question_reading_four_sections_and_slim():
    r, c = make_reading("ziwei", MEI, focus="今年換工作好嗎？", question_mode=True, today=TODAY)
    assert r.system_zh.endswith("問題解讀") and [s.title for s in r.sections] == ["結論", "可能發生的事", "起因", "最該注意的一件事"]
    assert r.question["main"] == "官祿宮" and "接下來 12 個月" in r.question["when"]
    assert all(s.evidence for s in r.sections)
    S = Q.palace_set(Q.classify("今年換工作好嗎？"))
    pal = {f.id.rsplit(".", 1)[-1] for f in c.facts if f.id.startswith("ziwei.palace.")}
    assert pal <= S and "兄弟宮" not in pal
    assert not any(f.group == "健康" for f in c.facts)                     # 不是健康問題就不帶健康提醒
    assert [s for s in c.facts if s.id.startswith("ziwei.shaji.")] and all(
        f.id.rsplit(".", 1)[-1] in ("官祿宮", "最要注意") for f in c.facts if f.id.startswith("ziwei.shaji."))
    t = next(x for x in r.timing if x["id"] == "ziwei.shiji.month.問題")
    assert "2026/12/17" in t["value"] or "2027/" in t["value"]               # 從今天起往後 12 個月
    full, fc = make_reading("ziwei", MEI, focus="今年換工作好嗎？", today=TODAY)   # 沒勾問題模式：完整解讀照舊
    assert len(full.sections) >= 6 and len(c.facts) < len(fc.facts) * 0.7


def test_question_month_gives_days_and_health_keeps_reminders():
    r, c = make_reading("ziwei", MEI, focus="明年3月開刀好嗎？", question_mode=True, today=TODAY)
    assert r.question["name"] == "健康" and r.period == "2027-03"
    assert any(x["id"] == "ziwei.shiji.day.問題" for x in r.timing)
    assert any(f.group == "健康" for f in c.facts)


def test_unknown_question_falls_back_to_full_reading():
    r, _ = make_reading("ziwei", MEI, focus="你好嗎", question_mode=True, today=TODAY)
    assert r.warnings[0] == Q.UNKNOWN_NOTE and len(r.sections) >= 6


def test_company_bank_question_and_stream():
    items = list(stream_reading("ziwei", CO, focus="2027年銀行哪個月撥款？", question_mode=True, today=TODAY))
    r, c = items[-1]
    assert r.question["main"] == "父母宮" and r.question["name"] == "銀行與文書"
    assert "主管機關、銀行" in Q.system_prompt(Q.load_persona(), "company", Q.classify("銀行", "company"))


def test_bazi_and_topic_not_affected():
    r, _ = make_reading("bazi", MEI, focus="今年換工作好嗎？", question_mode=True, today=TODAY)
    assert "問題解讀" not in r.system_zh
    r, _ = make_reading("ziwei", MEI, focus="今年換工作好嗎？", question_mode=True, topic="career", today=TODAY)
    assert "專題" in r.system_zh


def test_api_question_mode():
    from fortune.api.main import app
    res = TestClient(app).post("/api/reading", json={"system": "ziwei", "birth": MEI.model_dump(mode="json"),
                                                     "focus": "今年感情如何？", "question_mode": True})
    assert res.status_code == 200
    d = res.json()
    assert d["question"]["matter"] == "love" and d["sections"][0]["title"] == "結論"


# ---------------------------------------------------------------- 主因與強弱（程式排序，使用者 2026-12-17 定版）
def test_cause_levels_and_weights():
    from fortune.ziwei import cause as CZ
    assert CZ.WEIGHT == {"本命": 1, "大限": 2, "流年": 3}
    assert [CZ.level("壓力", x) for x in (32, 31.5, 19, 18.5, 0)] == ["強", "中", "中", "弱", "無"]
    assert [CZ.level("推力", x) for x in (30, 16.5, 16)] == ["強", "中", "弱"]
    assert not set(CZ.MINOR_BAD) & set(CZ.MINOR_GOOD)
    assert not {"華蓋", "咸池", "天姚"} & (set(CZ.MINOR_BAD) | set(CZ.MINOR_GOOD))   # 中性，不計分


def test_cause_score_rules():
    from fortune.chart import daxian_age
    from fortune.school import resolve
    from fortune.ziwei import cause as CZ, engine as Z
    s = resolve()
    ref = date(2027, 7, 1)
    for b in (MEI, CO, BirthInput(name="測", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北")):
        c = Z.cast(b, school=s, today=ref)
        cur = c.current_daxian(daxian_age(b.birth_date, ref, s))
        for main in ("官祿宮", "父母宮", "財帛宮"):
            r = CZ.score(c, cur, 2027, main, s.ziwei.sihua_variant)
            assert 1 <= len(r["causes"]) <= 2 and all(i.side == "壓力" and not i.born for i in r["causes"])
            if len(r["causes"]) == 2:
                assert r["causes"][1].score >= 0.8 * r["causes"][0].score
            assert r["items"] == sorted(r["items"], key=lambda i: -i.score)
            assert all(i.born == (i.layer == "本命" and "生年" in i.text and "入" in i.text and "流年" not in i.text and "大限" not in i.text)
                       for i in r["items"] if i.born)
            assert r["total"]["壓力"] == sum(i.score for i in r["items"] if i.side == "壓力")


def test_question_reading_carries_program_cause():
    r, c = make_reading("ziwei", MEI, focus="今年換工作好嗎？", question_mode=True, today=TODAY)
    f = next(x for x in c.facts if x.id == Q.CAUSE_ID)
    assert f.value.startswith("主因：") and "壓力" in f.value and "推力" in f.value
    assert r.question["level"]["壓力"] in ("強", "中", "弱", "無") and r.question["cause"]
    assert Q.CAUSE_ID in next(s for s in r.sections if s.key == "cause").evidence
    assert not any("沒有引用程式判斷的主因" in w for w in r.warnings)
    sp = Q.system_prompt(Q.load_persona(), "person", Q.classify("今年換工作好嗎？"))
    assert "ziwei.question.主因" in sp and "不可自己改" in sp and "化忌先於化祿" not in sp


def test_warns_when_ai_ignores_program_cause():
    from fortune.reading import llm
    m = Q.classify("今年換工作好嗎？")
    chart, per, cards, persona, sp, up, when_text = Q._prepare(MEI, "今年換工作好嗎？", m, None, TODAY, None)
    other = next(f.id for f in chart.facts if f.id != Q.CAUSE_ID)
    text = "\n".join(f"## {t}\n內容\n依據：{other}\n知識卡：無\n" for _, t in Q.SECTIONS)
    r = Q._finish(chart, per, m, persona, llm.LLMResult(text=text, backend="mock"), when_text, "今年換工作好嗎？")
    assert any("沒有引用程式判斷的主因" in w for w in r.warnings)


def test_no_course_wording_in_reading():
    from fortune.reading import prompt as P
    assert "課程範例" in P.PLAIN_RULE and "不要寫出這些字" in P.PLAIN_RULE
    assert "課程示範的對照" not in P.company_rule("ziwei")
    r, _ = make_reading("ziwei", CO, focus="", today=TODAY)
    assert "課程" not in "".join(s.text for s in r.sections)


# ---------------------------------------------------------------- 宮位 × 四化事件對照（第一批：化忌入、化忌沖）
FORBIDDEN = ("外遇", "出軌", "小三", "正宮", "牢籠", "冷血", "外貌協會", "靈異", "毀了", "回扣", "元配", "第三者", "婚外情", "賣肝",
             "逆來順受", "賭徒", "孤寡", "癌", "偏門", "肉慾", "官非", "酒色財氣", "缺乏擔當", "壁癌", "選錯人", "一定", "保證", "百分之百",
             "股票", "基金", "加密", "腫瘤", "手術")


def test_event_table_first_batch_coverage_and_wording():
    from fortune.ziwei import events as EV, engine as Z
    assert len(EV.EVENTS) == 60 and {k[:2] for k in EV.EVENTS} == {("化忌", "入"), ("化忌", "沖"), ("化祿", "入"), ("化權", "入"), ("化科", "入")}   # 24＋12＋24
    for p in Z.PALACE_NAMES:
        for hua, mode in (("化忌", "入"), ("化忌", "沖"), ("化祿", "入"), ("化權", "入"), ("化科", "入")):
            row = EV.EVENTS[(hua, mode, p)]
            assert row["其他"] and row["公司"]
            for kind in ("person", "company"):                      # 主看宮位是這一宮的事項，每一件都要有情境
                for m in Q.matters(kind):
                    if m.main == p:
                        assert m.key in row, (mode, p, m.key)
            for text in row.values():
                assert not [w for w in FORBIDDEN if w in text.replace("不一定", "")], (mode, p, text)   # 「不一定」是緩和語氣，可以
    assert "就醫檢查" in EV.EVENTS[("化忌", "入", "疾厄宮")]["health"]
    assert EV.lookup("化忌", "入", "父母宮", "bank", True).startswith("銀行") and EV.lookup("化祿", "沖", "父母宮", "bank") is None
    assert all("醫師評估" in EV.EVENTS[(h, "入", "子女宮")]["kids"] for h in ("化祿", "化權", "化科"))
    assert EV.lookup("化忌", "沖", "命宮", None, True) == EV.EVENTS[("化忌", "沖", "命宮")]["公司"]


def test_question_reading_gets_event_scenarios():
    r, c = make_reading("ziwei", CO, focus="2027年銀行哪個月撥款？", question_mode=True, today=TODAY)
    month = next(f for f in c.facts if f.id == Q.EVENT_ID)
    assert "補件" in month.value and "沖父母宮" in month.value and all(f"有利・{h}入流年父母宮" in month.value for h in ("化祿", "化權", "化科"))
    cause = next(f for f in c.facts if f.id == Q.CAUSE_ID)
    assert "可能的樣子" in cause.value
    sp = Q.system_prompt(Q.load_persona(), "company", Q.classify("銀行", "company"))
    assert "ziwei.question.月份事件" in sp and "不可換成那裡沒有的事件類型" in sp


# ---------------------------------------------------------------- 月份輕重（使用者 2026-12-17：疊忌、流月羊陀、流月命宮都算；全部套用；宮名照流年）
def test_month_levels_and_score_parts():
    from fortune.chart import daxian_age
    from fortune.school import resolve
    from fortune.ziwei import engine as Z, shiji as SJ
    assert SJ.MONTH_LEVELS == {"壓力": (5.0, 3.0), "推力": (4.0, 3.0)}
    assert [SJ.month_level("壓力", x) for x in (5, 4, 3, 2)] == ["強", "中", "中", "弱"]
    assert [SJ.month_level("推力", x) for x in (4, 3, 2)] == ["強", "中", "弱"]
    s = resolve()
    c = Z.cast(CO, school=s, today=date(2027, 7, 1))
    cur = c.current_daxian(daxian_age(CO.birth_date, date(2027, 7, 1), s))
    seen = set()
    for stem in Z.STEMS:
        for n in range(1, 13):
          for T in Z.PALACE_NAMES:
            neg, pos, wn, wp, en, ep = SJ.month_score(c, stem, 2027, {n}, (T,), cur, s.ziwei)
            pts = {"沖": 2, "疊": 2, "化忌入": 3, "流月擎羊": 1, "流月陀羅": 1, "流月命宮": 1}   # 「沖」的理由也含「化忌入」，先比對
            assert neg == sum(next(v for k, v in pts.items() if k in w) for w in wn)
            assert (en is None) == (not any("化忌" in w and "疊" not in w for w in wn))
            seen |= {next(k for k in pts if k in w) for w in wn}
    assert {"化忌入", "沖", "疊", "流月命宮"} <= seen and ("流月擎羊" in seen or "流月陀羅" in seen)


def test_focus_months_follow_topic_question_and_chat():
    from fortune.reading.period_reading import make_period_reading
    from fortune.reading.topic_reading import make_topic_reading
    from fortune.chat import session as S
    r, _ = make_topic_reading("ziwei", MEI, "love", period="year:2027", focus="哪個月感情最好？", today=TODAY)
    assert [t["id"] for t in r.timing] == ["ziwei.shiji.focus.問題", "ziwei.shiji.month.問題"] and "夫妻宮" in r.timing[0]["label"]
    assert "可能的樣子" in r.timing[0]["value"]
    r, _ = make_topic_reading("ziwei", CO, "wealth", period="year:2027", focus="哪個月現金比較緊？", today=TODAY)
    assert "財帛宮" in r.timing[0]["label"]
    r, _ = make_period_reading("ziwei", MEI, "year:2027", focus="2027 年哪個月身體要小心？")
    assert "疾厄宮" in r.timing[0]["label"]
    r, _ = make_period_reading("ziwei", MEI, "year:2027", focus="2027 年哪個月比較順？")   # 看不出哪件事：照舊三種用途
    assert {t["id"] for t in r.timing} >= {"ziwei.shiji.month.文書", "ziwei.shiji.focus.文書"}
    sess = S.start_session(MEI)
    sess["_ask"] = "2027 年哪個月適合搬家？"
    _, text, ev, _ = S._run_tool(sess, "recast_year", {"year": 2027})
    assert "ziwei.shiji.focus.問題" in ev and "田宅宮" in text


def test_question_mode_watch_uses_focus_month():
    r, c = make_reading("ziwei", CO, focus="2027年銀行哪個月撥款？", question_mode=True, today=TODAY)
    f = next(x for x in c.facts if x.id == "ziwei.shiji.focus.問題")
    assert f.value.startswith("最該注意：") and "｜最有利：" in f.value and "可能的樣子" in f.value
    assert f.value.count("可能的樣子：") == len(set(f.value.split("可能的樣子：")[1:]))   # 同一句不重複
    sp = Q.system_prompt(Q.load_persona(), "company", Q.classify("銀行", "company"))
    assert "ziwei.shiji.focus.問題" in sp


def test_star_traits_in_question_mode_20261224():
    """星曜特性（使用者 2026-12-24 審定的表）：主因、月份都帶「星曜：」，另有一條星曜特性事實，提示詞要求必寫。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.reading import question_reading as Q
    from fortune.ziwei import star_traits as ST
    assert set(ST.TRAITS) >= {"紫微", "天府", "七殺", "破軍", "文昌", "文曲", "左輔", "右弼"}
    assert ST.TRAITS["紫微"][2] is None and ST.TRAITS["破軍"][2] is None          # 不化忌
    assert ST.phrase("太陽", "化忌").endswith("付出沒被看見、和男性長輩或主管意見不合")
    assert ST.first(["流年（壬干）飛忌入田宅宮（武曲化忌）"]).startswith("武曲化忌")
    m = next(x for x in Q.matters("person") if x.key == "house")
    b = BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北").with_geo()
    chart, _, _, _, sp, _, _ = Q._prepare(b, "哪個月適合買房", m, None, date(2026, 12, 24), None)
    ids = {f.id: f for f in chart.facts}
    assert "ziwei.question.星曜特性" in ids and "裡的星" in ids["ziwei.question.星曜特性"].note
    assert "星曜：" in ids["ziwei.shiji.focus.問題"].value
    assert "星曜特性（必寫）" in sp


def test_star_traits_in_full_and_topic_reading_20261224():
    """完整解讀、主題解讀也帶星曜特性（使用者 2026-12-24）：多一條 ziwei.star_traits，提示詞有必寫規則；八字不加。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.reading import report as R, topic_reading as T
    b = BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北").with_geo()
    ch, _, _, _, sp, up = R._prepare("ziwei", b, None, date(2026, 12, 24))
    f = next(x for x in ch.facts if x.id == "ziwei.star_traits")
    assert "＝" in f.value and "ziwei.star_traits" in sp and "ziwei.star_traits" in up
    r = T._prepare("ziwei", b, "wealth", None, None, date(2026, 12, 24), None)
    assert any(x.id == "ziwei.star_traits" for x in r[0].facts) and "星曜特性（必寫）" in r[4]
    ch, *_ , sp, _ = R._prepare("bazi", b, None, date(2026, 12, 24))
    assert not any(x.id == "ziwei.star_traits" for x in ch.facts) and "星曜特性（必寫）" not in sp


def test_star_traits_in_period_reading_20261224():
    """指定時段解讀也帶星曜特性（使用者 2026-12-24）。"""
    from fortune.birth import BirthInput
    from fortune.reading import period_reading as PR
    b = BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北").with_geo()
    for ps in ("2027-03", "year:2027", "2027-03-15"):
        chart, _, _, _, _, sp, up, _ = PR._prepare("ziwei", b, ps, None, None)
        assert any(f.id == "ziwei.star_traits" for f in chart.facts), ps
        assert "星曜特性（必寫）" in sp and "ziwei.star_traits" in up, ps


def test_star_traits_in_synastry_20261224():
    """合盤也帶星曜特性（使用者 2026-12-24）：生年四化飛入的比對項目附「星曜：」，提示詞有必寫規則。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import ziwei_chart
    from fortune.bazi import synastry as SY
    a = ziwei_chart(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北"), today=date(2026, 12, 24))
    b = ziwei_chart(BirthInput(birth_date="1988-11-03", birth_time="08:10", gender="male", place="台中"), today=date(2026, 12, 24))
    fly = [i for i in SY.compare_ziwei(a, b) if "飛入" in i.title]
    assert fly and all("星曜：" in i.text for i in fly)
    assert "星曜特性（必寫）" in SY.SYN_STAR_RULE


def test_star_traits_zizhan_chat_company_20261224():
    """紫占、對話、公司盤也帶星曜特性（使用者 2026-12-24）；公司盤規則把人事換成公司的對應。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.reading import zizhan_reading as ZR, report as R, question_reading as Q
    from fortune.chat import session as CS
    from fortune.reading.persona import load_persona
    zb = BirthInput(birth_date="2026-12-17", birth_time="10:30", gender="female", place="台北")
    chart, m, info, persona, sp, up = ZR._prepare(zb, "這次面試會不會上", None, None, None)
    assert any(f.id == "ziwei.star_traits" for f in chart.facts) and "ziwei.star_traits" in sp and "公司盤時" in sp
    co = BirthInput(birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北", kind="company").with_geo()
    ch, *_, sp2, _ = R._prepare("ziwei", co, None, date(2026, 12, 24))
    assert any(f.id == "ziwei.star_traits" for f in ch.facts) and "主管機關" in sp2
    qm = next(x for x in Q.matters("company"))
    qc, *_ = Q._prepare(co, "明年營收", qm, None, date(2026, 12, 24), None)
    assert any(f.id == "ziwei.question.星曜特性" for f in qc.facts)
    charts = CS._cast_pair(BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北"), date(2026, 12, 24), None)
    assert any(f.id == "ziwei.star_traits" for f in charts["ziwei"].facts)
    fixed, _ = CS._chat_system({"charts": {k: v.model_dump() for k, v in charts.items()}, "birth": {}}, load_persona())
    assert "星曜特性（必寫）" in fixed and "太陰（女性家人或伴侶" in fixed
