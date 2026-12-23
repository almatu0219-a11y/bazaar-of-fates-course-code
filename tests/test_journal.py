"""驗證日誌：某一年盤上的相關依據（只排盤，不呼叫 AI）。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.birth import BirthInput
from fortune.journal import year_basis

MEI = BirthInput(name="小美", birth_date="1990-06-15", birth_time="10:00", gender="female")
client = TestClient(app)


def test_past_year_uses_that_years_luck():
    r = year_basis(MEI, 2019)
    ids = {i["id"]: i for i in r["items"]}
    assert r["as_of"] == "2019-07-01"
    assert {"bazi.liunian.2019", "bazi.dayun.current", "ziwei.liunian.2019", "ziwei.daxian.current", "ziwei.overlay.2019.sihua"} <= set(ids)
    assert ids["ziwei.daxian.current"]["label"].startswith("2019 年當時大限（實歲 29 歲）")   # 不是今天的歲數；本流派大限用實歲
    assert ids["bazi.dayun.current"]["label"].startswith("2019 年當時")
    assert not any("2020" in i or "liuyue" in i for i in ids)                        # 只要那一年，不要流月
    assert all(not i.startswith("ziwei.health.") or ".2019." in i for i in ids)


def test_future_year_and_health():
    ids = {i["id"] for i in year_basis(MEI, 2027)["items"]}
    assert "ziwei.health.alert.2027.疾厄宮" in ids and "ziwei.liunian.2027" in ids


def test_no_birth_time_only_bazi():
    r = year_basis(BirthInput(name="x", birth_date="1990-06-15"), 2019)
    assert {i["system"] for i in r["items"]} == {"bazi"} and r["notes"]


def test_api_and_bad_year():
    ok = client.post("/api/journal/basis", json={"birth": {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}, "year": 2019})
    assert ok.status_code == 200 and ok.json()["items"]
    for y in (1980, 2200):
        bad = client.post("/api/journal/basis", json={"birth": {"name": "x", "birth_date": "1990-06-15"}, "year": y})
        assert bad.status_code == 400 and bad.json()["error"] == "bad_year"


def test_chat_returns_evidence_contents():
    r = client.post("/api/chat", json={"message": "我明年財運如何？", "birth": {"name": "小美", "birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}}).json()
    facts = {f["id"]: f for f in r["evidence_facts"]}
    assert [f["id"] for f in r["evidence_facts"]] == r["evidence"]
    assert all(f["label"] and f["value"] for f in facts.values())
    assert all("note" in f for f in facts.values())                      # 說明也回傳（大運十神、大限四化在這裡，統計要用）


def test_born_late_in_year_and_no_this_year_tag():
    co = BirthInput(name="測試公司", kind="company", birth_date="2020-10-15", birth_time="09:00", gender="male")
    r = year_basis(co, 2020)
    assert r["as_of"] == "2020-10-15"                                   # 不早於成立日
    ids = {i["id"]: i for i in r["items"]}
    assert ids["bazi.dayun.current"]["value"].startswith("尚未起運")
    assert not any("今年" in i["value"] or "今年" in i["note"] for i in r["items"])


# ---------------------------------------------------------------- 程式判斷回測（使用者 2026-12-17：性質必填、文書法律、20 件、只看紫微）
CO = BirthInput(kind="company", name="測試公司", birth_date="2015-03-10", birth_time="09:00", gender="male", place="台北")


def test_judge_year_and_month():
    from fortune.journal import judge
    j = judge(CO, 2027, "2027-04-20", "bank")
    assert j["system"] == "ziwei" and j["main"] == "父母宮" and j["lunar_year"] == 2027
    assert j["year"]["level"]["壓力"] in ("強", "中", "弱", "無") and j["year"]["cause"]
    m = j["month"]
    assert 11 <= m["months"] <= 13                                       # 同干相鄰段合併後約十二個月
    assert m["label"].startswith("國曆 2027/04/05") and m["neg"] == 5 and m["rank_neg"] == 1 and m["is_bad_top"]
    assert 0 < m["chance_bad"] < 1 and 0 < m["chance_good"] < 1
    assert m["level_neg"] == "強"
    y = judge(MEI, 2020, None, "work")
    assert y["month"] is None and y["name"] == "工作"
    assert judge(MEI, 2020, "2020-10", "bank") is None                    # 公司事項不能用在個人
    assert judge(MEI, 2020, "2020-10", None) is None
    assert judge(BirthInput(name="測", birth_date="1990-06-15", gender="female"), 2020, "2020-10", "work") is None   # 沒時辰排不出紫微
    feb = judge(MEI, 2021, "2021-01-20", "work")                         # 農曆新年前：算前一個流年
    assert feb["lunar_year"] == 2020


def test_journal_api_returns_judge():
    body = {"birth": MEI.model_dump(mode="json", exclude={"name"}), "year": 2020, "date": "2020-10", "matter": "work"}
    r = client.post("/api/journal/basis", json=body).json()
    assert r["items"] and r["judge"]["matter"] == "work" and r["judge"]["month"]
    assert client.post("/api/journal/basis", json={**body, "matter": None}).json()["judge"] is None
    j = client.post("/api/journal/judge", json=body).json()
    assert j["judge"]["month"]["months"] >= 11
    assert client.post("/api/journal/judge", json={**body, "date": "2020-13"}).status_code == 400


def test_web_matters_and_categories_match_backend():
    import re
    from pathlib import Path
    from fortune.reading.question_reading import matters
    js = Path(__file__).resolve().parents[1].joinpath("web/app.js").read_text(encoding="utf-8")
    block = js[js.index("const MATTERS = {"):js.index("const CATEGORY_MATTER")]
    for kind in ("person", "company"):
        part = block[block.index(f"{kind}: ["):]
        part = part[:part.index("]],") + 2]
        web = re.findall(r"\['(\w+)', '([^']+)'\]", part)
        assert web == [(m.key, m.name) for m in matters(kind)], kind
    cats = js[js.index("const JOURNAL_CATEGORIES = ["):].split("\n", 1)[0]
    assert "'文書法律'" in cats and "官非" not in cats
    assert "'休閒興趣'" in cats and "休閒興趣: 'kids'" in js          # 2026-12-21：興趣課、寵物等看子女宮
    assert "'外出旅行'" in cats and "外出旅行: 'travel'" in js        # 2026-12-21：出國、旅遊、出差看遷移宮
    assert "const JOURNAL_NATURES = ['好事', '壓力事件', '兩者都有'];" in js and "const BACKTEST_MIN = 20;" in js
    cm = js[js.index("const CATEGORY_MATTER = {"):js.index("const MATTER_NAME")]
    keys = {k: {m.key for m in matters(k)} for k in ("person", "company")}
    for kind in ("person", "company"):
        line = next(l for l in cm.splitlines() if l.strip().startswith(f"{kind}:"))
        assert set(re.findall(r"'(\w+)'", line)) <= keys[kind], kind


def test_web_journal_judge_not_lost_and_editable():
    """2026-12-20 使用者回報大事紀回測沒存：慢回來的帶依據請求不可蓋掉已算好的判斷；存檔前補算；卡片選單選了就存；可編輯。"""
    from pathlib import Path
    js = Path(__file__).resolve().parents[1].joinpath("web/app.js").read_text(encoding="utf-8")
    dlg = js[js.index("function openJournalDialog("):js.index("const overdue = ")]
    assert "tok === judgeTok && (replace || r.judge)" in dlg            # 帶依據：只採用最後發出的請求
    assert "if (tok !== judgeTok) return;" in dlg                       # 重算判斷：同上
    assert "if (fd.get('matter') && !judge)" in dlg and "await rejudge();" in dlg   # 存檔前判斷還沒算好就先算
    card = js[js.index("function journalEntryCard("):js.index("function renderJournal(")]
    assert "mSel.addEventListener('change', keepPick)" in card          # 卡片的事項、性質選了就存
    assert "text: '編輯', onclick: () => openJournalEdit(e)" in card
    edit = js[js.index("function openJournalEdit("):js.index("function journalEntryCard(")]
    assert "fetchYearBasis(date.slice(0, 4), date, '')" in edit and "fetchJudge(" in edit   # 改時間換依據、改事項重算


def test_static_files_revalidate():
    """網頁檔要帶 no-cache，更新後瀏覽器才不會沿用舊版（2026-12-21 使用者看不到新類別）。"""
    from fastapi.testclient import TestClient
    from fortune.api.main import app
    c = TestClient(app)
    r = c.get("/app.js")
    assert r.status_code == 200 and r.headers.get("cache-control") == "no-cache"
    assert c.get("/app.js", headers={"If-None-Match": r.headers["etag"]}).status_code == 304


def test_web_recompute_journal_follows_current_chart():
    """2026-12-23：改日光節約設定後，日誌要能依目前命盤重算；名單轉出生資料要和表單一致（含沒記勾選的舊資料不扣）。"""
    from pathlib import Path
    js = Path(__file__).resolve().parents[1].joinpath("web/app.js").read_text(encoding="utf-8")
    bp = js[js.index("async function birthFromProfile("):js.index("async function recomputeJournal(")]
    assert "p.dst === true ? base + 1 : base" in bp and "b.dst_hours = 1" in bp
    rc = js[js.index("async function recomputeJournal("):js.index("async function fetchYearBasis(")]
    assert "API.journalBasis" in rc and "fetchJudge(birth" in rc and "e.type === 'event' && e.date" in rc
    assert "依目前命盤重算全部日誌" in js
    fill = js[js.index("async function fillFormFromProfile("):js.index("function synastryKey(")]
    assert "} else if (shown) {" in fill                                  # 日光節約年份沒記勾選：照預設不扣
