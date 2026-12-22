"""出生資料 — 整個系統唯一的輸入。

規格書（第 3 章）的「輸入資料」欄位就對應這個模型：
日期必填；時辰可不填（八字退回三柱、紫微會要求補填）；出生地用來算真太陽時。
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from pydantic import BaseModel, Field, field_validator, model_validator

# 只知道時辰（區間）時的選項：值 → (顯示名稱, 代表時刻)。代表時刻取區間正中間，離兩端都有一小時，不會被分鐘誤差帶到隔壁時辰。
# 子時分早晚：晚子是當天 23–24 點（八字依流派可能換日），早子是當天 0–1 點。
SHICHEN: dict[str, tuple[str, time]] = {
    "早子": ("早子時（00–01 點）", time(0, 30)), "丑": ("丑時（01–03 點）", time(2, 0)), "寅": ("寅時（03–05 點）", time(4, 0)),
    "卯": ("卯時（05–07 點）", time(6, 0)), "辰": ("辰時（07–09 點）", time(8, 0)), "巳": ("巳時（09–11 點）", time(10, 0)),
    "午": ("午時（11–13 點）", time(12, 0)), "未": ("未時（13–15 點）", time(14, 0)), "申": ("申時（15–17 點）", time(16, 0)),
    "酉": ("酉時（17–19 點）", time(18, 0)), "戌": ("戌時（19–21 點）", time(20, 0)), "亥": ("亥時（21–23 點）", time(22, 0)),
    "晚子": ("晚子時（23–24 點）", time(23, 30)),
}


class BirthInput(BaseModel):
    kind: str = Field(default="person", description="person（個人，預設）｜company（公司：日期填成立日、時間填開幕時辰、gender 填負責人性別，只決定大運／大限方向；排八字與紫微）"
                                                    "｜question（問事：日期時間填問事當下，只能用梅花、小六壬、大六壬起卦）")
    name: str | None = Field(default=None, description="稱呼（顯示用，可不填）")
    birth_date: date = Field(..., description="出生日期（公曆）")
    birth_time: time | None = Field(default=None, description="出生時刻；不知道就留空")
    shichen: str | None = Field(default=None, description="只知道時辰時填這個（早子、丑、寅…亥、晚子）；填了就照這個時辰排，不換算真太陽時與日光節約時間，並蓋過 birth_time")
    gender: str | None = Field(default=None, description="male / female；大運與大限方向需要")
    place: str | None = Field(default=None, description="出生地名（顯示用）")
    longitude: float | None = Field(default=None, ge=-180, le=180, description="出生地經度，算真太陽時用")
    tz_offset_hours: float = Field(default=8.0, description="出生地時區（台灣 +8；日光節約時間那幾年 +9）")
    dst_hours: float = Field(default=0.0, ge=0, le=2, description="時區裡有幾小時是日光節約時間（查出生地時自動填）；不換算真太陽時，日柱時柱照標準時排")
    use_true_solar_time: bool | None = Field(default=None, description="有經度時是否換算真太陽時；空＝照流派設定")
    birth_order: int | None = Field(default=None, ge=1, le=2, description="雙胞胎出生順序：1＝先出生（用原盤）、2＝後出生（紫微以原盤兄弟宮立太極為命宮）；空＝不是雙胞胎。只影響紫微、只用在個人盤")

    @property
    def twin_second(self) -> bool:
        """雙胞胎後出生：紫微以原盤兄弟宮立太極（公司、問事不適用）。"""
        return self.birth_order == 2 and self.kind == "person"

    @field_validator("gender")
    @classmethod
    def _norm_gender(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        v = v.strip().lower()
        alias = {"男": "male", "m": "male", "male": "male", "女": "female", "f": "female", "female": "female"}
        if v not in alias:
            raise ValueError("gender 須為 male/female（或 男/女）")
        return alias[v]

    @field_validator("kind", mode="before")
    @classmethod
    def _norm_kind(cls, v) -> str:
        v = (str(v).strip().lower() if v is not None else "") or "person"
        alias = {"person": "person", "個人": "person", "company": "company", "公司": "company", "question": "question", "問事": "question"}
        if v not in alias:
            raise ValueError("kind 須為 person（個人）、company（公司）或 question（問事）")
        return alias[v]

    @property
    def is_company(self) -> bool:
        return self.kind == "company"

    @property
    def is_question(self) -> bool:
        return self.kind == "question"

    @field_validator("shichen")
    @classmethod
    def _norm_shichen(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        v = v.strip().removesuffix("時")
        if v not in SHICHEN:
            raise ValueError("shichen 須為 早子、丑、寅、卯、辰、巳、午、未、申、酉、戌、亥、晚子 其中之一")
        return v

    @model_validator(mode="after")
    def _apply_shichen(self) -> "BirthInput":
        """選了時辰：用區間正中間的時刻排盤，並關掉真太陽時與日光節約時間的換算（家人說丑時就照丑時排）。"""
        if self.shichen:
            self.birth_time = SHICHEN[self.shichen][1]
            self.use_true_solar_time = False
            if self.dst_hours:                    # 時辰是傳統說法，不含時鐘撥快：時區退回標準時
                self.tz_offset_hours -= self.dst_hours
            self.dst_hours = 0.0
        return self

    @property
    def shichen_label(self) -> str | None:
        return SHICHEN[self.shichen][0] if self.shichen else None

    @field_validator("birth_date")
    @classmethod
    def _sane_year(cls, v: date) -> date:
        if not (1900 <= v.year <= 2100):
            raise ValueError("出生年須在 1900–2100 之間（節氣算法的可靠範圍）")
        return v

    def with_geo(self) -> "BirthInput":
        """有地名但沒填經度時，用離線城市表補經度與時區。台灣日光節約時間的年份：預設不扣（2026-12-22 使用者決定），時區用標準時。"""
        if self.longitude is not None or not self.place:
            return self
        from fortune.geo import lookup
        hit = lookup(self.place, self.birth_date)
        if not hit:
            return self
        dst = 1.0 if hit.get("dst") else 0.0
        if self.shichen:                          # 選時辰：時區用標準時、不扣日光節約時間（同 _apply_shichen）
            return self.model_copy(update={"longitude": hit["longitude"], "tz_offset_hours": hit["tz_offset_hours"] - dst, "dst_hours": 0.0,
                                           "place": self.place + ("（依時辰排，不套用日光節約時間）" if dst else "")})
        # 2026-12-22 使用者決定：全站預設不扣日光節約時間（證件時間當標準時）；要扣時明確送 tz_offset_hours＋dst_hours
        return self.model_copy(update={"longitude": hit["longitude"], "tz_offset_hours": hit["tz_offset_hours"] - dst, "dst_hours": 0.0,
                                       "place": self.place + (f"（{hit['note']}；本站預設不扣，照證件時間排）" if dst else (f"（{hit['note']}）" if hit.get("note") else ""))})

    @property
    def has_time(self) -> bool:
        return self.birth_time is not None

    @property
    def tz(self) -> timezone:
        return timezone(timedelta(hours=self.tz_offset_hours))

    @property
    def clock_dt(self) -> datetime:
        """手錶時間（帶時區）。沒有時辰時以正午代替，只用來定年、月、日柱。"""
        return datetime.combine(self.birth_date, self.birth_time or time(12, 0), tzinfo=self.tz)

    @property
    def standard_dt(self) -> datetime:
        """標準時：手錶時間扣掉日光節約時間。不換算真太陽時的時候，日柱、時柱用它排；年、月照樣用手錶時間比交節。"""
        if not self.dst_hours or self.birth_time is None:
            return self.clock_dt
        return (self.clock_dt - timedelta(hours=self.dst_hours)).replace(tzinfo=timezone(timedelta(hours=self.tz_offset_hours - self.dst_hours)))

    def label(self) -> str:
        who = self.name or ("公司" if self.is_company else "問事" if self.is_question else "命主")
        when = self.birth_date.isoformat() + (f" {self.shichen_label}" if self.shichen else f" {self.birth_time.strftime('%H:%M')}" if self.birth_time else "（時辰不明）")
        where = f"・{self.place}" if self.place else ""
        return f"{who}・{when}{where}"
