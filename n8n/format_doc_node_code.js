// ============================================================================
// Builds a readable, formatted Google Docs entry (headings, bullets, quotes) and inserts it at the TOP of the
// document, so the newest entry is always the first thing you see. Output: { requests } for documents.batchUpdate.
// ============================================================================
const src = $('Analyse reviews').first().json;
const entry = src.entry;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const now = new Date();
const added = `${now.getUTCDate()} ${MONTHS[now.getUTCMonth()]} ${now.getUTCFullYear()}, ${String(now.getUTCHours()).padStart(2, '0')}:${String(now.getUTCMinutes()).padStart(2, '0')} UTC`;

// ---- read the pulse markdown into sections ----
const lines = String(src.pulse_md).split('\n');
const sec = {}; let cur = null; let title = 'Weekly Product Pulse'; let sub = '';
for (const ln of lines) {
  if (ln.startsWith('# ')) { title = ln.slice(2).trim(); continue; }
  if (ln.startsWith('## ')) { cur = ln.slice(3).trim().toLowerCase(); sec[cur] = []; continue; }
  if (cur === null) { if (ln.trim()) sub = ln.trim(); continue; }
  if (ln.trim()) sec[cur].push(ln.trim());
}
const stripNum = (s) => s.replace(/^\d+\.\s+/, '');
const stripQ = (s) => s.replace(/^>\s?/, '');

// ---- paragraphs: { text, kind, bold:[[s,e]], link } ; positions are computed after joining ----
const P = [];
const add = (text, kind, extra = {}) => P.push({ text, kind, ...extra });
const withBold = (raw) => {                      // "**x** rest" -> text without markers + bold ranges
  const bold = []; let out = ''; const re = /\*\*(.+?)\*\*/g; let last = 0; let m;
  while ((m = re.exec(raw)) !== null) { out += raw.slice(last, m.index); bold.push([out.length, out.length + m[1].length]); out += m[1]; last = m.index + m[0].length; }
  out += raw.slice(last);
  return { text: out, bold };
};
add(title, 'title');
add(`Added ${added}  ·  Groww Play Store  ·  ${src.reviews_analysed.toLocaleString('en-US')} reviews (${src.window.replace(' to ', ' to ')})  ·  average rating ${Number(src.average_rating).toFixed(2)}`, 'sub');
add('Top themes', 'h');
for (const l of sec['top themes'] || []) { const b = withBold(stripNum(l)); add(b.text, 'num', { bold: b.bold }); }
add('What users said', 'h');
for (const l of sec['user quotes'] || []) add(stripQ(l), 'quote');
add('Key observation', 'h');
for (const l of sec['key observation'] || []) add(l, 'p');
add('Action ideas', 'h');
for (const l of sec['action ideas'] || []) add(stripNum(l), 'num');
add('Fee issue to clarify', 'h');
add(entry.identified_fee_issue, 'p');
add('Fee explainer for support', 'h');
for (const b of entry.explanation_bullets) add(b, 'bul');
add('Sources', 'h');
for (const u of entry.source_links) add(u, 'bul', { link: u });
add('', 'rule');

// ---- positions (the new text is inserted at index 1) ----
let pos = 1; const text = P.map((p) => p.text + '\n').join('');
for (const p of P) { p.s = pos; p.e = pos + p.text.length + 1; pos = p.e; }
const total = { startIndex: 1, endIndex: pos };
const rgb = (r, g, b) => ({ color: { rgbColor: { red: r / 255, green: g / 255, blue: b / 255 } } });
const INK = rgb(27, 36, 50), TEAL = rgb(15, 92, 74), GREY = rgb(107, 114, 128), LINE = rgb(191, 196, 204);
const pt = (n) => ({ magnitude: n, unit: 'PT' });

const R = [];
R.push({ insertText: { location: { index: 1 }, text } });
R.push({ deleteParagraphBullets: { range: total } });
R.push({ updateParagraphStyle: { range: total, paragraphStyle: { namedStyleType: 'NORMAL_TEXT' }, fields: 'namedStyleType,indentStart,indentFirstLine,borderLeft,borderBottom,spaceAbove,spaceBelow,lineSpacing' } });
R.push({ updateTextStyle: { range: total, textStyle: {}, fields: 'bold,italic,underline,foregroundColor,backgroundColor,fontSize,link,weightedFontFamily' } });
R.push({ updateParagraphStyle: { range: total, paragraphStyle: { lineSpacing: 115, spaceBelow: pt(3) }, fields: 'lineSpacing,spaceBelow' } });
const rng = (p) => ({ startIndex: p.s, endIndex: p.e - 1 });       // text without the paragraph break
for (const p of P) {
  if (p.kind === 'title') {
    R.push({ updateParagraphStyle: { range: { startIndex: p.s, endIndex: p.e }, paragraphStyle: { namedStyleType: 'HEADING_1', spaceBelow: pt(2) }, fields: 'namedStyleType,spaceBelow' } });
    R.push({ updateTextStyle: { range: rng(p), textStyle: { bold: true, fontSize: pt(20), foregroundColor: INK }, fields: 'bold,fontSize,foregroundColor' } });
  } else if (p.kind === 'sub') {
    R.push({ updateParagraphStyle: { range: { startIndex: p.s, endIndex: p.e }, paragraphStyle: { spaceBelow: pt(6) }, fields: 'spaceBelow' } });
    R.push({ updateTextStyle: { range: rng(p), textStyle: { fontSize: pt(9.5), foregroundColor: GREY }, fields: 'fontSize,foregroundColor' } });
  } else if (p.kind === 'h') {
    R.push({ updateParagraphStyle: { range: { startIndex: p.s, endIndex: p.e }, paragraphStyle: { namedStyleType: 'HEADING_3', spaceAbove: pt(16), spaceBelow: pt(4), keepWithNext: true }, fields: 'namedStyleType,spaceAbove,spaceBelow,keepWithNext' } });
    R.push({ updateTextStyle: { range: rng(p), textStyle: { bold: true, fontSize: pt(12), foregroundColor: TEAL }, fields: 'bold,fontSize,foregroundColor' } });
  } else if (p.kind === 'quote') {
    R.push({ updateParagraphStyle: { range: { startIndex: p.s, endIndex: p.e }, paragraphStyle: { indentStart: pt(14), borderLeft: { color: LINE, width: pt(2), padding: pt(8), dashStyle: 'SOLID' }, spaceBelow: pt(6) }, fields: 'indentStart,borderLeft,spaceBelow' } });
    R.push({ updateTextStyle: { range: rng(p), textStyle: { italic: true, foregroundColor: INK }, fields: 'italic,foregroundColor' } });
  } else if (p.kind === 'rule') {
    R.push({ updateParagraphStyle: { range: { startIndex: p.s, endIndex: p.e }, paragraphStyle: { borderBottom: { color: LINE, width: pt(1), padding: pt(14), dashStyle: 'SOLID' }, spaceBelow: pt(18) }, fields: 'borderBottom,spaceBelow' } });
  } else if (!p.link) {
    R.push({ updateTextStyle: { range: rng(p), textStyle: { foregroundColor: INK }, fields: 'foregroundColor' } });
  }
  for (const [a, b] of p.bold || []) R.push({ updateTextStyle: { range: { startIndex: p.s + a, endIndex: p.s + b }, textStyle: { bold: true }, fields: 'bold' } });
  if (p.link) R.push({ updateTextStyle: { range: rng(p), textStyle: { link: { url: p.link } }, fields: 'link' } });
}
// bullets / numbering: one request per run of neighbouring paragraphs of the same kind (numbering restarts for each run)
for (let i = 0; i < P.length;) {
  const k = P[i].kind;
  if (k !== 'bul' && k !== 'num') { i++; continue; }
  let j = i; while (j + 1 < P.length && P[j + 1].kind === k) j++;
  R.push({ createParagraphBullets: { range: { startIndex: P[i].s, endIndex: P[j].e }, bulletPreset: k === 'bul' ? 'BULLET_DISC_CIRCLE_SQUARE' : 'NUMBERED_DECIMAL_ALPHA_ROMAN' } });
  i = j + 1;
}
return [{ json: { requests: R, paragraphs: P.length, chars: text.length } }];
