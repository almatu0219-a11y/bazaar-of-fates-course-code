# API 契約

後端 FastAPI，前綴 `/api`。根路徑 `/` 直接提供 `web/` 的靜態網頁，所以 `python -m fortune` 一個指令就有前後端。

## 共通

- 出生資料 `birth`（所有端點共用）：
  ```json
  {"name": "小美", "birth_date": "1990-06-15", "birth_time": "14:30", "gender": "female",
   "place": "台北", "longitude": 121.5, "tz_offset_hours": 8, "use_true_solar_time": true}
  ```
  `birth_time`、`gender`、`place`、`longitude` 都可省略。省略時辰：八字只排三柱；紫微回 `needs_birth_time`。
  只知道時辰時改送 `shichen`（`早子`、`丑`、`寅`…`亥`、`晚子`，也收「丑時」寫法）：以該時辰正中間的時刻排盤，不換算真太陽時、不扣日光節約時間（時區退回標準時），並蓋過 `birth_time`。
  `kind`：`person`（預設）或 `company`（公司命盤：日期填成立日、時間填開幕時辰、`gender` 填負責人性別，只決定大運方向）。公司盤排八字與紫微，六段改為總論、經營體質、營運管理、合作與團隊、財務、流年；八字十神引用 `qiye.` 公司卡，紫微十二宮改用公司的意思、引用 `qiye.gong.` 公司宮位卡（合作與團隊以夫妻宮的三方四正判吉凶，交友宮只作描述）。其他系統回 `422 company_bazi_only`（代碼沿用舊名；解讀類在扣用量之前擋），`/api/cast/all` 只回八字與紫微並附 `company_only` 說明。
  個資：網站前端送出的出生資料**一律不帶 `name`**（姓名只留在使用者的瀏覽器，畫面上的名字由前端把回傳的「命主・…」換掉；姓名學已刪除，姓名沒有任何理由送出）。送給 AI 的 prompt 一律寫「命主」（公司「本公司」、問事「問事人」）。一頁式報告的出生資料經 `localStorage`（`bof.report`）交給 `report.html`，網址不帶個資（舊的網址參數仍可用）。
  `kind: "question"`（問事）：`birth_date`／`birth_time` 填問事當下，只能用 `meihua`、`xiaoliuren`、`liuren`、`zizhan`（紫占，見下方；其他回 `422 question_divination_only`）；`focus` 填所問之事，六段都圍繞這件事回答，梅花六段改為總論、自己（體卦）、過程（互卦）、雙方（本卦體用）、結果（變卦）、時機（吉凶規則不變）；問題觸及人設婉拒的主題時，`/api/reading` 在扣用量之前回 `400 refused`。
  小六壬（`xiaoliuren`）把 `birth_date`＋`birth_time` 當成起課時刻：填生辰就是以生辰起課，問事請填問事當下；省略時辰不報錯，時上改列十二時辰候選。
  有 `place` 但沒 `longitude` 時，伺服器用離線城市表補經度與時區；台灣日光節約時間的年份預設不扣（2026-12-22，時區 +8、`dst_hours` 0，`place` 附註「本站預設不扣」），要扣時自己送 `tz_offset_hours: 9, dst_hours: 1`。
  `birth_order`（雙胞胎，選填，只用在個人盤、只影響紫微）：`1`＝先出生，用原盤；`2`＝後出生，以原盤兄弟宮立太極為命宮——十二宮宮名、大限起點、命主星從新命宮起，星曜位置、五行局、身宮地支照原盤；盤面事實多一條 `ziwei.twin`。八字不受影響。
- 錯誤格式：`{"error": "<code>", "message": "<中文說明>", ...}`
  - `422 needs_birth_time`：紫微缺時辰，附 `candidates`（十二時辰的命宮主星，給使用者對照）
  - `400 system_removed`：`system` 是已刪除的 `xingming`（姓名學）、`astrology`（西洋占星）或 `hecan`（八字＋紫微合參，2026-12-17 刪除），在扣用量之前擋
  - `422 needs_birth_time` 且 `system: "meihua"`：梅花易數缺時辰（下卦與動爻都要加時辰數），不附 `candidates`；解讀類端點在扣用量之前就擋
  - `422 liuren_needs_time`：大六壬沒有時辰（占時）起不了課；`/api/reading` 在扣用量之前就回
  - `429 rate_limited`：超過每人每日次數或全站上限
  - `503 maintenance`：緊急開關已開
  - `400 refused`：越界問題（醫療／投資／法律／生死），附 `reply` 為命理師的婉拒語

### 流派（所有 POST 都可帶）

```json
{"school": "clock-time", "overrides": {"bazi": {"late_zi": "same_day"}, "ziwei": {"leap_month": "same"}}}
```
`school` 省略＝站台預設（`.env` 的 `SCHOOL`）；`overrides` 只放改過的開關。錯誤回 `400 bad_school`。
小六壬的開關：`{"xiaoliuren": {"late_zi": "next_day"}}`（晚子時農曆日算隔日，預設 `same_day` 不換）；時辰用真太陽時或手錶時間跟 `bazi.true_solar_time` 同一個開關。
`GET /api/schools` → `{default, schools[{name,title,source,description}], schema{bazi{開關{options{值:文字}, default}}, ziwei{…}, meihua{…}, …}}`。
梅花易數的開關在 `overrides.meihua`：`hour_source`（`true_solar`｜`clock`）、`late_zi`（`same_day` 晚子時農曆日不換｜`next_day` 算隔日）；`schema.meihua` 一起回傳，梅花盤的 `school.settings.meihua` 是實際採用的值。
大六壬的開關：`overrides.liuren.yuejiang`（`zhongqi` 中氣換將｜`jie` 節換將）、`overrides.liuren.guiren`（`niuyang` 甲戊庚牛羊｜`yangniu` 甲羊戊庚牛）。
`ChartData` 多 `school{name,title,source,summary,settings}`；每條 fact 多 `alternatives[{switch,option,label,value}]`（換一派會得到什麼）；`payload.school_dependent[]` 列出受流派影響的事實 id。

### 自帶金鑰、自選模型（所有會叫 AI 的 POST 都可帶）

```json
{"llm": {"backend": "gemini", "api_key": "…", "model": "gemini-2.5-pro", "base_url": "", "thinking": "off"}}
```
只用於這一個請求：伺服器不保存、不記錄金鑰（錯誤訊息裡會遮罩）。費用照常寫進 `cost_log.csv`（kind 加 `:byok`）但**不算站台每日預算**；每人每日次數照算。`Reading.byok`／chat 回覆的 `byok` 為 true。
- `GET /api/llm/backends` → 可用後端、預設模型、是否需要金鑰
- `POST /api/llm/models` `{backend, api_key, base_url?}` → `{ok, label, models[], served, error}`（驗證金鑰、列模型、探一次實際服務的模型）
- 設定不合法 → `400 bad_llm`
- 費用估算（2026-12-18 核對 Gemini 官方定價頁）：`providers.model_price(model)` 依 `MODEL_PRICES` 與 `PRICE_CHANGES`（已公告的調價，生效日起用新價）；Gemini 3.6 Flash 輸入 $0.75／輸出 $3.75（每百萬 token），2027-01-01 起 $1.50／$7.50；沒列的 Gemini 模型暫用 3.6 Flash 的價。快取讀取以輸入價一成計。OpenAI 相容端點的輸出 token 取 `completion_tokens` 與 `total_tokens − prompt_tokens` 較大者（思考的字數照輸出價收費，Gemini 不一定算進 completion）。
- 自帶金鑰花費加總（前端，使用者 2026-12-18）：回覆帶 `cost_usd` 且請求帶了 `llm` 時，網頁把金額記在瀏覽器 `localStorage`（`bof.byokSpend`：`{since, days: {YYYY-MM-DD: {模型: {usd, n}}}}`），主頁與一頁式報告共用；「AI 設定」摘要顯示本月，所有金額後面附台幣（固定 1 美元＝32 元，使用者 2026-12-18），展開看今天、本月、累計與各模型，可歸零；名單匯出備份帶 `byok_spend`，匯入時同一天同模型取較大的一筆。伺服器不保存。中途停止的那次拿不到金額，不記。

## 命盤 `ChartData`

```json
{
  "system": "bazi", "system_zh": "八字", "subject": "小美・1990-06-15 14:30・台北",
  "birth": {...}, "cast_at": "2026-10-08T10:00:00",
  "facts": [{"id": "bazi.day_master", "group": "日主", "label": "日主", "value": "辛金", "note": "陰金"}],
  "payload": {...},
  "warnings": ["大運逆行，3.1 歲起運"], "missing": []
}
```

`payload` 畫面用：

- 八字：`pillars[]`（每柱 `name/stem/branch/gz/stem_elem/branch_elem/zodiac/hidden_stems/stem_god/hidden_gods` ＋ `nayin/kongwang/changsheng/shensha[]`）、`day_master`、`strength{score,label,favourable,notes}`、`dayun[]`（每運 `gz/start_age/end_age/start_year/stem_god/branch_god` ＋ `changsheng/shensha[]/liunian[10]{year,gz,stem_god,branch_god,taisui[]}`）（`taisui`＝出生年支對流年地支的犯太歲，取 值／沖／刑／害／破，沒犯為空陣列；流年事實 `bazi.liunian.YYYY` 的 note 也寫「犯太歲：…」，公司盤不標）、`age`、`true_solar_time`、`solar_correction_min`、`month_term`
  - 旺衰 v2 事實：`bazi.strength`（note 含各類分數）、`bazi.favourable`、`bazi.yongshen`、`bazi.tiaohou`、`bazi.pattern`
  - 黃曆（可選，裝 oracles 才有；文字已轉繁體台灣用語）：`almanac{xiu,xiu_luck,zhixing,pengzu[],day_yi[],day_ji[],jishen[],xiongsha[],positions{},taixi,shengong,mingong,source}|null`
  - 詳細盤面：`lunar{year_gz,zodiac,month,day,is_leap,text}`、`terms{prev{name,time},next{name,time}}`、`qiyun{forward,years,months,days,hours,start_age,jiaoyun,huanyun_digit,text}`、`taiyuan{gz,nayin}`、`minggong{gz,nayin}|null`、`relations[]{kind(合|沖|刑|害|破|會),text,pillars[]}`、`shensha[]{name,where,basis}`、`liuyue{year,months[12]{term,gz,stem_god,branch_god}}`、`chenggu{total_qian,text,parts{year,month,day,hour},verse,note}`
- 紫微：`palaces[12]`（依地支子→亥；每宮 `name/branch/stem/gz/major/lucky/unlucky/other/hua{星:化}/minor（雜曜）/is_body/is_laiyin/self_hua{星:化}/inward_hua{星:化}/daxian[起,迄]/is_empty`（self_hua 離心自化、inward_hua 對宮化入） ＋ `changsheng/boshi`（十二長生、博士十二神）＋ `brightness{星:廟旺利陷}`（只論日月）＋ `adjective_stars[]`（＝minor，三十六顆雜曜，本引擎自排：`fortune/ziwei/minor.py`，與 x-iztro 逐格一致；截路、空亡合稱「截空」，兩宮都標截空；三十五顆（截空算一顆）都有知識卡、都寫進宮位事實交給 AI（2026-12-11 第四批十四顆標準資料卡；卡的「宮位」欄是十二宮作用，挑卡時只給這顆星在本盤所在宮的那一行，查名詞才給整張表），知識卡 `zaiyao.*`、`fuxing.*`（祿存、天馬）另加名額；健康提醒不看雜曜））、`life_branch`、`body_branch`、`laiyin_branch`（來因宮地支：宮干＝生年天干，子丑不取）、`five_class`、`soul_star`、`body_star`、`lunar`、`hour_branch`、`age`
  - `luck{start_age, forward, age_now, daxian[12]{index,palace,branch,stem,gz,ages[2],years[2],changsheng,sihua[4],sihua_landing{化:宮},current, liunian[10]{year,age,gz,taisui_palace,branch,sihua[4],sihua_landing{},flow_stars{流祿…流馬:地支},suiqian{支:神},jiangqian{支:神},current}}}|null`（性別未填為 null）
  - `enrich{patterns[{name,palace,broken,stars[]}],source}|null`（x-iztro 格局，可選）
  - 格局三層條件（2026-12-19，本站判斷，`fortune/ziwei/geju.py`）：`ziwei.geju.<格局名>`（同名多處加 `.<宮名>`），group「格局」、label「格局（三層條件）」；value「<格局>（<宮>）：成格條件符合——<條件>」，note 逐條寫加分條件「有／沒有」、破格條件「出現／沒有」，只列條件、不判吉凶與上下格。共 31 個。第一組 17 個：紫府同宮、陽梁昌祿、火貪、鈴貪、殺破狼、七殺朝斗、機月同梁、文星朝命、祿馬交馳、祿合鴛鴦、明祿暗祿、坐貴向貴、左右同宮、府相朝垣／府相之會、三奇加會、夾命五種（昌曲、魁鉞、左右、羊陀、劫空）；第二組 14 個：君臣慶會、輔弼拱主、石中隱玉、明珠出海、巨日同宮、機巨居卯（巨機同臨）、武貪同行、日照雷門（日出扶桑）、月生滄海、日月照璧、日月夾命、雙祿朝垣、羊刃入廟、財祿夾馬；四化只用生年、亮度只論日月；紫府同宮、火貪、鈴貪限命宮，祿合鴛鴦限命宮或命遷對拱，空宮不借星（2026-12-20）。畫面在命盤中央列「格局」膠囊（虛線框＝有破格條件）。盤面核對（2026-12-20）另抓兩種句子：說了盤上沒有的格局（「盤上沒有「○○」格局」，舊名如巨機同臨會對照本站名稱；否定、解釋、比較與講大限流年的句子不算），以及拿格局論吉凶上下格（上格、貴格、好命、破格所以沒用…；「不分上下格」這類否定不算）。
  - 星曜特性（2026-12-24，`fortune/ziwei/star_traits.py`）：問題模式多一條 `ziwei.question.星曜特性`（group「問題主因」），value 列出主因與月份裡出現的「星＋化」及其順／卡的樣子，note 列流年主看宮位裡的星；主因、月份輕重、紫占應期的理由後面附「；星曜：…」；宮干飛化的理由後面標出飛出的星（例如「（武曲化忌）」）。完整解讀、主題解讀、指定時段解讀的紫微盤另加 `ziwei.star_traits`（group「星曜特性」），列出盤上所有「星＋化」的樣子。
  - 火羊為大財（2026-12-23，使用者流派・課堂，`fortune/ziwei/shaji.py`）：`ziwei.shaji.<大限|YYYY流年>.火羊大財.<財帛宮|命宮|子女宮|田宅宮>`，group「火羊大財」；運限該宮火星、擎羊、祿（祿存或化祿）同宮或湊齊於三方四正，且範圍內無陀羅、鈴星、化忌才列；note 列出各星所在宮。君臣慶會條件改為三方四正集全左右、魁鉞、府相。
  - 格局事實（x-iztro 擴充包，可選，label「格局（x-iztro）」，只列本站還沒判斷的格局）：`ziwei.geju.<格局名>`（group「格局」；value 如「祿馬交馳（子女宮）」、x-iztro 標記加煞條件的加「，另有煞曜條件」；note 列組合星，並註明只是星曜組合、未判成格與吉凶）。只有 x-iztro 裝得起來、且紫微的閏月／四化／天馬開關是預設值時才有；知識卡 `zwgeju.*`
- 梅花易數：`numbers{year_branch,month,day,hour,upper_sum,lower_sum}`（都從 1 起算）、`lunar{year,year_gz,year_branch,month,day,is_leap,hour_branch,solar_date,text,true_solar,correction_min}`、`hour_note`、`upper`、`lower`、`moving`（1–6，由下往上）、`yong_pos`（上卦｜下卦）、`ben|hu|bian{num,name,upper,lower,lines[6]}`（`lines` 由下而上，1 陽 0 陰）、`ti`、`yong`、`bian_yong`（變卦裡由用卦變出來的卦）、`relations{ben,hu[2],bian,liunian}`（每個 `{kind(bihe|shengti|tike|tisheng|keti),label,verdict,score(+1|−1),why,text}`）、`liunian{year,gz,branch,element}`、`trigrams{卦名:{number,symbol,image,wuxing,nature,lines,id}}`
- 小六壬：`palaces[6]{name,id,element,direction,luck(吉|凶),god,omen,meaning,advice}`（六宮表，依數的順序：大安、留連、速喜、赤口、小吉、空亡）、`lunar{year,year_gz,month,day,is_leap,text,note,date}`、`hour{branch,index,time,source,correction_min}|null`、`steps[]{key(month|day|hour),label(月上|日上|時上),unit,count,from,palace,luck,index}`、`result`、`luck`、`pattern`（三宮皆吉｜三宮皆凶｜吉凶互見）、`candidates[12]{branch,palace,luck}|null`（時辰不明時）
- 大六壬：`moment`、`day_gz`、`hour_gz`、`day_stem`、`day_branch`、`day_elem`、`yang_day`、`yuejiang{branch,name,basis(zhongqi|jie),sun_lon,term,term_at,next_term,next_at}`、`occupy`、`occupy_time`、`shift`（月將－占時）、`plate[12]{ground,sky,general,good}`（依地盤子→亥）、`courses[4]{no,name,lower,lower_branch,lower_elem,upper,upper_elem,relation,general,good}`、`kind`、`family`、`men`（九宗門）、`men_no`、`notes[]`、`steps[]`（起課每一步）、`chuan[3]{id,pos,role,branch,elem,general,good_general,liuqin,relation,why}`、`guiren{branch,ground,day,forward,table}`、`generals{天盤支:天將}`

事實 id 命名：

| 前綴 | 例子 |
|---|---|
| `bazi.pillar.{year,month,day,hour}` | 四柱 |
| `bazi.god.{pillar}_stem` / `_branch` | 十神（天干／藏干） |
| `bazi.day_master` `bazi.strength` `bazi.favourable` | 日主、旺衰、喜用 |
| `bazi.gods.present` `bazi.gods.absent` `bazi.relations` | 十神總覽、盤內合沖刑害破會 |
| `bazi.lunar` `bazi.terms` `bazi.qiyun` `bazi.taiyuan` `bazi.minggong` | 農曆、節氣、起運、胎元、命宮 |
| `bazi.nayin.{pillar}` `bazi.kongwang.{pillar}` `bazi.changsheng.{pillar}` | 納音、空亡、十二長生 |
| `bazi.shensha` `bazi.chenggu` | 神煞、稱骨 |
| `bazi.dayun.{n}` `bazi.dayun.current` | 大運 |
| `bazi.liunian.{YYYY}` `bazi.liunian.current` | 流年 |
| `ziwei.lunar` `ziwei.life_palace` `ziwei.body_palace` `ziwei.five_class` `ziwei.soul_star` `ziwei.body_star` `ziwei.gejiao`（隔角：命宮在子午卯酉時才有，個人盤限定） | 基本 |
| `ziwei.palace.{命宮…父母宮}` | 十二宮主星 |
| `ziwei.hua.{化祿,化權,化科,化忌}` | 生年四化 |
| `ziwei.daxian.current` `ziwei.liunian.{YYYY}` | 大限、流年 |
| `ziwei.feihua.{宮名}` `ziwei.feiru.{宮名}` `ziwei.overlay.{年}.feiji` | 飛星（`fortune/ziwei/feixing.py`）：`feihua` 是該宮宮干飛出的祿權科忌落點（忌另寫沖哪一宮），`note` 有忌轉忌（追 3 站，遇自化忌或飛回走過的宮提前停）與祿隨忌走；`feiru` 是哪些宮飛祿、飛忌進來（來因）；`overlay.{年}.feiji` 是流年十二宮沿用本命宮干的飛忌落點（流年＝大限＝本命），流年四化事實 note 另寫流年忌有沒有疊、沖大限忌與生年忌。只說明前因後果，不計入吉凶分數；查核會擋「X宮飛忌入Y宮」寫錯落點。 |
| `ziwei.sanfang.{宮名}` | 三方四正：`value` 是「本宮X＋對宮Y＋三合A、B；暗合C」，`note` 列出五宮星曜；宮位 note 另有「五行：星五行入宮支五行（關係）」的描述（只描述、不計分）。方向規則見 `fortune/ziwei/judge.py` |
| `ziwei.bright.{太陽,太陰}` `ziwei.geju.{日月並明,日月反背}` | 廟旺利陷：本流派只論太陽、太陰（本站亮度表，`fortune/ziwei/brightness.py`），其他星不論；命宮三方四正見日月皆廟旺＝日月並明、皆陷＝日月反背。畫面 `palaces[].brightness` 也只有日月 |
| `ziwei.pattern.{類}.{宮}` `ziwei.jiaji.{年}.{宮}` | 格局掃描（位置條件，`fortune/ziwei/patterns.py`，條件整理自舊工具星序 v14）：七類——夾宮（輔弼、昌曲、魁鉞、羊陀、火鈴、空劫、日月夾，羊陀夾忌）、日月同宮／日麗中天／月朗天門、煞星制化候選（同宮）、馬頭帶箭／雄宿朝元、空亡破庫候選（空曜：地空、地劫、天空、旬空、截空）。府相、三奇 2026-12-19 移到上面的格局三層條件。group「格局（位置）」，只說位置條件符合，不判成格與吉凶。`pattern` 是本命（大限組、流年組都給）；`jiaji` 是今年生年、大限、流年化忌星分在某宮兩鄰（只給流年組）。畫面在命盤中央列膠囊 |
| `meihua.lunar` `meihua.sum.upper` `meihua.sum.lower` | 起卦用的農曆年月日時；上卦數（年＋月＋日）、下卦數（再加時辰），note 寫算式 |
| `meihua.upper` `meihua.lower` `meihua.moving` | 上卦、下卦、動爻（note 寫除法與餘數，餘 0 的處理也寫出來） |
| `meihua.ben` `meihua.hu` `meihua.bian` | 本卦、互卦、變卦（note 寫取哪幾爻、哪一爻變） |
| `meihua.ti` `meihua.yong` `meihua.tiyong` | 體卦、用卦、本卦體用生剋 |
| `meihua.tiyong.hu` `meihua.tiyong.bian` `meihua.liunian` | 互卦對體（過程）、變卦對體（結局）、今年流年地支對體（課程延伸） |
| `xiaoliuren.moment` `xiaoliuren.hour` `xiaoliuren.lunar` | 小六壬起課：起課時刻、時辰（真太陽時或手錶時間）、農曆月日（閏月按本月數） |
| `xiaoliuren.step.{month,day,hour}` | 月上、日上、時上各落哪一宮（`note` 寫出怎麼數的） |
| `xiaoliuren.result` `xiaoliuren.path` `xiaoliuren.advice` `xiaoliuren.candidates` | 本課（時上落宮）、三宮走勢、宜忌；十二時辰候選（只在時辰不明時有） |
| `liuren.moment` `liuren.day` `liuren.yuejiang` `liuren.occupy` | 起課時刻、日干支、月將（中氣／節的時刻）、占時 |
| `liuren.plate` `liuren.ke.{1,2,3,4}` | 天地盤、四課（第一課干上、第三課支上） |
| `liuren.kind` `liuren.chuan.{chu,zhong,mo}` | 課體（九宗門第幾門、怎麼取的）、三傳（六親、天將、取法） |
| `liuren.guiren` `liuren.jiang.{guiren,tengshe,zhuque,liuhe,gouchen,qinglong,tiankong,baihu,taichang,xuanwu,taiyin,tianhou}` | 貴人（晝夜、順逆）、十二天將各乘哪一支 |

## 解讀 `Reading`

```json
{
  "system": "bazi", "subject": "...", "persona": "玄機",
  "sections": [
    {"key": "overview", "title": "總論", "direction": "平",
     "text": "……", "evidence": ["bazi.day_master", "bazi.strength"], "cards": ["shishen.zhengguan"]}
  ],
  "disclaimer": "……",
  "checks": {
    "passed": true,
    "chart_check":    {"ok": true,  "issues": []},
    "citation_check": {"ok": true,  "issues": []},
    "boundary_check": {"ok": false, "issues": [{"section": "wealth", "sentence": "……適合買股票", "rule": "投資"}]},
    "summary": "3/4 通過"
  },
  "cost_usd": 0.0, "backend": "mock"
}
```

六段固定：`overview 總論`、`personality 性格`、`career 事業`、`love 感情`、`wealth 財運`、`year 流年`。
梅花易數的六段標題不變，對應：總論＝本卦體用（兩票）＋互卦＋變卦、性格＝體卦、事業＝互卦對體、感情＝本卦體用、財運＝變卦對體、流年＝今年地支五行對體卦（課程延伸）；生體、比和、體剋 +1，體生、剋體 −1。
小六壬的 key 也相同，第二段標題是「三宮走勢」（占事不論性格，看月上→日上→時上）、第六段是「時機宜忌」（一課只管眼前這件事，不推流年）。
大六壬的 key 也相同，標題換成占事的讀法：`overview 總論`、`personality 課體`、`career 人我`、`love 發端`、`wealth 經過`、`year 結果`（規則見 `fortune/reading/sections.py` 的 `_liuren_directions`）。
`direction` 由程式先依規則判定（吉／平／凶），AI 只負責措辭；這是一致性的來源（6-5）。
**目前設定不判吉凶（使用者 2026-12-11）**：八字、紫微、指定時段、對話的 `direction` 一律是空字串，`direction_reason` 改成程式整理的中性重點（不含分數與門檻），AI 不下吉凶結論；問事（梅花、小六壬、大六壬）照舊判。計分規則保留，設定 `JUDGE_DIRECTIONS=true` 就恢復。
`evidence` 是事實 id、`cards` 是知識卡 id，畫面要能點開顯示原文。

## 端點

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/health` | `{status, maintenance, backend, provider, model, cards}`；`backend` ∈ mock / anthropic / openai / deepseek / gemini / openai_compatible |
| POST | `/api/cast` | `{system, birth}` → `ChartData`；`system` ∈ bazi / ziwei / meihua / xiaoliuren / liuren |
| POST | `/api/cast/all` | `{birth}` → `{bazi, ziwei, ziwei_candidates, …}`（紫微缺時辰時 `ziwei` 為 null） |
| POST | `/api/cast`、`/api/cast/all`（梅花易數） | `system: "meihua"` 排梅花；`cast/all` 另回 `meihua`、`meihua_error`（缺時辰時 `meihua` 為 null，`meihua_error` 寫原因） |
| POST | `/api/cast`・`/api/cast/all`（小六壬） | `system` 也可以是 `xiaoliuren`；`cast/all` 多回 `xiaoliuren`（一定有；沒時辰時時上列十二時辰候選） |
| POST | `/api/cast` 大六壬 | `{system: "liuren", birth}`：以 `birth` 的日期時間起課；`/api/cast/all` 另回 `liuren`、`liuren_error`（沒時辰時 `liuren` 為 null、`liuren_error` 寫原因） |
| POST | `/api/reading` | `{system, birth, focus?}` → `Reading`（含 `checks`） |
| POST | `/api/reading/stream` | 同上，SSE：`event: delta`（文字片段）、`event: done`（完整 `Reading` JSON）、`event: error` |
| POST | `/api/synastry` | `{a: birth, b: birth, relation?: love｜friend｜family｜work｜money｜team}` → `Synastry` |
| POST | `/api/chat` | `{session_id?, birth?, message, situation?, partner?}` → `{session_id, reply, action, evidence, cards, chart_summary, checks}` |
| POST | `/api/check` | `{reading, chart}` → `checks`（獨立查核，教學用） |
| POST | `/api/consistency` | `{system, birth, runs: 3}` → 同盤問三次的一致性報告 |
| GET | `/api/geo?place=台北&date=1975-07-01` | 出生地 → 經緯度、時區（台灣日光節約時間的年份回傳 `dst: true`、`tz_offset_hours: 9` 與說明；網頁預設不扣，退回 +8，勾選才用 +9）；查不到回 `{name:null,message}` |
| GET | `/api/cities` | 離線城市表（約 100 城，中／英／日別名） |
| GET | `/api/schools` | 流派清單、站台預設、所有開關與選項 |
| GET／POST | `/api/llm/backends`・`/api/llm/models` | 自帶金鑰：可用後端；驗證金鑰並列出模型 |
| GET | `/api/cards` `/api/cards/{id}` | 知識卡清單／單張；`/api/cards?full=1` 連關鍵字與全文一次給（知識卡分頁，2027-01-01） |
| GET | `/api/persona` | 人設公開欄位（名字、開場白） |
| GET | `/api/usage` | 今日用量與上限 |

### 多人合盤 `POST /api/synastry/group`、`POST /api/synastry/group/ai`（2027-01-01 使用者同意）

請求：`{people: [{label: "成員A"…"成員E", birth}]（3–5 人，只收代號、只收個人盤）, relation, school?, overrides?, llm?}`。人名留在瀏覽器，畫面把代號換回名字。

- `/api/synastry/group`：只排盤、不叫 AI、不扣次數。回傳 `members`（代號、有沒有紫微盤）、`flows`（每個人的生年祿權科忌飛進其他人本命哪一宮，附星曜特性）、`pairs`（每一對的八字 `items` 與紫微 `ziwei_items`，和兩人合盤相同）。不打分數、不排名、不判合不合。
- `/api/synastry/group/ai`：選用，一次 AI 呼叫，只送飛化表，寫「整體互動、照顧者與凝聚的人、要多磨合的幾對、相處建議」四段；扣一次次數。

### 合盤 `Synastry`

```json
{
  "a": ChartData, "b": ChartData,
  "items": [
    {"kind": "合", "title": "日主相生", "text": "小美日主辛金，小明日主壬水，金生水……",
     "evidence": [{"who": "a", "fact_id": "bazi.day_master"}, {"who": "b", "fact_id": "bazi.day_master"}]}
  ],
  "score": {"harmony": 3, "tension": 1, "net": 2},
  "summary": "……", "reading": "……（AI 合盤解讀，離線模式為事實摘要）"
}
```
`kind` ∈ `合 / 沖 / 生 / 剋 / 同`。每一項都能追回兩張盤的哪一格。

### 對話 `/api/chat`

合盤對話（2026-12-11）：開新對話時另帶 `partner`（第二個人的出生資料）。對方的盤事實 id 前加 `B.`、標籤加「對方・」，和命主分開；另附程式算好的合盤比對（甲方＝命主、乙方＝對方）。對方只有本命與今年，重算工具只算命主；不給對方的健康事實。盤面核對：一句話跟兩張盤都對不上才列出。`chart_summary.partner` 是對方的一行摘要。合盤（`/api/synastry`）不再打分數：`score` 一律空，`reading` 分「兩人的互動、容易契合的地方、需要磨合的地方、相處建議」四段。紫微合盤（2026-12-13，使用者流派・北派飛化）：`ziwei_items` 列出雙方生年祿權科忌飛入對方本命哪一宮，以及在對方目前大限、今年流年是哪一宮（kind＝祿／權／科／忌）；`relation` 選情人伴侶、朋友、家人、工作朋友、借錢投資、夥伴下屬，AI 依關係類型解讀，仍只說契合與磨合、不下判斷。

- 第一次呼叫帶 `birth`，後端排盤並建立 session（命盤只算一次，7-1）；之後只帶 `session_id` 與 `message`。
- `action` ∈ `answer`（直接回答）、`recast`（重算某年流年）、`lookup`（查知識卡）、`refuse`（越界婉拒）。
- 離線模式用關鍵字判斷動作；接 Anthropic 時由模型以 tool use 自己決定。
- `health`：問題和健康、流年、整體運勢有關時，附上紫微健康提醒（形狀同解讀的 `health`）。
- `checks`：每則回覆由程式跑「盤面核對」（對話裡的每張盤）與「越界檢查」，規則與解讀相同，不多問 AI。形狀 `{passed, summary, chart_check: {ok, issues: [{system, system_zh, rule, sentence}]}, boundary_check: {ok, issues}, dropped}`；`dropped` 是 AI 引用了但不存在、已略過的 id。婉拒（refuse）與離線的名詞解釋（lookup）沒有 `checks`。

### 指定時段（`period`，國曆某月或某天）

`/api/reading`、`/api/reading/stream`、`/api/chat` 可帶 `situation`（現況背景，選填，命主自己寫的目前狀況，最多取 400 字）：只附在給 AI 的使用者訊息尾端（系統提示不變），規則是先照盤面推論、再拿現況對照，現況不可當依據、不可倒推盤面；解讀回傳 `situation`（實際用到的文字），沒帶就是空字串。對話只附在那一句，不存進對話紀錄。畫面預設不勾，每人的文字只存在瀏覽器（`bof.situation`）。驗證日誌（大事紀）不送 AI。

`/api/reading`、`/api/reading/stream` 可帶 `period`：`"2027-03"`（整個國曆三月）或 `"2027-03-15"`（那一天），只支援 `bazi`、`ziwei`（其他回 `422 period_unsupported`，看不懂或早於出生回 `400 bad_period`，都在扣次數之前擋）。

- 盤面（`fortune/period.py`）：以時段第一天為「當時」排盤，保留本命、當時的大運／大限、該年流年（紫微含疊宮），流月只留和這段國曆日期重疊的（一個國曆月通常跨兩個流月；跨年就兩年的流年、流月都帶），再加一條 `{system}.period.target`（指定時段）。指定日期再加流日：
  - `bazi.liuri.{YYYY-MM-DD}`：那一天的日柱、十神、對喜用、與本命／大運／流年／流月的合沖；
  - `ziwei.liuri.{YYYY-MM-DD}`：文墨天機的取法——流月命宮為農曆初一，順行一日一宮；流日四化依萬年曆的日干；閏月依紫微的閏月設定歸屬流月。
- 段落：個人盤「整體、事業財務、人際感情、（紫微）健康提醒、宜忌建議」，公司盤「整體、營運財務、合作人際、宜忌建議」。只有八字的「整體」有方向（流月看綜合判定：五行喜忌＋和本命、大運、流年的沖合刑害打分，+1 以上較順、−3 以下要留意（2027-01-02 放寬，原本 +2／−2）；流日同一套、另加沖流月 −1；全部較順＝吉、全部要留意＝凶、其他＝平），其他段與紫微 `direction` 為空字串（不判吉凶）。`Reading` 另帶 `period`、`period_text`。
- 對話多一個工具 `recast_date({date})`：問到某月、某天時，程式重算那段時間的流年、流月、流日（AI 依「今天是國曆…」換算「下週三」這類說法）。
- 指定期間（國曆起訖）：`period` 寫 `"2027-03-10~2027-03-24"`（也接受「到」「至」「～」），最長 366 天，否則 `400 bad_period`；起訖同一天等於指定日期。31 天以內逐日列流日（`{system}.liuri.{日}`，紫微屬流日組），超過逐月列流月（紫微屬流月組；超過兩個流月時三層疊宮只留四化落點）。個人盤多一段「出行安全」（`safety`：車關、意外、出行，只依事實提醒、不預言），公司盤不加。八字「整體」的方向理由列出較順與要留意的日子或月份（月份、日子都用綜合判定）。對話的 `recast_date` 也接受期間。
- 時機挑選（紫微，擇日精簡版，2026-12-16）：指定期間或指定月份時多一組「時機挑選」事實——`ziwei.shiji.month.{文書|開工|營運}` 逐月看流月天干四化飛入流年的父母宮（文書、申請、貸款、撥款）、田宅宮與官祿宮（開工、動土）、官祿宮與財帛宮（營運），列出有利、好壞並存、要避開的國曆日期；指定某月或 31 天以內的期間再加 `ziwei.shiji.day.*` 逐日列出。指定流年（`year:YYYY`）且問題問到時間點（哪個月、何時、撥款、開工……）時，紫微自動改看國曆整年各月並在 `warnings` 說明；對話的 `recast_year` 也會自動補查整年。解讀結果另有 `timing` 欄（紫微時段與主題解讀）：程式直接列出時機挑選清單 `[{id, label, value, note}]`，網頁在解讀上方顯示，不靠 AI 寫。
- 指定大限（只限紫微）：`period` 寫 `"daxian:2027"`＝2027 年所在的大限；八字帶這個回 `422 period_unsupported`。
- 指定年份（流年）：`period` 寫 `"year:2027"`（也接受「流年 2027」）＝2027 這一個流年，八字從立春到下一個立春前一天、紫微從農曆正月初一到除夕。八字十二個流月全帶（「整體」方向理由列出較順與要留意的月份）；紫微用流年組（本命、大限、流年），不疊流月。

### 主題解讀（`topic`，2026-12-13）

`/api/reading`、`/api/reading/stream` 可帶 `topic`：`career`（事業）、`wealth`（財運）、`love`（感情）、`people`（人際）、`health`（健康，只限紫微）、`study`（學業，不限年齡）。整篇只寫這一個主題，一次 AI 呼叫（`fortune/reading/topic_reading.py`）。

- 可以和 `period` 一起用（整體、`year:`、月、日、期間、`daxian:`）；盤面照一般解讀或指定時段的排法。
- 段落：`base` 天生底子、`decade` 這十年的大環境（指定大限時是「這個大限的大環境」）、`timing`（今年／這一年／這個月／這一天／這段期間的變化，指定大限時是「十年裡的關鍵年份」）、`advice` 具體建議。紫微問流月、流日（沒有本命層）時沒有 `base`，`decade` 改叫「這段時間的大背景」。
- 不判吉凶（`direction` 都是空字串）；程式先挑出這個主題的必寫重點（`keypoints.topic_points`）；查核照一般解讀。`topic=health` 附 `health` 提醒。
- `brief: true`（只看時段變化）：只寫 `timing`（800–1200 字）與 `advice`，不寫天生底子與大環境；盤面、給 AI 的事實不變，「原因從哪裡來」的重點（飛忌入、宮干飛忌、比劫分財、日支合沖）移到 `timing`。`period_text` 結尾加「・只看變化」。
- `Reading` 另帶 `topic`；`system_zh` 是「紫微斗數・感情專題」，`period_text` 是「感情・2027 年流年（…）」。
- 公司盤（`kind=company`）只有三題：`career` 營運管理、`wealth` 財務、`people` 合作與團隊（宮位、十神照公司的意思）；第一段叫「公司的底子」，最後一段叫「經營建議」。
- 其他系統、問事、公司盤選個人主題、八字配 `health`，回 `422 topic_unsupported`（扣次數之前擋）。

### 問題模式（`question_mode`，2026-12-17，先只做紫微）

`/api/reading`、`/api/reading/stream` 帶 `question_mode: true` 且有 `focus`（想問的問題）、`system=ziwei`、沒有 `topic` 時，整篇只回答這一個問題（`fortune/reading/question_reading.py`）。

- 程式先判斷問的是哪件事（`classify`）：個人有文書證件、開業開工、工作、感情、錢財、房子、讀書考試、健康、出外、人際、父母、子女；公司有銀行撥款、廠房、合作夥伴、員工、市場、財務、營運。每件事對應一個主看宮位與一起看的宮位；可帶 `matter`（例如 `docs`、`bank`）手動指定，類別要和 `kind` 相符。
- 看不出是哪件事：改用完整解讀，`warnings` 開頭加一句請使用者在「問題類型」選一個（使用者選 A）。
- 時間：問題裡寫了月份（「明年3月」「2027年5月」）就看那個月的流月與逐日；寫了年份看那年；都沒寫就看今年流年，月份看接下來 12 個月（使用者決定）。也可以照舊帶 `period`。
- 給 AI 的事實只留這件事的宮位與三方四正（約 50–70 條，完整解讀約一百多條），知識卡最多 12 張；並附「問題」用途的時機挑選（逐月、指定月份時逐日，看四化飛入主看宮位）。
- 解讀固定四段：`結論`、`可能發生的事`、`起因`（只寫程式判斷的主因）、`最該注意的一件事`。
- 主因與強弱由程式算（`fortune/ziwei/cause.py`，2026-12-17 使用者定版）：主看宮位在本命、大限、流年三層的同名宮，化忌直接進來 3 分、化忌沖 2、別宮飛忌進來 2、自化忌 2、六煞每顆 1、雙羊陀 2、忌煞同宮加 1、壓力類雜曜 0.5；推力另算（化祿 3、化權化科 2、飛祿 2、助力類雜曜 0.5），不和壓力抵銷；乘層權重流年 3、大限 2、本命 1（取來源層與所在層較晚的一層）。分數最高的是主因，第二名達八成才列，最多兩條；本命四化落本命宮標「天生傾向」，不當主因。強弱：壓力 32 分以上強、19 分以上中，推力 30 分以上強、16.5 分以上中，其餘弱（1000 張合成盤約四分之一強、三分之一弱）。雜曜：天刑、陰煞、蜚廉、破碎、天哭、天虛、孤辰、寡宿、天空、旬空、截空、天傷、天使、天月算壓力；天官、天福、天廚、解神、年解、天德、月德、天巫、恩光、天貴、三台、八座、台輔、封誥、龍池、鳳閣、天才、天壽算助力；華蓋、咸池、天姚不計分。
- 事件對照（`fortune/ziwei/events.py`，2026-12-17 第一批使用者審定：化忌入、化忌沖十二宮共 24 列、86 句，個人與公司同表）：主因是化忌入主看宮位（含別宮飛忌入、自化忌）或化忌沖主看宮位時，主因那條事實附「可能的樣子」（依事項挑那一句，同一句只寫一次）；另一條 `ziwei.question.月份事件` 給要避開月份的兩種情境（化忌入、化忌沖）。「可能發生的事」只能從這些情境挑，可依星改寫，不可換事件類型。化祿入十二宮（第二批，12 列 43 句）已審定：推力是化祿入或飛祿入主看宮位時附「可能的樣子」，月份事件另給有利月份的化祿那句；化權入、化科入十二宮（第三批，24 列 86 句）已審定：推力是化權、化科入主看宮位時附「可能的樣子」，月份事件另給有利月份的化權、化科那句。事件表共 60 列 215 句，全部使用者審定。
- 給 AI 的盤面多一條 `ziwei.question.主因`（主因、推力、各自強弱與分數，備註列其他因素）；起因段沒引用它時 `warnings` 加提醒。`Reading.question` 另帶 `cause`、`push`（各為 `{text, source}` 清單）、`level`、`score`、`year`。
- `Reading.question`：`{matter, name, main, related, when, cause, push, level, score, year}`；`period_text` 是「銀行與文書（父母宮）・2027 年 3 月」這類；`timing` 照時機挑選；問健康時附 `health`。
- 八字、主題解讀、對話不受影響；`question_mode` 沒帶或為 `false` 時完全照舊。

### 紫占（`system: "zizhan"`，2026-12-17 使用者同意的計畫）

問事分頁的第四種方法。`birth` 用 `kind: "question"`、問事當下的日期時間，另帶上方出生資料的 `gender`（沒有性別回 `422 zizhan_needs_gender`，沒有時間回 `422 zizhan_needs_time`，都在扣用量之前擋）；`/api/cast` 也接受 `zizhan`。

- 起盤法 A：把問事當下的時間當成出生時間排一張紫微盤（占盤），照流派設定；只看占盤一層，不疊大限、流年、流月，不給健康與時機挑選，也不給身宮、命主、身主、五行局、來因宮；四化標「占盤化X」（`fortune/ziwei/zizhan.py`）。`ChartData.system` 是 `zizhan`，事實 id 沿用 `ziwei.*`，查核與知識卡照紫微。
- 事項：照問題模式的事項表（`matter` 可手動指定；`owner: "person"|"company"` 決定自動判斷用哪一組），看不出來就看命宮（整體），`warnings` 加一句提醒。
- 判定：主看宮位的壓力、推力沿用問題模式計分（`cause.score(..., divination=True)`：占盤的四化就是這件事，不標天生傾向，權重都是 1）。紫占強弱分界另訂：壓力 5.5 以上強、2.5 以上中，推力 5 以上強、2 以上中（1000 個合成問事時間 × 十二宮，約四分之一強、三分之一弱；使用者同意直接用校正結果）。吉凶照使用者審定的表：壓力弱或無＋推力中或強＝吉；壓力中或強＋推力弱或無＝凶；兩邊都中或強＝吉凶參半；兩邊都弱或無＝平。
- 給 AI 的盤面多兩條：`zizhan.主因`（阻力、助力、強弱、可能的樣子）與 `zizhan.吉凶`（程式判定）。AI 照判定寫，不可改。
- 解讀五段：`這件事的現況`（第一段的 `direction` 就是吉凶）、`助力與阻力`、`可能的發展`（只能從事件表挑）、`應期`、`建議`。`Reading.system` 是 `zizhan`，`Reading.question` 是 `{matter, name, main, related, when: "問事當下", cause, push, level, score, judge, yingqi}`。
- 應期（`fortune/ziwei/yingqi.py`，2026-12-17 使用者選 A、分界直接用校正結果）：從問事當下往後逐月（範圍 31 天以內逐日）看那個月（日）的天干四化打到占盤主看宮位的輕重（宮名照占盤自己的宮位）。壓力：化忌入 3、化忌沖 2、疊占盤化忌再加 2、流月（流日）羊陀在主看宮位每顆 1、流月命宮走到主看宮位 1；推力：化祿入 3、化權化科入 2、流月命宮走到 1；兩邊不抵銷。強弱 4 分以上強、3 分以上中（逐月逐日相同；1000 個合成問事時間校正）。範圍：問題寫了「下個月」「這個月」「某年某月」「某年」「年底前／今年」照寫，沒寫看 12 個月。應期照吉凶挑：吉看最有利、凶看最該注意、吉凶參半兩邊都列（同一段只列一次，side 為「兩者都有」）、平列分數較高的一邊（都弱就寫沒有特別集中）；第一名一定列、第二名達八成才列。給 AI 的盤面多 `zizhan.應期` 與 `zizhan.逐月`（或逐日清單），應期段沒引用時 `warnings` 提醒。`Reading.timing` 是這兩條（畫面紅框顯示）；`question.yingqi` 是 `{unit: 月|日, window: {start, end, text}, months: [{text, start, end, side, level, score}], chance}`，`chance`＝應期碰到的國曆月份數 ÷ 範圍內的國曆月份數（逐日為 null）。
- 問事紀錄存在瀏覽器，不進日誌回測。紫占紀錄可填「實際發生月份」，問事紀錄上方列「紫占應期對照」：算中幾件（實際月份碰到應期任何一段）、隨便猜平均會中幾成；逐日的不列入；累積 20 件以上才考慮修規則，不自動改。「後來結果」邊打字邊自動存（停 0.8 秒）。
- 查核（2026-12-17）：時機挑選、紫占應期裡的流月流日四化算盤上有的四化；「流月、流日」後面的羊陀不當成本命星核對。

### 月份輕重與時機看哪一宮（`fortune/ziwei/shiji.py`，2026-12-17 使用者同意）

- 每個流月對主看宮位（流年宮名）計分，壓力與推力分開、不抵銷：壓力＝流月化忌入 3、化忌沖 2、流月化忌和流年或大限化忌在同一條線（疊忌）再加 2、流月擎羊或陀羅在主看宮位每顆 1、流月命宮走到主看宮位 1；推力＝流月化祿入 3、化權或化科入 2、流月命宮走到主看宮位 1。
- 逐月清單旁另列 `ziwei.shiji.focus.{用途}`「最該注意與最有利的月份」：分數最高的月份（第二名達八成才列，同分的其他月份註明個數），各標強弱（壓力 5 分以上強、3 分以上中；推力 4 分以上強、3 分以上中；其餘弱），有事項時附事件對照的「可能的樣子」。
- 看哪一宮（使用者選 A，全部套用）：問題模式看事項主看宮位；主題解讀依主題（事業、學業官祿宮，財運財帛宮，感情夫妻宮，人際交友宮，健康疾厄宮；公司盤營運官祿宮、財務財帛宮、合作夫妻宮）；完整解讀與對話用問題模式的判斷看出問哪件事；看不出來照舊文書、開工、營運三種。`period_chart(..., purposes=...)`。

### 紫微三層疊宮（`fortune/ziwei/layers.py`）

紫微每次看盤只疊三層，依問題的時間範圍四組選一，給 AI 的盤面只放那三層（其他層的宮位與四化不給，AI 也就不能引用）；八字不受影響，健康提醒照舊。

| 問到 | 三層 | 用在 |
|---|---|---|
| 大限（十年） | 本命、大限、小限 | `period="daxian:YYYY"`、對話工具 `recast_daxian({year})` |
| 流年 | 本命、大限、流年 | 一般解讀、對話的初始盤面、`recast_year`、`period="year:YYYY"`（紫微不再帶流月） |
| 流月 | 大限、流年、流月 | `period="YYYY-MM"`、`recast_date` |
| 流日 | 流年、流月、流日 | `period="YYYY-MM-DD"`、`recast_date` |

- 事實：`ziwei.layer.{key}.{宮}`（最細那層的十二宮疊另外兩層，宮內星曜帶三層四化與流祿羊陀）、`ziwei.layer.{key}.sihua.{層}`（各層四化飛入的三層宮位）；key 為 `daxian.{起歲}`、`YYYY.MM`、`YYYY-MM-DD`。流年組沿用 `ziwei.overlay.*`。
- 小限（通行起法）：生年地支三合定起點（寅午戌→辰、申子辰→戌、巳酉丑→未、亥卯未→丑），虛歲一歲一宮，男順女逆；`ziwei.xiaoxian.{年}` 列出該大限十年每年的小限；小限不起四化。性別未填不列小限。
- 驗證日誌的依據多存三層的四化落點（`ziwei.layer.*.sihua.*`）。

### 紫微 `payload.luck` 的小限與大限祿羊陀（2026-12-18 使用者同意）

- 每個流年多 `xiaoxian: {branch, stem, palace, age, sihua, flow}`：那一年的小限命宮（生年三合定起點、虛歲一年一宮、男順女逆）、宮干、小限四化（依小限命宮宮干）、小限祿存擎羊陀羅；和給 AI 的大限組（`layers.daxian_layers` 的 `ziwei.xiaoxian.{年}`）同一套，`tests/test_luck_date.py` 逐年比對。
- 每個大限多 `flow`：大限祿存、擎羊、陀羅（依大限宮干）。
- 網頁：「大限 → 流年」面板可切「流年｜小限」，小限模式點流年卡疊本命＋大限＋小限（大限組，含大限與小限祿羊陀）；流年卡多一行「小限在X宮」。點任一宮標三方四正（本宮、對宮、三合）並列宮干飛化。

### 今日卡片 `POST /api/today`、`POST /api/today/ai`（2027-01-01 使用者同意）

請求：`{birth, date: "YYYY-MM-DD", day_word?: "今天"|"明天"|…, school?, overrides?, llm?}`。

- `/api/today`：只排盤、不叫 AI、不扣次數。回傳 `bazi`（流日干支、`grade` 較順／平／要留意與 `why`、用神與 `color` 穿搭顏色）、`ziwei`（`focus` 流日命宮落在本命哪宮與生活領域；`good` 流日化祿權科、`bad` 流日化忌，宮名用流日那一層、附星曜特性 `trait`）、`ziwei_error`（沒時辰）與 `lines`（畫面與 AI 共用的白話重點）。不做「幾點做什麼」（流時暫緩）。
- `/api/today/ai`：選用，一次 AI 呼叫，只把 `lines` 改寫成一段 150–250 字白話，不可加新判斷；扣一次次數，自帶金鑰照常記花費。

### 擇日 `POST /api/zeri/pick`（2027-01-02 使用者同意的畫面規劃）

程式算、不叫 AI、不扣次數、不進日誌計分（`fortune/calendar/zeri.py`，等第表 `fortune/calendar/donggong.py`）。
- body：`{act, main, others?, start, months}`。`act`＝嫁娶／入宅／動土／起造／開張／出行／安葬（董公原文有的 7 種）或簽約（原文沒有，只看黃道與沖）；`main` 主要當事人要是人（公司回 400，請選負責人）；`others` 也要避開沖到的人，最多 4 位、可以是公司，回應裡以順序 `who`（0 起）對應，不送姓名；`months` 1–3。
- 回 `{act, act_label, start, end, total, counts, recommend[], caution[], avoid[], main_zodiac, notes[]}`；每天 `{date, weekday, lunar, day_gz, officer, huangdao, tianshen, donggong, basis, flag, note, personal, xiong[], clash_main[], clash_others[], tier, reasons[], best_hours[]}`；`xiong`＝這天是哪幾種大凶日 `[{kind, text}]`。
- 分層（不湊總分）：avoid＝董公不宜、沖到主要當事人，或大凶日（2027-01-02 使用者要求先排除：歲破＝日支沖太歲（立春換年）、月破＝日支沖月建（以節換月，等於建除破日）、四絕＝四立前一天、四離＝二分二至前一天、楊公忌 13 天（農曆，閏月同月份）、正四廢＝春庚申辛酉／夏壬子癸亥／秋甲寅乙卯／冬丙午丁巳；`fortune/calendar/xiongri.py`，人人一樣、事項不分）；recommend＝董公大吉／上吉／吉／次吉（簽約：黃道日）、沒沖到任何人、主要當事人不是「要留意」；其他是 caution。同層依董公等第 → 個人順不順 → 黃道先 → 日期。沖＝日支六沖某人的年支（生肖；公司是成立年支）或日柱地支。推薦日附 `best_hours`：主要當事人八字較順的時辰（最多 3 個，避開沖到他的時辰）。
- 董公等第表：網路三份公開轉載比對後的 144 條 → 12 月 × 60 日 × 7 事項；以節換月、交節當天整天算新月（和黃曆建除一致）；等第 大吉＞上吉＞吉＞次吉＞平＝未提＞不宜。判讀規則與 18 條待確認格子照使用者同意的暫定，列在檔內 `POLICY`、`FLAGS`。只收等第與事項，不收原文後果描述。
- 前端：萬年曆分頁上方「月曆｜挑日子」切換。挑日子：選事項、主要當事人（名單裡的人，公司不列）、最多 4 位避沖（可含公司）、起日與 1–3 個月；結果是色塊版（2027-01-02 使用者要求）：三個數字色塊（點了跳到該段）、色塊月曆（綠推薦、藍要留意、紅不建議，整格上色、右上實心小標＝董公等第／留意／大凶日名稱（歲破、月破、四絕、四離、楊公、四廢）或不宜、沖、下面農曆日，點一天看卡片）、推薦卡片（大圓章＝董公等第、黃道與好時段小膠囊、依據摺疊）、要留意一行一條、不建議摺疊，沖到誰用名單名字在前端對上；按「看這天完整黃曆」跳回月曆那天。月曆點開某天多一段「董公擇日」；是大凶日時上方有紅條（`/api/calendar/day` 多回 `xiong`）。
- `calendar/day` 另回 `donggong`：`{basis, officer, note, flag, items:[{act, label, grade}]}`（通用，人人一樣）。

### 流時：`POST /api/today/hours`、`POST /api/calendar/hours`（2027-01-02 使用者同意）

- `today/hours`：body 同 `/api/today`。回 13 段（早子、丑…亥、晚子）`{name, range, gz, grade, score, why, good, bad}` 與 `best`（最多 3 個較順）。時段是台灣時鐘時間；晚子換日照流派（八字 `bazi.late_zi`、紫微 `ziwei.late_zi`；時干兩派都依隔日日干）。順不順＝時辰干支套流月流日同一套加減分（`month_grade.grade`，me＝流時）；`good`／`bad`＝紫微流時化祿、化忌（流時命宮＝流日命宮起子時順行，時干四化，宮名用流時那一層，附星曜特性）。只疊流月、流日、流時三層；不進日誌與計分。沒時辰只有八字。
- `calendar/hours`：`{date}` → 13 段通用黃曆（干支、值神與黃道黑道、沖煞、宜忌），lunar-python 轉繁體。
- 前端：今日卡片 2027-01-02 改成色塊版（使用者同意）：大圓章（順／平／留意）＋一句話、宜忌兩色塊（化祿、化忌）、其他順的事、三個小方塊（穿搭顏色、用神五行、現在時辰吉中避）、12 格時辰圈（吉＝較順、中＝平、避＝要留意；子時格顯示早子、點開連晚子），術語與 13 段詳細收進「看依據」。萬年曆「這天對某人」仍用列表（現在＋推薦在上、全部可展開）；萬年曆點開某天有「十二時辰宜忌」，選了人另有這天的時辰建議。

### 萬年曆 `POST /api/calendar/month`、`POST /api/calendar/day`、`GET /api/calendar/terms`（2027-01-01 使用者同意）

只顯示、不給 AI、不扣次數（`fortune/calendar/month.py`）。
- `month`：`{year, month, birth?}` → `{first_weekday, days:[{date, weekday, lunar_label, day_gz, month_gz, term, term_time, festival, huangdao, tianshen, grade?}]}`。日干支、農曆、節氣用本站算法；黃道黑道用 lunar-python。節日只列農曆傳統節日與元旦（不用 lunar-python 的大陸國曆節日）。給 `birth` 才有 `grade`（八字流日綜合判定，和今日卡片同一套；出生前為 null）。
- `day`：`{date}` → 干支、農曆、生肖（照立春）、節氣、節日與通用黃曆（值神、沖煞、建除、星宿、宜忌、吉神凶煞、方位、胎神、彭祖）。
- `terms?year=`：24 節氣交節時刻（台灣 +8），`jie` 標出八字換月的「節」，立春另註換年。
- 點開某天（2027-01-02 色塊版）：黃道／黑道大圓章、宜忌兩色塊、沖煞／建除／星宿小方塊、董公 7 事項色格、通用十二時辰圈（黃道金、黑道灰，點格看宜忌，完整表格摺疊）、其餘黃曆摺進「看更多」；選了人，「這天對某人」用今日卡片同一套色塊（前端 `todayBlocks`）。
- 複製給 AI 的文字（紫微）：命盤上有疊層時，另附「目前畫面上疊的層」（每層命宮、四化落宮、流曜，都對回本命宮位）；只看本命時沒有這段。2027-01-02 起只帶按到的三層：開頭寫「這次只看：…」；本命資料全附，運限事實照 fact id 篩（沒疊＝本命＋目前大限＋今年流年，不附明後年、12 個流月、小限；疊目前大限＋今年流年／小限時附那一年的細項；流日組（沒有大限這層）附那一年流年的細項、不附大限事實；選別年（大限＋別年流年或小限、疊流月或疊流日落在別年或別的大限）時，前端在背景呼叫 `POST /api/ziwei/year` 取那一年的完整細項）。
- `POST /api/ziwei/year`（2027-01-02）：`{birth, year, daxian_branch?, date?, school?, overrides?}`（date＝疊流月、流日選的那天，先用這天當「當時」） → `{year, as_of, daxian:{branch, palace, gz}, facts:[{id, group, label, value, note}]}`。把排盤當下設成農曆 year 年裡、還在 daxian_branch 這個大限的某一天（7/1、3/1、10/1、12/31…依序試），排一次紫微，只回大限事實與那一年的流年、小限、疊宮、煞忌、引動、忌夾、健康（不含流月清單、不含本命）；「目前大限」改寫成「year 年當時大限」。沒時辰 422；年份早於出生或那年不在這個大限 400（bad_year）。只排盤、不叫 AI。
- 前端「萬年曆」分頁：月曆格子（黃＝黃道、黑＝黑道；選了人整格變色：綠＝吉、灰＝平、紅＝留意，格內小標寫字）、點日期看詳情與「這天對某人」（`/api/today` 的 lines）、節氣年表。十二時辰宜忌與流時最後再做。

### 複製給 AI 的文字、出生那天的黃曆（2027-01-01 使用者同意）

- 排盤分頁「複製給 AI 的文字」：前端把目前這張盤（八字或紫微）的全部程式事實依分組整理成文字，前面加本流派重點規則，不含姓名與出生日期時間；使用者自己貼到外部 AI，本站不送出。
- `lunar-python` 改為必裝（MIT）：八字 `payload.almanac`（出生那天的黃曆：星宿、建除、彭祖、宜忌、吉神凶煞、方位）從此有資料；只顯示，不進事實、不給 AI。

### 紫微概況 `POST /api/ziwei/overview`（2027-01-01 使用者審定）

body：`{birth, year, school?, overrides?}`。程式照盤寫「先看這張盤說什麼」，不叫 AI、不扣次數（`fortune/reading/overview.py`）。回 `personality[]`（命宮主星個性表；空宮照本流派借對宮；命宮四煞加「注意力」一句；命宮生年化忌加一句；公司盤不寫）、`focus`（流年命宮落本命哪宮→生活領域）、`smooth[]`（流年化祿＋星曜特性）、`watch[]`（流年化忌、流年擎羊、流年陀羅）、`basis`（術語只在這一行）。只疊流年＋本命。沒有時辰回 422。
前端：紫微盤上方顯示（今年／明年切換），下面 4 個捷徑按鈕跳到解讀分頁的預設問題（只填入）；紫微盤下方「這張盤對應的知識卡」照盤列主星、生年四化、吉煞星、雜曜、格局、宮位（點了就地展開現有知識卡），最後是名詞說明。

- 2027-01-02 使用者審定：今年的事以「落在本命哪一宮」為主句（`LU_IN` 化祿、`JI_IN` 化忌、`FOCUS_IN` 流年命宮，各 12 宮），星曜特性另放 `trait` 小字，每項附 `basis`（例：2027流年太陰化祿入本命交友宮）、`star`、`hua`。公司版 `LU_IN_CO`、`JI_IN_CO`、`FOCUS_IN_CO` 同日審定（不附星曜特性）；流年擎羊、陀羅也依落宮各一句（`YANG_IN`、`TUO_IN`，公司版 `YANG_IN_CO`、`TUO_IN_CO`，同日審定）。前端改成色塊列（綠順、紅留意），依據摺疊。

### 曆法小工具 `POST /api/calendar/lunar`、`POST /api/calendar/pillars`（2027-01-01 使用者同意）

只換算、不排盤、不扣次數（程式在 `fortune/calendar/convert.py`）。

- `lunar`：給 `{"solar":"YYYY-MM-DD"}` 換成農曆（`year/month/day/leap/year_gz/text/leap_month`）；給 `{"year","month","day","leap"}` 換成國曆（同一格式，多 `solar`）；只給 `year` 回那年的閏月（0＝沒有）。範圍農曆 1900–2099；不存在的日子（沒有的閏月、只有 29 天的月份寫三十）回 400 `bad_date`。
- `pillars`：四柱反查。給 `year/month/day`（干支兩字）與選填的 `hour`、`start/end`（1900–2100），回 `matches: [{date, lunar, hour, time_range}]` 與 `notes`。年柱以立春換年、月柱以節換月（台灣 +8）；時段是時鐘時間，不換算真太陽時、不扣日光節約；子時只列早子。月干、時干和年干、日干配不起來回 400 `bad_pillars`。
- 前端：國曆日期下方顯示農曆、可改用農曆輸入；年／月／日／時辰微調（只改欄位不排盤；「現在時間」2027-01-02 拿掉，此刻起盤用問事分頁）；「四柱反查生日」；排盤後的「時間校準」卡（輸入時間 → 日光節約 → 真太陽時 → 八字與紫微採用的時辰，離交界 15 分鐘內提醒）；名單的「複製備份文字」「貼上匯入」「清空全部」（都只在瀏覽器）。

### 排盤疊流月、流日 `POST /api/luck/date`（2026-12-18 使用者同意）

請求 `{birth, date: "YYYY-MM-DD", school?, overrides?}`，只排盤、不叫 AI、不扣次數。回 `{date, lunar, bazi: {year, month_gz, day_gz}, ziwei, ziwei_error}`：
- `bazi.year` 是那一天的八字年（以立春為界）、`month_gz` 照節氣月柱、`day_gz` 萬年曆日柱；網頁用 `render.js` 的 `luckPillar` 換算十神與藏干（和後端 `HIDDEN_STEMS`、`ten_god` 同表，`tests/test_luck_overlay_js.py` 比對）。
- `ziwei`（沒有時辰為 null，`ziwei_error` 說明）＝`fortune/ziwei/layers.py` 的 `date_overlay`：`daxian`、`liunian`、`liuyue`、`liuri` 各為 `{name, life_branch, stem, sihua: ["天同化祿", …], note, flow}`（流年 flow 是流祿羊陀鸞喜；流月、流日 flow 是那一層的祿存擎羊陀羅），`groups` 照三層口徑：`liuyue`＝大限、流年、流月，`liuri`＝流年、流月、流日。算法和給 AI 的流日組（`day_layers`）共用 `_day_parts`，流月天干依流派 `liuyue_stem`。
- 問事（`kind: "question"`）回 400；日期格式錯、早於出生或超過 2100 年回 `400 bad_date`。
- 網頁：排盤分頁八字四柱旁並排大運、流年、流月、流日四柱（日期預設今天，換日期大運流年跟著對到那一天）；紫微有日期欄與「疊流月」「疊流日」，和八字共用日期。點大限／流年卡照舊疊本命＋大限＋流年。離線示範沒有這個功能。

### 驗證日誌 `POST /api/journal/basis`

請求 `{birth, year, school?, overrides?}`，回 `{year, as_of, items: [{system, system_zh, id, label, value, note}], notes}`：以該年 7 月 1 日（出生或成立日在下半年就用那一天）為「當時」排八字與紫微，挑出那一年的流年（`bazi.liunian.{YYYY}`、`ziwei.liunian.{YYYY}`）、當時的大運與大限（標籤改成「{YYYY} 年當時…」）、紫微流年四化飛入（`ziwei.overlay.{YYYY}.sihua`）與那一年的健康提醒。只排盤、不呼叫 AI；沒有時辰時只有八字，`notes` 會說明。可再帶 `date`（`"2020-10"` 或 `"2020-10-15"`，年份要和 `year` 一樣）：加上那個月碰到的流月，填到日再加流日。年份早於出生年或不在 1900–2100 回 `400 bad_year`。

日誌本身（大事紀、問事追蹤、回填結果）存在使用者瀏覽器的 `localStorage`（`bof.journal`），伺服器不保存；「匯出備份」的檔案第 2 版起帶 `journal`。對話回覆另帶 `evidence_facts: [{id, label, value, note}]`（引用依據的內容，給「加入追蹤」存快照）。日誌分頁另有「統計（所有個案）」：前端從快照歸納引動類型（流年命宮、流年四化入本命某宮、大限與大限四化、健康提醒、八字流年與大運十神），數大事紀次數與追蹤回填的準／部分準／不準／沒發生，可依個人／公司、類別、系統篩選並匯出 CSV；只統計、不改規則。

**程式判斷回測（2026-12-17，只看紫微）**：`/api/journal/basis` 可再帶 `matter`（問題模式的事項 key），回應多 `judge`；`POST /api/journal/judge`（同樣的請求）只回 `{judge}`，給舊記錄補算。`judge`＝`{system, matter, name, main, lunar_year, year: {level, score, cause, push}, month}`：`year` 是那件事那一年的主因與壓力、推力強弱（第 2 項計分）；有 `date` 時 `month` 是事件那個月（同干相鄰段合併後約十二段）的壓力分、推力分、全年排名、`is_bad_top`／`is_good_top`（列為最該注意或最有利，同分沒列出的也算）、`chance_bad`／`chance_good`（被列為重點的日數 ÷ 全年日數＝隨機猜中的比例）。事項和個人／公司不符、沒有時辰時 `judge` 為 `null`。事項是感情（love）或子女（kids）時，`judge` 另有 `xiaoxian`（2026-12-23，只記錄、不計分）：`{hit[]（小限四化打到本命或小限的夫妻／子女宮）, shaji（小限組該宮三方四正煞忌數）, life, palace}`；比對時辰不算這欄。日誌記錄多三欄：`matter`、`nature`（大事紀必填：好事、壓力事件、兩者都有）、`judge`；類別「文書法律」（舊名自動轉換）；類別會自動帶出預設事項（「家庭」要自己選；2026-12-21 加類別「休閒興趣」，個人盤預設帶「子女」——興趣課、才藝、寵物、玩樂，照使用者流派看子女宮；同日加「外出旅行」，個人盤預設帶「出外」，看遷移宮）。統計頁多「程式判斷回測」：壓力事件對那一年壓力強弱、好事對推力強弱，月份命中率對照隨機，問事追蹤依壓力強弱看準確率；同一種比對累積 20 件以上才考慮修改規則，不自動改。「日誌」分頁標籤顯示所有個案待回填的追蹤數；大事紀可勾「存了繼續記下一筆」。每筆日誌卡片有「編輯」（2026-12-20）：大事紀可改發生年月日、內容、類別、事項、性質，追蹤可改問的事、推論、類別、事項；發生時間改了會重新帶入新時間的依據並重算 `judge`，事項改了重算 `judge`；連不上時文字照存、之後可在卡片補算。統計頁有「依目前命盤重算全部日誌」（2026-12-23）：依名單裡每個人目前的出生資料（出生地重查經度、時區，日光節約照存檔勾選、沒記就不扣）重排，大事紀重新帶入依據並重算 `judge`，問事追蹤只重算 `judge`（依據是當時回答引用的，保留）；標題、類別、性質、回填結果不動。新增時若填年月與選事項的請求先後回來，只採用最後發出的那個，存檔前判斷還沒算好會先算完。

**用大事紀比對出生時辰（2026-12-18，只看紫微）**：`POST /api/journal/rectify`，body `{birth, events[1–100]{year, when(YYYY-MM 或 YYYY-MM-DD，可空), matter, nature(好事|壓力事件|兩者都有)}, school?, overrides?}`（不送標題與姓名）。12 個時辰（子時照目前填的時間取早子或晚子）各排紫微盤，每件大事紀用回測同一套 `judge` 計分：那一年對應那一邊（壓力事件看壓力、好事看推力、兩者都有兩邊平均）強 2 分、中 1 分；有月份時那個月被列為重點再加 1 分。回應 `{current, candidates[12]{shichen, label, clock, life_branch, score, max, rate, year_hit, year_n, month_hit, month_n, month_chance, rank, current, events[]}, used, skipped, dropped, mean}`，`candidates` 依分數由高到低（同分同名次）；一次最多算 60 件。只排盤、不呼叫 AI、不扣次數、不保存，也不改出生時間；問事資料回 400。網頁在「日誌」分頁每個個案上方有一張「用大事紀比對出生時辰」卡：未滿 20 件也給比，但標示只供參考；每個時辰可按「試排」看那張紫微盤（不存、不改上方資料）。

### SSE 範例

```
event: delta
data: {"text": "你的日主是辛金"}

event: done
data: {"system": "bazi", "sections": [...], "checks": {...}}
```

### 紫微健康提醒 `health`

解讀（`/api/reading`、串流的 `done`）與對話回覆會帶 `health: [{id, level, label, value, note, cards}]`，由程式依「健康提醒引動判定規則 V1.1」（`fortune/ziwei/health.py`）判定，不靠 AI：

- 化忌決定是否成立：大限或流年化忌實際飛入本命、大限、流年的命宮、疾厄宮、父母宮，且（落宮同時是兩層以上的指定宮位並有煞曜同宮或對宮，或落在疾厄宮且同宮有煞曜，或同宮有煞曜且大限、流年兩個化忌都飛進來，或化忌飛進本命命宮、本命疾厄宮）→ `正式提醒`；流年命宮或疾厄宮同宮 3 顆以上煞曜（含大限、流年羊陀）沒有化忌也列 `正式提醒`（煞曜集中），任一指定宮位同宮 4 顆以上煞曜列 `重點關注`；長輩的提醒不細分受傷類型；沒達到的降為 `觀察`（V1.1，2026-12-15；原本約八成的盤每年都有正式提醒）。坐守的生年化忌、自化忌只記錄，不算飛宮引動。
- 煞曜決定關注程度（引動成立後才判斷）：強加重＝煞曜（含大限、流年羊陀）同宮、大限流年疊宮且有煞曜同宮、多項不利結構集中；中度參考＝對宮煞曜會照、不利主星（七殺）同宮；輔助參考＝三合煞曜會照、相關健康組合。只有強加重＝`重點關注`；沒有強加重時是 `正式提醒`，有中度或輔助參考就標成「正式提醒＋中度參考」「正式提醒＋輔助參考」（`level_text`）。
- 七殺是不利主星，不等同四煞空劫。只有煞曜或不利主星、沒有化忌引動＝`觀察`。本命命疾父三宮另列 `天生體質`；疾厄宮有文昌或文曲另寫肺、呼吸道、皮膚（再加煞寫神經方面），命宮或福德宮昌曲在丑未同宮又遇日月寫情緒與思慮（福德宮只在這時列，2026-12-29 課堂第四課）。空宮被當年大限或流年的擎羊、陀羅占住時，寫「這段時間不借對宮」。
- 同一顆化忌被大限與流年同時引動只建一個事件，分列來源；同宮多顆煞曜是同一事件的多項證據。
- 資料不足（性別未填；化忌星不在盤上）有一則 `待確認`；尚未起大限不算缺漏。
- 每則正式提醒的 `note` 依序有八項：提醒層級、引動原因、化忌來源、飛入宮位、煞曜加重證據、三方四正關係、大限與流年重疊、判定依據與資料完整性，再加一行「綜合傾向（程式判定）」（年份／身體系統，依序是化忌的星、天生弱點（本命疾厄宮）、同宮煞星、宮內主星／類型依同宮煞曜優先／程度依等級；人形盤部位不是判定核心，不放進綜合傾向），後面接星曜五行、臟腑、人形盤（老師版本，只當依據；和星曜衝突以星曜為準，全身性疾病不套部位）與組合。「觀察」事實的 note 也以綜合傾向開頭。大限或流年命宮走到本命疾厄宮、宮內有煞星、化忌或四化時，該年疾厄宮列「加強觀察」（id `ziwei.health.watch.{年}.疾厄宮`；若已有提醒或觀察，就在原事實加註「加強觀察」，不降級）。

紫微的完整解讀，或問題和健康／流年有關時才附；八字解讀、公司盤沒有。今年與明年各用同一套規則判定一次（明年用明年的流年四化、流年羊陀與明年歲數所在的大限），天生體質只列一次。事實 id 是 `ziwei.health.alert.{YYYY}.{宮}`／`watch.{YYYY}.{宮}`／`natal.{宮}`／`pending`（group「健康」）；`reminders` 每項另帶 `year`（天生體質、待確認為 null），正式清單先今年、後明年。不得把命理結構轉成疾病診斷、發病時間或必然災厄。
