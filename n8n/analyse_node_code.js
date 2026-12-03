// ============================================================================
// Groww Weekly Pulse - analysis core (JavaScript port of the Python pipeline in pulse/review_intel.py + pulse/generate.py)
// Rule-based and deterministic: same CSV in -> same pulse out. No API key, no imports (works on n8n Cloud).
// ============================================================================
const LEX = {
 "LEXICON": {
  "charges": [
   "bro[ck]+(?:e|a)?r?(?:a|e)?ge?\\b|brokr?age|brocrej|brockege|brokarage|brockarage|brokerage",
   "\\bbroker charges?\\b",
   "\\bcharg(?:e|es|ed|ing)\\b",
   "\\bfees?\\b",
   "\\bstt\\b",
   "\\bgst\\b",
   "stamp duty",
   "\\bdp\\b",
   "\\bamc\\b",
   "hidden",
   "deduct\\w*",
   "\\btax(?:es)?\\b",
   "expensive|costly|jayada|jada lete",
   "\\bpenalt(?:y|ies)\\b"
  ],
  "performance": [
   "\\blag(?:s|ging|ged|gy)?\\b|\\blegg?ed\\b|\\bslow\\w*|\\bhang\\w*|\\bhung\\b|\\bcrash\\w*|glitch\\w*|\\bbugs?\\b|buggy|atak\\w*",
   "not (?:loading|working|opening|updating|responding)|\\bloding\\b|\\bstuck\\b|freez\\w*|\\bserver\\b|network issue|technical (?:fault|issue|problem)|\\berror\\b",
   "\\bdelay\\w*",
   "stop ?loss|\\bsl\\b|not (?:been )?execut\\w*|\\btrigger\\w*|order (?:not|stuck)",
   "wrong (?:balance|price|data)|incorrect|false data|not (?:live|real[- ]?time)",
   "unable to login|cannot login|can'?t login|login (?:issue|problem)|manipulat\\w*|rigged"
  ],
  "support_money": [
   "customer (?:support|care|service)|\\bsupport\\b|\\bticket\\b|complain\\w*|no (?:response|reply)|respond\\w*|\\brude\\b|unresponsive|call ?back|ai agent|chat support",
   "withdraw\\w*|\\bdeposit\\w*|credited|\\brefund\\w*|\\btransfer\\w*|\\bupi\\b|\\bbank\\b|\\busd\\b|dollar|\\bpayment\\w*|add(?:ing)? money|money (?:not|is|was)|frozen|\\bkyc\\b|account (?:opening|freeze|blocked)",
   "\\bscam\\w*|\\bfraud\\w*|\\bchor\\b|\\bloot\\w*"
  ],
  "features": [
   "(?:please|kindly|pls|plz) (?:add|provide|bring|include|implement|give|make|keep)|should (?:have|add|provide|show)|would be (?:great|nice|helpful)|i (?:want|need|would like)",
   "new feature|feature (?:request|is missing|not)|missing feature|no feature|\\bmissing\\b|not available|\\bno option\\b|option (?:to|is not|isn'?t|not|missing)|add(?:ing)? (?:an? |the )?(?:option|feature)|suggest\\w*|\\brequest\\b|\\bwish\\b|\\bswp\\b|indicator|landscape|home button|\\bbookmark"
  ],
  "features_ui": [
   "\\bui\\b|\\bux\\b|interface|dashboard|portfolio|notification|\\bsection\\b|confusing|cluttered"
  ],
  "ease": [
   "\\beasy\\b|\\bsimple\\b|user[- ]?friendly|beginner\\w*|biggner|\\bbest\\b|\\bgood\\b|\\bgreat\\b|excellent|\\blove\\w*|\\bsmooth\\w*|\\bnice\\b",
   "awesome|amazing|superb|fantastic|wonderful|helpful|\\bclean\\b|intuitive|\\btrust\\w*|\\bsafe\\b|secure|recommend\\w*|perfect|accha|achha|badhiya|\\bmast\\b"
  ]
 },
 "FEE_WORDS": "bro[ck]+(?:e|a)?r?(?:a|e)?ge?\\b|brokr?age|brocrej|brockege|brokarage|brockarage|brokerage|\\bcharg(?:e|es|ed|ing)\\b|\\bfees?\\b|\\bstt\\b|\\bgst\\b|stamp duty|\\bdp\\b|deduct\\w*|hidden|\\btax(?:es)?\\b|\\bamc\\b|\\binterest\\b|\\bmtf\\b|penalt\\w*|square[- ]?off",
 "OPACITY": "hidden|not (?:clearly )?(?:display|shown|show|mention|explain|visible|disclos)\\w*|never (?:display|show)|without (?:prior )?(?:notice|consent|informing|telling)|unclear|confus\\w*|transparen\\w*|surpris\\w*|(?:don'?t|do not|dont) understand|no idea|unnecessary|irrelevant|small amounts|without (?:any )?reason|not (?:properly )?(?:showing|explained)|deluding|how much",
 "FEE_TYPES": {
  "mtf": "\\bmtf\\b|delayed payment|square[- ]?off|\\binterest\\b",
  "account": "\\bamc\\b|account opening|maintenance|subscription|\\bapi\\b",
  "brokerage_statutory": "bro[ck]+(?:e|a)?r?(?:a|e)?ge?\\b|brokr?age|brocrej|brockege|brokarage|brockarage|brokerage|\\bcharg(?:e|es|ed|ing)\\b|\\bfees?\\b|\\bstt\\b|\\bgst\\b|stamp duty|\\bdp\\b|deduct\\w*|hidden|\\btax(?:es)?\\b|statutory|penalt\\w*"
 },
 "PRICE": "(?:brok\\w*|charges?|fees?).{0,40}(?:high|more|costly|expensive|jayada|jada|too much|reduce|kam)|(?:high|costly|expensive|jayada|too much).{0,40}(?:brok\\w*|charges?|fees?)",
 "THEMES": {
  "ease": "Ease of use & beginner-friendly (praise)",
  "charges": "Charges, brokerage & fee transparency",
  "performance": "App performance & order execution",
  "support_money": "Customer support & money movement",
  "features": "Feature requests & UX gaps"
 },
 "PRIORITY": [
  "charges",
  "performance",
  "support_money",
  "features"
 ],
 "FEE_TYPE_LABEL": {
  "brokerage_statutory": "Brokerage & statutory charges (STT, GST, stamp duty, DP charges) on trades",
  "mtf": "MTF interest / delayed payment / auto square-off charges",
  "account": "Account / AMC / API / subscription charges"
 }
};
const FACTS = {
 "FACTS_VERIFIED_ON": "2026-12-01",
 "FEE_FACTS": {
  "brokerage_statutory": {
   "title": "Brokerage and statutory charges on Groww stock orders",
   "bullets": [
    "Brokerage is Groww's fee per executed equity order on the standard plan: the lower of ₹20 or 0.1% of the order value, with a minimum of ₹5.",
    "Statutory charges are added on top and are set by the exchanges, SEBI and the government, not by Groww: STT, stamp duty, exchange transaction charges, SEBI turnover charge and the Investor Protection Fund Trust charge.",
    "GST at 18% applies to brokerage, DP charges, exchange transaction charges, SEBI turnover charges and the Investor Protection Fund Trust charge.",
    "STT is 0.1% on delivery orders (buy and sell) and 0.025% on the sell side of intraday orders.",
    "DP charges apply only to delivery sells, per sell transaction: depository ₹3.5 (₹3.25 for women account holders) plus Groww ₹16.5 (₹0 if the debit value is under ₹100), plus GST. Intraday DP charges are ₹0.",
    "Charges for an order appear under All Transactions only after market hours, once the bill is posted; the Stock Margin page shows consolidated charges for orders placed during the session, and the contract note is emailed at the end of the day."
   ],
   "sources": [
    "https://groww.in/pricing",
    "https://groww.in/help/stocks/sx-pricing/where-can-i-see-the-fees-i-ve-been-charged--43"
   ]
  }
 },
 "ACTIONS": {
  "fee": "Show an itemised charge estimate (brokerage, STT, GST, stamp duty, DP) on the order-review screen before confirm, and link the charges explainer from order details.",
  "support_money": "Add live status and ETA tracking for deposits, withdrawals and US-stock transfers, with automatic ticket updates.",
  "performance": "Add an in-app status banner and alerting for chart and order lag at market open and close; audit stop-loss trigger vs execution logs.",
  "features": "Group the most requested gaps (SWP tracking, chart saving, indicators) into a quarterly roadmap and publish it.",
  "ease": "Protect the beginner onboarding flow that users praise; run it as a regression check before releases."
 }
};

const THEMES = LEX.THEMES;
const THEME_KEYS = Object.keys(THEMES);               // ease, charges, performance, support_money, features
const PRIORITY = LEX.PRIORITY;
const MIN_WORDS = 6;
const PULSE_WORD_LIMIT = 250;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const RX = {};                                        // compiled once
for (const [k, list] of Object.entries(LEX.LEXICON)) RX[k] = list.map((p) => new RegExp(p, 'i'));
const FEE_WORDS = new RegExp(LEX.FEE_WORDS, 'i');
const OPACITY = new RegExp(LEX.OPACITY, 'i');
const PRICE = new RegExp(LEX.PRICE, 'i');
const FEE_TYPES = Object.entries(LEX.FEE_TYPES).map(([k, p]) => [k, new RegExp(p, 'i')]);

// ---------- small helpers (written to match Python behaviour exactly) ----------
const words = (t) => { const s = String(t).trim(); return s ? s.split(/\s+/) : []; };
const wc = (t) => words(t).length;
const normSpace = (t) => words(t).join(' ');
const commas = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');

// Python round(): halves go to the even number (JS Math.round / toFixed round halves up).
function pyRound(x, nd = 0) {
  const full = x.toFixed(30);
  const [ip, fp] = full.split('.');
  const tail = fp.slice(nd);
  if (/^50*$/.test(tail)) {                           // exact tie
    const m = Math.pow(10, nd);
    const down = Math.floor(x * m);
    return (down % 2 === 0 ? down : down + 1) / m;
  }
  return Number(x.toFixed(nd));
}

const dayNum = (y, m, d) => Date.UTC(y, m - 1, d) / 86400000;
function parseDay(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s).trim());
  if (!m) return null;
  const n = dayNum(+m[1], +m[2], +m[3]);
  const back = new Date(n * 86400000);
  if (back.getUTCFullYear() !== +m[1] || back.getUTCMonth() + 1 !== +m[2] || back.getUTCDate() !== +m[3]) return null;
  return n;
}
const iso = (n) => new Date(n * 86400000).toISOString().slice(0, 10);
const fmtD = (n) => { const d = new Date(n * 86400000); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`; };
const fmtDY = (n) => `${fmtD(n)} ${new Date(n * 86400000).getUTCFullYear()}`;

// ---------- CSV reader (quotes, commas and line breaks inside quotes, BOM) ----------
function parseCsv(text) {
  text = String(text).replace(/^\uFEFF/, '');
  const rows = []; let row = []; let field = ''; let q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; } else field += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(field); field = '';
      if (!(row.length === 1 && row[0] === '')) rows.push(row);
      row = [];
    } else field += c;
  }
  if (field !== '' || row.length) { row.push(field); if (!(row.length === 1 && row[0] === '')) rows.push(row); }
  return rows;
}

function loadReviews(csvText, opts) {
  const table = parseCsv(csvText);
  if (table.length < 2) throw new Error('CSV needs columns: date, rating, review_text (optional: helpful_votes)');
  const head = table[0].map((h) => h.trim());
  const col = (n) => head.indexOf(n);
  if (col('date') < 0 || col('rating') < 0 || col('review_text') < 0) throw new Error('CSV needs columns: date, rating, review_text (optional: helpful_votes)');
  const body = table.slice(1);
  const revs = [];
  for (const r of body) {
    const d = parseDay(r[col('date')] || '');
    const rating = Math.trunc(parseFloat(r[col('rating')]));
    if (d === null || Number.isNaN(rating)) continue;
    const text = normSpace(r[col('review_text')] || '');
    if (wc(text) < MIN_WORDS) continue;
    let helpful = col('helpful_votes') >= 0 ? Math.trunc(parseFloat(r[col('helpful_votes')] || '0')) : 0;
    if (Number.isNaN(helpful)) helpful = 0;
    revs.push({ date: d, rating, helpful, text, theme: 'unclustered', scores: {} });
  }
  if (!revs.length) throw new Error('No usable reviews found in the CSV');
  const minD = (a) => a.reduce((m, r) => Math.min(m, r.date), Infinity);
  const maxD = (a) => a.reduce((m, r) => Math.max(m, r.date), -Infinity);
  if (opts.startDay !== null || opts.endDay !== null) {
    const lo = opts.startDay !== null ? opts.startDay : minD(revs);
    const hi = opts.endDay !== null ? opts.endDay : maxD(revs);
    if (lo > hi) throw new Error('The start date must be on or before the end date');
    const kept = revs.filter((r) => r.date >= lo && r.date <= hi);
    if (!kept.length) throw new Error(`No reviews between ${iso(lo)} and ${iso(hi)}`);
    return { kept, nRows: body.length, start: minD(kept), end: maxD(kept) };
  }
  const end = maxD(revs);
  const startRule = end - opts.weeks * 7 + 1;
  const kept = revs.filter((r) => r.date >= startRule);
  return { kept, nRows: body.length, start: minD(kept), end };
}

// ---------- themes ----------
function score(text, rating) {
  const s = {};
  for (const k of Object.keys(RX)) if (k !== 'features_ui') s[k] = RX[k].filter((rx) => rx.test(text)).length;
  if (rating <= 3) s.features += RX.features_ui.filter((rx) => rx.test(text)).length;
  return s;
}
function assignTheme(r) {
  const s = score(r.text, r.rating);
  r.scores = s;
  const best = Math.max(...PRIORITY.map((k) => s[k]));
  if (best >= 1) {
    if (r.rating >= 4 && s.ease >= 2 && best < 2) return 'ease';
    return PRIORITY.find((k) => s[k] === best);
  }
  if (s.ease >= 1 && r.rating >= 3) return 'ease';
  return 'unclustered';
}

// ---------- quotes (verbatim sentences only) ----------
const SENT = /(?<=[.!?])\s+/;
const isUpper = (c) => !!c && c !== c.toLowerCase() && c === c.toUpperCase();
function bestSentence(text, theme, maxWords = 28) {
  if (wc(text) <= maxWords) return text;
  let best = null; let bestS = -1;
  for (const sent of text.split(SENT)) {
    const w = wc(sent);
    if (w < 6 || w > maxWords) continue;
    const sc = (RX[theme] || []).filter((rx) => rx.test(sent)).length + (isUpper(sent[0]) ? 0.1 : 0);
    if (sc > bestS) { best = sent.trim(); bestS = sc; }
  }
  return best;
}
function isLatin(text) {
  const letters = [...text].filter((c) => /\p{L}/u.test(c));
  return letters.length > 0 && letters.filter((c) => c.charCodeAt(0) < 128).length / letters.length > 0.9;
}
function pickQuote(revs, theme, used) {
  const pool = revs.filter((r) => r.theme === theme && r.rating <= 3 && !used.has(r.text) && isLatin(r.text));
  pool.sort((a, b) => (b.helpful - a.helpful) || ((b.scores[theme] || 0) - (a.scores[theme] || 0)) || (a.text.length - b.text.length));
  for (const r of pool) {
    const q = bestSentence(r.text, theme);
    if (q && wc(q) >= 6 && r.text.includes(q)) return { text: q, rating: r.rating, date: iso(r.date), helpful: r.helpful, theme, full_review: r.text };
  }
  return null;
}

// ---------- fee confusion ----------
function analyseFee(revs) {
  const feeRevs = revs.filter((r) => FEE_WORDS.test(r.text));
  const byType = new Map(); const confusionRevs = new Map();
  for (const r of feeRevs) {
    const hit = FEE_TYPES.find(([, rx]) => rx.test(r.text));
    const t = hit ? hit[0] : 'brokerage_statutory';
    if (!byType.has(t)) { byType.set(t, { mentions: 0, confusion: 0, price_complaints: 0, low_rated: 0 }); confusionRevs.set(t, []); }
    const b = byType.get(t);
    b.mentions++;
    if (r.rating <= 2) b.low_rated++;
    if (OPACITY.test(r.text)) { b.confusion++; confusionRevs.get(t).push(r); }
    else if (PRICE.test(r.text)) b.price_complaints++;
  }
  if (!byType.size) return { fee: null, feeQuotes: [] };
  let top = null;
  for (const [t, b] of byType) {
    if (top === null) { top = t; continue; }
    const c = byType.get(top);
    if (b.confusion > c.confusion || (b.confusion === c.confusion && b.mentions > c.mentions)) top = t;
  }
  const pool = confusionRevs.get(top).filter((r) => r.rating <= 3 && isLatin(r.text));
  pool.sort((a, b) => (b.helpful - a.helpful) || (a.text.length - b.text.length));
  const feeQuotes = [];
  for (const r of pool) {
    const q = bestSentence(r.text, 'charges');
    if (q && wc(q) >= 6 && r.text.includes(q) && OPACITY.test(q)) feeQuotes.push({ text: q, rating: r.rating, date: iso(r.date), helpful: r.helpful, theme: 'charges', full_review: r.text });
    if (feeQuotes.length === 2) break;
  }
  const st = byType.get(top);
  const fee = {
    type: top,
    label: LEX.FEE_TYPE_LABEL[top],
    issue: 'Users say charges are not itemised at order time and only become visible after the trade (contract note / transactions page), so deductions feel unexpected.',
    fee_mentions: feeRevs.length,
    confusion_reviews: st.confusion,
    price_complaints: st.price_complaints,
    mentions_for_type: st.mentions,
    pct_of_window: pyRound((100 * feeRevs.length) / revs.length, 1),
  };
  return { fee, feeQuotes };
}

// ---------- analysis ----------
function analyse(csvText, opts) {
  const { kept: revs, nRows, start, end } = loadReviews(csvText, opts);
  for (const r of revs) r.theme = assignTheme(r);
  const stats = {};
  for (const k of THEME_KEYS) {
    const rs = revs.filter((r) => r.theme === k);
    stats[k] = { key: k, name: THEMES[k], count: rs.length, avg_rating: rs.length ? pyRound(rs.reduce((a, r) => a + r.rating, 0) / rs.length, 2) : 0, pain: rs.filter((r) => r.rating <= 3).length };
  }
  const clustered = THEME_KEYS.reduce((a, k) => a + stats[k].count, 0);
  for (const k of THEME_KEYS) stats[k].share = clustered ? pyRound((100 * stats[k].count) / clustered, 1) : 0;
  const themes = THEME_KEYS.map((k) => stats[k]).sort((a, b) => (b.pain - a.pain) || (b.count - a.count)).slice(0, 5);
  const top3 = themes.slice(0, 3);

  const lwStart = end - 6;
  const last = {}; const prior = {};
  for (const r of revs) { const bucket = r.date >= lwStart ? last : prior; bucket[r.theme] = (bucket[r.theme] || 0) + 1; }
  const priorWeeks = Math.max(1, (lwStart - start) / 7);
  const priorAvg = {}; const lastWeek = {};
  for (const k of THEME_KEYS) { priorAvg[k] = pyRound((prior[k] || 0) / priorWeeks, 1); lastWeek[k] = last[k] || 0; }

  let quotes = []; const used = new Set();
  for (const t of top3) { const q = pickQuote(revs, t.key, used); if (q) { quotes.push(q); used.add(q.full_review); } }
  const { fee, feeQuotes } = analyseFee(revs);
  if (fee && feeQuotes.length && !quotes.some((q) => q.theme === 'charges')) quotes = quotes.concat([feeQuotes[0]]).slice(0, 3);

  const ratingCounts = {};
  for (const n of [1, 2, 3, 4, 5]) ratingCounts[n] = revs.filter((r) => r.rating === n).length;
  return {
    window_start: start, window_end: end, n_window: revs.length, n_total_rows: nRows,
    avg_rating: pyRound(revs.reduce((a, r) => a + r.rating, 0) / revs.length, 2),
    themes, top_themes: top3, quotes: quotes.slice(0, 3), fee, fee_quotes: feeQuotes,
    unclustered: revs.length - clustered, last_week: lastWeek, prior_weekly_avg: priorAvg, last_week_range: [lwStart, end],
    rating_counts: ratingCounts,
  };
}

// ---------- pulse (<= 250 words) ----------
function trend(lastN, priorAvg) {
  if (priorAvg <= 0) return 'new';
  const pct = pyRound((100 * (lastN - priorAvg)) / priorAvg, 0);
  if (Math.abs(pct) < 15) return 'flat';
  return `${pct > 0 ? 'up' : 'down'} ${Math.abs(pct)}%`;
}
function observation(ins) {
  const lead = ins.top_themes[0];
  const lw = ins.last_week[lead.key];
  const tr = trend(lw, ins.prior_weekly_avg[lead.key]);
  const parts = [`${lead.name} leads the pain (${lw} reviews last week, ${tr} vs the prior weekly average).`];
  if (ins.fee) {
    const f = ins.fee;
    parts.push(`On fees, ${f.confusion_reviews} of ${f.fee_mentions} fee-related reviews call charges hidden or unclear: users report brokerage and statutory charges are not itemised before an order and surface only afterwards.`);
  }
  return parts.join(' ');
}
function actions(ins) {
  const keys = ins.top_themes.map((t) => t.key).filter((k) => k !== 'charges').slice(0, 2);
  return [FACTS.ACTIONS.fee].concat(keys.map((k) => FACTS.ACTIONS[k])).slice(0, 3);
}
function buildPulse(ins, maxQuoteWords, compact) {
  const [a, b] = ins.last_week_range;
  const lines = [`# Weekly Product Pulse: ${fmtD(a)}–${fmtDY(b)}`];
  if (!compact) lines.push(`Groww Play Store, ${commas(ins.n_window)} reviews (${fmtD(ins.window_start)}–${fmtDY(ins.window_end)}), avg ${ins.avg_rating.toFixed(2)}.`);
  lines.push('## Top themes');
  ins.top_themes.forEach((t, i) => {
    const tr = trend(ins.last_week[t.key], ins.prior_weekly_avg[t.key]);
    lines.push(`${i + 1}. **${t.name}**: ${t.count} reviews, avg ${t.avg_rating.toFixed(2)}, ${tr}.`);
  });
  lines.push('## User quotes');
  for (const q of ins.quotes) {
    let text = q.text;
    if (wc(text) > maxQuoteWords) { const alt = bestSentence(q.full_review, q.theme, maxQuoteWords); text = alt || text; }
    lines.push(`> "${text}" (rated ${q.rating}, ${fmtD(parseDay(q.date))})`);
  }
  lines.push('## Key observation');
  lines.push(observation(ins));
  lines.push('## Action ideas');
  actions(ins).forEach((t, i) => lines.push(`${i + 1}. ${t}`));
  return lines.join('\n');
}
function makePulse(ins) {
  let md = '';
  for (const [mq, compact] of [[28, false], [28, true], [22, true], [16, true]]) {
    md = buildPulse(ins, mq, compact);
    if (wc(md) <= PULSE_WORD_LIMIT) break;
  }
  return md;
}

// ---------- explainer, entry, email ----------
function makeExplainer(feeType, checkedOn) {
  const f = FACTS.FEE_FACTS[feeType];
  if (!f) throw new Error(`No verified facts for fee type '${feeType}'. Verify it against official sources before generating.`);
  const text = `### ${f.title}\n` + f.bullets.map((b) => `- ${b}`).join('\n') + '\n\nSources:\n' + f.sources.map((u) => `- ${u}`).join('\n') + `\n\nLast checked: ${checkedOn}`;
  return { title: f.title, bullets: f.bullets, sources: f.sources, last_checked: checkedOn, text };
}
const emailSubject = (runDay) => `Weekly Product Pulse + Customer Clarification — ${fmtDY(runDay)}`;
function emailBody(pulseMd, ex) {
  return "Hi team,\n\nPlease find this week's product pulse and a reusable support snippet below. (Draft only, not sent.)\n\n"
    + '=== WEEKLY PRODUCT PULSE ===\n' + pulseMd + '\n\n'
    + '=== FEE EXPLAINER (reusable support snippet) ===\n' + ex.title + '\n' + ex.bullets.map((b) => `- ${b}`).join('\n') + '\n\n'
    + 'Sources:\n' + ex.sources.join('\n') + `\n\nLast checked: ${ex.last_checked}\n`;
}
function notesEntry(ins, pulseMd, ex, runIso) {
  const f = ins.fee;
  return {
    date: runIso,
    top_themes: ins.top_themes.map((t) => `${t.name} (${t.count} reviews, avg ${t.avg_rating.toFixed(2)})`),
    weekly_pulse: pulseMd,
    identified_fee_issue: `${f.label}: ${f.issue} (${f.confusion_reviews} of ${f.fee_mentions} fee-related reviews call charges hidden or unclear)`,
    explanation_bullets: ex.bullets,
    source_links: ex.sources,
  };
}
// plain text block that is appended to the Google Doc
function notesText(e) {
  return [
    `Weekly Product Pulse entry: ${e.date}`,
    '',
    'Top themes',
    ...e.top_themes.map((t) => `- ${t}`),
    '',
    'Weekly pulse',
    e.weekly_pulse,
    '',
    'Identified fee issue',
    e.identified_fee_issue,
    '',
    'Explanation',
    ...e.explanation_bullets.map((b) => `- ${b}`),
    '',
    'Source links',
    ...e.source_links.map((u) => `- ${u}`),
    '',
    '',
  ].join('\n');
}

function run(csvText, opts, todayIso) {
  const runDay = parseDay(todayIso);
  const ins = analyse(csvText, opts);
  if (!ins.fee) throw new Error('No fee-related reviews found in the window');
  const pulse_md = makePulse(ins);
  const explainer = makeExplainer(ins.fee.type, FACTS.FACTS_VERIFIED_ON);
  const entry = notesEntry(ins, pulse_md, explainer, todayIso);
  const email = { subject: emailSubject(runDay), body: emailBody(pulse_md, explainer) };
  return { insights: ins, pulse_md, pulse_words: wc(pulse_md), explainer, entry, email, notes_text: notesText(entry) };
}

// ============================================================================
// n8n wrapper: the Streamlit app POSTs the CSV text and the chosen window to the webhook.
// Body: { csv_text, window: { mode: 'all' | 'weeks' | 'custom', weeks, start, end } }
// ============================================================================
const body = $input.first().json.body || {};
const csvText = String(body.csv_text || '');
if (!csvText.trim()) throw new Error('No reviews were sent. The request body needs csv_text with the columns date, rating, helpful_votes and review_text.');

const win = body.window || {};
const opts = { weeks: 52, startDay: null, endDay: null };
if (win.mode === 'weeks') opts.weeks = Math.max(1, parseInt(win.weeks, 10) || 52);
else if (win.mode === 'custom') {
  if (!win.start && !win.end) throw new Error('Custom dates needs a start date, an end date, or both (YYYY-MM-DD).');
  opts.startDay = win.start ? parseDay(win.start) : null;
  opts.endDay = win.end ? parseDay(win.end) : null;
  if ((win.start && opts.startDay === null) || (win.end && opts.endDay === null)) throw new Error('Dates must look like YYYY-MM-DD.');
}
const today = new Date().toISOString().slice(0, 10);
const r = run(csvText, opts, today);
const ins = r.insights;

return [{
  json: {
    ok: true,
    reviews_analysed: ins.n_window,
    average_rating: ins.avg_rating,
    window: `${iso(ins.window_start)} to ${iso(ins.window_end)}`,
    top_themes: r.entry.top_themes,
    fee_issue: r.entry.identified_fee_issue,
    pulse_words: r.pulse_words,
    pulse_md: r.pulse_md,
    entry: r.entry,
    email: r.email,
    notes_text: r.notes_text,
    resume_url: $execution.resumeUrl,
  },
}];
