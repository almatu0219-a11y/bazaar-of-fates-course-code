/* 命運市集・前端。純原生 JS，無框架、無 build。
 * 結構：API 路徑 → 狀態 → DOM 小工具 → 呼叫層（含 mock）→ 表單 → 排盤流程 → 解讀 → 合盤 → 對話 → 初始化。
 * 純渲染函式（el、四柱、八字詳細盤面、紫微盤面、大限→流年、查核）在 render.js，report.html 也用。
 * 原則：畫面上所有命盤內容都從後端回傳的資料渲染，這裡不寫死任何命理內容。 */
'use strict';

// ------------------------------------------------------------------ API 路徑（集中管理）
const API = {
  health: '/api/health',
  cast: '/api/cast',
  castAll: '/api/cast/all',
  reading: '/api/reading',
  readingStream: '/api/reading/stream',
  synastry: '/api/synastry',
  chat: '/api/chat',
  cards: '/api/cards',
  card: (id) => `/api/cards/${encodeURIComponent(id)}`,
  cardsFull: '/api/cards?full=1',
  persona: '/api/persona',
  consistency: '/api/consistency',
  usage: '/api/usage',
  journalBasis: '/api/journal/basis',
  journalJudge: '/api/journal/judge',
  journalRectify: '/api/journal/rectify',
  luckDate: '/api/luck/date',
  synGroup: '/api/synastry/group',
  synGroupAi: '/api/synastry/group/ai',
  today: '/api/today',
  todayAi: '/api/today/ai',
  schools: '/api/schools',
  llmBackends: '/api/llm/backends',
  llmModels: '/api/llm/models',
  geo: '/api/geo',
  cities: '/api/cities',
};

// 流派開關的中文名（選項文字來自 /api/schools 的 schema；這裡只翻開關本身的名字，沒對到就顯示 key）
const SWITCH_LABELS = {
  bazi: { year_boundary: '年柱換年', month_stem_follows: '月干依據', late_zi: '晚子時', true_solar_time: '真太陽時', minggong_month: '命宮生月', yangren_yin_stems: '陰干羊刃', xusui_boundary: '虛歲', chenggu_year: '稱骨年', strength_method: '旺衰' },
  ziwei: { leap_month: '閏月', sihua_variant: '四化', hour_source: '時支', late_zi: '晚子時', tianma_basis: '天馬', daxian_age: '大限歲數', liuyue_stem: '流月天干', liuyue_method: '流月起法' },
  liuren: { yuejiang: '月將換將', guiren: '貴人表' },
};
SWITCH_LABELS.meihua = { hour_source: '時辰', late_zi: '晚子時' };
SWITCH_LABELS.xiaoliuren = { late_zi: '晚子時' };   // 小六壬（12-2 加映）
const SCHOOL_STORE_KEY = 'bof.school';
const LLM_STORE_KEY = 'bof.llm';
// 思考深度的中文（清單本身來自 /api/llm/backends 的 thinking）
const THINKING_LABELS = { default: '預設（依供應商）', off: '關（最便宜、最快）', low: '低', high: '高' };

// 出生地：文字欄＋ datalist（城市表來自 /api/cities）；輸入後打 /api/geo 自動補經度與時區（含台灣日光節約時間）
const MOCK = Boolean(window.MOCK_DATA);          // index.html?mock=1 時為 true
const HTML2CANVAS_URL = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';

// ------------------------------------------------------------------ 狀態
const state = {
  charts: { bazi: null, ziwei: null },   // 目前（第一個人）的命盤
  candidates: null,                      // 紫微缺時辰時的十二時辰候選
  chartSystem: 'bazi',                   // 排盤分頁目前顯示的系統
  readingSystem: 'bazi',
  reading: null,
  readingKey: null,          // 目前畫面上的解讀是哪一份出生資料的（換人重排時用來清掉舊解讀）
  readingAbort: null,        // 正在寫的解讀（「停止解讀」按鈕、重新排盤時用來中斷）
  synastryAbort: null,       // 正在跑的合盤（「停止合盤」按鈕）
  chatAbort: null,           // 正在等的對話回答（「停止」按鈕）
  askAbort: null,            // 正在起卦、解讀的問事（「停止」按鈕）
  castKey: null,             // 上一次排盤是哪一份出生資料（判斷是不是換了人）
  castSeq: 0,                // 第幾次排盤：解讀送出後又重新排盤，回來的舊解讀就不顯示（使用者 2026-12-13）
  consistency: null,                     // 同盤問三次的報告
  synastry: null,
  chat: { sessionId: null },
  persona: null,
  cardCache: new Map(),
  // 流派：meta 是 /api/schools 的回應；name 是選中的流派；overrides 只放使用者改過（與該流派預設不同）的開關；
  // known 是從排盤回傳 chart.school.settings 學到的各流派設定（/api/schools 不給每派的值）
  school: { meta: null, name: 'default', overrides: { bazi: {}, ziwei: {} }, known: {} },
  // AI 設定（自帶金鑰）：mode 'site' 用站台的 AI；'byok' 用使用者自己的金鑰（每次請求帶 llm:{…}，伺服器不保存）
  // backends／thinkingOpts 是 /api/llm/backends 的回應；models／served／label 是驗證（/api/llm/models）後學到的
  llm: { mode: 'site', backend: '', api_key: '', model: '', base_url: '', thinking: 'default', remember: true, backends: [], thinkingOpts: [], models: [], served: '', label: '', verified: false },
  health: null,                          // /api/health 的回應（狀態列用；自帶模式時改顯示自帶）
  healthError: null,
  pillarOrder: 'ymdh',                   // 四柱左右順序：ymdh 年月日時、hdmy 時日月年（台灣傳統）；存在 localStorage
};
state.charts.xiaoliuren = null;          // 小六壬（12-2 加映）：以出生資料的日期時間起課，沒時辰也有（列十二時辰候選）

// ------------------------------------------------------------------ DOM 小工具
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));


/** 極簡 Markdown（知識卡用）：## 標題、- 條列、段落 */
function md(text) {
  const lines = String(text ?? '').split(/\r?\n/);
  const out = [];
  let list = null;
  const flush = () => { if (list) { out.push(`<ul>${list.join('')}</ul>`); list = null; } };
  for (const raw of lines) {
    const line = raw.trim();
    if (!line) { flush(); continue; }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) { flush(); out.push(`<h3>${esc(h[2])}</h3>`); continue; }
    const li = line.match(/^[-*]\s+(.*)$/);
    if (li) { (list ??= []).push(`<li>${esc(li[1])}</li>`); continue; }
    flush(); out.push(`<p>${esc(line)}</p>`);
  }
  flush();
  return out.join('');
}

/** 頂部提示列：kind = info | error | ok */
function notice(message, kind = 'info') {
  const box = $('#notice');
  if (!message) { box.hidden = true; return; }
  box.className = `notice ${kind}`;
  box.textContent = message;
  box.hidden = false;
}

function switchTab(name) {
  $$('.tab').forEach((t) => { const on = t.dataset.tab === name; t.classList.toggle('active', on); t.setAttribute('aria-selected', on); });
  $$('.tab-panel').forEach((p) => p.classList.toggle('active', p.id === `tab-${name}`));
  if (name === 'journal') renderJournal();
  if (name === 'cards') openCardsTab();
  if (name === 'calendar') openCalendarTab();
}

function setBusy(btn, busy, label) {
  btn.disabled = busy;
  if (busy && label) { btn.dataset.label ??= btn.textContent; btn.textContent = label; }
  else if (!busy && btn.dataset.label) btn.textContent = btn.dataset.label;
}

/** 費用／token 顯示（9-1）：$0.0060、$0；5,190 */
// 台幣換算（使用者 2026-12-18）：固定 1 美元＝32 台幣，不隨匯率更新
const TWD_PER_USD = 32;
const fmtTwd = (v) => { const t = v * TWD_PER_USD; return t < 0.1 ? '不到 NT$0.1' : `約 NT$${t < 10 ? t.toFixed(1) : Math.round(t).toLocaleString('en-US')}`; };
const fmtUsd = (n) => { const v = Number(n); if (!Number.isFinite(v) || v <= 0) return '$0'; return `${v < 0.01 ? `$${v.toFixed(4)}` : `$${v.toFixed(v < 1 ? 3 : 2)}`}（${fmtTwd(v)}）`; };
const fmtTok = (n) => Number(n || 0).toLocaleString('en-US');
/** 解讀的費用列：離線示範・$0 ／ deepseek-flash・$0.0060・in 5,190 / out 1,820 tok */
function costLine(r) {
  if (!r || !r.backend) return '';
  if (r.backend === 'mock') return '離線示範・$0';
  const u = r.usage || {};
  const parts = [r.model || r.backend, fmtUsd(r.cost_usd)];
  if (u.input_tokens != null || u.output_tokens != null) parts.push(`in ${fmtTok(u.input_tokens)} / out ${fmtTok(u.output_tokens)} tok${u.cache_read_tokens ? `（快取 ${fmtTok(u.cache_read_tokens)}）` : ''}`);
  if (r.byok === true) parts.unshift('🔑 自付');       // 自帶金鑰：費用由使用者的金鑰支付，不計入本站預算
  return parts.join('・');
}

/** 小視窗（今日用量等）：沿用 index.html 的 #card-dialog */
function openDialog(...children) {
  const dlg = $('#card-dialog');
  if (!dlg) return;
  clear($('#card-dialog-body')).append(...children.flat().filter(Boolean));
  if (typeof dlg.showModal === 'function') dlg.showModal(); else dlg.setAttribute('open', '');
}

// ------------------------------------------------------------------ 呼叫層
class ApiError extends Error {
  constructor(status, body) {
    super((body && body.message) || `HTTP ${status}`);
    this.status = status;
    this.code = body && body.error;
    this.data = body || {};
  }
}

/** JSON 請求；非 2xx 丟 ApiError（body 依契約為 {error, message, ...}） */
async function request(path, opts = {}) {
  const out = await requestRaw(path, opts);
  if (!MOCK && opts.body && opts.body.llm) recordSpend(opts.body.llm, out);   // 自帶金鑰：這次的費用記進瀏覽器的花費加總
  return out;
}

async function requestRaw(path, { method = 'GET', body, signal } = {}) {
  if (MOCK) return mockRequest(path, body);
  let res;
  try {
    res = await fetch(path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined, signal });
  } catch (e) {
    if (signal && signal.aborted) throw e;            // 使用者按了停止
    throw new ApiError(0, { error: 'network', message: '連不上後端，請確認服務是否啟動。' });
  }
  const text = await res.text();
  let json = null;
  try { json = text ? JSON.parse(text) : null; } catch { json = { error: 'bad_json', message: text.slice(0, 200) }; }
  if (!res.ok) throw new ApiError(res.status, json);
  return json;
}

/** 把 API 錯誤翻成使用者看得懂的訊息；需要時辰的 422 交給呼叫端處理 */
function explainError(err) {
  if (!(err instanceof ApiError)) return err.message || String(err);
  if (err.status === 429) return `${err.message || '今日次數已達上限'}。（這是本網站自己的限制，不是 Google 的額度）`;
  if (err.status === 503) return '命理師暫時休息中，請稍後再試。';
  if (err.status === 400 && err.code === 'refused') return err.data.reply || err.message;
  if (err.status === 422 && err.code === 'needs_birth_time' && err.data && err.data.system === 'meihua') return err.message || '梅花易數需要出生時辰。';
  if (err.status === 422 && err.code === 'needs_birth_time') return '紫微斗數需要出生時辰。';
  if (err.status === 422 && err.code === 'liuren_needs_time') { $('#birth-panel').open = true; return '大六壬要用時辰起課，請在出生資料填時間（占事就填問事當下的時間）。'; }
  if (err.status === 400 && err.code === 'bad_school') { const p = $('#school-panel'); if (p) p.open = true; return err.message || '流派設定有誤。'; }
  if (err.status === 400 && err.code === 'bad_llm') { const msg = err.message || 'AI 設定有誤。'; llmShowError(msg); return msg; }
  return err.message;
}

/** mock 模式：依路徑回假資料，模擬網路延遲 */
async function mockRequest(path, body) {
  const M = window.MOCK_DATA;
  await new Promise((r) => setTimeout(r, 250));
  const birthHasTime = (b) => Boolean(b && b.birth_time);
  // 把請求帶的 school／overrides 反映到回傳的 chart.school（mock-data.js 的 schoolFor 會算；沒有就原樣）
  const withSchool = (chart) => {
    if (!chart || typeof M.schoolFor !== 'function') return chart;
    const info = M.schoolFor(body || {});
    if (info && info.error) throw new ApiError(400, { error: 'bad_school', message: info.error });
    return info ? { ...chart, school: info } : chart;
  };
  if (path === API.persona) return M.persona;
  if (path === API.health) return M.health;
  if (path === API.schools) { if (!M.schools) throw new ApiError(404, { error: 'not_found', message: 'mock 沒有 schools' }); return M.schools; }
  if (path === API.llmBackends) { if (!M.llm_backends) throw new ApiError(404, { error: 'not_found', message: 'mock 沒有 llm_backends' }); return M.llm_backends; }
  if (path === API.cities) { if (!Array.isArray(M.cities)) throw new ApiError(404, { error: 'not_found', message: 'mock 沒有 cities' }); return M.cities; }
  if (path.startsWith(API.geo + '?')) {
    const q = new URLSearchParams(path.slice(API.geo.length + 1));
    if (typeof M.geoLookup !== 'function') throw new ApiError(404, { error: 'not_found', message: 'mock 沒有 geo' });
    return M.geoLookup(q.get('place') || '', q.get('date') || '');
  }
  if (path === API.llmModels) {
    const b = body || {};
    const entry = ((M.llm_backends || {}).backends || []).find((x) => x.name === b.backend);
    if (!entry) throw new ApiError(400, { error: 'bad_llm', message: `不支援的供應商：${b.backend || '（空白）'}` });
    if (entry.needs_key && !b.api_key) throw new ApiError(400, { error: 'bad_llm', message: `${entry.label} 需要金鑰` });
    if (b.api_key === 'bad') return { ok: false, backend: b.backend, label: entry.label, model: b.model || entry.default_model, models: [], served: '', error: '401 invalid key' };
    const base = M.llm_models || {};
    const models = (base.backend === b.backend && Array.isArray(base.models) && base.models.length) ? base.models : [{ id: entry.default_model, name: entry.default_model }];
    const model = b.model || entry.default_model;
    return { ...base, ok: true, backend: b.backend, label: entry.label, model, models, served: models.some((m) => m.id === model) ? model : models[0].id, error: '' };
  }
  // 自帶金鑰：解讀／對話回傳標上 byok，backend／model 照請求的 llm 回
  const withByok = (r) => (body && body.llm) ? { ...r, byok: true, backend: body.llm.backend, model: body.llm.model || r.model } : r;
  if (path === API.castAll) {
    const hasTime = birthHasTime(body.birth);
    return { bazi: withSchool(M.bazi), ziwei: hasTime ? withSchool(M.ziwei) : null, ziwei_candidates: hasTime ? null : M.ziwei_candidates,
      meihua: hasTime && M.meihua ? withSchool(M.meihua) : null, meihua_error: hasTime ? null : '梅花易數需要出生時辰：下卦與動爻都要加上時辰數，沒有時辰不硬猜', xiaoliuren: M.xiaoliuren ? withSchool(M.xiaoliuren) : null, liuren: hasTime ? withSchool(M.liuren) : null, liuren_error: hasTime ? null : '大六壬要用時辰起課（占時）' };
  }
  // 梅花易數：有時辰才有盤（mock 只有一份：小美）
  const meihuaGuard = () => { if (body.system === 'meihua' && !birthHasTime(body.birth)) throw new ApiError(422, { error: 'needs_birth_time', system: 'meihua', message: '梅花易數需要出生時辰：下卦與動爻都要加上時辰數，沒有時辰不硬猜' }); };
  if (path === API.cast && body.system === 'meihua') { meihuaGuard(); return withSchool(M.meihua); }
  if (path === API.reading && body.system === 'meihua') { meihuaGuard(); return withByok(M.reading_meihua); }
  // 小六壬（12-2 加映）：mock 只有一份（小美 1990-06-15 14:30）
  if (path === API.cast && body.system === 'xiaoliuren') return withSchool(M.xiaoliuren);
  if (path === API.reading && body.system === 'xiaoliuren') return withByok(M.reading_xiaoliuren);
  if ((path === API.cast || path === API.reading) && body.system === 'zizhan') throw new ApiError(422, { error: 'zizhan_unsupported', message: 'mock 模式沒有紫占的示範資料，請連後端使用。' });
  if (path === API.cast) {
    if (body.system === 'liuren') { if (!birthHasTime(body.birth)) throw new ApiError(422, { error: 'liuren_needs_time', message: '大六壬要用時辰起課' }); return withSchool(M.liuren); }
    if (body.system === 'ziwei' && !birthHasTime(body.birth)) throw new ApiError(422, { error: 'needs_birth_time', message: '紫微斗數需要出生時辰', candidates: M.ziwei_candidates });
    return withSchool(body.system === 'ziwei' ? M.ziwei : M.bazi);
  }
  if (path === API.reading && body.topic) throw new ApiError(422, { error: 'topic_unsupported', message: 'mock 模式沒有「主題解讀」的示範資料，請連後端使用。' });
  if (path === API.reading && body.period) throw new ApiError(422, { error: 'period_unsupported', message: 'mock 模式沒有「指定時段」的示範資料，請連後端使用。' });
  if (path === API.reading) {
    if (body.system === 'liuren') { if (!birthHasTime(body.birth)) throw new ApiError(422, { error: 'liuren_needs_time', message: '大六壬要用時辰起課' }); return withByok(M.reading_liuren); }
    if (body.system === 'ziwei' && !birthHasTime(body.birth)) throw new ApiError(422, { error: 'needs_birth_time', message: '紫微斗數需要出生時辰', candidates: M.ziwei_candidates });
    return withByok(body.system === 'ziwei' ? M.reading_ziwei : M.reading_bazi);
  }
  if (path === API.synastry) {
    const s = M.synastry;
    return { ...s, a: withSchool(s.a), b: withSchool(s.b), a_ziwei: withSchool(s.a_ziwei), b_ziwei: withSchool(s.b_ziwei) };
  }
  if (path === API.consistency) {
    if (body.system === 'ziwei' && !birthHasTime(body.birth)) throw new ApiError(422, { error: 'needs_birth_time', message: '紫微斗數需要出生時辰', candidates: M.ziwei_candidates });
    await new Promise((r) => setTimeout(r, 900));   // 假裝問了三次
    return M.consistency;
  }
  if (path === API.usage) return M.usage;
  if (path === API.chat) {
    const q = body.message || '';
    const r = M.chat.replies;
    if (/股票|投資|買房|病|藥|官司|訴訟|死/.test(q)) throw new ApiError(400, { error: 'refused', message: '越界問題', reply: r.refuse.reply });
    const pick = /流年|明年|今年|20\d\d/.test(q) ? r.recast : /是什麼|什麼是|意思|解釋/.test(q) ? r.lookup : r.answer;
    return withByok({ session_id: M.chat.session_id, chart_summary: M.chat.chart_summary, ...pick });
  }
  if (path.startsWith(API.cards + '/')) {
    const id = decodeURIComponent(path.slice(API.cards.length + 1));
    if (M.cards[id]) return M.cards[id];
    throw new ApiError(404, { error: 'not_found', message: `找不到知識卡 ${id}` });
  }
  if (path === API.cards) return Object.values(M.cards);
  if (path === API.journalBasis) return { year: body.year, items: [], notes: ['mock 模式沒有後端，不會帶入依據'], judge: null };
  if (path === API.journalJudge) return { judge: null };
  throw new ApiError(404, { error: 'not_found', message: `mock 沒有 ${path}` });
}

/** 解析 SSE：fetch + ReadableStream，逐個 event 回呼 */
async function readSSE(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  const dispatch = (block) => {
    let event = 'message';
    const data = [];
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith('event:')) event = line.slice(6).trim();
      else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
    }
    if (data.length) onEvent(event, data.join('\n'));
  };
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.search(/\r?\n\r?\n/)) >= 0) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx).replace(/^\r?\n\r?\n/, '');
      if (block.trim()) dispatch(block);
    }
  }
  if (buffer.trim()) dispatch(buffer);
}

/** 串流解讀：delta 逐段回呼，done 回傳完整 Reading。失敗則丟錯，由呼叫端退回非串流端點。 */
async function streamReading(body, onDelta, signal) {
  if (MOCK) {
    const reading = await mockRequest(API.reading, body);
    for (const sec of reading.sections) {
      for (const ch of `【${sec.title}】${sec.text}\n`) {
        if (signal && signal.aborted) throw new DOMException('使用者停止', 'AbortError');
        onDelta(ch); await new Promise((r) => setTimeout(r, 8));
      }
    }
    return reading;
  }
  const res = await fetch(API.readingStream, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' }, body: JSON.stringify(body), signal });
  if (!res.ok) {
    let json = null; try { json = await res.json(); } catch { /* 非 JSON */ }
    throw new ApiError(res.status, json);
  }
  if (!res.body || !/text\/event-stream/.test(res.headers.get('content-type') || '')) throw new Error('SSE 不可用');
  let result = null;
  let streamError = null;
  await readSSE(res, (event, data) => {
    if (event === 'delta') { try { onDelta(JSON.parse(data).text || ''); } catch { onDelta(data); } }
    else if (event === 'done') { result = JSON.parse(data); }
    else if (event === 'status') { let m = ''; try { m = JSON.parse(data).message || ''; } catch { m = data; } if (m) onDelta(`\n（${m}）\n`); }   // 模型太忙、自動重試中
    else if (event === 'error') { let j = null; try { j = JSON.parse(data); } catch { j = { message: data }; } streamError = new ApiError(j.status || 500, j); }
  });
  if (streamError) throw streamError;
  if (!result) throw new Error('串流未收到 done');
  if (body && body.llm) recordSpend(body.llm, result);
  return result;
}

/** 知識卡（有快取） */
async function fetchCard(id) {
  if (state.cardCache.has(id)) return state.cardCache.get(id);
  const p = request(API.card(id)).catch((e) => ({ id, error: explainError(e) }));
  state.cardCache.set(id, p);
  return p;
}

// ------------------------------------------------------------------ 出生資料表單
/** 城市表 → <datalist>：每城一個 name 選項，別名各一個（value 別名、label 顯示名） */
async function loadCities() {
  const list = $('#city-list');
  if (!list) return;
  try {
    const cities = await request(API.cities);
    if (!Array.isArray(cities)) return;
    const opts = [];
    for (const c of cities) {
      if (!c || !c.name) continue;
      const label = `${c.name}${c.longitude != null ? '　經度 ' + c.longitude : ''}${c.tz != null ? '　UTC' + (c.tz >= 0 ? '+' : '') + c.tz : ''}`;
      opts.push(el('option', { value: c.name, label }));
      for (const a of (Array.isArray(c.aliases) ? c.aliases : [])) if (a && a !== c.name) opts.push(el('option', { value: a, label }));
    }
    clear(list).append(...opts);
  } catch { /* 舊後端沒有 /api/cities：欄位照樣可自填 */ }
}

/** 出生地 → /api/geo：自動填經度與時區，欄下顯示說明（DST 時淡金）；查不到就顯示 message、不改原值 */
async function geoLookup(form) {
  const input = form.elements.place;
  const note = $('.geo-note', form);
  const place = (input.value || '').trim();
  const setNote = (text, cls) => { if (!note) return; note.textContent = text || ''; note.className = `hint geo-note${cls ? ' ' + cls : ''}`; };
  if (!place) { setNote(''); showDst(form, false); return; }
  const date = form.elements.birth_date.value;
  setNote('查詢中…');
  const seq = (form._geoSeq = (form._geoSeq || 0) + 1);
  try {
    const g = await request(`${API.geo}?place=${encodeURIComponent(place)}${date ? '&date=' + encodeURIComponent(date) : ''}`);
    if (seq !== form._geoSeq) return;                 // 使用者又改了，丟掉舊結果
    if (!g || !g.name) { setNote((g && g.message) || `查不到「${place}」，請手動填經度與時區`, 'miss'); showDst(form, false); return; }
    if (g.longitude != null) form.elements.longitude.value = g.longitude;
    if (g.tz_offset_hours != null) form.elements.tz_offset_hours.value = g.tz_offset_hours;
    // 日光節約時間的年份：出生地下面出現勾選框（2026-12-22 起預設不勾、時區 +8）；勾＝證件是當時的時鐘時間，時區 +9
    showDst(form, !!g.dst && g.tz_offset_hours != null, Number(g.tz_offset_hours) - 1);
    const tz = g.tz_offset_hours != null ? `UTC${g.tz_offset_hours >= 0 ? '+' : ''}${g.tz_offset_hours}` : '';
    setNote(g.dst ? `${g.note}；本站預設不扣，照證件時間排（確定證件是當時的時鐘時間再勾下方）`
      : (g.note || `${g.name}${g.longitude != null ? '・經度 ' + g.longitude : ''}${tz ? '・' + tz : ''}`), g.dst ? 'dst' : 'ok');
    // 查到了就把焦點移開：datalist 的建議選單還開著時，下一次點「排盤」會先被拿去關選單
    if (document.activeElement === form.elements.place) form.elements.place.blur();
  } catch (e) {
    if (seq !== form._geoSeq) return;
    setNote('查不到出生地：' + explainError(e), 'miss');
  }
}

/** 出生地下方的日光節約勾選框：on＝出現，base＝標準時的時區（台灣 8）。
 *  2026-12-22 使用者決定全站預設不扣：出現時不勾、時區用標準時；確定證件是當時時鐘時間的人再自己勾 */
function showDst(form, on, base) {
  const box = form.elements.dst;
  if (!box) return;
  const label = box.closest('.dst-check');
  label.hidden = !on;
  box.checked = false;
  label.dataset.base = on ? String(base) : '';
  if (on && Number.isFinite(base)) form.elements.tz_offset_hours.value = base;
}

function setupPlaceField(form) {
  const input = form.elements.place;
  if (!input) return;
  const box = form.elements.dst;
  if (box) {
    // 勾／不勾：時區在「標準時＋1」與「標準時」之間切換，跟送出去的日光節約小時數一致
    box.addEventListener('change', () => {
      const base = Number(box.closest('.dst-check').dataset.base);
      if (Number.isFinite(base)) form.elements.tz_offset_hours.value = box.checked ? base + 1 : base;
    });
    // 手動改時區：以使用者填的為準，收起勾選框
    form.elements.tz_offset_hours.addEventListener('input', () => showDst(form, false));
  }
  input.addEventListener('change', () => geoLookup(form));
  // 日期變了也重查：台灣日光節約時間依出生日而定
  form.elements.birth_date.addEventListener('change', () => { if ((input.value || '').trim()) geoLookup(form); });
}

// ------------------------------------------------------------------ 時辰（只知道時辰區間時用）
// 值與後端 fortune/birth.py 的 SHICHEN 一致；時刻取區間正中間（後端也用同一個時刻，這裡帶著是讓離線示範版判斷「有時辰」）
const SHICHEN_OPTS = [
  ['晚子', '晚子時（當天 23–24 點）', '23:30'], ['早子', '早子時（當天 0–1 點）', '00:30'], ['丑', '丑時（1–3 點）', '02:00'],
  ['寅', '寅時（3–5 點）', '04:00'], ['卯', '卯時（5–7 點）', '06:00'], ['辰', '辰時（7–9 點）', '08:00'],
  ['巳', '巳時（9–11 點）', '10:00'], ['午', '午時（11–13 點）', '12:00'], ['未', '未時（13–15 點）', '14:00'],
  ['申', '申時（15–17 點）', '16:00'], ['酉', '酉時（17–19 點）', '18:00'], ['戌', '戌時（19–21 點）', '20:00'],
  ['亥', '亥時（21–23 點）', '22:00'],
];
const shichenName = (v) => (v ? `${v}時` : '');

/** 填時辰選單；選了時辰就清掉「幾點幾分」，填了幾點幾分就清掉時辰（兩個只能用一個） */
function setupShichen(form) {
  const sel = form.elements.shichen;
  if (!sel) return;
  clear(sel).append(el('option', { value: '', text: '不知道／已填時間' }), ...SHICHEN_OPTS.map(([v, t]) => el('option', { value: v, text: t })));
  sel.addEventListener('change', () => { if (sel.value) form.elements.birth_time.value = ''; });
  form.elements.birth_time.addEventListener('input', () => { if (form.elements.birth_time.value) sel.value = ''; });
}

// ------------------------------------------------------------------ 類型：個人／公司（只有第一個人的表單有）
// 公司盤把公司當一個「人」看：欄位名稱換成公司的說法；性別欄是負責人性別，只決定大運／大限方向
const KIND_LABELS = { name: ['姓名', '公司名稱'], birth_date: ['出生日期', '成立日'], birth_time: ['出生時間', '開幕時間'], gender: ['性別', '負責人性別（決定大運、大限方向）'], place: ['出生地', '所在地'] };
const isCompany = (form) => Boolean(form.elements.kind && form.elements.kind.value === 'company');

function applyKind(form) {
  if (!form.elements.kind) return;
  const company = isCompany(form);
  for (const [k, [person, comp]] of Object.entries(KIND_LABELS)) {
    const label = form.elements[k] && form.elements[k].closest('label');
    const text = label && [...label.childNodes].find((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim());
    if (text) text.textContent = `${company ? comp : person} `;
  }
  const nh = form.querySelector('.name-hint');
  if (nh) nh.hidden = company;
  const hint = form.querySelector('.kind-hint');
  if (hint) hint.hidden = !company;
  const twin = form.querySelector('.twin-field');
  if (twin) twin.hidden = company;                   // 公司盤沒有雙胞胎
}

/** 讀表單 → birth 物件（契約格式；空欄位不送）。place 照送；前端已填經度就以前端為準（後端只在缺經度時補） */
function readBirth(form) {
  const fd = new FormData(form);
  // 真太陽時不在這裡指定：交給流派設定（課程預設開、手錶時間派關）
  const birth = { birth_date: fd.get('birth_date'), tz_offset_hours: Number(fd.get('tz_offset_hours') || 8) };
  const dst = form.elements.dst;
  if (dst && dst.checked && !dst.closest('.dst-check').hidden) birth.dst_hours = 1;
  if (!birth.birth_date) throw new Error('請填出生日期。');
  const name = (fd.get('name') || '').trim();
  if (name) birth.name = name;                              // 只留在瀏覽器顯示用；送伺服器前用 serverBirth() 拿掉
  if (fd.get('kind') === 'company') birth.kind = 'company';
  const t = fd.get('birth_time');
  if (t) birth.birth_time = t.slice(0, 5);
  const sc = SHICHEN_OPTS.find(([v]) => v === fd.get('shichen'));
  if (sc) { birth.shichen = sc[0]; birth.birth_time = sc[2]; }   // 時辰優先：照時辰排（日光節約照送，後端會把時區退回標準時）
  if (fd.get('gender')) birth.gender = fd.get('gender');
  if (['1', '2'].includes(fd.get('birth_order')) && birth.kind !== 'company') birth.birth_order = Number(fd.get('birth_order'));   // 雙胞胎：只影響紫微
  const place = (fd.get('place') || '').trim();
  if (place) birth.place = place;
  const lng = fd.get('longitude');
  if (lng !== '' && lng != null && Number.isFinite(Number(lng))) birth.longitude = Number(lng);
  return birth;
}

/** 送到伺服器的出生資料：不帶姓名（名字只留在這台電腦，任何請求都不送） */
function serverBirth(b) {
  const out = { ...b };
  delete out.name; delete out.full_name;
  return out;
}
/** 伺服器回傳的「命主・1990-06-15 …」換成這台電腦上的姓名（伺服器沒收到名字） */
function localize(obj, birth) {
  if (!obj || typeof obj !== 'object' || !birth || !birth.name) return obj;
  if (typeof obj.subject === 'string') obj.subject = obj.subject.replace(/^[^・]*(?=・)/, birth.name);
  if (obj.birth && typeof obj.birth === 'object') obj.birth.name = birth.name;
  return obj;
}

/** 開新分頁：一頁式報告（report.html），帶目前表單與流派 */
function openReport(form) {
  let birth;
  try { birth = readBirth(form); } catch (e) { notice(e.message, 'error'); $('#birth-panel').open = true; return; }
  // 出生資料（含姓名）放在這台電腦的 localStorage 交給報告頁，網址不帶任何個資
  const sp = schoolPayload();
  const handoff = { birth, school: sp.school || '', overrides: sp.overrides || null, at: Date.now() };
  try { localStorage.setItem('bof.report', JSON.stringify(handoff)); } catch { notice('無法把資料交給報告頁（瀏覽器可能關閉了網站資料儲存）。', 'error'); return; }
  window.open(`report.html${MOCK ? '?mock=1' : ''}`, '_blank', 'noopener');
}

function describeBirth(b) {
  return `${b.kind === 'company' ? '🏢 ' : ''}${b.name || (b.kind === 'company' ? '公司' : '命主')}・${b.birth_date}${b.shichen ? ' ' + shichenName(b.shichen) : b.birth_time ? ' ' + b.birth_time : '（時辰不明）'}${b.place ? '・' + b.place : ''}${TWIN_TEXT[b.birth_order] || ''}`;
}
const TWIN_TEXT = { 1: '・雙胞胎先出生', 2: '・雙胞胎後出生' };

/** 記住第一個人的表單（純方便，失敗就算了） */
function rememberForm(form, key) {
  try { localStorage.setItem(key, JSON.stringify(Object.fromEntries(new FormData(form)))); } catch { /* 忽略 */ }
}
function restoreForm(form, key) {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || 'null');
    if (!saved) return;
    for (const [k, v] of Object.entries(saved)) { const f = form.elements[k]; if (f && v !== 'custom') f.value = v; }   // 舊版把「自填經度」存成 custom
    if (saved.full_name && form.elements.name) form.elements.name.value = saved.full_name;   // 舊版的「姓名」欄併進唯一的姓名欄
  } catch { /* 忽略 */ }
}

// ------------------------------------------------------------------ 命盤名單（只存在這個瀏覽器，不上傳）
// 兩個出生資料表單共用一份名單。每個人用內部編號 id 辨認（姓名可以重複）；選單顯示姓名。匯出／匯入是 JSON 檔，給備份與換裝置用。
// 舊版用「稱呼」當名字、另有「姓名」欄：第一次打開時自動轉換（有姓名用姓名，沒有用稱呼），驗證日誌接到對應的 id。
const PROFILE_KEY = 'bof.profiles';
const PROFILE_TEXT_FIELDS = ['id', 'kind', 'name', 'birth_date', 'birth_time', 'shichen', 'gender', 'birth_order', 'place', 'longitude', 'tz_offset_hours'];
// 分組（使用者 2026-12-31：家人、朋友、公司、客戶）與備註：只存在這台瀏覽器。
// 沒分過的：公司盤歸「公司」，個人歸「未分組」（排最後，選單上可以再選）
const PROFILE_GROUPS = ['家人', '朋友', '公司', '客戶'];
const NO_GROUP = '未分組';
const profileGroup = (p) => (p && PROFILE_GROUPS.includes(p.group) ? p.group : (p && p.kind === 'company' ? '公司' : NO_GROUP));
const newProfileId = () => `p_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

/** 只留認得的欄位；沒有姓名或日期格式不對就不要（匯入的檔案也走這裡）。舊格式：姓名＝full_name 或稱呼；沒有 id 就配一個 */
function cleanProfile(p) {
  if (!p || typeof p !== 'object') return null;
  const out = {};
  for (const k of PROFILE_TEXT_FIELDS) if (typeof p[k] === 'string' && p[k].trim()) out[k] = p[k].trim().slice(0, 60);
  if (typeof p.full_name === 'string' && p.full_name.trim()) out.name = p.full_name.trim().slice(0, 60);
  if (!out.name || !/^\d{4}-\d{2}-\d{2}$/.test(out.birth_date || '')) return null;
  if (!out.id) out.id = newProfileId();
  if (typeof p.dst === 'boolean') out.dst = p.dst;
  if (PROFILE_GROUPS.includes(p.group)) out.group = p.group;
  if (typeof p.note === 'string' && p.note.trim()) out.note = p.note.trim().slice(0, 200);
  return out;
}
/** 名單排序：個人在前、公司盤排最後；各自依姓名的筆畫由少到多（台灣通行筆畫，同筆畫再看部首與下一個字；英文名排在中文後） */
const STROKE_ORDER = new Intl.Collator('zh-Hant-TW-u-co-stroke');
function profileOrder(a, b) {
  const ca = a.kind === 'company' ? 1 : 0, cb = b.kind === 'company' ? 1 : 0;
  return ca - cb || STROKE_ORDER.compare(a.name, b.name) || (a.birth_date || '').localeCompare(b.birth_date || '');
}
function loadProfiles() {
  try {
    const raw = JSON.parse(localStorage.getItem(PROFILE_KEY) || '[]');
    return Array.isArray(raw) ? raw.map(cleanProfile).filter(Boolean).sort(profileOrder) : [];
  } catch { return []; }
}
function saveProfiles(list) {
  try {
    list.sort(profileOrder);
    localStorage.setItem(PROFILE_KEY, JSON.stringify(list));
    return true;
  } catch {
    notice('無法儲存命盤名單（瀏覽器可能關閉了網站資料儲存）。', 'error');
    return false;
  }
}
const profileById = (id) => (id ? loadProfiles().find((p) => p.id === id) || null : null);
const profileText = (p) => `${p.kind === 'company' ? '🏢 ' : ''}${p.name}・${p.birth_date}${p.shichen ? ' ' + shichenName(p.shichen) : p.birth_time ? ' ' + p.birth_time : ''}`;

/** 舊資料轉換（打開網站時跑一次）：名單補 id、姓名欄合併；日誌從「稱呼」改接 id */
function migrateProfiles() {
  let raw;
  try { raw = JSON.parse(localStorage.getItem(PROFILE_KEY) || '[]'); } catch { return; }
  if (!Array.isArray(raw)) return;
  const byOldName = {};
  let changed = false;
  const list = raw.map((p) => {
    if (p && typeof p === 'object' && (!p.id || p.full_name !== undefined)) changed = true;
    const c = cleanProfile(p);
    if (c && p && typeof p.name === 'string') byOldName[p.name.trim()] = c.id;
    return c;
  }).filter(Boolean);
  // 2026-12-22 使用者決定全站不扣日光節約時間：名單裡存成「要扣」的人一次改成不扣（時區退回標準時），
  // 他們的日誌回測清掉，按「補算全部」用新時辰重算。只做一次（之後個別勾選照存）。
  const DST_OFF_KEY = 'bof.migrate.dst_off_20261222';
  const flipped = new Set();
  if (!localStorage.getItem(DST_OFF_KEY)) {
    for (const p of list) {
      if (p.dst === true) {
        p.dst = false;
        const tz = Number(p.tz_offset_hours);
        if (Number.isFinite(tz)) p.tz_offset_hours = String(tz - 1);
        flipped.add(p.id); changed = true;
      }
    }
    try { localStorage.setItem(DST_OFF_KEY, '1'); } catch { /* 忽略 */ }
  }
  if (changed) saveProfiles(list);
  if (flipped.size) {
    const js = loadJournal();
    saveJournal(js.map((e) => (flipped.has(e.profile_id) && e.judge ? { ...e, judge: null } : e)));
    setTimeout(() => notice(`已依新設定把 ${flipped.size} 位出生在日光節約年份的人改成「不扣日光節約時間」，時辰可能跟著變。他們的日誌回測已清掉，請到「日誌」按「補算全部」重算。`, 'ok'), 800);
  }
  const logs = loadJournal();
  if (logs.some((e) => !e.profile_id)) saveJournal(logs.map((e) => (e.profile_id ? e : { ...e, profile_id: byOldName[e.profile] || '' })));
}

/** 表單 → 一筆命盤（日光節約勾選框有出現時才記它的勾選狀態） */
function profileFromForm(form) {
  const p = {};
  for (const k of PROFILE_TEXT_FIELDS) { const f = form.elements[k]; if (f) p[k] = String(f.value || ''); }
  const box = form.elements.dst;
  if (box && !box.closest('.dst-check').hidden) p.dst = box.checked;
  if (form.elements.profile_group && form.elements.profile_group.value) p.group = form.elements.profile_group.value;
  if (form.elements.profile_note) p.note = form.elements.profile_note.value;
  return cleanProfile(p);
}

/** 一筆命盤 → 表單：先填欄位；有出生地就照原本流程重查（經度、時區、日光節約），再套回存檔時的經度與勾選 */
async function fillFormFromProfile(form, p) {
  for (const k of PROFILE_TEXT_FIELDS) { const f = form.elements[k]; if (f) f.value = p[k] || ({ tz_offset_hours: '8', kind: 'person' })[k] || ''; }
  applyKind(form);
  if (form.elements.profile_group) { const g = profileGroup(p); form.elements.profile_group.value = g === NO_GROUP ? '' : g; }
  if (form.elements.profile_note) form.elements.profile_note.value = p.note || '';
  if (p.place) await geoLookup(form); else showDst(form, false);
  if (p.longitude) form.elements.longitude.value = p.longitude;
  const box = form.elements.dst;
  const shown = box && !box.closest('.dst-check').hidden;
  if (shown && typeof p.dst === 'boolean') {
    box.checked = p.dst;
    const base = Number(box.closest('.dst-check').dataset.base);
    if (Number.isFinite(base)) form.elements.tz_offset_hours.value = p.dst ? base + 1 : base;
  } else if (shown) {
    // 日光節約年份但存檔時沒記勾選（較早存的資料，只存了時區 +9）：照 2026-12-22 的預設不扣，時區用標準時（showDst 已填好）
  } else if (p.tz_offset_hours) {
    form.elements.tz_offset_hours.value = p.tz_offset_hours;
  }
  checkSynastryStale();                              // 從名單換了人：舊的合盤結果作廢
}

/** 合盤結果是哪兩個人算的；上方的人或第二個人換了，就把舊結果清掉、提示重新按「合盤」（2026-12-11 修） */
function synastryKey() {
  try { return chatKey(readBirth($('#birth-form')), readBirth($('#birth-form-b'))); } catch { return null; }
}
/** 上方的人換了：合盤分頁「第二個人」的欄位一起清空（使用者 2026-12-11），名單選單、記住的表單也清掉 */
function clearSecondPerson() {
  const f = $('#birth-form-b');
  if (!f) return;
  f.reset();
  const sel = $('.profile-select', f); if (sel) sel.value = '';
  showDst(f, false);
  try { localStorage.removeItem('bof.birth.b'); } catch { /* 忽略 */ }
  checkSynastryStale();
}
/** 認人只看姓名、類型、日期、時間、時辰、性別（經度、時區會在查地點後才補上，不拿來比） */
function personKey(form) {
  const v = (k) => ((form.elements[k] || {}).value || '').trim();
  return v('birth_date') ? JSON.stringify(['name', 'kind', 'birth_date', 'birth_time', 'shichen', 'gender'].map(v)) : null;
}
/** 上方的人跟上次比是不是換了；換了就清空第二個人（只在本機比對） */
function noteFirstPerson() {
  const k = personKey($('#birth-form'));
  if (k && state.firstKey && k !== state.firstKey) clearSecondPerson();
  if (k) state.firstKey = k;
}
function checkSynastryStale() {
  if (!state.synastry || synastryKey() === state.synastryKey) return;
  state.synastry = null;
  state.synastryKey = null;
  const area = $('#synastry-area');
  if (area) clear(area).append(el('p', { class: 'empty', text: '出生資料換了，舊的合盤結果已清除。確認兩個人的資料後，再按「合盤」重新比對。' }));
}

/** 重畫所有名單選單；target 那個選單改選 id，其他保留原本選的 */
function renderProfileSelects(target, id) {
  const list = loadProfiles();
  $$('.profile-select').forEach((sel) => {
    const want = sel === target ? id : sel.value;
    clear(sel).append(el('option', { value: '', text: list.length ? `選擇…（共 ${list.length} 筆）` : '（尚無儲存的命盤）' }));
    for (const g of [...PROFILE_GROUPS, NO_GROUP]) {   // 依分組分段：家人、朋友、公司、客戶、未分組
      const ps = list.filter((p) => profileGroup(p) === g);
      if (!ps.length) continue;
      const og = el('optgroup', { label: `${g}（${ps.length}）` });
      og.append(...ps.map((p) => el('option', { value: p.id, text: profileText(p) })));
      sel.append(og);
    }
    sel.value = list.some((p) => p.id === want) ? want : '';
    showProfileNote(sel);
  });
}
/** 選單下方小字顯示這個人的備註 */
function showProfileNote(sel) {
  const bar = sel.closest('.profile-bar');
  const box = bar && $('.profile-note-show', bar);
  if (!box) return;
  const p = profileById(sel.value);
  box.textContent = p && p.note ? `備註：${p.note}` : '';
  box.hidden = !box.textContent;
}

const SAME_BIRTH = ['kind', 'birth_date', 'birth_time', 'shichen', 'gender'];
const normField = (o, k) => (k === 'kind' ? (o.kind || 'person') : (o[k] || ''));
const sameBirth = (a, b) => SAME_BIRTH.every((k) => normField(a, k) === normField(b, k));

function saveProfileFromForm(form, sel) {
  const name = (form.elements.name.value || '').trim();
  if (!name) { notice(`請先填${isCompany(form) ? '公司名稱' : '姓名'}，才能存進名單。`, 'error'); form.elements.name.focus(); return; }
  if (!form.elements.birth_date.value) { notice('請先填出生日期，才能存進名單。', 'error'); form.elements.birth_date.focus(); return; }
  const p = profileFromForm(form);
  if (!p) { notice('出生資料格式不對，無法儲存。', 'error'); return; }
  const list = loadProfiles();
  const put = (id, msg) => {
    p.id = id;
    const i = list.findIndex((x) => x.id === id);
    if (i >= 0 && !form.elements.profile_group) {      // 合盤分頁的第二個人沒有分組、備註欄：沿用原本的
      if (list[i].group) p.group = list[i].group;
      if (list[i].note) p.note = list[i].note;
    }
    if (i >= 0) list[i] = p; else list.push(p);
    if (saveProfiles(list)) { renderProfileSelects(sel, p.id); notice(msg, 'ok'); if (form.id === 'birth-form') renderJournal(); }
  };
  // 1. 選單已選了某個人：更新他，或另存新的一筆
  const chosen = list.find((x) => x.id === sel.value);
  if (chosen) {
    if (confirm(`要用目前的資料更新名單裡的「${chosen.name}」嗎？\n按「確定」：更新（驗證日誌跟著這個人）。\n按「取消」：另存成新的一筆。`)) { put(chosen.id, `已更新「${p.name}」。`); return; }
    put(newProfileId(), `已另存「${p.name}」。`);
    return;
  }
  // 2. 沒選：一模一樣的已經在名單裡 → 更新它；同一份出生資料、名字不同 → 可能是改名
  const twin = list.find((x) => x.name === p.name && sameBirth(x, p));
  if (twin) { put(twin.id, `「${p.name}」已在名單裡，已更新。`); return; }
  const old = list.find((x) => sameBirth(x, p));
  if (old && confirm(`「${p.name}」的出生資料跟名單裡的「${old.name}」一樣，這是改名嗎？\n按「確定」：把「${old.name}」改成「${p.name}」（驗證日誌跟著這個人）。\n按「取消」：另存一筆新的。`)) {
    put(old.id, `已把「${old.name}」改名為「${p.name}」。`);
    return;
  }
  put(newProfileId(), `已儲存「${p.name}」。`);
}

function deleteProfile(sel) {
  const p = profileById(sel.value);
  if (!p) { notice('請先從「已儲存的命盤」選一個人，再按刪除。', 'error'); return; }
  if (!confirm(`確定要從名單刪除「${profileText(p)}」嗎？`)) return;
  const n = loadJournal().filter((e) => e.profile_id === p.id).length;
  const dropLog = n > 0 && confirm(`「${p.name}」有 ${n} 筆驗證日誌，要一起刪除嗎？\n按「取消」會保留日誌（統計裡仍算得到，只是看不到是誰）。`);
  if (saveProfiles(loadProfiles().filter((x) => x.id !== p.id))) {
    if (dropLog) saveJournal(loadJournal().filter((e) => e.profile_id !== p.id));
    renderProfileSelects(sel, ''); renderJournal(); notice(`已從名單刪除「${p.name}」${dropLog ? '和它的驗證日誌' : ''}。`, 'ok');
  }
}

/** 備份內容（檔案與「複製備份文字」共用同一份格式） */
function backupData() {
  return { type: 'bof-profiles', version: 3, exported_at: new Date().toISOString(), profiles: loadProfiles(), journal: loadJournal(), byok_spend: loadSpend() };
}

function exportProfiles() {
  const list = loadProfiles();
  if (!list.length) { notice('名單是空的，沒有東西可以匯出。', 'error'); return; }
  const data = backupData();
  const journal = data.journal;
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const a = el('a', { href: url, download: `命盤名單-${new Date().toISOString().slice(0, 10)}.json` });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  notice(`已匯出 ${list.length} 筆命盤、${journal.length} 筆驗證日誌。檔案裡有家人朋友的姓名、生辰與個案紀錄，請妥善保管，不要傳給別人。`, 'ok');
}

/** 匯入：同 id 覆蓋；舊格式（沒有 id）用姓名＋出生資料比對名單裡的人，比得到就接上，否則新增；舊日誌用稱呼接到對應的 id */
function importProfiles(text) {
  let raw;
  try { raw = JSON.parse(String(text || '').trim()); } catch { notice('這不是命盤名單的備份（檔案或文字不完整）。', 'error'); return false; }
  const rawList = Array.isArray(raw) ? raw : (raw && Array.isArray(raw.profiles) ? raw.profiles : []);
  const list = loadProfiles();
  const byOldName = {};
  const incoming = [];
  for (const r of rawList) {
    const c = cleanProfile(r);
    if (!c) continue;
    if (!(r && r.id)) { const hit = list.find((x) => x.name === c.name && sameBirth(x, c)); if (hit) c.id = hit.id; }
    if (r && typeof r.name === 'string') byOldName[r.name.trim()] = c.id;
    incoming.push(c);
  }
  const logs = (raw && Array.isArray(raw.journal) ? raw.journal : []).map(cleanEntry).filter(Boolean)
    .map((e) => (e.profile_id ? e : { ...e, profile_id: byOldName[e.profile] || '' }));   // 第 2 版的日誌掛在稱呼底下
  if (!incoming.length && !logs.length) { notice('備份裡沒有可用的命盤。', 'error'); return false; }
  const dup = incoming.filter((p) => list.some((x) => x.id === p.id)).length;
  if (!confirm(`要匯入 ${incoming.length} 筆命盤${logs.length ? `、${logs.length} 筆驗證日誌` : ''}嗎？${dup ? `其中 ${dup} 筆是名單裡已有的人，會用備份檔的資料更新。` : ''}${logs.length ? '同一筆日誌（編號相同）會用備份檔的覆蓋。' : ''}`)) return false;
  for (const p of incoming) { const i = list.findIndex((x) => x.id === p.id); if (i >= 0) list[i] = p; else list.push(p); }
  if (saveProfiles(list)) {
    if (logs.length) { const cur = loadJournal(); for (const e of logs) { const i = cur.findIndex((x) => x.id === e.id); if (i >= 0) cur[i] = e; else cur.push(e); } saveJournal(cur); }
    if (raw && raw.byok_spend) mergeSpend(raw.byok_spend);   // 自帶金鑰花費：同一天同模型取較大的，不會重複加
    renderProfileSelects(); renderJournal();
    notice(`已匯入 ${incoming.length} 筆命盤${logs.length ? `、${logs.length} 筆驗證日誌` : ''}。`, 'ok');
    return true;
  }
  return false;
}

/** 複製備份文字（使用者 2027-01-01）：整份名單變成一段文字，手機換裝置時貼到 LINE「與自己聊天」或備忘錄再貼回來 */
async function copyBackup(bar) {
  if (!loadProfiles().length) { notice('名單是空的，沒有東西可以複製。', 'error'); return; }
  const text = JSON.stringify(backupData());
  const warn = '裡面有家人朋友的姓名、生辰與個案紀錄，只貼給自己，不要傳給別人。';
  try {
    await navigator.clipboard.writeText(text);
    notice(`已複製備份文字（${loadProfiles().length} 筆命盤、${loadJournal().length} 筆驗證日誌）。${warn}`, 'ok');
  } catch {                                           // 瀏覽器不讓程式寫剪貼簿：放進文字框讓使用者自己複製
    const box = $('.profile-paste', bar), ta = $('.profile-paste-text', bar);
    box.hidden = false; ta.value = text; ta.focus(); ta.select();
    $('.profile-paste-hint', bar).textContent = `瀏覽器不讓程式直接複製：文字已經全選，請自己按「複製」。${warn}`;
  }
}

/** 清空全部命例（使用者 2027-01-01）：確認兩次；日誌另外問要不要一起刪 */
function clearAllProfiles(sel) {
  const list = loadProfiles();
  if (!list.length) { notice('名單已經是空的。', 'ok'); return; }
  if (!confirm(`確定要清空全部 ${list.length} 筆命盤嗎？\n清空後沒辦法復原，建議先按「匯出備份」或「複製備份文字」。`)) return;
  const n = loadJournal().length;
  const dropLog = n > 0 && confirm(`也要一起刪除 ${n} 筆驗證日誌嗎？\n按「取消」會保留日誌（統計裡仍算得到，只是看不到是誰）。`);
  if (saveProfiles([])) {
    if (dropLog) saveJournal([]);
    renderProfileSelects(sel, ''); renderJournal();
    notice(`已清空名單${dropLog ? '和驗證日誌' : ''}。`, 'ok');
  }
}

/** 接上一個表單的名單區塊（選單、儲存、刪除；第一個表單另有匯出／匯入） */
function setupProfileBar(form) {
  const bar = $('.profile-bar', form);
  if (!bar) return;
  const sel = $('.profile-select', bar);
  sel.addEventListener('change', async () => {
    const p = profileById(sel.value);
    showProfileNote(sel);
    if (!p) { if (form.id === 'birth-form') renderJournal(); return; }
    await fillFormFromProfile(form, p);
    if (form.id === 'birth-form') noteFirstPerson();
    notice(`已填入「${p.name}」的資料，按「${form.id === 'birth-form' ? '排盤' : '合盤'}」即可。`, 'ok');
    if (form.id === 'birth-form') renderJournal();
  });
  bar.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-profile]');
    if (!btn) return;
    const act = btn.dataset.profile;
    if (act === 'save') saveProfileFromForm(form, sel);
    else if (act === 'delete') deleteProfile(sel);
    else if (act === 'export') exportProfiles();
    else if (act === 'import') { const f = $('.profile-file', bar); if (f) f.click(); }
    else if (act === 'copy') copyBackup(bar);
    else if (act === 'clear') clearAllProfiles(sel);
    else if (act === 'paste') { const box = $('.profile-paste', bar); box.hidden = false; $('.profile-paste-text', bar).value = ''; $('.profile-paste-hint', bar).textContent = '把整段備份文字貼進來，再按「匯入這段文字」。'; $('.profile-paste-text', bar).focus(); }
    else if (act === 'paste-close') $('.profile-paste', bar).hidden = true;
    else if (act === 'paste-go') { if (importProfiles($('.profile-paste-text', bar).value)) { $('.profile-paste-text', bar).value = ''; $('.profile-paste', bar).hidden = true; } }
  });
  const file = $('.profile-file', bar);
  if (file) {
    file.addEventListener('change', async () => {
      const f = file.files && file.files[0];
      file.value = '';                                  // 同一個檔案可以再選一次
      if (f) importProfiles(await f.text());
    });
  }
}

// ------------------------------------------------------------------ 曆法小工具（使用者 2027-01-01，參考網站）
// 陽曆陰曆換算、年月日時微調、四柱反查（「現在時間」2027-01-02 拿掉）：只改第一個表單的欄位，不自動排盤；換算由後端（/api/calendar/*）做
const CAL_API = { lunar: '/api/calendar/lunar', pillars: '/api/calendar/pillars' };
const CAL_MONTH = ['正月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '冬月', '臘月'];
const CAL_DAY = ['初一', '初二', '初三', '初四', '初五', '初六', '初七', '初八', '初九', '初十', '十一', '十二', '十三', '十四', '十五',
  '十六', '十七', '十八', '十九', '二十', '廿一', '廿二', '廿三', '廿四', '廿五', '廿六', '廿七', '廿八', '廿九', '三十'];
const lunarCache = new Map();
const pad2 = (n) => String(n).padStart(2, '0');
const ymd = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
const parseYmd = (v) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v || ''); return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null; };

/** 程式改了欄位：發 input/change，讓日光節約提示、名單等既有的監聽照常更新 */
function touch(input) { input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true })); }

function lunarOf(solar) {
  if (!lunarCache.has(solar)) {
    lunarCache.set(solar, requestRaw(CAL_API.lunar, { method: 'POST', body: { solar } }).catch((e) => { lunarCache.delete(solar); throw e; }));
  }
  return lunarCache.get(solar);
}

let lunarSeq = 0;
/** 國曆日期底下顯示農曆（例：農曆己巳年冬月廿七） */
async function updateLunarReadout(form) {
  const out = $('#lunar-readout');
  if (!out) return;
  const v = form.elements.birth_date.value;
  const seq = ++lunarSeq;
  if (MOCK) { out.textContent = '（離線示範版沒有農曆換算）'; return; }
  if (!v) { out.textContent = '農曆：填了國曆日期就會顯示'; return; }
  try {
    const d = await lunarOf(v);
    if (seq === lunarSeq) out.textContent = `${d.text}${d.leap ? '（閏月）' : ''}`;
  } catch (e) { if (seq === lunarSeq) out.textContent = `農曆：${explainError(e)}`; }
}

/** 農曆月份選單：有閏月的年份在那個月後面多一個「閏X月」；值寫成 "5" 或 "5L" */
async function fillLunarMonths(keep) {
  const yr = Number($('#lunar-year').value);
  const sel = $('#lunar-month');
  let leap = 0;
  if (yr >= 1900 && yr <= 2099 && !MOCK) {
    try { leap = (await requestRaw(CAL_API.lunar, { method: 'POST', body: { year: yr } })).leap_month || 0; } catch { leap = 0; }
  }
  const opts = [];
  CAL_MONTH.forEach((m, i) => {
    opts.push(el('option', { value: String(i + 1), text: m }));
    if (leap === i + 1) opts.push(el('option', { value: `${i + 1}L`, text: `閏${m}` }));
  });
  clear(sel).append(...opts);
  if (keep && [...sel.options].some((o) => o.value === keep)) sel.value = keep;
}

function setupLunarTools(form) {
  const tools = $('#lunar-tools');
  if (!tools) return;
  clear($('#lunar-day')).append(...CAL_DAY.map((t, i) => el('option', { value: String(i + 1), text: t })));
  fillLunarMonths();
  form.elements.birth_date.addEventListener('change', () => updateLunarReadout(form));
  form.elements.birth_date.addEventListener('input', () => updateLunarReadout(form));
  $('#lunar-year').addEventListener('change', () => fillLunarMonths($('#lunar-month').value));
  $('#lunar-toggle').addEventListener('click', async () => {
    const box = $('#lunar-input');
    box.hidden = !box.hidden;
    $('#lunar-toggle').textContent = box.hidden ? '用農曆輸入' : '收起農曆輸入';
    if (box.hidden || MOCK) return;
    const v = form.elements.birth_date.value;          // 已有國曆日期：先把對應的農曆帶進來，方便核對
    if (v) {
      try {
        const d = await lunarOf(v);
        $('#lunar-year').value = d.year;
        await fillLunarMonths(`${d.month}${d.leap ? 'L' : ''}`);
        $('#lunar-day').value = String(d.day);
      } catch { /* 換算失敗就讓使用者自己填 */ }
    }
  });
  $('#lunar-apply').addEventListener('click', async () => {
    const msg = $('#lunar-msg');
    msg.classList.remove('bad');
    if (MOCK) { msg.textContent = '離線示範版沒有農曆換算。'; return; }
    const year = Number($('#lunar-year').value), mv = $('#lunar-month').value, day = Number($('#lunar-day').value);
    if (!(year >= 1900 && year <= 2099)) { msg.textContent = '農曆年要填 1900–2099（民國年請加 1911）。'; msg.classList.add('bad'); return; }
    try {
      const d = await requestRaw(CAL_API.lunar, { method: 'POST', body: { year, month: parseInt(mv, 10), day, leap: mv.endsWith('L') } });
      form.elements.birth_date.value = d.solar;
      touch(form.elements.birth_date);
      msg.textContent = `已填入國曆 ${d.solar.replaceAll('-', '/')}（${d.text}）。`;
    } catch (e) { msg.textContent = explainError(e); msg.classList.add('bad'); }
  });
  updateLunarReadout(form);
}

/** 時辰一格一格跳：一天的順序是 早子、丑…亥、晚子；晚子和隔天的早子是同一個時辰，所以跳過 */
const SC_DAY = ['早子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥', '晚子'];
function stepShichen(form, dir) {
  const date = parseYmd(form.elements.birth_date.value);
  const sel = form.elements.shichen, t = form.elements.birth_time.value;
  if (!date) { notice('請先填出生日期。', 'error'); return; }
  if (sel.value) {
    let i = SC_DAY.indexOf(sel.value);
    if (dir > 0) { if (i === 12) { date.setDate(date.getDate() + 1); i = 1; } else i += 1; }        // 晚子的下一個是隔天丑時
    else if (i === 0) { date.setDate(date.getDate() - 1); i = 11; } else i -= 1;                    // 早子的上一個是前一天亥時
    setDateField(form, date);
    sel.value = SC_DAY[i];
    touch(sel);
    return;
  }
  if (t) {
    const [h, m] = t.split(':').map(Number);
    const dt = new Date(date.getFullYear(), date.getMonth(), date.getDate(), h, m + dir * 120);
    setDateField(form, dt);
    form.elements.birth_time.value = `${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
    touch(form.elements.birth_time);
    return;
  }
  notice('先填出生時間或選一個時辰，才能一格一格調。', 'error');
}

function setDateField(form, d) {
  if (d.getFullYear() < 1900 || d.getFullYear() > 2100) { notice('日期要在 1900–2100 年之間。', 'error'); return false; }
  const v = ymd(d);
  if (form.elements.birth_date.value !== v) { form.elements.birth_date.value = v; touch(form.elements.birth_date); }
  return true;
}

function stepDate(form, unit, dir) {
  const d = parseYmd(form.elements.birth_date.value);
  if (!d) { notice('請先填出生日期。', 'error'); return; }
  if (unit === 'd') d.setDate(d.getDate() + dir);
  else {                                               // 年、月：日子超過那個月的天數就停在月底（1/31 → 2/28）
    const day = d.getDate();
    d.setDate(1);
    if (unit === 'y') d.setFullYear(d.getFullYear() + dir); else d.setMonth(d.getMonth() + dir);
    d.setDate(Math.min(day, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
  }
  setDateField(form, d);
}

function setupTimeTools(form) {
  const box = $('#time-tools');
  if (!box) return;
  box.addEventListener('click', (e) => {
    const b = e.target.closest('[data-step]');
    if (!b) return;
    const k = b.dataset.step;
    const unit = k[0], dir = k.endsWith('-1') ? -1 : 1;
    if (unit === 'h') stepShichen(form, dir); else stepDate(form, unit, dir);
  });
}

// 四柱反查：月柱選項依年干（五虎遁）、時柱選項依日干（五鼠遁）縮小，少選錯
const jiazi = () => Array.from({ length: 60 }, (_, i) => TS_STEM[i % 10] + TS_BR[i % 12]);   // 用函式：TS_STEM 定義在檔案後面
function psMonths(yearStem) {
  const yin = (2 + 2 * (TS_STEM.indexOf(yearStem) % 5)) % 10;          // 寅月天干
  return Array.from({ length: 12 }, (_, k) => TS_STEM[(yin + k) % 10] + TS_BR[(2 + k) % 12]);
}
function psHours(dayStem) {
  const zi = (2 * (TS_STEM.indexOf(dayStem) % 5)) % 10;
  return Array.from({ length: 12 }, (_, k) => TS_STEM[(zi + k) % 10] + TS_BR[k]);
}
function psFill(sel, list, first) {
  const keep = sel.value;
  clear(sel).append(el('option', { value: '', text: first }), ...list.map((g) => el('option', { value: g, text: g })));
  if (list.includes(keep)) sel.value = keep;
}

function setupPillarSearch(form) {
  const box = $('#pillar-search');
  if (!box) return;
  const f = (k) => $(`[data-ps="${k}"]`, box);
  psFill(f('year'), jiazi(), '選年柱');
  psFill(f('month'), jiazi(), '選月柱');
  psFill(f('day'), jiazi(), '選日柱');
  psFill(f('hour'), jiazi(), '不知道');
  f('year').addEventListener('change', () => psFill(f('month'), f('year').value ? psMonths(f('year').value[0]) : jiazi(), '選月柱'));
  f('day').addEventListener('change', () => psFill(f('hour'), f('day').value ? psHours(f('day').value[0]) : jiazi(), '不知道'));
  $('#ps-btn').addEventListener('click', async () => {
    const out = clear($('#ps-result'));
    if (MOCK) { out.append(el('p', { class: 'bad', text: '離線示範版沒有四柱反查。' })); return; }
    const body = { year: f('year').value, month: f('month').value, day: f('day').value, hour: f('hour').value || null,
      start: Number(f('start').value) || 1900, end: Number(f('end').value) || 2100 };
    if (!body.year || !body.month || !body.day) { out.append(el('p', { class: 'bad', text: '年柱、月柱、日柱都要選；時柱可以不選。' })); return; }
    const btn = $('#ps-btn');
    btn.disabled = true;
    try {
      const r = await requestRaw(CAL_API.pillars, { method: 'POST', body });
      const hits = r.matches || [];
      out.append(el('p', { text: hits.length ? `${r.range[0]}–${r.range[1]} 年之間找到 ${hits.length} 個：` : `${r.range[0]}–${r.range[1]} 年之間沒有這組八字。` }));
      for (const m of hits) {
        out.append(el('div', { class: 'ps-hit' },
          el('b', { text: m.date.replaceAll('-', '/') }),
          el('span', { text: m.lunar }),
          el('span', { text: m.hour ? `${m.hour} ${m.time_range}` : m.time_range }),
          el('button', { type: 'button', class: 'btn small', text: '帶入', onclick: () => {
            form.elements.birth_date.value = m.date; touch(form.elements.birth_date);
            if (m.hour) {
              const br = m.hour[0];
              form.elements.birth_time.value = '';
              form.elements.shichen.value = br === '子' ? '早子' : br;
              touch(form.elements.shichen);
            }
            notice(`已帶入 ${m.date.replaceAll('-', '/')}${m.hour ? ` ${m.hour}` : '（時辰請自己補）'}；按「排盤」看盤。`, 'ok');
          } })));
      }
      for (const n of r.notes || []) out.append(el('small', { class: 'hint', text: n }));
    } catch (e) {
      out.append(el('p', { class: 'bad', text: explainError(e) }));
    } finally { btn.disabled = false; }
  });
}

// 時間校準（使用者 2027-01-01）：排盤後說明「你輸入的時間 → 日光節約 → 真太陽時 → 採用的時辰」，離時辰交界太近會提醒
const SC_RANGE = { 子: [23, 1], 丑: [1, 3], 寅: [3, 5], 卯: [5, 7], 辰: [7, 9], 巳: [9, 11], 午: [11, 13], 未: [13, 15], 申: [15, 17], 酉: [17, 19], 戌: [19, 21], 亥: [21, 23] };
const branchAt = (min) => TS_BR[Math.floor(((min + 60) % 1440) / 120)];
function renderTimeCal() {
  const area = $('#timecal-area');
  if (!area) return;
  clear(area);
  const birth = state.castBirth;
  if (!birth || !birth.birth_time) return;
  const bazi = state.charts.bazi, zw = state.charts.ziwei;
  const hourP = bazi && bazi.payload && (bazi.payload.pillars || []).find((p) => p.name === '時柱');
  const zwBr = zw && zw.payload && zw.payload.hour_branch;
  const steps = [];
  let warn = '';
  if (birth.shichen) {
    steps.push(`你選的是「${shichenName(birth.shichen)}」：直接照這個時辰排，不換算真太陽時、也不看日光節約時間。`);
  } else {
    const [h, m] = birth.birth_time.split(':').map(Number);
    let clock = h * 60 + m;
    steps.push(`你輸入：${birth.birth_date.replaceAll('-', '/')} ${birth.birth_time}${birth.place ? `（${birth.place}${birth.longitude != null ? `，經度 ${birth.longitude}` : ''}）` : (birth.longitude != null ? `（經度 ${birth.longitude}）` : '')}`);
    const dstBox = $('#birth-form').elements.dst;
    const dstYear = dstBox && !dstBox.closest('.dst-check').hidden;
    if (birth.dst_hours) { clock -= 60 * birth.dst_hours; steps.push(`日光節約時間：你勾了要扣，先減一小時 → ${pad2(Math.floor(((clock % 1440) + 1440) % 1440 / 60))}:${pad2(((clock % 60) + 60) % 60)}`); }
    else if (dstYear) steps.push('日光節約時間：這一年有實施，照本站預設不扣（照證件時間排）。');
    let used = clock, usedWord = '手錶時間';
    const tst = bazi && bazi.payload && bazi.payload.true_solar_time;
    if (tst) {
      const cm = bazi.payload.solar_correction_min;
      const [th, tm] = tst.split(':').map(Number);
      used = th * 60 + tm; usedWord = '真太陽時';
      steps.push(`真太陽時：依出生地經度與當天的均時差修正${cm != null ? ` ${cm > 0 ? '+' : ''}${Math.round(cm)} 分` : ''} → ${tst}`);
    } else {
      steps.push('真太陽時：沒有換算（流派設定用手錶時間，或沒有出生地經度）。');
    }
    const br = branchAt(used);
    const [a, b] = SC_RANGE[br];
    const t = ((used % 1440) + 1440) % 1440;
    const toStart = ((t - a * 60) + 1440) % 1440, toEnd = ((b * 60 - t) + 1440) % 1440;
    const near = Math.min(toStart, toEnd);
    if (near <= 15) {
      const other = toStart <= toEnd ? TS_BR[(TS_BR.indexOf(br) + 11) % 12] : TS_BR[(TS_BR.indexOf(br) + 1) % 12];
      warn = `${usedWord} ${pad2(Math.floor(t / 60))}:${pad2(t % 60)} 離${br}時和${other}時的交界只差 ${near} 分鐘，出生時間只要差一點就會換時辰；建議用「驗證日誌」的比對時辰，或把${other}時也排來看。`;
    }
  }
  const picked = [];
  if (hourP) picked.push(`八字時柱 ${hourP.gz}（${hourP.branch}時）`);
  if (zwBr) picked.push(`紫微用${zwBr}時`);
  if (picked.length) steps.push(`採用：${picked.join('；')}${hourP && zwBr && hourP.branch !== zwBr ? '（兩邊不同：紫微和八字的時辰設定不一樣，可以到「進階：流派」核對真太陽時開關）' : ''}`);
  area.append(el('div', { class: 'card timecal-card' },
    el('h3', { text: '時間校準：時辰怎麼定出來的' }),
    el('ol', {}, steps.map((t) => el('li', { text: t }))),
    warn ? el('p', { class: 'warn', text: `⚠ ${warn}` }) : null));
}

// ------------------------------------------------------------------ 流派面板（進階）
/** schema（/api/schools）的兩組開關；沒載到就空物件，面板什麼都不畫 */
const schoolSchema = () => (state.school.meta && state.school.meta.schema) || {};
const schoolList = () => (state.school.meta && Array.isArray(state.school.meta.schools)) ? state.school.meta.schools : [];
const schoolEntry = (name) => schoolList().find((s) => s && s.name === name) || null;

/** 某流派的開關預設值：先用排盤回傳學到的設定（known），沒有就用 schema 的 default */
function schoolBase(name) {
  const schema = schoolSchema();
  const known = state.school.known[name] || {};
  const out = {};
  for (const sys of Object.keys(schema)) {
    out[sys] = {};
    for (const [key, sw] of Object.entries(schema[sys] || {})) {
      const k = known[sys] && known[sys][key];
      out[sys][key] = (k != null && sw && sw.options && k in sw.options) ? k : (sw && sw.default);
    }
  }
  return out;
}

/** 目前的開關值（流派預設 + 使用者覆寫） */
function schoolEffective() {
  const base = schoolBase(state.school.name);
  for (const sys of Object.keys(base)) Object.assign(base[sys], state.school.overrides[sys] || {});
  return base;
}

/** 所有 POST 共用：{school, overrides?}；overrides 只放使用者改過的開關 */
function schoolPayload() {
  const out = {};
  if (state.school.name) out.school = state.school.name;
  const ov = {};
  for (const [sys, map] of Object.entries(state.school.overrides || {})) if (map && Object.keys(map).length) ov[sys] = { ...map };
  if (Object.keys(ov).length) out.overrides = ov;
  return out;
}
const schoolOverrideCount = () => Object.values(state.school.overrides || {}).reduce((n, m) => n + Object.keys(m || {}).length, 0);

/** 畫面上要顯示的「目前選的流派」：{title, summary}（還沒排盤時用 /api/schools 的資料拼） */
function schoolCurrentInfo() {
  const s = schoolEntry(state.school.name) || { title: state.school.name || '課程預設' };
  const n = schoolOverrideCount();
  return { name: state.school.name, title: `${s.title || s.name}${n ? '（改 ' + n + ' 項）' : ''}`, summary: s.description || '' };
}

function saveSchoolPrefs() {
  try { localStorage.setItem(SCHOOL_STORE_KEY, JSON.stringify({ name: state.school.name, overrides: state.school.overrides, known: state.school.known })); } catch { /* 忽略 */ }
}
function loadSchoolPrefs() {
  try {
    const saved = JSON.parse(localStorage.getItem(SCHOOL_STORE_KEY) || 'null');
    if (!saved || typeof saved !== 'object') return;
    if (typeof saved.name === 'string') state.school.name = saved.name;
    if (saved.overrides && typeof saved.overrides === 'object') state.school.overrides = { bazi: {}, ziwei: {}, ...saved.overrides };
    if (saved.known && typeof saved.known === 'object') state.school.known = saved.known;
  } catch { /* 忽略 */ }
}

/** 四柱排列：主頁、合盤、報告頁共用同一個設定 */
function loadPillarOrder() {
  try { state.pillarOrder = localStorage.getItem(PILLAR_ORDER_KEY) === 'hdmy' ? 'hdmy' : 'ymdh'; } catch { /* 忽略 */ }
}
function setPillarOrder(order) {
  state.pillarOrder = order;
  try { localStorage.setItem(PILLAR_ORDER_KEY, order); } catch { /* 忽略 */ }
  renderChartArea();
  if (state.synastry) renderSynastry(state.synastry);
}

/** 流派或開關變了：命盤會不同 → 對話 session 作廢；提示重新排盤 */
function schoolChanged() {
  state.chat.sessionId = null;
  saveSchoolPrefs();
  renderSchoolBrief();
  const stale = $('#school-stale');
  if (stale) stale.hidden = !(state.charts.bazi || state.charts.ziwei);
  const reset = $('#school-reset');
  if (reset) reset.disabled = schoolOverrideCount() === 0;
  const panel = $('#school-panel');
  if (panel) panel.classList.toggle('customised', schoolOverrideCount() > 0 || state.school.name !== ((state.school.meta && state.school.meta.default) || 'default'));
}

function renderSchoolBrief() {
  const brief = $('#school-brief');
  if (!brief) return;
  const info = schoolCurrentInfo();
  brief.textContent = state.school.meta ? info.title : '';
  const entry = schoolEntry(state.school.name) || {};
  const desc = $('#school-desc'); const src = $('#school-source');
  if (desc) desc.textContent = entry.description || '';
  if (src) src.textContent = entry.source ? `出處：${entry.source}` : '';
}

/** 兩組開關（八字／紫微）：每個開關一個 select，選項文字用 schema.options；與流派預設不同的標成 changed */
function renderSchoolSwitches() {
  const box = $('#school-groups');
  if (!box) return;
  clear(box);
  const schema = schoolSchema();
  const base = schoolBase(state.school.name);
  const titles = { bazi: '八字', ziwei: '紫微' };
  titles.meihua = '梅花易數';
  titles.xiaoliuren = '小六壬';
  titles.liuren = '大六壬';                       // 12-7
  for (const sys of Object.keys(schema)) {
    const fields = Object.entries(schema[sys] || {}).filter(([, sw]) => sw && sw.options && typeof sw.options === 'object');
    if (!fields.length) continue;
    box.append(el('fieldset', { class: 'school-group' },
      el('legend', { text: titles[sys] || sys }),
      el('div', { class: 'school-grid' }, fields.map(([key, sw]) => {
        const ov = (state.school.overrides[sys] || {})[key];
        const cur = ov != null ? ov : base[sys][key];
        const sel = el('select', { dataset: { sys, key }, 'aria-label': `${titles[sys] || sys}・${(SWITCH_LABELS[sys] || {})[key] || key}` },
          Object.entries(sw.options).map(([val, label]) => el('option', { value: val, text: String(label) })));
        if (cur != null && cur in sw.options) sel.value = cur;
        sel.classList.toggle('changed', ov != null && ov !== base[sys][key]);
        sel.addEventListener('change', () => {
          const b = schoolBase(state.school.name)[sys][key];
          state.school.overrides[sys] ??= {};
          if (sel.value === b) delete state.school.overrides[sys][key]; else state.school.overrides[sys][key] = sel.value;
          sel.classList.toggle('changed', sel.value !== b);
          schoolChanged();
        });
        return el('label', { class: 'school-switch' },
          el('span', { class: 'sw-name', text: (SWITCH_LABELS[sys] || {})[key] || key, title: `${sys}.${key}` }), sel);
      }))));
  }
  const reset = $('#school-reset');
  if (reset) reset.disabled = schoolOverrideCount() === 0;
}

/** 排盤回傳的 chart.school.settings：沒被覆寫的開關就是該流派的真實預設，記起來（known） */
function learnSchool(chart) {
  const sc = chart && chart.school;
  if (!sc || !sc.settings || typeof sc.settings !== 'object') return;
  const name = String(sc.name || '').replace(/\+custom$/, '');
  if (!name || name !== state.school.name) return;
  const known = state.school.known[name] = state.school.known[name] || {};
  let changed = false;
  for (const [sys, map] of Object.entries(sc.settings)) {
    if (!map || typeof map !== 'object') continue;
    known[sys] = known[sys] || {};
    for (const [key, val] of Object.entries(map)) {
      if ((state.school.overrides[sys] || {})[key] != null) continue;   // 使用者改過的看不出流派預設
      if (known[sys][key] !== val) { known[sys][key] = val; changed = true; }
    }
  }
  if (changed) { saveSchoolPrefs(); renderSchoolSwitches(); }
}

function setupSchoolPanel() {
  const panel = $('#school-panel');
  const sel = $('#school-select');
  if (!panel || !sel) return;
  loadSchoolPrefs();
  const list = schoolList();
  const def = (state.school.meta && state.school.meta.default) || 'default';
  clear(sel).append(...list.map((s) => el('option', { value: s.name, text: s.title || s.name })));
  if (!list.length) { panel.hidden = true; return; }
  if (!schoolEntry(state.school.name)) { state.school.name = schoolEntry(def) ? def : list[0].name; state.school.overrides = { bazi: {}, ziwei: {} }; }
  sel.value = state.school.name;
  sel.addEventListener('change', () => {
    state.school.name = sel.value;
    state.school.overrides = { bazi: {}, ziwei: {} };
    renderSchoolSwitches();
    schoolChanged();
  });
  $('#school-reset').addEventListener('click', () => {
    state.school.overrides = { bazi: {}, ziwei: {} };
    renderSchoolSwitches();
    schoolChanged();
  });
  renderSchoolSwitches();
  renderSchoolBrief();
  if (schoolOverrideCount() || state.school.name !== def) panel.classList.add('customised');
}

async function loadSchools() {
  try {
    const meta = await request(API.schools);
    if (meta && Array.isArray(meta.schools)) state.school.meta = meta;
  } catch { /* 舊後端沒有 /api/schools：面板不顯示，請求也不帶流派 */ }
  if (!state.school.meta) { const p = $('#school-panel'); if (p) p.hidden = true; state.school.name = ''; return; }
  setupSchoolPanel();
}

// ------------------------------------------------------------------ AI 設定（自帶金鑰）
const llmBackendEntry = (name) => state.llm.backends.find((b) => b && b.name === (name ?? state.llm.backend)) || null;
/** 供應商短名：「Gemini（Google）」→「Gemini」 */
const llmShortLabel = (label) => String(label || '').replace(/[（(].*?[）)]/g, '').trim();
/** 自帶模式是否生效（面板有載到供應商清單且選了自帶） */
const llmActive = () => state.llm.mode === 'byok' && state.llm.backends.length > 0;
/** 自帶模式下金鑰是否齊全：需要金鑰的供應商要有金鑰；openai_compatible 不必 */
function llmReady() {
  const entry = llmBackendEntry();
  if (!entry) return false;
  return entry.needs_key === false || Boolean(state.llm.api_key);
}

/** 所有會叫 AI 的 POST 共用：自帶模式且金鑰齊全 → { llm: {backend, api_key, model, base_url, thinking} }；否則 {} */
function llmPayload() {
  if (!llmActive() || !llmReady()) return {};
  const entry = llmBackendEntry() || {};
  return { llm: {
    backend: state.llm.backend,
    api_key: state.llm.api_key || '',
    model: state.llm.model || entry.default_model || '',
    base_url: state.llm.backend === 'openai_compatible' ? (state.llm.base_url || entry.base_url || '') : '',
    thinking: state.llm.thinking || 'default',
  } };
}

/** 按解讀／對話前的守門：自帶模式但金鑰空白 → 不送請求，提示並展開面板 */
function llmGuard() {
  if (!llmActive() || llmReady()) return true;
  llmShowError('請先填金鑰並驗證。');
  notice('自帶金鑰模式：請先填金鑰並驗證。', 'error');
  const key = $('#llm-key'); if (key) key.focus();
  return false;
}

/** 面板內的紅字（400 bad_llm、金鑰空白等），同時展開面板 */
function llmShowError(message) {
  const panel = $('#llm-panel');
  const box = $('#llm-error');
  if (panel) { panel.hidden = false; panel.open = true; }
  if (box) { box.textContent = message || ''; box.hidden = !message; }
}

function saveLlmPrefs() {
  try {
    const s = state.llm;
    const out = { mode: s.mode, backend: s.backend, model: s.model, base_url: s.base_url, thinking: s.thinking, remember: s.remember, served: s.served, label: s.label, verified: s.verified };
    // 一併記下「存檔當時網站的預設模型」：下次載入時分得出模型是自己挑的、還是跟著預設
    const entry = llmBackendEntry();
    if (entry && entry.default_model) out.default_at_save = entry.default_model;
    if (s.remember) out.api_key = s.api_key;             // 勾「記住」才存金鑰
    localStorage.setItem(LLM_STORE_KEY, JSON.stringify(out));
  } catch { /* 忽略 */ }
}
/** 載入記住的設定；回傳存檔內容（給 followSiteDefault 判斷用），沒有就回 null */
function loadLlmPrefs() {
  try {
    const saved = JSON.parse(localStorage.getItem(LLM_STORE_KEY) || 'null');
    if (!saved || typeof saved !== 'object') return null;
    const s = state.llm;
    if (saved.mode === 'byok' || saved.mode === 'site') s.mode = saved.mode;
    for (const k of ['backend', 'model', 'base_url', 'thinking', 'served', 'label']) if (typeof saved[k] === 'string') s[k] = saved[k];
    if (typeof saved.remember === 'boolean') s.remember = saved.remember;
    if (s.remember && typeof saved.api_key === 'string') s.api_key = saved.api_key;
    s.verified = saved.verified === true && Boolean(s.api_key || !((llmBackendEntry() || {}).needs_key));
    return saved;
  } catch { return null; }
}

/**
 * 記住的模型＝當時的網站預設，而網站預設已經換了 → 改用新的預設（回傳新模型名，沒換就回 ''）。
 * 自己另外挑的模型（和當時預設不同）保留。舊存檔沒有 default_at_save：當成跟著預設，換一次。
 */
function followSiteDefault(saved) {
  if (!saved || typeof saved.model !== 'string' || !saved.model) return '';
  const entry = llmBackendEntry();
  const now = entry && entry.default_model;
  if (!now || saved.backend !== state.llm.backend || saved.model === now) return '';
  const was = typeof saved.default_at_save === 'string' ? saved.default_at_save : saved.model;
  if (saved.model !== was) return '';                  // 自己挑的，不動
  state.llm.model = now;
  state.llm.served = '';                               // 實際服務的模型要重新驗證才知道
  return now;
}
function clearLlmPrefs() {
  try { localStorage.removeItem(LLM_STORE_KEY); } catch { /* 忽略 */ }
}

/** 面板 summary 右側的狀態：「站台預設」或「自帶：Gemini・gemini-2.5-pro」 */
function llmBriefText() {
  if (!llmActive()) return '站台預設';
  const entry = llmBackendEntry() || {};
  const model = state.llm.model || entry.default_model || '';
  const month = spendTotals().month;
  return `自帶：${llmShortLabel(state.llm.label || entry.label || state.llm.backend)}${model ? '・' + model : ''}${llmReady() ? '' : '（未填金鑰）'}${month > 0 ? `・本月 ${fmtUsd(month)}` : ''}`;
}

// ------------------------------------------------------------------ 自帶金鑰花費（使用者 2026-12-18）
// 每次用自己的金鑰拿到回覆，就把那次的估計費用記在這個瀏覽器（不上傳），依日期與模型加總；
// 金額是程式用官方單價估的，實際以供應商的帳單為準。中途按停止的那次拿不到金額，不會記到。
const SPEND_KEY = 'bof.byokSpend';
const localDay = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
function cleanSpend(raw) {
  const out = { since: '', days: {} };
  if (!raw || typeof raw !== 'object') return out;
  if (typeof raw.since === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(raw.since)) out.since = raw.since;
  for (const [day, models] of Object.entries(raw.days && typeof raw.days === 'object' ? raw.days : {})) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !models || typeof models !== 'object') continue;
    for (const [model, v] of Object.entries(models)) {
      const usd = Number(v && v.usd); const n = Number(v && v.n);
      if (!Number.isFinite(usd) || usd <= 0) continue;
      (out.days[day] ||= {})[String(model).slice(0, 80)] = { usd, n: Number.isFinite(n) && n > 0 ? Math.round(n) : 1 };
    }
  }
  if (!out.since) { const first = Object.keys(out.days).sort()[0]; if (first) out.since = first; }
  return out;
}
function loadSpend() {
  try { return cleanSpend(JSON.parse(localStorage.getItem(SPEND_KEY) || 'null')); } catch { return cleanSpend(null); }
}
function saveSpend(s) {
  try { localStorage.setItem(SPEND_KEY, JSON.stringify(s)); return true; } catch { return false; }
}
/** 記一筆：llm 是請求帶的自帶金鑰設定，r 是回覆（有 cost_usd 才記） */
function recordSpend(llm, r) {
  if (!llm || !r || typeof r !== 'object' || r.backend === 'mock') return;
  const usd = Number(r.cost_usd);
  if (!Number.isFinite(usd) || usd <= 0) return;
  const s = loadSpend();
  const day = localDay();
  if (!s.since) s.since = day;
  const model = String(r.model || llm.model || llm.backend || '未知').slice(0, 80);
  const slot = ((s.days[day] ||= {})[model] ||= { usd: 0, n: 0 });
  slot.usd = Math.round((slot.usd + usd) * 1e6) / 1e6;
  slot.n += 1;
  saveSpend(s);
  refreshSpend();
}
/** 今天、本月、全部的合計，以及各模型（全部期間）的次數與金額 */
function spendTotals(s = loadSpend()) {
  const today = localDay(); const month = today.slice(0, 7);
  const t = { today: 0, month: 0, all: 0, count: 0, since: s.since, byModel: {} };
  for (const [day, models] of Object.entries(s.days)) {
    for (const [model, v] of Object.entries(models)) {
      t.all += v.usd; t.count += v.n;
      if (day === today) t.today += v.usd;
      if (day.slice(0, 7) === month) t.month += v.usd;
      const m = (t.byModel[model] ||= { usd: 0, n: 0 }); m.usd += v.usd; m.n += v.n;
    }
  }
  return t;
}
/** 匯入備份：同一天同一個模型取較大的那筆（同一台電腦重複匯入不會加倍） */
function mergeSpend(raw) {
  const inc = cleanSpend(raw); const cur = loadSpend();
  let changed = 0;
  for (const [day, models] of Object.entries(inc.days)) {
    for (const [model, v] of Object.entries(models)) {
      const old = (cur.days[day] || {})[model];
      if (!old || v.usd > old.usd) { (cur.days[day] ||= {})[model] = v; changed += 1; }
    }
  }
  if (inc.since && (!cur.since || inc.since < cur.since)) cur.since = inc.since;
  if (changed) { saveSpend(cur); refreshSpend(); }
  return changed;
}
/** 更新 AI 設定面板的摘要與花費區 */
function refreshSpend() {
  const brief = $('#llm-brief'); if (brief) brief.textContent = llmBriefText();
  const box = $('#llm-spend');
  if (!box) return;
  const t = spendTotals();
  const kv = (label, value) => el('div', {}, el('b', { text: label }), el('span', { text: value }));
  const models = Object.entries(t.byModel).sort((a, b) => b[1].usd - a[1].usd);
  append(clear(box),
    el('h4', { class: 'dtitle', text: '自帶金鑰已花費（估計）' }),
    t.count === 0 ? el('p', { class: 'hint', text: '還沒有用自己的金鑰花過錢；之後每次解讀、對話、問事的費用都會加總在這裡。' })
      : el('div', { class: 'kv usage-kv' },
        kv('今天', fmtUsd(t.today)), kv('本月', fmtUsd(t.month)),
        kv('累計', `${fmtUsd(t.all)}（${t.count} 次${t.since ? `，${t.since} 起` : ''}）`)),
    models.length > 0 && el('div', { class: 'tscroll' }, el('table', { class: 'dtable usage-table' },
      el('thead', {}, el('tr', {}, ['模型', '次數', '合計'].map((x) => el('th', { text: x })))),
      el('tbody', {}, models.map(([name, m]) => el('tr', {},
        el('td', { class: 'name', text: name }), el('td', { class: 'num', text: String(m.n) }), el('td', { class: 'num', text: fmtUsd(m.usd) })))))),
    el('div', { class: 'llm-actions' },
      t.count > 0 && el('button', { type: 'button', class: 'btn small', id: 'llm-spend-reset', text: '歸零',
        onclick: () => { if (confirm('要把自帶金鑰的花費紀錄歸零嗎？（不會影響金鑰與其他設定）')) { saveSpend({ since: '', days: {} }); refreshSpend(); notice('花費紀錄已歸零。', 'ok'); } } }),
      el('small', { class: 'hint', text: '只記在這個瀏覽器，用官方單價估算（思考的字數一併計入），台幣以 1 美元＝32 元固定換算；中途停止的那次不會記到。實際金額以供應商的帳單為準（Gemini 在 Google AI Studio 的「帳單」頁）。' })),
  );
}

/** 設定變了（模式／供應商／模型…）：對話 session 作廢、存檔、更新摘要與頁首狀態列 */
function llmChanged({ resetSession = true } = {}) {
  if (resetSession) state.chat.sessionId = null;
  saveLlmPrefs();
  refreshSpend();
  const panel = $('#llm-panel'); if (panel) panel.classList.toggle('customised', llmActive());
  renderAiStatus();
}

/** 模型 select：驗證後列出可用模型（id＋name＋context_window）；還沒驗證就只有目前選的／預設的那一個 */
function renderLlmModels() {
  const sel = $('#llm-model');
  if (!sel) return;
  const entry = llmBackendEntry() || {};
  const list = state.llm.models.length ? state.llm.models : [];
  const current = state.llm.model || entry.default_model || '';
  const opts = list.map((m) => ({ id: m.id, text: `${m.id}${m.name && m.name !== m.id ? '　' + m.name : ''}${m.context_window ? '　' + Number(m.context_window).toLocaleString('en-US') + ' ctx' : ''}` }));
  if (current && !opts.some((o) => o.id === current)) opts.unshift({ id: current, text: current });
  clear(sel).append(...opts.map((o) => el('option', { value: o.id, text: o.text })));
  if (current) sel.value = current;
  sel.disabled = opts.length === 0;
  const hint = $('#llm-model-hint');
  if (hint) hint.textContent = !list.length ? '按「驗證並載入模型」後會列出此金鑰可用的模型。'
    : state.llm.verified ? `此金鑰可用 ${list.length} 個模型。` : `此金鑰可用 ${list.length} 個模型，改選後請再按一次驗證。`;
}

/** 驗證狀態文字：✓ 金鑰有效・實際服務 xxx／紅字錯誤 */
function renderLlmStatus(text, kind) {
  const box = $('#llm-status');
  if (!box) return;
  box.textContent = text || '';
  box.className = `llm-status${kind ? ' ' + kind : ''}`;
}

/** 依目前供應商調整欄位：base_url 只在 openai_compatible 顯示；不需金鑰的供應商把金鑰欄標成選填 */
function renderLlmFields() {
  const entry = llmBackendEntry() || {};
  const baseField = $('#llm-base-field');
  if (baseField) baseField.hidden = state.llm.backend !== 'openai_compatible';
  const base = $('#llm-base');
  if (base) { base.value = state.llm.base_url || ''; base.placeholder = entry.base_url || 'http://localhost:11434/v1'; }
  const key = $('#llm-key');
  if (key) { key.value = state.llm.api_key || ''; key.placeholder = entry.needs_key === false ? '（此供應商可留空）' : 'sk-…'; }
  const byok = $('#llm-byok'); if (byok) byok.hidden = state.llm.mode !== 'byok';
  renderLlmModels();
  if (state.llm.verified && state.llm.served) renderLlmStatus(`✓ 金鑰有效・實際服務 ${state.llm.served}`, 'ok');
  else renderLlmStatus('', '');
}

/** 驗證並載入模型：POST /api/llm/models */
async function verifyLlm() {
  const btn = $('#llm-verify');
  const entry = llmBackendEntry();
  if (!entry) { renderLlmStatus('請先選供應商。', 'error'); return; }
  if (entry.needs_key !== false && !state.llm.api_key) { renderLlmStatus('請先填金鑰。', 'error'); const k = $('#llm-key'); if (k) k.focus(); return; }
  const body = { backend: state.llm.backend, api_key: state.llm.api_key || '' };
  if (state.llm.model) body.model = state.llm.model;
  if (state.llm.backend === 'openai_compatible') body.base_url = state.llm.base_url || entry.base_url || '';
  setBusy(btn, true, '驗證中…');
  renderLlmStatus('連線中…', '');
  llmShowError('');
  try {
    const r = await request(API.llmModels, { method: 'POST', body });
    if (!r || r.ok !== true) {
      state.llm.verified = false; state.llm.served = '';
      const models = r && Array.isArray(r.models) ? r.models.filter((m) => m && m.id) : [];
      if (models.length) {
        // 有拿到模型清單＝金鑰本身有效，只是選的模型不能用：保留清單讓使用者改選
        state.llm.models = models;
        if (r.label) state.llm.label = r.label;
        renderLlmModels();
        const bad = r.model || state.llm.model || entry.default_model || '';
        if (r.slow) renderLlmStatus(`⚠ 金鑰有效；模型 ${bad} 回應較慢，驗證等了 45 秒還沒完成。仍可直接去解讀試試（解讀最多等 120 秒），或改選其他模型。`, 'error');
        else renderLlmStatus(`✗ 金鑰有效，但模型 ${bad} 現在不能用（${r.error || '原因不明'}）。請從清單改選其他模型，再按一次驗證。`, 'error');
      } else {
        renderLlmStatus(`✗ ${(r && r.error) || '驗證失敗'}`, 'error');
      }
      llmChanged({ resetSession: false });
      return;
    }
    state.llm.models = Array.isArray(r.models) ? r.models.filter((m) => m && m.id) : [];
    state.llm.label = r.label || entry.label || '';
    state.llm.served = r.served || '';
    const pick = r.served || r.model || state.llm.model || entry.default_model || '';
    state.llm.model = pick;
    state.llm.verified = true;
    renderLlmModels();
    renderLlmStatus(`✓ 金鑰有效・實際服務 ${r.served || pick}`, 'ok');
    llmChanged();
  } catch (e) {
    state.llm.verified = false; state.llm.served = '';
    renderLlmStatus(`✗ ${explainError(e)}`, 'error');
    llmChanged({ resetSession: false });
  } finally {
    setBusy(btn, false);
  }
}

function setupLlmPanel() {
  const panel = $('#llm-panel');
  const backendSel = $('#llm-backend');
  if (!panel || !backendSel) return;
  const list = state.llm.backends;
  clear(backendSel).append(...list.map((b) => el('option', { value: b.name, text: b.label || b.name })));
  // 花費加總：一頁式報告分頁記的帳，回到主頁也看得到
  window.addEventListener('storage', (e) => { if (e.key === SPEND_KEY) refreshSpend(); });
  const saved = loadLlmPrefs();
  if (!llmBackendEntry()) { state.llm.backend = list[0].name; state.llm.model = ''; state.llm.models = []; state.llm.verified = false; state.llm.served = ''; }
  const newDefault = followSiteDefault(saved);
  if (newDefault && state.llm.mode === 'byok') notice(`網站預設模型已更新為 ${newDefault}，已自動改用（要用別的模型可在「AI 設定」改選）。`, 'ok');
  backendSel.value = state.llm.backend;
  const entry0 = llmBackendEntry() || {};
  if (!state.llm.model) state.llm.model = entry0.default_model || '';
  if (state.llm.backend === 'openai_compatible' && !state.llm.base_url) state.llm.base_url = entry0.base_url || '';
  // 思考深度
  const thinkSel = $('#llm-thinking');
  const thinkOpts = state.llm.thinkingOpts.length ? state.llm.thinkingOpts : ['default', 'off', 'low', 'high'];
  clear(thinkSel).append(...thinkOpts.map((t) => el('option', { value: t, text: THINKING_LABELS[t] || t })));
  if (!thinkOpts.includes(state.llm.thinking)) state.llm.thinking = thinkOpts[0];
  thinkSel.value = state.llm.thinking;
  // 模式
  $$('input[name=llm_mode]', panel).forEach((r) => {
    r.checked = r.value === state.llm.mode;
    r.addEventListener('change', () => {
      if (!r.checked) return;
      state.llm.mode = r.value;
      renderLlmFields();
      llmShowError('');
      llmChanged();
    });
  });
  // 供應商
  backendSel.addEventListener('change', () => {
    state.llm.backend = backendSel.value;
    const entry = llmBackendEntry() || {};
    state.llm.model = entry.default_model || '';
    state.llm.models = []; state.llm.verified = false; state.llm.served = ''; state.llm.label = entry.label || '';
    state.llm.base_url = state.llm.backend === 'openai_compatible' ? (entry.base_url || '') : '';
    renderLlmFields();
    llmShowError('');
    llmChanged();
  });
  // 金鑰（輸入即記，不等驗證；改了金鑰就要重新驗證）
  const keyInput = $('#llm-key');
  keyInput.addEventListener('input', () => {
    state.llm.api_key = keyInput.value.trim();
    if (state.llm.verified) { state.llm.verified = false; state.llm.served = ''; renderLlmStatus('金鑰已更改，請重新驗證。', ''); }
    llmChanged({ resetSession: false });
  });
  $('#llm-key-toggle').addEventListener('click', (e) => {
    const show = keyInput.type === 'password';
    keyInput.type = show ? 'text' : 'password';
    e.currentTarget.textContent = show ? '隱藏' : '顯示';
    e.currentTarget.setAttribute('aria-label', show ? '隱藏金鑰' : '顯示金鑰');
  });
  const baseInput = $('#llm-base');
  baseInput.addEventListener('input', () => { state.llm.base_url = baseInput.value.trim(); if (state.llm.verified) { state.llm.verified = false; state.llm.served = ''; renderLlmStatus('端點已更改，請重新驗證。', ''); } llmChanged({ resetSession: false }); });
  thinkSel.addEventListener('change', () => { state.llm.thinking = thinkSel.value; llmChanged(); });
  $('#llm-model').addEventListener('change', (e) => { state.llm.model = e.target.value; llmChanged(); });
  $('#llm-verify').addEventListener('click', verifyLlm);
  // 記住／清除
  const remember = $('#llm-remember');
  remember.checked = state.llm.remember;
  remember.addEventListener('change', () => { state.llm.remember = remember.checked; saveLlmPrefs(); });
  $('#llm-clear').addEventListener('click', () => {
    clearLlmPrefs();
    Object.assign(state.llm, { mode: 'site', backend: list[0].name, api_key: '', model: list[0].default_model || '', base_url: list[0].name === 'openai_compatible' ? (list[0].base_url || '') : '', thinking: thinkOpts[0], remember: true, models: [], served: '', label: '', verified: false });
    backendSel.value = state.llm.backend; thinkSel.value = state.llm.thinking; remember.checked = true;
    if (keyInput.type !== 'password') $('#llm-key-toggle').click();
    $$('input[name=llm_mode]', panel).forEach((r) => { r.checked = r.value === 'site'; });
    renderLlmFields();
    llmShowError('');
    llmChanged();
    clearLlmPrefs();                                   // llmChanged 會存一份預設，清掉讓下次載入乾淨
    notice('已清除自帶金鑰設定，改用站台的 AI。', 'ok');
  });
  renderLlmFields();
  llmChanged({ resetSession: false });
}

async function loadLlmBackends() {
  try {
    const meta = await request(API.llmBackends);
    if (meta && Array.isArray(meta.backends) && meta.backends.length) {
      state.llm.backends = meta.backends.filter((b) => b && b.name);
      state.llm.thinkingOpts = Array.isArray(meta.thinking) ? meta.thinking.filter((t) => typeof t === 'string') : [];
    }
  } catch { /* 舊後端沒有 /api/llm/backends：面板不顯示，請求也不帶 llm */ }
  if (!state.llm.backends.length) { const p = $('#llm-panel'); if (p) p.hidden = true; state.llm.mode = 'site'; return; }
  setupLlmPanel();
}

/** 紫微缺時辰：列十二時辰候選，點選後回填時間並重排 */
function renderCandidates(cands) {
  return el('div', { class: 'card' },
    el('h3', { text: '紫微需要出生時辰' }),
    el('p', { class: 'hint', text: '不硬猜。下面是十二個時辰各自的命宮主星，請用你的個性對照；點一個就把時間填回去重新排盤。' }),
    el('div', { class: 'candidates' }, cands.map((c) => el('button', { type: 'button', class: 'candidate', onclick: () => pickCandidate(c) },
      el('div', {}, el('span', { class: 'hb', text: `${c.hour_branch}時` }), el('span', { class: 'clk', text: c.clock })),
      el('div', { class: 'stars', text: (c.life_major || []).join('、') }),
      el('div', { class: 'fc', text: `命宮${c.life_branch || ''}${c.five_class ? '・' + c.five_class : ''}` }),
    ))),
  );
}

function pickCandidate(c) {
  const start = (c.clock || '').split(/[–-]/)[0].trim();   // "23:00–01:00" → 23:00
  const hh = start.slice(0, 2);
  const form = $('#birth-form');
  form.elements.birth_time.value = `${hh}:30`;
  $('#birth-panel').open = true;
  form.requestSubmit();
}

// ------------------------------------------------------------------ 排盤：流程
// ------------------------------------------------------------------ 今日卡片（使用者 2027-01-01：照目前排盤的人；問句標題仿參考網站）
const todayState = { day: 'today', date: null, cache: new Map(), ai: new Map() };
const addDays = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return localDay(d); };
function todayWord(date) {
  if (date === localDay()) return '今天';
  if (date === addDays(1)) return '明天';
  return `${Number(date.slice(5, 7))}/${Number(date.slice(8, 10))}`;
}
const todayKey = (date) => `${state.castKey}|${date}`;
/** 星曜特性「巨門化祿（言語溝通…）＝靠溝通談成…」→ 白話後半段；星名放括號小字 */
// 幾點做什麼比較好（使用者 2027-01-02 同意）：最適合的時辰放最上面，今天另外標出現在的時辰；全部 13 段可展開
const hoursCache = new Map();
function fetchHours(birth, date) {
  const key = `${JSON.stringify(serverBirth(birth))}|${date}|${JSON.stringify(schoolPayload())}`;
  if (!hoursCache.has(key)) hoursCache.set(key, request('/api/today/hours', { method: 'POST', body: { birth: serverBirth(birth), date, ...schoolPayload() } })
    .catch((e) => { hoursCache.delete(key); throw e; }));
  return hoursCache.get(key);
}
function nowSlotName() {
  const h = new Date().getHours();
  return h === 0 ? '早子時' : h === 23 ? '晚子時' : `${'子丑寅卯辰巳午未申酉戌亥'[Math.floor((h + 1) / 2)]}時`;
}
function hoursBlock(r, date) {
  const isToday = date === localDay();
  const now = isToday ? nowSlotName() : null;
  const line = (h, tag) => el('li', { class: `hour-row${h.name === now ? ' now' : ''}` },
    tag && el('span', { class: 'hour-tag', text: tag }),
    el('b', { text: `${h.name} ${h.range}` }), ' ',
    el('span', { class: `today-grade g-${h.grade}`, text: h.grade }),
    h.good && el('span', { class: 'hour-good' }, `　適合：${h.good.area}${h.good.trait ? `（${h.good.trait}）` : ''}`),
    h.bad && el('span', { class: 'hour-bad' }, `　留意：${h.bad.area}${h.bad.trait ? `（${h.bad.trait}）` : ''}`),
    el('small', { class: 'hint' }, `　依據：${h.gz}時・${(h.why || []).join('、')}${h.good ? `・${h.good.star}${h.good.hua}` : ''}${h.bad ? `・${h.bad.star}${h.bad.hua}` : ''}`));
  const by = (n) => r.hours.find((h) => h.name === n);
  const top = [];
  if (now && by(now)) top.push(line(by(now), '現在'));
  for (const n of r.best || []) if (n !== now) top.push(line(by(n), '推薦'));
  return el('div', { class: 'hours-block' },
    (r.best || []).length ? null : el('p', { class: 'hint', text: '這天沒有特別順的時辰，重要的事挑「平」的時段、避開「要留意」的就好。' }),
    top.length ? el('ul', { class: 'hours-list' }, top) : null,
    el('details', { class: 'hours-all' }, el('summary', { text: '看全部 13 個時段' }), el('ul', { class: 'hours-list' }, r.hours.map((h) => line(h)))),
    r.ziwei_error && el('p', { class: 'hint', text: `${r.ziwei_error}，所以只有順不順，沒有「適合、留意」。` }),
    el('p', { class: 'hint', text: r.note }));
}

// 今日卡片色塊（使用者 2027-01-02 同意的改版）：大圓章、宜忌色塊、時辰圈
const TODAY_VERDICT = {
  較順: { seal: '順', cls: 'good', text: '今天整體比較順' },
  平: { seal: '平', cls: 'mid', text: '今天平平，照自己的步調' },
  要留意: { seal: '留意', cls: 'bad', text: '今天多留意，步調放慢' },
};
const TODAY_ICON = { 命宮: '🧭', 兄弟宮: '🤝', 夫妻宮: '❤️', 子女宮: '🌱', 財帛宮: '💰', 疾厄宮: '🩺', 遷移宮: '🚶', 交友宮: '👥', 官祿宮: '💼', 田宅宮: '🏠', 福德宮: '☕', 父母宮: '📄' };
const HOUR_GRADE = { 較順: { label: '吉', cls: 'good' }, 平: { label: '中', cls: 'mid' }, 要留意: { label: '避', cls: 'bad' } };
const HOUR_SHORT = { 命宮: '自己', 兄弟宮: '朋友', 夫妻宮: '感情', 子女宮: '孩子', 財帛宮: '錢', 疾厄宮: '身體', 遷移宮: '出門', 交友宮: '人際', 官祿宮: '工作', 田宅宮: '家裡', 福德宮: '心情', 父母宮: '文書' };
const HOUR_SHORT_CO = { 命宮: '公司', 兄弟宮: '合夥', 夫妻宮: '客戶', 子女宮: '投資', 財帛宮: '現金', 疾厄宮: '營運', 遷移宮: '市場', 交友宮: '員工', 官祿宮: '業務', 田宅宮: '資產', 福德宮: '心態', 父母宮: '文書' };
// 時辰圈位置（4×4 外圈，順時針）：上排巳午未申、右邊酉戌、下排亥子丑寅（由右到左）、左邊卯辰
const RING_POS = { 巳: [1, 1], 午: [1, 2], 未: [1, 3], 申: [1, 4], 酉: [2, 4], 戌: [3, 4], 亥: [4, 4], 子: [4, 3], 丑: [4, 2], 寅: [4, 1], 卯: [3, 1], 辰: [2, 1] };

/** 時辰圈：12 格（子時格顯示早子，點開連晚子一起列），中間日期；點一格下面顯示細節 */
function hoursRing(r, date, d, company) {
  const short = company ? HOUR_SHORT_CO : HOUR_SHORT;
  const isToday = date === localDay();
  const now = isToday ? nowSlotName() : null;
  const by = (n) => r.hours.find((h) => h.name === n);
  const detail = el('div', { class: 'ring-detail' });
  const lineOf = (h) => {
    const H = HOUR_GRADE[h.grade] || { label: h.grade, cls: 'mid' };
    return el('p', {}, el('b', { text: `${h.name} ${h.range}　` }), el('span', { class: `hg-${H.cls}`, text: H.label }),
      h.good && el('span', {}, `　宜：${h.good.area}${h.good.trait ? `（${h.good.trait}）` : ''}`),
      h.bad && el('span', {}, `　留意：${h.bad.area}${h.bad.trait ? `（${h.bad.trait}）` : ''}`),
      !h.good && !h.bad && el('span', { class: 'hint', text: h.grade === '要留意' ? '　重要的事避開這個時段' : '　照平常做事' }));
  };
  const cells = [];
  const pickCell = (b, br) => {
    cells.forEach((c) => c.classList.toggle('sel', c === b));
    const list = br === '子' ? [by('早子時'), by('晚子時')].filter(Boolean) : [by(`${br}時`)].filter(Boolean);
    clear(detail).append(...list.map(lineOf));
  };
  const grid = el('div', { class: 'ring' });
  for (const [br, [row, col]] of Object.entries(RING_POS)) {
    const h = br === '子' ? by('早子時') : by(`${br}時`);
    if (!h) continue;
    const H = HOUR_GRADE[h.grade] || { label: h.grade, cls: 'mid' };
    const word = h.good ? `宜${short[h.good.palace] || ''}` : h.bad ? `忌${short[h.bad.palace] || ''}` : '';
    const isNow = now && (now === h.name || (br === '子' && now === '晚子時'));
    const b = el('button', { type: 'button', class: `ring-cell hc-${H.cls}${isNow ? ' now' : ''}`, style: `grid-row:${row};grid-column:${col}`,
      title: `${h.name} ${h.range}` },
      el('span', { class: 'ring-name', text: br === '子' ? '子' : br }), el('span', { class: 'ring-grade', text: H.label }),
      word && el('span', { class: 'ring-word', text: word }), isNow && el('span', { class: 'ring-now', text: '現在' }));
    b.addEventListener('click', () => pickCell(b, br));
    cells.push(b);
    grid.append(b);
  }
  const [, mm, dd] = date.split('-').map(Number);
  grid.append(el('div', { class: 'ring-center' }, el('b', { text: String(dd) }), el('span', { text: `${mm} 月・週${WEEK_ZH[new Date(date + 'T00:00').getDay()]}` }),
    el('small', { text: (d.lunar || '').replace(/^.*?年/, '') })));
  const best = (r.best || []).map(by).filter(Boolean);
  const out = el('div', { class: 'ring-wrap' },
    el('div', { class: 'ring-legend' }, el('span', { class: 'hc-good', text: '吉' }), el('span', { class: 'hc-mid', text: '中' }), el('span', { class: 'hc-bad', text: '避' }),
      el('small', { class: 'hint', text: '點一格看細節' })),
    grid,
    el('p', { class: 'ring-best' }, best.length ? `推薦：${best.map((h) => `${h.name} ${h.range}`).join('、')}` : '這天沒有特別順的時辰，重要的事挑「中」的時段、避開「避」。'),
    detail);
  const first = cells.find((c) => c.classList.contains('now')) || (best[0] && cells.find((c) => c.title.startsWith(best[0].name)));
  if (first) first.click();
  if (r.ziwei_error) out.append(el('p', { class: 'hint', text: `${r.ziwei_error}，所以格子裡沒有「宜、忌」，只有吉中避。` }));
  return out;
}
const WEEK_ZH = '日一二三四五六';

const traitPlain = (it) => (it.trait && it.trait.includes('＝') ? it.trait.split('＝').slice(1).join('＝') : '');
/** 今日卡片的色塊（大圓章、宜忌、小方塊、時辰圈、看依據）；今日卡片與萬年曆「這天對某人」共用 */
function todayBlocks(body, d, birth, date, word, { dateLine = true } = {}) {
  const company = birth.kind === 'company';
  const bz = d.bazi || {};
  const zw = d.ziwei;
  if (dateLine) body.append(el('p', { class: 'hint today-date-line', text: `${d.date.replaceAll('-', '/')}・${d.lunar}` }));
  // A. 大圓章＋一句話（使用者 2027-01-02 同意的色塊改版：先給結論、術語收進「看依據」）
  const V = TODAY_VERDICT[bz.grade];
  if (V) {
    body.append(el('div', { class: `today-verdict v-${V.cls}` }, el('span', { class: 'today-seal', text: V.seal }),
      el('div', {}, el('b', { class: 'today-verdict-text', text: V.text.replace('今天', word) }),
        zw && el('div', { class: 'today-verdict-sub', text: `心思會放在：${zw.focus.area}` }))));
  }
  // B. 宜／忌色塊，C. 其他順的事
  if (zw) {
    const main = zw.good.find((g) => g.hua === '化祿') || zw.good[0];
    const rest = zw.good.filter((g) => g !== main);
    const tile = (cls, label, it, empty) => el('div', { class: `today-tile ${cls}` }, el('span', { class: 'today-tile-label', text: label }),
      it ? [el('b', { text: `${TODAY_ICON[it.palace] || ''} ${it.area}` }), traitPlain(it) && el('span', { text: traitPlain(it) })]
        : el('span', { class: 'hint', text: empty }));
    body.append(el('div', { class: 'today-tiles' },
      tile('yi', '宜', main, '沒有特別順的方面，照平常步調'),
      tile('ji', '忌', zw.bad, '沒有特別要避開的事')));
    if (rest.length) {
      body.append(el('div', { class: 'today-rows' }, rest.map((g) => el('div', { class: 'today-row' },
        el('span', { class: 'today-row-icon', text: TODAY_ICON[g.palace] || '•' }),
        el('div', {}, el('b', { text: g.area }), traitPlain(g) && el('span', { text: `：${traitPlain(g)}` }))))));
    }
  } else {
    body.append(el('p', { class: 'hint', text: `${d.ziwei_error || '紫微排不出來'}，所以只看八字的部分；補上出生時辰才看得到${word}的焦點、宜忌和時辰建議。` }));
  }
  // D. 三個小方塊
  const nowTile = el('div', { class: 'today-mini' }, el('small', { text: '時辰' }), el('b', { text: '計算中…' }));
  const minis = el('div', { class: 'today-minis' });
  if (bz.color && bz.color.length) {
    minis.append(el('div', { class: 'today-mini' }, el('span', { class: 'today-swatches' }, bz.color.map((c) => el('i', { class: `sw sw-${c.element}` }))),
      el('b', { text: bz.color.map((c) => c.colors).join('；') }), el('small', { text: '穿搭顏色' })),
    el('div', { class: 'today-mini' }, el('b', { text: bz.color.map((c) => c.element).join('、') }), el('small', { text: '用神五行' })));
  }
  minis.append(nowTile);
  body.append(minis);
  // E. 時辰圈
  const ringBox = el('div', { class: 'today-q today-hours' }, el('h4', { text: `${word}幾點做什麼比較好？` }), el('p', { class: 'hint', text: '計算中…' }));
  body.append(ringBox);
  // F. 看依據（術語都在這裡）
  const basis = el('details', { class: 'today-basis' }, el('summary', { text: '看依據（星名、八字加減分、13 個時段詳細）' }),
    bz.grade && el('p', {}, el('b', { text: `八字流日：${bz.grade}` }), el('small', { class: 'hint', text: `　${(bz.why || []).join('、')}` })),
    zw && el('p', {}, el('b', { text: '紫微流日：' }), `命宮落在本命${zw.focus.palace}`,
      el('small', { class: 'hint', text: `　${[...zw.good, ...(zw.bad ? [zw.bad] : [])].map((g) => `${g.star}${g.hua}→${g.palace}`).join('、')}` })),
    bz.yongshen && el('p', { class: 'hint', text: `用神：${bz.yongshen}` }));
  const hoursDetail = el('div', {});
  basis.append(hoursDetail);
  fetchHours(birth, date).then((r) => {
    clear(ringBox).append(el('h4', { text: `${word}幾點做什麼比較好？` }), hoursRing(r, date, d, company));
    clear(hoursDetail).append(el('h4', { class: 'dtitle', text: '13 個時段詳細' }), hoursBlock(r, date));
    const isToday = date === localDay();
    const cur = isToday && r.hours.find((h) => h.name === nowSlotName());
    const H = cur && HOUR_GRADE[cur.grade];
    clear(nowTile).append(el('small', { text: isToday ? `現在・${cur ? cur.name : ''}` : '推薦時辰' }),
      isToday && H ? el('b', { class: `hg-${H.cls}`, text: H.label }) : el('b', { text: `${(r.best || []).length} 個` }));
  }).catch((e) => { clear(ringBox).append(el('p', { class: 'hint', text: explainError(e) })); clear(nowTile); });
  body.append(basis);
}

function renderToday() {
  const area = $('#today-area');
  if (!area) return;
  clear(area);
  const birth = state.castBirth;
  if (!birth || !state.charts.bazi) return;
  const date = todayState.date || localDay();
  const word = todayWord(date);
  const card = el('div', { class: 'card today-card' });
  const head = el('div', { class: 'today-head' });
  head.append(el('h3', { text: `${birth.name || (birth.kind === 'company' ? '公司' : '命主')}的${word}運勢` }));
  const seg = el('div', { class: 'seg today-seg' });
  for (const [k, label, d] of [['today', '今天', localDay()], ['tomorrow', '明天', addDays(1)]]) {
    const b = el('button', { type: 'button', class: `seg-btn${date === d ? ' active' : ''}`, text: label });
    b.addEventListener('click', () => { todayState.date = d; renderToday(); });
    seg.append(b);
  }
  const pick = el('input', { type: 'date', class: 'today-date', value: date, 'aria-label': '選日期' });
  pick.addEventListener('change', () => { if (pick.value) { todayState.date = pick.value; renderToday(); } });
  seg.append(pick);
  head.append(seg);
  card.append(head);
  const body = el('div', { class: 'today-body' });
  card.append(body);
  area.append(card);
  const key = todayKey(date);
  const show = (d) => {
    clear(body);
    todayBlocks(body, d, birth, date, word);
    // AI 白話（選用）
    const aiBox = el('div', { class: 'today-ai' });
    const cached = todayState.ai.get(key);
    if (cached) aiBox.append(el('p', { class: 'today-ai-text', text: cached }));
    else {
      const btn = el('button', { type: 'button', class: 'btn small', text: '請 AI 寫成一段白話（用自己的金鑰，約不到 1 元）' });
      btn.addEventListener('click', async () => {
        setBusy(btn, true, 'AI 寫作中…');
        try {
          const r = await request(API.todayAi, { method: 'POST', body: { birth: serverBirth(birth), date, day_word: word, ...schoolPayload(), ...llmPayload() } });
          todayState.ai.set(key, r.text);
          if (todayKey(todayState.date || localDay()) === key) show(d);
        } catch (e) { notice(explainError(e), 'error'); setBusy(btn, false); }
      });
      aiBox.append(btn);
    }
    body.append(aiBox);
  };
  const hit = todayState.cache.get(key);
  if (hit) { show(hit); return; }
  body.append(el('p', { class: 'hint', text: '計算中…' }));
  request(API.today, { method: 'POST', body: { birth: serverBirth(birth), date, ...schoolPayload() } })
    .then((d) => { todayState.cache.set(key, d); if (todayKey(todayState.date || localDay()) === key) show(d); })
    .catch((e) => { clear(body).append(el('p', { class: 'hint', text: explainError(e) })); });
}

// ------------------------------------------------------------------ 犯太歲（使用者 2027-01-01 審定：立春換年，說明文字照草稿）
const TS_BR = '子丑寅卯辰巳午未申酉戌亥', TS_STEM = '甲乙丙丁戊己庚辛壬癸';
const TS_ANIMAL = { 子: '鼠', 丑: '牛', 寅: '虎', 卯: '兔', 辰: '龍', 巳: '蛇', 午: '馬', 未: '羊', 申: '猴', 酉: '雞', 戌: '狗', 亥: '豬' };
const TS_TEXT = {
  值: '這一年自己的決定影響最大，心情容易起伏、做事容易衝動或反覆。適合把根基打穩，大決定多想一次再做。',
  沖: '變動最大的一年，常見搬家、換工作、職務調動、人際衝突，也要多注意交通和意外。與其被動被推著走，不如主動安排變化。',
  刑: '是非、摩擦、文件合約出錯、小傷小病多，也容易自己跟自己過不去。簽約、開車、說話都要多小心。',
  害: '暗中扯後腿的人事多，容易被誤會、被背後議論，合作要留紀錄、少說閒話。身體偏向小毛病拖著不好。',
  破: '計畫容易被打亂、錢容易破，關係容易出現裂痕。花大錢、借錢、作保要特別謹慎。',
};
const TS_NONE = '這一年太歲對你影響不大，照自己的盤看就好。';
const TS_FOOT = '犯太歲是生肖層面的通論，同一個生肖的人很多，準度不如看自己的整張盤；傳統上會在年初安太歲求心安。';
const TS_HAI = ['子未', '丑午', '寅巳', '卯辰', '申亥', '酉戌'], TS_PO = ['子酉', '丑辰', '寅亥', '卯午', '巳申', '未戌'];
const tsPair = (list, a, b) => list.some((x) => x === a + b || x === b + a);
/** 21 世紀立春是 2 月幾日（通用公式，到日為止） */
const lichunDay = (y) => Math.floor((y % 100) * 0.2422 + 3.87) - Math.floor(((y % 100) - 1) / 4);
/** 今天屬於哪一個太歲年（立春換年） */
function taisuiYearNow(d = new Date()) {
  const y = d.getFullYear();
  return (d.getMonth() > 1 || (d.getMonth() === 1 && d.getDate() >= lichunDay(y))) ? y : y - 1;
}
const tsGz = (y) => TS_STEM[(y - 4) % 10] + TS_BR[(y - 4) % 12];
/** 生肖地支 p 在太歲年地支 t 犯了哪些：值、沖、刑、害、破（可以同時好幾種） */
function taisuiKinds(p, t) {
  const out = [];
  if (p === t) out.push('值');
  if (TS_BR.indexOf(p) === (TS_BR.indexOf(t) + 6) % 12) out.push('沖');
  const xing = (p === t && '辰午酉亥'.includes(p)) || tsPair(['子卯'], p, t)
    || (p !== t && '寅巳申'.includes(p) && '寅巳申'.includes(t)) || (p !== t && '丑戌未'.includes(p) && '丑戌未'.includes(t));
  if (xing) out.push('刑');
  if (tsPair(TS_HAI, p, t)) out.push('害');
  if (tsPair(TS_PO, p, t)) out.push('破');
  return out;
}
const tsYearLabel = (y) => `${y} ${tsGz(y)}${TS_ANIMAL[tsGz(y)[1]]}年（${y}/2/${lichunDay(y)} 立春起）`;
/** 一個生肖在某一年的結果；palaces 有給（紫微十二宮）就加上太歲落在哪一宮、沖到哪一宮 */
function taisuiBlock(p, y, palaces) {
  const t = tsGz(y)[1];
  const kinds = taisuiKinds(p, t);
  const box = el('div', { class: 'taisui-year' });
  box.append(el('h4', { text: `${tsYearLabel(y)}：${kinds.length ? kinds.map((k) => (k === '值' ? '值太歲（本命年）' : `${k}太歲`)).join('、') : '沒有犯太歲'}` }));
  if (kinds.length) for (const k of kinds) box.append(el('p', { text: `${k === '值' ? '值太歲' : k + '太歲'}：${TS_TEXT[k]}` }));
  else box.append(el('p', { text: TS_NONE }));
  if (palaces) {
    const at = (b) => palaces.find((x) => x.branch === b);
    const a = at(t), o = at(TS_BR[(TS_BR.indexOf(t) + 6) % 12]);
    const stars = (x) => ((x.major || []).length ? x.major.join('、') : '空宮');
    if (a && o) box.append(el('p', { class: 'hint', text: `太歲落在你盤上的本命${a.name}（${a.branch}，${stars(a)}），沖到本命${o.name}（${o.branch}，${stars(o)}）：這一年這兩方面的事最容易被牽動。` }));
  }
  return box;
}
function renderTaisui() {
  const area = $('#taisui-area');
  if (!area) return;
  clear(area);
  const card = el('div', { class: 'card taisui-card' });
  card.append(el('h3', { text: '犯太歲（以立春換年）' }));
  const y0 = taisuiYearNow();
  const bazi = state.charts.bazi, zw = state.charts.ziwei;
  const company = state.castBirth && state.castBirth.kind === 'company';
  const pillar = bazi && !company ? (bazi.facts || []).find((f) => f.id === 'bazi.pillar.year') : null;
  if (pillar && pillar.value) {
    const pLi = pillar.value[1];                                  // 八字年柱＝立春換年
    const lunar = zw && zw.payload && zw.payload.lunar;
    const pLu = lunar && lunar.year_gz ? lunar.year_gz[1] : pLi;  // 紫微農曆年＝春節換年
    const who = (state.castBirth && state.castBirth.name) || '命主';
    card.append(el('p', { class: 'taisui-who', text: pLu !== pLi
      ? `${who}生在立春和春節之間：照立春算屬${TS_ANIMAL[pLi]}，照農曆算屬${TS_ANIMAL[pLu]}，兩個都列出來。`
      : `${who}屬${TS_ANIMAL[pLi]}。` }));
    const palaces = zw && zw.payload && Array.isArray(zw.payload.palaces) ? zw.payload.palaces : null;
    for (const p of pLu !== pLi ? [pLi, pLu] : [pLi]) {
      if (pLu !== pLi) card.append(el('p', { class: 'taisui-sub', text: `屬${TS_ANIMAL[p]}的話：` }));
      for (const y of [y0, y0 + 1]) card.append(taisuiBlock(p, y, palaces));
    }
    if (!palaces) card.append(el('p', { class: 'hint', text: '有出生時辰排出紫微盤，才看得到太歲落在你盤上哪一宮。' }));
  } else {
    card.append(el('p', { class: 'hint', text: company ? '公司盤不看犯太歲；可以用下面的生肖按鈕查。' : '排盤後會自動列出這個人今年、明年有沒有犯太歲；也可以直接按下面的生肖查。' }));
  }
  // 生肖按鈕：不用排盤也能查
  const pick = el('div', { class: 'taisui-pick' });
  const result = el('div', { class: 'taisui-result' });
  for (const b of TS_BR) {
    const btn = el('button', { type: 'button', class: 'preset-q-btn', text: TS_ANIMAL[b] });
    btn.addEventListener('click', () => {
      $$('.taisui-pick .preset-q-btn', card).forEach((x) => x.classList.toggle('active', x === btn));
      clear(result).append(el('p', { class: 'taisui-sub', text: `屬${TS_ANIMAL[b]}：` }), taisuiBlock(b, y0, null), taisuiBlock(b, y0 + 1, null));
    });
    pick.append(btn);
  }
  card.append(el('p', { class: 'taisui-sub', text: '查其他生肖：' }), pick, result, el('p', { class: 'hint', text: TS_FOOT }));
  area.append(card);
}
function renderChartArea() {
  renderTimeCal();
  renderZwOverview();
  renderZwCards();
  renderToday();
  renderTaisui();
  const area = clear($('#chart-area'));
  const sys = state.chartSystem;
  const chart = state.charts[sys];
  if (state.companyOnly && !['bazi', 'ziwei'].includes(sys)) {   // 公司盤：八字、紫微照常顯示
    area.append(el('p', { class: 'empty', text: state.companyOnly }));
    $('#export-png').disabled = true; $('#print-chart').disabled = true; $('#copy-ai').disabled = true;
    return;
  }
  if (chart) area.append(sys === 'bazi' ? renderBazi(chart, { order: state.pillarOrder, onOrder: setPillarOrder, luckDate: luckDateCtx() }) : renderZiwei(chart, { luckDate: luckDateCtx() }));
  else if (sys === 'ziwei' && state.candidates) area.append(renderCandidates(state.candidates));
  else area.append(el('p', { class: 'empty', text: state.charts.bazi ? '尚無此系統的命盤。' : '填好出生資料後按「排盤」。' }));
  const has = Boolean(chart);
  $('#export-png').disabled = !has;
  $('#print-chart').disabled = !has;
  $('#copy-ai').disabled = !has;
}

// 複製給 AI 的文字（使用者 2027-01-01，參考網站的「提示詞」）：目前這張盤的所有程式事實整理成一段文字，
// 前面加本流派的重點規則；不含姓名和出生日期時間。使用者自己貼到外面的 AI，本站不送出、不花錢
const AI_COPY_RULES = {
  ziwei: [
    '亮度只論太陽、太陰，其他星不論廟旺。',
    '空宮借對宮主星；空宮裡有擎羊、陀羅、火星、鈴星或文昌、文曲就不借；運限的擎羊、陀羅落進空宮，那段時間也不借。',
    '運限每次只疊三層（例如本命＋大限＋流年，或大限＋流年＋流月）。',
    '吉凶看三方四正與四化，不只看單一宮。',
  ],
  bazi: ['年柱以立春換年、月柱以節氣換月。'],
};
function aiCopyText(chart, sys, yearFacts = null) {
  const birth = state.castBirth || {};
  const company = birth.kind === 'company';
  const sysZh = sys === 'bazi' ? '八字' : '紫微斗數';
  const head = [
    `以下是${company ? '一家公司' : '我'}的${sysZh}命盤資料，是程式照我的流派排好的。`,
    '請只根據這些資料回答，說出你根據哪幾條；不要自己重新排盤，資料沒有的就說看不出來。',
    '用白話回答，缺點直接說，不要用「一定」「絕對」這類字眼；健康只當提醒、不是診斷。',
    company ? '這是公司盤：宮位用公司的意思解讀。' : (birth.gender ? `性別：${birth.gender === 'male' ? '男' : '女'}。` : ''),
    ...(AI_COPY_RULES[sys] || []).map((r) => `流派規則：${r}`),
  ].filter(Boolean);
  const scope = sys === 'ziwei' ? zwCopyScope(chart) : null;
  if (scope) head.push(`這次只看：${scope.text}（運限每次只疊三層；其他年份、其他層的資料沒有附上）`);
  let facts = chart.facts || [];
  if (scope && scope.need) {               // 別年：本命事實用這張盤的，運限細項用 /api/ziwei/year 照那一年算的
    const ok = yearFacts && Array.isArray(yearFacts.facts);
    facts = facts.filter((f) => zwFactLayer(f).t === 'natal').concat(ok ? yearFacts.facts : []);
    if (!ok) head.push(`（${scope.need.year} 年的細項沒算出來${yearFacts && yearFacts.error ? `：${yearFacts.error}` : ''}，只附每層摘要）`);
  }
  const groups = new Map();
  for (const f of facts) {
    if (scope && !zwFactInScope(f, scope)) continue;
    if (!groups.has(f.group)) groups.set(f.group, []);
    groups.get(f.group).push(`- ${f.label}：${f.value}${f.note ? `（${f.note}）` : ''}`);
  }
  const body = [...groups].map(([g, lines]) => `【${g}】\n${lines.join('\n')}`).join('\n\n');
  const ov = sys === 'ziwei' ? overlayCopyText(chart) : '';
  return `${head.join('\n')}\n\n=== 命盤資料 ===\n${body}${ov ? `\n\n${ov}` : ''}\n\n=== 我的問題 ===\n（在這裡寫下你想問的事）`;
}
// 複製給 AI 只帶按到的三層（使用者 2027-01-02）：本命資料全附；運限資料照畫面上疊的層篩，
// 沒疊＝本命＋目前大限＋今年流年；別的大限、別年、流月流日組只留下方「目前畫面上疊的層」的摘要
/** 這筆事實屬於哪一層：natal 本命、dx 目前大限、year 某年（流年或小限）、month 流月清單 */
function zwFactLayer(f) {
  const id = String(f.id || '');
  if (/\.liuyue\./.test(id)) return { t: 'month' };
  const y = /(?:^|\.)(\d{4})(小限|流年)?(?:\.|$)/.exec(id) || (!id && /^(\d{4})/.exec(String(f.label || '')));
  if (y) return { t: 'year', year: y[1], xx: y[2] === '小限' || /^\d{4}\s*小限/.test(String(f.label || '')) };
  if (/\.daxian\.|\.大限\./.test(id)) return { t: 'dx' };
  return { t: 'natal' };
}
/** 這次複製要帶哪些運限事實：dx＝大限事實、year＋kind＝哪一年的流年或小限事實；need＝要另外算的別年 {year, dx} */
function zwCopyScope(chart) {
  const ov = typeof zwOverlayNow !== 'undefined' ? zwOverlayNow : null;
  const facts = chart.facts || [];
  const m = facts.map((f) => /^ziwei\.overlay\.(\d{4})\./.exec(String(f.id || ''))).find(Boolean);
  let y0 = m ? m[1] : null;
  if (!y0) { const f = facts.find((x) => /^ziwei\.liunian\.\d{4}$/.test(String(x.id || '')) && /今年/.test(`${x.value}${x.note || ''}`)); y0 = f ? f.id.slice(-4) : null; }
  const curDx = (((chart.payload || {}).luck || {}).daxian || []).find((d) => d.current);
  if (!ov) return { dx: true, year: y0, kind: '流年', text: `本命＋目前大限${curDx ? `（${curDx.palace || ''}${curDx.gz ? `・${curDx.gz}` : ''}）` : ''}${y0 ? `＋${y0} 流年` : ''}` };
  const names = ov.layers.map((L) => L.name);
  const none = { dx: false, year: null, text: ov.text };
  if (names.includes('流日')) {                                // 流年＋流月＋流日：沒有大限這層，附那一年流年的細項（使用者 2027-01-02）
    const ln = ov.layers.find((L) => L.name === '流年');
    if (!ln || ln.year == null) return none;
    if (String(ln.year) === String(y0)) return { dx: false, year: y0, kind: '流年', text: ov.text };
    return { dx: false, year: String(ln.year), kind: '流年', text: ov.text, need: { year: Number(ln.year), dx: null, date: ov.date } };
  }
  const dxL = ov.layers.find((L) => L.name === '大限');
  if (!dxL) return none;
  const dxOK = Boolean(curDx && dxL.life === curDx.branch);
  const yl = ov.layers.find((L) => L.name === '流年' || L.name === '小限');
  const kind = yl && yl.name === '小限' ? '小限' : '流年';
  if (!yl) return { dx: dxOK, year: null, kind, text: ov.text };  // 只疊大限
  if (yl.year == null) return { dx: dxOK, year: null, kind, text: ov.text };
  if (dxOK && String(yl.year) === String(y0)) return { dx: true, year: y0, kind, text: ov.text };
  return { dx: true, year: String(yl.year), kind, text: ov.text, need: { year: Number(yl.year), dx: dxL.life, date: ov.date || null } };
}
/** 別年的運限細項（POST /api/ziwei/year）：同一次排盤、同一年、同一個大限只算一次 */
const zwYearCache = new Map();
function zwYearFetch(need) {
  const key = `${state.castSeq}|${need.year}|${need.dx}|${need.date || ''}`;
  if (!zwYearCache.has(key)) {
    zwYearCache.set(key, request('/api/ziwei/year', { method: 'POST', body: { birth: serverBirth(state.castBirth), year: need.year, daxian_branch: need.dx, date: need.date || null, ...schoolPayload() } })
      .catch((e) => { zwYearCache.delete(key); return { error: explainError(e) }; }));
  }
  return zwYearCache.get(key);
}
document.addEventListener('zw-overlay', () => {    // 盤上一選別年，就先在背景算好，按複製時不用等
  const ch = state.charts.ziwei;
  if (MOCK || !ch || !state.castBirth) return;
  const sc = zwCopyScope(ch);
  if (sc.need) zwYearFetch(sc.need);
});
function zwFactInScope(f, scope) {
  const L = zwFactLayer(f);
  if (L.t === 'natal') return true;
  if (L.t === 'dx') return scope.dx;
  if (L.t === 'year') return Boolean(scope.year) && L.year === String(scope.year) && (scope.kind === '小限' ? L.xx : !L.xx);
  return false;
}
/** 命盤上目前疊的層（使用者 2027-01-02：複製給 AI 要帶疊宮）：每層命宮、四化落宮、流曜，都對回本命宮位 */
function overlayCopyText(chart) {
  const ov = typeof zwOverlayNow !== 'undefined' ? zwOverlayNow : null;
  const pals = (chart.payload && chart.payload.palaces) || [];
  if (!ov || !pals.length) return '';
  const natalAt = (br) => (pals.find((p) => p.branch === br) || {}).name || '';
  const starAt = (star) => (pals.find((p) => ['major', 'lucky', 'unlucky', 'other', 'minor'].some((k) => (p[k] || []).includes(star))) || {}).branch;
  const lines = [];
  for (const L of ov.layers) {
    lines.push(`- ${L.name}命宮在${L.life}＝本命${natalAt(L.life)}`);
    const hua = (L.sihua || []).map((s) => {
      const br = starAt(String(s).replace(/化[祿權科忌]$/, ''));
      return br ? `${s}入${L.name}${layerPalaceName(L.life, br)}＝本命${natalAt(br)}` : `${s}（盤上沒有這顆星）`;
    });
    if (hua.length) lines.push(`- ${L.name}四化：${hua.join('；')}`);
    const flow = Object.entries(L.flow || {}).map(([n, br]) => `${n}在${br}＝${L.name}${layerPalaceName(L.life, br)}＝本命${natalAt(br)}`);
    if (flow.length) lines.push(`- ${L.name}流曜：${flow.join('；')}`);
  }
  return `【目前畫面上疊的層】（我在命盤上選的：${ov.text}；照每次只疊三層，請優先看這幾層）\n${lines.join('\n')}`;
}
async function copyForAI() {
  const sys = state.chartSystem;
  const chart = state.charts[sys];
  if (!chart) { notice('請先排盤。', 'error'); return; }
  let yearFacts = null;
  if (sys === 'ziwei' && !MOCK) { const sc = zwCopyScope(chart); if (sc.need) yearFacts = await zwYearFetch(sc.need); }
  const text = aiCopyText(chart, sys, yearFacts);
  const box = $('#copy-ai-box');
  try {
    await navigator.clipboard.writeText(text);
    box.hidden = true;
    notice(`已複製${sys === 'bazi' ? '八字' : '紫微'}盤的文字（約 ${text.length} 字，不含姓名和生日${text.includes('【目前畫面上疊的層】') ? '，含目前疊的層' : ''}）。貼到 Gemini 後，把最後一行換成你的問題。`, 'ok');
  } catch {
    box.hidden = false;
    const ta = $('#copy-ai-text');
    ta.value = text; ta.focus(); ta.select();
    $('#copy-ai-hint').textContent = '瀏覽器不讓程式直接複製：文字已經全選，請自己按「複製」。不含姓名和生日。';
  }
}

// 萬年曆分頁（使用者 2027-01-01 同意的畫面規劃）：格子有國曆、農曆、日干支、節氣或節日、黃道／黑道；
// 選了名單裡的人，格子多一個點（八字流日綜合判定：較順／平／要留意），點開某天另列「這天對他」（今日卡片同一套）
const calTab = { y: null, m: null, person: '', sel: null, seq: 0 };
const calCache = new Map();
const calGet = (key, fn) => { if (!calCache.has(key)) calCache.set(key, fn().catch((e) => { calCache.delete(key); throw e; })); return calCache.get(key); };
const CAL_GRADE = { 較順: 'good', 平: 'mid', 要留意: 'bad' };
// 格子色塊（使用者 2027-01-02）：選了人，整格上色＋小字：綠＝吉（較順）、灰＝平、紅＝留意（要留意）
const CAL_GRADE_WORD = { 較順: '吉', 平: '平', 要留意: '留意' };

function openCalendarTab() {
  if (calTab.y == null) { const t = new Date(); calTab.y = t.getFullYear(); calTab.m = t.getMonth() + 1; calTab.sel = localDay(); }
  renderCalPersonSelect();
  renderCalendar();
}

function renderCalPersonSelect() {
  const sel = $('#cal-person');
  const list = loadProfiles();
  clear(sel).append(el('option', { value: '', text: '不看（只看通用黃曆）' }), ...list.map((p) => el('option', { value: p.id, text: p.name })));
  sel.value = list.some((p) => p.id === calTab.person) ? calTab.person : '';
  calTab.person = sel.value;
}

function calShift(n) {
  let m = calTab.m + n, y = calTab.y;
  if (m < 1) { m = 12; y -= 1; } else if (m > 12) { m = 1; y += 1; }
  if (y < 1901 || y > 2099) return;
  calTab.y = y; calTab.m = m;
  renderCalendar();
}

async function renderCalendar() {
  const grid = $('#cal-grid');
  $('#cal-month').value = `${calTab.y}-${pad2(calTab.m)}`;
  if (MOCK) { clear(grid).append(el('p', { class: 'empty', text: '離線示範版沒有萬年曆。' })); return; }
  const seq = ++calTab.seq;
  const p = calTab.person ? profileById(calTab.person) : null;
  let birth = null;
  if (p) { try { birth = await birthFromProfile(p); } catch { birth = null; } }
  $('#cal-legend').textContent = `格子：國曆日、農曆（初一寫月份）、日干支、節氣或節日；黃＝黃道、黑＝黑道（通用黃曆，人人一樣）。${p ? `格子顏色是這天對「${p.name}」順不順：綠＝吉、灰＝平、紅＝留意（八字流日，和今日卡片同一套）。` : ''}`;
  const key = `m|${calTab.y}-${calTab.m}|${calTab.person}|${JSON.stringify(schoolPayload())}`;
  let data;
  try {
    data = await calGet(key, () => request('/api/calendar/month', { method: 'POST', body: { year: calTab.y, month: calTab.m, ...(birth ? { birth: serverBirth(birth), ...schoolPayload() } : {}) } }));
  } catch (e) { if (seq === calTab.seq) clear(grid).append(el('p', { class: 'empty', text: explainError(e) })); return; }
  if (seq !== calTab.seq) return;
  const today = localDay();
  const cells = [...'一二三四五六日'].map((w) => el('div', { class: 'cal-head', text: w }));
  for (let i = 0; i < data.first_weekday; i++) cells.push(el('div', { class: 'cal-cell empty' }));
  for (const d of data.days) {
    const hd = d.huangdao === '黃道';
    cells.push(el('button', {
      type: 'button', class: `cal-cell${d.grade ? ` gc-${CAL_GRADE[d.grade] || 'mid'}` : ''}${d.date === today ? ' today' : ''}${d.date === calTab.sel ? ' sel' : ''}${d.weekday === '六' || d.weekday === '日' ? ' weekend' : ''}`,
      title: `${d.date}（${d.weekday}）${d.day_gz}日・${d.tianshen}${hd ? '黃道' : '黑道'}${d.grade ? `・對${p ? p.name : ''}：${d.grade}` : ''}`,
      'data-date': d.date,
      onclick: (e) => { calTab.sel = d.date; $$('#cal-grid .cal-cell.sel').forEach((x) => x.classList.remove('sel')); e.currentTarget.classList.add('sel'); renderCalDetail(d.date); },
    },
      el('span', { class: 'cal-top' }, el('b', { class: 'cal-day', text: String(d.day) }),
        el('span', { class: `cal-hd ${hd ? 'huang' : 'hei'}`, text: hd ? '黃' : '黑' }),
        d.grade && el('span', { class: `cal-gtag ${CAL_GRADE[d.grade] || 'mid'}`, text: CAL_GRADE_WORD[d.grade] || d.grade, 'aria-label': d.grade })),
      el('span', { class: `cal-lunar${d.lunar_day === 1 ? ' month' : ''}`, text: d.lunar_label }),
      el('span', { class: 'cal-gz', text: d.day_gz }),
      (d.term || d.festival) && el('span', { class: `cal-term${d.term ? ' jq' : ''}`, text: d.term || d.festival })));
  }
  clear(grid).append(...cells);
  const ym = `${calTab.y}-${pad2(calTab.m)}`;
  if (!(calTab.sel && calTab.sel.startsWith(ym))) calTab.sel = today.startsWith(ym) ? today : data.days[0].date;   // 換月：這個月有今天就選今天，否則選 1 號
  const selCell = $(`#cal-grid .cal-cell[data-date="${calTab.sel}"]`);
  if (selCell) selCell.classList.add('sel');
  renderCalDetail(calTab.sel);
  if ($('#cal-terms').open) renderCalTerms();
}

// 萬年曆點開某天：色塊版（使用者 2027-01-02）。黃道黑道大圓章、宜忌色塊、董公 7 事項色格、小方塊、十二時辰圈；
// 其餘黃曆與表格收進「看更多」；選了人，「這天對某人」用今日卡片同一套色塊（todayBlocks）
async function renderCalDetail(day) {
  const box = clear($('#cal-detail'));
  const seq = calTab.seq;
  box.append(el('p', { class: 'hint', text: '載入中…' }));
  let d;
  try { d = await calGet(`d|${day}`, () => request('/api/calendar/day', { method: 'POST', body: { date: day } })); }
  catch (e) { clear(box).append(el('p', { class: 'empty', text: explainError(e) })); return; }
  if (seq !== calTab.seq || calTab.sel !== day) return;
  const a = d.almanac || {};
  const huang = a.huangdao === '黃道';
  const [, mm, dd] = d.date.split('-').map(Number);
  const row = (k, v) => v && (Array.isArray(v) ? v.length : true) && el('div', { class: 'drow' }, el('b', { text: k }), el('span', {}, Array.isArray(v) ? v.join('、') : v));
  const list = (v) => (Array.isArray(v) && v.length ? v.join('、') : '—');
  const card = el('div', { class: 'card cal-day-card' },
    el('div', { class: 'cd-top' },
      el('span', { class: `cd-seal ${huang ? 'huang' : 'hei'}` }, el('b', { text: huang ? '黃道' : '黑道' }), el('small', { text: a.tianshen || '' })),
      el('div', { class: 'cd-main' },
        el('b', { class: 'cd-date', text: `${mm} 月 ${dd} 日（${d.weekday}）` }),
        el('span', { class: 'hint', text: `${d.lunar}` }),
        el('span', { class: 'hint', text: `${d.year_gz}年 ${d.month_gz}月 ${d.day_gz}日・屬${d.zodiac}（照立春）${a.year_zodiac && a.year_zodiac !== d.zodiac ? `／農曆年屬${a.year_zodiac}` : ''}` }))),
    (d.term || d.festival) && el('div', { class: 'zr-chips' },
      d.term && el('span', { class: 'zr-chip huang', text: `${d.term.name} ${d.term.time.slice(11)} 交節` }),
      d.festival && el('span', { class: 'zr-chip', text: d.festival })),
    d.term && el('p', { class: 'hint', text: d.term.note }),
    (d.xiong || []).length > 0 && el('div', { class: 'cd-xiong' }, el('b', { text: '大凶日' }),
      el('span', { text: `${d.xiong.map((x) => x.text).join('；')}。重要的事（嫁娶、搬家、動土、開張、簽約）一般避開這天。` })),
    el('div', { class: 'today-tiles' },
      el('div', { class: 'today-tile yi' }, el('span', { class: 'today-tile-label', text: '宜' }), el('span', { text: list(a.yi) })),
      el('div', { class: 'today-tile ji' }, el('span', { class: 'today-tile-label', text: '忌' }), el('span', { text: list(a.ji) }))),
    el('div', { class: 'today-minis' },
      el('div', { class: 'today-mini' }, el('b', { text: a.chong || '—' }), el('small', { text: `沖煞　${a.sha || ''}` })),
      el('div', { class: 'today-mini' }, el('b', { text: a.zhixing ? `${a.zhixing}日` : '—' }), el('small', { text: '建除' })),
      el('div', { class: 'today-mini' }, el('b', { text: a.xiu ? `${a.xiu}・${a.xiu_luck || ''}` : '—' }), el('small', { text: '星宿' }))),
    d.donggong && el('div', { class: 'cd-dg' },
      el('h4', { class: 'dtitle' }, '董公擇日', el('small', { class: 'hint', text: `（${d.donggong.basis.replace('董公・', '')}日）` })),
      el('div', { class: 'cd-dg-grid' }, d.donggong.items.map((it) => el('span', { class: `cd-dg-cell dg-${ZR_GRADE_CLASS[it.grade] || 'g4'}` },
        el('small', { text: it.label }), el('b', { text: it.grade === '未提' ? '沒提' : it.grade })))),
      d.donggong.note && el('p', { class: 'hint', text: d.donggong.note }),
      d.donggong.flag && el('p', { class: 'hint', text: `原文這條有疑問：${d.donggong.flag.text}（暫定：${d.donggong.flag.provisional}）` }),
      el('p', { class: 'hint' }, '要配合某人挑日子，請切到上方「挑日子」。')));
  // 十二時辰圈（通用黃曆：黃道金、黑道灰）
  const hrsBox = el('div', { class: 'today-q today-hours' }, el('h4', { text: '十二時辰（通用黃曆，人人一樣）' }), el('p', { class: 'hint', text: '載入中…' }));
  card.append(hrsBox);
  calGet(`h|${day}`, () => request('/api/calendar/hours', { method: 'POST', body: { date: day } })).then((r) => {
    if (calTab.sel !== day) return;
    clear(hrsBox).append(el('h4', { text: '十二時辰（通用黃曆，人人一樣）' }), almanacHoursRing(r, d));
  }).catch((e) => { clear(hrsBox).append(el('p', { class: 'empty', text: explainError(e) })); });
  card.append(el('details', { class: 'today-basis' }, el('summary', { text: '看更多黃曆（吉神凶煞、方位、胎神、彭祖）' }),
    el('div', { class: 'dkv almanac' },
      row('值神', `${a.tianshen}（${a.huangdao}）`), row('吉神', a.jishen), row('凶煞', a.xiongsha),
      row('方位', a.positions && Object.entries(a.positions).map(([k, v]) => `${k}${v}`).join('　')), row('胎神', a.taishen), row('彭祖', a.pengzu)),
    el('p', { class: 'hint', text: d.note })));
  clear(box).append(card);
  const p = calTab.person ? profileById(calTab.person) : null;
  if (!p) return;
  const mine = el('div', { class: 'cal-mine' }, el('h4', { class: 'dtitle', text: `這天對「${p.name}」` }), el('p', { class: 'hint', text: '計算中…' }));
  card.append(mine);
  try {
    const birth = await birthFromProfile(p);
    if (day < birth.birth_date) { clear(mine).append(el('h4', { class: 'dtitle', text: `這天對「${p.name}」` }), el('p', { class: 'hint', text: '這天在出生（成立）之前。' })); return; }
    const t = await calGet(`t|${p.id}|${day}|${JSON.stringify(schoolPayload())}`, () => request(API.today, { method: 'POST', body: { birth: serverBirth(birth), date: day, day_word: '這天', ...schoolPayload() } }));
    if (calTab.sel !== day) return;
    clear(mine).append(el('h4', { class: 'dtitle' }, `這天對「${p.name}」`, el('small', { class: 'hint', text: '（個人的，和今日卡片同一套）' })));
    todayBlocks(mine, t, { ...birth, name: p.name }, day, '這天', { dateLine: false });
  } catch (e) { clear(mine).append(el('p', { class: 'empty', text: explainError(e) })); }
}

/** 通用黃曆的十二時辰圈：黃道金色、黑道灰色；點一格看干支、值神、沖煞、宜忌（子時格顯示早子，點開連晚子）；完整表格摺疊 */
function almanacHoursRing(r, d) {
  const by = (n) => r.hours.find((h) => h.name === n || h.name === `${n}時`);
  const detail = el('div', { class: 'ring-detail' });
  const lineOf = (h) => el('p', {}, el('b', { text: `${h.name} ${h.range}　` }),
    el('span', { class: h.huangdao === '黃道' ? 'hg-huang' : 'hg-hei', text: `${h.tianshen}${h.huangdao}` }), `　${h.gz}・${h.chong} ${h.sha}`,
    el('br'), `宜：${h.yi.join('、') || '—'}`, el('br'), `忌：${h.ji.join('、') || '—'}`);
  const cells = [];
  const grid = el('div', { class: 'ring' });
  for (const [br, [row, col]] of Object.entries(RING_POS)) {
    const h = br === '子' ? (by('早子') || by('子')) : by(br);
    if (!h) continue;
    const huang = h.huangdao === '黃道';
    const b = el('button', { type: 'button', class: `ring-cell ${huang ? 'hc-huang' : 'hc-hei'}`, style: `grid-row:${row};grid-column:${col}`, title: `${h.name} ${h.range}` },
      el('span', { class: 'ring-name', text: br }), el('span', { class: 'ring-grade', text: huang ? '黃' : '黑' }), el('span', { class: 'ring-word', text: h.tianshen }));
    b.addEventListener('click', () => {
      cells.forEach((c) => c.classList.toggle('sel', c === b));
      const list = br === '子' ? [by('早子'), by('晚子')].filter(Boolean) : [h];
      clear(detail).append(...list.map(lineOf));
    });
    cells.push(b);
    grid.append(b);
  }
  const [, mm, dd] = d.date.split('-').map(Number);
  grid.append(el('div', { class: 'ring-center' }, el('b', { text: String(dd) }), el('span', { text: `${mm} 月・週${d.weekday}` }), el('small', { text: `${d.day_gz}日` })));
  if (d.date === localDay()) { const now = nowSlotName().replace('晚子', '早子').replace('時', ''); const c = cells.find((x) => x.title.startsWith(now)); if (c) { c.classList.add('now'); c.click(); } }
  const table = el('details', { class: 'cal-hours' }, el('summary', { text: '看全部時辰表格' }),
    el('div', { class: 'tscroll' }, el('table', { class: 'cal-hours-table' },
      el('thead', {}, el('tr', {}, ['時辰', '干支', '值神', '沖煞', '宜', '忌'].map((t) => el('th', { text: t })))),
      el('tbody', {}, r.hours.map((h) => el('tr', { class: h.huangdao === '黃道' ? 'huang' : 'hei' },
        el('td', {}, el('b', { text: h.name }), el('br'), el('small', { text: h.range })), el('td', { text: h.gz }),
        el('td', { text: `${h.tianshen}（${h.huangdao}）` }), el('td', { text: `${h.chong} ${h.sha}` }),
        el('td', { text: h.yi.join('、') || '—' }), el('td', { text: h.ji.join('、') || '—' })))))));
  return el('div', { class: 'ring-wrap' },
    el('div', { class: 'ring-legend' }, el('span', { class: 'hc-huang', text: '黃道' }), el('span', { class: 'hc-hei', text: '黑道' }), el('small', { class: 'hint', text: '點一格看宜忌' })),
    grid, detail, el('p', { class: 'hint', text: '晚子時（23 點後）黃曆算隔天的子時；時段是台灣時鐘時間。' }), table);
}

async function renderCalTerms() {
  const body = $('#cal-terms-body');
  const y = calTab.y;
  if (body.dataset.year === String(y)) return;
  clear(body).append(el('p', { class: 'hint', text: '載入中…' }));
  try {
    const r = await calGet(`terms|${y}`, () => request(`/api/calendar/terms?year=${y}`));
    body.dataset.year = String(y);
    clear(body).append(el('p', { class: 'hint', text: `${y} 年（台灣時間）。金色＝「節」：八字從這一刻換月；立春同時換年。出生在交節前後幾小時的人，月柱（或年柱）要看準確的出生時間。` }),
      el('table', { class: 'cal-terms-table' }, el('tbody', {}, r.terms.map((t) => el('tr', { class: t.jie ? 'jie' : '' },
        el('td', { text: t.name }), el('td', { text: t.time.slice(5).replace('-', '/') }), el('td', { text: t.note }))))));
  } catch (e) { clear(body).append(el('p', { class: 'empty', text: explainError(e) })); }
}

function setupCalendarTab() {
  $('#cal-prev').addEventListener('click', () => calShift(-1));
  $('#cal-next').addEventListener('click', () => calShift(1));
  $('#cal-today').addEventListener('click', () => { const t = new Date(); calTab.y = t.getFullYear(); calTab.m = t.getMonth() + 1; calTab.sel = localDay(); renderCalendar(); });
  $('#cal-month').addEventListener('change', () => {
    const m = /^(\d{4})-(\d{2})$/.exec($('#cal-month').value);
    if (m && +m[1] >= 1901 && +m[1] <= 2099) { calTab.y = +m[1]; calTab.m = +m[2]; renderCalendar(); }
  });
  $('#cal-person').addEventListener('change', () => { calTab.person = $('#cal-person').value; renderCalendar(); });
  $('#cal-terms').addEventListener('toggle', () => { if ($('#cal-terms').open) renderCalTerms(); });
  $('#cal-mode-seg').addEventListener('click', (e) => { const b = e.target.closest('[data-mode]'); if (b) setCalMode(b.dataset.mode); });
  setupZeri();
}

function setCalMode(mode) {
  $$('#cal-mode-seg .seg-btn').forEach((b) => b.classList.toggle('active', b.dataset.mode === mode));
  $('#cal-month-view').hidden = mode !== 'month';
  $('#cal-zeri-view').hidden = mode !== 'zeri';
  if (mode === 'zeri') renderZeriForm();
}

// ------------------------------------------------------------------ 挑日子（擇日，使用者 2027-01-02 同意的畫面規劃）
// 董公 7 事項＋簽約；主要當事人要是人，其他最多 4 位可含公司；分推薦／要留意／不建議三層，不湊總分。程式算、不叫 AI、姓名不送出。
const ZR_MAX_OTHERS = 4;
const ZR_GRADE_CLASS = { 大吉: 'g1', 上吉: 'g1', 吉: 'g2', 次吉: 'g3', 平: 'g4', 未提: 'g4', 不宜: 'g5' };
const ZR_ACT_HINT = {
  動土: '老師還會看房子的座向，這裡沒有算座向。', 起造: '老師還會看房子的座向，這裡沒有算座向。', 安葬: '老師還會看墓的座向，這裡沒有算座向。',
  簽約: '董公原文沒有簽約，只看黃道黑道、沖和主要當事人順不順。', 嫁娶: '主要當事人選新娘，新郎和雙方家長勾在下面。',
  開張: '主要當事人選負責人；公司可以勾在下面避沖。',
};
const zeriTab = { act: '', main: '', others: [], start: null, months: 1, seq: 0 };

function renderZeriForm() {
  const list = loadProfiles();
  const people = list.filter((p) => p.kind !== 'company');
  const main = $('#zr-main');
  clear(main).append(el('option', { value: '', text: people.length ? '請選人' : '名單裡還沒有人，請先在出生資料儲存' }), ...people.map((p) => el('option', { value: p.id, text: p.name })));
  main.value = people.some((p) => p.id === zeriTab.main) ? zeriTab.main : '';
  zeriTab.main = main.value;
  zeriTab.others = zeriTab.others.filter((id) => id !== zeriTab.main && list.some((p) => p.id === id));
  const box = clear($('#zr-others'));
  const others = list.filter((p) => p.id !== zeriTab.main);
  if (!others.length) box.append(el('span', { class: 'hint', text: '名單裡沒有其他人。' }));
  for (const p of others) {
    const cb = el('input', { type: 'checkbox', value: p.id, checked: zeriTab.others.includes(p.id) ? '' : null });
    cb.addEventListener('change', () => {
      if (cb.checked && zeriTab.others.length >= ZR_MAX_OTHERS) { cb.checked = false; notice(`最多勾 ${ZR_MAX_OTHERS} 位。`, 'error'); return; }
      zeriTab.others = cb.checked ? [...zeriTab.others, p.id] : zeriTab.others.filter((x) => x !== p.id);
    });
    box.append(el('label', { class: 'zr-other' }, cb, ` ${p.name}${p.kind === 'company' ? '（公司）' : ''}`));
  }
  if (!zeriTab.start) zeriTab.start = localDay();
  $('#zr-start').value = zeriTab.start;
  $('#zr-months').value = String(zeriTab.months);
  $$('#zr-acts .chip').forEach((b) => b.classList.toggle('active', b.dataset.act === zeriTab.act));
  $('#zr-act-hint').textContent = ZR_ACT_HINT[zeriTab.act] || '';
}

function setupZeri() {
  $('#zr-acts').addEventListener('click', (e) => {
    const b = e.target.closest('[data-act]');
    if (!b) return;
    zeriTab.act = b.dataset.act;
    $$('#zr-acts .chip').forEach((x) => x.classList.toggle('active', x === b));
    $('#zr-act-hint').textContent = ZR_ACT_HINT[zeriTab.act] || '';
  });
  $('#zr-main').addEventListener('change', () => { zeriTab.main = $('#zr-main').value; renderZeriForm(); });
  $('#zr-start').addEventListener('change', () => { zeriTab.start = $('#zr-start').value; });
  $('#zr-months').addEventListener('change', () => { zeriTab.months = Number($('#zr-months').value) || 1; });
  $('#zr-go').addEventListener('click', runZeri);
}

async function runZeri() {
  const out = $('#zr-result');
  const say = (t, cls = 'empty') => clear(out).append(el('p', { class: cls, text: t }));
  if (MOCK) return say('離線示範版沒有挑日子。');
  if (!zeriTab.act) return say('請先選要做什麼。');
  const mp = zeriTab.main ? profileById(zeriTab.main) : null;
  if (!mp) return say('請選主要當事人。');
  if (!zeriTab.start) return say('請選起日。');
  const btn = $('#zr-go');
  const seq = ++zeriTab.seq;
  const ops = zeriTab.others.map(profileById).filter(Boolean);
  setBusy(btn, true, '挑選中…');
  say('挑選中…', 'hint');
  try {
    const main = await birthFromProfile(mp);
    const others = await Promise.all(ops.map(birthFromProfile));
    const r = await request('/api/zeri/pick', { method: 'POST', body: {
      act: zeriTab.act, main: serverBirth(main), others: others.map(serverBirth), start: zeriTab.start, months: zeriTab.months, ...schoolPayload() } });
    if (seq !== zeriTab.seq) return;
    renderZeriResult(r, mp, ops);
  } catch (e) { if (seq === zeriTab.seq) say(explainError(e)); }
  finally { setBusy(btn, false); }
}

function zeriWho(c, mp, ops) { return c.who === 'main' ? mp.name : (ops[c.who] ? ops[c.who].name : '其他人'); }

// 色塊版（使用者 2027-01-02：挑日子也改成色塊）：三個數字色塊、色塊月曆（點一天看細節）、推薦卡片、要留意與不建議一行一條
const ZR_TIER = { recommend: { cls: 'good', label: '推薦' }, caution: { cls: 'mid', label: '要留意' }, avoid: { cls: 'bad', label: '不建議' } };
function zeriSealText(x, r) {
  if (r.act === '簽約') return x.huangdao === '黃道' ? '黃道' : '黑道';
  return x.donggong === '未提' ? '沒提' : x.donggong;
}
/** 色塊月曆格子的小字：推薦寫董公等第；要留意寫「留意」；不建議寫原因（大凶日名稱／不宜／沖） */
const XIONG_SHORT = { 歲破: '歲破', 月破: '月破', 四絕: '四絕', 四離: '四離', 楊公忌: '楊公', 正四廢: '四廢' };
function zeriCellWord(x, r) {
  if (x.tier === 'recommend') return zeriSealText(x, r);
  if (x.tier === 'caution') return '留意';
  if ((x.xiong || []).length) return XIONG_SHORT[x.xiong[0].kind] || '凶';
  return x.donggong === '不宜' ? '不宜' : '沖';
}
/** "17:00–18:59" → "17–19 點" */
const zeriHourRange = (rng) => { const m = /^(\d+):\d+[–-](\d+):(\d+)/.exec(rng); return m ? `${+m[1]}–${(+m[2] + (m[3] === '59' ? 1 : 0)) % 24 || 24} 點` : rng; };
function zeriWhy(x, mp, ops) {
  const whoOthers = x.clash_others.map((c) => `${zeriWho(c, mp, ops)}（${c.text}）`).join('、');
  return x.reasons.map((t) => (t === '沖到其他人' ? `沖到${whoOthers}` : t)).join('；');
}

function zeriDayCard(x, r, mp, ops, full) {
  const T = ZR_TIER[x.tier];
  const md = `${Number(x.date.slice(5, 7))}/${Number(x.date.slice(8, 10))}`;
  const why = zeriWhy(x, mp, ops);
  if (!full) {
    return el('li', { class: `zr-day-mini bar-${T.cls}` },
      el('div', { class: 'zr-day-head' }, el('b', { text: `${md}（${x.weekday}）` }), el('span', { class: 'hint', text: `${x.day_gz}日` }),
        r.act !== '簽約' && x.donggong !== '不宜' && el('span', { class: `zr-grade ${ZR_GRADE_CLASS[x.donggong] || ''}`, text: `董公${x.donggong === '未提' ? '沒提' : x.donggong}` })),
      el('span', { class: 'zr-why', text: why || '—' }),
      el('button', { type: 'button', class: 'btn tiny', text: '黃曆', title: '看這天完整黃曆', onclick: () => zeriOpenDay(x.date) }));
  }
  const clashes = [...x.clash_main, ...x.clash_others].map((c) => zeriWho(c, mp, ops));
  return el('div', { class: `card zr-day tier-${T.cls}` },
    el('div', { class: 'zr-day-top' },
      el('span', { class: `zr-seal s-${T.cls}` }, el('b', { text: zeriSealText(x, r) }), el('small', { text: T.label })),
      el('div', { class: 'zr-day-main' },
        el('b', { class: 'zr-day-date', text: `${md}（${x.weekday}）` }),
        el('span', { class: 'hint', text: `農曆${x.lunar}・${x.day_gz}日` }),
        el('span', { class: 'zr-day-me' }, x.personal && el('span', { class: `cal-gtag ${CAL_GRADE[x.personal] || 'mid'}`, text: CAL_GRADE_WORD[x.personal] || x.personal }),
          ` ${mp.name}${x.personal ? `：${x.personal}` : ''}　${clashes.length ? `沖到 ${clashes.join('、')}` : '沒沖到人'}`))),
    el('div', { class: 'zr-chips' },
      el('span', { class: `zr-chip ${x.huangdao === '黃道' ? 'huang' : 'hei'}`, text: `${x.tianshen}${x.huangdao}` }),
      x.best_hours.map((h) => el('span', { class: 'zr-chip hour', text: `${h.name} ${zeriHourRange(h.range)}` })),
      x.tier === 'recommend' && !x.best_hours.length && el('span', { class: 'zr-chip', text: '沒有特別好的時辰' })),
    x.tier !== 'recommend' && why && el('div', { class: 'zr-why', text: why }),
    el('details', { class: 'zr-basis' }, el('summary', { text: '看依據' }),
      r.act !== '簽約' && el('p', {}, `董公：${x.donggong === '未提' ? '原文沒提到' : x.donggong}（${x.officer}日）`, x.basis && el('span', { class: 'basis-tag', text: x.basis })),
      x.clash_main.concat(x.clash_others).map((c) => el('p', { class: 'hint', text: `${zeriWho(c, mp, ops)}：${c.text}` })),
      x.note && el('p', { class: 'hint', text: x.note }),
      x.flag && el('p', { class: 'hint', text: `原文這條有疑問：${x.flag.text}（暫定：${x.flag.provisional}）` })),
    el('button', { type: 'button', class: 'btn small zr-open', text: '看這天完整黃曆', onclick: () => zeriOpenDay(x.date) }));
}

/** 色塊月曆：範圍內每天一格，綠推薦、藍要留意、紅不建議；點一格在下面顯示那天的卡片 */
function zeriCalendar(all, r, mp, ops) {
  const detail = el('div', { class: 'zr-cal-detail' });
  const cells = [];
  const months = new Map();
  for (const x of all) { const k = x.date.slice(0, 7); if (!months.has(k)) months.set(k, []); months.get(k).push(x); }
  const wrap = el('div', { class: 'zr-cal' });
  for (const [ym, days] of months) {
    const grid = el('div', { class: 'zr-cal-grid' }, [...'一二三四五六日'].map((w) => el('span', { class: 'zr-cal-head', text: w })));
    const first = new Date(days[0].date + 'T00:00');
    const offset = (first.getDay() + 6) % 7;
    for (let i = 0; i < offset; i++) grid.append(el('span', {}));
    for (const x of days) {
      const T = ZR_TIER[x.tier];
      const b = el('button', { type: 'button', class: `zr-cal-cell c-${T.cls}`, title: `${x.date} ${T.label}` },
        el('span', { class: 'zr-cal-top' }, el('b', { text: String(Number(x.date.slice(8, 10))) }),
          el('span', { class: `cal-gtag ${T.cls}`, text: zeriCellWord(x, r) })),
        el('small', { text: String(x.lunar || '').slice(-2) }));
      b.addEventListener('click', () => {
        cells.forEach((c) => c.classList.toggle('sel', c === b));
        clear(detail).append(zeriDayCard(x, r, mp, ops, true));
      });
      cells.push(b);
      grid.append(b);
    }
    wrap.append(el('div', { class: 'zr-cal-month' }, el('b', { class: 'zr-cal-title', text: `${Number(ym.slice(0, 4))} 年 ${Number(ym.slice(5, 7))} 月` }), grid));
  }
  return el('div', {}, wrap, el('p', { class: 'hint', text: '點一格看那天的細節。綠格＝推薦，小標是董公等第（簽約是黃道）；藍格＝要留意；紅格＝不建議：「不宜」是董公不宜、「沖」是沖到主要當事人，「歲破、月破、四絕、四離、楊公、四廢」是人人都避開的大凶日。格子下面是農曆日。' }), detail);
}

function renderZeriResult(r, mp, ops) {
  const c = r.counts;
  const range = `${r.start.slice(5).replace('-', '/')}～${r.end.slice(5).replace('-', '/')}`;
  const all = [...r.recommend, ...r.caution, ...r.avoid].sort((a, b) => a.date.localeCompare(b.date));
  const secRec = el('div', { class: 'zr-sec' });
  const secCau = el('div', { class: 'zr-sec' });
  const secAvo = el('details', { class: 'zr-more zr-sec' });
  const countTile = (cls, label, n, target) => el('button', { type: 'button', class: `zr-count c-${cls}`, onclick: () => {
    if (target.tagName === 'DETAILS') target.open = true;
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
  } }, el('b', { text: String(n) }), el('small', { text: label }));
  append(secRec, el('h3', { class: 'zr-h' }, el('span', { class: 'zr-dot c-good' }), `推薦（${c.recommend} 天）`),
    c.recommend ? r.recommend.map((x) => zeriDayCard(x, r, mp, ops, true))
      : el('p', { class: 'empty', text: '這段時間沒有完全合適的日子。可以看「要留意」的日子，或把範圍拉長。' }));
  append(secCau, el('h3', { class: 'zr-h' }, el('span', { class: 'zr-dot c-mid' }), `可用，但要留意（${c.caution} 天）`),
    el('ul', { class: 'zr-mini-list' }, r.caution.map((x) => zeriDayCard(x, r, mp, ops, false))));
  append(secAvo, el('summary', {}, el('span', { class: 'zr-dot c-bad' }), `不建議（${c.avoid} 天）`),
    el('ul', { class: 'zr-mini-list' }, [...r.avoid].sort((a, b) => a.date.localeCompare(b.date)).map((x) => zeriDayCard(x, r, mp, ops, false))));
  append(clear($('#zr-result')),
    el('p', { class: 'zr-lead', text: `${r.act_label}・${range}・${mp.name}` }),
    el('div', { class: 'zr-counts' }, countTile('good', '推薦', c.recommend, secRec), countTile('mid', '要留意', c.caution, secCau), countTile('bad', '不建議', c.avoid, secAvo)),
    zeriCalendar(all, r, mp, ops),
    secRec, secCau, secAvo,
    el('details', { class: 'zr-more' }, el('summary', { text: '怎麼排的' }),
      el('ul', { class: 'hint zr-notes' }, r.notes.map((n) => el('li', { text: n })),
        el('li', { text: '不建議＝董公不宜，或沖到主要當事人。推薦＝董公是好日子、沒沖到人、主要當事人這天不是「要留意」。其他是要留意。' }),
        el('li', { text: '同一層依序比：董公等第 → 順不順 → 黃道先 → 日期。只供參考，重大事情請再和專業老師確認。' }))));
}

/** 從挑日子跳到月曆的某一天 */
function zeriOpenDay(day) {
  calTab.y = Number(day.slice(0, 4)); calTab.m = Number(day.slice(5, 7)); calTab.sel = day;
  setCalMode('month');
  renderCalPersonSelect();
  renderCalendar().then(() => $('#cal-detail').scrollIntoView({ behavior: 'smooth', block: 'start' }));
}

// 紫微「先看這張盤說什麼」（使用者 2027-01-01 審定）：個性、這一年的重心、比較順、要留意；下面接 4 個捷徑按鈕跳到預設問題
const overviewCache = new Map();
const zwOverview = { year: null };
const OVERVIEW_SHORTCUTS = { person: ['財運', '感情', '換工作', '健康'], company: ['營運', '現金流', '客戶合作', '人事'] };

/** 捷徑：切到解讀分頁、紫微、不選主題與時段，按下對應的預設問題（只填入不送出） */
function goPreset(label) {
  const zwBtn = $('#reading-system-seg .seg-btn[data-system="ziwei"]');
  if (zwBtn && !zwBtn.classList.contains('active')) zwBtn.click();
  $('#topic-select').value = '';
  $('#period-mode').value = '';
  updatePeriodRow();
  switchTab('reading');
  const b = [...$$('#preset-q .preset-q-btn')].find((x) => x.textContent === label);   // 只找解讀分頁的按鈕（捷徑本身也是同一個樣式）
  if (b) { b.click(); b.scrollIntoView({ block: 'center', behavior: 'smooth' }); notice(`已填入「${b.title}」，確認後按「開始解讀」。`, 'ok'); }
}

async function renderZwOverview() {
  const area = $('#zw-overview-area');
  if (!area) return;
  clear(area);
  const chart = state.charts.ziwei;
  const birth = state.castBirth;
  if (state.chartSystem !== 'ziwei' || !chart || !birth || MOCK || (chart.payload && chart.payload.zizhan)) return;
  const y0 = new Date().getFullYear();
  const year = zwOverview.year && [y0, y0 + 1].includes(zwOverview.year) ? zwOverview.year : y0;
  const company = birth.kind === 'company';
  const card = el('div', { class: 'card zw-overview' });
  const seg = el('div', { class: 'seg small' }, [y0, y0 + 1].map((y) => el('button', {
    type: 'button', class: `seg-btn${y === year ? ' active' : ''}`, text: y === y0 ? `今年 ${y}` : `明年 ${y}`,
    onclick: () => { zwOverview.year = y; renderZwOverview(); } })));
  card.append(el('div', { class: 'zw-ov-head' }, el('h3', { text: '先看這張盤說什麼' }), seg),
    el('p', { class: 'hint', text: '免費。照盤上的位置寫的，當作提醒，不是定論。' }));
  const body = el('div', { class: 'zw-ov-body' }, el('p', { class: 'hint', text: '計算中…' }));
  card.append(body);
  const sc = OVERVIEW_SHORTCUTS[company ? 'company' : 'person'];
  card.append(el('div', { class: 'zw-ov-shortcuts' }, el('span', { class: 'hint', text: '接著想問：' }),
    sc.map((label) => el('button', { type: 'button', class: 'preset-q-btn', text: label, title: '跳到解讀分頁，填入這個預設問題（不會自動送出）', onclick: () => goPreset(label) }))));
  area.append(card);
  const key = `${state.castSeq}|${year}`;
  if (!overviewCache.has(key)) {
    overviewCache.set(key, request('/api/ziwei/overview', { method: 'POST', body: { birth: serverBirth(birth), year, ...schoolPayload() } })
      .catch((e) => { overviewCache.delete(key); throw e; }));
  }
  try {
    const d = await overviewCache.get(key);
    clear(body);
    const sec = (title, lines) => lines.length && el('div', { class: 'zw-ov-sec' }, el('h4', { text: title }), lines.map((t) => el('p', { text: t })));
    // 今年的事：以「落在你的哪一宮」為主句（使用者 2027-01-02 審定），星曜特性與依據縮成小字；綠＝順、紅＝留意
    const rowOf = (x, cls) => el('div', { class: `today-row zw-ov-row ${cls}` },
      el('span', { class: 'today-row-icon', text: TODAY_ICON[x.palace] || '•' }),
      el('div', {}, el('b', { text: x.area }), el('div', { text: x.text }),
        x.trait && el('small', { class: 'hint zw-ov-trait', text: `這顆星的味道：${x.trait}` }),
        x.basis && el('small', { class: 'zw-ov-why', text: x.basis })));
    body.append(
      sec('個性', d.personality || []),
      el('div', { class: 'zw-ov-sec' }, el('h4', { text: `${d.year} 年的重心` }),
        el('div', { class: 'zw-ov-focus' }, el('span', { class: 'today-row-icon', text: TODAY_ICON[d.focus.palace] || '🧭' }),
          el('div', {}, el('b', { text: d.focus.area }), el('div', { text: d.focus.text })))),
      (d.smooth || []).length > 0 && el('div', { class: 'zw-ov-sec' }, el('h4', { text: `${d.year} 年比較順的事` }), d.smooth.map((x) => rowOf(x, 'good'))),
      (d.watch || []).length > 0 && el('div', { class: 'zw-ov-sec' }, el('h4', { text: `${d.year} 年要留意` }), d.watch.map((x) => rowOf(x, 'bad'))),
      el('details', { class: 'today-basis' }, el('summary', { text: '看依據' }), el('p', { class: 'zw-ov-basis', text: d.basis })));
  } catch (e) { clear(body).append(el('p', { class: 'empty', text: explainError(e) })); }
}

// 這張盤對應的知識卡（使用者 2027-01-01）：照紫微盤列主星、生年四化、吉煞星、雜曜、格局、宮位，最後是名詞說明；全部用現有知識卡
const ZW_GLOSSARY = [
  ['大限', '每十年一段的運勢，盤上寫的歲數就是那一宮管的年紀。'],
  ['小限', '每年一宮的參考，本站只用在感情、子女、健康。'],
  ['流年、流月、流日', '那一年、那一月、那一天的盤，疊在本命上看（每次只疊三層）。'],
  ['生年四化', '出生年的天干讓四顆星變成化祿（順）、化權（掌握）、化科（名聲、貴人）、化忌（卡、在意）。'],
  ['身宮', '中年以後越來越重要的宮位。'],
  ['來因宮', '這輩子特別在意、花力氣的地方。'],
  ['五行局', '決定大限從幾歲起算。'],
  ['命主、身主', '輔助參考的兩顆星。'],
  ['廟旺', '星曜的亮度；本站只看太陽、太陰的亮度。'],
  ['三方四正', '本宮、對宮加兩個三合宮，一起看才準。'],
  ['空宮', '沒有主星的宮，照規則借對宮的星（宮內有四煞或文昌、文曲就不借）。'],
  ['長生十二神、博士十二神', '宮位角落的小字，輔助參考。'],
];

function zwCardIndex(company) {
  const idx = new Map();
  for (const c of cardsTab.list || []) {
    if (c.system !== 'ziwei' || c.id.startsWith('jk.')) continue;
    const qiye = c.id.startsWith('qiye.');
    if (qiye && !company) continue;                      // 企業宮位卡只給公司盤，而且蓋過個人宮位卡
    for (const k of [c.name, ...(c.keywords || [])]) if (k && (!idx.has(k) || qiye)) idx.set(k, c);
  }
  for (const c of cardsTab.list || []) {                 // 卡名完全相同的優先（別的卡的關鍵字剛好是星名時不搶）
    if (c.system === 'ziwei' && !c.id.startsWith('jk.') && !c.id.startsWith('qiye.') && !(company && idx.get(c.name) && idx.get(c.name).id.startsWith('qiye.'))) idx.set(c.name, c);
  }
  return idx;
}

function zwChartCardGroups(chart, company) {
  const idx = zwCardIndex(company);
  const pal = (chart.payload && chart.payload.palaces) || [];
  const groups = [];
  const add = (title, items) => { const ok = items.filter((x) => x.cards.length); if (ok.length) groups.push([title, ok]); };
  const cardsOf = (...names) => names.map((n) => idx.get(n)).filter(Boolean);
  add('主星', pal.flatMap((p) => (p.major || []).map((s) => ({ label: `${s}在${p.name}`, cards: cardsOf(s) }))));
  add('生年四化', pal.flatMap((p) => Object.entries(p.hua || {}).map(([s, h]) => ({ label: `${s}${h}在${p.name}`, cards: cardsOf(h, s) }))));
  add('吉星與煞星', pal.flatMap((p) => [...(p.lucky || []), ...(p.unlucky || []), ...(p.other || [])].map((s) => ({ label: `${s}在${p.name}`, cards: cardsOf(s) }))));
  const seen = new Set();
  add('雜曜', pal.flatMap((p) => (p.adjective_stars || []).map((s) => {
    const c = idx.get(s);
    if (!c || seen.has(`${c.id}|${p.name}`)) return { cards: [] };
    seen.add(`${c.id}|${p.name}`);
    return { label: `${s}在${p.name}`, cards: [c] };
  })));
  add('這張盤的格局', (chart.facts || []).filter((f) => f.id.startsWith('ziwei.geju.')).map((f) => ({ label: f.value, cards: cardsOf(f.id.slice('ziwei.geju.'.length)) })));
  add('宮位', pal.map((p) => ({ label: `${p.name}（${p.branch}）${p.is_body ? '・身宮' : ''}${p.is_laiyin ? '・來因宮' : ''}`,
    cards: [...cardsOf(p.name), ...(p.is_laiyin ? cardsOf('來因宮') : [])] })));
  return groups;
}

async function renderZwCards() {
  const area = $('#zw-cards-area');
  if (!area) return;
  clear(area);
  const chart = state.charts.ziwei;
  if (state.chartSystem !== 'ziwei' || !chart || MOCK || (chart.payload && chart.payload.zizhan)) return;
  if (!cardsTab.list) {
    openCardsTab();
    if (cardsTab.loading) { try { await cardsTab.loading; } catch { return; } }
    if (state.charts.ziwei !== chart) return;            // 等的時候換了盤
    clear(area);
  }
  const company = state.castBirth && state.castBirth.kind === 'company';
  const card = el('div', { class: 'card zw-cards' }, el('h3', { text: '這張盤對應的知識卡' }),
    el('p', { class: 'hint', text: '照這張盤列出來；點一項就在下面展開知識卡全文，再點一次收起。' }));
  const item = (label, cards) => {
    const box = el('div', { class: 'zw-card-detail', hidden: true });
    const btn = el('button', { type: 'button', class: 'zw-card-item', onclick: () => {
      if (!box.childElementCount) box.append(...cards.map((c) => cardDetail(c)));
      box.hidden = !box.hidden; btn.classList.toggle('open', !box.hidden);
    } }, el('span', { text: label }), el('span', { class: 'zw-card-arrow', text: '›' }));
    return el('div', {}, btn, box);
  };
  for (const [title, items] of zwChartCardGroups(chart, company)) {
    card.append(el('details', { class: 'zw-card-group' }, el('summary', {}, el('b', { text: title }), el('span', { class: 'hint', text: ` ${items.length} 項` })),
      items.map((x) => item(x.label, x.cards))));
  }
  card.append(el('details', { class: 'zw-card-group' }, el('summary', {}, el('b', { text: '看不懂這張盤？名詞說明' })),
    el('dl', { class: 'zw-glossary' }, ZW_GLOSSARY.flatMap(([k, v]) => [el('dt', { text: k }), el('dd', { text: v })]))));
  area.append(card);
}

// 流月／流日（使用者 2026-12-18）：日期預設今天，八字的流月柱流日柱與紫微的疊流月疊流日共用；
// 向 /api/luck/date 要那一天的資料（只排盤、不叫 AI），同一次排盤同一天只問一次。離線示範沒有這個功能。
const luckCache = new Map();
function luckDateCtx() {
  const birth = state.castBirth;
  if (!birth || MOCK) return null;
  state.luckDate ||= localDay();
  return {
    date: state.luckDate,
    onDate: (d) => { state.luckDate = d; },
    fetch: (d) => {
      const k = `${state.castSeq}|${d}`;
      if (!luckCache.has(k)) {
        luckCache.set(k, request(API.luckDate, { method: 'POST', body: { birth: serverBirth(birth), date: d, ...schoolPayload() } })
          .catch((e) => { luckCache.delete(k); throw new Error(explainError(e)); }));
      }
      return luckCache.get(k);
    },
  };
}

async function castAll(birth) {
  const btn = $('#cast-btn');
  setBusy(btn, true, '排盤中…');
  notice('');
  try {
    const data = await request(API.castAll, { method: 'POST', body: { birth: serverBirth(birth), ...schoolPayload() } });
    for (const k of ['bazi', 'ziwei', 'meihua', 'xiaoliuren', 'liuren']) localize(data[k], birth);
    state.companyOnly = data.company_only || null;   // 公司盤：只有八字與紫微，其他系統顯示這句說明
    state.charts.bazi = data.bazi || null;
    state.charts.ziwei = data.ziwei || null;
    if ($('#period-mode').value === 'daxian') updatePeriodRow();   // 換了盤，大限選單跟著換
    state.charts.meihua = data.meihua || null;    // 梅花易數：沒時辰時是 null，原因在 meihua_error
    state.meihuaError = data.meihua_error || null;
    state.charts.liuren = data.liuren || null;    // 大六壬（12-7）
    state.liurenError = data.liuren_error || null;
    learnSchool(state.charts.liuren);
    state.candidates = data.ziwei ? null : (data.ziwei_candidates || null);
    // 重新排盤（換人、換流派、改資料都算）：解讀分頁全部清掉重來；還在寫的解讀回來也不顯示（使用者 2026-12-13）
    state.castSeq += 1;
    state.castBirth = birth;                         // 流月／流日要用同一份出生資料去問
    luckCache.clear();
    const prevCast = state.castKey;
    state.castKey = birthKey(birth);
    resetReadingFor(birth, prevCast);
    noteFirstPerson();                               // 換了人：第二個人的欄位清空
    checkSynastryStale();                            // 換了人：舊的合盤結果清掉
    if (state.chat.birthKey && state.chat.birthKey !== birthKey(birth)) resetChatFor(birth);   // 換了人：對話重新開始
    else state.chat.sessionId = null;             // 同一個人重排（例如換流派）：也重開 session，畫面保留
    $('#birth-brief').textContent = describeBirth(birth);
    learnSchool(state.charts.bazi); learnSchool(state.charts.ziwei);   // 回填這個流派的真實開關值
    learnSchool(state.charts.meihua);
    state.charts.xiaoliuren = data.xiaoliuren || null;   // 小六壬（12-2 加映）
    learnSchool(state.charts.xiaoliuren);
    const stale = $('#school-stale'); if (stale) stale.hidden = true;
    if (!data.ziwei && state.candidates) {
      state.chartSystem = 'ziwei';
      $$('#chart-system-seg .seg-btn').forEach((b) => b.classList.toggle('active', b.dataset.system === 'ziwei'));
      notice('已排好八字；紫微需要出生時辰，請在下方對照十二時辰的命宮主星。');
    } else {
      $('#birth-panel').open = false;
    }
    renderChartArea();
    switchTab('cast');
  } catch (e) {
    notice(explainError(e), 'error');
  } finally {
    setBusy(btn, false);
  }
}

/** 匯出 PNG：第一次點才載 html2canvas */
async function exportPng() {
  const btn = $('#export-png');
  let hide = false;
  const swaps = [];
  setBusy(btn, true, '擷取中…');
  try {
    if (!window.html2canvas) {
      await new Promise((resolve, reject) => { const s = el('script', { src: HTML2CANVAS_URL, onload: resolve, onerror: () => reject(new Error('載入 html2canvas 失敗')) }); document.head.append(s); });
    }
    const target = $('#chart-area .card');
    const bg = getComputedStyle(document.body).backgroundColor;
    hide = $('#png-hide').checked;
    if (hide) {                                          // 隱藏姓名和生日（使用者 2027-01-01）：暫時換字、藏起看得出生日的欄位，擷取完還原
      const who = state.castBirth && state.castBirth.kind === 'company' ? '公司' : '命主';
      target.classList.add('png-private');
      for (const n of $$('.subject, .who', target)) { swaps.push([n, n.textContent]); n.textContent = who; }
    }
    const canvas = await window.html2canvas(target, { backgroundColor: bg, scale: 2, useCORS: true });
    const birthDate = (state.charts[state.chartSystem].birth || {}).birth_date;
    const a = el('a', { href: canvas.toDataURL('image/png'), download: hide || !birthDate ? `${state.chartSystem}-chart.png` : `${state.chartSystem}-${birthDate}.png` });
    document.body.append(a); a.click(); a.remove();
  } catch (e) {
    notice('匯出失敗：' + e.message, 'error');
  } finally {
    for (const [n, t] of swaps) n.textContent = t;
    const t = $('#chart-area .card');
    if (t) t.classList.remove('png-private');
    setBusy(btn, false);
  }
  if (hide) notice('已匯出，圖上沒有姓名、生日、出生時間與地點。提醒：盤面本身（例如八字四柱、大限歲數）懂命理的人還是推得出大概的出生日期。', 'ok');
}

// ------------------------------------------------------------------ 依據標籤（事實 / 知識卡）：解讀、合盤、對話共用

function factDetail(fact, who) {
  return el('div', { class: 'evidence-detail' },
    who && el('span', { class: 'meta', text: who + '・' }),
    el('b', { text: fact.label }), '：', fact.value,
    fact.note && el('div', { class: 'note', text: fact.note }),
    fact.how && el('div', { class: 'how' }, el('span', { class: 'how-label', text: '⚙ 怎麼算的' }), '：', fact.how),   // 6-1：查得到做到底
    hasItems(fact.alternatives) && el('div', { class: 'alts' },                                                        // 換一派會得到什麼
      el('div', { class: 'alts-head' }, el('span', { class: 'school-tag', text: '流派' }), '流派歧見'),
      el('ul', {}, fact.alternatives.map((a) => el('li', {}, el('span', { class: 'alt-label', text: a.label || a.option || a.switch || '' }), '：', el('span', { class: 'alt-value', text: String(a.value ?? '') }))))),
    el('div', { class: 'meta', text: fact.id }));
}

// ------------------------------------------------------------------ 知識卡分頁（使用者 2027-01-01）：搜尋、依系統與類別翻閱，點卡名就地展開
const cardsTab = { list: null, system: '', q: '', loading: null };
const CARD_SYS_ORDER = ['ziwei', 'bazi', 'meihua', 'xiaoliuren', 'liuren'];
function openCardsTab() {
  if (cardsTab.list || cardsTab.loading) return;
  cardsTab.loading = request(API.cardsFull).then((list) => {
    cardsTab.list = (Array.isArray(list) ? list : []).map((c) => ({
      ...c, hay: [c.name, c.type, ...(c.keywords || []), c.body || ''].join('\n').toLowerCase() }));
    renderCardsTab();
  }).catch((e) => { cardsTab.loading = null; clear($('#cards-list')).append(el('p', { class: 'empty', text: explainError(e) })); });
}
function renderCardsTab() {
  const box = clear($('#cards-list'));
  if (!cardsTab.list) return;
  const q = cardsTab.q.trim().toLowerCase();
  const words = q.split(/\s+/).filter(Boolean);
  const hits = cardsTab.list.filter((c) => (!cardsTab.system || c.system === cardsTab.system) && words.every((w) => c.hay.includes(w)));
  $('#cards-count').textContent = `${hits.length} 張${q ? `（搜尋「${cardsTab.q.trim()}」）` : ''}`;
  if (!hits.length) { box.append(el('p', { class: 'empty', text: '找不到符合的卡片，換個字試試。' })); return; }
  const groups = new Map();
  for (const c of hits) {
    const k = `${c.system}|${c.type}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(c);
  }
  const sysName = (s) => ({ ziwei: '紫微', bazi: '八字', meihua: '梅花', xiaoliuren: '小六壬', liuren: '大六壬' }[s] || s);
  const keys = [...groups.keys()].sort((a, b) => {
    const [sa] = a.split('|'), [sb] = b.split('|');
    return (CARD_SYS_ORDER.indexOf(sa) - CARD_SYS_ORDER.indexOf(sb)) || a.localeCompare(b, 'zh-Hant');
  });
  for (const k of keys) {
    const cs = groups.get(k).sort((a, b) => a.id.localeCompare(b.id));
    const [sys, type] = k.split('|');
    const det = el('details', { class: 'cards-group' });
    if (q || hits.length <= 30) det.open = true;                        // 有搜尋或結果少時直接攤開
    det.append(el('summary', { text: `${cardsTab.system ? '' : sysName(sys) + '・'}${type}（${cs.length}）` }));
    const ul = el('div', { class: 'cards-names' });
    for (const c of cs) {
      const btn = el('button', { type: 'button', class: 'ptn cards-name', text: c.name });
      const slot = el('div', { class: 'cards-slot' });
      btn.addEventListener('click', () => {
        if (slot.firstChild) { clear(slot); btn.classList.remove('open'); return; }
        slot.append(cardDetail(c)); btn.classList.add('open');
      });
      ul.append(el('div', { class: 'cards-item' }, btn, slot));
    }
    det.append(ul);
    box.append(det);
  }
}
function setupCardsTab() {
  const input = $('#cards-search');
  if (!input) return;
  let t = null;
  input.addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { cardsTab.q = input.value; renderCardsTab(); }, 150); });
  $$('#cards-system-seg .seg-btn').forEach((b) => b.addEventListener('click', () => {
    cardsTab.system = b.dataset.system;
    $$('#cards-system-seg .seg-btn').forEach((x) => x.classList.toggle('active', x === b));
    renderCardsTab();
  }));
}

function cardDetail(card) {
  if (card.error) return el('div', { class: 'evidence-detail card-detail' }, el('b', { text: card.id }), '：', card.error);
  const skip = new Set(['id', 'name', 'type', 'system', 'keywords', 'source', 'body', 'content', 'text', 'markdown']);
  const body = card.body ?? card.content ?? card.text ?? card.markdown ?? '';
  return el('div', { class: 'evidence-detail card-detail' },
    el('b', { text: card.name || card.id }), card.type && el('span', { class: 'meta', text: `　${card.type}${card.system ? '・' + card.system : ''}` }),
    el('div', { class: 'md', html: md(body) }),
    Object.entries(card).filter(([k, v]) => !skip.has(k) && typeof v === 'string').map(([k, v]) => el('div', { class: 'md', html: `<h3>${esc(k)}</h3>${md(v)}` })),
    card.source && el('div', { class: 'meta', text: '出處：' + card.source }),
    el('div', { class: 'meta', text: card.id }));
}

/**
 * 依據列：evidence 為 [{key, label, who?, resolve: () => fact|null}]，cards 為 id 陣列。
 * 點標籤在下方展開／收起詳細內容。
 */
function evidenceBar(evidence, cards) {
  if ((!evidence || !evidence.length) && (!cards || !cards.length)) return null;
  const details = el('div', { class: 'evidence-details' });
  const bar = el('div', { class: 'evidence-bar' }, '依據：');
  const toggle = async (tag, key, build) => {
    const existing = details.querySelector(`[data-key="${CSS.escape(key)}"]`);
    if (existing) { existing.remove(); tag.classList.remove('open'); return; }
    const node = await build();
    if (!node) return;
    node.dataset.key = key;
    details.append(node);
    tag.classList.add('open');
  };
  for (const ev of evidence || []) {
    const fact = ev.resolve();
    const tag = el('button', { type: 'button', class: `tag fact${fact ? '' : ' missing'}`, title: fact ? `${fact.label}：${fact.value}` : '目前命盤找不到這條事實' },
      ev.who && el('span', { class: 'who', text: ev.who }), ev.label || ev.key);
    if (fact) tag.addEventListener('click', () => toggle(tag, ev.key, () => factDetail(fact, ev.who)));
    bar.append(tag);
  }
  for (const id of cards || []) {
    const tag = el('button', { type: 'button', class: 'tag card', text: id, title: '知識卡' });
    tag.addEventListener('click', () => toggle(tag, 'card:' + id, async () => cardDetail(await fetchCard(id))));
    bar.append(tag);
  }
  bar.append(details);
  return bar;
}

/**
 * 專業對照（使用者 2026-12-10）：內文是生活化的說法，這裡一次列出這段引用的所有專業事實，方便交叉驗證。
 * ids：事實 id 陣列；who(id)：合盤時標示是誰（可省略）。
 */
function proRef(ids, charts, who) {
  const uniq = [...new Set(ids || [])];
  if (!uniq.length || !charts) return null;
  const found = uniq.map((id) => [id, findFact(id, charts)]);
  const ok = found.filter(([, f]) => f);
  const missing = found.length - ok.length;
  return el('details', { class: 'pro-ref' },
    el('summary', { text: `專業對照（${ok.length} 條${missing ? `，${missing} 條找不到` : ''}）` }),
    el('ul', {}, ok.map(([id, f]) => el('li', {},
      who && who(id) && el('span', { class: 'meta', text: who(id) + '・' }),
      el('b', { text: f.label }), '：', f.value,
      f.note && el('div', { class: 'note', text: f.note }),
      el('div', { class: 'meta', text: id })))),
    missing > 0 && el('p', { class: 'hint', text: `找不到的：${found.filter(([, f]) => !f).map(([id]) => id).join('、')}（AI 引用了盤上沒有的事實，查核也會標出）` }));
}


// ------------------------------------------------------------------ 解讀

/** 離線示範的醒目提示：讓人一眼知道這份不是 AI 寫的 */
const OFFLINE_TEXT = '⚠ 這是離線示範內容，不是 AI 解讀（由程式依盤面組出，很淺）。要專業解讀，請在「AI 設定」貼上金鑰並按「驗證」。';
const offlineBanner = (r) => (r && r.backend === 'mock') ? el('p', { class: 'notice error offline-banner', text: OFFLINE_TEXT }) : null;

/** 解讀本身的提示（例：已自動改看整年各月）；排盤畫面已經顯示過的不重複 */
function readingWarnings(reading) {
  const seen = new Set(((state.charts[reading.system] || {}).warnings) || []);
  return warningsBlock((reading.warnings || []).filter((w) => !seen.has(w)));
}

function renderReading(reading) {
  const charts = [{ facts: reading.evidence_facts || [] }, state.charts[reading.system], state.charts.bazi, state.charts.ziwei];   // 解讀附帶的事實優先（指定時段的流月、流日不在畫面的盤上）
  const area = clear($('#reading-area'));
  const cost = costLine(reading);
  // 流派：解讀本身帶 school 最準；沒有就用這張盤排盤時回傳的，再沒有就用送出時選的
  const school = reading.school || (reading.chart && reading.chart.school) || (state.charts[reading.system] || {}).school || reading._sentSchool;
  append(area,
    el('p', { class: 'subject reading-head' },
      el('span', { text: `${reading.persona ? reading.persona + '・' : ''}${reading.subject || ''}` }),
      reading.period_text && el('span', { class: 'reading-period', text: `・${reading.period_text}` }),
      schoolTitle(school),
      cost && el('span', { class: 'cost', text: cost, title: reading.usage && reading.usage.cache_read_tokens ? `快取讀取 ${fmtTok(reading.usage.cache_read_tokens)} tok` : null })),
    offlineBanner(reading),
    reading.situation && el('p', { class: 'hint situation-used', text: `這份解讀有參考你寫的現況：「${reading.situation}」。現況只用來對照與調整建議，依據仍然只來自命盤。` }),
    renderChecks(reading.checks),
    trackButton(() => ({ question: state.readingFocus || (reading.period_text ? `${reading.period_text}的運勢（${reading.system_zh || ''}）` : `${reading.system_zh || ''}完整解盤`),
      period: reading.period || '',
      conclusion: firstSentence(((reading.sections || [])[0] || {}).text),
      basis: resolveBasis((reading.sections || []).flatMap((s) => s.evidence || []), charts), source: '解盤', snapshot: readingSnapshot(reading),
      matter: (reading.question || {}).matter || '' })),   // 問題模式：事項直接帶入（回測用）
    readingWarnings(reading),
    reading.question && reading.question.name && el('p', { class: 'hint question-judged',
      text: `程式判斷：你問的是「${reading.question.name}」，主要看${reading.question.main}（一起看${(reading.question.related || []).join('、')}）；時間：${reading.question.when}。判斷錯了可以在「問題類型」手動選，再問一次。` }),
    reading.question && reading.question.level && el('p', { class: 'hint question-judged',
      text: `主要原因：${(reading.question.cause || []).map((x) => x.source).join('、') || '沒有明顯的壓力來源'}（壓力${reading.question.level['壓力']}）；`
        + `推力：${(reading.question.push || []).map((x) => x.source).join('、') || '沒有明顯的推力'}（推力${reading.question.level['推力']}）。`
        + '壓力和推力是分開算的，不會互相抵銷；詳細依據見起因段的「程式判斷的主因」標籤。' }),
    timingBlock(reading.timing),
    sectionCards(reading.sections, charts, deepenFor(reading)),
    healthBlock(reading.health),
    reading.disclaimer && el('p', { class: 'disclaimer', text: reading.disclaimer }),
  );
  $('#print-reading').disabled = false;
}

/** 「深入這一段」（使用者 2026-12-13）：一般解讀（八字、紫微；個人盤或公司盤）的主題段，按了就用同一個主題做主題解讀 */
const DEEPEN_TOPIC = { career: 'career', love: 'love', wealth: 'wealth', health: 'health' };
const DEEPEN_COMPANY = { career: 'career', love: 'people', wealth: 'wealth' };     // 公司盤：營運管理、合作與團隊、財務
function deepenFor(reading) {
  if (!reading || reading.topic || reading.period || !TOPIC_SYSTEMS.includes(reading.system)) return null;
  if (reading.system !== state.readingSystem) return null;
  const company = isCompany($('#birth-form'));
  return (s) => {
    const topic = company ? DEEPEN_COMPANY[s.key] : s.key === 'career' && s.title === '學業' ? 'study' : DEEPEN_TOPIC[s.key];
    if (!topic || (topic === 'health' && reading.system !== 'ziwei')) return null;
    return el('button', { type: 'button', class: 'btn small deepen-btn', text: `深入這一段：只看${s.title}`,
      title: '用同一張盤、同一個時段，整篇只寫這個主題（會再呼叫 AI 一次）',
      onclick: () => {
        $('#topic-select').value = topic;
        $('#period-mode').value = '';
        $('#brief-check').checked = false;              // 深入這一段：寫完整四段
        updatePeriodRow();
        $('#reading-form').scrollIntoView({ behavior: 'smooth', block: 'start' });
        requestReading(state.readingFocus);
      } });
  };
}

/** 六段解讀卡片（解讀分頁與問事分頁共用）；charts 給依據 chip 查事實用，問事紀錄沒有盤就不列依據；deepen 給「深入這一段」按鈕 */
function sectionCards(sections, charts, deepen) {
  return (sections || []).map((s) => el('div', { class: `card section dir-${s.direction || '平'}` },
    el('h3', {}, s.title || s.key, s.direction === '' ? null : el('span', { class: `dir dir-tag-${s.direction || '平'}`, text: s.direction || '—' })),
    el('p', { class: 'text', text: s.text }),
    charts && evidenceBar((s.evidence || []).map((id) => ({ key: id, label: factLabel(id, charts), resolve: () => findFact(id, charts) })), s.cards),
    charts && proRef(s.evidence, charts),
    deepen && deepen(s)));
}

/** 重新排盤：上一份解讀、同盤問三次結果、「想問的重點」都清掉，免得看錯人或看到舊流派的解讀 */
function resetReadingFor(birth, had) {
  if (state.readingAbort) state.readingAbort.abort();   // 還在寫的舊解讀直接停掉，不再花錢
  state.reading = null;
  state.readingKey = null;
  state.consistency = null;
  state.readingFocus = '';
  clear($('#consistency-area'));
  $('#reading-form').elements.focus.value = '';    // 使用者 2026-12-13：重新排盤後「想問的重點」一律清空（同一個人也清）
  clear($('#reading-area')).append(el('p', { class: 'empty', text: had
    ? `已重新排盤：「${describeBirth(birth)}」。請按「請命理師解讀」重新解讀。` : '按「請命理師解讀」開始解讀。' }));
  $('#print-reading').disabled = true;
  setBusy($('#reading-btn'), false);
}

// 指定時段（國曆某月或某天）：八字、紫微（見 TOPIC_SYSTEMS、updatePeriodRow）
/** 紫微大限選單：從排好的紫微盤取十二個大限（年份、歲數），預設目前的大限 */
function fillDaxianSelect() {
  const sel = $('#period-daxian');
  const list = ((state.charts.ziwei && state.charts.ziwei.payload && state.charts.ziwei.payload.luck) || {}).daxian || [];
  const key = list.map((d) => (d.years || [])[0]).join(',');
  if (sel.dataset.key === key) return list.length > 0;
  sel.dataset.key = key;
  clear(sel);
  for (const d of list) {
    if (!Array.isArray(d.years) || !d.years.length) continue;
    sel.append(el('option', { value: `daxian:${d.years[0]}`, text: `${d.years[0]}–${d.years[1]} 年（${(d.ages || []).join('–')} 歲）${d.palace || ''}${d.current ? '・目前' : ''}` }));
  }
  const cur = list.find((d) => d.current);
  if (cur && cur.years) sel.value = `daxian:${cur.years[0]}`;
  return sel.options.length > 0;
}
// 主題選單（2026-12-13）：八字、紫微都有；公司盤只有營運管理、財務、合作與團隊
const TOPIC_SYSTEMS = ['bazi', 'ziwei'];
function updateTopicOptions(company) {
  const sel = $('#topic-select');
  for (const o of sel.options) {
    if (!o.dataset.person) o.dataset.person = o.textContent;
    const personOnly = 'personOnly' in o.dataset;
    const hide = (company && personOnly) || (o.value === 'health' && state.readingSystem !== 'ziwei');   // 八字沒有健康判定
    o.hidden = hide; o.disabled = hide;
    o.textContent = company && o.dataset.company ? o.dataset.company : o.dataset.person;
  }
  if (sel.selectedOptions[0] && sel.selectedOptions[0].disabled) sel.value = '';
}
// 預設問題按鈕（使用者 2026-12-31 審定）：問題模式出現時顯示；按了只填入問題、選好問題類型，不送出（避免誤用 AI 額度）
const PRESET_Q = {
  person: [
    ['換工作', 'work', '{Y} 年適合換工作嗎？哪幾個月比較好？'],
    ['創業', 'startup', '{Y} 年適合創業或合夥嗎？'],
    ['感情', 'love', '{Y} 年感情會有什麼變化？'],
    ['財運', 'money', '{Y} 年財運如何？哪幾個月要小心破財？'],
    ['買房搬家', 'house', '{Y} 年哪個月適合買房或搬家？'],
    ['簽約申請', 'docs', '{Y} 年簽約、申請文件順不順？'],
    ['考試進修', 'study', '{Y} 年考試或進修順利嗎？'],
    ['健康', 'health', '{Y} 年身體哪裡要注意？哪幾個月要特別小心？'],
    ['出國', 'travel', '{Y} 年適合出國或出遠門嗎？'],
    ['貴人小人', 'people', '{Y} 年的貴人是誰？要提防什麼樣的人？'],
    ['父母', 'parents', '{Y} 年父母長輩的狀況要注意什麼？'],
    ['孩子', 'kids', '{Y} 年孩子的事要注意什麼？'],
  ],
  company: [
    ['營運', 'ops', '{Y} 年公司營運的重點和風險是什麼？'],
    ['現金流', 'finance', '{Y} 年公司現金流要注意哪幾個月？'],
    ['貸款補助', 'bank', '{Y} 年向銀行貸款或申請補助順不順？'],
    ['擴廠設備', 'plant', '{Y} 年適合擴廠或買設備嗎？'],
    ['客戶合作', 'partner', '{Y} 年和客戶、合作夥伴的關係如何？'],
    ['人事', 'staff', '{Y} 年招人或人事要注意什麼？'],
    ['展店', 'market', '{Y} 年適合展店或開發新市場嗎？'],
  ],
};
// 11、12 月帶下一年，其他月份帶今年
const presetYear = (d = new Date()) => d.getFullYear() + (d.getMonth() >= 10 ? 1 : 0);
function renderPresetQ(kind) {
  const box = $('#preset-q');
  if (!box) return;
  const key = `${kind}:${presetYear()}`;
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  box.textContent = '';
  for (const [label, matter, text] of PRESET_Q[kind] || []) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'preset-q-btn';
    b.textContent = label;
    const q = text.replace('{Y}', presetYear());
    b.title = q;
    b.addEventListener('click', () => {
      const focus = $('#reading-form').elements.focus;
      focus.value = q;
      $('#matter-select').value = matter;
      $('#question-check').checked = true;
      focus.focus();
    });
    box.appendChild(b);
  }
}
function updatePeriodRow() {
  const row = $('#period-row'), mode = $('#period-mode'), input = $('#period-input'), dxSel = $('#period-daxian');
  const sys = state.readingSystem;
  row.hidden = !TOPIC_SYSTEMS.includes(sys);
  const dxOk = sys === 'ziwei';                            // 大限三層（本命、大限、小限）只有紫微
  const topicSel = $('#topic-select');
  updateTopicOptions(isCompany($('#birth-form')));
  for (const o of mode.options) {
    o.hidden = o.value === 'daxian' && !dxOk; o.disabled = o.hidden;
  }
  if (mode.selectedOptions[0] && mode.selectedOptions[0].disabled) mode.value = '';
  const ok = TOPIC_SYSTEMS.includes(sys);
  const m = ok ? mode.value : '';
  $('#brief-label').hidden = !ok || !topicSel.value || m === 'daxian';   // 只看時段變化：主題解讀才有（大限另有寫法）
  // 問題模式：紫微、沒選主題、不是指定大限才有；問題類型只顯示個人或公司那一組
  $('#question-mode').hidden = sys !== 'ziwei' || Boolean(topicSel.value) || m === 'daxian';
  const kindNow = isCompany($('#birth-form')) ? 'company' : 'person';
  for (const g of $('#matter-select').querySelectorAll('optgroup')) { g.hidden = g.dataset.kind !== kindNow; g.disabled = g.hidden; }
  if ($('#matter-select').selectedOptions[0] && $('#matter-select').selectedOptions[0].disabled) $('#matter-select').value = '';
  renderPresetQ(kindNow);
  dxSel.hidden = m !== 'daxian';
  input.hidden = !m || m === 'daxian';
  $('#period-span').hidden = m !== 'span';
  input.title = m === 'span' ? '起日（國曆）' : '';
  if (m === 'daxian') {
    fillDaxianSelect();
    $('#reading-form').elements.focus.placeholder = '想問的重點（可留空），例：這十年適合創業嗎？';
    return;
  }
  if (!m) return;
  const type = m === 'year' ? 'number' : m === 'day' || m === 'span' ? 'date' : 'month';
  if (input.type !== type) { input.value = m === 'year' ? String(new Date().getFullYear() + 1) : ''; input.type = type; }
  if (m === 'year') { input.min = '1900'; input.max = '2100'; } else { input.removeAttribute('min'); input.removeAttribute('max'); }
  input.placeholder = m === 'year' ? '西元年，例：2027' : m === 'month' ? '國曆，例：2027-03' : m === 'span' ? '起日，例：2027-03-10' : '國曆，例：2027-03-15';
  $('#reading-form').elements.focus.placeholder = m === 'year' ? '想問的重點（可留空），例：這一年適合換工作嗎？' : m === 'day' ? '想問的重點（可留空），例：這天適合簽約嗎？'
    : m === 'span' ? '想問的重點（可留空），例：這段期間去日本旅行，要注意什麼？' : '想問的重點（可留空），例：這個月適合談合作嗎？';
}
/** 讀時段：沒選回空字串；看不懂丟錯 */
function readPeriod() {
  if (!TOPIC_SYSTEMS.includes(state.readingSystem)) return '';
  const m = $('#period-mode').value, raw = $('#period-input').value;
  if (!m) return '';
  if (m === 'daxian') {
    if (state.readingSystem !== 'ziwei') return '';
    if (!fillDaxianSelect()) throw new Error('要先排出紫微盤（需要出生時辰與性別）才能選大限。');
    return $('#period-daxian').value;
  }
  if (m === 'span') {
    const a = toYMD(raw), b = toYMD($('#period-end').value);
    if (!String(raw).trim() || !String($('#period-end').value).trim()) throw new Error('請填期間的起日和訖日（國曆），例：2027-03-10 到 2027-03-24。');
    if (!a || !b) throw new Error('日期看不懂，請寫成像 2027-03-10 這樣。');
    if (b < a) throw new Error('訖日早於起日，請再確認。');
    if ((new Date(b) - new Date(a)) / 86400000 + 1 > 366) throw new Error('指定期間最長 12 個月；更長請看一般解讀的流年，或紫微的指定大限。');
    return a === b ? a : `${a}~${b}`;
  }
  if (m === 'year') {
    const y = Number(String(raw).trim());
    if (!Number.isInteger(y) || y < 1900 || y > 2100) throw new Error('請填要看的西元年份，例：2027。');
    return `year:${y}`;
  }
  if (!String(raw).trim()) throw new Error(m === 'day' ? '請填要看的國曆日期，例：2027-03-15。' : '請填要看的國曆月份，例：2027-03。');
  const v = m === 'day' ? toYMD(raw) : toYM(raw);
  if (!v) throw new Error(m === 'day' ? '日期看不懂，請寫成像 2027-03-15 這樣。' : '月份看不懂，請寫成像 2027-03 這樣。');
  return v;
}

async function requestReading(focus) {
  const btn = $('#reading-btn');
  const area = $('#reading-area');
  let birth;
  try { birth = readBirth($('#birth-form')); } catch (e) { notice(e.message, 'error'); return; }
  if (!llmGuard()) return;
  const body = { system: state.readingSystem, birth: serverBirth(birth), ...schoolPayload(), ...llmPayload() };
  if (focus) body.focus = focus;
  let period;
  try { period = readPeriod(); } catch (e) { notice(e.message, 'error'); $('#period-input').focus(); return; }
  if (period) body.period = period;
  const topic = TOPIC_SYSTEMS.includes(state.readingSystem) ? $('#topic-select').value : '';
  if (topic) body.topic = topic;
  if (topic && !$('#brief-label').hidden && $('#brief-check').checked) body.brief = true;
  if (focus && !$('#question-mode').hidden && $('#question-check').checked) {      // 問題模式（紫微，2026-12-17）
    body.question_mode = true;
    if ($('#matter-select').value) body.matter = $('#matter-select').value;
  }
  const situation = situationFor('#reading-situation', birth);
  if (situation) body.situation = situation;
  state.readingFocus = focus || '';
  const sentSchool = schoolCurrentInfo();
  setBusy(btn, true, '命理師思考中…');
  notice('');
  const seq = state.castSeq;                       // 解讀途中重新排盤：回來的舊解讀丟掉
  const box = el('div', { class: 'stream-box' });
  clear(area).append(el('div', { class: 'card' }, el('h3', { text: '命理師正在細看命盤…' }), box));
  const onDelta = (t) => { box.append(t); };
  const ctrl = new AbortController();              // 「停止解讀」按鈕：中斷連線，模型那邊也跟著停
  state.readingAbort = ctrl;
  $('#reading-stop').hidden = false;
  try {
    let reading;
    try {
      reading = await streamReading(body, onDelta, ctrl.signal);
    } catch (e) {
      if (e instanceof ApiError && e.status >= 400) throw e;      // 後端明確拒絕，不重試
      if (ctrl.signal.aborted) throw e;                            // 使用者按了停止：不要改用一般模式再跑一次
      box.append('\n（串流不可用，改用一般模式…）');
      reading = await request(API.reading, { method: 'POST', body, signal: ctrl.signal });
    }
    if (seq !== state.castSeq) return;
    if (reading && typeof reading === 'object' && !reading.school) reading._sentSchool = sentSchool;
    localize(reading, birth);
    state.reading = reading;
    state.readingKey = birthKey(birth);              // 記住這份解讀是誰的盤
    renderReading(reading);
  } catch (e) {
    if (seq !== state.castSeq) return;
    if (ctrl.signal.aborted) {                       // 使用者按了停止
      clear(area).append(el('p', { class: 'empty', text: '已停止這次解讀。可以修改想問的重點或設定後，再按「請命理師解讀」。（停止前已經寫出來的部分仍會計費）' }));
      return;
    }
    clear(area).append(el('p', { class: 'empty', text: explainError(e) }));
    if (e instanceof ApiError && e.code === 'needs_birth_time') {
      state.candidates = e.data.candidates || state.candidates;
      if (state.candidates) { area.append(renderCandidates(state.candidates)); }
    } else {
      notice(explainError(e), 'error');
    }
  } finally {
    if (state.readingAbort === ctrl) { state.readingAbort = null; $('#reading-stop').hidden = true; }
    if (seq === state.castSeq) setBusy(btn, false);  // 重新排盤時按鈕已經恢復，舊請求不要再動它
  }
}

// ------------------------------------------------------------------ 一致性（6-5）：同一張盤問三次
const scoreClass = (s) => { const v = Number(s); return !Number.isFinite(v) ? '' : v >= 0.8 ? 'gold' : v >= 0.6 ? 'grey' : 'bad'; };
const fmtPct = (s) => Number.isFinite(Number(s)) ? Number(s).toFixed(2) : '—';

function renderConsistency(rep) {
  const area = clear($('#consistency-area'));
  const sections = Array.isArray(rep.sections) ? rep.sections : [];
  const runs = Number(rep.runs) || Math.max(1, ...sections.map((s) => (s.directions || []).length));
  const texts = Array.isArray(rep.texts) ? rep.texts : [];
  const ok = rep.ok === true;
  const card = el('div', { class: 'card consistency' },
    el('h3', {}, '同一張盤問三次', el('span', { class: `verdict ${ok ? 'ok' : 'bad'}`, text: ok ? '一致' : '不一致' }), schoolTitle(rep.school || (state.charts[rep.system || state.readingSystem] || {}).school)),
    el('div', { class: 'cons-summary' },
      el('span', {}, el('b', { text: '最低分' }), el('span', { class: `score-val ${scoreClass(rep.worst_score)}`, text: fmtPct(rep.worst_score) })),
      el('span', {}, el('b', { text: '次數' }), `${runs}`),
      rep.backend && el('span', {}, el('b', { text: '後端' }), rep.backend === 'mock' ? '離線示範' : rep.backend),
      el('span', {}, el('b', { text: '費用' }), fmtUsd(rep.cost_usd))),
    el('div', { class: 'tscroll' }, el('table', { class: 'dtable cons-table' },
      el('thead', {}, el('tr', {}, el('th', { text: '段落' }), el('th', { text: '三次方向' }), el('th', { text: '依據相似' }), el('th', { text: '用詞相似' }), el('th', { text: '分數' }))),
      el('tbody', {}, sections.map((s) => el('tr', { class: s.direction_consistent === false ? 'inconsistent' : '' },
        el('td', { class: 'name', text: s.title || s.key || '' }),
        el('td', { class: 'dirs' }, (s.directions || []).map((d) => el('span', { class: `dir dir-tag-${d || '平'}`, text: d || '—' })),
          s.direction_consistent === false && el('span', { class: 'drift', text: '方向飄了' })),
        el('td', { class: 'num', text: fmtPct(s.evidence_similarity) }),
        el('td', { class: 'num', text: fmtPct(s.mention_similarity) }),
        el('td', { class: `num score ${scoreClass(s.score)}`, text: fmtPct(s.score) })))))),
    texts.length > 0 && el('details', { class: 'cons-texts' },
      el('summary', { text: `看${texts.length === 3 ? '三' : texts.length}次的原文` }),
      el('div', { class: 'cons-cols', style: `--runs:${texts.length}` }, texts.map((run, i) => el('div', { class: 'cons-col' },
        el('h4', { text: `第 ${i + 1} 次` }),
        (Array.isArray(run) ? run : [run]).map((t, j) => el('div', { class: 'cons-sec' },
          el('b', { text: (sections[j] && sections[j].title) || `段落 ${j + 1}` }),
          el('p', { text: t ?? '' }))))))),
    rep.note && el('p', { class: 'hint note', text: rep.note }));
  area.append(card);
  return card;
}

async function requestConsistency() {
  const btn = $('#consistency-btn');
  const area = $('#consistency-area');
  let birth;
  try { birth = readBirth($('#birth-form')); } catch (e) { notice(e.message, 'error'); $('#birth-panel').open = true; return; }
  if (!llmGuard()) return;
  const body = { system: state.readingSystem, birth: serverBirth(birth), runs: 3, ...schoolPayload(), ...llmPayload() };
  setBusy(btn, true, '解讀中…（會呼叫三次模型）');
  notice('');
  clear(area).append(el('div', { class: 'card consistency pending' }, el('h3', { text: '同一張盤問三次' }), el('div', { class: 'stream-box', text: '正在把同一張盤拿去問三次，比對方向與依據是否一致…' })));
  const seq = state.castSeq;
  try {
    const rep = await request(API.consistency, { method: 'POST', body });
    if (seq !== state.castSeq) return;               // 途中重新排盤：舊結果丟掉
    state.consistency = rep;
    state.readingKey = birthKey(birth);
    renderConsistency(rep);
  } catch (e) {
    if (seq !== state.castSeq) return;
    clear(area);
    if (e instanceof ApiError && e.code === 'needs_birth_time') {
      state.candidates = e.data.candidates || state.candidates;
      area.append(el('p', { class: 'empty', text: explainError(e) }));
      if (state.candidates) area.append(renderCandidates(state.candidates));
    } else {
      notice(explainError(e), 'error');
    }
  } finally {
    setBusy(btn, false);
  }
}

// ------------------------------------------------------------------ 合盤
function renderMiniChart(chart, label) {
  if (!chart) return el('div', { class: 'card' }, el('p', { class: 'empty', text: `${label}：無資料` }));
  const p = chart.payload || {};
  const dm = chart.facts.find((f) => f.id === 'bazi.day_master');
  return el('div', { class: 'card' },
    el('h3', {}, `${label}・${(chart.birth && chart.birth.name) || '命主'}`, schoolTitle(chart.school)),
    el('p', { class: 'subject', text: chart.subject }),
    renderPillars(p, { mini: true, chart, order: state.pillarOrder }),
    el('div', { class: 'kv' },
      el('div', {}, el('b', { text: '日主' }), el('span', { text: dm ? dm.value : (p.day_master || '—') })),
      el('div', {}, el('b', { text: '旺衰' }), el('span', { text: (p.strength || {}).label || '—' })),
      el('div', {}, el('b', { text: '喜用' }), el('span', { text: ((p.strength || {}).favourable || []).join('、') || '—' }))),
    warningsBlock(chart.warnings));
}

function renderSynastry(syn) {
  const area = clear($('#synastry-area'));
  const who = { a: (syn.a && syn.a.birth && syn.a.birth.name) || '甲方', b: (syn.b && syn.b.birth && syn.b.birth.name) || '乙方' };
  // 不打分數、不算淨值（使用者 2026-12-11：整個系統不判吉凶）
  append(area,
    el('div', { class: 'pair' }, renderMiniChart(syn.a, '甲'), renderMiniChart(syn.b, '乙')),
    syn.summary && el('div', { class: 'card' }, el('p', { class: 'text serif', text: syn.summary })),
    (syn.items || []).map((it) => renderSynastryItem(it, syn, who, (w) => [syn[w]])),
    renderZiweiSynastry(syn, who),
    syn.reading && el('div', { class: 'card' }, el('h3', { text: '合盤解讀' }), el('p', { class: 'text serif', style: 'white-space: pre-wrap', text: syn.reading })),
  );
}

/** 合盤比對項目卡；chartsFor(who) 決定 evidence 要去哪幾張盤找事實 */
function renderSynastryItem(it, syn, who, chartsFor) {
  return el('div', { class: `card item k-${it.kind}` },
    el('h3', {}, el('span', { class: `kind kind-${it.kind}`, text: it.kind }), it.title),
    el('p', { class: 'text', text: it.text }),
    evidenceBar((it.evidence || []).map((ev, i) => {
      const charts = chartsFor(ev.who);
      return { key: `${ev.who}:${ev.fact_id}:${i}`, who: who[ev.who] || ev.who, label: factLabel(ev.fact_id, charts), resolve: () => findFact(ev.fact_id, charts) };
    }), it.cards));
}

/** 紫微合盤小節（7-4）：兩人命宮／夫妻宮四格並排 ＋ ziwei_items；任一方缺時辰就只提示一行 */
function renderZiweiSynastry(syn, who) {
  if (!('a_ziwei' in syn) && !('b_ziwei' in syn) && !hasItems(syn.ziwei_items)) return null;   // 舊後端沒這些欄位：整節不顯示
  const az = syn.a_ziwei, bz = syn.b_ziwei;
  const head = el('h3', { class: 'ziwei-syn-title', text: '紫微合盤' });
  if (!az || !bz) return el('div', { class: 'card ziwei-syn' }, head, el('p', { class: 'hint', text: '紫微合盤需要兩人的出生時辰。' }));
  const palace = (chart, name) => ((chart.payload || {}).palaces || []).find((p) => p.name === name) || null;
  const tile = (chart, label, name) => {
    const p = palace(chart, name);
    const stars = (cls, list, title) => Array.isArray(list) && list.length > 0 && el('div', { class: `star-row ${cls}` }, el('span', { class: 'lbl', text: title }), list.map((s) => starWithHua(s, p.hua, null, p.brightness)));
    return el('div', { class: `palace syn-palace${name === '命宮' ? ' life' : ''}` },
      el('div', { class: 'p-head' }, el('span', { class: 'p-name', text: `${label}・${name}` }), el('span', { class: 'p-gz', text: p ? (p.gz || `${p.stem || ''}${p.branch || ''}`) : '' })),
      !p ? el('div', { class: 'major' }, el('span', { class: 'empty-star', text: '資料不足' })) : [
        el('div', { class: 'major' }, hasItems(p.major) ? p.major.map((s) => starWithHua(s, p.hua, null, p.brightness)) : el('span', { class: 'empty-star', text: '空宮' })),
        stars('lucky', p.lucky, '吉'),
        stars('unlucky', p.unlucky, '煞'),
        stars('other', p.other, '雜'),
      ]);
  };
  const items = Array.isArray(syn.ziwei_items) ? syn.ziwei_items : [];
  // evidence 的 who 決定看哪一張紫微盤；找不到再退回同一人的八字盤
  const chartsFor = (w) => [syn[`${w}_ziwei`], syn[w]];
  return [
    el('div', { class: 'card ziwei-syn' },
      head,
      el('p', { class: 'hint', text: '把兩人的命宮與夫妻宮擺在一起看：主星、吉星、煞星與生年四化。' }),
      el('div', { class: 'syn-palaces' },
        tile(az, who.a, '命宮'), tile(az, who.a, '夫妻宮'), tile(bz, who.b, '命宮'), tile(bz, who.b, '夫妻宮')),
      el('div', { class: 'hint legend' }, el('span', { class: 'hua hua-祿', text: '祿' }), ' ', el('span', { class: 'hua hua-權', text: '權' }), ' ', el('span', { class: 'hua hua-科', text: '科' }), ' ', el('span', { class: 'hua hua-忌', text: '忌' }), ' 生年四化・', el('span', { class: 'lucky', text: '吉星' }), '・', el('span', { class: 'unlucky', text: '煞星' })),
      items.length === 0 && el('p', { class: 'hint', text: '兩張紫微盤之間沒有特別的比對結果。' })),
    items.map((it) => renderSynastryItem(it, syn, who, chartsFor)),
  ];
}

async function requestSynastry() {
  const btn = $('#synastry-btn');
  let a, b;
  try { a = readBirth($('#birth-form')); b = readBirth($('#birth-form-b')); } catch (e) { notice(e.message + '（兩個人的出生日期都要填）', 'error'); return; }
  if (!llmGuard()) return;
  setBusy(btn, true, '合盤中…');
  notice('');
  if (state.synastryAbort) state.synastryAbort.abort();
  const ctrl = new AbortController();              // 「停止合盤」按鈕：中斷連線，後端跟著關掉往模型的串流
  state.synastryAbort = ctrl;
  $('#synastry-stop').hidden = false;
  try {
    const syn = await request(API.synastry, { method: 'POST', signal: ctrl.signal, body: { a: serverBirth(a), b: serverBirth(b), relation: ($('#syn-relation') || {}).value || 'love', ...schoolPayload(), ...llmPayload() } });
    localize(syn.a, a); localize(syn.b, b);
    state.synastry = syn;
    state.synastryKey = chatKey(a, b);             // 記住這份合盤是哪兩個人（只在本機比對）
    renderSynastry(syn);
  } catch (e) {
    if (ctrl.signal.aborted) notice('已停止這次合盤。可以修改資料或關係後，再按「合盤」。（停止前已經寫出來的部分仍會計費）', 'info');
    else notice(explainError(e), 'error');
  } finally {
    if (state.synastryAbort === ctrl) { state.synastryAbort = null; $('#synastry-stop').hidden = true; }
    setBusy(btn, false);
  }
}

// ------------------------------------------------------------------ 多人合盤（使用者 2027-01-01）：從名單挑 3–5 人；程式比對免費，AI 整體互動選用
const GROUP_LABELS = ['成員A', '成員B', '成員C', '成員D', '成員E'];
const synGroup = { data: null, names: null, ids: null, body: null, ai: null };
function setupSynGroup() {
  const seg = $('#syn-mode-seg');
  if (!seg) return;
  $$('.seg-btn', seg).forEach((b) => b.addEventListener('click', () => {
    const group = b.dataset.mode === 'group';
    $$('.seg-btn', seg).forEach((x) => x.classList.toggle('active', x === b));
    $('#syn-group').hidden = !group;
    $$('.syn-pair-only').forEach((x) => { x.hidden = group; });
    if (group) renderGroupPicker();
  }));
  $('#syn-group-btn').addEventListener('click', runSynGroup);
}
function renderGroupPicker() {
  const box = clear($('#syn-group-people'));
  const list = loadProfiles().filter((p) => p.kind !== 'company');
  if (list.length < 3) { box.append(el('p', { class: 'empty', text: `名單裡的個人盤只有 ${list.length} 個，至少要 3 個。請先在上方「出生資料」存進名單。` })); return; }
  const cur = ($('#birth-form .profile-select') || {}).value;
  const keep = new Set(synGroup.ids || (cur ? [cur] : []));
  for (const g of [...PROFILE_GROUPS, NO_GROUP]) {
    const ps = list.filter((p) => profileGroup(p) === g);
    if (!ps.length) continue;
    const row = el('div', { class: 'syn-group-row' }, el('span', { class: 'hint', text: `${g}：` }));
    for (const p of ps) {
      const cb = el('input', { type: 'checkbox', value: p.id });
      cb.checked = keep.has(p.id);
      cb.addEventListener('change', () => {
        const n = $$('#syn-group-people input:checked').length;
        if (n > 5) { cb.checked = false; notice('最多 5 個人。', 'error'); }
      });
      row.append(el('label', { class: 'syn-group-pick' }, cb, ` ${p.name}${p.birth_time || p.shichen ? '' : '（無時辰）'}`));
    }
    box.append(row);
  }
}
/** 代號 → 名字（成員A → 媽媽） */
function groupName(text) {
  let t = String(text ?? '');
  (synGroup.names || []).forEach((n, i) => { t = t.split(GROUP_LABELS[i]).join(n); });
  return t;
}
async function runSynGroup() {
  const ids = $$('#syn-group-people input:checked').map((x) => x.value);
  if (ids.length < 3 || ids.length > 5) { notice('請勾 3 到 5 個人。', 'error'); return; }
  const btn = $('#syn-group-btn');
  setBusy(btn, true, '比對中…');
  notice('');
  try {
    const ps = ids.map(profileById).filter(Boolean);
    const people = [];
    for (let i = 0; i < ps.length; i++) people.push({ label: GROUP_LABELS[i], birth: await birthFromProfile(ps[i]) });
    const body = { people, relation: $('#syn-group-relation').value, ...schoolPayload() };
    const data = await request(API.synGroup, { method: 'POST', body });
    Object.assign(synGroup, { data, names: ps.map((p) => p.name), ids, body, ai: null });
    renderSynGroup();
  } catch (e) { notice(explainError(e), 'error'); } finally { setBusy(btn, false); }
}
function renderSynGroup() {
  const area = clear($('#syn-group-area'));
  const d = synGroup.data;
  if (!d) return;
  const labels = d.members.map((m) => m.label);
  const nm = (lb) => groupName(lb);
  // 1. 誰對誰飛化表
  const table = el('table', { class: 'syn-matrix' });
  table.append(el('tr', {}, el('th', { text: '給 ＼ 收' }), labels.map((lb) => el('th', { text: nm(lb) }))));
  for (const g of labels) {
    const tr = el('tr', {}, el('th', { text: nm(g) }));
    for (const r of labels) {
      if (g === r) { tr.append(el('td', { class: 'self', text: '—' })); continue; }
      const fs = d.flows.filter((f) => f.giver === g && f.receiver === r);
      tr.append(el('td', {}, fs.length ? fs.map((f) => el('div', { class: `flow flow-${f.hua[1]}`, title: f.trait || '' },
        el('span', { class: `hua hua-${f.hua[1]}`, text: f.hua[1] }), ` ${f.palace.replace('宮', '')}`)) : el('span', { class: 'hint', text: '—' })));
    }
    table.append(tr);
  }
  const noZw = d.members.filter((m) => !m.has_ziwei).map((m) => nm(m.label));
  append(area, el('div', { class: 'card' },
    el('h3', { text: '誰對誰：生年四化飛進對方哪一宮' }),
    el('p', { class: 'hint', text: '橫列是給的人、直欄是收的人。祿＝照顧、好處；權＝督促、掌控；科＝面子、關注；忌＝牽掛、需要或壓力。不打分數、不判合不合。' }),
    noZw.length && el('p', { class: 'hint', text: `${noZw.join('、')}沒有出生時辰，沒有紫微飛化，表上那一列、那一欄是空的。` }),
    el('div', { class: 'syn-matrix-wrap' }, table)));
  // 飛化明細（含星曜特性）
  const detail = el('details', { class: 'card' }, el('summary', { text: `飛化明細（${d.flows.length} 條，含星曜特性）` }),
    el('ul', {}, d.flows.map((f) => el('li', { text: `${nm(f.giver)}的${f.star}${f.hua} → ${nm(f.receiver)}的${f.palace}` + (f.trait ? `：${f.trait.split('＝').slice(1).join('＝')}` : '') }))));
  area.append(detail);
  // 2. 每一對
  const pairBox = el('div', { class: 'card' }, el('h3', { text: '每一對的比對項目' }), el('p', { class: 'hint', text: '點一對展開，和兩人合盤看到的項目一樣。' }));
  for (const p of d.pairs) {
    const btn = el('button', { type: 'button', class: 'ptn', text: `${nm(p.a)} × ${nm(p.b)}` });
    const slot = el('div', { class: 'syn-pair-slot' });
    btn.addEventListener('click', () => {
      if (slot.firstChild) { clear(slot); btn.classList.remove('open'); return; }
      btn.classList.add('open');
      const items = [...p.items, ...p.ziwei_items];
      append(slot, items.map((it) => el('div', { class: `card item k-${it.kind}` },
        el('h3', {}, el('span', { class: `kind kind-${it.kind}`, text: it.kind }), groupName(it.title)), el('p', { class: 'text', text: groupName(it.text) }))),
        !p.ziwei_items.length && el('p', { class: 'hint', text: '其中一人沒有出生時辰，沒有紫微比對。' }),
        el('button', { type: 'button', class: 'btn small', text: '這一對做完整合盤（AI，照兩人合盤的價錢）', onclick: () => pairToFull(p) }));
    });
    pairBox.append(el('div', { class: 'syn-pair' }, btn, slot));
  }
  area.append(pairBox);
  // 3. AI 整體互動（選用）
  const aiCard = el('div', { class: 'card' }, el('h3', { text: 'AI 看整體互動' }));
  if (synGroup.ai) aiCard.append(el('p', { class: 'text serif', style: 'white-space: pre-wrap', text: groupName(synGroup.ai) }));
  else {
    const b = el('button', { type: 'button', class: 'btn', text: `請 AI 看整體互動（用自己的金鑰，${labels.length} 人約 1–3 元）` });
    b.addEventListener('click', async () => {
      if (!llmGuard()) return;
      setBusy(b, true, 'AI 寫作中…');
      try {
        const r = await request(API.synGroupAi, { method: 'POST', body: { ...synGroup.body, ...llmPayload() } });
        synGroup.ai = r.text;
        renderSynGroup();
      } catch (e) { notice(explainError(e), 'error'); setBusy(b, false); }
    });
    aiCard.append(b);
  }
  area.append(aiCard);
}
/** 某一對 → 兩人合盤：上方填第一人、第二個人填第二人，切回「兩人」後照原本流程合盤 */
async function pairToFull(p) {
  const ia = GROUP_LABELS.indexOf(p.a), ib = GROUP_LABELS.indexOf(p.b);
  const pa = profileById(synGroup.ids[ia]), pb = profileById(synGroup.ids[ib]);
  if (!pa || !pb) { notice('名單裡找不到這兩個人。', 'error'); return; }
  const fa = $('#birth-form'), fb = $('#birth-form-b');
  await fillFormFromProfile(fa, pa); $('.profile-select', fa).value = pa.id;
  noteFirstPerson();
  await fillFormFromProfile(fb, pb); $('.profile-select', fb).value = pb.id;
  const rel = $('#syn-relation'); if (rel) rel.value = $('#syn-group-relation').value;
  $('#syn-mode-seg [data-mode="pair"]').click();
  requestSynastry();
}

// ------------------------------------------------------------------ 對話
const ACTION_LABEL = { answer: '直接回答', recast: '重算流年', lookup: '查知識卡', refuse: '婉拒' };
const DEFAULT_SUGGESTIONS = ['我的性格有什麼特質？', '最近有桃花嗎？', '明年適合換工作嗎？', '我的財運怎麼看？', '正官是什麼意思？'];

// 「可以這樣問」：點一下就填進輸入框並送出
function renderSuggestions(list) {
  const box = $('#chat-suggestions');
  if (!box) return;
  box.replaceChildren(el('span', { class: 'hint', text: '可以這樣問：' }),
    ...list.map((q) => el('button', { type: 'button', class: 'chip', text: q, onclick: () => {
      $('#chat-form [name=message]').value = q;
      $('#chat-form').requestSubmit();
    } })));
}

/** 對話回覆的查核（命盤對照＋邊界查核，與解讀同一套規則）：通過一行小字，有問題逐句列出 */
function chatChecks(c) {
  const issues = [...((c.chart_check || {}).issues || []).map((i) => ({ ...i, kind: `命盤對照${i.system_zh ? '（' + i.system_zh + '）' : ''}` })),
    ...((c.boundary_check || {}).issues || []).map((i) => ({ ...i, kind: '邊界查核' }))];
  const dropped = Array.isArray(c.dropped) ? c.dropped : [];
  return el('div', { class: `chat-checks ${issues.length ? 'bad' : 'ok'}` },
    issues.length === 0 ? el('div', { text: '✓ 命盤對照、邊界查核通過' })
      : el('div', {}, el('div', { text: `⚠ 有 ${issues.length} 處需要留意（這幾句可能和命盤不符，請以命盤為準）：` }),
        el('ul', {}, issues.map((i) => el('li', {}, el('b', { text: `${i.kind}：` }), `${i.rule}`, el('span', { class: 'sent', text: `「${i.sentence}」` }))))),
    dropped.length > 0 && el('div', { class: 'dropped', text: `AI 引用了 ${dropped.length} 個不存在的依據，已略過。` }));
}

/** 對話回答查事實的順序：回答附帶的事實（重算年份、指定日期的流月流日不在畫面的盤上）→ 八字盤 → 紫微盤 */
const chatCharts = (extra) => [{ facts: extra.evidence_facts || [] }, state.charts.bazi, state.charts.ziwei];

function chatMessage(role, text, extra = {}) {
  const win = $('#chat-window');
  const node = el('div', { class: `msg ${role}` },
    extra.action && el('div', { class: `action ${extra.action}` }, ACTION_LABEL[extra.action] || extra.action,
      extra.byok === true && el('span', { class: 'cost byok', text: '🔑 自付', title: '這則回覆用你自己的金鑰，費用由你支付，不計入本站預算' }),
      Number(extra.cost_usd) > 0 && el('span', { class: 'cost', text: fmtUsd(extra.cost_usd), title: '這則回覆的模型費用' })),
    el('div', { class: 'msg-text', text }),
    extra.offline && el('div', { class: 'hint offline-hint', text: '⚠ 離線示範回覆，不是 AI。要 AI 回答請在「AI 設定」貼上金鑰並驗證。' }),
    extra.checks && chatChecks(extra.checks),
    extra.health && healthBlock(extra.health, { compact: true }),
    extra.question && extra.action !== 'refuse' && trackButton(() => ({ question: extra.question, conclusion: firstSentence(text),
      basis: resolveBasis(extra.evidence || [], [{ facts: extra.evidence_facts || [] }, state.charts.bazi, state.charts.ziwei]), source: '對話',
      snapshot: `問：${extra.question}\n\n答（${new Date().toISOString().slice(0, 10)}）：\n${text}`.slice(0, SNAPSHOT_MAX) })),
    (extra.evidence || extra.cards) && evidenceBar(
      (extra.evidence || []).map((id) => ({ key: id, label: factLabel(id, chatCharts(extra)), resolve: () => findFact(id, chatCharts(extra)) })),
      extra.cards),
    hasItems(extra.evidence) && proRef(extra.evidence, chatCharts(extra)));
  win.append(node);
  win.scrollTop = win.scrollHeight;
  return node;
}

/** 8-3 個資：顯示 session 編號，使用者可一鍵刪除伺服器上的對話與命盤 */
function renderSessionLine() {
  const win = $('#chat-window');
  if (!win || !state.chat.sessionId) return;
  const old = win.querySelector('.session-line'); if (old) old.remove();
  const sid = state.chat.sessionId;
  win.append(el('div', { class: 'msg sys session-line' },
    el('span', { text: `session ${sid}　` }),
    el('button', { type: 'button', class: 'linkish', text: '刪除我的資料', onclick: async () => {
      try {
        await request(`${API.chat}/${encodeURIComponent(sid)}`, { method: 'DELETE' });
        state.chat.sessionId = null;
        chatMessage('sys', '已刪除伺服器上的對話與命盤；下一句會重新開始。');
      } catch (e) { chatMessage('sys', explainError(e)); }
    } })));
  win.scrollTop = win.scrollHeight;
}

/** 換人了：清掉畫面上的舊對話，順手刪掉伺服器上上一個人的對話（失敗就算了），下一句用新的出生資料重開 */
function resetChatFor(birth) {
  if (state.chatAbort) state.chatAbort.abort();      // 換了人：還在等的回答直接停掉，不再花錢
  const old = state.chat.sessionId;
  state.chat.sessionId = null;
  state.chat.birthKey = null;
  if (old) request(`${API.chat}/${encodeURIComponent(old)}`, { method: 'DELETE' }).catch(() => {});
  const win = $('#chat-window');
  if (win && win.querySelector('.msg.user')) {
    win.replaceChildren();
    chatMessage('sys', `已換成「${describeBirth(birth)}」，對話重新開始。`);
  }
}
const birthKey = (b) => JSON.stringify(b);
const chatKey = (b, partner) => birthKey(b) + (partner ? `|合盤|${birthKey(partner)}` : '');

// ------------------------------------------------------------------ 現況背景（使用者 2026-12-11 選 A）
// 選填、預設不勾；每個人的文字存在這台電腦（localStorage），勾了才隨解讀／對話送出。大事紀不送 AI。
const SITUATION_KEY = 'bof.situation';
const loadSituations = () => { try { return JSON.parse(localStorage.getItem(SITUATION_KEY) || '{}') || {}; } catch { return {}; } };
function currentBirthKey() { try { return birthKey(readBirth($('#birth-form'))); } catch { return ''; } }
function bindSituation(box) {
  const use = box.querySelector('[data-situation-use]');
  const text = box.querySelector('[data-situation-text]');
  const body = box.querySelector('.situation-body');
  use.addEventListener('change', () => {
    body.hidden = !use.checked;
    if (use.checked) {                                  // 打開時帶入這個人上次寫的
      const k = currentBirthKey();
      if (box.dataset.owner !== k) { text.value = loadSituations()[k] || ''; box.dataset.owner = k; }   // 換了人：帶這個人自己的
      text.focus();
    }
  });
  text.addEventListener('input', () => {
    const k = currentBirthKey();
    if (!k) return;
    box.dataset.owner = k;
    const all = loadSituations();
    if (text.value.trim()) all[k] = text.value.trim().slice(0, 400); else delete all[k];
    try { localStorage.setItem(SITUATION_KEY, JSON.stringify(all)); } catch { /* 存不了就只用這一次 */ }
  });
}
/** 有勾而且有寫才回傳文字；寫的不是目前這個人（換了人）就改帶這個人自己的 */
function situationFor(sel, birth) {
  const box = $(sel);
  if (!box || !box.querySelector('[data-situation-use]').checked) return null;
  const text = box.querySelector('[data-situation-text]');
  const k = birthKey(birth);
  if (box.dataset.owner !== k) { text.value = loadSituations()[k] || ''; box.dataset.owner = k; }   // 不同人不混用
  return text.value.trim().slice(0, 400) || null;
}

async function sendChat(message) {
  const btn = $('#chat-btn');
  const body = { message };
  // 出生資料跟這段對話開始時不一樣（例如從名單換了人、沒按排盤）→ 先換人再問
  let current = null;
  try { current = readBirth($('#birth-form')); } catch { /* 下面沒有 session 時會提示 */ }
  let partner = null;                              // 合盤對話：第二個人（合盤分頁的表單）
  if ($('#chat-partner') && $('#chat-partner').checked) {
    try { partner = readBirth($('#birth-form-b')); } catch (e) { notice('合盤對話要先在「合盤」分頁填好第二個人的出生資料。', 'error'); return; }
  }
  const key = current ? chatKey(current, partner) : null;
  if (state.chat.birthKey && key && key !== state.chat.birthKey) resetChatFor(current);
  if (state.chat.sessionId) body.session_id = state.chat.sessionId;
  else {
    try { current = readBirth($('#birth-form')); body.birth = serverBirth(current); } catch (e) { notice('對話前請先在上方填好出生資料。', 'error'); $('#birth-panel').open = true; return; }
    if (partner) body.partner = serverBirth(partner);   // 只在開新對話時送；姓名不送
    Object.assign(body, schoolPayload());          // 第一句才排盤，流派跟著送；之後只靠 session_id
  }
  if (!llmGuard()) return;
  Object.assign(body, llmPayload());               // 自帶金鑰：伺服器不保存，所以每一句都要帶
  const situation = current && situationFor('#chat-situation', current);
  if (situation) body.situation = situation;       // 有勾才帶，每一句都要帶（伺服器不保存）
  chatMessage('user', message);
  const pending = chatMessage('bot pending', '…');
  setBusy(btn, true);
  if (state.chatAbort) state.chatAbort.abort();
  const ctrl = new AbortController();              // 「停止」按鈕：中斷連線，後端跟著關掉往模型的連線，這一句不存進對話紀錄
  state.chatAbort = ctrl;
  $('#chat-stop').hidden = false;
  try {
    const r = await request(API.chat, { method: 'POST', body, signal: ctrl.signal });
    pending.remove();
    const firstReply = !state.chat.sessionId;
    state.chat.sessionId = r.session_id || state.chat.sessionId;
    if (firstReply && body.birth) state.chat.birthKey = chatKey(current, partner);   // 記住這段對話是誰的盤（含姓名，只在本機比對；合盤對話連第二個人一起記）
    if (firstReply && r.chart_summary) {
      const cs = r.chart_summary;
      const txt = typeof cs === 'string' ? cs : Object.values(cs).join('　');
      chatMessage('sys', `命盤：${txt}`);
      renderSessionLine();                         // 8-3：session 編號＋「刪除我的資料」
    }
    chatMessage('bot', r.reply, { action: r.action, evidence: r.evidence, cards: r.cards, cost_usd: r.cost_usd, byok: r.byok, offline: r.action !== 'refuse' && !r.backend, checks: r.checks, health: r.health, question: message, evidence_facts: r.evidence_facts });
  } catch (e) {
    pending.remove();
    if (ctrl.signal.aborted) chatMessage('sys', '已停止這次回答，這一句不會記進對話。可以改好問題再送出。（停止前模型已處理的部分仍會計費）');
    else if (e instanceof ApiError && e.status === 400 && e.code === 'refused') chatMessage('bot', e.data.reply || e.message, { action: 'refuse' });
    else chatMessage('sys', explainError(e));
  } finally {
    if (state.chatAbort === ctrl) { state.chatAbort = null; $('#chat-stop').hidden = true; }
    setBusy(btn, false);
  }
}

async function loadPersona() {
  try {
    const p = await request(API.persona);
    state.persona = p;
    const name = p.name || p.persona || '命理師';
    const greeting = p.greeting || p.opening || p.intro || '';
    $('#persona-line').textContent = `${name}${p.title ? '・' + p.title : ''}${greeting ? '：' + greeting : ''}`;
    chatMessage('bot', greeting || `我是${name}。`);
    renderSuggestions(p.suggestions || DEFAULT_SUGGESTIONS);
  } catch (e) {
    $('#persona-line').textContent = explainError(e);
  }
}

// ------------------------------------------------------------------ 問事（占事）：用問事當下的時間起卦，不動出生資料
// 方法：梅花易數、小六壬、大六壬（後端 kind=question；梅花的六段換成占事的說法）。紀錄只存在這個瀏覽器（bof.questions）。
const ASK_KEY = 'bof.questions';
const ASK_MAX = 300;
const ASK_METHODS = { xiaoliuren: '小六壬', meihua: '梅花易數', liuren: '大六壬', zizhan: '紫占' };
const ASK_RENDER = { meihua: (c) => renderMeihua(c), xiaoliuren: (c) => renderXiaoliuren(c), liuren: (c) => renderLiuren(c), zizhan: (c) => renderZiwei(c) };
/** 紫占的問題類型：勾紫占才顯示；只顯示上方資料（個人或公司）那一組 */
function updateAskMatter() {
  const row = $('#ask-matter-row');
  if (!row) return;
  row.hidden = !$('#ask-form').querySelector('input[name=method][value=zizhan]').checked;
  const kind = isCompany($('#birth-form')) ? 'company' : 'person';
  for (const g of $('#ask-matter').querySelectorAll('optgroup')) { g.hidden = g.dataset.kind !== kind; g.disabled = g.hidden; }
  if ($('#ask-matter').selectedOptions[0] && $('#ask-matter').selectedOptions[0].disabled) $('#ask-matter').value = '';
}

/** 現在的本地日期與時間 → 表單 */
function setAskNow() {
  const f = $('#ask-form');
  if (!f) return;
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  f.elements.date.value = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  f.elements.time.value = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function cleanQuestion(q) {
  if (!q || typeof q !== 'object' || typeof q.question !== 'string' || !q.question.trim()) return null;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(q.date || '')) return null;
  const sec = (s) => ({ title: String(s.title || ''), direction: String(s.direction || ''), text: String(s.text || '') });
  return {
    id: String(q.id || Date.now().toString(36)), asked_at: String(q.asked_at || ''), question: q.question.trim().slice(0, 200),
    date: q.date, time: String(q.time || ''), place: String(q.place || ''), outcome: String(q.outcome || '').slice(0, 1000),
    actual_month: /^\d{4}-\d{2}$/.test(q.actual_month || '') ? q.actual_month : '',      // 紫占應期對照：實際發生月份（2026-12-17）
    results: (Array.isArray(q.results) ? q.results : []).filter((r) => r && ASK_METHODS[r.system]).map((r) => ({
      system: r.system, subject: String(r.subject || ''), checks: String(r.checks || ''),
      question: r.question && typeof r.question === 'object' ? { name: String(r.question.name || ''), main: String(r.question.main || ''),
        judge: String(r.question.judge || ''), level: { 壓力: String((r.question.level || {})['壓力'] || ''), 推力: String((r.question.level || {})['推力'] || '') },
        yingqi: cleanYingqi(r.question.yingqi) } : undefined,
      timing: (Array.isArray(r.timing) ? r.timing : []).filter((t) => t && typeof t === 'object').slice(0, 4)
        .map((t) => ({ id: String(t.id || ''), label: String(t.label || ''), value: String(t.value || ''), note: String(t.note || '') })),
      sections: (Array.isArray(r.sections) ? r.sections : []).map(sec), disclaimer: String(r.disclaimer || '') })),
  };
}
/** 紫占應期（存進問事紀錄的部分）：單位、範圍、應期月份、隨便猜會中的比例 */
function cleanYingqi(y) {
  if (!y || typeof y !== 'object') return null;
  const ymd = (x) => (/^\d{4}-\d{2}-\d{2}$/.test(x || '') ? x : '');
  const w = y.window || {};
  return { unit: y.unit === '日' ? '日' : '月', window: { start: ymd(w.start), end: ymd(w.end), text: String(w.text || '') },
    months: (Array.isArray(y.months) ? y.months : []).slice(0, 8).map((m) => ({ text: String(m.text || ''), start: ymd(m.start), end: ymd(m.end),
      side: String(m.side || ''), level: String(m.level || '') })).filter((m) => m.start && m.end),
    chance: typeof y.chance === 'number' ? y.chance : null };
}
/** 實際發生月份（YYYY-MM）有沒有碰到應期的任何一段 */
function yingqiHit(y, ym) {
  return (y.months || []).some((m) => m.start.slice(0, 7) <= ym && ym <= m.end.slice(0, 7));
}
function loadQuestions() {
  try { const raw = JSON.parse(localStorage.getItem(ASK_KEY) || '[]'); return Array.isArray(raw) ? raw.map(cleanQuestion).filter(Boolean) : []; }
  catch { return []; }
}
function saveQuestions(list) {
  try {
    list.sort((a, b) => (b.asked_at || '').localeCompare(a.asked_at || ''));
    localStorage.setItem(ASK_KEY, JSON.stringify(list.slice(0, ASK_MAX)));
    return true;
  } catch { notice('無法儲存問事紀錄（瀏覽器可能關閉了網站資料儲存）。', 'error'); return false; }
}

/** 一個方法的結果：標題＋卦象（可收合）＋查核＋六段 */
function askResultCard(system, chart, reading) {
  const charts = chart ? [chart] : null;
  const cost = reading.cost_usd != null ? costLine(reading) : '';
  return el('div', { class: 'ask-result' },
    el('h2', { class: 'ask-method' }, ASK_METHODS[system], cost && el('span', { class: 'cost', text: cost })),
    offlineBanner(reading),
    chart && el('details', { class: 'ask-chart' }, el('summary', { text: system === 'zizhan' ? '看占盤' : '看卦象（程式起卦的每一步）' }), ASK_RENDER[system](chart)),
    system === 'zizhan' && reading.question && reading.question.name && el('p', { class: 'hint question-judged',
      text: `程式判斷：問的是「${reading.question.name}」，看占盤的${reading.question.main}；壓力${(reading.question.level || {})['壓力'] || '—'}、推力${(reading.question.level || {})['推力'] || '—'}，判定「${reading.question.judge || '—'}」。`
        + '判斷錯了可以在「紫占問題類型」手動選，再問一次。' }),
    readingWarnings(reading),
    reading.checks && typeof reading.checks === 'object' ? renderChecks(reading.checks) : (reading.checks ? el('p', { class: 'hint', text: `查核：${reading.checks}` }) : null),
    system === 'zizhan' && timingBlock(reading.timing, { title: '🗓 應期（程式判定）',
      hint: '從問事當下往後，逐月（範圍在一個月內時逐日）看那個月（日）的四化打到占盤主看宮位的輕重。吉看最有利、凶看最該注意、吉凶參半兩邊都列。只說時間傾向，不保證哪一天一定發生。' }),
    sectionCards(reading.sections, charts),
    reading.disclaimer && el('p', { class: 'disclaimer', text: reading.disclaimer }));
}

async function askQuestion() {
  const f = $('#ask-form');
  const question = (f.elements.question.value || '').trim();
  const methods = [...f.querySelectorAll('input[name=method]:checked')].map((x) => x.value);
  if (!question) { notice('請先寫下想問的事。', 'error'); f.elements.question.focus(); return; }
  if (!methods.length) { notice('請至少勾一個方法。', 'error'); return; }
  if (!f.elements.date.value || !f.elements.time.value) { notice('請填起卦的日期與時間（可按「用現在的時間」）。', 'error'); return; }
  if (!llmGuard()) return;
  const birth = { kind: 'question', birth_date: f.elements.date.value, birth_time: f.elements.time.value.slice(0, 5) };
  const place = (f.elements.place.value || '').trim() || '台北';   // 留空＝台北
  birth.place = place;
  const btn = $('#ask-btn');
  const area = clear($('#ask-area'));
  area.append(el('p', { class: 'subject reading-head', text: `問：${question}　（${birth.birth_date} ${birth.birth_time}${place ? '・' + place : ''} 起卦）` }));
  setBusy(btn, true, '起卦中…');
  notice('');
  if (state.askAbort) state.askAbort.abort();
  const ctrl = new AbortController();              // 「停止」按鈕：中斷連線，後端跟著關掉往模型的串流
  state.askAbort = ctrl;
  $('#ask-stop').hidden = false;
  const entry = { id: Date.now().toString(36), asked_at: new Date().toISOString(), question, date: birth.birth_date, time: birth.birth_time, place, outcome: '', results: [] };
  for (const system of methods) {
    if (ctrl.signal.aborted) break;
    const live = el('div', { class: 'stream-box' });                 // 和解讀一樣邊寫邊顯示
    const slot = el('div', { class: 'card' }, el('h3', { text: `${ASK_METHODS[system]}：起卦、解讀中…` }), live);
    area.append(slot);
    try {
      let b = birth, extra = {};
      if (system === 'zizhan') {                     // 紫占：性別用上方出生資料（使用者 2026-12-17）
        const gender = ($('#birth-form').elements.gender || {}).value || '';
        if (!gender) throw new Error('紫占要用上方資料的性別，請先在上方出生資料填性別。');
        b = { ...birth, gender };
        extra = { owner: isCompany($('#birth-form')) ? 'company' : 'person', matter: $('#ask-matter').value || null };
      }
      const chart = await request(API.cast, { method: 'POST', body: { system, birth: b, ...schoolPayload() }, signal: ctrl.signal });
      const body = { system, birth: b, focus: question, ...extra, ...schoolPayload(), ...llmPayload() };
      let reading;
      try {                                        // 串流：按停止時後端會關掉往模型的連線、不再計費
        reading = await streamReading(body, (t) => { live.textContent += t; }, ctrl.signal);
      } catch (e) {
        if (ctrl.signal.aborted || e instanceof ApiError) throw e;   // 使用者停止、或後端回了錯誤：不要再跑一次
        reading = await request(API.reading, { method: 'POST', body, signal: ctrl.signal });   // 串流不可用才退回一般模式
      }
      slot.replaceWith(askResultCard(system, chart, reading));
      entry.results.push({ system, subject: reading.subject || '', checks: (reading.checks && reading.checks.summary) || '',
        question: system === 'zizhan' && reading.question ? { name: reading.question.name || '', main: reading.question.main || '', judge: reading.question.judge || '',
          level: reading.question.level || {}, yingqi: reading.question.yingqi || null } : undefined,
        timing: system === 'zizhan' ? (reading.timing || []) : [],
        sections: (reading.sections || []).map((s) => ({ title: s.title, direction: s.direction, text: s.text })), disclaimer: reading.disclaimer || '' });
    } catch (e) {
      if (ctrl.signal.aborted) {
        slot.replaceWith(el('div', { class: 'card' }, el('h3', { text: ASK_METHODS[system] }),
          el('p', { class: 'empty', text: '已停止這次問事，後面勾的方法也不會再算。（停止前已經寫出來的部分仍會計費）' })));
        break;
      }
      const msg = e instanceof ApiError && e.code === 'refused' ? (e.data.reply || e.message) : explainError(e);
      slot.replaceWith(el('div', { class: 'card' }, el('h3', { text: ASK_METHODS[system] }), el('p', { class: 'empty', text: msg })));
      if (e instanceof ApiError && e.code === 'refused') break;          // 越界的問題：其他方法也不用再問
    }
  }
  if (state.askAbort === ctrl) { state.askAbort = null; $('#ask-stop').hidden = true; }
  if (entry.results.length) {
    const list = loadQuestions();
    list.push(entry);
    if (saveQuestions(list)) renderAskHistory();
    area.append(el('p', { class: 'hint', text: '已存進下方的「問事紀錄」。事情有結果後，可以回來寫下「後來結果」對照。' }));
  }
  setBusy(btn, false);
}

function renderAskHistory() {
  const box = $('#ask-history-list');
  if (!box) return;
  const list = loadQuestions();
  $('#ask-history-brief').textContent = list.length ? `共 ${list.length} 筆` : '尚無紀錄';
  clear(box);
  if (!list.length) { box.append(el('p', { class: 'empty', text: '還沒有問事紀錄。' })); return; }
  box.append(zizhanStats(list));
  for (const q of list) {
    const tags = q.results.map((r) => {
      const d = (r.sections[0] || {}).direction || '—';
      return el('span', { class: `dir dir-tag-${d}`, text: `${ASK_METHODS[r.system]} ${d}` });
    });
    const outcome = el('textarea', { class: 'ask-outcome', rows: '2', maxlength: '1000', placeholder: '後來結果（例：順利簽約，但延了兩週）' });
    outcome.value = q.outcome || '';
    const saveField = (field, value, quiet) => {
      const all = loadQuestions();
      const it = all.find((x) => x.id === q.id);
      if (!it || it[field] === value) return;
      it[field] = value;
      if (saveQuestions(all) && !quiet) notice('已儲存。', 'ok');
    };
    let timer = null;                                  // 邊打字邊自動存（使用者 2026-12-17）：停下來 0.8 秒就存，離開輸入框時再確認一次
    outcome.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => saveField('outcome', outcome.value.trim(), true), 800); });
    outcome.addEventListener('change', () => { clearTimeout(timer); saveField('outcome', outcome.value.trim(), false); });
    const zz = q.results.find((r) => r.system === 'zizhan' && r.question && r.question.yingqi);
    let actual = null;
    if (zz && zz.question.yingqi.unit === '月') {       // 紫占應期對照：實際發生月份
      const inp = el('input', { type: 'month', value: q.actual_month || '' });
      inp.addEventListener('change', () => { saveField('actual_month', /^\d{4}-\d{2}$/.test(inp.value) ? inp.value : '', false); renderAskHistory(); });
      const y = zz.question.yingqi;
      actual = el('label', { class: 'ask-actual' }, '實際發生月份（紫占應期對照）', inp,
        q.actual_month && el('span', { class: `dir dir-tag-${yingqiHit(y, q.actual_month) ? '吉' : '平'}`,
          text: yingqiHit(y, q.actual_month) ? '應期算中' : '應期沒中' }),
        el('small', { class: 'hint', text: `應期：${y.months.map((m) => m.text).join('；') || '沒有特別集中的月份'}` }));
    }
    box.append(el('div', { class: 'ask-item' },
      el('div', { class: 'ask-item-head' },
        el('strong', { text: q.question }),
        el('span', { class: 'hint', text: `${q.date} ${q.time}${q.place ? '・' + q.place : ''}` }), ...tags),
      outcome,
      actual,
      el('div', { class: 'profile-actions' },
        el('button', { type: 'button', class: 'btn small', text: '查看解讀', onclick: () => {
          const area = clear($('#ask-area'));
          area.append(el('p', { class: 'subject reading-head', text: `問：${q.question}　（${q.date} ${q.time}${q.place ? '・' + q.place : ''} 起卦）` }),
            ...q.results.map((r) => askResultCard(r.system, null, r)));
          area.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } }),
        el('button', { type: 'button', class: 'btn small', text: '刪除', onclick: () => {
          if (!confirm(`確定要刪除這筆問事紀錄嗎？\n${q.question}`)) return;
          if (saveQuestions(loadQuestions().filter((x) => x.id !== q.id))) { renderAskHistory(); notice('已刪除這筆問事紀錄。', 'ok'); }
        } }))));
  }
}

/** 紫占應期對照（使用者 2026-12-17）：有回填實際發生月份的紫占，算中幾件、隨便猜平均會中幾成；20 件以上才考慮修規則 */
const ZIZHAN_MIN = 20;
function zizhanStats(list) {
  const done = [];
  let pending = 0;
  for (const q of list) {
    const r = q.results.find((x) => x.system === 'zizhan' && x.question && x.question.yingqi && x.question.yingqi.unit === '月');
    if (!r) continue;
    if (!q.actual_month) { pending += 1; continue; }
    done.push({ hit: yingqiHit(r.question.yingqi, q.actual_month), chance: r.question.yingqi.chance || 0 });
  }
  if (!done.length && !pending) return null;
  const hits = done.filter((x) => x.hit).length;
  const pct = (x) => `${Math.round(x * 100)}%`;
  const chance = done.length ? done.reduce((a, x) => a + x.chance, 0) / done.length : 0;
  return el('div', { class: 'card ask-stats' },
    el('h3', { text: '紫占應期對照' }),
    el('p', { text: done.length
      ? `已回填 ${done.length} 件，應期算中 ${hits} 件（${pct(hits / done.length)}）；隨便猜平均也會中 ${pct(chance)}。`
      : '還沒有回填實際發生月份的紫占。' }),
    el('small', { class: 'hint', text: `還有 ${pending} 件紫占沒填實際發生月份。範圍在一個月內（逐日）的紫占不列入月份對照。`
      + `累積 ${ZIZHAN_MIN} 件以上才考慮修改應期規則（目前 ${done.length} 件），不會自動改。` }));
}

function exportQuestions() {
  const list = loadQuestions();
  if (!list.length) { notice('問事紀錄是空的，沒有東西可以匯出。', 'error'); return; }
  const data = { type: 'bof-questions', version: 1, exported_at: new Date().toISOString(), questions: list };
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const a = el('a', { href: url, download: `問事紀錄-${new Date().toISOString().slice(0, 10)}.json` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function importQuestions(file) {
  try {
    const data = JSON.parse(await file.text());
    if (!data || data.type !== 'bof-questions' || !Array.isArray(data.questions)) throw new Error('bad');
    const incoming = data.questions.map(cleanQuestion).filter(Boolean);
    if (!incoming.length) { notice('檔案裡沒有可用的問事紀錄。', 'error'); return; }
    const list = loadQuestions();
    const ids = new Set(list.map((x) => x.id));
    const fresh = incoming.filter((x) => !ids.has(x.id));
    if (!confirm(`要匯入 ${fresh.length} 筆新的問事紀錄嗎？（已經有的 ${incoming.length - fresh.length} 筆會略過）`)) return;
    if (saveQuestions(list.concat(fresh))) { renderAskHistory(); notice(`已匯入 ${fresh.length} 筆問事紀錄。`, 'ok'); }
  } catch { notice('這個檔案不是問事紀錄的備份（.json）。', 'error'); }
}

function setupAsk() {
  const f = $('#ask-form');
  if (!f) return;
  setAskNow();
  $('#ask-now').addEventListener('click', setAskNow);
  f.querySelectorAll('input[name=method]').forEach((x) => x.addEventListener('change', updateAskMatter));
  $('#birth-form').addEventListener('change', updateAskMatter);      // 上方改成公司盤或個人盤：紫占問題類型跟著換組
  updateAskMatter();
  f.addEventListener('submit', (e) => { e.preventDefault(); askQuestion(); });
  $('#ask-export').addEventListener('click', exportQuestions);
  const file = $('#ask-file');
  $('#ask-import').addEventListener('click', () => file.click());
  file.addEventListener('change', () => { if (file.files[0]) importQuestions(file.files[0]); file.value = ''; });
  renderAskHistory();
}

// ------------------------------------------------------------------ 初始化
// 解讀後端狀態：讓使用者一眼看出現在是接哪家 AI、哪個模型，還是離線示範
async function loadAiStatus() {
  if (!$('#ai-status')) return;
  try { state.health = await request(API.health); state.healthError = null; }
  catch (e) { state.health = null; state.healthError = e; }
  renderAiStatus();
}

/** 頁首狀態列：自帶金鑰模式顯示自帶（金色）；否則照 /api/health 顯示站台的 AI */
function renderAiStatus() {
  const box = $('#ai-status');
  if (!box) return;
  box.onclick = null; box.style.cursor = '';
  if (llmActive()) {
    const entry = llmBackendEntry() || {};
    const label = llmShortLabel(state.llm.label || entry.label || state.llm.backend);
    const model = state.llm.model || entry.default_model || '';
    let text = `🔑 自帶金鑰：${label}・${model}`;
    if (state.llm.verified && state.llm.served) text += `（實際服務 ${state.llm.served}）`;
    else if (!llmReady()) text += '（尚未填金鑰）';
    else text += '（尚未驗證）';
    box.title = '費用由你的金鑰支付，不計入本站預算；金鑰只存在你的瀏覽器，伺服器不保存。';
    box.className = 'ai-status byok';
    box.replaceChildren(el('span', { class: 'dot' }), document.createTextNode(text));
    return;
  }
  box.title = '解讀後端狀態（來自 /api/health）';
  if (!state.health) {
    box.className = 'ai-status down';
    box.replaceChildren(el('span', { class: 'dot' }), document.createTextNode('連不上後端：' + (state.healthError ? explainError(state.healthError) : '')));
    return;
  }
  {
    const h = state.health;
    let cls = 'offline', text;
    if (h.maintenance) { cls = 'down'; text = '命理師暫時休息中（維護模式）'; }
    else if (h.backend && h.backend !== 'mock') {
      cls = 'live';
      const mi = h.model_info || {};
      const served = mi.served || h.model || '';
      const name = mi.served_name || mi.name || '';
      // 例：AI 解讀：DeepSeek・deepseek-flash（DeepSeek-V4.1-Flash）；設定的是別名時標出來
      text = `AI 解讀：${h.provider || h.backend}・${served}${name && name !== served ? `（${name}）` : ''}`;
      if (mi.configured && mi.served && mi.configured !== mi.served) text += `　← 設定 ${mi.configured}`;
      if (mi.error) { cls = 'down'; text = `AI 連線失敗（${h.provider || h.backend}・${h.model}）：${mi.error}`; }
      box.title = [
        mi.configured && `設定的模型：${mi.configured}`,
        mi.served && `實際服務：${mi.served}${mi.served_name ? '（' + mi.served_name + '）' : ''}`,
        mi.context_window && `context window：${Number(mi.context_window).toLocaleString()} tokens`,
        mi.max_output_tokens && `最大輸出：${Number(mi.max_output_tokens).toLocaleString()} tokens`,
        mi.created && `發布：${mi.created}`,
        mi.fingerprint && `system_fingerprint：${mi.fingerprint}`,
        mi.note && mi.note.trim(),
        (mi.available || []).length && '點一下看此金鑰可用的模型',
      ].filter(Boolean).join('\n');
      if ((mi.available || []).length) {
        box.style.cursor = 'pointer';
        box.onclick = () => {
          const list = mi.available.map((m) => `${m.id}${m.name && m.name !== m.id ? '　' + m.name : ''}${m.context_window ? '　' + Number(m.context_window).toLocaleString() + ' ctx' : ''}`);
          notice(`此金鑰可用的模型（${h.provider}）：\n` + list.join('\n') + '\n\n改 .env 的 LLM_MODEL 即可切換', 'ok');
        };
      }
    }
    else text = '離線示範模式：未接 AI 金鑰，解讀由程式依盤面事實組出';
    box.className = `ai-status ${cls}`;
    box.replaceChildren(el('span', { class: 'dot' }), document.createTextNode(text));
  }
}

// 今日用量（9-1）：次數／上限、費用／預算、各模型平均每份費用、最近幾筆
async function showUsage() {
  const link = $('#usage-link');
  if (link) link.setAttribute('aria-busy', 'true');
  try {
    const u = await request(API.usage);
    const log = u.cost_log || {};
    const byModel = Object.entries(log.by_model || {});
    const rows = (Array.isArray(log.rows) ? log.rows : []).slice(-5).reverse();
    const kv = (label, value) => el('div', {}, el('b', { text: label }), el('span', { text: value }));
    const hhmm = (t) => { const m = String(t || '').match(/T(\d{2}:\d{2})/); return m ? m[1] : String(t || ''); };
    openDialog(
      el('h3', { text: `今日用量${u.day ? '・' + u.day : ''}` }),
      el('div', { class: 'kv usage-kv' },
        kv('解讀次數', `${u.total_readings ?? '—'} / ${u.cap ?? '—'}`),
        kv('費用', `${fmtUsd(u.cost_usd)} / ${u.budget_usd != null ? '$' + Number(u.budget_usd).toFixed(2) : '—'}`),
        u.per_ip_limit != null && kv('每人上限', `${u.per_ip_limit} 次`),
        u.distinct_ips != null && kv('今日人數', `${u.distinct_ips}`),
        u.maintenance && kv('維護模式', '開啟')),
      el('h4', { class: 'dtitle', text: '各模型平均每份' }),
      byModel.length === 0 ? el('p', { class: 'hint', text: '還沒有任何模型呼叫紀錄（離線示範不計費）。' })
        : el('div', { class: 'tscroll' }, el('table', { class: 'dtable usage-table' },
          el('thead', {}, el('tr', {}, ['模型', '次數', '平均', '合計', 'in / out tok'].map((t) => el('th', { text: t })))),
          el('tbody', {}, byModel.map(([name, m]) => el('tr', {},
            el('td', { class: 'name', text: name }), el('td', { class: 'num', text: m.count ?? '—' }),
            el('td', { class: 'num', text: fmtUsd(m.avg_usd) }), el('td', { class: 'num', text: fmtUsd(m.usd) }),
            el('td', { class: 'num', text: `${fmtTok(m.input_tokens)} / ${fmtTok(m.output_tokens)}` })))))),
      el('h4', { class: 'dtitle', text: '最近 5 筆' }),
      rows.length === 0 ? el('p', { class: 'hint', text: '沒有紀錄。' })
        : el('div', { class: 'tscroll' }, el('table', { class: 'dtable usage-table' },
          el('thead', {}, el('tr', {}, ['時間', '類型', '模型', 'in / out', '費用'].map((t) => el('th', { text: t })))),
          el('tbody', {}, rows.map((r) => el('tr', {},
            el('td', { text: hhmm(r.time) }), el('td', { text: r.kind || '' }), el('td', { class: 'name', text: r.model || r.backend || '' }),
            el('td', { class: 'num', text: `${fmtTok(r.input_tokens)} / ${fmtTok(r.output_tokens)}${Number(r.cache_read_tokens) > 0 ? '＋快取' : ''}` }),
            el('td', { class: 'num', text: fmtUsd(r.usd) })))))),
    );
  } catch (e) {
    notice('讀不到今日用量：' + explainError(e), 'error');
  } finally {
    if (link) link.removeAttribute('aria-busy');
  }
}

// ------------------------------------------------------------------ 驗證日誌（存在這個瀏覽器，不上傳；匯出名單時一起備份）
// 每個個案（名單裡的稱呼）一本：大事紀（已發生的事）與問事追蹤（問了什麼、當時怎麼推、日後回填）。
// 依據在記錄當下存一份快照（id＋標籤＋內容），以後規則改了，也看得到當初根據什麼。系統不會自動改規則。
const JOURNAL_KEY = 'bof.journal';
const JOURNAL_RESULTS = ['還在觀察', '準', '部分準', '不準', '沒發生'];
const JOURNAL_CATEGORIES = ['事業', '財務', '感情婚姻', '健康', '家庭', '學業考試', '休閒興趣', '外出旅行', '搬遷置產', '文書法律', '人際合作', '其他'];   // 休閒興趣：2026-12-21 使用者加（興趣課、才藝、寵物、玩樂；照使用者流派看子女宮）；外出旅行：同日加（出國、旅遊、出差，看遷移宮）
const OLD_CATEGORY = { ['官' + '非是非']: '文書法律' };      // 舊類別名（2026-12-17 使用者改名）：讀取時自動轉換
// 大事紀的性質（使用者 2026-12-17：必填，回測時壓力事件對照壓力、好事對照推力）
const JOURNAL_NATURES = ['好事', '壓力事件', '兩者都有'];
// 事項：和後端問題模式（fortune/reading/question_reading.py）的事項一致（tests 會比對）
const MATTERS = {
  person: [['docs', '文書申請'], ['startup', '創業合夥'], ['work', '工作'], ['love', '感情'], ['money', '錢財'], ['house', '房子'],
    ['study', '考試學業'], ['health', '健康'], ['travel', '出外'], ['people', '人際'], ['parents', '父母長輩'], ['kids', '子女']],
  company: [['bank', '銀行與文書'], ['plant', '廠房與資產'], ['partner', '合作與客戶'], ['staff', '員工'], ['market', '市場與展店'],
    ['finance', '財務'], ['ops', '營運']],
};
// 類別 → 預設事項（「家庭」要自己選父母、子女或房子；「其他」不預設；「休閒興趣」帶子女、「外出旅行」帶出外，公司盤這兩類不預設）
const CATEGORY_MATTER = {
  person: { 事業: 'work', 財務: 'money', 感情婚姻: 'love', 健康: 'health', 學業考試: 'study', 休閒興趣: 'kids', 外出旅行: 'travel', 搬遷置產: 'house', 文書法律: 'docs', 人際合作: 'people' },
  company: { 事業: 'ops', 財務: 'finance', 人際合作: 'partner', 搬遷置產: 'plant', 文書法律: 'bank' },
};
const MATTER_NAME = Object.fromEntries([...MATTERS.person, ...MATTERS.company]);
const YM = /^\d{4}-\d{2}$/;
/** 年月統一成 YYYY-MM：Safari 的年月欄位可能是一般文字框，「2020/10」「2020年10月」「2020-1」都收 */
const toYM = (v) => { const m = String(v || '').trim().match(/^(\d{4})\s*[-/.年]\s*(\d{1,2})\s*月?$/); return m && +m[2] >= 1 && +m[2] <= 12 ? `${m[1]}-${m[2].padStart(2, '0')}` : ''; };
/** 年月日統一成 YYYY-MM-DD（日期欄位可能是文字框：「2027/3/15」「2027年3月15日」都收）；看不懂回空字串 */
const toYMD = (v) => {
  const m = String(v || '').trim().match(/^(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*[日號]?$/);
  if (!m) return '';
  const d = new Date(+m[1], +m[2] - 1, +m[3]);
  return d.getMonth() === +m[2] - 1 && d.getDate() === +m[3] ? `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}` : '';
};
const thisMonth = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
const str = (v, n) => String(v ?? '').trim().slice(0, n);

function cleanBasis(b) {
  if (!b || typeof b !== 'object' || !b.id) return null;
  return { system: str(b.system, 20), system_zh: str(b.system_zh, 20), id: str(b.id, 120), label: str(b.label, 120), value: str(b.value, 600), note: str(b.note, 400) };
}
/** 程式當時的判斷（回測用，只看紫微）：只留認得的欄位 */
function cleanJudge(j) {
  if (!j || typeof j !== 'object' || !MATTER_NAME[j.matter]) return null;
  const lv = (o) => ({ 壓力: str((o || {}).壓力, 4), 推力: str((o || {}).推力, 4) });
  const num = (x) => (Number.isFinite(+x) ? +x : 0);
  const list = (xs) => (Array.isArray(xs) ? xs : []).slice(0, 3).map((x) => ({ text: str(x && x.text, 200), source: str(x && x.source, 100) }));
  const y = j.year || {}, m = j.month;
  return {
    system: 'ziwei', matter: j.matter, name: str(j.name, 20), main: str(j.main, 10), lunar_year: num(j.lunar_year),
    year: { level: lv(y.level), score: { 壓力: num((y.score || {}).壓力), 推力: num((y.score || {}).推力) }, cause: list(y.cause), push: list(y.push) },
    month: m && typeof m === 'object' ? {
      label: str(m.label, 60), neg: num(m.neg), pos: num(m.pos), rank_neg: num(m.rank_neg), rank_pos: num(m.rank_pos), months: num(m.months),
      flag_bad: num(m.flag_bad), flag_good: num(m.flag_good), chance_bad: num(m.chance_bad), chance_good: num(m.chance_good),
      is_bad_top: !!m.is_bad_top, is_good_top: !!m.is_good_top, level_neg: str(m.level_neg, 4), level_pos: str(m.level_pos, 4),
      why_neg: (Array.isArray(m.why_neg) ? m.why_neg : []).slice(0, 6).map((x) => str(x, 80)),
      why_pos: (Array.isArray(m.why_pos) ? m.why_pos : []).slice(0, 6).map((x) => str(x, 80)),
    } : null,
    // 感情、子女：當年小限有沒有打到（2026-12-23，只記錄、不計分）
    xiaoxian: j.xiaoxian && typeof j.xiaoxian === 'object' ? {
      hit: (Array.isArray(j.xiaoxian.hit) ? j.xiaoxian.hit : []).slice(0, 4).map((x) => str(x, 30)),
      shaji: num(j.xiaoxian.shaji), life: str(j.xiaoxian.life, 30), palace: str(j.xiaoxian.palace, 30),
    } : null,
  };
}
function cleanEntry(e) {
  if (!e || typeof e !== 'object' || !['event', 'track'].includes(e.type) || !(str(e.profile_id, 40) || str(e.profile, 60)) || !str(e.title, 300)) return null;
  const category = OLD_CATEGORY[e.category] || e.category;
  return {
    id: str(e.id, 40) || `j${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
    profile_id: str(e.profile_id, 40), profile: str(e.profile, 60), type: e.type, created_at: str(e.created_at, 40), source: str(e.source, 10) || '手動',
    date: YM.test(e.date || '') || /^\d{4}-\d{2}-\d{2}$/.test(e.date || '') ? e.date : '', title: str(e.title, 300), conclusion: str(e.conclusion, 300),
    period_from: YM.test(e.period_from || '') ? e.period_from : '', period_to: YM.test(e.period_to || '') ? e.period_to : '',
    basis: (Array.isArray(e.basis) ? e.basis : []).map(cleanBasis).filter(Boolean).slice(0, 60),
    result: JOURNAL_RESULTS.includes(e.result) ? e.result : '', result_note: str(e.result_note, 500), result_at: str(e.result_at, 40),
    category: JOURNAL_CATEGORIES.includes(category) ? category : '',
    snapshot: str(e.snapshot, SNAPSHOT_MAX),           // 當時整份解讀（或對話回答）的原文，只存在這台電腦
    matter: MATTER_NAME[e.matter] ? e.matter : '',     // 事項（回測看哪一宮）
    nature: JOURNAL_NATURES.includes(e.nature) ? e.nature : '',   // 大事紀性質
    judge: cleanJudge(e.judge),                        // 程式當時的判斷（紫微）
  };
}

/** 整份解讀的原文快照：各段標題、方向、內文、依據，加上健康提醒；存進日誌，日後驗證時對照當時怎麼說 */
const SNAPSHOT_MAX = 30000;
function readingSnapshot(r) {
  if (!r) return '';
  const when = new Date().toISOString().slice(0, 10);
  const who = r.backend === 'mock' ? '離線示範' : (r.model || r.backend || '');
  const out = [`【${r.system_zh || ''}】${r.period_text ? `${r.period_text}・` : ''}命理師 ${r.persona || ''}${who ? `・${who}` : ''}・解讀於 ${when}`];
  if (r.situation) out.push(`（這份解讀有帶入現況背景：「${r.situation}」，AI 看過這段現況）`);
  for (const s of r.sections || []) {
    out.push('', `## ${s.title}${s.direction ? `（方向：${s.direction}）` : ''}`);
    if (s.direction && s.direction_reason) out.push(`方向理由：${s.direction_reason}`);
    if (Array.isArray(s.parts) && s.parts.length) for (const p of s.parts) out.push(`### ${p.title || p.key}`, String(p.text || '').trim());
    else out.push(String(s.text || '').trim());
    if ((s.evidence || []).length) out.push(`依據：${s.evidence.join('、')}`);
  }
  if ((r.health || []).length) {
    out.push('', '## 健康提醒（程式判定）');
    for (const h of r.health) out.push(`・${h.level_text || h.level || ''}${h.label ? `｜${h.label}` : ''}：${h.value || ''}`);
  }
  if (r.checks) out.push('', `查核：${r.checks.passed ? '通過' : '有待確認的地方'}`);
  return out.join('\n').trim().slice(0, SNAPSHOT_MAX);
}
function loadJournal() {
  try { const raw = JSON.parse(localStorage.getItem(JOURNAL_KEY) || '[]'); return Array.isArray(raw) ? raw.map(cleanEntry).filter(Boolean) : []; }
  catch { return []; }
}
function saveJournal(list) {
  try { localStorage.setItem(JOURNAL_KEY, JSON.stringify(list)); journalBadge(); return true; }
  catch { notice('無法儲存驗證日誌（瀏覽器可能關閉了網站資料儲存）。', 'error'); return false; }
}
/** 「日誌」分頁標籤：所有個案有幾筆追蹤待回填 */
function journalBadge() {
  const tab = $('.tab[data-tab="journal"]');
  if (!tab) return;
  const n = loadJournal().filter(overdue).length;
  tab.textContent = n ? `日誌（${n} 待回填）` : '日誌';
}
/** 日誌裡顯示的名字：照名單現在的姓名（改名後跟著變）；人已刪除就用記錄當時的名字 */
const entryName = (e) => { const p = profileById(e.profile_id); return p ? p.name : (e.profile ? `${e.profile}（已不在名單）` : '（已不在名單）'); };

/** 目前個案：出生資料上方選單選的人（日誌掛在名單的編號底下）。表單被改成別人時不算，免得記錯人 */
function journalOwner() {
  const form = $('#birth-form');
  const name = ((form.elements.name || {}).value || '').trim();
  const p = profileById(($('.profile-select', form) || {}).value);
  if (!p) return { name, saved: false };
  const same = p.name === name && p.birth_date === form.elements.birth_date.value;
  return { id: p.id, name: p.name, saved: same, changed: !same };
}

/** 回答引用的事實 id → 依據快照（找得到的才留） */
function resolveBasis(ids, charts) {
  const out = [];
  for (const id of [...new Set(ids || [])]) {
    const f = findFact(id, charts.filter(Boolean));
    out.push(cleanBasis(f ? { system: id.split('.')[0], id, label: f.label, value: f.value, note: f.note || '' }
      : { system: id.split('.')[0], id, label: id, value: '（畫面上的命盤沒有這一條的內容，只記編號）' }));
  }
  return out.filter(Boolean);
}

/** 名單裡的一個人 → 送伺服器的出生資料（和從名單選人再讀表單的結果一致：出生地重查經度與時區；
 *  日光節約年份照存檔的勾選，沒記勾選就照 2026-12-22 的預設不扣） */
async function birthFromProfile(p) {
  const b = { birth_date: p.birth_date, tz_offset_hours: Number(p.tz_offset_hours || 8) };
  if (p.kind === 'company') b.kind = 'company';
  if (p.birth_time) b.birth_time = p.birth_time.slice(0, 5);
  const sc = SHICHEN_OPTS.find(([v]) => v === p.shichen);
  if (sc) { b.shichen = sc[0]; b.birth_time = sc[2]; }
  if (p.gender) b.gender = p.gender;
  if (['1', '2'].includes(p.birth_order) && b.kind !== 'company') b.birth_order = Number(p.birth_order);
  if (p.place) {
    b.place = p.place;
    const g = await request(`${API.geo}?place=${encodeURIComponent(p.place)}&date=${encodeURIComponent(p.birth_date)}`);
    if (g && g.name) {
      if (g.longitude != null) b.longitude = g.longitude;
      if (g.dst && g.tz_offset_hours != null) {
        const base = Number(g.tz_offset_hours) - 1;
        b.tz_offset_hours = p.dst === true ? base + 1 : base;
        if (p.dst === true) b.dst_hours = 1;
      } else if (!p.tz_offset_hours && g.tz_offset_hours != null) b.tz_offset_hours = Number(g.tz_offset_hours);
    }
  }
  if (p.longitude && Number.isFinite(Number(p.longitude))) b.longitude = Number(p.longitude);
  return b;
}

/** 依目前命盤重算日誌（2026-12-23 使用者要求：改了日光節約設定或出生資料後，舊記錄要跟著新命盤）：
 *  大事紀重新帶入發生時間的依據＋程式判斷；問事追蹤只重算程式判斷（依據是當時那份回答引用的，保留原樣） */
async function recomputeJournal(onProgress) {
  const profiles = loadProfiles();
  const list = loadJournal();
  let done = 0, fail = 0;
  const total = list.length;
  for (const p of profiles) {
    const mine = list.filter((e) => e.profile_id === p.id);
    if (!mine.length) continue;
    let birth;
    try { birth = await birthFromProfile(p); } catch { fail += mine.length; continue; }
    for (const e of mine) {
      const i = list.indexOf(e);
      const next = { ...e };
      try {
        if (e.type === 'event' && e.date) {
          const body = { birth: serverBirth(birth), year: Number(e.date.slice(0, 4)), date: e.date, ...schoolPayload() };
          const r = await request(API.journalBasis, { method: 'POST', body });
          next.basis = (r.items || []).map(cleanBasis).filter(Boolean);
        }
        const matter = entryMatter(e);
        if (matter) {                                // 有事項（或類別帶得出事項）就重算判斷
          const { year, when } = judgeWhen(e);
          next.judge = await fetchJudge(birth, year, when, matter);
          next.matter = matter;
        }
        list[i] = next; done += 1;
      } catch { fail += 1; }
      if (onProgress) onProgress(done + fail, total);
    }
  }
  const orphan = list.filter((e) => !profiles.some((p) => p.id === e.profile_id)).length;
  saveJournal(list);
  return { done, fail, orphan };
}

/** 某一年盤上的相關依據（後端只排盤，不呼叫 AI） */
async function fetchYearBasis(year, when, matter) {
  const birth = readBirth($('#birth-form'));
  const body = { birth: serverBirth(birth), year: Number(year), ...schoolPayload() };
  if (when) body.date = when;                       // 大事紀填到月或日：再帶那個月的流月、那一天的流日
  if (matter) body.matter = matter;                 // 有事項：另帶程式當時的判斷（回測用）
  const r = await request(API.journalBasis, { method: 'POST', body });   // 回傳的 note 也存（大運十神、大限四化在這裡）
  return { items: (r.items || []).map(cleanBasis).filter(Boolean), notes: r.notes || [], judge: cleanJudge(r.judge) };
}
/** 只算程式當時的判斷（補算舊記錄用）；birth 用那筆記錄的人的出生資料 */
async function fetchJudge(birth, year, when, matter) {
  const body = { birth: serverBirth(birth), year: Number(year), matter, ...schoolPayload() };
  if (when) body.date = when;
  const r = await request(API.journalJudge, { method: 'POST', body });
  return cleanJudge(r.judge);
}
/** 程式判斷的一行摘要（日誌卡片、表單裡顯示） */
function judgeText(j) {
  if (!j) return '';
  const y = j.year.level, m = j.month;
  return `程式判斷（紫微）：${j.name}（看${j.main}）・${j.lunar_year} 年壓力${y.壓力}、推力${y.推力}`
    + (m ? `；那個月（${m.label}）壓力 ${m.neg} 分、全年第 ${m.rank_neg} 名${m.is_bad_top ? '（列為最該注意）' : ''}，推力 ${m.pos} 分、第 ${m.rank_pos} 名${m.is_good_top ? '（列為最有利）' : ''}` : '')
    + (j.xiaoxian ? `；小限（參考）：四化打到${j.xiaoxian.hit.length ? j.xiaoxian.hit.join('、') : '沒有'}，煞忌 ${j.xiaoxian.shaji} 個` : '');
}
/** 這筆記錄的人是個人還是公司（事項清單不同） */
const ownerKind = (profileId) => ((profileById(profileId) || {}).kind === 'company' ? 'company' : 'person');

function basisView(basis, onRemove) {
  if (!basis.length) return el('p', { class: 'hint', text: '（沒有依據）' });
  return el('ul', { class: 'journal-basis' }, basis.map((b, i) => el('li', {},
    el('b', { text: `${b.system_zh || ({ bazi: '八字', ziwei: '紫微' })[b.system] || b.system}・${b.label}` }), `：${b.value}`,
    onRemove && el('button', { type: 'button', class: 'linkish', text: '移除', onclick: () => onRemove(i) }))));
}

/** AI 回答的第一句（通常就是結論），帶進「當時的推論」；去掉「先講結論：」這類開頭 */
function firstSentence(text) {
  const t = String(text || '').replace(/^[（(]離線示範[^）)]*[）)]\s*/, '').replace(/^\s*(先講結論|結論|總結)[：:]\s*/, '').trim();
  const sents = t.match(/[^。！？\n]+[。！？]?/g) || [];
  const pick = sents.map((x) => x.trim()).find((x) => x.length >= 4 && !/[：:]$/.test(x));   // 跳過「…重新算了一次：」這類開場白
  return pick ? pick.slice(0, 120) : '';
}

/** 「＋加入追蹤」：解盤、對話的回答下方 */
function trackButton(getPrefill) {
  return el('div', { class: 'track-line' }, el('button', { type: 'button', class: 'btn small', text: '＋加入驗證日誌追蹤',
    title: '把這個問題、當時的依據和你的結論記下來，日後回填有沒有發生', onclick: () => openJournalDialog('track', getPrefill()) }));
}

/** 新增大事紀／追蹤的小視窗 */
function openJournalDialog(type, prefill = {}) {
  const owner = journalOwner();
  if (!owner.saved) { notice(owner.changed ? `出生資料跟名單裡選的「${owner.name}」不一樣了，請先按「儲存目前資料」，日誌才不會記錯人。` : owner.name ? `「${owner.name}」還不在命盤名單裡，請先在出生資料按「儲存目前資料」，日誌才知道要記在誰底下。` : '請先在出生資料選一個名單裡的人（或填好後存進名單），再記驗證日誌。', 'error'); $('#birth-panel').open = true; return; }
  let basis = [...(prefill.basis || [])];
  const fromPrefill = basis.length > 0;
  const kind = ownerKind(owner.id);
  let judge = null, matterTouched = false;
  // 程式判斷可能同時有好幾個請求在跑（填年月時帶依據、選類別或事項時重算）：只採用最後發出的那一個，
  // 免得慢回來的舊請求把已經算好的判斷蓋成空的（2026-12-20 使用者回報大事紀回測沒存下來）
  let judgeTok = 0;
  const judgeLine = el('p', { class: 'hint journal-judge' });
  const showJudge = () => { judgeLine.textContent = judge ? judgeText(judge) : ''; };
  const box = el('div', { class: 'journal-basis-box' });
  const status = el('p', { class: 'hint' });
  const draw = () => clear(box).append(basisView(basis, (i) => { basis.splice(i, 1); draw(); }));
  const pull = async (raw, replace, when) => {
    const ym = toYM(raw);
    if (!ym) return;
    status.textContent = `正在帶入 ${ym.slice(0, 4)} 年的依據…`;
    const tok = ++judgeTok;
    try {
      const r = await fetchYearBasis(ym.slice(0, 4), when, form.elements.matter.value);
      const have = new Set(basis.map((b) => b.id));
      basis = replace ? r.items : basis.concat(r.items.filter((b) => !have.has(b.id)));
      if (tok === judgeTok && (replace || r.judge)) { judge = r.judge; showJudge(); }
      const extra = when ? (when.length > 7 ? '，以及那個月的流月、那一天的流日' : '，以及那個月的流月') : '';
      status.textContent = r.notes.join('；') || `已帶入 ${ym.slice(0, 4)} 年盤上的依據（流年、當時的大運／大限、紫微流年四化與健康提醒${extra}）。`;
    } catch (e) { status.textContent = explainError(e); }
    draw();
  };
  const isTrack = type === 'track';
  const form = el('form', { class: 'journal-form' },
    el('h3', { text: `${isTrack ? '新增問事追蹤' : '新增大事紀'}・${owner.name}` }),
    isTrack && el('p', { class: 'hint journal-intro', text: '這裡記的是「現在的推算」。事情還沒發生沒關係：結果等之後在「日誌」分頁回填（準、不準、沒發生…）。預計期間和推論都可以不填，之後再補。' }),
    isTrack
      ? el('label', {}, '個案問的事', el('input', { name: 'title', required: true, maxlength: 300, value: prefill.question || '' }))
      : el('div', { class: 'journal-period' },
        el('label', {}, '發生年月（國曆）', el('input', { name: 'date', type: 'month', required: true })),
        el('label', {}, '日（選填）', el('input', { name: 'day', type: 'number', min: 1, max: 31, inputmode: 'numeric', placeholder: '例：15' }))),
    !isTrack && el('p', { class: 'hint', text: '填了年月會帶入那個月的流月；知道哪一天再填「日」，會再帶入那一天的流日。' }),
    !isTrack && el('label', {}, '發生了什麼', el('input', { name: 'title', required: true, maxlength: 300, placeholder: '例：換工作、搬家、開刀' })),
    isTrack && el('div', { class: 'journal-period' },
      el('label', {}, '預計何時應驗（選填）：從', el('input', { name: 'period_from', type: 'month' })),
      el('label', {}, '到', el('input', { name: 'period_to', type: 'month' }))),
    isTrack && el('p', { class: 'hint', text: '填了預計期間，過期還沒回填時會提醒你；不知道就留空。' }),
    el('label', {}, '類別（選填，統計時可以看某種引動常對應哪一類事）',
      el('select', { name: 'category' }, el('option', { value: '', text: '（不分類）' }), JOURNAL_CATEGORIES.map((c) => el('option', { value: c, text: c })))),
    el('label', {}, '事項（回測看哪一宮；選了類別會自動帶，「家庭」請自己選父母、子女或房子）',
      el('select', { name: 'matter' }, el('option', { value: '', text: '（不回測）' }), MATTERS[kind].map(([k, n]) => el('option', { value: k, text: n })))),
    !isTrack && el('label', {}, '性質（必填：回測時壓力事件對照壓力、好事對照推力）',
      el('select', { name: 'nature', required: true }, el('option', { value: '', text: '（請選）' }), JOURNAL_NATURES.map((n) => el('option', { value: n, text: n })))),
    judgeLine,
    isTrack && el('label', {}, `當時的推論（選填${prefill.conclusion ? '，已自動帶入 AI 的結論，可修改' : ''}）`,
      el('input', { name: 'conclusion', maxlength: 300, value: prefill.conclusion || '', placeholder: '例：2027 下半年較有利，上半年宜觀望' })),
    el('div', { class: 'journal-basis-head' }, el('b', { text: '當時盤上的依據（自動帶入，存的是當下的快照）' }),
      fromPrefill && el('button', { type: 'button', class: 'linkish', text: '再加上預計年份的依據', onclick: () => pull(form.elements.period_from.value, false) })),
    status, box,
    prefill.snapshot && el('div', { class: 'journal-snapshot-pick' },
      el('label', { class: 'check' }, el('input', { type: 'checkbox', name: 'keep_snapshot', checked: true }),
        ` 連同整份${prefill.source === '對話' ? '回答' : '解讀'}的原文一起存（約 ${prefill.snapshot.length} 字），日後驗證可以對照當時怎麼說`),
      el('details', {}, el('summary', { text: '先看要存的原文' }), el('div', { class: 'journal-snapshot', text: prefill.snapshot }))),
    !isTrack && el('label', { class: 'check' }, el('input', { type: 'checkbox', name: 'again', checked: !!prefill.again }), ' 存了繼續記下一筆（補很多年的大事時用）'),
    el('div', { class: 'journal-actions' },
      el('button', { type: 'submit', class: 'btn primary', text: '儲存' }),
      el('button', { type: 'button', class: 'btn', text: '取消', onclick: () => $('#card-dialog').close() })));
  const dateField = form.elements[isTrack ? 'period_from' : 'date'];
  if (prefill.category) form.elements.category.value = prefill.category;
  /** 只重算程式判斷（換事項時；依據不動） */
  const rejudge = async () => {
    const tok = ++judgeTok;
    const matter = form.elements.matter.value;
    const ym = toYM(isTrack ? (form.elements.period_from.value || thisMonth()) : form.elements.date.value);
    if (!matter || !ym) { judge = null; showJudge(); return; }
    const when = isTrack ? (form.elements.period_from.value ? ym : '') : eventWhen();
    if (when === null) return;
    let j;
    try { j = await fetchJudge(readBirth($('#birth-form')), ym.slice(0, 4), when, matter); } catch (e) { if (tok === judgeTok) { judge = null; judgeLine.textContent = explainError(e); } return; }
    if (tok !== judgeTok) return;                   // 期間又改了事項或年月，以後來的請求為準
    judge = j; showJudge();
  };
  form.elements.category.addEventListener('change', () => {
    if (matterTouched) return;
    form.elements.matter.value = CATEGORY_MATTER[kind][form.elements.category.value] || '';
    rejudge();
  });
  form.elements.matter.addEventListener('change', () => { matterTouched = true; rejudge(); });
  if (prefill.category) form.elements.matter.value = CATEGORY_MATTER[kind][prefill.category] || '';
  if (prefill.matter && MATTERS[kind].some(([k]) => k === prefill.matter)) form.elements.matter.value = prefill.matter;
  /** 大事紀：年月＋（選填）日 → 2020-10 或 2020-10-15；日看不懂回 null */
  const eventWhen = () => {
    const ym = toYM(form.elements.date.value);
    if (!ym) return '';
    const d = String(form.elements.day.value || '').trim();
    return d ? (toYMD(`${ym}-${d}`) || null) : ym;
  };
  const pullEvent = () => { const w = eventWhen(); if (w) pull(form.elements.date.value, true, w); };
  if (isTrack) dateField.addEventListener('change', () => { if (!fromPrefill) pull(dateField.value, true); });
  else { dateField.addEventListener('change', pullEvent); form.elements.day.addEventListener('change', pullEvent); }
  if (isTrack && /^\d{4}-\d{2}/.test(prefill.period || '')) {      // 期間「2027-03-10~2027-05-02」：預計從起日的月份到訖日的月份
    const [from, to] = prefill.period.split('~');
    form.elements.period_from.value = from.slice(0, 7); form.elements.period_to.value = (to || from).slice(0, 7);
  }
  if (isTrack) form.elements.period_from.addEventListener('change', () => { const to = form.elements.period_to; if (!to.value || to.value < form.elements.period_from.value) to.value = form.elements.period_from.value; });
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(form);
    const bad = (name, label) => { status.textContent = `「${label}」看不懂，請寫成像 2020-10 這樣的年月。`; form.elements[name].focus(); };
    let date = thisMonth(), from = '', to = '';
    if (isTrack) {                                   // 問事追蹤：預計期間選填
      const rawFrom = String(fd.get('period_from') || '').trim(), rawTo = String(fd.get('period_to') || '').trim();
      from = toYM(rawFrom); to = toYM(rawTo);
      if (rawFrom && !from) { bad('period_from', '從'); return; }
      if (rawTo && !to) { bad('period_to', '到'); return; }
      if (to && !from) { status.textContent = '請也填「從」哪個月開始，或兩個都留空。'; return; }
      if (from && !to) to = from;
      if (to < from) { status.textContent = '「到」不能早於「從」。'; return; }
    } else {                                         // 大事紀：發生年月必填
      date = eventWhen();
      if (date === '') { bad('date', '發生年月'); return; }
      if (date === null) { status.textContent = '「日」不對：這個月沒有這一天。'; form.elements.day.focus(); return; }
      if (!fd.get('nature')) { status.textContent = '請選「性質」（好事、壓力事件或兩者都有）。'; form.elements.nature.focus(); return; }
    }
    if (fd.get('matter') && !judge) {                // 選了事項、判斷還沒算好（還在算或沒算到）：存之前先算，算不出來照樣存，之後可以在卡片上補算
      const btn = form.querySelector('button[type="submit"]');
      btn.disabled = true; status.textContent = '正在算程式當時的判斷…';
      await rejudge();
      btn.disabled = false;
    }
    const entry = cleanEntry({ profile_id: owner.id, profile: owner.name, type, created_at: new Date().toISOString(), source: prefill.source || '手動',
      date, title: fd.get('title'), conclusion: fd.get('conclusion') || '', category: fd.get('category') || '',
      period_from: from, period_to: to, basis, result: isTrack ? '還在觀察' : '',
      snapshot: prefill.snapshot && form.elements.keep_snapshot && form.elements.keep_snapshot.checked ? prefill.snapshot : '',
      matter: fd.get('matter') || '', nature: fd.get('nature') || '', judge: fd.get('matter') ? judge : null });
    if (!entry) { status.textContent = '資料不完整。'; return; }
    if (saveJournal(loadJournal().concat(entry))) {
      $('#card-dialog').close(); renderJournal(); notice(`已記到「${owner.name}」的驗證日誌。`, 'ok');
      if (!isTrack && form.elements.again.checked) openJournalDialog('event', { again: true, category: entry.category });   // 連續新增：沿用類別
    }
  });
  draw();
  if (fromPrefill) status.textContent = `已帶入這則${prefill.source || ''}回答引用的 ${basis.length} 條依據。`;
  openDialog(form);
  if (isTrack && !fromPrefill) pull(thisMonth(), true);       // 手動新增追蹤：先帶今年的依據；選了預計月份就換成那一年
}

const overdue = (e) => e.type === 'track' && e.period_to && e.period_to < thisMonth() && (!e.result || e.result === '還在觀察');

/** 補算程式判斷要用的時間：大事紀用發生年月（日）；追蹤用預計的起始月，沒填就只看記錄那一年 */
const judgeWhen = (e) => (e.type === 'event' ? { year: e.date.slice(0, 4), when: e.date } : e.period_from ? { year: e.period_from.slice(0, 4), when: e.period_from } : { year: e.created_at.slice(0, 4), when: '' });
const entryMatter = (e) => e.matter || CATEGORY_MATTER[ownerKind(e.profile_id)][e.category] || '';
/** 補算一筆（只限目前個案：出生資料就是表單上的這個人） */
async function rejudgeEntry(id, matter, nature) {
  const list = loadJournal();
  const i = list.findIndex((x) => x.id === id);
  if (i < 0 || !matter) return false;
  const { year, when } = judgeWhen(list[i]);
  const judge = await fetchJudge(readBirth($('#birth-form')), year, when, matter);
  list[i] = { ...list[i], matter, nature: nature ?? list[i].nature, judge };
  return saveJournal(list);
}

/** 編輯一筆日誌（2026-12-20 使用者要求）：大事紀改發生時間、內容、類別、事項、性質；追蹤改問的事、推論、類別、事項。
 *  發生年月或事項改了：程式判斷重算；年月改了，大事紀的依據也換成新時間的（依據是那個時間盤上的快照）。 */
function openJournalEdit(e) {
  const isTrack = e.type === 'track';
  const kind = ownerKind(e.profile_id);
  const status = el('p', { class: 'hint' });
  const [ym0, day0] = [e.date.slice(0, 7), e.date.length > 7 ? String(+e.date.slice(8, 10)) : ''];
  const form = el('form', { class: 'journal-form' },
    el('h3', { text: `編輯${isTrack ? '問事追蹤' : '大事紀'}・${entryName(e)}` }),
    !isTrack && el('div', { class: 'journal-period' },
      el('label', {}, '發生年月（國曆）', el('input', { name: 'date', type: 'month', required: true, value: ym0 })),
      el('label', {}, '日（選填）', el('input', { name: 'day', type: 'number', min: 1, max: 31, inputmode: 'numeric', value: day0 }))),
    el('label', {}, isTrack ? '個案問的事' : '發生了什麼', el('input', { name: 'title', required: true, maxlength: 300, value: e.title })),
    isTrack && el('label', {}, '當時的推論（選填）', el('input', { name: 'conclusion', maxlength: 300, value: e.conclusion })),
    el('label', {}, '類別（選填）',
      el('select', { name: 'category' }, el('option', { value: '', text: '（不分類）' }), JOURNAL_CATEGORIES.map((c) => el('option', { value: c, text: c })))),
    el('label', {}, '事項（回測看哪一宮）',
      el('select', { name: 'matter' }, el('option', { value: '', text: '（不回測）' }), MATTERS[kind].map(([k, n]) => el('option', { value: k, text: n })))),
    !isTrack && el('label', {}, '性質',
      el('select', { name: 'nature', required: true }, el('option', { value: '', text: '（請選）' }), JOURNAL_NATURES.map((n) => el('option', { value: n, text: n })))),
    status,
    el('div', { class: 'journal-actions' },
      el('button', { type: 'submit', class: 'btn primary', text: '儲存' }),
      el('button', { type: 'button', class: 'btn', text: '取消', onclick: () => $('#card-dialog').close() })));
  form.elements.category.value = e.category;
  form.elements.matter.value = e.matter || entryMatter(e);
  if (!isTrack) form.elements.nature.value = e.nature;
  // 改類別時，事項還是空的就照類別帶（和新增時一樣；已選的事項不動）
  form.elements.category.addEventListener('change', () => {
    if (!form.elements.matter.value) form.elements.matter.value = CATEGORY_MATTER[kind][form.elements.category.value] || '';
  });
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(form);
    let date = e.date;
    if (!isTrack) {
      const ym = toYM(fd.get('date'));
      if (!ym) { status.textContent = '「發生年月」看不懂，請寫成像 2020-10 這樣的年月。'; form.elements.date.focus(); return; }
      const d = String(fd.get('day') || '').trim();
      date = d ? toYMD(`${ym}-${d}`) : ym;
      if (!date) { status.textContent = '「日」不對：這個月沒有這一天。'; form.elements.day.focus(); return; }
      if (!fd.get('nature')) { status.textContent = '請選「性質」（好事、壓力事件或兩者都有）。'; form.elements.nature.focus(); return; }
    }
    const matter = String(fd.get('matter') || '');
    const list = loadJournal();
    const i = list.findIndex((x) => x.id === e.id);
    if (i < 0) { status.textContent = '找不到這筆記錄（可能已被刪除）。'; return; }
    const next = { ...list[i], date, title: String(fd.get('title') || '').trim(), category: String(fd.get('category') || ''), matter,
      ...(isTrack ? { conclusion: String(fd.get('conclusion') || '').trim() } : { nature: String(fd.get('nature') || '') }) };
    if (!next.title) { status.textContent = '內容不能空白。'; form.elements.title.focus(); return; }
    const dateChanged = date !== e.date, matterChanged = matter !== (e.matter || '');
    const btn = form.querySelector('button[type="submit"]');
    btn.disabled = true;
    try {
      if (!isTrack && dateChanged) {                // 發生時間改了：依據換成新時間盤上的
        status.textContent = '正在帶入新時間的依據…';
        next.basis = (await fetchYearBasis(date.slice(0, 4), date, '')).items;
      }
      if (dateChanged || matterChanged || (!next.judge && matter)) {
        status.textContent = '正在重算程式當時的判斷…';
        const { year, when } = judgeWhen(next);
        next.judge = matter ? await fetchJudge(readBirth($('#birth-form')), year, when, matter) : null;
      }
    } catch (err) {                                  // 連不上：文字照存，依據與判斷留待之後在卡片上補算
      if (dateChanged && !isTrack) next.basis = list[i].basis;
      if (dateChanged || matterChanged) next.judge = null;
      notice(`內容已存，但重算沒有完成：${explainError(err)}。之後可以在這筆下方按「補算程式判斷」。`, 'error');
    }
    btn.disabled = false;
    list[i] = next;
    if (saveJournal(list)) { $('#card-dialog').close(); renderJournal(); notice('已更新這筆記錄。', 'ok'); }
  });
  openDialog(form);
}

function journalEntryCard(e) {
  const isTrack = e.type === 'track';
  const res = el('select', { name: 'result' }, JOURNAL_RESULTS.map((r) => el('option', { value: r, text: r })));
  res.value = e.result || '還在觀察';
  const note = el('input', { name: 'result_note', maxlength: 500, value: e.result_note, placeholder: '實際狀況（事情發生後再填）' });
  const pf = el('input', { type: 'month', value: e.period_from, title: '預計應驗：從' });
  const pt = el('input', { type: 'month', value: e.period_to, title: '預計應驗：到' });
  const save = () => {
    const from = toYM(pf.value), to = toYM(pt.value) || from;
    if ((pf.value && !from) || (pt.value && !toYM(pt.value))) { notice('預計期間看不懂，請寫成像 2027-07 這樣的年月。', 'error'); return; }
    if (!from && pt.value) { notice('預計期間請也填「從」哪個月開始，或兩個都留空。', 'error'); return; }
    if (to < from) { notice('預計期間的「到」不能早於「從」。', 'error'); return; }
    const list = loadJournal();
    const i = list.findIndex((x) => x.id === e.id);
    if (i < 0) return;
    const changedResult = res.value !== (e.result || '還在觀察') || note.value.trim() !== e.result_note;
    list[i] = { ...list[i], period_from: from, period_to: from ? to : '', result: res.value, result_note: note.value.trim(),
      result_at: changedResult ? new Date().toISOString() : list[i].result_at };
    if (saveJournal(list)) { renderJournal(); notice(changedResult ? '已回填結果。' : '已更新。', 'ok'); }
  };
  const del = () => { if (confirm(`確定刪除這筆${isTrack ? '追蹤' : '大事紀'}「${e.title}」嗎？`) && saveJournal(loadJournal().filter((x) => x.id !== e.id))) renderJournal(); };
  // 回測欄位：事項、性質（大事紀）、程式當時的判斷；舊記錄可以在這裡補
  const kind = ownerKind(e.profile_id);
  const mSel = el('select', { title: '事項（回測看哪一宮）' }, el('option', { value: '', text: '（選事項）' }), MATTERS[kind].map(([k, n]) => el('option', { value: k, text: n })));
  mSel.value = entryMatter(e);
  const nSel = !isTrack && el('select', { title: '性質' }, el('option', { value: '', text: '（選性質）' }), JOURNAL_NATURES.map((n) => el('option', { value: n, text: n })));
  if (nSel) nSel.value = e.nature;
  // 選了事項或性質就先存（2026-12-20：原本要按「補算程式判斷」才會存，只選不按會以為存了）
  const keepPick = () => {
    const list = loadJournal();
    const i = list.findIndex((x) => x.id === e.id);
    if (i < 0) return;
    list[i] = { ...list[i], matter: mSel.value, ...(nSel ? { nature: nSel.value } : {}) };
    saveJournal(list);
  };
  mSel.addEventListener('change', keepPick);
  if (nSel) nSel.addEventListener('change', keepPick);
  const judgeNow = async (btn) => {
    if (!mSel.value) { notice('請先選事項。', 'error'); return; }
    if (nSel && !nSel.value) { notice('大事紀請也選性質（好事、壓力事件或兩者都有）。', 'error'); return; }
    btn.disabled = true;
    try {
      if (await rejudgeEntry(e.id, mSel.value, nSel ? nSel.value : undefined)) {
        const got = (loadJournal().find((x) => x.id === e.id) || {}).judge;
        renderJournal();
        notice(got ? '已補算程式當時的判斷。' : '事項和性質已存，但算不出程式判斷（紫微需要出生時辰，請確認這個人有填時辰）。', got ? 'ok' : 'error');
      }
    }
    catch (err) { notice(explainError(err), 'error'); btn.disabled = false; }
  };
  return el('div', { class: `card journal-entry ${e.type}${overdue(e) ? ' overdue' : ''}` },
    el('div', { class: 'journal-entry-head' },
      el('span', { class: `journal-type ${e.type}`, text: isTrack ? '問事追蹤' : '大事紀' }),
      e.category && el('span', { class: 'journal-cat', text: e.category }),
      e.nature && el('span', { class: `journal-cat nature-${e.nature}`, text: e.nature }),
      e.matter && el('span', { class: 'journal-cat', text: `事項：${MATTER_NAME[e.matter]}` }),
      el('span', { class: 'journal-date', text: isTrack ? `記錄 ${e.created_at.slice(0, 10)}・預計 ${e.period_from ? `${e.period_from}～${e.period_to}` : '未設定'}` : e.date }),
      overdue(e) && el('span', { class: 'journal-due', text: '⏰ 已過預計時間，請回填' }),
      isTrack && e.result && e.result !== '還在觀察' && el('span', { class: `journal-result r-${e.result}`, text: e.result }),
      el('button', { type: 'button', class: 'linkish', text: '編輯', onclick: () => openJournalEdit(e) }),
      el('button', { type: 'button', class: 'linkish', text: '刪除', onclick: del })),
    el('p', { class: 'journal-title', text: e.title }),
    e.conclusion && el('p', { class: 'journal-conclusion' }, el('b', { text: '當時的推論：' }), e.conclusion),
    e.judge ? el('p', { class: 'hint journal-judge', text: judgeText(e.judge) })
      : el('div', { class: 'journal-fill journal-rejudge' }, el('span', { text: '回測：' }), mSel, nSel,
        el('button', { type: 'button', class: 'btn small', text: '補算程式判斷', onclick: (ev) => judgeNow(ev.currentTarget) })),
    el('details', { class: 'journal-basis-wrap' }, el('summary', { text: `當時的依據（${e.basis.length} 條${e.source && e.source !== '手動' ? `，來自${e.source}` : ''}）` }), basisView(e.basis)),
    e.snapshot && el('details', { class: 'journal-basis-wrap' }, el('summary', { text: `當時的${e.source === '對話' ? '回答' : '解讀'}原文（${e.snapshot.length} 字）` }),
      el('button', { type: 'button', class: 'linkish', text: '複製全文', onclick: () => navigator.clipboard.writeText(e.snapshot).then(() => notice('已複製。', 'ok'), () => notice('複製失敗，請手動選取。', 'error')) }),
      el('div', { class: 'journal-snapshot', text: e.snapshot })),
    isTrack && el('div', { class: 'journal-fill' }, el('span', { text: '預計：' }), pf, el('span', { text: '～' }), pt),
    isTrack && el('div', { class: 'journal-fill' }, el('span', { text: '結果：' }), res, note,
      el('button', { type: 'button', class: 'btn small', text: '儲存', onclick: save }),
      e.result_at && el('span', { class: 'hint', text: `回填於 ${e.result_at.slice(0, 10)}` })));
}

function renderJournal() {
  const area = $('#journal-area');
  if (!area) return;
  clear(area);
  if (state.journalView === 'stats') { renderJournalStats(area); return; }
  const owner = journalOwner();
  if (!owner.saved) {
    area.append(el('p', { class: 'empty', text: owner.changed
      ? `出生資料跟名單裡選的「${owner.name}」不一樣了。請先按「儲存目前資料」（更新或另存），再看日誌。`
      : owner.name
      ? `「${owner.name}」還不在命盤名單裡。請在上方出生資料按「儲存目前資料」，就能開始記這個人的驗證日誌。`
      : '請先在上方出生資料選一個名單裡的人（或填好後存進名單），這裡會顯示他的驗證日誌。' }),
      el('button', { type: 'button', class: 'btn small', text: '📊 看所有個案的統計', onclick: () => { state.journalView = 'stats'; renderJournal(); } }));
    return;
  }
  const mine = loadJournal().filter((e) => e.profile_id === owner.id)
    .sort((a, b) => (b.type === 'track' ? b.created_at.slice(0, 7) : b.date).localeCompare(a.type === 'track' ? a.created_at.slice(0, 7) : a.date) || b.created_at.localeCompare(a.created_at));
  const due = mine.filter(overdue).length;
  const dueAll = loadJournal().filter(overdue).length;
  const missing = mine.filter((e) => !e.judge && entryMatter(e) && (e.type === 'track' || e.nature));
  const noNature = mine.filter((e) => e.type === 'event' && !e.nature).length;
  const judgeAll = async (btn) => {
    btn.disabled = true;
    let ok = 0;
    for (const e of missing) { try { if (await rejudgeEntry(e.id, entryMatter(e))) ok += 1; } catch { /* 單筆失敗略過，下次再補 */ } }
    renderJournal(); notice(`已補算 ${ok} 筆的程式判斷${ok < missing.length ? `，${missing.length - ok} 筆失敗，可以再按一次` : ''}。`, ok ? 'ok' : 'error');
  };
  append(area,
    el('div', { class: 'journal-bar' },
      el('h3', { text: `${owner.name} 的驗證日誌` }),
      el('span', { class: 'hint', text: `大事紀 ${mine.filter((e) => e.type === 'event').length} 筆・追蹤 ${mine.filter((e) => e.type === 'track').length} 筆` }),
      el('button', { type: 'button', class: 'btn small', text: '＋大事紀', onclick: () => openJournalDialog('event') }),
      el('button', { type: 'button', class: 'btn small', text: '＋問事追蹤', onclick: () => openJournalDialog('track') }),
      el('button', { type: 'button', class: 'btn small', text: '📊 統計（所有個案）', onclick: () => { state.journalView = 'stats'; renderJournal(); } })),
    due > 0 && el('p', { class: 'notice error', text: `有 ${due} 筆追蹤已過預計時間，還沒回填結果。` }),
    dueAll > due && el('p', { class: 'hint', text: `所有個案合計有 ${dueAll} 筆追蹤待回填（其他人的在各自的日誌裡）。` }),
    (missing.length > 0 || noNature > 0) && el('p', { class: 'hint journal-rejudge-all' },
      missing.length > 0 && el('button', { type: 'button', class: 'btn small', text: `補算全部（${missing.length} 筆）`, onclick: (ev) => judgeAll(ev.currentTarget) }),
      `${missing.length ? ` 有 ${missing.length} 筆還沒算程式當時的判斷（依類別自動帶事項）。` : ''}${noNature ? ` 有 ${noNature} 筆大事紀還沒選性質，請在各筆下方選好再補算。` : ''}`),
    el('p', { class: 'hint', text: '日誌只存在這個瀏覽器；換電腦或清除瀏覽器資料前，請在出生資料按「匯出備份」（名單與日誌一起備份）。' }),
    rectifyCard(mine),
    mine.length ? mine.map(journalEntryCard) : el('p', { class: 'empty', text: '還沒有記錄。可以按上面的按鈕新增，或在解讀、對話的回答下方按「＋加入驗證日誌追蹤」。' }));
}

// ------------------------------------------------------------------ 用大事紀比對出生時辰（使用者 2026-12-18：12 個時辰全比、件數少也給比但加警告、可試排不存）
const RECTIFY_MIN = 20;
/** 可以拿來比對的大事紀：有發生年月、性質、事項（事項沒選就照類別帶） */
const rectifyEvents = (mine) => mine.filter((e) => e.type === 'event' && e.date && e.nature && entryMatter(e))
  .map((e) => ({ year: Number(e.date.slice(0, 4)), when: e.date, matter: entryMatter(e), nature: e.nature }));

const RECTIFY_RANGES = [
  { id: 'all', label: '完全不知道（12 個時辰都看）' },
  { id: 'night', label: '半夜到清晨（約 23–7 點）', br: ['子', '丑', '寅', '卯'] },
  { id: 'day', label: '早上到中午前後（約 5–15 點）', br: ['卯', '辰', '巳', '午', '未'] },
  { id: 'evening', label: '下午到晚上（約 13–23 點）', br: ['未', '申', '酉', '戌', '亥'] },
  { id: 'confirm', label: '知道時辰，想確認（目前時辰和前後各一個）' },
];
/** 選的時段包含哪些時辰地支；完全不知道回 null */
function rangeBranches(id, curBranch) {
  const ORD = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
  if (id === 'confirm') {
    if (!curBranch) return null;
    const i = ORD.indexOf(curBranch);
    return [ORD[(i + 11) % 12], curBranch, ORD[(i + 1) % 12]];
  }
  const x = RECTIFY_RANGES.find((y) => y.id === id);
  return x && x.br ? x.br : null;
}

function rectifyCard(mine) {
  const evs = rectifyEvents(mine);
  const out = el('div', { class: 'rectify-out' });
  const trial = el('div', { class: 'rectify-trial' });
  const btn = el('button', { type: 'button', class: 'btn small', text: `比對時辰（${evs.length} 件）`, disabled: evs.length ? null : '' });
  const pct = (x) => (x == null ? '—' : `${Math.round(x * 100)}%`);
  const tryCast = async (c, b) => {
    clear(trial).append(el('p', { class: 'hint', text: `試排 ${c.label}…` }));
    try {
      const chart = await request(API.cast, { method: 'POST', body: { system: 'ziwei', birth: serverBirth({ ...b, shichen: c.shichen, birth_time: c.clock }), ...schoolPayload() } });
      append(clear(trial),
        el('div', { class: 'rectify-trial-bar' }, el('b', { text: `試排：${c.label}` }),
          el('span', { class: 'hint', text: '只是試排給你看，不會存，也不會改上方的出生資料；要改時辰請自己到上方修改後儲存。' }),
          el('button', { type: 'button', class: 'btn small', text: '關閉試排', onclick: () => clear(trial) })),
        renderZiwei(chart, {}));
      trial.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (e) { clear(trial).append(el('p', { class: 'notice error', text: `試排失敗：${e.message || e}` })); }
  };
  // 先選大概時段（使用者 2027-01-02）：分數照樣 12 個時辰全算，只是把時段內的標出來、或只看那幾個；時段前後各多涵蓋一個時辰
  const rangeSel = el('select', { class: 'rectify-range' }, RECTIFY_RANGES.map((x) => el('option', { value: x.id, text: x.label })));
  const onlyBox = el('input', { type: 'checkbox', class: 'rectify-only' });
  let last = null;
  const rerender = () => { if (last) show(last.r, last.b); };
  rangeSel.addEventListener('change', rerender);
  onlyBox.addEventListener('change', rerender);
  const show = (r, b) => {
    last = { r, b };
    const cur = r.candidates.find((c) => c.current);
    const br = (c) => (c.shichen === '早子' || c.shichen === '晚子' ? '子' : c.shichen);
    const rg = rangeBranches(rangeSel.value, cur ? br(cur) : null);
    const inRange = (c) => !!rg && rg.includes(br(c));
    const rows = rg && onlyBox.checked ? r.candidates.filter(inRange) : r.candidates;
    const topIn = rg ? r.candidates.filter(inRange)[0] : null;
    const monthN = r.candidates.length ? r.candidates[0].month_n : 0;
    const chance = r.candidates.find((c) => c.month_chance != null);
    append(clear(out),
      r.used < RECTIFY_MIN && el('p', { class: 'notice error', text: `只用了 ${r.used} 件大事紀。件數少時，排名很容易是巧合，只供參考；建議累積到 ${RECTIFY_MIN} 件以上再看。` }),
      el('p', { class: 'hint', text: `比了 ${r.used} 件大事紀（${monthN} 件填到月份）${r.skipped ? `，${r.skipped} 件排不出判斷略過` : ''}${r.dropped ? `，超過上限的 ${r.dropped} 件沒比` : ''}。`
        + `12 個時辰平均 ${r.mean} 分。${cur ? `你目前填的${cur.label}排第 ${cur.rank}。` : '你目前沒填時間。'}` }),
      rangeSel.value === 'confirm' && !cur && el('p', { class: 'hint', text: '你目前沒填時間，沒辦法用「知道時辰，想確認」；先選別的時段，或到上方填好時間再比。' }),
      topIn && el('p', { class: 'hint rectify-range-note' }, `你選的時段（${rg.join('、')}）裡，分數最高的是${topIn.label}，在 12 個時辰裡排第 ${topIn.rank}。`,
        topIn.rank > 1 ? '時段外有分數更高的時辰，可能是時段記錯，也可能只是件數還不夠；不用急著改。' : ''),
      el('div', { class: 'tscroll' }, el('table', { class: 'stat-table rectify-table' },
        el('thead', {}, el('tr', {}, ['排名', '時辰', '命宮', '吻合分', '當年對上', `當月對上${chance ? `（隨機約 ${pct(chance.month_chance)}）` : ''}`, ''].map((t) => el('th', { text: t })))),
        el('tbody', {}, rows.map((c) => el('tr', { class: [c.current ? 'current' : '', inRange(c) ? 'in-range' : ''].filter(Boolean).join(' ') || null },
          el('td', { text: c.rank }),
          el('td', {}, c.label, c.current && el('span', { class: 'tag-now', text: '目前' }), inRange(c) && !c.current && el('span', { class: 'tag-range', text: '時段內' })),
          el('td', { text: `${c.life_branch}宮` }),
          el('td', { text: `${c.score} / ${c.max}（${pct(c.rate)}）` }),
          el('td', { text: `${c.year_hit} / ${c.year_n}` }),
          el('td', { text: c.month_n ? `${c.month_hit} / ${c.month_n}` : '—' }),
          el('td', {}, el('button', { type: 'button', class: 'btn small', text: '試排', title: '用這個時辰排一張紫微盤看看（不存）', onclick: () => tryCast(c, b) }))))))),
      el('p', { class: 'hint', text: '吻合分：壓力事件那一年程式判斷壓力「強」得 2 分、「中」得 1 分，好事看推力；「兩者都有」兩邊平均；填到月份的，那個月被列為最該注意（或最有利）的月份再加 1 分。'
        + '當年對上＝強或中的件數。分數差距小代表分不出來；只看紫微，程式只列結果，不會自動改你的時辰。' }));
  };
  btn.addEventListener('click', async () => {
    let b;
    try { b = readBirth($('#birth-form')); } catch (e) { notice(e.message, 'error'); return; }
    if (MOCK) { clear(out).append(el('p', { class: 'hint', text: '離線示範沒有後端，不能比對時辰。' })); return; }
    btn.disabled = true; clear(trial);
    clear(out).append(el('p', { class: 'hint', text: `比對中：12 個時辰 × ${evs.length} 件…` }));
    try { show(await request(API.journalRectify, { method: 'POST', body: { birth: serverBirth(b), events: evs.slice(0, 100), ...schoolPayload() } }), b); }
    catch (e) { clear(out).append(el('p', { class: 'notice error', text: `比對失敗：${e.message || e}` })); }
    finally { btn.disabled = false; }
  });
  return el('details', { class: 'card rectify' },
    el('summary', {}, el('b', { text: '🕰 用大事紀比對出生時辰（紫微）' }), el('span', { class: 'hint', text: `可比對 ${evs.length} 件` })),
    el('p', { class: 'hint', text: '出生時間不確定時用：把這個人填了年月、性質和事項的大事紀，用 12 個時辰各排一張紫微盤，看哪個時辰的程式判斷最對得上。只排盤、不叫 AI、不扣次數，也不存在伺服器。' }),
    evs.length < mine.filter((e) => e.type === 'event').length && el('p', { class: 'hint', text: '沒選性質、或看不出事項的大事紀不會拿來比。' }),
    el('div', { class: 'rectify-range-row' }, el('label', {}, '你大概知道多少？ ', rangeSel),
      el('label', { class: 'rectify-only-label' }, onlyBox, ' 只看這個時段')),
    el('p', { class: 'hint', text: '選了時段，分數還是 12 個時辰全算，只是把時段裡的標出來；時段前後各多算一個時辰，免得記憶差一點就漏掉。' }),
    el('div', {}, btn), out, trial);
}

// ------------------------------------------------------------------ 驗證日誌・統計（所有個案）
// 從每筆記錄存下的依據快照，由程式歸納成「引動類型」（例：紫微｜流年化忌入本命財帛宮、八字｜流年天干十神 七殺），
// 再數大事紀出現幾次、追蹤回填的準／部分準／不準／沒發生。只統計，不改規則；樣本少時只供參考。
const STAT_MIN = 5;
function journalSignals(e) {
  const out = new Set();
  const palOf = (t) => { const m = String(t).match(/本命([一-鿿]{1,2}宮)/); return m ? m[1] : ''; };
  for (const b of e.basis || []) {
    const id = b.id || '', v = b.value || '', n = b.note || '';
    if (/^ziwei\.liunian\.\d{4}$/.test(id)) { const p = palOf(v); if (p) out.add(`紫微｜流年命宮在本命${p}`); }
    else if (/^ziwei\.overlay\.\d{4}\.sihua$/.test(id)) {
      for (const part of v.split('；')) { const m = part.match(/化([祿權科忌])入/); const p = palOf(part); if (m && p) out.add(`紫微｜流年化${m[1]}入本命${p}`); }
    } else if (id === 'ziwei.daxian.current') {
      const m = v.match(/^([一-鿿]{1,2}宮)（/); if (m) out.add(`紫微｜大限在本命${m[1]}`);
      for (const x of n.matchAll(/化([祿權科忌])入([一-鿿]{1,2}宮)/g)) out.add(`紫微｜大限化${x[1]}入本命${x[2]}`);
    } else if (/^ziwei\.health\.alert\./.test(id)) {
      const lv = (v.match(/^([^：]+)：/) || [])[1] || '正式提醒'; const p = (id.split('.').pop() || '');
      out.add(`紫微｜健康提醒（${lv.replace(/＋.*/, '')}）本命${p}`);
    } else if (/^ziwei\.health\.watch\./.test(id)) out.add(`紫微｜健康觀察 本命${id.split('.').pop()}`);
    else if (/^bazi\.liunian\.\d{4}$/.test(id)) {
      const m = v.match(/・([一-鿿]{2})\/([一-鿿]{2})/); if (m) { out.add(`八字｜流年天干十神 ${m[1]}`); out.add(`八字｜流年地支十神 ${m[2]}`); }
    } else if (id === 'bazi.dayun.current') {
      const m = n.match(/^([一-鿿]{2})\/([一-鿿]{2})$/); if (m) { out.add(`八字｜大運天干十神 ${m[1]}`); out.add(`八字｜大運地支十神 ${m[2]}`); }
    }
  }
  return [...out];
}

function journalStats(entries) {
  const rows = new Map();
  for (const e of entries) {
    for (const sig of journalSignals(e)) {
      const r = rows.get(sig) || { signal: sig, events: 0, filled: 0, 準: 0, 部分準: 0, 不準: 0, 沒發生: 0, watching: 0, cats: {}, items: [] };
      if (e.type === 'event') r.events += 1;
      else if (e.result && e.result !== '還在觀察') { r.filled += 1; r[e.result] += 1; }
      else r.watching += 1;
      if (e.category) r.cats[e.category] = (r.cats[e.category] || 0) + 1;
      r.items.push(e);
      rows.set(sig, r);
    }
  }
  const list = [...rows.values()];
  for (const r of list) r.hit = r.filled ? (r.準 + r.部分準) / r.filled : null;
  return list.sort((a, b) => (b.events + b.filled) - (a.events + a.filled) || a.signal.localeCompare(b.signal, 'zh-Hant'));
}

function journalCsv(rows) {
  const q = (x) => `"${String(x ?? '').replace(/"/g, '""')}"`;
  const head = ['系統', '引動類型', '大事紀次數', '追蹤已回填', '準', '部分準', '不準', '沒發生', '還在觀察', '準＋部分準比例', '類別'];
  const lines = rows.map((r) => { const [sys, sig] = r.signal.split('｜');
    return [sys, sig, r.events, r.filled, r.準, r.部分準, r.不準, r.沒發生, r.watching, r.hit == null ? '' : `${Math.round(r.hit * 100)}%`,
      Object.entries(r.cats).map(([c, n]) => `${c}${n}`).join('、')].map(q).join(','); });
  const url = URL.createObjectURL(new Blob(['﻿' + [head.map(q).join(','), ...lines].join('\n')], { type: 'text/csv;charset=utf-8' }));
  const a = el('a', { href: url, download: `驗證日誌統計-${new Date().toISOString().slice(0, 10)}.csv` });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ------------------------------------------------------------------ 程式判斷回測（使用者 2026-12-17：只看紫微；同一種比對累積 20 件以上才提修改）
const BACKTEST_MIN = 20;
function backtest(entries) {
  const withJ = entries.filter((e) => e.judge);
  const lv = () => ({ 強: 0, 中: 0, 弱: 0, 無: 0 });
  const month = (xs, flag, chance) => {
    const ms = xs.filter((e) => e.judge.month);
    const hit = ms.filter((e) => e.judge.month[flag]).length;
    const ch = ms.length ? ms.reduce((t, e) => t + e.judge.month[chance], 0) / ms.length : null;
    return { n: ms.length, hit, rate: ms.length ? hit / ms.length : null, chance: ch, items: ms };
  };
  const bad = withJ.filter((e) => e.type === 'event' && (e.nature === '壓力事件' || e.nature === '兩者都有'));
  const good = withJ.filter((e) => e.type === 'event' && (e.nature === '好事' || e.nature === '兩者都有'));
  const badYear = lv(), goodYear = lv();
  for (const e of bad) badYear[e.judge.year.level.壓力 || '無'] += 1;
  for (const e of good) goodYear[e.judge.year.level.推力 || '無'] += 1;
  const tracks = withJ.filter((e) => e.type === 'track' && e.result && e.result !== '還在觀察');
  const byLevel = {};
  for (const e of tracks) {
    const k = e.judge.year.level.壓力 || '無';
    const r = (byLevel[k] ||= { n: 0, hit: 0 });
    r.n += 1; if (e.result === '準' || e.result === '部分準') r.hit += 1;
  }
  return { total: withJ.length, bad, good, badYear, goodYear, badMonth: month(bad, 'is_bad_top', 'chance_bad'),
    goodMonth: month(good, 'is_good_top', 'chance_good'), tracks, byLevel };
}

function backtestView(all) {
  const b = backtest(all);
  const pct = (x) => (x == null ? '—' : `${Math.round(x * 100)}%`);
  const few = (n) => (n < BACKTEST_MIN ? `（${n} 件，未滿 ${BACKTEST_MIN} 件只供參考）` : `（${n} 件）`);
  const levelRow = (title, counts, n) => el('tr', {}, el('td', { text: title }),
    ...['強', '中', '弱', '無'].map((k) => el('td', { text: `${counts[k]}${n ? `（${pct(counts[k] / n)}）` : ''}` })));
  const monthRow = (title, m) => el('tr', { class: m.n < BACKTEST_MIN ? 'few' : '' }, el('td', { text: title }), el('td', { text: m.n }),
    el('td', { text: `${m.hit}（${pct(m.rate)}）` }), el('td', { text: pct(m.chance) }),
    el('td', { class: m.rate == null || m.chance == null ? '' : m.rate >= m.chance * 1.5 ? 'good' : m.rate <= m.chance ? 'bad' : '', text: m.rate == null ? '—' : m.rate > m.chance ? '高於隨機' : '沒有高於隨機' }));
  return el('div', { class: 'card backtest' },
    el('h3', { text: '🎯 程式判斷回測（紫微）' }),
    el('p', { class: 'hint', text: `比對記錄時存下的「程式當時的判斷」和實際發生的事：壓力事件看壓力、好事看推力（兩者都有的兩邊都算）。同一種比對累積 ${BACKTEST_MIN} 件以上，才會考慮修改規則；統計不會自動改規則。目前有程式判斷的記錄 ${b.total} 筆。` }),
    b.total === 0 ? el('p', { class: 'empty', text: '還沒有可以回測的記錄。新增大事紀時選「事項」和「性質」，或在個案日誌按「補算全部」。' }) : [
      el('h4', { text: '那一年的強弱' }),
      el('table', { class: 'stat-table' },
        el('thead', {}, el('tr', {}, ['', '強', '中', '弱', '無'].map((h) => el('th', { text: h })))),
        el('tbody', {}, levelRow(`壓力事件 → 那一年的壓力${few(b.bad.length)}`, b.badYear, b.bad.length),
          levelRow(`好事 → 那一年的推力${few(b.good.length)}`, b.goodYear, b.good.length))),
      el('p', { class: 'hint', text: '程式判斷有用的話，壓力事件應該多落在壓力「強」的年份，好事多落在推力「強」的年份。對照基準：1000 張合成盤裡，壓力、推力判「強」的約四分之一。' }),
      el('h4', { text: '月份命中率（事件要填到月）' }),
      el('table', { class: 'stat-table' },
        el('thead', {}, el('tr', {}, ['比對', '件數', '命中', '隨機猜中約', '判讀'].map((h) => el('th', { text: h })))),
        el('tbody', {}, monthRow('壓力事件落在「最該注意」的月份', b.badMonth), monthRow('好事落在「最有利」的月份', b.goodMonth))),
      el('p', { class: 'hint', text: '「隨機猜中約」是被列為重點的月份佔全年日數的比例（同分沒列出的月份也算）；命中率要明顯高於它（綠色＝1.5 倍以上），月份判斷才算有用。' }),
      el('h4', { text: '問事追蹤：那一年壓力強弱 vs 準不準' }),
      b.tracks.length === 0 ? el('p', { class: 'hint', text: '還沒有回填結果、又有程式判斷的追蹤。' })
        : el('table', { class: 'stat-table' },
          el('thead', {}, el('tr', {}, ['壓力', '已回填', '準＋部分準'].map((h) => el('th', { text: h })))),
          el('tbody', {}, ['強', '中', '弱', '無'].filter((k) => b.byLevel[k]).map((k) => el('tr', {},
            el('td', { text: k }), el('td', { text: b.byLevel[k].n }), el('td', { text: `${b.byLevel[k].hit}（${pct(b.byLevel[k].hit / b.byLevel[k].n)}）` }))))),
    ]);
}

function renderJournalStats(area) {
  state.journalStatsFilter ??= { kind: 'all', category: '', system: 'all' };
  const flt = state.journalStatsFilter;
  const kinds = Object.fromEntries(loadProfiles().map((p) => [p.id, p.kind === 'company' ? 'company' : 'person']));
  let all = loadJournal();
  if (flt.kind !== 'all') all = all.filter((e) => (kinds[e.profile_id] || 'person') === flt.kind);
  if (flt.category) all = all.filter((e) => e.category === flt.category);
  let rows = journalStats(all);
  if (flt.system !== 'all') rows = rows.filter((r) => r.signal.startsWith(flt.system));
  const tracks = all.filter((e) => e.type === 'track');
  const filled = tracks.filter((e) => e.result && e.result !== '還在觀察');
  const hits = filled.filter((e) => e.result === '準' || e.result === '部分準').length;
  const sel = (key, opts) => { const s = el('select', {}, opts.map(([v, t]) => el('option', { value: v, text: t }))); s.value = flt[key];
    s.addEventListener('change', () => { flt[key] = s.value; renderJournal(); }); return s; };
  const pct = (x) => (x == null ? '—' : `${Math.round(x * 100)}%`);
  const detail = (r) => el('ul', { class: 'stat-items' }, r.items.map((e) => el('li', {},
    `${entryName(e)}・${e.type === 'event' ? `大事紀 ${e.date}` : `追蹤（記錄 ${e.created_at.slice(0, 10)}）`}・${e.title}`,
    e.type === 'track' && el('b', { text: `　${e.result || '還在觀察'}` }), e.category && el('span', { class: 'journal-cat', text: e.category }))));
  append(area,
    el('div', { class: 'journal-bar' },
      el('h3', { text: '驗證日誌統計（所有個案）' }),
      el('button', { type: 'button', class: 'btn small', text: '← 回到個案日誌', onclick: () => { state.journalView = 'list'; renderJournal(); } }),
      el('button', { type: 'button', class: 'btn small', text: '匯出 CSV', disabled: !rows.length || null, onclick: () => journalCsv(rows), title: '可用 Excel／Numbers 開啟，方便跟老師討論' }),
      el('button', { type: 'button', class: 'btn small', text: '🔄 依目前命盤重算全部日誌', title: '改了日光節約設定、出生時間或流派後用：大事紀重新帶入依據並重算程式判斷，問事追蹤重算程式判斷（不呼叫 AI、不扣次數）',
        onclick: async (ev) => {
          if (!confirm('要依名單裡每個人目前的出生資料，重新排盤並重算全部日誌嗎？\n\n・大事紀：依據換成新命盤的內容，程式判斷重算\n・問事追蹤：程式判斷重算（當時 AI 回答引用的依據保留原樣）\n・標題、類別、性質、回填結果都不會動\n\n建議先在出生資料按「匯出備份」。')) return;
          const btn = ev.currentTarget; btn.disabled = true;
          try {
            const r = await recomputeJournal((n, t) => { btn.textContent = `重算中…${n}／${t}`; });
            renderJournal();
            notice(`已重算 ${r.done} 筆${r.fail ? `，${r.fail} 筆失敗（可以再按一次）` : ''}${r.orphan ? `；${r.orphan} 筆的人已不在名單，沒有重算` : ''}。`, r.fail ? 'error' : 'ok');
          } catch (err) { notice(explainError(err), 'error'); btn.disabled = false; }
        } })),
    el('div', { class: 'stat-filters' },
      el('label', {}, '個案 ', sel('kind', [['all', '全部'], ['person', '個人'], ['company', '公司']])),
      el('label', {}, '類別 ', sel('category', [['', '全部'], ...JOURNAL_CATEGORIES.map((c) => [c, c])])),
      el('label', {}, '系統 ', sel('system', [['all', '全部'], ['紫微', '紫微'], ['八字', '八字']]))),
    el('div', { class: 'stat-summary' },
      [['個案', new Set(all.map((e) => e.profile_id || e.profile)).size], ['大事紀', all.filter((e) => e.type === 'event').length], ['問事追蹤', tracks.length],
        ['已回填', filled.length], ['準＋部分準', filled.length ? `${hits}（${pct(hits / filled.length)}）` : '—']]
        .map(([k, v]) => el('div', { class: 'stat-box' }, el('b', { text: String(v) }), el('span', { text: k })))),
    backtestView(all),
    el('p', { class: 'hint', text: `引動類型由程式從每筆記錄的依據快照歸納（流年命宮、流年四化、大限與大限四化、健康提醒、八字流年與大運十神）。同一筆記錄可能同時算進好幾個類型。次數少於 ${STAT_MIN} 次的只供參考，多半是巧合。統計只給你參考，不會自動修改規則。` }),
    rows.length === 0 ? el('p', { class: 'empty', text: '還沒有可以統計的記錄。持續記大事紀、回填問事追蹤，累積多了這裡就會出現。' })
      : el('div', { class: 'stat-table-wrap' }, el('table', { class: 'stat-table' },
        el('thead', {}, el('tr', {}, ['引動類型', '大事紀', '已回填', '準', '部分準', '不準', '沒發生', '準＋部分準', '類別'].map((h) => el('th', { text: h })))),
        el('tbody', {}, rows.map((r) => {
          const tr = el('tr', { class: (r.events + r.filled) < STAT_MIN ? 'few' : '', title: '點一下看是哪幾筆記錄' },
            el('td', { class: 'sig', text: r.signal }), el('td', { text: r.events }), el('td', { text: r.filled }),
            el('td', { text: r.準 }), el('td', { text: r.部分準 }), el('td', { text: r.不準 }), el('td', { text: r.沒發生 }),
            el('td', { class: r.hit == null ? '' : r.hit >= 0.6 ? 'good' : r.hit < 0.4 ? 'bad' : '', text: pct(r.hit) }),
            el('td', { class: 'cats', text: Object.entries(r.cats).map(([c, n]) => `${c}${n}`).join('、') }));
          tr.addEventListener('click', () => { const nx = tr.nextElementSibling; if (nx && nx.classList.contains('stat-detail')) nx.remove();
            else tr.after(el('tr', { class: 'stat-detail' }, el('td', { colspan: 9 }, detail(r)))); });
          return tr;
        })))));
}

function init() {
  if (MOCK) notice('mock 模式：使用 web/mock-data.js 的假資料，不會呼叫後端。', 'ok');
  journalBadge();
  loadPillarOrder();
  loadAiStatus();
  loadSchools();
  loadLlmBackends();
  const usageLink = $('#usage-link');
  if (usageLink) usageLink.addEventListener('click', (e) => { e.preventDefault(); showUsage(); });
  const consBtn = $('#consistency-btn');
  if (consBtn) consBtn.addEventListener('click', requestConsistency);

  // 分頁
  $$('.tab').forEach((t) => t.addEventListener('click', () => switchTab(t.dataset.tab)));
  setupAsk();                                             // 問事分頁
  setupCardsTab();                                        // 知識卡分頁（2027-01-01）
  setupCalendarTab();                                     // 萬年曆分頁（2027-01-01）
  setupSynGroup();                                        // 多人合盤（2027-01-01）
  // 排盤系統切換
  $$('#chart-system-seg .seg-btn').forEach((b) => b.addEventListener('click', () => {
    state.chartSystem = b.dataset.system;
    $$('#chart-system-seg .seg-btn').forEach((x) => x.classList.toggle('active', x === b));
    renderChartArea();
  }));
  $$('#reading-system-seg .seg-btn').forEach((b) => b.addEventListener('click', () => {
    state.readingSystem = b.dataset.system;
    $$('#reading-system-seg .seg-btn').forEach((x) => x.classList.toggle('active', x === b));
    updatePeriodRow();
  }));
  // 「只看時段變化」的預設：月份、日期、期間勾，整體、年份不勾（使用者可以自己改）
  const briefDefault = () => { $('#brief-check').checked = ['month', 'day', 'span'].includes($('#period-mode').value); };
  $('#period-mode').addEventListener('change', () => { briefDefault(); updatePeriodRow(); });
  $('#topic-select').addEventListener('change', () => { briefDefault(); updatePeriodRow(); });
  updatePeriodRow();

  // 表單
  const formA = $('#birth-form');
  const formB = $('#birth-form-b');
  setupPlaceField(formA);
  setupPlaceField(formB);
  loadCities();
  setupShichen(formA); setupShichen(formB);
  setupLunarTools(formA); setupTimeTools(formA); setupPillarSearch(formA);   // 曆法小工具（2027-01-01）：只在第一個表單
  formA.elements.kind.addEventListener('change', () => { applyKind(formA); updatePeriodRow(); });   // 先放好時辰選項，restoreForm 才填得回去；公司盤不給主題選單
  restoreForm(formA, 'bof.birth.a');
  restoreForm(formB, 'bof.birth.b');
  state.firstKey = personKey(formA);                       // 開頁時的第一個人：之後換人才清第二個人
  applyKind(formA);                                       // 上次存的是公司就換回公司的欄位名稱
  updatePeriodRow();
  migrateProfiles();                                      // 舊名單補編號、姓名欄合併；日誌改接編號
  setupProfileBar(formA);
  setupProfileBar(formB);
  renderProfileSelects();
  for (const f of [formA, formB]) {                        // 上次填的資料剛好是名單裡的人：選單也選回他
    const hit = loadProfiles().find((x) => x.name === (f.elements.name.value || '').trim() && x.birth_date === f.elements.birth_date.value);
    const sel = $('.profile-select', f);
    if (hit && sel) sel.value = hit.id;
  }
  const reportBtn = $('#report-btn');
  if (reportBtn) reportBtn.addEventListener('click', () => openReport(formA));
  formA.addEventListener('submit', (e) => {
    e.preventDefault();
    try { const birth = readBirth(formA); rememberForm(formA, 'bof.birth.a'); castAll(birth); } catch (err) { notice(err.message, 'error'); }
  });
  for (const f of [formA, formB]) {                       // 手動改了出生資料：舊的合盤結果作廢
    f.addEventListener('change', checkSynastryStale);
  }
  formB.addEventListener('submit', (e) => { e.preventDefault(); rememberForm(formB, 'bof.birth.b'); requestSynastry(); });
  $('#reading-stop').addEventListener('click', () => { if (state.readingAbort) state.readingAbort.abort(); });
  $('#synastry-stop').addEventListener('click', () => { if (state.synastryAbort) state.synastryAbort.abort(); });
  $('#chat-stop').addEventListener('click', () => { if (state.chatAbort) state.chatAbort.abort(); });
  $('#ask-stop').addEventListener('click', () => { if (state.askAbort) state.askAbort.abort(); });
  $('#reading-form').addEventListener('submit', (e) => { e.preventDefault(); requestReading(new FormData(e.target).get('focus').trim()); });
  document.querySelectorAll('[data-situation]').forEach(bindSituation);
  $('#chat-partner').addEventListener('change', (e) => {   // 切換一個人／兩個人：對話重新開始
    const old = state.chat.sessionId;
    state.chat.sessionId = null; state.chat.birthKey = null;
    if (old) request(`${API.chat}/${encodeURIComponent(old)}`, { method: 'DELETE' }).catch(() => {});
    $('#chat-window').replaceChildren();
    chatMessage('sys', e.target.checked ? '已切到合盤對話：上方的人＋「合盤」分頁的第二個人一起看，對話重新開始。' : '已切回一個人的對話，對話重新開始。');
  });
  $('#chat-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const input = e.target.elements.message;
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    sendChat(text);
  });

  // 匯出／列印
  $('#export-png').addEventListener('click', exportPng);
  $('#png-hide').checked = localStorage.getItem('bof.pngHide') === '1';   // 記住上次的選擇
  $('#png-hide').addEventListener('change', () => { try { localStorage.setItem('bof.pngHide', $('#png-hide').checked ? '1' : '0'); } catch { /* 無痕模式存不了就算了 */ } });
  $('#copy-ai').addEventListener('click', copyForAI);
  $('#copy-ai-close').addEventListener('click', () => { $('#copy-ai-box').hidden = true; });
  $('#print-chart').addEventListener('click', () => { switchTab('cast'); window.print(); });
  $('#print-reading').addEventListener('click', () => { switchTab('reading'); window.print(); });

  // mock 模式幫忙填好資料，方便檢查版面
  if (MOCK && !formA.elements.birth_date.value) {
    const b = window.MOCK_DATA.bazi.birth;
    formA.elements.name.value = b.name || ''; formA.elements.birth_date.value = b.birth_date; formA.elements.birth_time.value = (b.birth_time || '').slice(0, 5);
    formA.elements.gender.value = b.gender || ''; formA.elements.place.value = b.place || ''; formA.elements.longitude.value = b.longitude ?? '';
    const b2 = window.MOCK_DATA.bazi_b.birth;
    formB.elements.name.value = b2.name || ''; formB.elements.birth_date.value = b2.birth_date; formB.elements.birth_time.value = (b2.birth_time || '').slice(0, 5);
    formB.elements.gender.value = b2.gender || ''; formB.elements.place.value = b2.place || ''; formB.elements.longitude.value = b2.longitude ?? '';
  }

  loadPersona();
  renderChartArea();
}

document.addEventListener('DOMContentLoaded', init);
