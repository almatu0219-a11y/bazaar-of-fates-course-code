"""FastAPI 後端 — 契約見 docs/api.md。根路徑直接提供 web/ 靜態網頁。"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any, Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from fortune.api import limits
from fortune.bazi.synastry import synastry as do_synastry
from fortune.birth import BirthInput
from fortune.chart import COMPANY_SYSTEMS, QUESTION_SYSTEMS, CompanyBaziOnly, QuestionDivinationOnly, cast
from fortune.chat.session import chat as do_chat
from fortune.chat.session import delete_session
from fortune.config import ROOT, get_settings
from fortune.knowledge.store import get_card, load_cards
from fortune.meihua.engine import NeedsBirthHour
from fortune.reading.checks import run_checks
from fortune.reading.consistency import consistency_report
from fortune.reading.persona import load_persona
from fortune.reading.llm import AIFailed, Busy
from fortune.reading.report import Reading, make_reading, stream_reading
from fortune.liuren.engine import NeedsHour as LiurenNeedsHour
from fortune.ziwei.engine import NeedsBirthTime
from fortune.ziwei.zizhan import ZizhanNeedsGender

app = FastAPI(title="AI 命理師（課程版）", version="0.1.0")


# ---------------------------------------------------------------- 共通
def _err(status: int, code: str, message: str, **extra: Any) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "message": message, **extra})


def _meihua_error(e: NeedsBirthHour) -> JSONResponse:
    return _err(422, e.code, str(e), system="meihua")


REMOVED_SYSTEMS = {"xingming": "姓名學", "astrology": "西洋占星", "hecan": "八字＋紫微合參"}   # 2026-12 停用：程式已刪除（合參 2026-12-17）


def _name_guard(system: str, birth: BirthInput) -> JSONResponse | None:
    """扣用量之前先擋：已停用的系統（姓名學、占星、合參）；梅花易數沒時辰起不了下卦與動爻。"""
    if system in REMOVED_SYSTEMS:
        return _err(400, "system_removed", f"{REMOVED_SYSTEMS[system]}已經停用，請改用八字、紫微或其他系統")
    if system == "meihua" and not birth.has_time:
        return _meihua_error(NeedsBirthHour())
    if system == "zizhan":                       # 紫占（2026-12-17）：要時間、要上方資料的性別
        if not birth.has_time:
            return _err(422, "zizhan_needs_time", "紫占要用問事當下的日期與時間起盤，請補上時間")
        if not birth.gender:
            return _err(422, ZizhanNeedsGender.code, str(ZizhanNeedsGender()))
    return None


def _company_error(e: CompanyBaziOnly | QuestionDivinationOnly) -> JSONResponse:
    return _err(422, e.code, str(e), system=e.system)


def _question_refusal(birth: BirthInput, focus: str | None) -> JSONResponse | None:
    """問事：問題本身是主角，越界（例如生死）照人設婉拒，跟對話同一套規則；扣用量之前擋。一般解讀不檢查（行為不變）。"""
    if not (birth.is_question and focus):
        return None
    r = load_persona().match_refusal(focus)
    if not r:
        return None
    return JSONResponse(status_code=400, content={"error": "refused", "message": f"此類問題（{r.topic}）不在服務範圍",
                                                  "action": "refuse", "topic": r.topic, "reply": r.reply})


def _liuren_guard(system: str, birth: BirthInput) -> JSONResponse | None:
    """大六壬（12-7）沒有時辰起不了課：扣用量之前先回 422。公司盤只排八字與紫微，同樣在扣用量之前擋。"""
    if birth.is_company and system not in COMPANY_SYSTEMS:
        return _company_error(CompanyBaziOnly(system))
    if birth.is_question and system not in QUESTION_SYSTEMS:
        return _company_error(QuestionDivinationOnly(system))
    if system == "liuren" and not birth.has_time:
        return _err(422, LiurenNeedsHour.code, "大六壬要用時辰起課（占時），請補上時間；想占一件事，就填問事當下的日期與時間")
    return None


class _MaintenanceGate:
    """緊急開關（8-3）：MAINTENANCE=1 時所有 /api 回 503，靜態頁仍可開。
    用純 ASGI 寫（2026-12-13 改）：@app.middleware("http") 會把「連線中斷」訊號吃掉，
    合盤按「停止」時後端收不到，模型會繼續寫、繼續計費。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] == "http" and get_settings().maintenance and path.startswith("/api") and path != "/api/health":
            await _err(503, "maintenance", "命理師暫時休息中，請稍後再來")(scope, receive, send)
            return
        await self.app(scope, receive, send)


app.add_middleware(_MaintenanceGate)


def _period_guard(req: "ReadingRequest") -> JSONResponse | None:
    """指定時段、主題解讀只支援八字、紫微；日期要看得懂。在扣次數之前先擋。"""
    if req.topic:
        from fortune.reading.topic_reading import check_topic
        try:
            check_topic(req.system, req.topic, req.birth.kind, req.period)
        except ValueError as e:
            return _err(422, "topic_unsupported", str(e))
    if not req.period:
        return None
    if req.system not in ("bazi", "ziwei"):
        return _err(422, "period_unsupported", "指定時段目前只支援八字、紫微斗數")
    from fortune.period import parse_period
    try:
        period = parse_period(req.period, req.birth)
    except ValueError as e:
        return _err(400, "bad_period", str(e))
    if period.daxian and req.system != "ziwei":
        return _err(422, "period_unsupported", "指定大限只支援紫微斗數（本命、大限、小限三層）")
    return None


def _ip(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()


def _ai_failed(request: Request, e: Exception) -> JSONResponse:
    """自帶金鑰的 AI 呼叫失敗：還回這次扣的次數，回 502 與白話原因（金鑰已遮掉）。"""
    limits.refund(_ip(request))
    return _err(502, "ai_failed", f"AI 這次沒有回應成功（原因：{e}）。請再按一次；如果一直失敗，請到「AI 設定」按「驗證」。")


def _count(request: Request, weight: int = 1) -> JSONResponse | None:
    try:
        limits.check_and_count(_ip(request), weight=weight)
    except limits.LimitExceeded as e:
        return _err(429, "rate_limited", e.reason)
    return None


class LLMOverride(BaseModel):
    """使用者自帶金鑰、自選模型（只用於這一個請求，不存伺服器、不進日誌）。"""
    backend: str
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    thinking: str = ""


class SchoolMixin(BaseModel):
    school: str | None = None                                    # schools/<name>.yaml
    overrides: dict[str, dict[str, str]] | None = None           # {"bazi": {"late_zi": "same_day"}, ...}
    llm: LLMOverride | None = None                               # 自帶金鑰／自選模型


class _LLMCtx:
    """把請求的 llm 覆寫放進 contextvar；離開時還原。"""

    def __init__(self, llm: LLMOverride | None):
        from fortune.reading import providers
        self._cv = providers.REQUEST_LLM
        self._val = llm.model_dump() if llm else None
        if self._val:
            try:
                providers.from_override(self._val)             # 先驗證，錯就 400
            except ValueError as e:
                raise _SchoolError(f"AI 設定有誤：{e}")

    def __enter__(self):
        self._tok = self._cv.set(self._val)
        return self

    def __exit__(self, *a):
        self._cv.reset(self._tok)


class CastRequest(SchoolMixin):
    system: str = "bazi"
    birth: BirthInput


class AllRequest(SchoolMixin):
    birth: BirthInput


class JournalBasisRequest(SchoolMixin):
    birth: BirthInput
    year: int
    date: str | None = None                                      # 大事紀填到某月或某天（國曆）：再帶入那個月的流月、那一天的流日
    matter: str | None = None                                    # 事項（問題模式的 key）：另回傳程式當時的判斷（回測用，2026-12-17）


class RectifyEvent(BaseModel):
    year: int = Field(..., ge=1900, le=2100)
    when: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}(-\d{2})?)?$")   # 大事紀的年月或年月日
    matter: str = Field(..., max_length=20)                      # 事項 key
    nature: Literal["好事", "壓力事件", "兩者都有"]


class RectifyRequest(SchoolMixin):
    """用大事紀比對出生時辰（使用者 2026-12-18）：只送年月、事項、性質，不送標題與姓名"""
    birth: BirthInput
    events: list[RectifyEvent] = Field(..., min_length=1, max_length=100)


class LuckDateRequest(SchoolMixin):
    birth: BirthInput
    date: str                                                    # 國曆 YYYY-MM-DD：排盤疊這一天的流月、流日（使用者 2026-12-18）


class ZiweiYearRequest(SchoolMixin):
    birth: BirthInput
    year: int = Field(..., ge=1900, le=2100)                     # 農曆年：這一年的流年、小限、疊宮、煞忌等細項（使用者 2027-01-02）
    daxian_branch: str | None = None                             # 盤上按的大限命宮地支：挑這一年裡還在這個大限的日子
    date: str | None = None                                      # 疊流月、流日選的那一天（YYYY-MM-DD）：先用這天當「當時」


class ReadingRequest(SchoolMixin):
    system: str = "bazi"
    birth: BirthInput
    focus: str | None = None
    period: str | None = None                                    # 指定時段（國曆）：2027-03（整個月）或 2027-03-15（某一天）；只支援八字、紫微
    situation: str | None = Field(default=None, max_length=2000)   # 現況背景（選填，命主自述；不是盤面事實，不當依據）
    brief: bool = False                                          # 主題解讀「只看時段變化」：不寫天生底子與大環境（2026-12-13）
    topic: str | None = None                                     # 主題解讀：career／wealth／love／people／health／study（只寫一個主題；八字、紫微個人盤）
    question_mode: bool = False                                  # 問題模式（紫微，2026-12-17）：有填問題時只回答這件事
    matter: str | None = None                                    # 問題模式的事項（手動選；空＝程式自動判斷）
    owner: Literal["person", "company"] | None = None            # 紫占：上方資料是個人或公司（決定用哪一組事項）


class SynastryRequest(SchoolMixin):
    a: BirthInput
    b: BirthInput
    relation: Literal["love", "friend", "family", "work", "money", "team"] = "love"   # 關係類型（紫微北派飛化，第六章）


class GroupMember(BaseModel):
    label: str = Field(..., pattern=r"^成員[A-E]$")               # 代號；人名留在瀏覽器
    birth: BirthInput


class GroupSynastryRequest(SchoolMixin):
    """多人合盤（使用者 2027-01-01）：3–5 人"""
    people: list[GroupMember] = Field(..., min_length=3, max_length=5)
    relation: Literal["love", "friend", "family", "work", "money", "team"] = "family"


class ChatRequest(SchoolMixin):
    session_id: str | None = None
    birth: BirthInput | None = None
    message: str
    situation: str | None = Field(default=None, max_length=2000)   # 現況背景（選填；有勾才帶）
    partner: BirthInput | None = None                            # 合盤對話：對方的出生資料（只在第一句、開新對話時用）


def _school(req: SchoolMixin):
    from fortune.school import resolve
    try:
        return resolve(req.school, req.overrides)
    except (KeyError, ValueError) as e:
        raise _SchoolError(str(e))


class _SchoolError(Exception):
    pass


@app.exception_handler(_SchoolError)
async def _school_error(request: Request, exc: _SchoolError):
    msg = str(exc)
    return _err(400, "bad_llm" if msg.startswith("AI 設定") else "bad_school", msg if msg.startswith("AI 設定") else f"流派設定有誤：{msg}")


class CheckRequest(BaseModel):
    reading: dict[str, Any]
    chart: dict[str, Any]


class ConsistencyRequest(SchoolMixin):
    system: str = "bazi"
    birth: BirthInput
    runs: int = Field(default=3, ge=2, le=5)


# ---------------------------------------------------------------- 端點
@app.get("/api/health")
def health() -> dict[str, Any]:
    from fortune.reading.providers import describe, resolve
    s = get_settings()
    p = resolve()
    return {"status": "ok", "maintenance": s.maintenance, "backend": p.backend if p.ready else "mock",
            "provider": p.label if p.ready else "離線模式", "model": p.model if p.ready else None,
            "model_info": describe(p) if p.ready else None, "cards": len(load_cards())}


@app.post("/api/llm/models")
def api_llm_models(req: LLMOverride):
    """自帶金鑰：驗證金鑰並列出可用模型（金鑰只用於這次呼叫）。"""
    from fortune.reading.providers import PRESETS, list_models
    try:
        return list_models(req.model_dump())
    except ValueError as e:
        return _err(400, "bad_llm", f"AI 設定有誤：{e}", backends=list(PRESETS))


@app.get("/api/llm/backends")
def api_llm_backends() -> dict[str, Any]:
    from fortune.reading.providers import PRESETS
    return {"backends": [{"name": k, "label": v["label"], "default_model": v["model"], "base_url": v["base_url"],
                          "needs_key": k != "openai_compatible"} for k, v in PRESETS.items()],
            "thinking": ["default", "off", "low", "high"]}


@app.get("/api/geo")
def api_geo(place: str, date: str | None = None) -> dict[str, Any]:
    """出生地 → 經緯度、時區（台灣日光節約時間依出生日自動加一小時並說明）。"""
    from datetime import date as _d
    from fortune.geo import lookup
    hit = lookup(place, _d.fromisoformat(date) if date else None)
    return hit or {"name": None, "message": f"查不到「{place}」，請手動填經度與時區"}


@app.get("/api/cities")
def api_cities() -> list[dict[str, Any]]:
    from fortune.geo import cities
    return cities()


@app.get("/api/schools")
def api_schools() -> dict[str, Any]:
    from fortune.school import list_schools, resolve, schema
    return {"schools": list_schools(), "default": resolve().name, "schema": schema()}


@app.post("/api/cast")
def api_cast(req: CastRequest):
    if req.system in REMOVED_SYSTEMS:
        return _err(400, "system_removed", f"{REMOVED_SYSTEMS[req.system]}已經停用")
    try:
        return cast(req.system, req.birth, school=_school(req))
    except NeedsBirthTime as e:
        return _err(422, "needs_birth_time", "紫微斗數需要出生時辰，請對照候選命宮補填", candidates=e.candidates)
    except NeedsBirthHour as e:
        return _meihua_error(e)
    except LiurenNeedsHour as e:
        return _err(422, e.code, str(e))
    except ZizhanNeedsGender as e:
        return _err(422, e.code, str(e))
    except (CompanyBaziOnly, QuestionDivinationOnly) as e:
        return _company_error(e)
    except KeyError as e:
        return _err(400, "bad_request", str(e))


@app.post("/api/cast/all")
def api_cast_all(req: AllRequest):
    sch = _school(req)
    out: dict[str, Any] = {"bazi": cast("bazi", req.birth, school=sch), "ziwei": None, "ziwei_candidates": None}
    try:
        out["ziwei"] = cast("ziwei", req.birth, school=sch)
    except NeedsBirthTime as e:
        out["ziwei_candidates"] = e.candidates
    if req.birth.is_company:                      # 公司盤：只排八字與紫微，其他系統留空並註明
        note = str(CompanyBaziOnly())
        out.update({"company_only": note, "meihua": None, "meihua_error": None,
                    "xiaoliuren": None, "liuren": None, "liuren_error": None})
        return out
    out["meihua"], out["meihua_error"] = None, None      # 梅花易數：有時辰才排（下卦與動爻要加時辰數）
    try:
        out["meihua"] = cast("meihua", req.birth, school=sch)
    except NeedsBirthHour as e:
        out["meihua_error"] = str(e)
    out["xiaoliuren"] = cast("xiaoliuren", req.birth, school=sch)   # 小六壬（12-2 加映）：以輸入的日期時間起課；沒時辰也排（時上列十二時辰候選）
    try:                                          # 大六壬（12-7）：有時辰才起課
        out["liuren"], out["liuren_error"] = cast("liuren", req.birth, school=sch), None
    except LiurenNeedsHour as e:
        out["liuren"], out["liuren_error"] = None, str(e)
    return out


@app.post("/api/luck/date")
def api_luck_date(req: LuckDateRequest):
    """排盤疊流月、流日（使用者 2026-12-18）：某一天的紫微大限／流年／流月／流日各層（命宮、天干、四化、祿羊陀）
    與八字流年／流月／流日干支。只排盤、不叫 AI、不扣次數；算法和給 AI 的流月組、流日組相同。"""
    from datetime import date as _date, datetime as _dt

    from fortune.bazi.engine import day_pillar_of
    from fortune.chart import bazi_month_of, jie_month_pillar, lunar_text
    from fortune.ziwei.layers import date_overlay
    if req.birth.is_question:
        return _err(400, "bad_request", "問事不看流月、流日")
    try:
        day = _date.fromisoformat(req.date)
    except ValueError:
        return _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
    born = _date.fromisoformat(str(req.birth.birth_date))
    if not (_date(1900, 1, 1) <= day <= _date(2100, 12, 31)) or day < born:
        return _err(400, "bad_date", "日期要在出生（成立）之後、2100 年以前")
    sch = _school(req)
    by, _, _, _ = bazi_month_of(day, req.birth.tz)
    ms, mb = jie_month_pillar(day, req.birth.tz)
    out: dict[str, Any] = {"date": day.isoformat(), "lunar": lunar_text(day),
                           "bazi": {"year": by, "month_gz": ms + mb, "day_gz": day_pillar_of(_dt.combine(day, _dt.min.time())).gz},
                           "ziwei": None, "ziwei_error": None}
    if not req.birth.birth_time:
        out["ziwei_error"] = "紫微需要出生時辰"
        return out
    try:
        out["ziwei"] = date_overlay(req.birth, day, sch)
    except NeedsBirthTime:
        out["ziwei_error"] = "紫微需要出生時辰"
    return out


@app.post("/api/ziwei/year")
def api_ziwei_year(req: ZiweiYearRequest):
    """某一年的紫微運限細項（複製給 AI 選別年時用，使用者 2027-01-02）：照那一年排一次，只回大限與那一年的事實。只排盤、不叫 AI。"""
    from fortune.ziwei.year_facts import year_facts
    if req.birth.is_question:
        return _err(400, "bad_request", "問事盤沒有流年")
    if not req.birth.birth_time:
        return _err(422, "needs_birth_time", "紫微需要出生時辰")
    from datetime import date as _date
    try:
        on = _date.fromisoformat(req.date) if req.date else None
    except ValueError:
        return _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
    try:
        return year_facts(req.birth, req.year, _school(req), req.daxian_branch, on)
    except NeedsBirthTime:
        return _err(422, "needs_birth_time", "紫微需要出生時辰")
    except ValueError as e:
        return _err(400, "bad_year", str(e))


class LunarConvertRequest(BaseModel):
    solar: str | None = None                                     # 國曆 YYYY-MM-DD → 農曆
    year: int | None = Field(default=None, ge=1900, le=2099)     # 農曆 → 國曆
    month: int | None = Field(default=None, ge=1, le=12)
    day: int | None = Field(default=None, ge=1, le=30)
    leap: bool = False


@app.post("/api/calendar/lunar")
def api_calendar_lunar(req: LunarConvertRequest):
    """陽曆陰曆換算（使用者 2027-01-01）：給 solar 換成農曆；給 year/month/day(/leap) 換成國曆。只換算、不排盤。"""
    from datetime import date as _date

    from fortune.calendar import convert as CV
    try:
        if req.solar:
            try:
                d = _date.fromisoformat(req.solar)
            except ValueError:
                return _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
            return CV.solar_to_lunar(d)
        if req.year and req.month and req.day:
            return CV.lunar_to_solar(req.year, req.month, req.day, req.leap)
        if req.year:
            return {"year": req.year, "leap_month": CV.leap_month_of(req.year)}
    except CV.CalendarError as e:
        return _err(400, "bad_date", str(e))
    return _err(400, "bad_request", "要給國曆日期，或農曆的年月日")


class PillarsSearchRequest(BaseModel):
    year: str = Field(min_length=2, max_length=2)
    month: str = Field(min_length=2, max_length=2)
    day: str = Field(min_length=2, max_length=2)
    hour: str | None = Field(default=None, max_length=2)
    start: int = Field(default=1900, ge=1900, le=2100)
    end: int = Field(default=2100, ge=1900, le=2100)


@app.post("/api/calendar/pillars")
def api_calendar_pillars(req: PillarsSearchRequest):
    """四柱反查（使用者 2027-01-01）：給年月日（時）柱，找 1900–2100 之間符合的國曆日期與時段。只換算、不排盤。"""
    from fortune.calendar import convert as CV
    try:
        return CV.pillars_search(req.year, req.month, req.day, req.hour or None, req.start, req.end)
    except CV.CalendarError as e:
        return _err(400, "bad_pillars", str(e))


class CalendarMonthRequest(SchoolMixin):
    year: int = Field(ge=1901, le=2099)
    month: int = Field(ge=1, le=12)
    birth: BirthInput | None = None                              # 有給就加每天對這個人順不順（八字流日綜合判定）


@app.post("/api/calendar/month")
def api_calendar_month(req: CalendarMonthRequest):
    """萬年曆（使用者 2027-01-01）：一個月每天的國曆、農曆、干支、節氣、節日、黃道黑道；選了人再加較順／平／要留意。不叫 AI、不扣次數。"""
    from fortune.calendar import month as CM
    if req.birth is not None and req.birth.is_question:
        return _err(400, "bad_request", "問事盤不看萬年曆")
    try:
        return CM.month_days(req.year, req.month, req.birth, _school(req) if req.birth is not None else None)
    except CM.CalendarRangeError as e:
        return _err(400, "bad_date", str(e))


class CalendarDayRequest(BaseModel):
    date: str


@app.post("/api/calendar/day")
def api_calendar_day(req: CalendarDayRequest):
    """萬年曆點開某一天：干支、農曆、節氣、節日與通用黃曆（宜忌、沖煞、吉神凶煞、方位）。"""
    from datetime import date as _date

    from fortune.calendar import month as CM
    try:
        d = _date.fromisoformat(req.date)
    except ValueError:
        return _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
    try:
        return CM.day_detail(d)
    except CM.CalendarRangeError as e:
        return _err(400, "bad_date", str(e))


@app.post("/api/calendar/hours")
def api_calendar_hours(req: CalendarDayRequest):
    """十二時辰宜忌（通用黃曆，使用者 2027-01-02 同意）：早子、丑…亥、晚子 13 段的干支、黃道黑道、沖煞、宜忌。"""
    from datetime import date as _date

    from fortune.calendar import month as CM
    try:
        d = _date.fromisoformat(req.date)
    except ValueError:
        return _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
    try:
        return {"date": d.isoformat(), "hours": CM.day_hours_almanac(d)}
    except CM.CalendarRangeError as e:
        return _err(400, "bad_date", str(e))


@app.get("/api/calendar/terms")
def api_calendar_terms(year: int):
    """節氣年表：國曆 year 年 24 節氣的交節時刻（台灣 +8），標出八字換年、換月的「節」。"""
    from fortune.calendar import month as CM
    try:
        return {"year": year, "terms": CM.year_terms(year)}
    except CM.CalendarRangeError as e:
        return _err(400, "bad_date", str(e))


class OverviewRequest(SchoolMixin):
    birth: BirthInput
    year: int = Field(ge=1900, le=2100)


@app.post("/api/ziwei/overview")
def api_ziwei_overview(req: OverviewRequest):
    """紫微「先看這張盤說什麼」（使用者 2027-01-01 審定）：個性、這一年的重心、比較順、要留意。程式算，不叫 AI、不扣次數。"""
    from fortune.reading.overview import overview
    if req.birth.is_question:
        return _err(400, "bad_request", "問事盤不看概況")
    try:
        return overview(req.birth, req.year, _school(req))
    except NeedsBirthTime:
        return _err(422, "needs_birth_time", "紫微斗數需要出生時辰")


class TodayRequest(SchoolMixin):
    birth: BirthInput
    date: str                                                    # 國曆 YYYY-MM-DD
    day_word: str = Field(default="今天", max_length=10)          # 今天／明天／某日（AI 白話用）


def _today_day(req: TodayRequest):
    from datetime import date as _date
    try:
        day = _date.fromisoformat(req.date)
    except ValueError:
        return None, _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
    born = _date.fromisoformat(str(req.birth.birth_date))
    if not (_date(1900, 1, 1) <= day <= _date(2100, 12, 31)) or day < born:
        return None, _err(400, "bad_date", "日期要在出生（成立）之後、2100 年以前")
    if req.birth.is_question:
        return None, _err(400, "bad_request", "問事不看今日卡片")
    return day, None


@app.post("/api/today")
def api_today(req: TodayRequest):
    """今日卡片（使用者 2027-01-01）：照這個人的命盤，程式算一天的重點；不叫 AI、不扣次數。"""
    from fortune.reading import today as T
    day, bad = _today_day(req)
    if bad:
        return bad
    d = T.card(req.birth, day, _school(req))
    d["lines"] = T.lines(d)
    return d


@app.post("/api/today/hours")
def api_today_hours(req: TodayRequest):
    """幾點做什麼比較好（使用者 2027-01-02 同意）：13 個時段的八字順不順＋紫微流時化祿、化忌。程式算，不叫 AI、不扣次數。"""
    from fortune.reading import today as T
    day, bad = _today_day(req)
    if bad:
        return bad
    return T.hours(req.birth, day, _school(req))


class ZeriRequest(SchoolMixin):
    act: str = Field(max_length=10)                              # 嫁娶／入宅／動土／起造／開張／出行／安葬／簽約
    main: BirthInput                                             # 主要當事人（要是人）
    others: list[BirthInput] = Field(default_factory=list)       # 也要避開沖到的人（最多 4 位，可以是公司）
    start: str                                                   # 起日 YYYY-MM-DD
    months: int = 1                                              # 1–3


@app.post("/api/zeri/pick")
def api_zeri_pick(req: ZeriRequest):
    """挑日子（擇日，使用者 2027-01-02 同意）：董公等第＋沖＋主要當事人順不順＋黃道，分推薦／要留意／不建議三層。
    程式算，不叫 AI、不扣次數、不進日誌計分；姓名不送來（前端只送出生資料，others 依順序對名字）。"""
    from datetime import date as _date

    from fortune.calendar import zeri as ZR
    try:
        start = _date.fromisoformat(req.start)
    except ValueError:
        return _err(400, "bad_date", "日期格式要是 YYYY-MM-DD")
    try:
        return ZR.pick(req.act, req.main, req.others, start, req.months, _school(req))
    except ZR.ZeriError as e:
        return _err(400, "bad_zeri", str(e))


@app.post("/api/today/ai")
def api_today_ai(req: TodayRequest, request: Request):
    """今日卡片的 AI 白話（選用，一次呼叫、用自己的金鑰）：只把程式算好的重點改寫成一段話。"""
    from fortune.reading import today as T
    day, bad = _today_day(req)
    if bad:
        return bad
    if (r := _count(request)):
        return r
    d = T.card(req.birth, day, _school(req))
    try:
        with _LLMCtx(req.llm):
            res = T.ai_text(d, req.day_word)
    except AIFailed as e:
        return _ai_failed(request, e)
    limits.add_cost(res.cost_usd, kind="today", backend=res.backend, model=res.model, byok=res.byok,
                    input_tokens=res.input_tokens, output_tokens=res.output_tokens, cache_read_tokens=res.cache_read_tokens)
    return {"date": d["date"], "text": res.text, "backend": res.backend, "model": res.model, "byok": res.byok, "cost_usd": res.cost_usd}


@app.post("/api/journal/basis")
def api_journal_basis(req: JournalBasisRequest):
    """驗證日誌：某一年盤上的相關依據（只排盤，不呼叫 AI）。日誌存在使用者的瀏覽器，這裡不保存。"""
    from fortune.journal import judge, year_basis
    try:
        out = year_basis(req.birth, req.year, school=_school(req), when=req.date)
        out["judge"] = judge(req.birth, req.year, req.date, req.matter, school=_school(req)) if req.matter else None
        return out
    except ValueError as e:
        return _err(400, "bad_year", str(e))


@app.post("/api/journal/judge")
def api_journal_judge(req: JournalBasisRequest):
    """驗證日誌補算：舊記錄只算程式當時的判斷（紫微，不呼叫 AI、不保存）。"""
    from fortune.journal import judge
    try:
        if req.date:
            from fortune.period import parse_period
            parse_period(req.date, req.birth)
        return {"judge": judge(req.birth, req.year, req.date, req.matter, school=_school(req))}
    except ValueError as e:
        return _err(400, "bad_year", str(e))


@app.post("/api/journal/rectify")
def api_journal_rectify(req: RectifyRequest):
    """用大事紀比對出生時辰：12 個時辰各排紫微盤，逐件看程式判斷對不對得上（不呼叫 AI、不扣次數、不保存、不改時辰）。"""
    if req.birth.is_question:
        return _err(400, "not_birth", "問事的起盤時間不能比對時辰")
    from fortune.rectify import rectify
    try:
        return rectify(req.birth, [e.model_dump() for e in req.events], school=_school(req))
    except NeedsBirthTime:
        return _err(400, "needs_time", "紫微排不出來")
    except ValueError as e:
        return _err(400, "bad_event", str(e))


@app.post("/api/reading")
def api_reading(req: ReadingRequest, request: Request):
    if (r := _liuren_guard(req.system, req.birth) or _question_refusal(req.birth, req.focus)):
        return r
    if (r := _name_guard(req.system, req.birth) or _period_guard(req) or _count(request)):
        return r
    try:
        with _LLMCtx(req.llm):
            reading, _chart = make_reading(req.system, req.birth, focus=req.focus, school=_school(req), period=req.period, situation=req.situation, topic=req.topic, brief=req.brief, question_mode=req.question_mode, matter=req.matter, owner=req.owner)
    except AIFailed as e:
        return _ai_failed(request, e)
    except NeedsBirthTime as e:
        return _err(422, "needs_birth_time", "紫微斗數需要出生時辰", candidates=e.candidates)
    _charge(reading, "reading")
    return reading


def _charge(reading: Reading, kind: str) -> None:
    u = reading.usage or {}
    limits.add_cost(reading.cost_usd, kind=kind, backend=reading.backend, model=reading.model, byok=reading.byok,
                    input_tokens=u.get("input_tokens", 0), output_tokens=u.get("output_tokens", 0), cache_read_tokens=u.get("cache_read_tokens", 0))


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


@app.post("/api/reading/stream")
def api_reading_stream(req: ReadingRequest, request: Request):
    if (r := _liuren_guard(req.system, req.birth) or _question_refusal(req.birth, req.focus)):
        return r
    if (r := _name_guard(req.system, req.birth) or _period_guard(req) or _count(request)):
        return r

    _LLMCtx(req.llm)                     # 先驗證設定（錯就 400，而不是串流中才失敗）
    school = _school(req)
    from fortune.reading import providers as _prov
    provider = _prov.from_override(req.llm.model_dump()) if req.llm else None   # 串流跨執行緒，明確傳 provider

    def gen() -> Iterator[str]:
        try:
            for item in stream_reading(req.system, req.birth, focus=req.focus, school=school, provider=provider, period=req.period, situation=req.situation, topic=req.topic, brief=req.brief, question_mode=req.question_mode, matter=req.matter, owner=req.owner):
                if isinstance(item, tuple):
                    reading, _chart = item
                    _charge(reading, "reading_stream")
                    yield _sse("done", reading.model_dump(mode="json"))
                elif isinstance(item, Busy):                    # 模型太忙、正在自動重試：給畫面顯示，不是解讀文字
                    yield _sse("status", {"message": item.message})
                else:
                    yield _sse("delta", {"text": item})
        except AIFailed as e:
            limits.refund(_ip(request))
            yield _sse("error", {"error": "ai_failed", "message": f"AI 這次沒有回應成功（原因：{e}）。請再按一次；如果一直失敗，請到「AI 設定」按「驗證」。"})
        except NeedsBirthTime as e:
            yield _sse("error", {"error": "needs_birth_time", "message": "紫微斗數需要出生時辰", "candidates": e.candidates})
        except Exception as e:  # noqa: BLE001
            yield _sse("error", {"error": "internal", "message": str(e)})

    return _ClosingStream(_close_on_disconnect(gen()), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


_END = object()


class _ClosingStream(StreamingResponse):
    """連線中斷時 Starlette 不會主動收掉產生器（要等垃圾回收）：這裡不論正常結束或中斷都立刻 aclose。"""

    async def stream_response(self, send) -> None:
        import anyio
        try:
            await super().stream_response(send)
        finally:
            aclose = getattr(self.body_iterator, "aclose", None)
            if aclose:
                with anyio.CancelScope(shield=True):
                    await aclose()


async def _close_on_disconnect(it: Iterator[str]):
    """把同步的串流包成非同步：使用者按「停止解讀」或關掉頁面（連線中斷）時，主動關掉產生器，
    往上游（Google 等）的連線跟著關，模型不再繼續寫、不再計費（使用者 2026-12-13）。"""
    import anyio
    from starlette.concurrency import run_in_threadpool
    try:
        while True:
            item = await run_in_threadpool(next, it, _END)
            if item is _END:
                break
            yield item
    finally:
        with anyio.CancelScope(shield=True):
            for _ in range(100):                         # 另一個執行緒可能還在跑 next()：等它跑完再關
                try:
                    await run_in_threadpool(it.close)
                    break
                except ValueError:
                    await anyio.sleep(0.05)


async def _cancellable(request: Request, work):
    """在背景執行緒跑 work(cancel)；使用者按「停止」或關掉頁面（連線中斷）時 cancel.set()，
    work 裡登記的收尾會關掉往模型的連線，不再計費（使用者 2026-12-13：合盤、對話都要能停）。停下來回 499。"""
    import threading

    import anyio
    from starlette.concurrency import run_in_threadpool

    from fortune.bazi.synastry import SynastryCancelled
    from fortune.chat.session import ChatCancelled
    from fortune.reading.llm import Cancel
    cancel, done = Cancel(), threading.Event()

    def run():
        try:                                       # 例外帶出來在 task group 外處理（anyio 會把 task group 裡的例外包成 ExceptionGroup）
            return work(cancel), None
        except BaseException as e:  # noqa: BLE001
            return None, e

    async def watch():
        while not done.is_set():
            if await request.is_disconnected():
                cancel.set()
                return
            await anyio.sleep(0.3)

    async with anyio.create_task_group() as tg:
        tg.start_soon(watch)
        try:
            result, err = await run_in_threadpool(run)
        finally:
            done.set()
            tg.cancel_scope.cancel()
    if isinstance(err, (SynastryCancelled, ChatCancelled)):
        return Response(status_code=499)
    if err is not None:
        raise err
    return result


@app.post("/api/synastry")
async def api_synastry(req: SynastryRequest, request: Request):
    """合盤。按「停止合盤」或關掉頁面時，立刻關掉往模型的串流（_cancellable）。"""
    if (r := _count(request)):
        return r

    def work(cancel):
        try:
            with _LLMCtx(req.llm):
                return do_synastry(req.a, req.b, school=_school(req), relation=req.relation, cancel=cancel)
        except AIFailed as e:
            return _ai_failed(request, e)
    return await _cancellable(request, work)


def _group_people(req: GroupSynastryRequest):
    labels = [m.label for m in req.people]
    if len(set(labels)) != len(labels):
        return None, _err(400, "bad_request", "成員代號重複")
    if any(m.birth.is_question or m.birth.is_company for m in req.people):
        return None, _err(400, "bad_request", "多人合盤只看個人盤")
    return [(m.label, m.birth) for m in req.people], None


@app.post("/api/synastry/group")
def api_synastry_group(req: GroupSynastryRequest):
    """多人合盤的程式比對（飛化表＋每一對的比對項目）：只排盤、不叫 AI、不扣次數。"""
    from fortune.bazi.synastry_group import group
    people, bad = _group_people(req)
    if bad:
        return bad
    return group(people, school=_school(req), relation=req.relation)


@app.post("/api/synastry/group/ai")
def api_synastry_group_ai(req: GroupSynastryRequest, request: Request):
    """多人合盤的 AI 整體互動（選用，一次呼叫）。"""
    from fortune.bazi.synastry_group import group, group_reading
    people, bad = _group_people(req)
    if bad:
        return bad
    if (r := _count(request)):
        return r
    g = group(people, school=_school(req), relation=req.relation)
    try:
        with _LLMCtx(req.llm):
            text, res = group_reading(g)
    except AIFailed as e:
        return _ai_failed(request, e)
    limits.add_cost(res.cost_usd, kind="synastry_group", backend=res.backend, model=res.model, byok=res.byok,
                    input_tokens=res.input_tokens, output_tokens=res.output_tokens, cache_read_tokens=res.cache_read_tokens)
    return {"text": text, "backend": res.backend, "model": res.model, "byok": res.byok, "cost_usd": res.cost_usd}


@app.post("/api/chat")
async def api_chat(req: ChatRequest, request: Request):
    """對話。按「停止」或關掉頁面時，立刻關掉往模型的連線，這一句不存進對話紀錄（_cancellable）。"""
    if (r := _count(request)):
        return r
    return await _cancellable(request, lambda cancel: _chat_work(req, request, cancel))


def _chat_work(req: ChatRequest, request: Request, cancel):
    try:
        with _LLMCtx(req.llm):
            out = do_chat(req.session_id, req.message, req.birth, school=_school(req) if (req.school or req.overrides) else None,
                          situation=req.situation, partner=req.partner, cancel=cancel)
    except AIFailed as e:
        return _ai_failed(request, e)
    except KeyError as e:
        return _err(404, "session_not_found", str(e))
    if out.get("action") == "refuse":
        return JSONResponse(status_code=400, content={"error": "refused", "message": f"此類問題（{out.get('topic', '越界')}）不在服務範圍", **out})
    if out.get("usage") and out.get("backend"):
        from fortune.reading.providers import cost_of
        usd = cost_of(out.get("model", ""), out["usage"]["input_tokens"], out["usage"]["output_tokens"])
        out["cost_usd"] = usd
        out["byok"] = bool(req.llm)
        limits.add_cost(usd, kind="chat", backend=out["backend"], model=out.get("model", ""), byok=bool(req.llm),
                        input_tokens=out["usage"]["input_tokens"], output_tokens=out["usage"]["output_tokens"])
    return out


@app.delete("/api/chat/{session_id}")
def api_chat_delete(session_id: str):
    """使用者刪除自己的對話與命盤（8-3 個資）。"""
    return {"deleted": delete_session(session_id)}


@app.post("/api/check")
def api_check(req: CheckRequest):
    from fortune.chart import ChartData
    reading = Reading.model_validate(req.reading)
    chart = ChartData.model_validate(req.chart)
    return run_checks(reading, chart)


@app.post("/api/consistency")
def api_consistency(req: ConsistencyRequest, request: Request):
    if (r := _liuren_guard(req.system, req.birth)):
        return r
    if (r := _name_guard(req.system, req.birth) or _count(request, weight=req.runs)):
        return r
    try:
        with _LLMCtx(req.llm):
            rep = consistency_report(req.system, req.birth, runs=req.runs, school=_school(req))
        for r in rep.get("readings", []):
            _charge(Reading.model_validate(r), "consistency")
        rep.pop("readings", None)
        return rep
    except NeedsBirthTime as e:
        return _err(422, "needs_birth_time", "紫微斗數需要出生時辰", candidates=e.candidates)


@app.get("/api/cards")
def api_cards(full: bool = False) -> list[dict[str, Any]]:
    """卡片清單；full=1 連關鍵字與全文一起給（知識卡分頁用，2027-01-01，約 400 KB）。"""
    if full:
        return [c.as_dict() for c in load_cards().values()]
    return [{"id": c.id, "name": c.name, "type": c.type, "system": c.system} for c in load_cards().values()]


@app.get("/api/cards/{card_id}")
def api_card(card_id: str):
    c = get_card(card_id)
    return c.as_dict() if c else _err(404, "card_not_found", f"沒有 {card_id} 這張卡")


@app.get("/api/persona")
def api_persona() -> dict[str, Any]:
    return load_persona().public()


@app.get("/api/usage")
def api_usage() -> dict[str, Any]:
    return limits.usage()


class _FreshStatic(StaticFiles):
    """網頁檔每次都向伺服器確認有沒有新版（沒變就回 304，照樣用瀏覽器裡的）。
    2026-12-21：沒有這個標頭時，瀏覽器會自己沿用舊版一段時間，更新後看不到新功能。"""
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r


# 靜態網頁放最後，才不會蓋掉 /api
app.mount("/", _FreshStatic(directory=str(ROOT / "web"), html=True), name="web")
