/* 命運市集・純渲染層。index.html 與 report.html 共用：這裡的函式只吃後端回傳的資料、回傳 DOM 節點，
 * 不碰頁面上的 id、不打 API、不存狀態（互動只限節點內部的展開／收合）。
 * 原則同 app.js：畫面上所有命盤內容都從資料渲染，這裡不寫死任何命理內容。 */
'use strict';

// ------------------------------------------------------------------ DOM 小工具
/** 建立元素：el('div', {class:'x', text:'…', onclick}, child1, child2…) */
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k === 'html') node.innerHTML = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (k === 'dataset') Object.assign(node.dataset, v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) {
    if (c == null || c === false || c === '') continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}
const clear = (node) => { node.replaceChildren(); return node; };
/** append 的平坦化版本：接受陣列與 null/false（DOM 原生 append 不會攤平陣列） */
const append = (node, ...children) => { for (const c of children.flat(Infinity)) if (c != null && c !== false) node.append(c); return node; };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/** 「MM-DD HH:MM」：節氣、交運時間用；非 ISO 字串就原樣回傳 */
function shortTime(iso) {
  const m = String(iso ?? '').match(/^\d{4}-(\d{2})-(\d{2})(?:[T ](\d{2}:\d{2}))?/);
  return m ? `${m[1]}-${m[2]}${m[3] ? ' ' + m[3] : ''}` : String(iso ?? '');
}
const hasItems = (a) => Array.isArray(a) && a.length > 0;
const nonEmpty = (o) => o && typeof o === 'object' && Object.keys(o).length > 0;
/** 「庚子［壁上土］」：干支加納音（納音缺就只有干支） */
const gzNayin = (o) => o && o.gz ? `${o.gz}${o.nayin ? `［${o.nayin}］` : ''}` : null;
/** 分數顯示：3.25 → 3.25、1 → 1、-0.8 → −0.8 */
const fmtScore = (n) => { const v = Number(n); return Number.isFinite(v) ? String(Math.round(v * 100) / 100).replace('-', '−') : String(n ?? ''); };
const BRANCHES12 = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];

// ------------------------------------------------------------------ 事實
/** 從命盤清單找事實 id */
function findFact(id, charts) {
  for (const c of charts) {
    if (!c) continue;
    const f = (c.facts || []).find((x) => x.id === id);
    if (f) return f;
  }
  return null;
}
/** 事實 id 顯示用短標籤：有命盤就用 label，沒有就顯示 id */
const factLabel = (id, charts) => { const f = findFact(id, charts); return f ? f.label : id; };

// ------------------------------------------------------------------ 流派標註（盤面）
/** 某幾條事實若有流派歧見 → 「派」角標，hover 顯示各派的結果 */
function schoolMark(chart, ids) {
  if (!chart || !Array.isArray(chart.facts)) return null;
  const list = Array.isArray(ids) ? ids : [ids];
  const dep = new Set(((chart.payload || {}).school_dependent) || []);
  const lines = [];
  for (const id of list) {
    const f = chart.facts.find((x) => x && x.id === id);
    if (!f) continue;
    const alts = Array.isArray(f.alternatives) ? f.alternatives : [];
    if (!alts.length && !dep.has(id)) continue;
    for (const a of alts) lines.push(`${list.length > 1 ? f.label + '　' : ''}${a.label || a.option || a.switch || ''}：${a.value ?? ''}`);
    if (!alts.length) lines.push(`${f.label}：受流派設定影響`);
  }
  if (!lines.length) return null;
  return el('span', { class: 'school-mark', text: '派', title: `流派歧見\n${lines.join('\n')}`, 'aria-label': `流派歧見：${lines.join('；')}` });
}

/** 卡片標題旁的流派名，hover 顯示一行摘要 */
function schoolTitle(school) {
  if (!school || typeof school !== 'object' || !school.title) return null;
  return el('span', { class: 'school-title', text: school.title, title: school.summary || school.source || '' });
}

/** 紫微時機挑選（擇日精簡版，程式判定，不靠 AI）：逐月、逐日列出有利／好壞並存／要避開 */
function timingBlock(list, { openAll = false, title = '', hint = '' } = {}) {
  if (!hasItems(list)) return null;
  const KIND = { 有利: 'good', 好壞並存: 'mixed', 要避開: 'bad', 最該注意: 'bad', 最有利: 'good' };
  const focus = (id) => String(id || '').includes('.focus.') || id === 'zizhan.應期';   // 紫占應期也用紅框（2026-12-17）
  const item = (t) => el('details', { class: 'timing-item' + (focus(t.id) ? ' timing-focus' : ''), open: true },
    el('summary', {}, el('b', { text: t.label })),
    el('ul', {}, String(t.value || '').split('｜').map((part) => {
      const [head, ...rest] = part.split('：');
      const body = rest.join('：');
      return el('li', { class: `timing-${KIND[head] || (head.startsWith('應期') ? 'yingqi' : 'plain')}` },
        body ? [el('b', { text: head + '：' }), el('span', { text: body.split('；').join('；\n') })] : el('span', { text: head }));
    })),
    t.note && el('p', { class: 'hint', text: t.note }));
  return el('div', { class: 'card timing' },
    el('h3', { text: title || '🗓 時機挑選（程式判定）' }),
    el('p', { class: 'hint', text: hint || '依流月、流日的四化飛入流年宮位判定：問到哪件事就看那件事的宮（標題括號裡寫著），沒有特定事項時看文書撥款（父母宮）、開工（田宅與官祿）、營運（官祿與財帛）。「最該注意與最有利的月份」是程式依輕重排出的。只是時機傾向，不保證結果；完整擇日（時辰、個人沖煞）不在這裡。' }),
    ...list.map(item));
}

function warningsBlock(list) {
  if (!list || !list.length) return null;
  return el('div', { class: 'warnings' }, list.map((w) => el('div', { text: '⚠ ' + w })));
}

/** 紫微健康提醒（程式依自訂健康表與引動規則判定，不靠 AI）。
 * 正式清單＝大限或流年化忌引動（重點關注、正式提醒）；只有煞曜＝觀察；本命＝天生體質；資料不足＝待確認。
 * compact：對話裡用，預設收合；openAll：報告頁全部展開（列印才看得到） */
const HEALTH_LEVELS = {
  重點關注: { icon: '🔴', cls: 'high' }, 正式提醒: { icon: '🟠', cls: 'formal' },
  觀察: { icon: '🟡', cls: 'mid' }, 天生體質: { icon: '⚪', cls: 'natal' }, 待確認: { icon: '❔', cls: 'pending' },
};
function healthBlock(list, { compact = false, openAll = false } = {}) {
  if (!hasItems(list)) return null;
  const item = (h, open) => {
    const lv = HEALTH_LEVELS[h.level] || HEALTH_LEVELS.正式提醒;
    return el('details', { class: `health-item ${lv.cls}`, open: openAll || open },
      el('summary', {}, el('span', { class: 'lvl', text: `${lv.icon} ${h.level_text || h.level}` }), el('b', { text: h.label }), el('span', { class: 'val', text: h.value })),
      el('ul', {}, String(h.note || '').split(/[；。]/).map((t) => t.trim()).filter(Boolean).map((t) => el('li', { text: t }))));
  };
  const formal = list.filter((h) => h.level === '重點關注' || h.level === '正式提醒');
  const group = (level, title, hint) => {
    const xs = list.filter((h) => h.level === level);
    if (!xs.length) return null;
    return el('details', { class: 'health-group', open: openAll },
      el('summary', { text: `${title}（${xs.length}）` }), el('p', { class: 'hint', text: hint }), xs.map((h) => item(h, false)));
  };
  return el('div', { class: `card health-block${compact ? ' compact' : ''}` },
    el('h3', { text: `健康提醒（紫微・自訂健康表）${formal.length ? `・${formal.length} 項化忌引動` : '・目前沒有化忌引動'}` }),
    el('p', { class: 'hint', text: '由程式依「健康提醒引動判定規則 V1.1」固定判定：大限或流年化忌飛入本命、大限、流年的命宮、疾厄宮、父母宮，而且落宮同時是兩層以上的指定宮位並有煞曜（同宮或對宮），或落在疾厄宮且同宮有煞曜，或同宮有煞曜且大限、流年兩個化忌都飛進來，或化忌飛進本命命宮、本命疾厄宮，才是正式提醒，其他化忌引動列為觀察；流年命宮或疾厄宮同宮有 3 顆以上煞曜也列正式提醒，同宮 4 顆以上煞曜列重點關注；化忌落宮有煞曜同宮等強加重才是重點關注；對宮會照、七殺同宮標「中度參考」，三合會照標「輔助參考」。這是傳統命理的觀察，不是疾病診斷、發病時間或必然災厄，身體有狀況請以醫師檢查為準。' }),
    formal.map((h) => item(h, !compact)),
    group('觀察', '觀察：只有煞曜或不利主星，沒有化忌引動', '煞曜（羊陀火鈴空劫）與不利主星（七殺）不算引動，不列入正式提醒，可以多觀察。'),
    group('天生體質', '天生體質（本命）', '本命命宮、疾厄宮、父母宮的體質傾向，是天生的，不是提醒。'),
    list.filter((h) => h.level === '待確認').map((h) => el('p', { class: 'hint health-pending', text: `❔ ${h.value}` })));
}

// ------------------------------------------------------------------ 八字
const PILLAR_KEY = { 年柱: 'year', 月柱: 'month', 日柱: 'day', 時柱: 'hour' };
/** 四柱左右順序：ymdh＝年月日時；hdmy＝時日月年（台灣傳統排法，由右往左讀才是年月日時；大運、流年、流月也跟著由右往左）。
 * 使用者的選擇由 app.js 存在 localStorage（PILLAR_ORDER_KEY），報告頁沿用；這裡只照傳進來的值排。 */
const PILLAR_ORDERS = { ymdh: ['年柱', '月柱', '日柱', '時柱'], hdmy: ['時柱', '日柱', '月柱', '年柱'] };
const PILLAR_ORDER_KEY = 'bof.pillarOrder';
const pillarNames = (order) => PILLAR_ORDERS[order] || PILLAR_ORDERS.ymdh;

/** 四柱排列切換鈕；onChange 收到 'ymdh' 或 'hdmy'。匯出 PNG、列印時不出現 */
function pillarOrderSwitch(order, onChange) {
  const btn = (key, text, title) => el('button', {
    type: 'button', class: `seg-btn${key === order ? ' active' : ''}`, 'aria-pressed': String(key === order), title, text,
    onclick: () => { if (key !== order) onChange(key); },
  });
  return el('span', { class: 'seg pillar-order', role: 'group', 'aria-label': '四柱排列', 'data-html2canvas-ignore': 'true' },
    btn('ymdh', '年月日時', '由左到右：年柱、月柱、日柱、時柱'),
    btn('hdmy', '時日月年', '台灣傳統排法：四柱由左到右是時柱、日柱、月柱、年柱，大運、流年、流月也由右往左排'));
}

// ------------------------------------------------------------------ 八字大運柱、流年柱（使用者 2026-12-18）
// 藏干與十神照後端 fortune/bazi/engine.py 的 HIDDEN_STEMS、ten_god（本氣在前），只是在網頁換算給新增的兩柱用
const BZ_STEMS = '甲乙丙丁戊己庚辛壬癸', BZ_BRANCHES = '子丑寅卯辰巳午未申酉戌亥';
const BZ_STEM_ELEM = ['木', '木', '火', '火', '土', '土', '金', '金', '水', '水'];
const BZ_BRANCH_ELEM = ['水', '土', '木', '木', '土', '火', '火', '土', '金', '金', '土', '水'];
const BZ_ZODIAC = '鼠牛虎兔龍蛇馬羊猴雞狗豬';
const BZ_HIDDEN = { 子: '癸', 丑: '己癸辛', 寅: '甲丙戊', 卯: '乙', 辰: '戊乙癸', 巳: '丙戊庚', 午: '丁己', 未: '己丁乙', 申: '庚壬戊', 酉: '辛', 戌: '戊辛丁', 亥: '壬甲' };
// 犯太歲（使用者 2026-12-18）：照後端 fortune/bazi/extras.py 的 taisui（出生年支對流年地支；同支值、辰午酉亥同支另算自刑）
const BZ_PAIRS = (list) => new Set(list.split(' ').flatMap((p) => [p, p[1] + p[0]]));
const BZ_CHONG = BZ_PAIRS('子午 丑未 寅申 卯酉 辰戌 巳亥'), BZ_XING = BZ_PAIRS('寅巳 巳申 申寅 丑戌 戌未 未丑 子卯');
const BZ_HAI = BZ_PAIRS('子未 丑午 寅巳 卯辰 申亥 酉戌'), BZ_PO = BZ_PAIRS('子酉 丑辰 寅亥 卯午 巳申 未戌');
function taisuiOf(birthBranch, yearBranch) {
  if (!birthBranch || !yearBranch) return [];
  if (birthBranch === yearBranch) return '辰午酉亥'.includes(birthBranch) ? ['值', '刑'] : ['值'];
  const k = birthBranch + yearBranch;
  return [['沖', BZ_CHONG], ['刑', BZ_XING], ['害', BZ_HAI], ['破', BZ_PO]].filter(([, set]) => set.has(k)).map(([n]) => n);
}
const taisuiText = (kinds) => (kinds || []).map((k) => `${k}太歲`).join('、');
/** 八字盤的出生年支（生肖）；公司盤不標犯太歲，回 null */
function birthYearBranch(chart, payload) {
  if (chart && chart.birth && chart.birth.kind === 'company') return null;
  const y = ((payload && payload.pillars) || []).find((x) => x.name === '年柱');
  return y ? y.branch : null;
}
const BZ_SHENG = { 木: '火', 火: '土', 土: '金', 金: '水', 水: '木' }, BZ_KE = { 木: '土', 土: '水', 水: '火', 火: '金', 金: '木' };
function tenGod(day, other) {
  const d = BZ_STEMS.indexOf(day), o = BZ_STEMS.indexOf(other);
  if (d < 0 || o < 0) return '';
  const de = BZ_STEM_ELEM[d], oe = BZ_STEM_ELEM[o], same = (d % 2) === (o % 2);
  if (oe === de) return same ? '比肩' : '劫財';
  if (BZ_SHENG[de] === oe) return same ? '食神' : '傷官';
  if (BZ_KE[de] === oe) return same ? '偏財' : '正財';
  if (BZ_KE[oe] === de) return same ? '七殺' : '正官';
  return same ? '偏印' : '正印';
}
/** 某年（立春後）的干支 */
const yearGz = (y) => BZ_STEMS[((y - 4) % 10 + 10) % 10] + BZ_BRANCHES[((y - 4) % 12 + 12) % 12];
/** 干支 → 和 payload.pillars 同格式的一柱（給大運柱、流年柱） */
function luckPillar(name, gz, dayMaster, sub) {
  const stem = gz[0], branch = gz[1];
  const hidden = (BZ_HIDDEN[branch] || '').split('');
  return { name, sub, luck: true, stem, branch, stem_elem: BZ_STEM_ELEM[BZ_STEMS.indexOf(stem)], branch_elem: BZ_BRANCH_ELEM[BZ_BRANCHES.indexOf(branch)],
    zodiac: BZ_ZODIAC[BZ_BRANCHES.indexOf(branch)], stem_god: tenGod(dayMaster, stem), hidden_stems: hidden, hidden_gods: hidden.map((h) => tenGod(dayMaster, h)) };
}

/** 四柱橫排；mini 用於合盤縮小版；order 見 PILLAR_ORDERS；luck＝另外並排的大運柱、流年柱（四柱之後，時日月年排法時在左邊） */
function renderPillars(payload, { mini = false, chart = null, order = 'ymdh', luck = null } = {}) {
  const byName = Object.fromEntries((payload.pillars || []).map((p) => [p.name, p]));
  const extra = (luck || []).map((p) => el('div', { class: `pillar luck${p.missing ? ' missing' : ''}`, title: p.title || null },
    el('div', { class: 'pname', text: p.name }),
    p.missing ? el('div', { class: 'glyph', text: p.missing }) : [
      el('div', { class: 'god', text: p.stem_god || '' }),
      el('div', { class: 'glyphs' }, el('span', { class: 'glyph stem', text: p.stem }), el('span', { class: 'glyph branch', text: p.branch })),
      el('div', { class: 'elem', text: `${p.stem_elem || ''}${p.branch_elem || ''}${p.zodiac ? '・' + p.zodiac : ''}` }),
      el('div', { class: 'hidden' }, (p.hidden_stems || []).map((h, i) => el('span', { text: `${h}${p.hidden_gods && p.hidden_gods[i] ? ' ' + p.hidden_gods[i] : ''}` })))],
    p.sub && el('div', { class: 'luck-sub', text: p.sub }),
    p.taisui && el('div', { class: 'ts-tag', text: p.taisui, title: '出生年的生肖對這一年的地支（民俗說法，當提醒就好）' })));
  const natal = pillarNames(order).map((name) => {
    const p = byName[name];
    if (!p) return el('div', { class: 'pillar missing' }, el('div', { class: 'pname', text: name }), el('div', { class: 'glyph', text: '資料不足' }), !mini && el('div', { class: 'elem', text: '時辰不明' }));
    const isDay = name === '日柱';
    return el('div', { class: `pillar${isDay ? ' day' : ''}` },
      schoolMark(chart, `bazi.pillar.${PILLAR_KEY[name]}`),
      el('div', { class: 'pname', text: name }),
      el('div', { class: `god${isDay ? ' dm' : ''}`, text: p.stem_god || '' }),
      el('div', { class: 'glyphs' },
        el('span', { class: 'glyph stem', text: p.stem }),
        el('span', { class: 'glyph branch', text: p.branch })),
      el('div', { class: 'elem', text: `${p.stem_elem || ''}${p.branch_elem || ''}${p.zodiac ? '・' + p.zodiac : ''}` }),
      !mini && el('div', { class: 'hidden' },
        (p.hidden_stems || []).map((h, i) => el('span', { text: `${h}${p.hidden_gods && p.hidden_gods[i] ? ' ' + p.hidden_gods[i] : ''}` }))),
    );
  });
  if (!extra.length) return el('div', { class: 'pillars' }, natal);
  const gap = el('div', { class: 'pillar-gap', 'aria-hidden': 'true' });
  const cells = order === 'hdmy' ? [...extra.reverse(), gap, ...natal] : [...natal, gap, ...extra];
  return el('div', { class: `pillars with-luck n${extra.length}` }, cells);
}

/** 目前走的大運：有交運日期就用日期判定，否則用虛歲 */
function currentDayun(chart) {
  const p = chart.payload || {};
  const age = p.age;
  const todayIso = (chart.cast_at || new Date().toISOString()).slice(0, 10);
  return (p.dayun || []).find((d) => d.start_date
    ? (todayIso >= d.start_date && todayIso < (String(Number(d.start_date.slice(0, 4)) + 10) + d.start_date.slice(4)))   // 以交運日期判定
    : (age != null && d.start_age <= age && age < d.end_age)) || null;
}

/** 摘要列：日主／旺衰／喜用／目前大運／真太陽時／月令。旺衰格可點，展開 strengthBlock（若有） */
function renderBaziKv(chart, current, strengthBlock) {
  const p = chart.payload || {};
  const s = p.strength || {};
  const kv = (label, value, factId, priv = false) => el('div', { 'data-private': priv || null }, el('b', { text: label }, factId && schoolMark(chart, factId)), el('span', { text: value ?? '—' }));
  const strengthKv = el('div', { class: strengthBlock ? 'kv-toggle' : '', role: strengthBlock ? 'button' : null, tabindex: strengthBlock ? '0' : null, title: strengthBlock ? '點開看旺衰判定依據' : null },
    el('b', { text: '旺衰' }, schoolMark(chart, 'bazi.strength')), el('span', { text: s.label ?? '—' }),
    strengthBlock && el('small', { class: 'kv-more', text: '依據 ▾' }));
  if (strengthBlock) {
    const toggle = () => { strengthBlock.open = !strengthBlock.open; };
    strengthKv.addEventListener('click', toggle);
    strengthKv.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
  }
  return el('div', { class: 'kv' },
    kv('日主', p.day_master ? `${p.day_master}${(chart.facts.find((f) => f.id === 'bazi.day_master') || {}).value?.slice(1) ?? ''}` : null, 'bazi.day_master'),
    strengthKv,
    kv('喜用', (s.favourable || []).join('、'), 'bazi.favourable'),
    kv('目前大運', current
      ? `${current.gz}（${Math.round(current.start_age)}–${Math.round(current.end_age)} 歲）`
      : (p.dayun && p.dayun.length && p.age < p.dayun[0].start_age)
        ? `尚未起運（${p.dayun[0].start_age} 歲起運，第一步 ${p.dayun[0].gz}）`   // 起運前：不是資料不足
        : '資料不足', 'bazi.dayun.current'),
    p.true_solar_time && kv('真太陽時', `${p.true_solar_time}${p.solar_correction_min != null ? `（${p.solar_correction_min > 0 ? '+' : ''}${Math.round(p.solar_correction_min)} 分）` : ''}`, null, true),   // 看得出出生時間：匯出勾隱藏時拿掉
    p.month_term && kv('月令', p.month_term),
  );
}

/** 旺衰判定依據的逐項分數：優先 payload.strength.notes，沒有就把 bazi.strength 事實的 note 以「；」切開 */
function strengthNotes(chart, s) {
  if (hasItems(s.notes)) return s.notes.map((n) => String(n));
  const f = (chart.facts || []).find((x) => x && x.id === 'bazi.strength');
  if (!f || !f.note) return [];
  return String(f.note).split(/；|;/).map((t) => t.trim()).filter(Boolean);
}

/**
 * 旺衰 v2（可稽核）：比例條（生扶 vs 耗洩，各類分數）、逐項分數、用神／調候／月令格局／忌神。
 * v1（或舊後端）只列 notes。回傳 <details>，由摘要列的「旺衰」格或自己的 summary 展開。
 */
function renderStrength(chart, { open = false } = {}) {
  const p = chart.payload || {};
  const s = p.strength || {};
  const v2 = s.method === 'score_v2' || s.method === 'score_v3' || (s.method == null && nonEmpty(s.support_by) && nonEmpty(s.drain_by));
  const notes = strengthNotes(chart, s);
  if (!v2 && !notes.length) return null;
  const blocks = [];
  if (v2) {
    const sup = Number(s.support) || 0, dr = Number(s.drain) || 0, tot = sup + dr;
    const pct = tot ? Math.round((sup / tot) * 100) : 50;
    const cats = (obj) => Object.entries(obj || {}).map(([k, v]) => el('span', { class: 'scat' }, el('b', { text: k }), fmtScore(v)));
    blocks.push(el('div', { class: 'ratio' },
      el('div', { class: 'ratio-bar', role: 'img', 'aria-label': `生扶 ${fmtScore(sup)}，耗洩 ${fmtScore(dr)}` },
        el('span', { class: 'seg support', style: `width:${pct}%`, text: pct >= 16 ? `生扶 ${fmtScore(sup)}` : '' }),
        el('span', { class: 'seg drain', style: `width:${100 - pct}%`, text: (100 - pct) >= 16 ? `耗洩 ${fmtScore(dr)}` : '' })),
      el('div', { class: 'ratio-cats' },
        el('div', { class: 'cats support' }, el('i', { text: '生扶' }), cats(s.support_by)),
        el('div', { class: 'cats drain' }, el('i', { text: '耗洩' }), cats(s.drain_by))),
      s.ratio != null && el('div', { class: 'hint', text: `比例 ${s.ratio}＝生扶 ÷（生扶＋耗洩）；≥0.58 身強、≤0.42 身弱、其間中和${s.cong ? '；無根且 <0.22 疑從格' : ''}` }),
    ));
  }
  if (notes.length) blocks.push(el('ul', { class: 'issues snotes' }, notes.map((n) => el('li', { text: n }))));
  if (v2) {
    const rows = [];
    const row = (label, value, note, factId) => (value || note) && rows.push(el('div', { class: 'drow' },
      el('b', { text: label }, factId && schoolMark(chart, factId)),
      el('span', {}, value && el('strong', { text: value }), note && el('small', { class: 'hint', text: note }))));
    row('用神', s.yongshen, s.yongshen_why, 'bazi.yongshen');
    row('調候', s.tiaohou || (s.tiaohou_note ? '不急' : null), s.tiaohou_note, 'bazi.tiaohou');
    row('格局', s.pattern, s.pattern_note, 'bazi.pattern');
    if (hasItems(s.avoid)) row('忌神', s.avoid.join('、'), null, null);
    if (rows.length) blocks.push(el('div', { class: 'dkv strength-kv' }, rows));
  }
  if (s.disclaimer) blocks.push(el('p', { class: 'hint', text: s.disclaimer }));
  return el('details', { class: 'strength-notes', open: open || null },
    el('summary', {}, el('span', { class: 'stitle', text: '旺衰判定依據' }), el('span', { class: `ver ${v2 ? 'v2' : 'v1'}`, text: v2 ? 'v2 可稽核' : 'v1 簡化', title: v2 ? '月令旺相休囚死、藏干加權通根、透干，每一項分數都列出來' : '課程用的簡化計分法' })),
    el('div', { class: 'strength-body' }, blocks));
}

/** 大運一列（最多 8 步）；order 'hdmy' 時由右往左排（用版面方向，手機折成兩排也照順序） */
function renderDayunRow(p, current, order = 'ymdh', onPick = null) {
  return p.dayun && p.dayun.length
    ? el('div', { class: `dayun-row${order === 'hdmy' ? ' rtl' : ''}` }, p.dayun.slice(0, 8).map((d) => el('div', {
      class: `dayun${d === current ? ' current' : ''}${onPick ? ' clickable' : ''}`, 'data-gz': d.gz,
      role: onPick ? 'button' : null, tabindex: onPick ? '0' : null, title: onPick ? '點這步大運，四柱旁的大運柱換成它' : null,
      onclick: onPick ? () => onPick(d) : null, onkeydown: onPick ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(d); } } : null },
      el('span', { class: 'gz', text: d.gz }),
      `${Math.round(d.start_age)}歲`, el('br'), `${d.start_year}`,
      d === current && el('div', { text: '目前' }))))
    : el('p', { class: 'hint', text: '資料不足（性別未填，無法定大運方向）' });
}

/** 流年三格（bazi.liunian.YYYY 事實）；order 'hdmy' 時由右往左排 */
function renderLiunianRow(chart, order = 'ymdh') {
  const liunian = chart.facts.filter((f) => /^bazi\.liunian\.\d{4}$/.test(f.id)).slice(0, 3);
  const currentYear = (chart.facts.find((f) => f.id === 'bazi.liunian.current') || {}).value;
  return el('div', { class: `liunian-row${order === 'hdmy' ? ' rtl' : ''}` }, liunian.map((f) => {
    const year = f.id.slice(-4);
    const [gz, gods] = String(f.value).split('・');
    return el('div', { class: `liunian${gz === currentYear ? ' current' : ''}` },
      el('div', { class: 'y', text: `${year}${gz === currentYear ? '・今年' : ''}` }),
      el('span', { class: 'gz', text: gz }), gods || '',
      f.note && el('div', { class: 'hint', text: f.note }));
  }));
}

/** 八字卡片；有 onOrder 就在標題旁放四柱排列切換鈕 */
function renderBazi(chart, { order = 'ymdh', onOrder = null, luckDate = null } = {}) {
  const p = chart.payload || {};
  const current = currentDayun(chart);
  const strengthBlock = renderStrength(chart);
  // 大運柱＋流年柱（使用者 2026-12-18）：預設目前大運、今年流年（以立春為界）；點大運換大運柱，點年份換流年柱。
  // 有 luckDate（主頁排盤）時再加流月柱、流日柱：日期和紫微的流月／流日共用，大運、流年也跟著對到那一天。
  const dm = p.day_master;
  const bb = birthYearBranch(chart, p);
  const thisYear = chart.cast_at ? Number(String(chart.cast_at).slice(0, 4)) : new Date().getFullYear();
  const curGz = (chart.facts.find((f) => f.id === 'bazi.liunian.current') || {}).value;
  const nowYear = [thisYear, thisYear - 1].find((y) => yearGz(y) === curGz) ?? thisYear;
  const dayunOf = (y) => (p.dayun || []).find((d) => (d.liunian || []).some((l) => l.year === y)) || null;
  const sel = { dayun: dayunOf(nowYear) || current, year: nowYear, date: luckDate ? luckDate.date : null, dd: null, err: '' };
  const holder = el('div', { class: 'pillars-holder' });
  const yearRow = el('div', { class: `ln-pick${order === 'hdmy' ? ' rtl' : ''}` });
  const dateInput = luckDate && dm ? el('input', { type: 'date', value: sel.date || '', min: '1900-01-01', max: '2100-12-31', 'aria-label': '流月流日的日期' }) : null;
  const dateMsg = el('span', { class: 'hint' });
  let dayunRow = null;
  const draw = () => {
    const d = sel.dayun;
    const luck = dm ? [
      d ? luckPillar('大運', d.gz, dm, `${Math.round(d.start_age)}–${Math.round(d.end_age)} 歲`)
        : { name: '大運', missing: (p.dayun && p.dayun.length) ? '未起運' : '資料不足', sub: (p.dayun && p.dayun.length) ? '' : '要填性別' },
      Object.assign(luckPillar('流年', yearGz(sel.year), dm, `${sel.year}${sel.year === nowYear ? '・今年' : ''}`),
        { taisui: taisuiText(taisuiOf(bb, yearGz(sel.year)[1])) })] : null;
    if (luck && luckDate) {
      const md = sel.date ? sel.date.slice(5).replace('-', '/') : '';
      if (sel.dd) luck.push(luckPillar('流月', sel.dd.month_gz, dm, `${sel.date.slice(0, 7).replace('-', '/')}（節氣月）`), luckPillar('流日', sel.dd.day_gz, dm, md));
      else luck.push({ name: '流月', missing: sel.err ? '—' : '…', sub: '' }, { name: '流日', missing: sel.err ? '—' : '…', sub: '' });
    }
    clear(holder).append(renderPillars(p, { chart, order, luck }));
    const years = d ? (d.liunian || []).map((l) => l.year) : [];
    clear(yearRow).append(...(years.length ? [el('span', { class: 'hint', text: '流年柱：' }),
      ...years.map((y) => {
        const ts = taisuiOf(bb, yearGz(y)[1]);
        return el('button', { type: 'button', class: `ln-chip${y === sel.year ? ' active' : ''}${y === nowYear ? ' now' : ''}`,
          title: ts.length ? `犯太歲：${taisuiText(ts)}` : null, 'aria-pressed': String(y === sel.year), onclick: () => pickYear(y) },
        `${y} ${yearGz(y)}`, ts.length > 0 && el('span', { class: 'ts', text: ts.join('') }));
      })] : []));
    if (dayunRow) dayunRow.querySelectorAll('.dayun').forEach((n) => n.classList.toggle('picked', Boolean(d) && n.dataset.gz === d.gz));
    if (dateInput && dateInput.value !== sel.date) dateInput.value = sel.date || '';
    dateMsg.textContent = sel.err;
  };
  /** 換日期：抓那一天的流月、流日，大運、流年跟著對到那一天（八字年以立春為界，由後端判定） */
  const loadDate = async (day) => {
    sel.date = day; sel.dd = null; sel.err = '';
    draw();
    if (luckDate.onDate) luckDate.onDate(day);
    try {
      const r = await luckDate.fetch(day);
      if (sel.date !== day) return;
      sel.dd = r.bazi;
      sel.year = r.bazi.year;
      sel.dayun = dayunOf(sel.year);
    } catch (e) {
      if (sel.date !== day) return;
      sel.err = `流月、流日排不出來：${e.message || e}`;
    }
    draw();
  };
  /** 選某一年：保留月日，換成那一年（1 月到 2 月初屬前一個八字年，所以用下一個國曆年的同一天） */
  const dateInYear = (y) => {
    const md = (sel.date || `${nowYear}-06-15`).slice(5);
    return `${md < '02-05' ? y + 1 : y}-${md}`;
  };
  const pickYear = (y) => {
    if (luckDate) { loadDate(dateInYear(y)); return; }
    sel.year = y; draw();
  };
  const pickDayun = (d) => {
    const years = (d.liunian || []).map((l) => l.year);
    const y = years.includes(nowYear) ? nowYear : (years[0] ?? sel.year);
    if (luckDate) { sel.dayun = d; loadDate(dateInYear(y)); return; }
    sel.dayun = d; sel.year = y; draw();
  };
  dayunRow = renderDayunRow(p, current, order, dm ? pickDayun : null);
  if (dateInput) dateInput.addEventListener('change', () => { if (dateInput.value) loadDate(dateInput.value); });
  draw();
  if (luckDate && dm && sel.date) loadDate(sel.date);
  const dateRow = dateInput && el('div', { class: 'ov-date bz-date' }, el('b', { text: '流月／流日' }), dateInput, dateMsg,
    el('small', { class: 'hint', text: '換日期，四柱旁的流月柱、流日柱跟著換，大運、流年也對到那一天；日期和紫微共用。' }));
  return el('div', { class: 'card' },
    el('h3', { class: onOrder ? 'with-switch' : null }, '八字命盤', schoolTitle(chart.school), onOrder && pillarOrderSwitch(order, onOrder)),
    el('p', { class: 'subject', text: chart.subject }),
    holder,
    yearRow,
    dateRow,
    warningsBlock(chart.warnings),
    renderBaziKv(chart, current, strengthBlock),
    strengthBlock,
    el('h3', { text: '大運' }),
    dayunRow,
    dm && el('p', { class: 'hint', text: '點一步大運，四柱旁的大運柱就換成它；點上方的年份換流年柱。' }),
    el('h3', { text: '流年' }),
    renderLiunianRow(chart, order),
    renderBaziDetail(chart, current, order),
  );
}

/** 出生那天的黃曆（lunar-python 提供，已轉繁體）：有 almanac 才渲染 */
function renderAlmanac(a) {
  if (!nonEmpty(a)) return null;
  const tags = (list, cls) => hasItems(list) && el('div', { class: 'alm-tags' }, list.map((t) => el('span', { class: `stag ${cls}`, text: t })));
  const row = (label, node) => node ? el('div', { class: 'drow' }, el('b', { text: label }), el('span', {}, node)) : null;
  const rows = [
    row('星宿', a.xiu && el('span', {}, a.xiu, a.xiu_luck && el('span', { class: `luck ${a.xiu_luck === '吉' ? 'good' : 'bad'}`, text: a.xiu_luck }))),
    row('建除', a.zhixing),
    row('彭祖', hasItems(a.pengzu) && a.pengzu.map((t) => el('div', { class: 'pengzu', text: t }))),
    row('宜', tags(a.day_yi, 'yi')),
    row('忌', tags(a.day_ji, 'ji')),
    row('吉神', tags(a.jishen, 'yi')),
    row('凶煞', tags(a.xiongsha, 'ji')),
    row('方位', nonEmpty(a.positions) && Object.entries(a.positions).map(([k, v]) => el('span', { class: 'pos' }, el('i', { text: k }), v))),
    row('胎息', a.taixi), row('身宮', a.shengong), row('命宮', a.mingong),
  ].filter(Boolean);
  if (!rows.length) return null;
  return [
    el('h4', { class: 'dtitle' }, '出生那天的黃曆', el('small', { class: 'hint', text: '（通用黃曆，人人一樣；只供參考）' })),
    el('div', { class: 'dkv almanac' }, rows),
    a.source && el('p', { class: 'hint source', text: `來源：${a.source}` }),
  ];
}

/**
 * 詳細盤面：農曆／節氣／起運、四柱加列、地支關係、神煞總表、大運×流年、流月、稱骨、黃曆。
 * 每一塊都只在資料存在時才渲染，缺欄位就整塊不顯示（後端欄位可能逐步加上）。
 * 放在同一張 .card 內，匯出 PNG 與列印自然包含。
 */
function renderBaziDetail(chart, currentDayunObj, pillarOrder = 'ymdh') {
  const p = chart.payload || {};
  const blocks = [];
  const h4 = (text) => el('h4', { class: 'dtitle', text });
  const godPair = (o) => [o.stem_god, o.branch_god].filter(Boolean).join('／');

  // 1. 基本：農曆、節氣、起運、胎元、命宮
  const basics = [];
  const PRIVATE_ROWS = new Set(['農曆', '節氣']);      // 匯出 PNG 勾「隱藏姓名和生日」時拿掉（看得出出生日期）
  const row = (label, value, factId) => value && basics.push(el('div', { class: 'drow', 'data-private': PRIVATE_ROWS.has(label) || null }, el('b', { text: label }, factId && schoolMark(chart, factId)), el('span', { text: value })));
  row('農曆', p.lunar && p.lunar.text, 'bazi.lunar');
  if (p.terms && (p.terms.prev || p.terms.next)) {
    const t = (x) => x && x.name ? `${x.name} ${shortTime(x.time)}`.trim() : null;
    row('節氣', [t(p.terms.prev), t(p.terms.next)].filter(Boolean).join(' ～ '), 'bazi.terms');
  }
  row('起運', p.qiyun && p.qiyun.text, 'bazi.qiyun');
  row('胎元', gzNayin(p.taiyuan), 'bazi.taiyuan');
  row('命宮', gzNayin(p.minggong), 'bazi.minggong');
  if (basics.length) blocks.push(h4('基本'), el('div', { class: 'dkv' }, basics));

  // 2. 四柱加列：納音、空亡、十二長生、神煞（四欄對應上面四柱的左右順序）
  const order = pillarNames(pillarOrder);
  const byName = Object.fromEntries((p.pillars || []).map((x) => [x.name, x]));
  const extRows = [
    ['納音', (x) => x.nayin, 'nayin'],
    ['空亡', (x) => x.kongwang, 'kongwang'],
    ['長生', (x) => x.changsheng, 'changsheng'],
    ['神煞', (x) => hasItems(x.shensha) ? x.shensha.map((s) => el('span', { class: 'stag', text: s })) : null, null],
  ].filter(([, get]) => order.some((n) => byName[n] && get(byName[n])));
  if (extRows.length) {
    blocks.push(h4('四柱'), el('div', { class: 'tscroll' }, el('table', { class: 'dtable pillar-ext' },
      el('thead', {}, el('tr', {}, el('th', { text: '' }), order.map((n) => el('th', { class: n === '日柱' ? 'day' : '', text: n.slice(0, 1) })))),
      el('tbody', {}, extRows.map(([label, get, prefix]) => el('tr', {},
        el('th', { text: label }, label === '神煞' && schoolMark(chart, 'bazi.shensha')),
        order.map((n) => {
          const x = byName[n]; const v = x ? get(x) : null;
          return el('td', { class: n === '日柱' ? 'day' : '' }, v == null ? '—' : v, prefix && schoolMark(chart, `bazi.${prefix}.${PILLAR_KEY[n]}`));
        })))))));
  }

  // 3. 地支關係：合／會＝金，沖／刑／害／破＝硃砂
  if (hasItems(p.relations)) {
    blocks.push(h4('刑沖合會'), el('ul', { class: 'drel' }, p.relations.map((r) => el('li', {},
      r.kind && el('span', { class: `kind kind-${r.kind}`, text: r.kind }),
      el('span', { text: r.text || '' }),
      hasItems(r.pillars) && el('small', { class: 'hint', text: `（${r.pillars.join('・')}）` })))));
  }

  // 4. 神煞總表
  if (hasItems(p.shensha)) {
    blocks.push(el('h4', { class: 'dtitle' }, '神煞', schoolMark(chart, 'bazi.shensha')), el('div', { class: 'tscroll' }, el('table', { class: 'dtable shensha-table' },
      el('thead', {}, el('tr', {}, ['名稱', '落點', '依據'].map((t) => el('th', { text: t })))),
      el('tbody', {}, p.shensha.map((s) => el('tr', {},
        el('td', { class: 'name', text: s.name || '' }), el('td', { text: s.where || '' }), el('td', { class: 'basis', text: s.basis || '' })))))));
  }

  // 5. 大運 × 流年：每個大運一欄，欄下縱列 10 個流年；目前大運欄與今年高亮；時日月年排法時大運由右往左
  const thisYear = (p.liuyue && p.liuyue.year) || (chart.cast_at ? Number(String(chart.cast_at).slice(0, 4)) : new Date().getFullYear());
  if (hasItems(p.dayun)) {
    const dayun = p.dayun.slice(0, 10);
    const rows = Math.max(0, ...dayun.map((d) => (d.liunian || []).length));
    const isCur = (d) => d === currentDayunObj;
    const age = (d) => d.start_age != null && d.end_age != null ? `${Math.round(d.start_age)}–${Math.round(d.end_age)} 歲` : (d.start_age != null ? `${Math.round(d.start_age)} 歲起` : '');
    blocks.push(h4('大運・流年'), el('div', { class: `tscroll${pillarOrder === 'hdmy' ? ' rtl' : ''}` }, el('table', { class: 'dtable dl-table', style: `--cols:${dayun.length}` },
      el('thead', {}, el('tr', {}, dayun.map((d) => el('th', { class: isCur(d) ? 'current' : '' },
        el('div', { class: 'gz', text: d.gz || '' }),
        el('div', { class: 'age', text: age(d) }),
        godPair(d) && el('div', { class: 'gods', text: godPair(d) }),
        d.changsheng && el('div', { class: 'cs', text: d.changsheng }),
        hasItems(d.shensha) && el('div', { class: 'tags' }, d.shensha.map((s) => el('span', { class: 'stag', text: s }))),
        isCur(d) && el('div', { class: 'now', text: '目前' }))))),
      rows > 0 && el('tbody', {}, Array.from({ length: rows }, (_, i) => el('tr', {}, dayun.map((d) => {
        const y = (d.liunian || [])[i];
        if (!y) return el('td', { class: isCur(d) ? 'cur-col' : '' });
        const cur = y.year === thisYear;
        return el('td', { class: `${isCur(d) ? 'cur-col' : ''}${cur ? ' cur-year' : ''}` },
          el('span', { class: 'y', text: y.year ?? '' }), el('span', { class: 'gz', text: y.gz || '' }),
          el('span', { class: 'gods', text: godPair(y) }),
          hasItems(y.taisui) && birthYearBranch(chart, p) && el('span', { class: 'ts', title: '犯太歲（出生年的生肖對這一年的地支）', text: taisuiText(y.taisui) }));
      }))))),
    ), hasItems(dayun) && el('p', { class: 'scroll-hint', text: '← 表格可左右滑動 →' }));
  }

  // 6. 流月（時日月年排法時由右往左）
  if (p.liuyue && hasItems(p.liuyue.months)) {
    blocks.push(h4(`流月${p.liuyue.year ? `・${p.liuyue.year}` : ''}`), el('div', { class: `liuyue${pillarOrder === 'hdmy' ? ' rtl' : ''}` }, p.liuyue.months.map((m) => el('div', { class: 'ly' },
      el('div', { class: 'term', text: m.term || '' }), el('div', { class: 'gz', text: m.gz || '' }), el('div', { class: 'gods', text: godPair(m) })))));
  }

  // 7. 稱骨
  const c = p.chenggu;
  if (nonEmpty(c) && (c.text || c.verse || c.total_qian != null)) {
    const parts = nonEmpty(c.parts) ? [['年', c.parts.year], ['月', c.parts.month], ['日', c.parts.day], ['時', c.parts.hour]].filter(([, v]) => v != null) : [];
    const verse = String(c.verse || '').replace(/([。！？；])/g, '$1\n').split('\n').map((s) => s.trim()).filter(Boolean);
    blocks.push(el('h4', { class: 'dtitle' }, '稱骨', schoolMark(chart, 'bazi.chenggu')), el('div', { class: 'chenggu' },
      el('div', { class: 'weight', text: c.text || `${c.total_qian} 錢` }),
      parts.length > 0 && el('div', { class: 'parts' }, parts.map(([k, v]) => el('span', {}, el('b', { text: k }), `${v} 錢`))),
      verse.length > 0 && el('div', { class: 'verse' }, verse.map((line) => el('div', { text: line }))),
      c.note && el('div', { class: 'hint', text: c.note })));
  }

  // 8. 黃曆（可選）
  const alm = renderAlmanac(p.almanac);
  if (alm) blocks.push(...alm.filter(Boolean).map((n) => { n.setAttribute('data-private', ''); return n; }));   // 出生那天的黃曆：隱藏時拿掉

  if (!blocks.length) return null;
  return el('details', { class: 'detail', open: true }, el('summary', { text: '詳細盤面' }), el('div', { class: 'detail-body' }, blocks));
}

// ------------------------------------------------------------------ 紫微
// 十二宮固定位置（4×4，行/列從 1 起算）
const ZIWEI_POS = { 巳: [1, 1], 午: [1, 2], 未: [1, 3], 申: [1, 4], 辰: [2, 1], 酉: [2, 4], 卯: [3, 1], 戌: [3, 4], 寅: [4, 1], 丑: [4, 2], 子: [4, 3], 亥: [4, 4] };
// 廟旺利陷的顏色分組：廟旺＝綠、陷不＝硃砂、其餘灰
const BRIGHT_CLASS = { 廟: 'good', 旺: 'good', 陷: 'bad', 不: 'bad' };

/** 四化標籤有流派歧見時（ziwei.hua.化X 的 alternatives）：{化科: "庚壬年天府化科：天府（在財帛宮）"} */
function huaAltTitles(chart) {
  const out = {};
  for (const f of (chart && chart.facts) || []) {
    const m = f && typeof f.id === 'string' && f.id.match(/^ziwei\.hua\.(化[祿權科忌])$/);
    if (m && Array.isArray(f.alternatives) && f.alternatives.length) out[m[1]] = `流派歧見\n${f.alternatives.map((a) => `${a.label || a.option || ''}：${a.value ?? ''}`).join('\n')}`;
  }
  return out;
}

/** 星名＋廟旺（可選，右上角小字）＋生年四化角標（實心）＋自化（空心「自忌」）＋對宮化入（虛線「入祿」）。
 *  zi：{ self: 本宮的 self_hua, inward: inward_hua, from: 對宮宮名 }，沒給就不畫自化 */
function starWithHua(star, hua, huaAlts, brightness, zi = null) {
  const h = hua && hua[star];
  const alt = h && huaAlts && huaAlts[h];
  const b = (star === '太陽' || star === '太陰') && brightness && brightness[star];   // 本流派只論太陽、太陰的廟旺利陷
  const sh = zi && zi.self && zi.self[star];
  const ih = zi && zi.inward && zi.inward[star];
  return el('span', { 'data-star': star }, star,
    b && el('sup', { class: `bri ${BRIGHT_CLASS[b] || 'mid'}`, text: b, title: `${star}亮度：${b}（本站日月亮度表）` }),
    h && el('span', { class: `hua hua-${h.replace('化', '')}${alt ? ' alt' : ''}`, text: h.replace('化', ''), title: alt || null }),
    sh && el('span', { class: `zihua zh-${sh.replace('化', '')}`, text: `自${sh.replace('化', '')}`, title: `${star}自${sh}：本宮宮干化出、落在本宮（離心自化，飛星派）` }),
    ih && el('span', { class: `zihua in zh-${ih.replace('化', '')}`, text: `入${ih.replace('化', '')}`, title: `${star}${ih}：對宮${zi.from || ''}的宮干化入（向心自化，飛星派）` }));
}

function renderPalace(p, lifeBranch, chart, { compact = false } = {}) {
  const [row, col] = ZIWEI_POS[p.branch] || [1, 1];
  const huaAlts = huaAltTitles(chart);
  const isLife = p.branch === lifeBranch;
  const bright = nonEmpty(p.brightness) ? p.brightness : null;
  const oppBranch = BRANCHES12[(BRANCHES12.indexOf(p.branch) + 6) % 12];
  const opp = ((chart && chart.payload && chart.payload.palaces) || []).find((x) => x.branch === oppBranch);
  const zi = { self: p.self_hua, inward: p.inward_hua, from: opp ? `${opp.name}（${opp.stem || ''}干）` : '' };
  const star = (s) => starWithHua(s, p.hua, huaAlts, bright, zi);
  const adj = Array.isArray(p.adjective_stars) ? p.adjective_stars.filter(Boolean) : [];
  const shown = adj, rest = [];          // 雜曜全部列出（使用者要求照文墨天機都填入），小字排在吉煞星下面
  return el('div', { class: `palace${isLife ? ' life' : ''}${p.fly ? ' flyable' : ''}`, style: `grid-row:${row};grid-column:${col}`, 'data-branch': p.branch,
    title: p.fly ? '點這一宮看宮干飛化；再點一次取消' : null },
    el('div', { class: 'p-head' },
      el('span', { class: 'p-name', text: p.name }, schoolMark(chart, isLife ? ['ziwei.life_palace', `ziwei.palace.${p.name}`] : `ziwei.palace.${p.name}`)),
      el('span', { class: 'p-gz', text: p.gz || `${p.stem || ''}${p.branch}` })),
    el('div', { class: 'major' }, (p.major && p.major.length) ? p.major.map(star) : el('span', { class: 'empty-star', text: '空宮' })),
    Array.isArray(p.lucky) && p.lucky.length > 0 && el('div', { class: 'star-row lucky' }, p.lucky.map(star)),
    Array.isArray(p.unlucky) && p.unlucky.length > 0 && el('div', { class: 'star-row unlucky' }, p.unlucky.map(star)),
    Array.isArray(p.other) && p.other.length > 0 && el('div', { class: 'star-row other' }, p.other.map(star)),
    !compact && shown.length > 0 && el('div', { class: 'p-adj', title: `雜曜：${adj.join('、')}` },
      shown.map((s) => el('span', { text: s })), rest.length > 0 && el('span', { class: 'more', text: `+${rest.length}` })),
    (p.changsheng || p.boshi) && el('div', { class: 'p-tags' },
      p.changsheng && el('span', { class: 'ptag cs', text: p.changsheng, title: '十二長生' }),
      p.boshi && el('span', { class: 'ptag bs', text: p.boshi, title: '博士十二神' })),
    el('div', { class: 'p-foot' },
      el('span', { text: p.daxian ? `${p.daxian[0]}–${p.daxian[1]}` : '' }),
      (p.is_body || p.is_laiyin) && el('span', { class: 'p-marks' },
        p.is_laiyin && el('span', { class: 'laiyin-mark', text: '來因', title: LAIYIN_TITLE }),
        p.is_body && el('span', { class: 'body-mark', text: '身' }))),
  );
}
const LAIYIN_TITLE = '來因宮：宮干與生年天干相同的一宮（欽天四化／北派的說法；子、丑兩宮不取）';

// 本站自己判斷的格局（fortune/ziwei/geju.py 的 COVERED，tests 會比對）：x-iztro 同名的不再顯示
const GEJU_COVERED = new Set(['紫府同宮', '陽梁昌祿', '火貪', '鈴貪', '殺破狼', '七殺朝斗', '機月同梁', '文星朝命', '祿馬交馳', '祿合鴛鴦',
  '明祿暗祿', '坐貴向貴', '左右同宮', '府相朝垣', '府相之會', '三奇加會', '三奇嘉會', '昌曲夾命', '魁鉞夾命',
  '左右夾命', '羊陀夾命', '劫空夾命', '文星暗拱',
  '君臣慶會', '輔弼拱主', '石中隱玉', '明珠出海', '巨日同宮', '機巨居卯', '武貪同行', '日照雷門', '月生滄海',
  '日月照璧', '日月夾命', '雙祿朝垣', '羊刃入廟', '財祿夾馬']);
/** x-iztro 格局膠囊（只列本站還沒自己判斷的）：名稱＋宮位；另有煞曜條件用虛線框 */
function renderPatterns(enrich) {
  if (!nonEmpty(enrich) || !hasItems(enrich.patterns)) return null;
  const pts = enrich.patterns.filter((pt) => pt && pt.name && !GEJU_COVERED.has(pt.name));
  if (!pts.length) return null;
  return el('div', { class: 'patterns' },
    el('span', { class: 'lbl', text: '格局（x-iztro）', title: `${enrich.source || ''}\n只是星曜組合，不判成格與吉凶` }),
    pts.map((pt) => el('span', {
      class: `ptn${pt.broken ? ' broken' : ''}`,
      title: `組合星${hasItems(pt.stars) ? '：' + pt.stars.join('、') : '未列'}${pt.broken ? '；另有煞曜條件' : ''}`,
    }, pt.name, pt.palace && el('small', { text: pt.palace }))));
}

/** 格局三層條件膠囊（本站判斷，ziwei.geju.* 的「格局（三層條件）」）：名稱＋宮位；滑鼠停留看成格、加分、破格條件 */
function renderGeju(chart) {
  const fs = (chart.facts || []).filter((f) => /^ziwei\.geju\./.test(f.id) && f.label === '格局（三層條件）');
  if (!fs.length) return null;
  // 2026-12-24：滑鼠停留的小提示在手機上看不到、電腦上也要停很久，改成點一下在下方展開條件與知識卡，再點一下收起
  const box = el('div', { class: 'geju-detail' });
  let openKey = '';
  const row = el('div', { class: 'patterns geju-patterns' },
    el('span', { class: 'lbl', text: '格局', title: '成格條件符合才列；點格局看成格、加分、破格條件與意思。只列條件，不判吉凶、不分上下格' }),
    fs.map((f) => {
      const [head, req] = f.value.split('：成格條件符合——');
      const m = head.match(/^(.*)（([^）]*)）$/) || [null, head, ''];
      const brk = /出現（/.test(f.note || '');
      const pill = el('button', { type: 'button', class: `ptn${brk ? ' has-break' : ''}`, title: '點一下看條件與意思' },
        m[1], m[2] && el('small', { text: m[2] }), brk && el('small', { class: 'brk', text: '有破格條件' }));
      pill.addEventListener('click', () => showGeju(box, f.id, m[1], req, f.note, (k) => { const same = openKey === k; openKey = same ? '' : k; return same; }));
      return pill;
    }));
  return el('div', {}, row, box);
}

/** 展開一個格局：條件逐條列出，再找同名的格局知識卡（zwgeju.*）附上意思 */
async function showGeju(box, key, name, req, note, flip) {
  clear(box);
  if (flip(key)) return;                                   // 再點同一個＝收起
  const lines = (note || '').split('。').map((x) => x.trim()).filter(Boolean);
  box.append(el('div', { class: 'evidence-detail' },
    el('b', { text: name }),
    el('div', { text: `成格條件：${req || ''}` }),
    lines.map((x) => el('div', { text: x }))));
  if (typeof request !== 'function' || typeof cardDetail !== 'function') return;
  try {
    const list = await request('/api/cards');
    const hit = (list || []).find((c) => c && c.name === name && /^zwgeju\./.test(c.id));
    if (hit && box.firstChild && box.firstChild.querySelector('b')?.textContent === name) box.append(cardDetail(await fetchCard(hit.id)));
  } catch { /* 查不到卡就只顯示條件 */ }
}

/** 格局掃描膠囊（位置條件，不判成格與吉凶）：本命 ziwei.pattern.*、今年忌夾 ziwei.jiaji.* */
function renderPosPatterns(chart) {
  const fs = (chart.facts || []).filter((f) => /^ziwei\.(pattern|jiaji)\./.test(f.id));
  if (!fs.length) return null;
  return el('div', { class: 'patterns pos-patterns' },
    el('span', { class: 'lbl', text: '格局（位置）', title: '只檢查星曜位置條件是否符合，不判成格與吉凶' }),
    fs.map((f) => el('span', { class: 'ptn', title: `${f.value}${f.note ? '\n' + f.note : ''}` },
      /^ziwei\.pattern\.jia\./.test(f.id) ? f.value : /^ziwei\.jiaji\./.test(f.id) ? '忌夾' : f.label.replace(/（[^）]*）$/, ''), el('small', { text: (f.label.match(/（([^）]*)）$/) || [])[1] || '' }))));
}

/** 四化四顆：星名＋色標＋落宮 */
function sihuaTags(o) {
  if (!hasItems(o.sihua)) return null;
  return el('div', { class: 'sihua' }, o.sihua.map((h) => {
    const s = String(h); const k = s.slice(-2); const key = s.slice(-1); const star = s.slice(0, -2);
    const land = o.sihua_landing && o.sihua_landing[k];
    return el('span', { class: 'sh' }, star || s, el('span', { class: `hua hua-${key}`, text: key }), land && el('small', { text: land }));
  }));
}

/** 歲前／將前十二神兩列（12 個支→神） */
function renderTwelveGods(ln) {
  const rows = [['歲前', ln.suiqian], ['將前', ln.jiangqian]].filter(([, m]) => nonEmpty(m));
  if (!rows.length) return null;
  return el('div', { class: 'ln-gods' }, rows.map(([label, map]) => el('div', { class: 'gods-row' },
    el('b', { text: label }),
    el('div', { class: 'gods-cells' }, (BRANCHES12.every((b) => b in map) ? BRANCHES12 : Object.keys(map)).map((b) => el('span', { class: 'g' }, el('i', { text: b }), map[b] || ''))))));
}

/** 一張流年卡；interactive 時點卡片展開歲前／將前 */
function renderLiunianCard(ln, thisYear, { interactive = true, godsOpen = false, onPick = null, mode = 'liunian' } = {}) {
  const cur = ln.current === true || ln.year === thisYear;
  const gods = renderTwelveGods(ln);
  if (gods) gods.hidden = !godsOpen;
  const clickable = interactive && (gods || onPick);
  const card = el('div', { class: `ln${cur ? ' current' : ''}${clickable ? ' clickable' : ''}`, role: clickable ? 'button' : null, tabindex: clickable ? '0' : null,
    title: onPick ? (mode === 'xiaoxian' ? '點這一年，把這年的小限疊到命盤上（本命＋大限＋小限；再點一次取消）' : '點這一年，把流年疊到命盤上（再點一次取消）') : null, 'data-year': ln.year ?? null },
    el('div', { class: 'ln-head' }, el('span', { class: 'y', text: `${ln.year ?? ''}${cur ? '・今年' : ''}` }), ln.age != null && el('span', { class: 'age', text: `${ln.age} 歲` })),
    el('div', { class: 'gz', text: ln.gz || '' }),
    ln.taisui_palace && el('div', { class: 'tai', text: `太歲入${ln.taisui_palace}${ln.branch ? '（' + ln.branch + '）' : ''}` }),
    onPick && (ln.xiaoxian ? el('div', { class: 'xx-line', text: `小限在${ln.xiaoxian.palace}（${ln.xiaoxian.branch}）`, title: `小限：虛歲 ${ln.xiaoxian.age}，四化依${ln.xiaoxian.stem}干` })
      : el('div', { class: 'xx-line hint', text: '小限要填性別' })),
    sihuaTags(ln),
    nonEmpty(ln.flow_stars) && el('div', { class: 'flow' }, Object.entries(ln.flow_stars).map(([k, v]) => el('span', {}, el('i', { text: k.replace(/^流/, '') }), v))),
    gods);
  if (clickable) {
    const toggle = () => {
      const open = onPick ? !card.classList.contains('picked') : (gods ? gods.hidden : false);
      if (gods) gods.hidden = !open;
      card.classList.toggle('open', open);
      if (onPick) onPick(ln, open);
    };
    card.addEventListener('click', toggle);
    card.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
  }
  return card;
}

const daxianAges = (dx) => hasItems(dx.ages) ? `${dx.ages[0]}–${dx.ages[1]} 歲` : '';
const daxianYears = (dx) => hasItems(dx.years) ? `${dx.years[0]}–${dx.years[1]}` : '';
const daxianTitle = (dx) => `${dx.palace || ''} ${dx.gz || ''}大限 ${daxianAges(dx)} ${daxianYears(dx)}\n大限四化（${dx.stem || ''}干）\n${(dx.sihua || []).map((h) => `${h}${dx.sihua_landing && dx.sihua_landing[String(h).slice(-2)] ? ' → ' + dx.sihua_landing[String(h).slice(-2)] : ''}`).join('\n')}`.trim();

// ------------------------------------------------------------------ 紫微疊盤（使用者 2026-12-18）
// 點大限或流年，就把那一層疊到命盤上：每宮標出大限／流年宮名、星旁標大限／流年四化、流曜放進所在宮。
// 最多三層（本命＋大限＋流年），照本站「每次只疊三層」的口徑；預設只看本命。
const PALACE_ORDER = ['命宮', '兄弟宮', '夫妻宮', '子女宮', '財帛宮', '疾厄宮', '遷移宮', '交友宮', '官祿宮', '田宅宮', '福德宮', '父母宮'];
const PALACE_SHORT = { 命宮: '命', 兄弟宮: '兄', 夫妻宮: '夫', 子女宮: '子', 財帛宮: '財', 疾厄宮: '疾', 遷移宮: '遷', 交友宮: '友', 官祿宮: '官', 田宅宮: '田', 福德宮: '福', 父母宮: '父' };
/** 某一層的命宮在 lifeBranch 時，branch 那一格是這層的哪一宮（宮位逆著地支排） */
function layerPalaceName(lifeBranch, branch) {
  const a = BRANCHES12.indexOf(lifeBranch), b = BRANCHES12.indexOf(branch);
  return a < 0 || b < 0 ? '' : PALACE_ORDER[(a - b + 12) % 12];
}
/** 「天同化祿」→ { star: '天同', hua: '祿' } */
const splitHua = (s) => { const m = String(s || '').match(/^(.+)化([祿權科忌])$/); return m ? { star: m[1], hua: m[2] } : null; };

/** 流曜顯示名：流祿→年祿、流月擎羊→月羊、流日祿存→日祿 */
function flowLabel(name) {
  const short = (t) => t.replace('祿存', '祿').replace('擎羊', '羊').replace('陀羅', '陀');
  if (name.startsWith('大限')) return '大' + short(name.slice(2));
  if (name.startsWith('小限')) return '小' + short(name.slice(2));
  if (name.startsWith('流月')) return '月' + short(name.slice(2));
  if (name.startsWith('流日')) return '日' + short(name.slice(2));
  return '年' + short(name.replace(/^流/, ''));
}
const LAYER_STYLE = { 大限: ['dx', '大'], 小限: ['xx', '小'], 流年: ['ln', '年'], 流月: ['ly', '月'], 流日: ['lr', '日'] };
/** 命盤上目前疊的層（給「複製給 AI 的文字」用，使用者 2027-01-02）：{ text, layers:[{name, life, sihua, flow}] }；只看本命時是 null */
let zwOverlayNow = null;

/** 疊盤控制器：wrap 是 renderZiweiGrid 的外框。
 *  set({dx, ln})：大限／流年面板用（dx、ln 是 luck payload 的大限、流年）；set({dx, xx, xxYear})：大限組（本命＋大限＋小限）；
 *  set({ layers: [{name, life_branch, sihua, flow}], text })：流月、流日組（後端 /api/luck/date 給的層）；set(null) 回到本命 */
function ziweiOverlay(wrap, chart) {
  const line = wrap.querySelector('.ov-line');
  const listeners = [];
  const clearAll = () => {
    wrap.querySelectorAll('.ov').forEach((n) => n.remove());
    wrap.querySelectorAll('.palace').forEach((n) => n.classList.remove('ov-dx-life', 'ov-ln-life', 'ov-ly-life', 'ov-lr-life', 'ov-xx-life'));
  };
  const set = (sel) => {
    clearAll();
    let layers = [], text = '';
    if (sel && Array.isArray(sel.layers)) {
      layers = sel.layers.filter(Boolean).map((L) => ({ key: (LAYER_STYLE[L.name] || ['ln'])[0], tag: (LAYER_STYLE[L.name] || ['', ''])[1], name: L.name, life: L.life_branch, sihua: L.sihua, flow: L.flow, year: L.year ?? null }));
      text = sel.text || layers.map((L) => L.name).join('＋');
    } else if (sel && (sel.dx || sel.ln || sel.xx)) {
      const dx = sel.dx, ln = sel.ln, xx = sel.xx;
      // 大限的祿存擎羊陀羅：大限組（只疊大限，或大限＋小限）才放，同給 AI 的大限組；流年組照舊只放流年流曜
      layers = [dx && { key: 'dx', tag: '大', name: '大限', life: dx.branch, sihua: dx.sihua, flow: ln ? null : dx.flow },
        xx && { key: 'xx', tag: '小', name: '小限', life: xx.branch, sihua: xx.sihua, flow: xx.flow, year: sel.xxYear },
        ln && { key: 'ln', tag: '年', name: '流年', life: ln.branch, sihua: ln.sihua, flow: ln.flow_stars, year: ln.year }].filter(Boolean);
      text = '本命＋' + [dx && `${dx.gz || ''}大限（${daxianAges(dx)}）`, xx && `${sel.xxYear || ''} 小限（虛歲 ${xx.age}，${xx.palace}・${xx.branch}）`, ln && `${ln.year} ${ln.gz || ''}流年`].filter(Boolean).join('＋');
    }
    zwOverlayNow = layers.length ? { text, date: (sel && sel.date) || null, layers: layers.map((L) => ({ name: L.name, life: L.life, sihua: L.sihua || [], flow: L.flow || {}, year: L.year ?? null })) } : null;
    document.dispatchEvent(new CustomEvent('zw-overlay'));   // 複製給 AI：選了別年就先在背景算那一年的細項（app.js）
    if (!layers.length) {
      line.hidden = true;
      listeners.forEach((fn) => fn(null));
      return;
    }
    const missing = [];
    for (const pal of wrap.querySelectorAll('.palace')) {
      const br = pal.dataset.branch;
      const names = layers.map((L) => {
        const n = layerPalaceName(L.life, br);
        return el('span', { class: `ov ov-name ov-${L.key}${n === '命宮' ? ' life' : ''}`, text: `${L.tag}${PALACE_SHORT[n] || ''}`, title: `${L.name}${n}` });
      });
      const head = pal.querySelector('.p-head');
      if (head) head.after(el('div', { class: 'ov ov-names' }, names));
      for (const L of layers) if (L.life === br) pal.classList.add(`ov-${L.key}-life`);
    }
    for (const L of layers) {
      for (const s of L.sihua || []) {
        const h = splitHua(s);
        if (!h) continue;
        const starEl = wrap.querySelector(`.palace [data-star="${CSS.escape(h.star)}"]`);
        const badge = el('span', { class: `ov ov-hua ov-${L.key} ovh-${h.hua}`, text: `${L.tag}${h.hua}`, title: `${L.name}四化：${s}` });
        if (starEl) starEl.append(badge); else missing.push(`${L.tag}${h.hua}：${h.star}`);
      }
    }
    const byBranch = {};
    for (const L of layers) for (const [name, br] of Object.entries(L.flow || {})) (byBranch[br] ||= []).push([flowLabel(name), L.key]);
    for (const [br, list] of Object.entries(byBranch)) {
      const pal = wrap.querySelector(`.palace[data-branch="${br}"]`);
      if (pal) (pal.querySelector('.major') || pal).after(el('div', { class: 'ov ov-flow', title: '流曜（流年、流月、流日的祿存擎羊陀羅等）' }, list.map(([t, k]) => el('span', { class: `ov-${k}`, text: t }))));
    }
    line.hidden = false;
    append(clear(line), el('b', { text: '疊：' }), text,
      missing.length > 0 && el('span', { class: 'hint', text: `（盤上沒有的星：${missing.join('、')}）` }),
      el('button', { type: 'button', class: 'btn small ov-reset', text: '只看本命', onclick: () => set(null) }));
    listeners.forEach((fn) => fn(sel));
  };
  return { set, onChange: (fn) => listeners.push(fn) };
}

/** 大限 → 流年面板：12 個大限膠囊（點一個展開 10 個流年卡；流年卡再點開歲前／將前）。
 *  有 overlay（ziweiOverlay）時：點大限＝疊本命＋大限，點流年卡＝疊本命＋大限＋流年 */
function renderLuckPanel(luck, { year = null, overlay = null } = {}) {
  if (!nonEmpty(luck) || !hasItems(luck.daxian)) return null;
  const thisYear = year || new Date().getFullYear();
  const lnArea = el('div', { class: 'ln-area' });
  const row = el('div', { class: 'dx-row' });
  let active = null, activeDx = null, mode = 'liunian', pickedLn = null;
  const pickYear = (ln, on) => {
    if (!overlay) return;
    pickedLn = on ? ln : null;
    if (!on) { overlay.set({ dx: activeDx }); return; }
    if (mode === 'xiaoxian') overlay.set(ln.xiaoxian ? { dx: activeDx, xx: ln.xiaoxian, xxYear: ln.year } : { dx: activeDx });
    else overlay.set({ dx: activeDx, ln });
  };
  const modeBtns = {};
  const setMode = (m) => {
    mode = m;
    Object.entries(modeBtns).forEach(([k, b]) => { b.classList.toggle('active', k === m); b.setAttribute('aria-pressed', String(k === m)); });
    lnArea.querySelectorAll('.ln.clickable').forEach((c) => { c.title = m === 'xiaoxian' ? '點這一年，把這年的小限疊到命盤上（本命＋大限＋小限；再點一次取消）' : '點這一年，把流年疊到命盤上（再點一次取消）'; });
    if (pickedLn) pickYear(pickedLn, true);
  };
  if (overlay) {
    modeBtns.liunian = el('button', { type: 'button', class: 'seg-btn active', text: '流年', 'aria-pressed': 'true', title: '點流年卡：疊本命＋大限＋流年', onclick: () => setMode('liunian') });
    modeBtns.xiaoxian = el('button', { type: 'button', class: 'seg-btn', text: '小限', 'aria-pressed': 'false', title: '點流年卡：疊本命＋大限＋那一年的小限（大限組）', onclick: () => setMode('xiaoxian') });
  }
  const show = (dx, btn) => {
    if (active) { active.classList.remove('open'); active.setAttribute('aria-expanded', 'false'); }
    active = btn; activeDx = dx; pickedLn = null; btn.classList.add('open'); btn.setAttribute('aria-expanded', 'true');
    clear(lnArea).append(
      el('div', { class: 'dx-detail' },
        el('b', { text: `${dx.palace || ''}・${dx.gz || ''}大限` }), el('span', { class: 'hint', text: `${daxianAges(dx)}　${daxianYears(dx)}${dx.changsheng ? '　' + dx.changsheng : ''}` }),
        hasItems(dx.sihua) && el('span', { class: 'lbl', text: `大限四化（${dx.stem || ''}干）` }), sihuaTags(dx)),
      el('div', { class: 'ln-grid' }, (dx.liunian || []).map((ln) => renderLiunianCard(ln, thisYear, { onPick: overlay ? pickYear : null, mode }))),
    );
  };
  let first = null, cur = null;
  for (const dx of luck.daxian) {
    const btn = el('button', { type: 'button', class: `dx${dx.current ? ' current' : ''}`, title: daxianTitle(dx), 'aria-expanded': 'false' },
      el('span', { class: 'pal', text: dx.palace || '' }),
      el('span', { class: 'gz', text: dx.gz || '' }),
      el('span', { class: 'age', text: daxianAges(dx).replace(' 歲', '') }),
      dx.changsheng && el('span', { class: 'cs', text: dx.changsheng }));
    btn.addEventListener('click', () => {
      const again = overlay && active === btn && btn.classList.contains('picked');
      show(dx, btn);
      if (overlay) overlay.set(again ? null : { dx });
    });
    row.append(btn);
    first ??= [dx, btn];
    if (dx.current && !cur) cur = [dx, btn];
  }
  const def = cur || first;
  if (def) show(def[0], def[1]);
  // 疊盤狀態同步到面板：被疊的大限膠囊、流年卡標 picked；回到本命就全部取消
  if (overlay) overlay.onChange((sel) => {
    row.querySelectorAll('.dx').forEach((b) => b.classList.toggle('picked', Boolean(sel && sel.dx) && b === active));
    lnArea.querySelectorAll('.ln').forEach((c) => {
      const y = sel && (sel.ln ? sel.ln.year : sel.xxYear);
      const on = y != null && String(c.dataset.year) === String(y);
      c.classList.toggle('picked', on);
      if (!on) { c.classList.remove('open'); const g = c.querySelector('.ln-gods'); if (g) g.hidden = true; }
    });
  });
  const meta = [luck.forward === true ? '順行' : luck.forward === false ? '逆行' : null, luck.start_age != null ? `${luck.start_age} 歲起第一大限` : null].filter(Boolean).join('・');
  return el('div', { class: 'luck' },
    el('h4', { class: 'dtitle' }, '大限 → 流年', meta && el('small', { class: 'hint', text: meta }),
      luck.age_now != null && el('small', { class: 'hint', 'data-private': true, text: `${meta ? '・' : ''}今年虛歲 ${luck.age_now}` }),   // 匯出勾隱藏時拿掉
      overlay && el('span', { class: 'seg xx-mode', role: 'group', 'aria-label': '點流年卡疊哪一層' }, el('small', { class: 'hint', text: '點流年卡疊：' }), modeBtns.liunian, modeBtns.xiaoxian)),
    row, lnArea,
    el('p', { class: 'hint', text: overlay ? '點大限：把大限疊到命盤上，並列出十個流年；點流年卡：再疊上那一年的流年（或切到「小限」疊那一年的小限，照大限組：本命＋大限＋小限），同時展開歲前／將前十二神；再點一次或按「只看本命」取消。' : '點大限看十個流年；點流年卡看歲前／將前十二神。' }));
}

/** 報告用：目前大限＋今年流年（不可互動、十二神直接展開） */
function renderLuckNow(luck, { year = null } = {}) {
  if (!nonEmpty(luck) || !hasItems(luck.daxian)) return null;
  const thisYear = year || new Date().getFullYear();
  const dx = luck.daxian.find((d) => d.current) || luck.daxian.find((d) => (d.liunian || []).some((l) => l.year === thisYear)) || null;
  if (!dx) return null;
  const ln = (dx.liunian || []).find((l) => l.current === true) || (dx.liunian || []).find((l) => l.year === thisYear) || null;
  return el('div', { class: 'luck luck-now' },
    el('div', { class: 'dx-detail' },
      el('b', { text: `目前大限：${dx.palace || ''}・${dx.gz || ''}` }), el('span', { class: 'hint', text: `${daxianAges(dx)}　${daxianYears(dx)}${dx.changsheng ? '　' + dx.changsheng : ''}` }),
      hasItems(dx.sihua) && el('span', { class: 'lbl', text: `大限四化（${dx.stem || ''}干）` }), sihuaTags(dx)),
    ln && el('div', { class: 'ln-grid one' }, renderLiunianCard(ln, thisYear, { interactive: false, godsOpen: true })));
}

/** 紫微 4×4 盤面（含中央資訊區）；compact 時不列雜曜 */
function renderZiweiGrid(chart, { compact = false } = {}) {
  const p = chart.payload || {};
  const lunar = p.lunar || {};
  const bodyPalace = (p.palaces || []).find((x) => x.is_body);
  const laiyin = (p.palaces || []).find((x) => x.is_laiyin);
  const cur = chart.facts.find((f) => f.id === 'ziwei.daxian.current');
  const row = (...pairs) => el('div', { class: 'row' }, pairs.filter(([, v]) => v != null && v !== '').map(([k, v, id]) => el('span', { 'data-private': ['農曆', '虛歲'].includes(k) || null }, el('b', { text: k }, id && schoolMark(chart, id)), v)));   // 農曆生日、虛歲：匯出勾隱藏時拿掉
  const huaAlts = huaAltTitles(chart);
  const huaTag = (h) => el('span', { class: `hua hua-${h}${huaAlts['化' + h] ? ' alt' : ''}`, text: h, title: huaAlts['化' + h] || null });
  const flyLine = el('div', { class: 'fly-line', hidden: true });
  const grid = el('div', { class: `ziwei-grid${compact ? ' compact' : ''}` },
    (p.palaces || []).map((pl) => renderPalace(pl, p.life_branch, chart, { compact })),
    el('div', { class: 'ziwei-center' },
      el('div', { class: 'who', text: (chart.birth && chart.birth.name) || '命主' }),
      row(['農曆', lunar.year_gz ? `${lunar.year_gz}年${lunar.is_leap ? '閏' : ''}${lunar.raw_month ?? lunar.month}月${lunar.day}日${p.hour_branch ? ' ' + p.hour_branch + '時' : ''}` : null, 'ziwei.lunar']),
      row(['五行局', p.five_class, 'ziwei.five_class'], ['虛歲', p.age]),
      row(['命主', p.soul_star, 'ziwei.soul_star'], ['身主', p.body_star, 'ziwei.body_star']),
      row(['命宮', p.life_branch, 'ziwei.life_palace'], ['身宮', bodyPalace ? `${bodyPalace.name}（${p.body_branch}）` : p.body_branch, 'ziwei.body_palace']),
      laiyin && row(['來因宮', `${laiyin.name}（${laiyin.gz || laiyin.stem + laiyin.branch}）`, 'ziwei.laiyin_palace']),
      cur && row(['目前大限', cur.value, 'ziwei.daxian.current']),
      el('div', { class: 'hint' }, huaTag('祿'), ' ', huaTag('權'), ' ', huaTag('科'), ' ', huaTag('忌'), ' 生年四化', schoolMark(chart, ['ziwei.hua.化祿', 'ziwei.hua.化權', 'ziwei.hua.化科', 'ziwei.hua.化忌']), '・', el('span', { class: 'lucky', text: '吉星' }), '・', el('span', { class: 'unlucky', text: '煞星' })),
      el('div', { class: 'hint fly-hint', text: (p.palaces || []).some((x) => x.fly) ? '點任一宮：標出它的三方四正（本宮、對宮、三合），並看它的宮干飛化（祿權科忌飛到哪、忌沖哪）' : '點任一宮：標出它的三方四正（本宮、對宮、三合）' }),
      flyLine,
      el('div', { class: 'ov-line', hidden: true }),
      // 紫占的占盤不列格局（2026-12-20 使用者決定）：占盤只看這件事的宮位，格局是論本命的
      !p.zizhan && renderGeju(chart),
      !p.zizhan && renderPatterns(p.enrich),
      !p.zizhan && renderPosPatterns(chart),
    ));
  bindFly(grid, p.palaces || [], flyLine);
  return el('div', { class: 'ziwei-wrap' }, grid);
}

/** 忌轉忌追 3 站（使用者 2026-12-11）：和後端 feixing.ji_chain 同一套停止規則（自化忌、飛回走過的宮、星不在盤上） */
const JI_STEPS = 3;
function jiChainText(byBranch, src, first) {
  const seen = new Set([src, first]);
  let cur = first;
  const out = [];
  let why = `已追 ${JI_STEPS} 站`;
  for (let i = 1; i <= JI_STEPS; i += 1) {
    const f = ((byBranch[cur] || {}).fly || {})['化忌'];
    if (!f) break;
    const p = byBranch[cur];
    if (!f.to) { out.push(`第${i}站 ${p.name}（${p.stem}干）${f.star}忌（星不在盤上）`); why = '停止'; break; }
    out.push(`第${i}站 ${p.name}（${p.stem}干）${f.star}忌→${f.to === cur ? '自化' : byBranch[f.to].name}`);
    if (f.to === cur) { why = '自化忌，停止'; break; }
    if (seen.has(f.to)) { why = '飛回走過的宮，停止'; break; }
    seen.add(f.to);
    cur = f.to;
  }
  return out.length ? `；忌轉忌：${out.join('；')}（${why}）` : '';
}

/** 點宮看宮干飛化（使用者 2026-12-10）：在落點宮標祿權科忌、在忌沖的宮標「沖」；再點同一宮取消。資料是後端的 palaces[].fly。 */
/** 三方四正連線（使用者 2026-12-18，參考一般紫微排盤軟體的畫法）：
 *  每一宮固定一個端點——四邊中間的宮取朝盤中央那條邊的中點，四個角落宮取朝內的那個角；
 *  本宮與兩個三合宮連成虛線三角形，本宮再連一條點狀虛線到對宮。線只畫在中央區，不擋點擊；盤面大小改變時重畫。 */
function drawSanfang(grid, branches) {
  grid.querySelectorAll('.sf-svg').forEach((n) => n.remove());
  if (!branches) return;
  const g = grid.getBoundingClientRect();
  if (!g.width || !g.height) return;
  const anchor = (br) => {
    const node = grid.querySelector(`.palace[data-branch="${br}"]`);
    const pos = ZIWEI_POS[br];
    if (!node || !pos) return null;
    const r = node.getBoundingClientRect();
    const L = r.left - g.left, T = r.top - g.top, R = L + r.width, B = T + r.height;
    const [row, col] = pos;
    const x = col === 1 ? R : col === 4 ? L : (L + R) / 2;   // 左欄取右緣、右欄取左緣、中間兩欄取中點
    const y = row === 1 ? B : row === 4 ? T : (T + B) / 2;   // 上排取下緣、下排取上緣、中間兩排取中點
    return [x, y];
  };
  const [self, opp, he1, he2] = branches.map(anchor);
  if (!self || !opp || !he1 || !he2) return;
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', 'sf-svg');
  svg.setAttribute('width', g.width); svg.setAttribute('height', g.height);
  svg.setAttribute('viewBox', `0 0 ${g.width} ${g.height}`);
  svg.setAttribute('aria-hidden', 'true');
  const seg = (a, b, cls) => {
    const l = document.createElementNS(NS, 'line');
    l.setAttribute('x1', a[0]); l.setAttribute('y1', a[1]); l.setAttribute('x2', b[0]); l.setAttribute('y2', b[1]);
    l.setAttribute('class', cls);
    svg.append(l);
  };
  seg(self, he1, 'sf-tri'); seg(he1, he2, 'sf-tri'); seg(he2, self, 'sf-tri');   // 三方（三合）
  seg(self, opp, 'sf-opp-line');                                                  // 四正：本宮連對宮
  grid.append(svg);
}

function bindFly(grid, palaces, line) {
  // 點宮位（使用者 2026-12-18）：同時標三方四正（本宮、對宮、兩個三合宮）與這一宮的宮干飛化；再點一次取消
  const byBranch = Object.fromEntries(palaces.map((x) => [x.branch, x]));
  let current = null;
  const reset = () => {
    grid.querySelectorAll('.fly-badge, .sf-badge').forEach((n) => n.remove());
    grid.querySelectorAll('.fly-src, .fly-hit, .fly-clash, .sf-self, .sf-opp, .sf-he').forEach((n) => n.classList.remove('fly-src', 'fly-hit', 'fly-clash', 'sf-self', 'sf-opp', 'sf-he'));
    line.hidden = true; line.replaceChildren();
    sfBranches = null; drawSanfang(grid, null);
  };
  let sfBranches = null;
  if (typeof ResizeObserver === 'function') new ResizeObserver(() => { if (sfBranches) drawSanfang(grid, sfBranches); }).observe(grid);
  const at = (b, k) => BRANCHES12[(BRANCHES12.indexOf(b) + k) % 12];
  grid.addEventListener('click', (e) => {
    if (e.target.closest('button')) return;
    const cell = e.target.closest('.palace');
    if (!cell || !grid.contains(cell)) return;
    const b = cell.dataset.branch;
    reset();
    if (current === b) { current = null; return; }
    current = b;
    const src = byBranch[b];
    if (!src) return;
    // 三方四正：本宮、對宮（+6）、三合（+4、+8）
    const tri = [[b, 'sf-self', ''], [at(b, 6), 'sf-opp', '對宮'], [at(b, 4), 'sf-he', '三合'], [at(b, 8), 'sf-he', '三合']];
    for (const [br, cls, label] of tri) {
      const node = grid.querySelector(`.palace[data-branch="${br}"]`);
      if (!node) continue;
      node.classList.add(cls);
      if (label) node.append(el('span', { class: 'sf-badge', text: label, title: `${src.name}的${label}` }));
    }
    sfBranches = [b, at(b, 6), at(b, 4), at(b, 8)];
    drawSanfang(grid, sfBranches);
    const nm = (br) => (byBranch[br] || {}).name || br;
    const triText = `三方四正：${src.name}（本宮）、${nm(at(b, 6))}（對宮）、${nm(at(b, 4))}、${nm(at(b, 8))}（三合）`;
    const parts = [];
    if (src.fly) {
      cell.classList.add('fly-src');
      for (const h of ['化祿', '化權', '化科', '化忌']) {
        const f = (src.fly || {})[h];
        if (!f) continue;
        const k = h.slice(-1);
        if (!f.to) { parts.push(`${k}：${f.star}（不在盤上）`); continue; }
        const dest = grid.querySelector(`.palace[data-branch="${f.to}"]`);
        const self = f.to === b;
        if (dest) { dest.classList.add('fly-hit'); dest.append(el('span', { class: `fly-badge hua-${k}`, text: self ? `自${k}` : `${k}入`, title: `${src.name}（${src.stem}干）${f.star}${h}${self ? '：自化' : `入${byBranch[f.to].name}`}` })); }
        let txt = `${k}→${self ? '本宮（自化）' : byBranch[f.to].name}（${f.star}）`;
        if (k === '忌') {
          const ob = at(f.to, 6);
          const od = grid.querySelector(`.palace[data-branch="${ob}"]`);
          if (od) { od.classList.add('fly-clash'); od.append(el('span', { class: 'fly-badge clash', text: '沖', title: `${src.name}飛忌入${byBranch[f.to].name}，沖${byBranch[ob].name}` })); }
          txt += `，沖${byBranch[ob].name}`;
          if (!self) txt += jiChainText(byBranch, b, f.to);
        }
        parts.push(txt);
      }
    }
    append(clear(line),
      el('div', { class: 'sf-text', text: triText }),
      parts.length > 0 && el('div', { text: `${src.name}（${src.stem}干）飛化：${parts.join('；')}。` }),
      el('div', { class: 'hint', text: '再點一次取消。' }));
    line.hidden = false;
  });
}

/** 盤面標示說明：框線顏色分派別（各派通用／三合派／飛星派），字色是祿權科忌。範例用的就是盤上同一套樣式 */
function renderZiweiLegend() {
  const tag = (cls, text) => el('span', { class: cls, text });
  const row = (school, cls, ...items) => el('div', { class: `zl-row ${cls}` }, el('b', { text: school }), el('span', { class: 'zl-items' }, items));
  const item = (sample, text) => el('span', { class: 'zl-item' }, sample, text);
  return el('div', { class: 'ziwei-legend' },
    row('各派通用', 'common',
      item([tag('hua hua-祿', '祿'), tag('hua hua-權', '權'), tag('hua hua-科', '科'), tag('hua hua-忌', '忌')], '生年四化（實心色塊）'),
      item(tag('body-mark', '身'), '身宮'),
      item(null, '宮干、主星、吉星、煞星、大限四化、流年四化')),
    row('三合派', 'sanhe',
      item(el('sup', { class: 'bri good', text: '廟' }), '廟旺（星名右上小字）'),
      item(tag('ptn', '祿馬交馳'), '格局（成格條件符合才列；虛線框＝有破格條件，滑鼠停留看三層條件）'),
      item(null, '大限→流年的流曜、歲前／將前')),
    row('飛星派', 'feixing',
      item(tag('laiyin-mark', '來因'), '來因宮：宮干＝生年天干'),
      item(tag('zihua zh-忌', '自忌'), '自化：本宮宮干化本宮的星'),
      item(tag('zihua in zh-祿', '入祿'), '對宮化入：對宮宮干化本宮的星')),
    row('疊盤', 'overlay',
      item([tag('ov-name ov-dx life', '大命'), tag('ov-name ov-ln', '年財'), tag('ov-name ov-ly', '月官'), tag('ov-name ov-lr', '日父')], '這一宮是大限／流年／流月／流日的哪一宮（實心＝那一層的命宮）'),
      item([tag('ov-hua ov-dx ovh-祿', '大祿'), tag('ov-hua ov-xx ovh-權', '小權'), tag('ov-hua ov-ln ovh-忌', '年忌'), tag('ov-hua ov-ly ovh-權', '月權'), tag('ov-hua ov-lr ovh-科', '日科')], '大限（藍）、小限（紫灰）、流年（橙）、流月（青綠）、流日（桃紅）四化'),
      item(el('span', { class: 'ov-flow zl-ov' }, el('span', { class: 'ov-ln', text: '年羊' }), el('span', { class: 'ov-ly', text: '月祿' })), '流曜（祿存、擎羊、陀羅等）')),
    row('點宮位', 'sanfang',
      item(tag('sf-badge', '對宮'), '對宮'), item(tag('sf-badge', '三合'), '三合宮（和本宮、對宮合稱三方四正）')),
    row('流派設定', 'school',
      item(tag('school-mark', '派'), '換一派這格會不同（滑過去看另一派）')),
    el('p', { class: 'zl-note', text: '紫色框＝飛星派才用的標示，三合派一般不論；四化的顏色（綠祿、黃權、藍科、紅忌）在哪一派都一樣。' }));
}

/** 流月／流日疊盤控制列（使用者 2026-12-18）：日期欄（和八字共用）＋「疊流月」「疊流日」。
 *  luckDate：{ date, fetch(date) → /api/luck/date 的回應, onDate(date) }；照三層口徑：流月＝大限＋流年＋流月、流日＝流年＋流月＋流日 */
function ziweiDateControl(overlay, luckDate) {
  const input = el('input', { type: 'date', value: luckDate.date, min: '1900-01-01', max: '2100-12-31', 'aria-label': '流月流日的日期' });
  const msg = el('span', { class: 'hint ov-date-msg' });
  const btns = {};
  let mode = null;
  const run = async (m) => {
    const day = input.value;
    if (!day) { msg.textContent = '請先選日期。'; return; }
    luckDate.onDate && luckDate.onDate(day);
    msg.textContent = '計算中…';
    try {
      const r = await luckDate.fetch(day);
      if (!r || !r.ziwei) { msg.textContent = (r && r.ziwei_error) || '這一天排不出流月、流日。'; return; }
      const z = r.ziwei;
      const names = (z.groups && z.groups[m]) || (m === 'liuri' ? ['流年', '流月', '流日'] : ['大限', '流年', '流月']);
      const pick = { 大限: z.daxian, 流年: z.liunian, 流月: z.liuyue, 流日: z.liuri };
      const layers = names.map((n) => pick[n]).filter(Boolean);
      const when = `${day.replaceAll('-', '/')}・${r.lunar || ''}`;
      overlay.set({ mode: m, date: day, layers, text: `${layers.map((L) => L.name).join('＋')}（${when}${m === 'liuri' ? `・${z.liuri.note.match(/（(.+日)）/)?.[1] || ''}` : ''}）` });
      mode = m;
      msg.textContent = (z.notes || []).join('；');
      Object.entries(btns).forEach(([k, b]) => b.classList.toggle('active', k === m));
    } catch (e) {
      msg.textContent = `排不出來：${e.message || e}`;
    }
  };
  // 再按一次已亮的按鈕＝取消，回到本命（使用者 2027-01-02：原本再按只會重算，看起來沒反應）
  const toggle = (m) => (mode === m ? overlay.set(null) : run(m));
  btns.liuyue = el('button', { type: 'button', class: 'btn small', text: '疊流月', title: '大限＋流年＋流月（每次只疊三層）；再按一次取消', onclick: () => toggle('liuyue') });
  btns.liuri = el('button', { type: 'button', class: 'btn small', text: '疊流日', title: '流年＋流月＋流日（每次只疊三層）；再按一次取消', onclick: () => toggle('liuri') });
  input.addEventListener('change', () => { if (input.value) { luckDate.onDate && luckDate.onDate(input.value); if (mode) run(mode); } });
  overlay.onChange((sel) => { if (!sel || !sel.mode) { mode = null; Object.values(btns).forEach((b) => b.classList.remove('active')); } });
  return el('div', { class: 'ov-date' },
    el('b', { text: '流月／流日' }), input, btns.liuyue, btns.liuri, msg,
    el('p', { class: 'hint', text: '選一天，按「疊流月」看大限＋流年＋流月、按「疊流日」看流年＋流月＋流日（照每次只疊三層）；亮著的按鈕再按一次就取消、回到本命。星曜位置仍是本命盤。日期和八字的流月、流日柱共用。' }));
}

function renderZiwei(chart, { luckDate = null } = {}) {
  const p = chart.payload || {};
  const thisYear = chart.cast_at ? Number(String(chart.cast_at).slice(0, 4)) : null;
  if (p.zizhan) {                     // 紫占（2026-12-17）：問事當下排的占盤，只有一層，沒有大限流年
    return el('div', { class: 'card' },
      el('h3', {}, '紫占盤', schoolTitle(chart.school)),
      el('p', { class: 'subject', text: chart.subject }),
      renderZiweiGrid(chart),
      renderZiweiLegend(),
      el('p', { class: 'scroll-hint', text: '命盤可左右滑動' }),
      el('p', { class: 'hint', text: '用問事當下的時間排盤，只看這一張占盤（不疊大限、流年）；命宮代表問事的人。' }),
      warningsBlock(chart.warnings));
  }
  const grid = renderZiweiGrid(chart);
  const overlay = ziweiOverlay(grid, chart);
  return el('div', { class: 'card' },
    el('h3', {}, '紫微斗數命盤', schoolTitle(chart.school)),
    el('p', { class: 'subject', text: chart.subject }),
    grid,
    renderZiweiLegend(),
    el('p', { class: 'scroll-hint', text: '命盤可左右滑動' }),
    warningsBlock(chart.warnings),
    luckDate && ziweiDateControl(overlay, luckDate),
    renderLuckPanel(p.luck, { year: thisYear, overlay }),
    ('luck' in p && p.luck == null) && el('p', { class: 'hint', text: '大限 → 流年：需要性別才能定大限方向，請在出生資料填性別。' }),
  );
}

// ------------------------------------------------------------------ 小六壬（12-2 加映）
const XL_LUCK_CLASS = { 吉: 'ji', 凶: 'xiong' };

/** 小六壬盤面：六宮一排，標出月上、日上、時上各落哪一宮 → 三步怎麼數的 → 本課、三宮走勢、宜忌。bare：報告用，不帶標題列 */
function renderXiaoliuren(chart, { bare = false } = {}) {
  const p = chart.payload || {};
  const fact = (id) => (chart.facts || []).find((f) => f.id === id) || {};
  const steps = p.steps || [];
  const marks = {};                                  // 宮名 → ['月', '日', '時']
  for (const s of steps) (marks[s.palace] ??= []).push(String(s.label || '').slice(0, 1));
  const palaces = el('div', { class: 'xl-palaces' }, (p.palaces || []).map((g) => el('div', {
    class: `xl-palace ${XL_LUCK_CLASS[g.luck] || ''}${g.name === p.result ? ' result' : ''}${marks[g.name] ? ' landed' : ''}`,
    title: `${g.name}：${g.omen}；${g.meaning}`,
  },
    el('span', { class: 'xl-name', text: g.name }),
    el('span', { class: `xl-luck ${XL_LUCK_CLASS[g.luck] || ''}`, text: g.luck }),
    el('small', { class: 'xl-attr', text: `${g.element}・${g.direction}・${g.god}` }),
    el('span', { class: 'xl-marks' }, (marks[g.name] || []).map((m) => el('span', { class: 'xl-mark', text: m, title: `${m}上落在${g.name}` }))))));
  const stepRow = (id) => {
    const f = fact(id);
    return f.id && el('li', {}, el('b', {}, f.label, schoolMark(chart, id)), el('span', { class: 'xl-val', text: f.value }), f.note && el('small', { text: f.note }));
  };
  const kv = (label, id, withNote = false) => { const f = fact(id); return f.id && el('div', {}, el('b', { text: label }, schoolMark(chart, id)), el('span', { text: f.value + (withNote && f.note ? `（${f.note}）` : ''), title: f.note || null })); };
  const res = fact('xiaoliuren.result');
  const how = el('details', { class: 'xm-how xl-how', open: bare },
    el('summary', { text: '每一步怎麼數的' }),
    el('ul', {}, ['xiaoliuren.hour', 'xiaoliuren.lunar', 'xiaoliuren.step.month', 'xiaoliuren.step.day', 'xiaoliuren.step.hour', 'xiaoliuren.result', 'xiaoliuren.path']
      .map((id) => fact(id)).filter((f) => f.id && f.how).map((f) => el('li', {}, el('b', { text: f.label }), '：',
        f.how.startsWith(f.label + '：') ? f.how.slice(f.label.length + 1) : f.how))));   // how 開頭已寫標題的，不要印兩次
  return el('div', { class: 'card xiaoliuren' },
    !bare && el('h3', {}, '小六壬', schoolTitle(chart.school)),
    !bare && el('p', { class: 'subject', text: chart.subject }),
    warningsBlock(chart.warnings),
    palaces,
    el('div', { class: 'kv' }, kv('起課時刻', 'xiaoliuren.moment'), kv('時辰', 'xiaoliuren.hour', true), kv('農曆月日', 'xiaoliuren.lunar', true)),
    el('ol', { class: 'xl-steps' }, stepRow('xiaoliuren.step.month'), stepRow('xiaoliuren.step.day'), stepRow('xiaoliuren.step.hour')),
    el('div', { class: `xl-result ${XL_LUCK_CLASS[p.luck] || ''}` },
      el('b', {}, '本課', schoolMark(chart, 'xiaoliuren.result')), el('span', { class: 'xl-res', text: res.value || '—' }), res.note && el('small', { text: res.note })),
    el('div', { class: 'kv' }, kv('三宮走勢', 'xiaoliuren.path'), kv('宜忌', 'xiaoliuren.advice'),
      hasItems(p.candidates) && kv('十二時辰候選', 'xiaoliuren.candidates')),
    how);
}

// ------------------------------------------------------------------ 大六壬（12-7）
/** 大六壬盤面：天地盤（地盤固定在外圈，格內是天盤上神與天將）→ 四課 → 三傳；起課每一步可展開。bare：報告用，不帶標題列 */
function renderLiuren(chart, { bare = false } = {}) {
  const p = chart.payload || {};
  const fact = (id) => (chart.facts || []).find((f) => f.id === id) || {};
  const yj = p.yuejiang || {};
  const chuan = Array.isArray(p.chuan) ? p.chuan : [];
  const chuanAt = {};
  chuan.forEach((c, i) => { (chuanAt[c.branch] = chuanAt[c.branch] || []).push('初中末'[i]); });
  const genTag = (g, good) => el('span', { class: `lr-gen ${good ? 'good' : 'bad'}`, text: g, title: good ? '吉將' : '凶將' });
  const head = (text, ids) => el('h4', { class: 'lr-head' }, text, schoolMark(chart, ids));
  const plate = el('div', { class: 'lr-plate' },
    (p.plate || []).map((x) => {
      const [row, col] = ZIWEI_POS[x.ground] || [1, 1];
      return el('div', { class: `lr-cell${chuanAt[x.sky] ? ' in-chuan' : ''}${x.general === '貴人' ? ' gui' : ''}${x.ground === p.occupy ? ' occupy' : ''}`,
        style: `grid-row:${row};grid-column:${col}`, title: `地盤${x.ground}上是${x.sky}，乘${x.general}` },
        genTag(x.general, x.good),
        el('span', { class: 'lr-sky', text: x.sky }),
        el('span', { class: 'lr-ground', text: `地${x.ground}${x.ground === p.occupy ? '・占時' : ''}` }),
        chuanAt[x.sky] && el('span', { class: 'lr-tag', text: `${chuanAt[x.sky].join('')}傳` }));
    }),
    el('div', { class: 'lr-center' },
      el('div', { class: 'who', text: (chart.birth && chart.birth.name) || '起課' }),
      el('div', {}, `${p.day_gz || ''}日・${yj.branch || ''}將（${yj.name || ''}）加${p.occupy || ''}時`),
      el('div', { class: 'lr-kind' }, p.kind || '', schoolMark(chart, 'liuren.kind')),
      el('div', { class: 'hint', text: p.men ? `九宗門第 ${p.men_no} 門「${p.men}」` : '' }),
      el('div', { class: 'lr-chuan-line', text: chuan.map((c) => c.branch).join('　') })));
  // 四課：傳統由右往左寫（第一課在最右）
  const courses = el('div', { class: 'lr-courses' }, (p.courses || []).slice().reverse().map((c) => el('div', { class: 'lr-course', title: `${c.name}：上神${c.upper}${c.upper_elem}、下${c.lower}${c.lower_elem}，${c.relation}` },
    genTag(c.general, c.good),
    el('span', { class: 'lr-up', text: c.upper }),
    el('span', { class: 'lr-lo', text: c.lower }),
    el('small', { text: c.name }),
    el('span', { class: `lr-rel${/剋|克|賊/.test(c.relation) ? ' ke' : ''}`, text: c.relation }))));
  const chuanRows = el('div', { class: 'lr-chuan' }, chuan.map((c) => el('div', { class: 'lr-chuan-row', title: c.why },
    el('b', { text: `${c.pos}（${c.role}）` }),
    el('span', { class: 'lr-cb', text: c.branch }),
    el('span', { class: 'lr-elem', text: c.elem }),
    genTag(c.general, c.good_general),
    el('span', { class: 'lr-lq', text: `${c.liuqin}（${c.relation}）` }),
    el('small', { class: 'lr-why', text: c.why }))));
  const kv = (label, value, id) => el('div', {}, el('b', { text: label }, id && schoolMark(chart, id)), el('span', { text: value ?? '—' }));
  const how = el('details', { class: 'xm-how', open: bare },
    el('summary', { text: '怎麼起課的（每一步）' }),
    el('ol', {}, (p.steps || []).map((s) => el('li', { text: s }))),
    el('p', { class: 'hint', text: fact('liuren.yuejiang').how || '' }),
    el('p', { class: 'hint', text: fact('liuren.kind').how || '' }),
    el('p', { class: 'hint', text: fact('liuren.guiren').how || '' }));
  return el('div', { class: 'card liuren' },
    !bare && el('h3', {}, '大六壬', schoolTitle(chart.school)),
    !bare && el('p', { class: 'subject', text: chart.subject }),
    warningsBlock(chart.warnings),
    el('div', { class: 'kv' },
      kv('起課時刻', fact('liuren.moment').value, 'liuren.moment'),
      kv('月將', fact('liuren.yuejiang').value, 'liuren.yuejiang'),
      kv('占時', fact('liuren.occupy').value, 'liuren.occupy'),
      kv('貴人', fact('liuren.guiren').value, 'liuren.guiren')),
    head('天地盤', 'liuren.plate'), plate,
    head('四課', ['liuren.ke.1', 'liuren.ke.2', 'liuren.ke.3', 'liuren.ke.4']), courses,
    head('三傳', ['liuren.chuan.chu', 'liuren.chuan.zhong', 'liuren.chuan.mo']), chuanRows,
    el('p', { class: 'hint', text: fact('liuren.moment').note || '' }),
    how);
}

// ------------------------------------------------------------------ 解讀查核（解讀、報告共用）
function renderChecks(checks) {
  if (!checks) return null;
  const names = { chart_check: '命盤對照', citation_check: '引用查核', boundary_check: '邊界查核', consistency_check: '一致性' };
  const entries = Object.entries(checks).filter(([k, v]) => k.endsWith('_check') && v && typeof v === 'object');
  const issues = entries.flatMap(([k, v]) => (v.issues || []).map((i) => ({ check: names[k] || k, ...i })));
  const rel = checks.relevance;                    // 依據相關性：只提醒，不算不通過（使用者 2026-12-10）
  const relNotes = (rel && rel.issues) || [];
  return el('div', { class: 'card' },
    el('div', { class: 'checks' },
      entries.map(([k, v]) => el('span', { class: `check ${v.ok ? 'ok' : 'bad'}`, text: `${v.ok ? '✓' : '✗'} ${names[k] || k}` })),
      rel && el('span', { class: `check ${relNotes.length ? 'warn' : 'ok'}`, title: '每段的依據有沒有對到段落主題；只提醒，不算不通過',
        text: relNotes.length ? `⚠ 依據相關：${relNotes.length} 則提醒` : '✓ 依據相關' }),
      el('span', { class: 'check-summary', text: checks.summary || (checks.passed ? '全部通過' : '有未通過項目') })),
    relNotes.length > 0 && el('ul', { class: 'issues relevance-notes' }, relNotes.map((i) => el('li', {},
      el('code', { text: '提醒' }), `　段落「${i.title || i.section}」　${i.rule}`))),
    issues.length > 0 && el('ul', { class: 'issues' }, issues.map((i) => el('li', {},
      el('code', { text: i.check }), i.section ? `　段落「${i.section}」` : '', i.sentence ? `　句子：「${i.sentence}」` : '', i.rule ? `　規則：${i.rule}` : '',
      (!i.section && !i.sentence && !i.rule) ? '　' + JSON.stringify(i) : ''))));
}

// ------------------------------------------------------------------ 梅花易數
const MH_YAO = ['初', '二', '三', '四', '五', '上'];

/** 一個卦的六爻（上爻畫在最上面）。moving：本卦的動爻 1–6；roles：{upper:'體', lower:'用'}，標在上下卦旁 */
function mhHexagram(g, { moving = 0, roles = null, title = '' } = {}) {
  const lines = (g && Array.isArray(g.lines)) ? g.lines : [];
  const rows = [];
  for (let i = 5; i >= 0; i -= 1) {
    const yang = lines[i] === 1;
    const mv = moving === i + 1;
    rows.push(el('div', { class: `mh-line ${yang ? 'yang' : 'yin'}${mv ? ' moving' : ''}`, title: `${MH_YAO[i]}爻・${yang ? '陽' : '陰'}${mv ? '・動爻' : ''}` },
      yang ? el('span', { class: 'seg' }) : [el('span', { class: 'seg' }), el('span', { class: 'seg' })],
      mv && el('span', { class: 'mh-dot', text: '動' })));
  }
  const tri = (pos) => el('div', { class: 'mh-tri' }, rows.slice(pos === 'upper' ? 0 : 3, pos === 'upper' ? 3 : 6),
    roles && roles[pos] && el('span', { class: `mh-role ${roles[pos] === '體' ? 'ti' : 'yong'}`, text: roles[pos] }));
  return el('div', { class: 'mh-gua' },
    el('b', { class: 'mh-gua-title', text: title }),
    el('div', { class: 'mh-lines' }, tri('upper'), tri('lower')),
    el('span', { class: 'mh-gua-name', text: g ? g.name : '—' }),
    el('small', { class: 'mh-gua-sub', text: g ? `上${g.upper}下${g.lower}・第 ${g.num} 卦` : '' }));
}

/** 梅花易數盤面：起卦算式（可逐步驗算）→ 本卦／互卦／變卦 → 體用生剋 → 每一步怎麼算的。bare：報告用，不帶標題列 */
function renderMeihua(chart, { bare = false } = {}) {
  const p = chart.payload || {};
  const fact = (id) => (chart.facts || []).find((f) => f.id === id) || {};
  const val = (id) => fact(id).value || '—';
  const roles = p.yong_pos === '上卦' ? { upper: '用', lower: '體' } : { upper: '體', lower: '用' };
  const step = (label, ids, ...parts) => el('li', {}, el('b', { text: label }, schoolMark(chart, ids)), '：', ...parts);
  const steps = el('ol', { class: 'mh-steps' },
    step('起卦時間', 'meihua.lunar', val('meihua.lunar'), el('small', { class: 'mh-note', text: fact('meihua.lunar').note || '' })),
    step('上卦', ['meihua.sum.upper', 'meihua.upper'], fact('meihua.sum.upper').note || '', '；', fact('meihua.upper').note || '', ' → ', el('b', { class: 'mh-val', text: val('meihua.upper') })),
    step('下卦', ['meihua.sum.lower', 'meihua.lower'], fact('meihua.sum.lower').note || '', '；', fact('meihua.lower').note || '', ' → ', el('b', { class: 'mh-val', text: val('meihua.lower') })),
    step('動爻', 'meihua.moving', fact('meihua.moving').note || '', ' → ', el('b', { class: 'mh-val', text: val('meihua.moving') })));
  const guas = el('div', { class: 'mh-guas' },
    mhHexagram(p.ben, { moving: p.moving, roles, title: '本卦' }),
    mhHexagram(p.hu, { title: '互卦・過程' }),
    mhHexagram(p.bian, { title: '變卦・結局' }));
  const kv = (id) => el('div', {}, el('b', { text: fact(id).label || id }, schoolMark(chart, id)),
    el('span', { text: val(id) }), fact(id).note && el('small', { class: 'mh-note', text: fact(id).note }));
  const seen = new Set();
  const how = el('details', { class: 'mh-how', open: bare },
    el('summary', { text: '每一步怎麼算的' }),
    el('ul', {}, (chart.facts || []).filter((f) => f.how && !seen.has(f.how) && seen.add(f.how)).map((f) => el('li', {}, el('b', { text: f.label }), '：', f.how))));
  return el('div', { class: 'card meihua' },
    !bare && el('h3', {}, '梅花易數', schoolTitle(chart.school)),
    !bare && el('p', { class: 'subject', text: chart.subject }),
    warningsBlock(chart.warnings),
    steps,
    guas,
    el('div', { class: 'kv mh-kv' }, ['meihua.ti', 'meihua.yong', 'meihua.tiyong', 'meihua.tiyong.hu', 'meihua.tiyong.bian', 'meihua.liunian'].map(kv)),
    how);
}
