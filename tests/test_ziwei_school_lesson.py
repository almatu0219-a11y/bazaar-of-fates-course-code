"""使用者流派・紫微課堂筆記（2026-12-13）：宮位卡補充、看盤方法規則、身宮說法。"""
from fortune.knowledge.store import get_card
from fortune.reading.prompt import BRIGHTNESS_RULE

KEYS = ["ming", "xiongdi", "fuqi", "zinv", "qianyi", "jiaoyou", "guanlu", "tianzhai", "fude"]


def test_palace_cards_carry_school_notes():
    for k in KEYS:
        c = get_card(f"gong.{k}")
        assert "使用者流派補充" in c.sections["意義"], k
        assert "使用者流派補充" in c.brief(), k   # AI 讀得到
    assert "母親" in get_card("gong.xiongdi").sections["意義"]
    assert "財庫" in get_card("gong.zinv").sections["意義"]
    assert "人生的重心" in get_card("gong.guanlu").sections["意義"]


def test_reading_method_rules_in_ziwei_prompt():
    for s in ("本命盤只看態度", "六親宮", "對宮（命遷", "財帛為養命之源", "官祿為榮身之本", "夾宮是間接"):
        assert s in BRIGHTNESS_RULE, s


def test_body_palace_wording():
    import inspect
    from fortune.reading import keypoints, report
    assert "獨立以後開始起作用" in inspect.getsource(keypoints)
    assert "中年以後" not in inspect.getsource(keypoints)
    assert "獨立以後開始起作用" in inspect.getsource(report)


def test_book_notes_ch1_rules():
    for s in ("談運勢不可只看本命盤", "宮位是要面對的環境", "過旺則不佳", "一起做決定的團隊"):
        assert s in BRIGHTNESS_RULE, s


def test_body_palace_meaning_in_fact():
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import _BODY_MEANING, cast
    assert set(_BODY_MEANING) == {"命宮", "福德宮", "官祿宮", "遷移宮", "財帛宮", "夫妻宮"}
    c = cast("ziwei", BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北"),
             today=date(2026, 12, 13))
    f = {x.id: x for x in c.facts}["ziwei.body_palace"]
    assert "一生追求" in f.note and "福德宮" in f.value   # 丑時 → 身宮在福德宮


def test_book_notes_ch2():
    assert "使用者流派補充" in get_card("star.tuoluo").brief()
    assert "己心" in get_card("hua.ji").brief()
    assert "地圖與功課表" in BRIGHTNESS_RULE


def test_book_notes_ch3():
    for k in ("hua.lu", "hua.quan", "hua.ke"):
        assert "使用者流派補充" in get_card(k).brief(), k
    assert "這十年最重視" in BRIGHTNESS_RULE and "小限與流年的分工" in BRIGHTNESS_RULE


# ---- 大限用實歲（使用者流派 2026-12-13，過國曆生日換限）；合成命例 1989-12-24 女，田宅宮大限 36–45 歲
def _zb():
    from fortune.birth import BirthInput
    return BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北")


def test_daxian_switches_on_birthday():
    from datetime import date
    from fortune.chart import cast
    before = cast("ziwei", _zb(), today=date(2025, 12, 23)).fact("ziwei.daxian.current")
    after = cast("ziwei", _zb(), today=date(2025, 12, 24)).fact("ziwei.daxian.current")
    assert before.value.startswith("福德宮") and "實歲 35" in before.label
    assert after.value.startswith("田宅宮") and "實歲 36" in after.label
    assert "實歲" in after.how


def test_daxian_xusui_switch_still_available():
    from datetime import date
    from fortune.chart import cast
    from fortune.school import resolve
    s = resolve()
    s = s.model_copy(update={"ziwei": s.ziwei.model_copy(update={"daxian_age": "xusui"})})
    f = cast("ziwei", _zb(), today=date(2025, 12, 23), school=s).fact("ziwei.daxian.current")
    assert f.value.startswith("田宅宮") and "虛歲 37" in f.label


def test_luck_years_follow_shisui():
    from datetime import date
    from fortune.chart import cast
    dx = cast("ziwei", _zb(), today=date(2026, 12, 13)).payload["luck"]["daxian"]
    cur = next(d for d in dx if d["current"])
    assert cur["palace"] == "田宅宮" and cur["years"] == [2025, 2034]
    assert [x["year"] for x in cur["liunian"]] == list(range(2025, 2035))


def test_period_daxian_and_year_labels():
    from fortune.period import parse_period, period_chart
    p = parse_period("daxian:2025")
    c = period_chart("ziwei", _zb(), p)
    assert "2025–2034" in p.label and "國曆生日起進入" in p.label
    assert c.fact("ziwei.daxian.current").value.startswith("田宅宮")
    xs = [f for f in c.facts if f.id.startswith("ziwei.xiaoxian.")]
    assert xs and "虛歲" in xs[0].label                     # 小限照舊用虛歲


def test_year_with_birthday_switch_uses_new_daxian():
    from fortune.period import parse_period, period_chart
    p = parse_period("year:2025")
    c = period_chart("ziwei", _zb(), p)
    assert "12/24（國曆生日）換大限" in p.label and "福德宮" in p.label
    assert c.fact("ziwei.daxian.current").value.startswith("田宅宮")
    p2 = parse_period("year:2027")                         # 整年都在同一個大限：不加註
    period_chart("ziwei", _zb(), p2)
    assert "換大限" not in p2.label


def test_xiaoxian_sihua_and_lu_yang_tuo():
    from fortune.period import parse_period, period_chart
    c = period_chart("ziwei", _zb(), parse_period("daxian:2027"))
    x = c.fact("ziwei.xiaoxian.2025")
    assert x.value.startswith("小限命宮在未")
    # 1989 己年：未宮宮干辛 → 巨門祿、太陽權、文曲科、文昌忌；辛祿存在酉、擎羊戌、陀羅申
    assert "小限四化（辛干）：巨門化祿" in x.note and "文昌化忌" in x.note
    assert "小限祿存在酉、小限擎羊在戌、小限陀羅在申" in x.note
    assert any("大限祿存" in f.note for f in c.facts if f.group == "三層疊宮")


def test_book_notes_ch4_compatible():
    from fortune.knowledge.store import get_card
    for k in ("star.qingyang", "star.huoxing", "star.lingxing"):
        assert "使用者流派補充" in get_card(k).brief(), k
    assert "剋夫" in BRIGHTNESS_RULE and "命理是推演" in BRIGHTNESS_RULE and "空宮只有煞星" in BRIGHTNESS_RULE


# ---- 第四章判斷（使用者 2026-12-13 確認照書寫）：煞忌分級、實務判斷、感情外來人事中性提醒
def _shaji(today=(2026, 12, 13)):
    from datetime import date
    from fortune.chart import cast
    c = cast("ziwei", _zb(), today=date(*today))
    return c, {f.id: f for f in c.facts if f.group == "煞忌分級"}


def test_shaji_grades_natal():
    _, f = _shaji()
    assert f["ziwei.shaji.本命.命宮"].value == "人生要面對的重大考驗"                       # 鈴星＋陀羅、文曲忌＋擎羊＝4
    assert f["ziwei.shaji.本命.兄弟宮"].value.startswith("可以承受")
    assert f["ziwei.shaji.本命.夫妻宮"].value == "兩個煞忌同在一宮，比較麻煩"
    assert f["ziwei.shaji.本命.財帛宮"].value == "兩個煞忌分在不同宮，問題較小"
    assert "集中在本宮與對宮" in f["ziwei.shaji.本命.遷移宮"].value
    assert f["ziwei.shaji.本命.平穩"].value == "疾厄宮、田宅宮"
    assert "地空" not in "".join(x.note for x in f.values())                                 # 空劫不算


def test_shaji_tianliang_exception_and_layers():
    _, f = _shaji()
    assert "天梁，通常不算被破壞" in f["ziwei.shaji.2026流年.命宮"].value
    assert "大限化忌" in f["ziwei.shaji.大限.兄弟宮"].note
    assert "流年陀羅" in f["ziwei.shaji.2026流年.夫妻宮"].note


def test_shaji_grade_rules_unit():
    from fortune.school import resolve
    from fortune.ziwei import engine as Z
    from fortune.ziwei import shaji as S
    c = Z.cast(_zb(), school=resolve())
    b = Z.BRANCHES.index("子")
    empty = {x: [] for x in range(12)}
    assert S.grade(c, empty, b)[1] == "平穩"
    three_same = dict(empty); three_same[b] = ["擎羊", "陀羅", "某星生年化忌"]
    assert "集中在同一宮" in S.grade(c, three_same, b)[1]
    spread = dict(empty); spread[(b + 4) % 12] = ["擎羊"]; spread[(b + 8) % 12] = ["火星"]; spread[b] = ["鈴星"]
    assert S.grade(c, spread, b)[1] == "這組宮位多半受到破壞"


def test_outside_reminder_is_neutral():
    from fortune.reading.prompt import BRIGHTNESS_RULE
    from fortune.ziwei import shaji as S
    assert "外遇" not in S.HOW_OUTSIDE
    assert "不可寫「外遇」" in BRIGHTNESS_RULE
    found = None
    for y in range(2020, 2040):                                    # 找一年有提醒的，檢查說法中性
        _, f = _shaji((y, 6, 1))
        found = found or next((x for k, x in f.items() if k.startswith("ziwei.ganqing.")), None)
    assert found and found.value == "感情裡可能有外來的人事介入，宜多溝通"


def test_shaji_layer_filter():
    from fortune.ziwei.layers import keep_for
    assert keep_for("daxian", "ziwei.shaji.大限.命宮") and keep_for("daxian", "ziwei.shaji.本命.命宮")
    assert not keep_for("daxian", "ziwei.shaji.2026流年.命宮")
    assert keep_for("liunian", "ziwei.shaji.2026流年.命宮") and keep_for("liunian", "ziwei.ganqing.outside.2026")
    assert not keep_for("liuri", "ziwei.shaji.本命.命宮")


def test_book_notes_ch5():
    from fortune.ziwei import layers as LY
    from fortune.school import resolve
    from datetime import date
    s = resolve()
    add, _ = LY.month_layers(_zb(), 2027, 3, date(2027, 4, 10), s)
    assert any("流月祿存" in f.note or "流月擎羊" in f.note for f in add)
    add, _ = LY.day_layers(_zb(), date(2027, 4, 10), s)
    assert any("流日陀羅" in f.note or "流日祿存" in f.note for f in add)
    for w in ("好年發力、差年守成", "挑時機", "找貴人", "子鼠"):
        assert w in BRIGHTNESS_RULE, w


# ---- 流月天干照農民曆月柱（使用者流派 2026-12-13，節氣那天換干；流月命宮照農曆月）
def test_jie_month_pillar_switches_on_jie_day():
    from datetime import date
    from fortune.chart import jie_month_pillar
    tz = _zb().tz
    assert jie_month_pillar(date(2027, 3, 5), tz) == ("壬", "寅")        # 丁未年寅月壬寅
    assert jie_month_pillar(date(2027, 3, 6), tz) == ("癸", "卯")        # 驚蟄
    assert jie_month_pillar(date(2027, 4, 5), tz) == ("甲", "辰")        # 清明
    assert jie_month_pillar(date(2027, 1, 20), tz) == ("辛", "丑")       # 立春前仍屬丙午年丑月


def test_liuyue_stem_switch_back_to_lunar_month():
    from datetime import date
    from fortune.chart import cast
    from fortune.school import resolve
    s = resolve()
    s = s.model_copy(update={"ziwei": s.ziwei.model_copy(update={"liuyue_stem": "lunar_month"})})
    f = cast("ziwei", _zb(), today=date(2027, 6, 1), school=s).fact("ziwei.liuyue.2027.01")
    assert f.label.endswith("（壬寅）") and "分段" not in f.note


def test_day_layer_uses_that_days_month_pillar():
    from datetime import date
    from fortune.school import resolve
    from fortune.ziwei import layers as LY
    add, _ = LY.day_layers(_zb(), date(2027, 3, 6), resolve())
    sih = {f.id.rsplit(".", 1)[-1]: f for f in add if ".sihua." in f.id}
    assert "癸干" in sih["流月"].label                                    # 驚蟄當天起用癸卯月柱


# ---- 第六章北派飛化（使用者 2026-12-13：合盤維持只說契合與磨合；不做「只知道出生年」）
def _pair():
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import ziwei_chart
    t = date(2026, 12, 13)
    a = ziwei_chart(_zb(), today=t)
    b = ziwei_chart(BirthInput(name="乙", birth_date="1983-02-15", birth_time="14:00", gender="male", place="台北"), today=t)
    return a, b


def test_feihua_both_directions_four_hua():
    from fortune.bazi.synastry import compare_ziwei
    items = compare_ziwei(*_pair())
    fh = [i for i in items if "生年化" in i.title and "飛入" in i.title]
    assert len(fh) == 8 and {i.kind for i in fh} == {"祿", "權", "科", "忌"}
    t = {i.title: i.text for i in fh}
    # 己年（甲方）：武曲祿、貪狼權、天梁科、文曲忌；癸年（乙方）：破軍祿、巨門權、太陰科、貪狼忌
    assert "武曲" in t["測試的生年化祿飛入乙的命宮"] and "貪狼" in t["乙的生年化忌飛入測試的官祿宮"]
    assert all("長遠的影響" in x and "大限" in x and "流年" in x for x in t.values())


def test_feihua_rules_and_relations():
    from fortune.bazi.synastry import FEIHUA_RULE, RELATION_RULE
    assert set(RELATION_RULE) == {"love", "friend", "family", "work", "money", "team"}
    assert "不要寫成愛情" in RELATION_RULE["family"]
    assert "實際有接觸" in FEIHUA_RULE and "隨運限改變" in FEIHUA_RULE
    assert all("一定會" not in v and "注定" not in v for v in RELATION_RULE.values())   # 合盤不下定論


def test_synastry_api_accepts_relation():
    from fastapi.testclient import TestClient
    from fortune.api.main import app
    b = {"name": "乙", "birth_date": "1983-02-15", "birth_time": "14:00", "gender": "male", "place": "台北"}
    a = {"name": "甲", "birth_date": "1989-12-24", "birth_time": "02:00", "gender": "female", "place": "台北"}
    for rel in ("money", "friend", "family"):
        r = TestClient(app).post("/api/synastry", json={"a": a, "b": b, "relation": rel})
        assert r.status_code == 200 and r.json()["relation"] == rel
    assert TestClient(app).post("/api/synastry", json={"a": a, "b": b, "relation": "xx"}).status_code == 422


# ---- 停止合盤（使用者 2026-12-13）：按停止就關掉往模型的串流
def test_synastry_cancel_closes_model_stream(monkeypatch):
    import threading
    import pytest
    from fortune.bazi import synastry as S
    from fortune.birth import BirthInput
    from fortune.reading import llm
    log, cancel = [], threading.Event()

    def slow(system, user, fallback=None, max_tokens=None, provider=None):
        try:
            for i in range(50):
                log.append(i)
                if i == 3:
                    cancel.set()                     # 寫到第 4 段時使用者按了停止
                yield "字"
            yield llm.LLMResult(text="x", backend="mock")
        finally:
            log.append("closed")
    monkeypatch.setattr(llm, "stream", slow)
    b = BirthInput(name="乙", birth_date="1983-02-15", birth_time="14:00", gender="male", place="台北")
    with pytest.raises(S.SynastryCancelled):
        S.synastry(_zb(), b, cancel=cancel)
    assert log[-1] == "closed" and max(x for x in log if x != "closed") <= 4


def test_maintenance_gate_is_pure_asgi():
    from fortune.api.main import app
    assert any(m.cls.__name__ == "_MaintenanceGate" for m in app.user_middleware)
    from starlette.middleware.base import BaseHTTPMiddleware
    assert not any(m.cls is BaseHTTPMiddleware for m in app.user_middleware)   # 會吃掉連線中斷訊號


# ---- 對話停止（使用者 2026-12-13）
def test_cancel_hooks_run_once():
    from fortune.reading.llm import Cancel
    c, hit = Cancel(), []
    c.on_cancel(lambda: hit.append(1))
    c.set(); c.set()
    c.on_cancel(lambda: hit.append(2))                  # 已經停了才登記：馬上執行
    assert hit == [1, 2]


def test_chat_cancel_not_saved(monkeypatch):
    import pytest
    from fortune.chat import session as S
    from fortune.reading.llm import Cancel
    cancel = Cancel()

    def fake(sess, message, situation=None, cancel=None):
        cancel.set()
        raise RuntimeError("連線被關掉")                 # 按停止關掉連線時，進行中的那一輪會丟例外
    monkeypatch.setattr(S, "_llm_reply", fake)
    monkeypatch.setattr(type(S.get_settings()), "llm_ready", property(lambda self: True))
    first = S.chat(None, "你好", _zb())                   # 先開一段對話（離線也行）
    n = len(S._load(first["session_id"])["history"])
    with pytest.raises(S.ChatCancelled):
        S.chat(first["session_id"], "我今年工作如何", cancel=cancel)
    assert len(S._load(first["session_id"])["history"]) == n   # 停下來的這句不記進對話


def test_openai_loop_checks_cancel_before_each_round():
    import pytest
    from fortune.chat import session as S
    from fortune.reading import providers
    from fortune.reading.llm import Cancel
    p = providers.Provider("openai", "openai_compatible", "x", "fake", "http://127.0.0.1:9/v1", "測試")
    c = Cancel(); c.set()
    with pytest.raises(S.ChatCancelled):
        S._openai_loop({}, p, "sys", "ctx", [{"role": "user", "content": "hi"}], c)


def test_non_love_relation_reframes_fuqi_items(monkeypatch):
    from fortune.bazi import synastry as S
    from fortune.birth import BirthInput
    from fortune.reading import llm
    seen = {}

    def fake(system, user, *, fallback, max_tokens=None, **kw):
        seen["sys"] = system
        return llm.LLMResult(text=fallback(), backend="mock")
    monkeypatch.setattr(llm, "complete", fake)
    b = BirthInput(name="乙", birth_date="1983-02-15", birth_time="14:00", gender="male", place="台北")
    S.synastry(_zb(), b, relation="family")
    assert "不要寫成愛情或伴侶" in seen["sys"] and "這次看的是家人" in seen["sys"]
    S.synastry(_zb(), b, relation="love")
    assert "不要寫成愛情或伴侶" not in seen["sys"]


def test_book2_ch1_sihua_rank_and_steps():
    """《紫微攻略2》第一章：四化位階、一切起於忌、解盤順序。"""
    for word in ("四化的位階", "對方對我", "我對對方", "一切起於忌", "解盤順序"):
        assert word in BRIGHTNESS_RULE
    assert "武曲偏金錢" in get_card("hua.lu").body
    assert "財庫不足" in get_card("hua.quan").body
    assert "文書合約" in get_card("hua.ke").body
    assert "自我宮化忌是動力" in get_card("hua.ji").body
    assert "退休者" in get_card("gong.guanlu").body
    assert "潛意識" in get_card("gong.fude").body
    assert "內心的小劇場" in get_card("gong.qianyi").body
    assert "虧欠感" in get_card("gong.tianzhai").body


def test_book2_ch2_feihua_and_zihua():
    """《紫微攻略2》第二章：飛化＝A 給 B、小公司比喻、自化忌與生年化忌的分別。"""
    for word in ("「A 給 B」", "小公司", "不堆口訣", "自己覺得、自己引發", "比較難靠對宮彌補", "不是注定的災難"):
        assert word in BRIGHTNESS_RULE
    c = get_card("hua.zihua")
    assert "使用者流派補充" in c.sections["意義"]
    assert "自我感覺良好" in c.brief()


def test_book2_ch3_ji_into_fuqi_reasons():
    """《紫微攻略2》第三章：各宮飛忌入夫妻宮，事實說明附上感情空缺的來源。"""
    from fortune.chart import cast
    from fortune.ziwei.feixing import JI_INTO_FUQI
    assert len(JI_INTO_FUQI) == 11 and "心靈契合" in JI_INTO_FUQI["福德宮"]
    hit = 0
    for d, t in (("1989-12-24", "02:00"), ("1983-02-15", "14:00")):
        from fortune.birth import BirthInput
        ch = cast("ziwei", BirthInput(name="測試", birth_date=d, birth_time=t, gender="female", place="台北"))
        f = next((f for f in ch.facts if f.id == "ziwei.feiru.夫妻宮"), None)
        if f and "忌入" in f.value:
            srcs = [s.split("飛")[0] for s in f.value.split("、") if s.endswith("忌入")]
            for s in srcs:
                if s in JI_INTO_FUQI:
                    assert JI_INTO_FUQI[s] in f.note
                    hit += 1
            assert "不代表注定沒有好姻緣" in f.note or not any(s in JI_INTO_FUQI for s in srcs)
    assert hit, "測試命例沒有任何宮飛忌入夫妻宮，換一個命例"
    assert "感情空缺從哪裡來" in BRIGHTNESS_RULE


def test_book2_ch4_jiaoyou_and_ji_from_fuqi():
    """交友宮與貴人、飛化主客因果、夫妻宮化忌入田宅/子女/官祿。"""
    from fortune.ziwei import feixing
    from fortune.ziwei import engine as Z
    from fortune.school import resolve
    for word in ("交友宮與貴人", "官祿的父母位", "分清主客與因果", "兩個以內通常可以調整改善"):
        assert word in BRIGHTNESS_RULE
    assert "自己選擇" in get_card("gong.jiaoyou").sections["意義"]
    assert "陌生環境" in get_card("gong.qianyi").sections["意義"]
    assert set(feixing.JI_FROM_FUQI) == {"官祿宮", "田宅宮", "子女宮", "福德宮", "交友宮", "遷移宮", "命宮"}   # 2026-12-16 補四宮
    # 程式邏輯：夫妻宮飛忌落點在表內時，夫妻宮飛化事實附上說明
    from fortune.chart import cast
    from fortune.birth import BirthInput
    for d, t in (("1989-12-24", "02:00"), ("1983-02-15", "14:00"), ("2015-03-10", "09:00")):
        ch = cast("ziwei", BirthInput(name="測試", birth_date=d, birth_time=t, gender="female", place="台北"))
        f = next(f for f in ch.facts if f.id == "ziwei.feihua.夫妻宮")
        dest = next((x.split("→")[1].split("（")[0] for x in f.value.split("、") if x.startswith("忌→")), "")
        assert (dest in feixing.JI_FROM_FUQI) == ("夫妻宮化忌入" in f.note), (d, dest)


def test_book2_ch5_ji_into_guanlu_and_wealth():
    """十二宮化忌入官祿宮＝工作動力來源；脫貧改運：本命為基礎找最大公約數。"""
    from fortune.ziwei import feixing
    from fortune.chart import cast
    from fortune.birth import BirthInput
    assert len(feixing.JI_INTO_GUANLU) == 11 and "自我要求" in feixing.JI_INTO_GUANLU["命宮"]
    for word in ("最大公約數", "求財與事業方向", "工作動力從哪裡來"):
        assert word in BRIGHTNESS_RULE
    hit = 0
    for d, t in (("1989-12-24", "02:00"), ("1983-02-15", "14:00"), ("2015-03-10", "09:00")):
        ch = cast("ziwei", BirthInput(name="測試", birth_date=d, birth_time=t, gender="female", place="台北"))
        f = next((f for f in ch.facts if f.id == "ziwei.feiru.官祿宮"), None)
        srcs = [s.split("飛")[0] for s in (f.value.split("、") if f else []) if s.endswith("忌入")]
        for s in srcs:
            if s in feixing.JI_INTO_GUANLU:
                assert feixing.JI_INTO_GUANLU[s] in f.note
                hit += 1
        g = next(f for f in ch.facts if f.id == "ziwei.feihua.官祿宮")
        assert ("忌→本宮（自化）" in g.value) == (feixing.GUANLU_SELF_JI in g.note)
        if f and any(s in feixing.JI_INTO_GUANLU for s in srcs):
            assert feixing.GUANLU_CHONG in f.note
    assert hit


def test_book2_ch1_to_3_extra_notes():
    for word in ("化權在父母宮或福德宮", "要分層寫", "廉貞要遇到桃花星", "硬套性格標籤"):
        assert word in BRIGHTNESS_RULE
    for key, word in (("star.pojun", "付出代價"), ("star.lianzhen", "收斂"), ("star.wenchang", "罰單"),
                      ("gong.fumu", "先天體質"), ("gong.jie", "情緒"), ("hua.zihua", "特別喜歡小孩")):
        c = get_card(key)
        assert word in c.sections["意義"] and "使用者流派補充" in c.sections["意義"], key
        assert "讀書筆記整理（改寫）" in c.sections["出處"], key


def test_book2_ch4_fuqi_ji_into_guanlu_detail():
    from fortune.ziwei import feixing
    from fortune.chart import cast
    from fortune.birth import BirthInput
    s = feixing.JI_FROM_FUQI["官祿宮"]
    for word in ("方向相反", "本命", "運限", "單身", "職場上的感情糾葛"):
        assert word in s
    assert "外遇" not in s and "辦公室戀情" not in s
    ch = cast("ziwei", BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北"))
    f = next(f for f in ch.facts if f.id == "ziwei.feihua.夫妻宮")
    assert "也是拚搏的動力" in f.note and s in f.note


def test_guanlu_supplement_avoids_fatalistic_labels():
    from fortune.ziwei import feixing
    text = "".join(feixing.JI_INTO_GUANLU.values()) + feixing.GUANLU_SELF_JI + feixing.GUANLU_CHONG
    for bad in ("勞碌命", "多做多錯", "難搞", "惡性循環", "冷了感情", "牛做馬"):
        assert bad not in text
    assert "不是說感情一定會出問題" in feixing.GUANLU_CHONG


def test_keypoints_keep_one_feihua_point_with_book_wording():
    """每段保留一條飛化重點（帶書中白話說明），不被四化擠掉；不再寫成「麻煩」。"""
    import inspect
    from fortune.chart import cast
    from fortune.birth import BirthInput
    from fortune.reading import keypoints as K
    from fortune.ziwei import feixing as FX
    assert "麻煩是從這些地方引起" not in inspect.getsource(K)
    ch = cast("ziwei", BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北"))
    r = K.ziwei_points(ch)
    assert len(r["career"]) <= K.MAX_POINTS + 1
    assert any("夫妻宮飛忌入官祿宮" in x and FX.JI_FROM_FUQI["官祿宮"] in x and FX.GUANLU_CHONG in x for x in r["career"])
    assert any("財帛宮飛忌入夫妻宮" in x and FX.JI_INTO_FUQI["財帛宮"] in x for x in r["love"])
    t = K.ziwei_topic_points(ch, "career")
    assert len(t["base"]) <= K.TOPIC_MAX["base"]
    assert any("起因與動力" in x and "ziwei.feiru.官祿宮" in x for x in t["base"])


# 《紫微攻略》第一集補充（2026-12-16 使用者同意的計畫）：工作、意外、人緣、星曜內心、星曜遇煞、隔角
def test_book1_more_rules_in_prompt():
    for s in ("工作會不會沒了", "不一定會失業", "不可說一定會失業", "意外要看家外面", "不改健康提醒的程式判定",
              "受傷見血", "不寫成意外", "樹大有枯枝", "星曜的內心看對宮", "破軍的對面一定是天相", "不可只憑一組星曜組合", "ziwei.gejiao"):
        assert s in BRIGHTNESS_RULE, s


def test_book1_more_cards():
    assert "天相" in get_card("star.pojun").brief() and "對宮" in get_card("star.pojun").brief()
    assert "天府" in get_card("star.qisha").brief()
    assert "破軍" in get_card("star.tianxiang").brief()
    assert "七殺" in get_card("star.tianfu").brief()
    assert "擎羊" in get_card("star.wuqu").brief() and "不能下結論" in get_card("star.wuqu").brief()
    assert "樹大有枯枝" in get_card("gong.jiaoyou").brief()
    assert "家外面" in get_card("gong.qianyi").brief() and "家外面" in get_card("gong.zinv").brief()
    from pathlib import Path
    for k in ("star.tianxiang", "star.qisha", "star.tianfu", "star.wuqu", "gong.zinv"):
        text = (Path("fortune/knowledge/cards") / f"{k}.md").read_text(encoding="utf-8")
        assert "讀書筆記整理（改寫）" in text, k


def _gejiao(date_s, time_s, gender="female"):
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    c = cast("ziwei", BirthInput(name="測試", birth_date=date_s, birth_time=time_s, gender=gender, place="台北"),
             today=date(2026, 12, 16))
    life = {x.id: x for x in c.facts}["ziwei.life_palace"].value[-1]
    return life, {x.id: x for x in c.facts}.get("ziwei.gejiao")


def test_gejiao_fact_only_when_life_in_ziwumaoyou():
    seen_yes = seen_no = False
    for t in ("00:30", "02:00", "04:00", "06:00", "08:00", "10:00", "12:00", "14:00", "16:00", "18:00", "20:00", "22:00"):
        life, f = _gejiao("1989-12-24", t)
        if life in "子午卯酉":
            assert f is not None, (t, life)
            assert "聚少離多" in f.note and "不代表感情不好" in f.note
            seen_yes = True
        else:
            assert f is None, (t, life)
            seen_no = True
    assert seen_yes and seen_no


# 《紫微攻略2》第一、四、五、六章補充（2026-12-16 使用者同意的計畫）
def test_book2_more_feixing_tables():
    from fortune.ziwei import feixing as FX
    for k in ("福德宮", "交友宮", "遷移宮", "命宮", "田宅宮", "子女宮", "官祿宮"):
        assert k in FX.JI_FROM_FUQI, k
    assert "最期待婚姻" in FX.JI_FROM_FUQI["田宅宮"] and "親子" in FX.JI_FROM_FUQI["子女宮"]
    assert "合約" in FX.JI_INTO_GUANLU["父母宮"] and "藝術" in FX.JI_INTO_GUANLU["福德宮"]
    assert "身宮" in FX.JI_INTO_GUANLU["遷移宮"] and "個性決定事業" in FX.JI_INTO_GUANLU["命宮"]
    assert set(FX.JI_FROM_GUANLU) == {"父母宮", "疾厄宮", "財帛宮", "田宅宮", "兄弟宮", "命宮"}
    assert "兩個住處" in FX.JI_FROM_GUANLU["田宅宮"] and "夢想" in FX.JI_FROM_GUANLU["財帛宮"]
    import inspect
    src = inspect.getsource(FX)
    for bad in ("牢籠", "冷血", "出軌"):
        assert bad not in src, bad


def test_book2_more_rules_in_prompt():
    for s in ("化祿在夫妻宮分層看", "運限的化祿是透過努力", "化科在六親宮", "破軍在夫妻宮看對宮", "「雙、兩個」"):
        assert s in BRIGHTNESS_RULE, s


def test_guanlu_ji_out_note_and_keypoint():
    """官祿宮化忌入他宮：盤面事實附說明、解讀重點優先帶出（掃描合成盤，找到一張就驗）。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.reading.keypoints import _feihua_point
    from fortune.ziwei import feixing as FX
    found = False
    for y in range(1980, 2000):
        for t in ("02:00", "10:00", "18:00"):
            c = cast("ziwei", BirthInput(name="測試", birth_date=f"{y}-06-15", birth_time=t, gender="male", place="台北"),
                     today=date(2026, 12, 16))
            f = {x.id: x for x in c.facts}
            fh = f["ziwei.feihua.官祿宮"]
            dest = fh.value.split("忌→", 1)[1].split("、")[0].split("（")[0] if "忌→" in fh.value else ""
            fr = f.get("ziwei.feiru.官祿宮")
            incoming = [x.split("飛")[0] for x in fr.value.split("、") if x.endswith("飛忌入")] if fr else []
            if dest in FX.JI_FROM_GUANLU and not any(x in FX.JI_INTO_GUANLU for x in incoming):
                assert "官祿宮化忌入" in fh.note and FX.JI_FROM_GUANLU[dest] in fh.note
                pr, text = _feihua_point(f, "官祿宮")
                assert pr == 0 and "因為工作與人生追求" in text
                found = True
                break
        if found:
            break
    assert found


# 《紫微攻略3》補充（2026-12-16 使用者同意的計畫）：主星在各宮看對宮、夫妻宮不等於另一半、三大福星、庇蔭星化權
def test_book3_star_cards():
    from pathlib import Path
    stars = ("ziwei", "tanlang", "tianji", "tiantong", "taiyang", "taiyin", "lianzhen", "tianxiang",
             "qisha", "tianliang", "jumen", "pojun", "wuqu", "tianfu")
    for s in stars:
        b = get_card(f"star.{s}").brief()
        assert "使用者流派補充" in b, s
        text = Path(f"fortune/knowledge/cards/star.{s}.md").read_text(encoding="utf-8")
        assert "讀書筆記整理（改寫）" in text, s
        for bad in ("外貌協會", "出軌", "小老婆", "毀了", "靈異體質", "牢籠"):
            assert bad not in text, (s, bad)
    assert "化煞為用" in get_card("star.tianfu").brief()
    assert "降低煞星" in get_card("star.tianliang").brief()
    assert "務實的貪狼" in get_card("star.tanlang").brief()
    assert "武貪不發少年時" in get_card("star.wuqu").brief()


def test_book3_rules_in_prompt():
    for s in ("夫妻宮不等於另一半", "三大福星面對煞星", "庇蔭星（太陽、太陰、天梁）化權", "福德宮受損",
              "六親宮（尤其夫妻宮）不宜坐太強勢", "盤面沒有的組合一律不提"):
        assert s in BRIGHTNESS_RULE, s


def test_book3_feihua_additions():
    from fortune.ziwei import feixing as FX
    from fortune.bazi import synastry as SY
    assert "身邊有人沒人都容易覺得寂寞" in FX.JI_FROM_FUQI["福德宮"]
    assert "合夥" in FX.JI_FROM_GUANLU["田宅宮"]
    assert "落疾厄是關心你的身體" in SY.FEIHUA_RULE and "擔心自己表現不好" in SY.FEIHUA_RULE


# 煞忌分級加小限組（2026-12-16 使用者依老師方式）：本命＋大限＋小限，另列流年、小限「最要注意的宮」
def _sj_chart(gender="female"):
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    return cast("ziwei", BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender=gender, place="台北"),
                today=date(2026, 12, 16))


def test_shaji_xiaoxian_tier():
    from fortune.ziwei.layers import keep_for
    c = _sj_chart()
    sj = [f for f in c.facts if f.id.startswith("ziwei.shaji.")]
    xx = [f for f in sj if f.id.split(".")[2].endswith("小限")]
    assert xx, "應該有小限組"
    worst = [f for f in sj if f.id.endswith(".最要注意")]
    assert {f.id.split(".")[2][-2:] for f in worst} <= {"流年", "小限"}
    assert any(f.id.split(".")[2].endswith("小限") for f in worst)
    for f in worst:
        assert "本命" in f.value and "煞忌" in f.value
    # 小限組只給大限組（本命、大限、小限），流年組照舊
    for f in xx:
        assert keep_for("daxian", f.id) and not keep_for("liunian", f.id)
    lw = next(f for f in worst if f.id.split(".")[2].endswith("流年"))
    assert keep_for("liunian", lw.id) and not keep_for("daxian", lw.id)


def test_shaji_xiaoxian_matches_xiaoxian_position():
    """小限組的命宮＝大限組事實裡同一年的小限命宮。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.school import resolve
    from fortune.ziwei.layers import daxian_layers
    b = BirthInput(name="測試", birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北")
    c = _sj_chart()
    year = next(int(f.id.split(".")[2][:4]) for f in c.facts if f.id.startswith("ziwei.shaji.") and "小限" in f.id)
    add, _, _ = daxian_layers(b, date(2026, 12, 16), resolve(None))
    xf = next(f for f in add if f.id == f"ziwei.xiaoxian.{year}")
    from fortune.ziwei import engine as Z
    xb = Z.BRANCHES.index(xf.value.split("小限命宮在", 1)[1][0])
    natal = {Z.BRANCHES.index(p.branch): p.name for p in Z.cast(b, school=resolve(None)).palaces}
    checked = 0
    for f in c.facts:
        if f.id.startswith(f"ziwei.shaji.{year}小限.") and f.id.split(".")[3] in Z.PALACE_NAMES:
            k = Z.PALACE_NAMES.index(f.id.split(".")[3])
            assert f"（本命{natal[(xb - k) % 12]}）" in f.label, f.label
            checked += 1
    assert checked


def test_shaji_no_xiaoxian_without_gender():
    c = _sj_chart(gender=None)
    assert not [f for f in c.facts if f.id.startswith("ziwei.shaji.") and "小限" in f.id]


# 《紫微攻略2》第七章 十二宮化忌入財帛宮（2026-12-16）：目前只有命宮、子女宮、田宅宮
def test_book2_ch7_ji_into_caibo():
    import inspect
    from fortune.reading import keypoints
    from fortune.ziwei import feixing as FX
    assert set(FX.JI_INTO_CAIBO) == {"命宮", "子女宮", "田宅宮", "交友宮"}   # 交友宮 2026-12-16《紫微攻略4》補
    assert "調整個性" in FX.JI_INTO_CAIBO["命宮"] and "教育" in FX.JI_INTO_CAIBO["子女宮"]
    assert "JI_INTO_CAIBO" in inspect.getsource(keypoints)
    for s in ("財帛宮的化忌看是哪一層造成的", "時間越短越接近事件", "居家風水（只在運限）", "本命盤的煞星不當成風水問題"):
        assert s in BRIGHTNESS_RULE, s


def test_caibo_feiru_note_on_chart():
    """掃合成盤：有命宮、子女宮或田宅宮飛忌入財帛時，財帛宮來因事實附上說明。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.ziwei import feixing as FX
    found = False
    for y in range(1980, 1995):
        for t in ("02:00", "10:00", "18:00"):
            c = cast("ziwei", BirthInput(name="測試", birth_date=f"{y}-03-10", birth_time=t, gender="female", place="台北"),
                     today=date(2026, 12, 16))
            fr = {x.id: x for x in c.facts}.get("ziwei.feiru.財帛宮")
            srcs = [s.split("飛")[0] for s in fr.value.split("、") if s.endswith("飛忌入")] if fr else []
            hit = [s for s in srcs if s in FX.JI_INTO_CAIBO]
            if hit:
                assert "賺錢動力的來源" in fr.note and FX.JI_INTO_CAIBO[hit[0]] in fr.note
                found = True
                break
        if found:
            break
    assert found


# 《紫微攻略4 財富》（2026-12-16 使用者同意的計畫）
def test_book4_wealth_rules_and_cards():
    for s in ("財運一定要一起看福德宮", "福德宮主星看財源方向", "財帛空宮時用錢缺乏主見", "理財隨年紀與大限調整",
              "不給具體投資標的", "運限財庫破損", "不推銷任何儀式", "廣積糧、緩稱王", "交友宮與財運", "暗合只在盤面"):
        assert s in BRIGHTNESS_RULE, s
    assert "比較不亂花錢" in get_card("star.tiantong").brief()
    assert "錢從哪裡來" in get_card("gong.fude").brief()
    assert "一起看對宮福德宮" in get_card("gong.caibo").brief()
    assert "行業的天花板" in get_card("gong.jiaoyou").brief()


def test_book4_feihua_notes_on_charts():
    """掃合成盤：交友宮化忌入子女/田宅/官祿、六親宮化祿入財帛/子女/田宅時，盤面事實附說明。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.ziwei import feixing as FX
    got_ji = got_lu = False
    for y in range(1976, 2000):
        for t in ("02:00", "10:00", "18:00"):
            c = cast("ziwei", BirthInput(name="測試", birth_date=f"{y}-08-20", birth_time=t, gender="male", place="台北"),
                     today=date(2026, 12, 16))
            f = {x.id: x for x in c.facts}
            jy = f["ziwei.feihua.交友宮"]
            dest = jy.value.split("忌→", 1)[1].split("、")[0].split("（")[0] if "忌→" in jy.value else ""
            if dest in FX.JI_FROM_JIAOYOU:
                assert FX.JI_FROM_JIAOYOU[dest] in jy.note
                got_ji = True
            for k in FX.LU_INTO_KU:
                fr = f.get(f"ziwei.feiru.{k}")
                srcs = [s.split("飛")[0] for s in fr.value.split("、") if s.endswith("飛祿入")] if fr else []
                if any(s in FX.LIUQIN and s != k for s in srcs):
                    assert "靠人際或家庭關係得到財富" in fr.note
                    got_lu = True
        if got_ji and got_lu:
            break
    assert got_ji and got_lu


# 課堂筆記・初級第二課（2026-12-16 使用者同意的計畫；流昌、流魁、流鉞選 A：拿掉）
def test_lesson2_cards_and_rules():
    for k, w in (("star.qingyang", "大刀"), ("star.tuoluo", "拖泥帶水"), ("star.huoxing", "來得快去得快"), ("star.lingxing", "小傷害"),
                 ("star.zuofu", "幫好也幫壞"), ("star.tiankui", "幫好不幫壞"), ("star.wenqu", "異途功名"),
                 ("fuxing.lucun", "乘旺"), ("hua.lu", "易經四象")):
        assert w in get_card(k).brief(), k
    for s in ("忌（空缺）→科（名聲）→權（掌握）→祿（多出來）", "命盤反映的是實質影響力", "雙星同宮以排在前面的主星為主",
              "主星的四化也跟著借", "不可說流昌、流魁、流鉞"):
        assert s in BRIGHTNESS_RULE, s
    from fortune.bazi import synastry as SY
    assert "我的化忌入對方、對方的化祿入我" in SY.RELATION_RULE["love"]
    assert "我的化權入對方" in SY.RELATION_RULE["team"] and "對方的化祿入我" in SY.RELATION_RULE["friend"]


def test_no_flow_changqu_kuiyue():
    c = _sj_chart()
    for f in c.facts:
        if f.id.startswith("ziwei.liunian."):
            assert not any(w in f.note for w in ("流魁", "流鉞", "流昌")), f.id
            assert "流祿" in f.note and "流馬" in f.note


def test_borrowed_sun_moon_brightness_note():
    """掃合成盤：空宮借到太陽或太陰時，宮位事實寫出依本宮地支重看的亮度；借到的主星有四化時也寫出來。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.ziwei import brightness as BR
    seen = False
    for y in range(1980, 1990):
        for t in ("02:00", "08:00", "14:00", "20:00"):
            c = cast("ziwei", BirthInput(name="測試", birth_date=f"{y}-05-05", birth_time=t, gender="female", place="台北"),
                     today=date(2026, 12, 16))
            for f in c.facts:
                if f.id.startswith("ziwei.palace.") and "借對宮看" in f.note and "借來的日月亮度" in f.note:
                    import re
                    for star, br, lv in re.findall(r"(太陽|太陰)在本宮(.)論(.)", f.note):
                        assert BR.level(star, br) == lv, (star, br, lv)
                        seen = True
    assert seen


# 《紫微攻略5 愛情》（2026-12-16 使用者同意的計畫；吸引判定使用者選「照書：任一成立」）
def test_flow_hongluan_tianxi():
    from fortune.ziwei.layers import _flow_stars
    fs = _flow_stars(2022)                       # 書上例子：壬寅年紅鸞在丑、天喜在未
    assert fs["流鸞"] == "丑" and fs["流喜"] == "未"


def test_love_attract_fact_and_rules():
    from fortune.ziwei.layers import keep_for
    c = _sj_chart()
    f = [x for x in c.facts if x.id.startswith("ziwei.ganqing.attract.")]
    for x in f:
        assert x.value in ("這一年遇到的對象比較容易吸引自己", "可能是單方面的欣賞，或遇到不合適的人，宜多觀察")
        assert keep_for("liunian", x.id) and not keep_for("daxian", x.id)
    for s in ("官祿宮是感情的內心，各層意思不同", "ziwei.ganqing.attract", "追求者多不等於找得到合適的人", "流鸞、流喜"):
        assert s in BRIGHTNESS_RULE, s
    for k, w in (("star.ziwei", "所遇非人"), ("star.wuqu", "文曲同宮"), ("star.lianzhen", "看走眼"),
                 ("star.tianji", "深思熟慮"), ("star.taiyang", "遠距離"), ("star.tiantong", "保持距離")):
        assert w in get_card(k).brief(), k
    import pathlib
    for k in ("star.ziwei", "star.wuqu", "star.lianzhen", "star.tanlang", "star.tianji", "star.taiyang", "star.tiantong"):
        t = pathlib.Path(f"fortune/knowledge/cards/{k}.md").read_text(encoding="utf-8")
        for bad in ("小三", "外遇", "出軌", "正宮"):
            assert bad not in t, (k, bad)


def test_company_has_no_attract_fact():
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    c = cast("ziwei", BirthInput(name="測試公司", birth_date="2015-03-10", birth_time="09:00", kind="company", place="台北"),
             today=date(2026, 12, 16))
    assert not [x for x in c.facts if x.id.startswith("ziwei.ganqing.")]


def test_main_star_twelve_palaces_and_xiji():
    """十四主星讀書筆記（2026-12-16）：六顆主星有入十二宮，挑卡時只給本盤所在宮；化氣與喜忌寫進卡；溫和改寫。"""
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.knowledge.store import get_card, load_cards, select_cards
    cards = load_cards()
    for s in ("ziwei", "tianji", "jumen", "tianxiang", "tianliang", "pojun"):
        rows = cards[f"star.{s}"].palace_rows()
        assert len(rows) == 12 and any(r.startswith("交友宮：") for r in rows)
    for s, k in [("tianxiang", "化氣為印"), ("tianliang", "不喜歡化權"), ("taiyin", "申、酉、戌、亥、子、丑是旺位"),
                 ("tianfu", "要遇到祿存"), ("qisha", "坐子、午"), ("taiyang", "對規則比較有彈性")]:
        assert k in cards[f"star.{s}"].body
    body = "".join(c.body for c in cards.values())
    for bad in ("灰色地帶", "投資票券", "性事"):
        assert bad not in body
    assert "入十二宮（本命看態度與傾向）" in get_card("star.pojun").brief()
    chart = cast("ziwei", BirthInput(name="測", birth_date="1990-06-15", birth_time="10:00", gender="female", place="台北"))
    pal = {p["name"]: p for p in chart.payload["palaces"]}
    seen = 0
    for c in select_cards(chart):
        if c.type in ("主星", "煞星") and c.palace_rows():
            seen += 1
            assert c.where and all(c.name in pal[w]["major"] for w in c.where)
            b = c.brief()
            assert "本盤這顆星所在宮的意思" in b
            assert all((r in b) == (r.split("：", 1)[0] in c.where) for r in c.palace_rows())
    assert seen


def test_double_star_combos_book():
    """雙星組合讀書筆記（2026-12-16）：寫進主星卡、溫和改寫；明珠出海 2026-12-19 起由 geju.py 判定。"""
    from fortune.knowledge.store import load_cards
    cards = load_cards()
    for s, k in [("ziwei", "紫微貪狼最吸引他"), ("tianji", "天機天梁在兄弟宮"), ("jumen", "巨門太陽同宮只會在寅、申"),
                 ("taiyin", "太陰天同在子女宮"), ("wuqu", "武曲七殺在夫妻宮幾乎是所有組合裡最耿直"), ("tiantong", "明珠出海")]:
        assert k in cards[f"star.{s}"].body
    body = "".join(c.body for c in cards.values())
    for bad in ("婚外情", "賣肝", "逆來順受", "打動方法"):
        assert bad not in body
    assert "見明珠出海卡" in cards["star.tiantong"].body          # 2026-12-19 第二組起由 geju.py 判定（使用者同意的格局清單）
    assert cards["zwgeju.mingzhuchuhai"].name == "明珠出海"


def test_tuoluo_twelve_palaces_and_palace_basics():
    """課堂講義（2026-12-16）：陀羅入十二宮（只給本盤所在宮）、宮位卡補基本含意；溫和改寫。"""
    from dataclasses import replace
    from fortune.knowledge.store import get_card, load_cards
    c = get_card("star.tuoluo")
    assert len(c.palace_rows()) == 12
    b = replace(c, where=("夫妻宮",)).brief()
    assert "本盤這顆星所在宮的意思" in b and "選擇對象要多想清楚" in b and "存錢比較困難" not in b
    cards = load_cards()
    assert "異性的手足" in cards["gong.jiaoyou"].body and "家庭重心" in cards["gong.guanlu"].body
    assert "父親的感情狀態" in cards["gong.xiongdi"].body
    assert "壁癌" not in c.body and "選錯人" not in c.body


def test_ziwei_system_lecture():
    """課堂講義紫微星系（2026-12-16）：獨坐與四種雙星的地支、對宮；君臣慶會只當解讀方向；溫和改寫。"""
    from fortune.knowledge.store import get_card
    b = get_card("star.ziwei").body
    for k in ("紫微獨坐只在子、午", "紫微七殺在巳、亥", "紫微破軍在丑、未", "紫微貪狼在卯、酉", "紫微天相在辰、戌",
              "紫微天府在寅、申", "君臣慶會", "程式照這個條件判定", "孤君在野"):
        assert k in b
    assert "造反" not in b


def test_tianji_taiyang_wuqu_tiantong_lecture():
    """課堂講義天機、太陽、武曲、天同星系（2026-12-16）：地支與對宮；賭徒、孤寡溫和改寫。"""
    from fortune.knowledge.store import load_cards
    c = load_cards()
    for s, k in [("tianji", "天機獨坐在子、午，對宮巨門"), ("tianji", "天機天梁同宮在辰、戌"),
                 ("taiyang", "喜照不喜坐"), ("taiyang", "太陽天梁同宮在卯、酉"),
                 ("wuqu", "武曲獨坐只在辰、戌，對宮貪狼"), ("wuqu", "武曲天府同宮在子、午"), ("tiantong", "赤子之心")]:
        assert k in c[f"star.{s}"].body
    for s in ("tianji", "wuqu"):
        assert "賭徒" not in c[f"star.{s}"].body and "孤寡" not in c[f"star.{s}"].body


def test_tiantong_lianzhen_tianfu_lecture():
    """課堂講義天同、廉貞、天府星系（2026-12-16）：地支與對宮；不給投資標的、不寫癌症、偏門肉慾官非溫和改寫。"""
    from fortune.knowledge.store import load_cards
    c = load_cards()
    for s, k in [("tiantong", "天同獨坐在辰、戌（四庫地），對宮巨門"), ("tiantong", "福蔭同宮"),
                 ("lianzhen", "廉貞天府在辰、戌"), ("lianzhen", "廉貞貪狼在巳、亥，對宮空宮"),
                 ("tianfu", "天府獨坐在卯、酉，對宮武曲七殺"), ("tianfu", "兩顆以內")]:
        assert k in c[f"star.{s}"].body
    for s in ("tiantong", "lianzhen", "tianfu"):
        b = c[f"star.{s}"].body
        for bad in ("股票", "基金", "癌", "偏門", "肉慾", "官非"):
            assert bad not in b, (s, bad)
    assert "家族病史" in c["jk.star.lianzhen"].body


def test_taiyin_tanlang_lecture():
    """課堂講義太陰、貪狼星系（2026-12-16）：地支與對宮、格局只當解讀方向；溫和改寫。"""
    from fortune.knowledge.store import load_cards
    c = load_cards()
    for s, k in [("taiyin", "十惡格"), ("taiyin", "九流術士格"), ("taiyin", "太陰天同同宮在子、午"),
                 ("tanlang", "化忌不是更花心"), ("tanlang", "泛水桃花"), ("tanlang", "貪狼獨坐在寅、申（四馬地），對宮廉貞")]:
        assert k in c[f"star.{s}"].body
    assert "祿權或祿科" in c["zwgeju.huotan"].body
    for s in ("taiyin", "tanlang"):
        for bad in ("缺乏擔當", "酒色財氣", "因色"):
            assert bad not in c[f"star.{s}"].body


def test_yindong_lines():
    """引動宮位（課堂筆記，使用者 2026-12-16）：雙只算大限＋流年、雙羊陀算一次；只給流年組；公司盤沒有。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import cast
    from fortune.reading.prompt import BRIGHTNESS_RULE
    from fortune.ziwei import yindong as YD
    from fortune.ziwei.layers import keep_for
    assert [YD.line_of(0, b) for b in (0, 6, 11, 5, 10, 4)] == ["命遷", "命遷", "兄友", "兄友", "夫官", "夫官"]
    seen_double = False
    for d in ("1990-06-15", "1989-12-24", "1983-02-15", "1986-02-08", "1964-02-09", "1971-08-30"):
        c = cast("ziwei", BirthInput(name="測", birth_date=d, birth_time="10:00", gender="female", place="台北"), today=date(2026, 12, 16))
        f = [x for x in c.facts if x.group == "引動宮位"]
        assert f and f[-1].id == "ziwei.yindong.2026.重點"
        walks = sum(x.value.count("踩本命") for x in f)
        assert walks == 3                                          # 流命、小命、大命各一次
        allv = "；".join(x.value for x in f)
        assert "雙羊" not in allv.replace("雙羊陀", "") and "雙陀" not in allv
        seen_double |= "雙" in allv
        for x in f:
            n = int(x.label.split(" ")[-2]) if "次" in x.label and "・" in x.label else None
            if n is not None:
                assert n == len(x.value.split("；"))
        assert all(keep_for("liunian", x.id) and not keep_for("daxian", x.id) and not keep_for("liuyue", x.id) for x in f)
    assert seen_double
    co = cast("ziwei", BirthInput(kind="company", name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北"), today=date(2026, 12, 16))
    assert not any(x.group == "引動宮位" for x in co.facts)
    for k in ("綜合果菜汁", "沒有「抵銷」", "有格論格、無格論財官", "ziwei.yindong", "太歲入卦", "生活重心", "不可寫成破產"):
        assert k in BRIGHTNESS_RULE
    new = BRIGHTNESS_RULE.split("綜合果菜汁")[1].split("太歲入卦")[0]           # 這次新增的那段
    for bad in ("回扣", "外遇", "元配", "第三者"):
        assert bad not in new


def test_shiji_timing_and_auto_year():
    """時機挑選（擇日精簡版，使用者 2026-12-16）：流年＋問時間點自動改看整年；逐月、逐日判定有利／避開。"""
    from fortune.birth import BirthInput
    from fortune.period import parse_period, period_chart, timing_period, wants_timing
    from fortune.reading.prompt import BRIGHTNESS_RULE
    from fortune.ziwei import engine as Z, shiji as SJ
    co = BirthInput(kind="company", name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北")
    assert wants_timing("2027 年銀行何時撥款？") and wants_timing("哪个月适合开工") and not wants_timing("今年營運如何")
    assert timing_period("year:2027", "哪個月適合開工", co)[0] == "2027-01-01~2027-12-31"
    assert timing_period("year:2027", "今年營運如何", co) == ("year:2027", None)
    assert timing_period("2027-03", "哪天開工", co) == ("2027-03", None)          # 已經是月份就不改
    year = period_chart("ziwei", co, parse_period("2027-01-01~2027-12-31", co))
    sj = {f.id: f for f in year.facts if f.group == "時機挑選"}
    assert set(sj) == {f"ziwei.shiji.{k}.{p}" for k in ("month", "focus") for p in ("文書", "開工", "營運")}   # 沒指定事項：三種用途＋各自的月份輕重
    assert "有利：" in sj["ziwei.shiji.month.文書"].value and "要避開：" in sj["ziwei.shiji.month.文書"].value
    month = period_chart("ziwei", co, parse_period("2027-03", co))
    days = {f.id: f for f in month.facts if f.group == "時機挑選" and ".day." in f.id}
    assert len(days) == 3 and "日）" in days["ziwei.shiji.day.文書"].value
    assert not any(f.group == "時機挑選" for f in period_chart("ziwei", co, parse_period("year:2027", co)).facts)
    # 判定本身：父母宮收到化科＝有利；化忌入對宮＝沖，要避開
    c = Z.cast(co)
    for stem in Z.STEMS:
        good, bad = SJ.judge(c, stem, 2027, "default", ("父母宮",))
        assert all("父母宮" in g for g in good)
        assert all("父母宮" in b or "沖父母宮" in b for b in bad)
    assert "ziwei.shiji" in BRIGHTNESS_RULE and "不可保證" in BRIGHTNESS_RULE


def test_auto_year_in_period_reading_and_chat():
    """流年解讀與對話：問時間點時自動改看整年各月，並提示使用者。"""
    from fortune.birth import BirthInput
    from fortune.chat import session as S
    from fortune.reading.period_reading import make_period_reading
    co = BirthInput(kind="company", name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北")
    r, chart = make_period_reading("ziwei", co, "year:2027", focus="2027 年銀行哪個月撥款比較順？")
    assert any("已自動改看 2027 年" in w for w in r.warnings)
    assert any(f.group == "時機挑選" for f in chart.facts)
    assert [t["id"] for t in r.timing] == ["ziwei.shiji.focus.問題", "ziwei.shiji.month.問題"]   # 問撥款：只看銀行與文書（父母宮），使用者 2026-12-17 選 A
    assert "父母宮" in r.timing[1]["label"] and "有利：" in r.timing[1]["value"]     # 程式直接列出，不靠 AI 寫
    assert r.timing[0]["value"].startswith("最該注意：")
    from fortune.reading.topic_reading import make_topic_reading
    tr, _ = make_topic_reading("ziwei", co, "career", period="year:2027", focus="哪個月適合開工？")
    assert tr.timing and any("已自動改看 2027 年" in w for w in tr.warnings)
    sess = S.start_session(co)
    sess["_ask"] = "2027 年什麼時候適合開工？"
    _, text, ev, _ = S._run_tool(sess, "recast_year", {"year": 2027})
    assert "已自動補看 2027 年" in text and any(e.startswith("ziwei.shiji.month.") for e in ev)
    sess["_ask"] = "2027 年營運如何？"
    _, text, ev, _ = S._run_tool(sess, "recast_year", {"year": 2027})
    assert "已自動補看" not in text


def test_palace_cards_lesson_notes_20261223():
    """2026-12-23 使用者要求：課堂補充寫進宮位卡（改寫，不寫講師與機構名）。"""
    from pathlib import Path
    base = Path(__file__).resolve().parents[1] / "fortune/knowledge/cards"
    want = {"gong.xiongdi": "創業合夥人", "gong.jiaoyou": "異性的手足", "gong.zinv": "私人物品", "gong.caibo": "能夠支配的資源",
            "gong.qianyi": "外援", "gong.fude": "合不合得來", "gong.fumu": "實質決策影響力的上級"}
    for cid, phrase in want.items():
        text = (base / f"{cid}.md").read_text(encoding="utf-8")
        assert phrase in text and "課堂筆記整理（改寫）" in text, cid


def test_love_kids_attach_xiaoxian_reference_20261223():
    """2026-12-23 使用者照建議：感情、子女問某一年另附當年小限（只當參考、不計分）；問題模式＋感情主題；回測另記小限。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.journal import judge
    from fortune.reading import question_reading as QR
    from fortune.reading.topic_reading import make_topic_reading
    from fortune.school import resolve
    from fortune.ziwei.layers import daxian_layers
    b = BirthInput(birth_date="1990-06-15", birth_time="14:30", gender="female", place="台北")
    today = date(2026, 12, 23)
    for q, key in (("今年感情如何", "love"), ("2027年會懷孕嗎", "kids")):
        m = QR.classify(q)
        assert m.key == key
        chart, *_, sp, up, _ = QR._prepare(b, q, m, None, today, None)
        xs = [f for f in chart.facts if f.id.startswith("ziwei.xiaoxian_ref.")]
        assert len(xs) == 1 and "小限命宮在" in xs[0].value and "小限參考" in sp and xs[0].id in up
    m = QR.classify("今年換工作")
    chart, *_, sp, _, _ = QR._prepare(b, "今年換工作", m, None, today, None)
    assert not any(f.id.startswith("ziwei.xiaoxian_ref.") for f in chart.facts) and "小限參考" not in sp
    nogender = BirthInput(birth_date="1990-06-15", birth_time="14:30", place="台北")
    chart, *_ = QR._prepare(nogender, "今年感情", QR.classify("今年感情"), None, today, None)
    assert not any(f.id.startswith("ziwei.xiaoxian_ref.") for f in chart.facts)
    # 位置和大限組的小限一致
    _, ch = make_topic_reading("ziwei", b, "love", period="year:2027")
    x = next(f for f in ch.facts if f.id == "ziwei.xiaoxian_ref.夫妻宮")
    dl, _, _ = daxian_layers(b.with_geo(), today, resolve())
    assert next(f for f in dl if f.id == "ziwei.xiaoxian.2027").value.startswith("小限命宮在" + x.value[5])
    _, ch = make_topic_reading("ziwei", b, "career", period="year:2027")
    assert not any(f.id.startswith("ziwei.xiaoxian_ref.") for f in ch.facts)
    # 回測：感情、子女另記小限，不影響壓力推力；其他事項沒有
    j = judge(b.with_geo(), 2021, "2021-03", "kids")
    assert set(j["xiaoxian"]) == {"hit", "shaji", "life", "palace"}
    assert "xiaoxian" not in judge(b.with_geo(), 2021, "2021-03", "work")
    assert "xiaoxian" not in judge(b.with_geo(), 2021, "2021-03", "kids", with_xiaoxian=False)


def test_natal_tianzhai_reads_birth_family_20261223b():
    """2026-12-23 使用者確認：本命田宅宮可以直接看原生家庭（規則與田宅宮卡）。"""
    from pathlib import Path
    from fortune.reading import prompt as P
    src = Path(P.__file__).read_text(encoding="utf-8")
    assert "本命田宅宮也可以直接看原生家庭" in src
    card = (Path(__file__).resolve().parents[1] / "fortune/knowledge/cards/gong.tianzhai.md").read_text(encoding="utf-8")
    assert "本命田宅宮可以直接看原生家庭" in card


def test_lesson3_huoyang_and_notes_20261223():
    """課堂第三課（2026-12-23，使用者要求全部照課堂）：火羊為大財（只看運限）、分手擎羊火星分開、四煞組合、四化落宮、合盤排序。"""
    from datetime import date
    from pathlib import Path
    from fortune.birth import BirthInput
    from fortune.chart import ziwei_chart
    from fortune.ziwei import shaji as S
    from fortune.reading import prompt as P
    from fortune.bazi import synastry as SY
    c = ziwei_chart(BirthInput(birth_date="1989-12-24", birth_time="08:10", gender="female", place="台北"), today=date(2026, 6, 1))
    hy = [f for f in c.facts if "火羊大財" in f.id]
    assert hy and all(f.group == "火羊大財" and "本命" not in f.id.split(".")[2] for f in hy)
    assert all("陀羅" not in f.note.split("；同一範圍")[0] and "鈴星" not in f.note.split("；同一範圍")[0] for f in hy)
    from fortune.ziwei.layers import keep_for
    assert keep_for("daxian", next(f.id for f in hy if ".大限." in f.id))
    assert "本命不論" in S.HOW_HUOYANG
    src = Path(P.__file__).read_text(encoding="utf-8")
    for k in ("擎羊是想清楚了就分", "火星是情緒上頭才說分", "火羊為大財", "火星陀羅是一直糾結、偶爾爆發", "化權最好在官祿"):
        assert k in src
    assert "擎羊、火星多是快來快去" not in src
    root = Path(__file__).resolve().parents[1] / "fortune/knowledge/cards"
    card = lambda n: (root / f"{n}.md").read_text(encoding="utf-8")   # noqa: E731
    assert "火羊為大財" in card("star.huoxing") and "火羊為大財" in card("star.qingyang")
    assert "鈴星陀羅是一直盤算卻算不清" in card("star.lingxing") and "能拖、能鑽研打磨" in card("star.tuoluo")
    assert "化祿最好在財帛" in card("hua.lu") and "化權不宜在六親宮" in card("hua.quan") and "化科最好在命宮、遷移、官祿" in card("hua.ke")
    assert "運限財帛化忌才是真的手頭緊" in card("hua.ji") and "遷移宮比命宮好" in card("gong.qianyi")
    assert "田宅宮的財帛位" in card("gong.xiongdi")
    assert "化忌＞化權＞化科＞化祿" in SY.RELATION_RULE["love"] and "化權飛入下屬的命宮或官祿宮" in SY.RELATION_RULE["work"]


def test_lesson2_notes_20261223():
    """課堂第二課（2026-12-23，使用者：全部照課程建議）：身宮相處建議、兩個財庫、父母宮三義、升官看四化、祿隨忌走與對宮彌補例子。"""
    from datetime import date
    from pathlib import Path
    from fortune.birth import BirthInput
    from fortune.chart import ziwei_chart, _BODY_GETALONG
    from fortune.reading import prompt as P
    assert set(_BODY_GETALONG) == {"命宮", "福德宮", "官祿宮", "遷移宮", "財帛宮", "夫妻宮"}
    c = ziwei_chart(BirthInput(birth_date="1989-12-24", birth_time="02:00", gender="female", place="台北"), today=date(2026, 6, 1))
    note = next(f.note for f in c.facts if f.id == "ziwei.body_palace")
    assert "相處建議" in note and "獨立之後才明顯" in note
    root = Path(__file__).resolve().parents[1] / "fortune/knowledge/cards"
    card = lambda n: (root / f"{n}.md").read_text(encoding="utf-8")   # noqa: E731
    assert "私房錢" in card("gong.zinv") and "全家共有" in card("gong.tianzhai")
    assert "政策與規定" in card("gong.fumu") and "職稱變高卻沒有實權" in card("gong.guanlu")
    assert "願意為伴侶花錢" in card("hua.lu") and "很想建立自己的小家" in card("hua.ji")
    assert "兄弟宮帶著母親的意見" in card("gong.fuqi")
    assert "不把化忌當破格" in card("zwgeju.sanqijiahui")
    src = Path(P.__file__).read_text(encoding="utf-8")
    assert "環境比能力重要" in src and "只有化科沒有化權" in src


# ---------------------------------------------------------------- 課堂第四課（使用者 2026-12-29：全部照課堂；內容直接點出缺點）
def test_lesson4_luck_yangtuo_blocks_borrow_20261229():
    """運限的擎羊、陀羅落進空宮，那段時間不借對宮：流年疊宮與健康提醒都會寫出來。"""
    from datetime import date
    from fortune.birth import BirthInput
    from fortune.chart import _ziwei_overlay_facts
    from fortune.ziwei import engine as Z, health as H
    c = Z.cast(BirthInput(birth_date="1983-02-15", birth_time="14:00", gender="male", place="台北"), today=date(2033, 7, 1))
    cur = c.current_daxian(2033 - 1983)
    ov = {f.id: f for f in _ziwei_overlay_facts(c, cur, 2033, "standard")}
    assert "這段時間不借對宮" in ov["ziwei.overlay.2033.父母宮"].note
    hs = [f for f in H.health_facts(c, cur, 2033, "standard") if "這段時間不借對宮" in (f.note or "")]
    assert hs and hs[0].id == "ziwei.health.watch.2033.疾厄宮"
    # 輔助函式：本命有四煞或昌曲照舊、運限羊陀才擋、其他流曜不擋
    empty = next(p for p in c.palaces if not p.major and not Z.borrow_blockers(p))
    opp = c.palaces[(c.palaces.index(empty) + 6) % 12]
    assert Z.borrow_note(empty, opp, ["流年擎羊"]).startswith("空宮，流年擎羊進來")
    assert Z.borrow_note(empty, opp, ["流祿", "流馬"]).startswith("空宮，借對宮")
    assert Z.luck_blockers(["大限陀羅", "流羊", "流月祿存"]) == ["大限陀羅", "流羊"]


def test_lesson4_changqu_health_20261229():
    from types import SimpleNamespace as N
    from fortune.ziwei import health as H

    def pal(br, major=(), lucky=(), unlucky=()):
        return N(branch=br, major=list(major), lucky=list(lucky), unlucky=list(unlucky))
    ps = {"疾厄宮": pal("寅", ["天機"], ["文昌"], ["鈴星"]), "命宮": pal("丑", ["太陽", "太陰"], ["文昌", "文曲"]),
          "福德宮": pal("卯", ["天同"])}
    out = H.changqu_natal(N(palace=lambda n: ps[n]))
    assert "肺、呼吸道、皮膚" in out["疾厄宮"][0] and "神經衰弱" in out["疾厄宮"][1] and "鈴星" in out["疾厄宮"][1]
    assert "情緒與思慮的問題多半會有" in out["命宮"][0]
    assert "福德宮" not in out


def test_lesson4_xiaoxian_health_and_text_20261229():
    from pathlib import Path
    from fortune.ziwei.layers import XIAOXIAN_REF_MATTERS, XIAOXIAN_REF_RULE
    from fortune.reading.prompt import BRIGHTNESS_RULE
    from fortune.bazi.synastry import RELATION_RULE
    from fortune.knowledge.store import load_cards
    assert XIAOXIAN_REF_MATTERS["health"] == "疾厄宮" and "健康" in XIAOXIAN_REF_RULE
    for word in ("那段時間也借不到", "逆水忌", "三層四化集中", "羊陀夾命", "注意力", "環境加個性等於結果", "約定或狀態被打破", "生肖線索", "煞忌的分布"):
        assert word in BRIGHTNESS_RULE, word
    assert "父母滿意" in RELATION_RULE["love"] and "交友宮" in RELATION_RULE["love"]
    cards = load_cards()
    for cid, word in [("star.qingyang", "注意力"), ("star.tuoluo", "白手起家"), ("fuxing.lucun", "武曲"), ("star.wenchang", "約定或狀態被打破"),
                      ("star.wenqu", "異途功名"), ("star.youbi", "守好界線"), ("star.tiankui", "坐貴向貴"), ("star.zuofu", "生肖")]:
        assert word in "\n".join(cards[cid].sections.values()), cid
    assert "缺點直說" in Path("persona/personal.yaml").read_text(encoding="utf-8")
