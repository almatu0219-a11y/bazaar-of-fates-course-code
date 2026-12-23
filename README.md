# 打造你的 AI 命理師 — 課程範例專案

輸入生辰，程式排出八字與紫微命盤；AI 寫出**每段都標明依據**的解讀；程式再把解讀**逐句查核**；還能做雙人合盤、多輪追問、針對一件事問事（梅花、小六壬、大六壬、紫占），放上網路給朋友用，也能接成 Telegram 機器人。

> 立場：不賣「準」，賣「查得到」。排盤交給程式、解讀交給 AI、你負責寫規格、做驗收。

這是線上課程「打造你的 AI 命理師」的範例專案，課程逐章帶你讀懂、改寫、部署它；沒上課也能直接跑起來用。

## 長什麼樣

| 八字四柱（十神、藏干、旺衰 v2、大運、流年、黃曆） | 紫微十二宮（四化、自化、廟旺、十二長生、來因宮、大限→流年、格局三層條件） |
|---|---|
| ![八字](docs/img/bazi.png) | ![紫微](docs/img/ziwei.png) |

| 六段解讀，每段附依據與查核結果 | 雙人合盤，每一項都能追回盤上哪一格 |
|---|---|
| ![解讀](docs/img/reading.png) | ![合盤](docs/img/synastry.png) |

| 對話：查卡、重算流年、越界婉拒 | 缺時辰：十二時辰候選，不硬猜 |
|---|---|
| ![對話](docs/img/chat.png) | ![缺時辰](docs/img/no-birth-time.png) |

八字「詳細盤面」（農曆、節氣、起運交運、胎元命宮、納音、空亡、十二長生、神煞、刑沖合會、大運×流年、流月、稱骨）：[docs/img/bazi-detail.png](docs/img/bazi-detail.png)。八字卡片右上角可以切成台灣傳統的「時日月年」排列，大運、流年、流月跟著由右往左，選擇會記在瀏覽器（主頁、合盤、一頁式報告共用）：[docs/img/bazi-hdmy.png](docs/img/bazi-hdmy.png)。排盤時大運、流年可以直接疊上盤面（2026-12-18）：八字四柱旁並排大運柱、流年柱（含十神與藏干），點大運或年份就換；紫微點下方的大限或流年卡，就把那一層疊到十二宮上（每宮標「大X」「年X」、星旁標大限／流年四化、流曜放進所在宮），最多本命＋大限＋流年三層，按「只看本命」回到本命。流月、流日也行：選一天，八字四柱旁再並排流月柱、流日柱，紫微按「疊流月」（大限＋流年＋流月）或「疊流日」（流年＋流月＋流日），照每次只疊三層。八字流年也標出犯太歲（出生年的生肖對當年地支：值、沖、刑、害、破，民俗說法，只當提醒），標在流年柱、流年按鈕和「大運×流年」表上，有一張說明卡，AI 解讀只會順帶一句、不寫成凶兆；公司盤不標。出生時間不確定時，「日誌」分頁可以用這個人的大事紀比對 12 個時辰（紫微，回測同一套程式判斷），列出哪個時辰最對得上、可以試排，但不會自動改時辰：[docs/img/journal-rectify.png](docs/img/journal-rectify.png)。紫微盤中央的「格局」列出程式判好的 31 個格局（2026-12-19），每個逐條寫成格、加分、破格條件有沒有出現，有破格條件的用虛線框；只列條件，不判吉凶、不分上下格，AI 解讀若寫了盤上沒有的格局或拿格局論好壞，盤面核對會列出來（說明與示範圖見 [docs/guide-ziwei.md](docs/guide-ziwei.md)）。點任一宮會標出它的三方四正（本宮、對宮、三合）並列出宮干飛化（疊流年＋點命宮：[docs/img/ziwei-overlay.png](docs/img/ziwei-overlay.png)）；「大限 → 流年」面板可切到「小限」，點流年卡就疊本命＋大限＋那一年的小限（大限組）。紫微盤上紫框「來因」是來因宮（宮干＝生年天干，欽天四化／北派的說法，子丑不取），事實表與知識卡也都有，AI 解讀提到它時查得到依據。星旁紫色實線框的「自忌」「自權」是自化（本宮宮干化本宮的星），紫色虛線框的「入祿」是對宮宮干化入，生年四化則是實心色塊；紫色框都是飛星派才用的標示，盤面下方有分派別的「標示說明」。同盤問三次的一致性表：[docs/img/consistency.png](docs/img/consistency.png)。流派面板與「派」角標（手錶時間派下晚子時不換日）：[docs/img/school.png](docs/img/school.png)。自帶金鑰選模型：[docs/img/byok.png](docs/img/byok.png)。一頁式報告（列印成 PDF）：[docs/img/report.png](docs/img/report.png)。今日用量與各模型成本：[docs/img/usage.png](docs/img/usage.png)。手機淺色模式：[docs/img/mobile-light.png](docs/img/mobile-light.png)。以上皆為離線模式（`LLM_BACKEND=mock`）的真實畫面。

## 三分鐘跑起來（第 3 章）

先取得學員版：

```bash
git clone https://github.com/ChiShengChen/bazaar-of-fates-course-code.git
cd bazaar-of-fates-course-code
```

用 VS Code 開啟有 `pyproject.toml` 的專案資料夾。課程示範用 Python 3.12，安裝工具看課程 3-0。

Windows（PowerShell）逐行執行。看到 `True`，才繼續建立環境：

```powershell
Test-Path .\pyproject.toml
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$env:LLM_BACKEND = 'mock'
.\.venv\Scripts\python.exe -m fortune
```

macOS 或 Linux 在專案資料夾執行：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
[ -f .env ] || cp .env.example .env
LLM_BACKEND=mock .venv/bin/python -m fortune
```

看到終端機顯示啟動網址後，用瀏覽器開 `http://localhost:8000`，用範例資料排出八字與紫微。可另開 `http://localhost:8000/api/health` 確認 `status` 是 `ok`、`backend` 是 `mock`。想停止時，回到啟動網站的終端機按 Ctrl+C。

### 接上你手上有的 AI（任一家都行）

先在虛擬環境安裝 `.[llm]`。PowerShell 可另開新的終端機，讓 `.env` 裡的模型設定生效。`.env` 填兩行：

| `LLM_BACKEND` | `LLM_API_KEY` 去哪拿 | 預設模型（`LLM_MODEL` 可改） |
|---|---|---|
| **`deepseek`（課程預設）** | platform.deepseek.com | `deepseek-flash`（V4.1 Flash）— 一份解讀不到 $0.01、查核通過率與 Opus 相同；為什麼選它與資料政策考量見 [docs/model-choice.md](docs/model-choice.md) |
| `anthropic` | console.anthropic.com | `claude-opus-5-5` |
| `openai` | platform.openai.com | `gpt-4o-mini` |
| `gemini` | aistudio.google.com | `gemini-3.6-flash`（2.5 Flash 已淘汰，新帳號呼叫會回 404） |
| `openai_compatible` | 不用（本機）或該服務的金鑰 | 自填，另設 `LLM_BASE_URL`（Ollama `http://localhost:11434/v1`） |

**使用者也可以自帶金鑰**：網頁「AI 設定」面板選供應商、填自己的金鑰、載入並選模型；金鑰只存在使用者瀏覽器，每次請求轉給該供應商，伺服器不保存，費用不算站台預算（第 8-2、9-1 章）。

解讀、串流、對話的 tool use（重算流年／查知識卡）四家都支援；Claude 走官方 SDK 並開 prompt cache，其餘走 OpenAI 相容端點。任何一家失敗都自動退回離線模式，不會讓網站掛掉。頁首會顯示實際服務的模型與版本（`/api/health` 的 `model_info`）。

其他設定：`SCHOOL`（流派：`default`／`clock-time`／`zhongqi-tianfu`，或自己寫一個 yaml）、`LLM_THINKING`（思考深度 default／off／low／high，思考型模型的推理 token 會算錢）、`PERSONA`（`master`＝玄機、`yuelao`＝專看感情的月老，換風格只改一個名字）。同一張盤比多個模型：`python -m fortune.tools.compare_models bazi 1990-06-15 14:30 女 --models deepseek-flash@default deepseek-flash@off`，結果見 [docs/validation-models.md](docs/validation-models.md)。

終端機也能用：

```bash
python -m fortune cast 1990-06-15 14:30 女            # 排盤
python -m fortune reading bazi 1990-06-15 14:30 女    # 六段解讀＋查核
python -m fortune meihua 1990-06-15 14:30 女          # 梅花易數：年月日時起卦、本互變卦、體用生剋
python -m fortune xiaoliuren 1990-06-15 14:30 女       # 小六壬：月上、日上、時上，每一步都是一條事實（12-2）
python -m fortune liuren 1990-06-15 14:30 女           # 大六壬：月將、天地盤、四課、九宗門、三傳、天將
python -m fortune.tools.liuren_fullspace               # 大六壬 8640 課全空間檢查（裝了 kinliuren 再逐課比對）
python -m fortune.tools.chart_check                    # 標準命例逐格驗收（4-2）
python -m fortune.tools.reading_check --demo ziwei 1990-06-15 14:30 女   # 解讀查核（第 6 章）
python -m fortune.tools.consistency bazi 1990-06-15 14:30 女            # 同盤問三次（6-5）
pytest                                                 # 全部測試（tests/e2e 需 playwright、tests/test_oracles 需 oracles，沒裝會自動跳過）
pip install -e ".[oracles]" && python -m fortune.tools.oracle_check --n 200   # 用 lunar-python／x-iztro 互證本引擎（4-2 進階）
```

> 2026-12-18：梅花易數、小六壬、大六壬是占事用的，網頁只在「問事」分頁用問事當下的時間起卦；排盤、解讀分頁與一頁式報告只有八字、紫微（引擎與指令列照舊可用）。
>
> 2026-12：姓名學、西洋占星、八字＋紫微合參已停用並刪除（程式留在 Git 歷史裡）；姓名只留在使用者的瀏覽器，不會送到伺服器。

## 梅花易數（年月日時起卦）

問事分頁的「梅花易數」：用起卦時間（問事當下）的農曆年月日時起卦，畫出本卦、互卦、變卦，標出體卦與用卦，算體用五行生剋。每一步都是有 id 的事實（`meihua.*`），note 寫算式與取餘數，可以拿紙筆逐步驗算：

- 起卦：上卦數＝年支數（子 1…亥 12）＋農曆月＋農曆日，除以 8 取餘數（餘 0 當 8）對先天數（乾 1 兌 2 離 3 震 4 巽 5 坎 6 艮 7 坤 8）；下卦數再加時辰數；動爻＝下卦數除以 6 取餘數（餘 0 當 6）。年數照農曆年（不是八字的立春年柱），閏月照本月
- 互卦取二三四、三四五爻；變卦把動爻陰陽互換；動爻所在的卦是用卦、另一卦是體卦；生體、比和、體剋為吉，體生（洩）、剋體為凶
- 六段解讀：總論＝本卦體用（兩票）＋互卦＋變卦；性格＝體卦；事業＝互卦；感情＝本卦體用；財運＝變卦；流年＝今年地支五行對體卦（課程延伸）。規則在 [fortune/reading/sections.py](fortune/reading/sections.py)
- 沒有出生時辰不起卦（下卦與動爻都要加時辰數），跟紫微一樣先要時辰；流派開關：時辰用真太陽時或手錶時間、晚子時的農曆日換不換
- 知識卡：八卦 8 張（`bagua.*`）、體用生剋 5 張（`tiyong.*`）、卦法 3 張（`guafa.*`）；標準命例在 `standard_cases.yaml` 的 `meihua_*`

## 小六壬（12-2 加映）

問事分頁的「小六壬」：用問事當下的日期時間起課，大安起正月順數到農曆月（月上），從月上起初一數到農曆日（日上），從日上起子時數到時辰（時上），時上那一宮就是這一課。解讀一樣六段、標依據、跑查核；占事不論性格、不推流年，所以第二段改成「三宮走勢」、第六段改成「時機宜忌」。

- 每一步查得到：起課時刻、時辰、農曆月日、月上、日上、時上、本課、三宮走勢、宜忌各是一條 `xiaoliuren.*` 事實，`note` 寫出這一步怎麼數（例：「從日上「速喜」起子時順數到未時（第 8 位）：子速喜、丑赤口……未赤口」）
- 流派開關：晚子時（23 時後）的農曆日換不換（`xiaoliuren.late_zi`，預設不換，同主專案）；時辰用真太陽時或手錶時間，跟八字同一個開關。閏月按本月數；時辰不明不猜，改列十二時辰各落哪一宮
- 六宮表（五行、方位、六神、斷語、宜忌）在 [fortune/xiaoliuren/engine.py](fortune/xiaoliuren/engine.py) 頂端，知識卡 `liugong.*` 六張；標準命例在 [tests/cases/standard_cases.yaml](tests/cases/standard_cases.yaml) 尾段（閏月、晚子時兩派、真太陽時跨日、時辰不明）

## 大六壬（12-7）

六壬是占事的術：用一個時刻起課，月將加占時排天地盤，日干支起四課，依九宗門取三傳，再布十二天將。在問事分頁輸入問事當下的日期時間起課（天地盤、四課、三傳），解讀六段改成占事的讀法：總論、課體、人我、發端（初傳）、經過（中傳）、結果（末傳）。

- 查得到：月將、占時、天地盤、四課、課體（九宗門第幾門、為什麼）、三傳、貴人、十二天將都是 `liuren.*` 事實，`how` 寫規則；畫面可展開「怎麼起課的」看每一步
- 日干支、占時、節氣與中氣跟八字同一套（[fortune/calendar/](fortune/calendar/)、真太陽時、晚子時流派），月將預設以中氣換將
- 流派開關：月將以中氣或節換將、兩種貴人表；起課規則移植自主專案，在 [fortune/liuren/engine.py](fortune/liuren/engine.py)
- 全空間比對：`python -m fortune.tools.liuren_fullspace` 把 60 日 × 12 占時 × 12 月將 = 8640 課跑一遍；本引擎自洽檢查不用任何套件，`pip install -e ".[liuren-oracle]"` 後逐課對 kinliuren（`python -m pytest -m fullspace`，預設跳過）。結果與差異的解讀見 [docs/CREDITS.md](docs/CREDITS.md)
- 標準命例：九宗門九門各一例、夏至前後換月將、兩個流派開關，都在 standard_cases.yaml，`chart_check` 一起驗

## 問事分頁（梅花・小六壬・大六壬・紫占）

想問一件事，到「問事」分頁填想問的事和起卦時間（可按「用現在的時間」），勾要用的方法，每勾一個就是一份解讀（接 AI 時各算一次費用）。起卦不會改動上方的出生資料，中途可以按「停止」。

- 問事紀錄存在這個瀏覽器：每次問事連同程式判定一起存，日後可回填「後來結果」（邊打字邊自動存）
- 紫占紀錄另可填「實際發生月份」，紀錄上方的「紫占應期對照」會算出算中幾件，以及隨便猜平均會中幾成，用來比較是不是比亂猜準

## 紫占（12-17）

用問事當下的時間當成出生時間，排一張紫微「占盤」，由程式判斷這件事的吉凶與應期，AI 照程式的判定寫解讀。性別用上方出生資料（沒填會請你先填）。

- 只看占盤一層：不疊大限、流年、流月，不談個性（不給身宮、命主、五行局等），四化標「占盤化X」
- 事項：照問題類型決定看哪一宮（工作看官祿、感情看夫妻……），可手動選，看不出來就看命宮
- 吉凶：主看宮位的壓力與推力各自計分、不抵銷。壓力弱＋推力中強＝吉，壓力中強＋推力弱＝凶，兩邊都中強＝吉凶參半，兩邊都弱＝平。強弱分界用 1000 個合成問事時間校正，約四分之一強、三分之一弱
- 應期：從問事當下往後逐月（範圍一個月內就逐日），看每個月的四化打到主看宮位的輕重。吉看最有利的月份，凶看最該注意的月份，吉凶參半兩邊都列。範圍照問題寫的時間（「下個月」「明年」「年底前」），沒寫看 12 個月
- 解讀五段：這件事的現況、助力與阻力、可能的發展（只從審定過的事件表挑）、應期、建議。程式在 [fortune/ziwei/zizhan.py](fortune/ziwei/zizhan.py)、[fortune/ziwei/yingqi.py](fortune/ziwei/yingqi.py)，細節見 [docs/api.md](docs/api.md)

## 紫微問題模式（12-17）

解讀分頁選紫微並填了想問的問題，預設勾「只回答這個問題」：整篇只回答這件事，分四段（結論、可能發生的事、起因、最該注意的一件事）。

- 程式先判斷問的是哪件事、看哪一宮（也可在「問題類型」手動選）；看不出來就改成完整解讀
- 主因與強弱由程式算（本命、大限、流年三層的化忌、煞星、化祿權科等），AI 的「起因」只能寫程式算出的主因
- 時間：問題寫了月份就看那個月（逐日），寫了年份看那年，都沒寫看今年流年與接下來 12 個月
- 「可能發生的事」只能從使用者審定的事件表挑（60 列 215 句）

## 驗證日誌與回測

「日誌」分頁替每個個案記大事紀與問事追蹤，存在這個瀏覽器、伺服器不保存。記下時會連同當時的命盤依據一起存，日後回填有沒有發生。

- 統計頁從依據歸納引動類型，數準、部分準、不準、沒發生的次數，可篩選、匯出 CSV
- 程式判斷回測（只看紫微）：壓力事件對那年的壓力強弱、好事對推力強弱、事件月份有沒有被列為重點，並和隨機猜中的比例對照
- 同一種比對累積 20 件以上才考慮修改規則，程式不會自動改
- 每筆記錄可以「編輯」：改發生時間、內容、類別、事項、性質；時間或事項改了，依據與程式判斷會跟著重算
- 改了出生時間、日光節約設定或流派後，統計頁按「依目前命盤重算全部日誌」，大事紀的依據與所有程式判斷照新命盤重排
- 用大事紀比對出生時辰（只看紫微）：12 個時辰各排一張盤，用同一套程式判斷計分排名，可以試排；未滿 20 件只供參考，程式不會自動改時辰（說明見 [docs/guide-ziwei.md](docs/guide-ziwei.md)）

## 這個專案怎麼對應課程

| 章 | 做什麼 | 在哪裡 |
|---|---|---|
| 3 | 規格書、金鑰、第一次跑起來 | [docs/templates/spec_template.md](docs/templates/spec_template.md)、[.env.example](.env.example) |
| 4 | 排盤引擎：精確節氣、真太陽時、晚子時、閏月、十神、時辰不明、合盤、大運流年、用經歷校盤 | [fortune/calendar/](fortune/calendar/)、[fortune/bazi/](fortune/bazi/)、[fortune/ziwei/](fortune/ziwei/)、[fortune/chart.py](fortune/chart.py)、[tests/cases/standard_cases.yaml](tests/cases/standard_cases.yaml)、[docs/templates/calibration_sheet.md](docs/templates/calibration_sheet.md) |
| 5 | 知識卡、AI 只讀盤面事實、六段固定格式 | [fortune/knowledge/](fortune/knowledge/)、[fortune/reading/prompt.py](fortune/reading/prompt.py)、[fortune/reading/sections.py](fortune/reading/sections.py) |
| 6 | 每段標依據、盤面核對、引用核對、越界檢查、一致性、驗收清單 | [fortune/reading/checks.py](fortune/reading/checks.py)、[fortune/reading/consistency.py](fortune/reading/consistency.py)、[docs/templates/reading_review_checklist.md](docs/templates/reading_review_checklist.md) |
| 7 | 對話、人設與拒答、東方魔幻介面、合盤頁 | [fortune/chat/session.py](fortune/chat/session.py)、[persona/master.yaml](persona/master.yaml)、[web/](web/) |
| 8 | 部署、用量上限、緊急開關、個資、Telegram | [deploy/](deploy/)、[fortune/api/limits.py](fortune/api/limits.py)、[fortune/bot/telegram.py](fortune/bot/telegram.py)、[docs/templates/launch_checklist.md](docs/templates/launch_checklist.md) |
| 9 | 成本與定價 | [docs/templates/cost_sheet.csv](docs/templates/cost_sheet.csv) |

API 契約：[docs/api.md](docs/api.md)。

講義與示範腳本：[算命地圖](docs/divination-map.md)（2-1～2-4）・[八字逐格指南](docs/guide-bazi.md)・[紫微逐格指南](docs/guide-ziwei.md)（2-5）・[跑不起來怎麼辦](docs/troubleshooting.md)（3-4）。
引用與致謝：[docs/CREDITS.md](docs/CREDITS.md)。驗證紀錄：[對照坊間排盤網站](docs/validation-zydx.md)・[DeepSeek 實測](docs/validation-deepseek.md)・[模型對照](docs/validation-models.md)・[演算法審查](docs/audit-algorithms.md)。

## 設計原則（整堂課的工程骨幹）

1. **程式算得出來的，一律不問 AI。** 干支、十神、宮位、星曜、四化、大運流年都在引擎裡算好，變成一條條有 id 的「事實」（`ChartData.facts`）。AI 只拿到這份事實與查到的知識卡。
2. **結論方向由規則決定，AI 只負責措辭。** 六段（總論、性格、事業、感情、財運、流年）的吉／平／凶先由 `sections.py` 判定，所以同一張盤問三次，方向不會變。
3. **每段都要有依據。** 解讀的每一段附事實 id 與知識卡 id，畫面可以點開；`citation_check` 攔下不存在的引用。
4. **資料不足就說資料不足。** 沒時辰：八字退三柱、紫微列十二時辰候選請使用者對照，不硬猜。沒性別：不排大運大限。
5. **流派不是對錯，是可查的選擇。** 晚子時換不換日、真太陽時、閏月、庚壬四化、命宮以節或中氣……每個歧見是 `schools/*.yaml` 裡的一個開關；盤面會標出「換一派會得到什麼」，`compare_schools` 可以逐格比對兩派。詳見 [docs/schools.md](docs/schools.md)。

## AI 規則包（Claude Code Skill）

clone 下來打開 Claude Code 就會自動載入 `.claude/skills/`：

- `/spec` — 說一句「我想做一個專看感情的命理師」，一次問一題補成六欄規格書
- `/chart-check` — 跑標準命例逐格比對，白話說明哪幾格對不上、可能錯在哪
- `/reading-check` — 核對一份解讀的盤面、引用與越界句子，標出可疑段落交你決定

提示詞清單：[docs/templates/prompts.md](docs/templates/prompts.md)。

## 專案結構

```
fortune/
  calendar/     精確節氣（太陽黃經）、真太陽時
  bazi/         八字引擎、合盤
  ziwei/        紫微引擎（含閏月規則、時辰候選、三層疊宮、主因計分、時機挑選、紫占與應期、格局三層條件）
  meihua/       梅花易數引擎（年月日時起卦、六十四卦表、互卦變卦、體用生剋）
  xiaoliuren/   小六壬引擎（六宮表；月上 → 日上 → 時上，12-2 加映）
  liuren/       大六壬引擎（月將加時、四課、九宗門三傳、十二天將）
  chart.py      統一命盤格式：facts（有 id 的事實）＋ payload（畫面用）
  knowledge/    知識卡（cards/*.md）與挑卡邏輯
  reading/      人設、六段方向規則、prompt、LLM 閘道、報告、四種查核
  chat/         多輪對話（命盤只算一次；AI 自己決定重算流年／查卡／回答）
  api/          FastAPI 與用量上限／緊急開關
  bot/          Telegram 機器人
  tools/        chart_check、reading_check、consistency 三個指令
web/            純 HTML/JS 的東方魔幻介面（排盤・解讀・合盤・對話・日誌・問事）
persona/        命理師人設設定檔
tests/          標準命例與測試
docs/           API 契約、講義、驗證紀錄、八份模板
deploy/         Dockerfile、Render 設定
.claude/skills/ 三支 Skill
```

## 授權

程式、知識卡、人設、模板以 [MIT 授權](LICENSE) 釋出：可以拿去改、拿去開你自己的命理網站、收費，保留版權聲明即可。用到的開源套件與資料來源見 [docs/CREDITS.md](docs/CREDITS.md)。

## 免責

本專案提供「有依據、可查核」的命理解讀流程，供教學與娛樂參考；不保證準確，不替代醫療、法律、財務等專業意見。完整範本見 [docs/templates/disclaimer.md](docs/templates/disclaimer.md)。
