"""Weekly Product Pulse - Streamlit app (no sign-in). Reviews -> insights -> pulse + fee explainer -> APPROVAL -> MCP actions.

Run:  python3 -m streamlit run pulse_app.py
"""
import html
import io
import json
import os
import re
from datetime import date, datetime, timezone

import streamlit as st

from pulse import n8n_client
from pulse.generate import get_llm, run_pipeline, validate
from pulse.review_intel import THEMES, load_reviews

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "data", "groww_reviews_8wk.csv")
OUT = os.path.join(HERE, "outputs")
N8N_URL = os.environ.get("N8N_WEBHOOK_URL", n8n_client.DEFAULT_URL)  # production address of the n8n workflow
DOC_ID = "1u-LuilSkxTqgKYLSDW8-QkzlSbsPLBmbwoISvYYOs_g"
AUDIT = os.path.join(OUT, "approvals.jsonl")

st.set_page_config(page_title="Groww Weekly Pulse", page_icon="◆", layout="centered", initial_sidebar_state="expanded")
st.markdown(
    """
<style>
:root { --ink:#1B2432; --mute:#6B7280; --line:#E3E1DC; --card:#FFFFFF; --bg:#FAF9F6; --acc:#0F5C4A; --accs:#EDF3F0; --brick:#8A3B2E; --grey:#BFC4CC; --serif:Georgia,"Times New Roman",serif; }
.stApp { background:var(--bg); }
.block-container { max-width:900px; padding-top:1.6rem; padding-bottom:4rem; }
h1.t { font-family:var(--serif); font-weight:400; font-size:34px; letter-spacing:-.01em; line-height:1.15; margin:10px 0 6px; color:var(--ink); }
h1.t span { font-style:italic; color:var(--acc); }
.sub { color:var(--mute); font-size:16px; line-height:1.45; margin-bottom:4px; max-width:640px; }
.pill { display:inline-block; font-size:12px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--mute); }
.pill::before { content:""; display:inline-block; width:7px; height:7px; border-radius:50%; background:var(--acc); margin-right:9px; vertical-align:1px; }
.step { margin:36px 0 12px; padding-top:14px; border-top:1px solid var(--ink); }
.step .eb { font-size:12px; font-weight:700; letter-spacing:.16em; text-transform:uppercase; color:var(--acc); }
.step .st { font-family:var(--serif); font-size:25px; font-weight:400; color:var(--ink); line-height:1.2; margin-top:3px; }
.step .sh { font-size:15px; color:var(--mute); margin-top:3px; }
.sub2 { font-family:var(--serif); font-size:19px; color:var(--ink); margin:24px 0 2px; }
.sub2s { font-size:14px; color:var(--mute); margin-bottom:10px; line-height:1.4; }
.kpis { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); border:1px solid var(--line); border-radius:6px; background:var(--card); margin-top:10px; }
.kpi { padding:16px 20px; border-left:1px solid var(--line); }
.kpi:first-child { border-left:none; }
.kpi .k { font-size:12px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--mute); }
.kpi .v { font-family:var(--serif); font-size:34px; color:var(--ink); line-height:1.1; margin:6px 0 3px; }
.kpi .v small { font-family:inherit; font-size:15px; color:var(--mute); }
.kpi .d { font-size:14px; color:var(--mute); line-height:1.35; }
.up { color:var(--acc); font-weight:700; } .down { color:var(--brick); font-weight:700; }
.tbl { margin-top:4px; }
.tbl .hd, .tbl .tr { display:grid; grid-template-columns:44px minmax(0,1fr) 120px 96px 84px; align-items:center; column-gap:6px; }
.tbl .hd { padding:0 0 6px; border-bottom:1px solid var(--ink); font-size:12px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--mute); }
.tbl .tr { padding:12px 0; border-bottom:1px solid var(--line); }
.tbl .r { text-align:right; }
.tbl .rk { font-family:var(--serif); font-size:15px; color:var(--mute); text-align:center; }
.tbl .rk.top { width:28px; height:28px; border-radius:50%; background:var(--ink); color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; font-family:var(--serif); }
.tbl .tn { font-family:var(--serif); font-size:18px; color:var(--ink); line-height:1.3; padding-right:12px; }
.tbl .num { font-size:16px; color:var(--ink); }
.tbl .mu { font-size:13px; color:var(--mute); margin-left:4px; }
.note { font-size:14px; color:var(--mute); margin:8px 0 0; }
.qc { border-left:2px solid var(--acc); padding:2px 0 2px 18px; margin:16px 0; }
.qc .chip { font-size:12px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--acc); }
.qc .qt { font-family:var(--serif); font-style:italic; font-size:18px; line-height:1.45; color:var(--ink); margin:5px 0; }
.qc .qm { font-size:14px; color:var(--mute); }
.fee { background:#F3F1EC; border-left:3px solid var(--ink); border-radius:0 6px 6px 0; padding:18px 24px; color:var(--ink); }
.fee .chip { font-size:12px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--brick); }
.fee .fl { font-family:var(--serif); font-size:21px; line-height:1.25; margin:5px 0 6px; }
.fee .fi { font-size:16px; line-height:1.5; margin-bottom:14px; color:#3B4350; }
.fee .tiles { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); border-top:1px solid #D9D6CF; padding-top:12px; }
.fee .tile { padding:0 18px; border-left:1px solid #D9D6CF; } .fee .tile:first-child { padding-left:0; border-left:none; }
.fee .tile .n { font-family:var(--serif); font-size:30px; line-height:1.1; color:var(--ink); }
.fee .tile .t { font-size:14px; color:#3B4350; line-height:1.4; margin-top:4px; }
.pulse { background:var(--card); border:1px solid var(--line); border-radius:6px; padding:26px 32px 14px; }
.pulse .pt { font-family:var(--serif); font-size:23px; line-height:1.25; color:var(--ink); }
.pulse .ps { font-size:15px; color:var(--mute); margin-top:6px; line-height:1.5; }
.pulse .sec { margin-top:26px; }
.pulse .sec:first-of-type { margin-top:22px; }
.pulse .eb2 { font-size:12px; font-weight:700; letter-spacing:.14em; text-transform:uppercase; color:var(--acc); margin-bottom:10px; }
.pulse .li { display:flex; gap:14px; padding:7px 0; font-size:16px; line-height:1.55; color:#3B4350; }
.pulse .li .n { flex:none; width:20px; font-family:var(--serif); font-size:18px; color:var(--mute); }
.pulse .li b { color:var(--ink); font-weight:600; }
.pulse .qq { border-left:2px solid var(--grey); padding:2px 0 2px 16px; margin:12px 0; }
.pulse .qq .qx { font-family:var(--serif); font-style:italic; font-size:17px; line-height:1.5; color:var(--ink); }
.pulse .qq .qy { font-size:13px; color:var(--mute); margin-top:3px; }
.pulse ul { margin:10px 0 14px; padding-left:22px; }
.pulse ul li { font-size:16px; line-height:1.6; color:#3B4350; padding:3px 0 3px 4px; }
.pulse a { color:var(--acc); text-decoration:underline; text-underline-offset:2px; word-break:break-all; }
.pulse .pt + ul { margin-top:16px; }
.pulse p { font-size:16px; line-height:1.6; color:#3B4350; margin:0 0 10px; }
.pulse p b { color:var(--ink); font-weight:600; }
.pv { background:var(--card); border:1px solid var(--line); border-radius:6px; padding:22px 28px; margin-top:16px; }
.pv .an { font-size:12px; font-weight:700; letter-spacing:.14em; text-transform:uppercase; color:var(--acc); }
.pv .at { font-family:var(--serif); font-size:21px; color:var(--ink); margin:6px 0 2px; line-height:1.25; }
.pv .as { font-size:15px; color:var(--mute); margin-bottom:14px; }
.pv .fr { display:grid; grid-template-columns:130px minmax(0,1fr); gap:14px; padding:11px 0; border-top:1px solid var(--line); font-size:16px; line-height:1.55; color:#3B4350; }
.pv .fr .fk { font-size:12px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--mute); padding-top:3px; }
.pv .fr ul { margin:0; padding-left:20px; } .pv .fr li { padding:2px 0; }
.pv a { color:var(--acc); text-decoration:underline; text-underline-offset:2px; word-break:break-all; }
.pv details summary { cursor:pointer; color:var(--acc); font-weight:600; }
.pv details pre, .mail .mb { white-space:pre-wrap; font-family:inherit; font-size:15px; line-height:1.6; color:#3B4350; margin:10px 0 0; }
.mail { border:1px solid var(--line); border-radius:6px; background:#FCFBF9; margin-top:6px; overflow:hidden; }
.mail .mh { display:grid; grid-template-columns:84px minmax(0,1fr); align-items:center; gap:10px; padding:13px 24px; border-bottom:1px solid var(--line); background:var(--card); font-size:16px; color:var(--ink); }
.mail .mh .ml { font-size:12px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--mute); }
.mail .mh .subj { font-family:var(--serif); font-size:18px; line-height:1.35; }
.mail .to { display:inline-block; font-size:13px; font-weight:600; color:var(--mute); border:1px dashed #C9C6BE; border-radius:999px; padding:2px 12px; margin-right:10px; }
.mail .tn2 { font-size:14px; color:var(--mute); }
.mail .mbody { padding:22px 28px 10px; font-size:16px; line-height:1.6; color:#3B4350; }
.mail .mbody p.hi { font-family:var(--serif); font-size:19px; color:var(--ink); margin:0 0 8px; }
.mail .mbody p { margin:0 0 10px; }
.mail .mdiv { display:flex; align-items:center; gap:14px; margin:26px 0 4px; font-size:12px; font-weight:700; letter-spacing:.14em; text-transform:uppercase; color:var(--mute); }
.mail .mdiv::after { content:""; flex:1; border-top:1px solid var(--line); }
.mail .pulse { border:none; background:transparent; padding:8px 0 4px; }
.mail .pulse .pt { font-size:21px; }
.pv ul.one { list-style:disc; }
.lk { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; margin:16px 0 0; }
.lk a { display:flex; flex-direction:column; gap:3px; text-decoration:none; background:var(--card); border:1px solid var(--line); border-radius:6px; padding:14px 18px; color:var(--ink); }
.lk a:hover { border-color:var(--acc); }
.lk a b { color:var(--acc); font-size:16px; }
.lk a span { font-size:14px; color:var(--mute); }
.gap { height:26px; }
[data-testid="stExpander"] { background:transparent; border:none; margin-top:10px; }
[data-testid="stExpander"] details { background:var(--card); border:1px solid var(--line); border-radius:6px; overflow:hidden; }
[data-testid="stExpander"] summary { font-size:16px; font-weight:600; color:var(--ink); border-radius:0; }
[data-testid="stExpander"] summary:hover { background:var(--accs); color:var(--ink); }
[data-testid="stExpander"] .pv { border:none; padding:6px 6px 10px; margin-top:0; }
.done { display:flex; gap:14px; padding:14px 0; border-top:1px solid #BFD8CF; font-size:16px; color:#0B3F33; }
.done:first-of-type { border-top:none; }
.done .dk { flex:none; width:22px; height:22px; border-radius:50%; background:var(--acc); color:#fff; font-size:13px; display:flex; align-items:center; justify-content:center; margin-top:2px; }
.done small { display:block; font-size:14px; color:#4B6B60; margin-top:2px; word-break:break-all; }
.stButton > button, .stDownloadButton > button { border-radius:6px; font-weight:600; font-size:16px; padding:.55rem 1rem; }
.gate { margin:14px 0 14px; background:var(--card); border:1px solid var(--line); border-left:3px solid var(--ink); border-radius:0 6px 6px 0; padding:16px 22px; color:var(--ink); font-size:16px; }
.ok { background:var(--accs); border:1px solid var(--acc); border-radius:6px; padding:16px 22px; color:#0B3F33; font-size:16px; }
.no { background:#F6EFED; border:1px solid var(--brick); border-radius:6px; padding:16px 22px; color:#5E2A20; font-size:16px; }
[data-testid="stVerticalBlockBorderWrapper"] { background:var(--card); border-radius:6px; }
[data-testid="stVerticalBlockBorderWrapper"] h1, [data-testid="stVerticalBlockBorderWrapper"] h2, [data-testid="stVerticalBlockBorderWrapper"] h3 { font-family:var(--serif); font-weight:400; }
.brand { font-family:var(--serif); font-size:22px; line-height:1.2; color:var(--ink); margin-top:4px; }
.bsub { font-size:13px; line-height:1.45; color:var(--mute); margin-top:8px; }
.slab { font-size:11px; font-weight:700; letter-spacing:.16em; text-transform:uppercase; color:var(--mute); margin:26px 0 6px; }
.cur { margin-top:24px; padding:14px 16px; border:1px solid var(--line); border-radius:6px; background:var(--bg); font-size:13px; line-height:1.55; color:#3B4350; }
.cur .k { font-size:11px; font-weight:700; letter-spacing:.14em; text-transform:uppercase; color:var(--mute); margin-bottom:6px; }
.cur .m { color:var(--mute); }
.fine { margin-top:20px; font-size:12px; line-height:1.55; color:var(--mute); }
[data-testid="stSidebar"] { background:#FFFFFF; border-right:1px solid var(--line); }
[class*="st-key-nav_"] button { display:flex !important; justify-content:flex-start !important; text-align:left !important; background:transparent !important; border:1px solid transparent !important; box-shadow:none !important; color:#3B4350 !important; font-weight:500 !important; font-size:15px !important; padding:.5rem .7rem !important; min-height:46px; opacity:1 !important; }
[class*="st-key-nav_"] button > *, [class*="st-key-nav_"] button [data-testid="stMarkdownContainer"] { justify-content:flex-start !important; text-align:left !important; width:auto !important; margin:0 !important; }
[class*="st-key-nav_"] button:hover:not(:disabled) { background:var(--accs) !important; border-color:transparent !important; color:var(--ink) !important; }
[class*="st-key-nav_"] button:disabled { color:#9AA1AC !important; background:transparent !important; border:1px solid transparent !important; cursor:default; }
.st-key-scrolltop { position:absolute; height:0; width:0; overflow:hidden; margin:0; padding:0; }
</style>
""",
    unsafe_allow_html=True,
)

st.markdown('<h1 class="t">Groww Weekly Pulse, <span>from raw reviews.</span></h1>', unsafe_allow_html=True)
st.markdown('<div class="sub">Groww Play Store reviews become a weekly product pulse for the team and a clear fee explainer for support.</div>', unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("result", None)
ss.setdefault("n8n", None)  # None, or {"status": pending|approved|rejected, "data": preview, "result": final answer}
ss.setdefault("csv_text", None)
ss.setdefault("window", None)
ss.setdefault("step", 1)  # which step is open
ss.setdefault("chosen", None)  # what was picked in step 1, kept for the locked view
ss.setdefault("top_n", 0)  # bumped on every step change so the page scrolls back to the top
ss.setdefault("seen", [])  # steps already opened, for the tick marks in the left rail


def step(n, title, hint):
    st.markdown(f'<div class="step"><div class="eb">Step {n}</div><div class="st">{title}</div><div class="sh">{hint}</div></div>', unsafe_allow_html=True)


def pulse_html(md):
    """Turn the pulse markdown into styled HTML (same text, nicer typography). Unknown lines fall back to plain paragraphs."""
    def inline(t):
        return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(t))

    out, open_sec = [], False
    for line in md.splitlines():
        line = line.rstrip()
        if not line.strip():
            continue
        if line.startswith("# "):
            title = html.escape(line[2:])
            head, _, rest = title.partition(": ")
            out.append(f'<div class="pt">{head}{": " + rest if rest else ""}</div>')
        elif line.startswith("## "):
            out.append("</div>" if open_sec else "")
            out.append(f'<div class="sec"><div class="eb2">{html.escape(line[3:])}</div>')
            open_sec = True
        elif line.startswith(">"):
            body = line.lstrip("> ").strip()
            m = re.search(r"\s*\(([^()]*)\)\s*$", body)
            meta = f'<div class="qy">{html.escape(m.group(1))}</div>' if m else ""
            body = body[: m.start()] if m else body
            out.append(f'<div class="qq"><div class="qx">{inline(body)}</div>{meta}</div>')
        elif re.match(r"\d+\.\s", line):
            n, _, body = line.partition(". ")
            out.append(f'<div class="li"><div class="n">{n}</div><div>{inline(body)}</div></div>')
        elif line.startswith(("- ", "* ")):
            out.append(f'<div class="li"><div class="n">–</div><div>{inline(line[2:])}</div></div>')
        elif not open_sec and out:
            out.append(f'<div class="ps">{inline(line)}</div>')
        else:
            out.append(f"<p>{inline(line)}</p>")
    if open_sec:
        out.append("</div>")
    return '<div class="pulse">' + "".join(o for o in out if o) + "</div>"


def explainer_html(md):
    """Fee explainer markdown in the same card style as the pulse."""
    def inline(t):
        t = html.escape(t)
        return re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', t)

    out, items = [], []

    def flush():
        if items:
            out.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")
            items.clear()

    for line in md.splitlines():
        line = line.rstrip()
        if not line.strip():
            continue
        if line.startswith("- "):
            items.append(inline(line[2:]))
            continue
        flush()
        if line.startswith("### "):
            out.append(f'<div class="pt">{html.escape(line[4:])}</div>')
        elif line.rstrip(":") == "Sources":
            out.append('<div class="eb2" style="margin-top:22px">Sources</div>')
        elif line.startswith("Last checked"):
            out.append(f'<div class="ps">{html.escape(line)}</div>')
        else:
            out.append(f"<p>{inline(line)}</p>")
    flush()
    return '<div class="pulse">' + "".join(out) + "</div>"


def _val(v):
    """Render a notes-entry value (text, list or dict) as safe HTML."""
    if isinstance(v, (list, tuple)):
        return "<ul>" + "".join(f"<li>{_val(i)}</li>" for i in v) + "</ul>"
    if isinstance(v, dict):
        return "<br>".join(f"{html.escape(str(k))}: {html.escape(str(x))}" for k, x in v.items())
    t = html.escape(str(v))
    return re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', t)


def notes_preview(entry):
    """What will be added to the team notes. The date is in the subtitle; every row is a bullet list so the text lines up."""
    fee = entry.get("identified_fee_issue")
    blocks = [("Top themes", entry.get("top_themes")), ("Fee issue", [fee] if fee else None),
              ("Explanation", entry.get("explanation_bullets")), ("Sources", entry.get("source_links"))]
    rows = "".join(f'<div class="fr"><div class="fk">{lab}</div><div>{_val(v if isinstance(v, (list, tuple)) else [v])}</div></div>' for lab, v in blocks if v)
    try:
        when = fmt_day(entry["date"])
    except Exception:
        when = html.escape(str(entry.get("date", "")))
    return (
        '<div class="pv"><div class="an">Action 1 of 2</div>'
        '<div class="at">Add this week\'s entry to the team notes</div>'
        f'<div class="as">Entry dated {when}. It goes at the top of the notes document, together with the full weekly pulse. Earlier entries stay as they are.</div>'
        f'{rows}</div>'
    )


def email_preview(subject, body):
    """The email draft laid out like the rest of the app: header rows, then the pulse and the fee explainer in the same styles."""
    parts = re.split(r"^=== (.+?) ===\s*$", body, flags=re.M)
    intro = [p.strip() for p in parts[0].split("\n\n") if p.strip()]
    sections = [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)]
    msg = "".join(f'<p class="hi">{html.escape(p)}</p>' if i == 0 else f"<p>{html.escape(p)}</p>" for i, p in enumerate(intro))
    for name, text in sections:
        if "PULSE" in name.upper():
            msg += '<div class="mdiv">Weekly product pulse</div>' + pulse_html(text)
        else:
            if not text.startswith("### "):
                text = "### " + text
            msg += '<div class="mdiv">Fee explainer for support</div>' + explainer_html(text)
    if not sections:
        msg += f"<p>{html.escape(body)}</p>"
    return (
        '<div class="pv"><div class="an">Action 2 of 2</div>'
        '<div class="at">Create an email draft in Gmail</div>'
        '<div class="as">Saved as a draft only. It is never sent automatically.</div>'
        '<div class="mail">'
        f'<div class="mh"><span class="ml">Subject</span><span class="subj">{html.escape(subject)}</span></div>'
        '<div class="mh"><span class="ml">To</span><span><span class="to">Not set yet</span><span class="tn2">You choose the recipients when you send it.</span></span></div>'
        f'<div class="mbody">{msg}</div></div></div>'
    )


def fmt_day(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"

# ---- the five steps, one at a time -----------------------------------------------------------
SAMPLE_LABEL = "Use the Groww reviews from Oct–Nov 2026"
UPLOAD_LABEL = "Upload a review file (CSV)"
PERIODS = {"All reviews in the file": 52, "Last 8 weeks": 8, "Last 4 weeks": 4, "Last 2 weeks": 2}
CUSTOM = "Custom dates"
STEPS = [(1, "Add reviews"), (2, "What the reviews say"), (3, "Weekly product pulse"), (4, "Fee explainer"), (5, "Review and execute")]
NEXT = {1: "Continue to step 2", 2: "Next: Weekly product pulse", 3: "Next: Fee explainer", 4: "Next: Review and execute"}
llm = get_llm()


def go(n):
    """Open step n (used as a button callback, so the page already shows it on the next draw)."""
    ss.step = n
    ss.top_n += 1
    if n not in ss.seen:
        ss.seen = list(ss.seen) + [n]


def scroll_to_top(n):
    """Scroll the page back to the top after a step change. A new key each time makes the script run again."""
    js = (
        "(function(){var w=window.parent||window,d=w.document;"
        "var sel=['[data-testid=\"stMain\"]','section.main','[data-testid=\"stAppViewContainer\"]','.stMain'];"
        "function up(){sel.forEach(function(s){d.querySelectorAll(s).forEach(function(e){try{e.scrollTo(0,0)}catch(x){e.scrollTop=0}})});try{w.scrollTo(0,0)}catch(x){}}"
        f"up();setTimeout(up,60);setTimeout(up,250);setTimeout(up,600);}})();/*{n}*/"
    )
    with st.container(key=f"scrolltop_{n}"):
        try:
            st.html(f"<script>{js}</script>", unsafe_allow_javascript=True)  # newer Streamlit
        except TypeError:
            import streamlit.components.v1 as components

            components.html(f"<script>{js}</script>", height=0)  # older Streamlit


def spacer(px=26):
    st.markdown(f'<div style="height:{px}px"></div>', unsafe_allow_html=True)


def next_button(n):
    spacer(22)
    st.button(NEXT[n], key=f"next_{n}", on_click=go, args=(n + 1,))


def page_1():
    step(1, "Add reviews", "Choose the reviews to analyse and how far back to look.")
    locked = ss.result is not None  # once analysed, the choices below are frozen until the user starts over in step 5
    ch = ss.chosen or {}
    src_opts, period_opts = [SAMPLE_LABEL, UPLOAD_LABEL], list(PERIODS) + [CUSTOM]
    src = st.radio("Source", src_opts, index=src_opts.index(ch["src"]) if locked and ch.get("src") in src_opts else 0,
                   horizontal=True, label_visibility="collapsed", disabled=locked)
    upload = None
    if src == UPLOAD_LABEL:
        if locked:
            st.caption(f"File used: {ch.get('file') or 'uploaded file'}")
        else:
            upload = st.file_uploader("Choose a CSV with the columns date, rating, helpful_votes and review_text", type="csv")
    period = st.selectbox("Reviews to include", period_opts, index=period_opts.index(ch["period"]) if locked and ch.get("period") in period_opts else 0,
                          help="Counted back from the newest review in the file, or pick your own dates.", disabled=locked)
    weeks = PERIODS.get(period, 52)

    def open_reviews():
        """The chosen CSV as a path or text stream, or None if nothing has been uploaded yet."""
        if locked:
            return io.StringIO(ss.csv_text)
        if src == UPLOAD_LABEL:
            return io.StringIO(upload.getvalue().decode("utf-8-sig")) if upload is not None else None
        return SAMPLE

    start_date = end_date = None
    if period == CUSTOM:
        try:
            _all, _, _lo, _hi = load_reviews(open_reviews(), 520)
            c1, c2 = st.columns(2)
            start_date = c1.date_input("From", value=date.fromisoformat(ch["start"]) if locked and ch.get("start") else _lo, min_value=_lo, max_value=_hi, disabled=locked)
            end_date = c2.date_input("To", value=date.fromisoformat(ch["end"]) if locked and ch.get("end") else _hi, min_value=_lo, max_value=_hi, disabled=locked)
            if start_date > end_date:
                st.error("The start date must be on or before the end date.")
        except Exception:
            st.caption("Add a review file first to pick dates.")

    covers = ""
    try:  # live preview of exactly what will be analysed
        _d = open_reviews()
        if _d is not None and not (start_date and end_date and start_date > end_date):
            _kept, _, _a, _b = load_reviews(_d, weeks, start_date=start_date, end_date=end_date)
            covers = f"{_a.day} {_a:%b} – {_b.day} {_b:%b %Y}"
            st.caption(f"Covers {covers} · {len(_kept):,} reviews (reviews under 6 words are skipped)")
    except Exception:
        pass

    if locked:
        st.markdown('<div class="note">These choices are locked for this analysis. To change them, use "Start a new weekly pulse analysis" in step 5.</div>', unsafe_allow_html=True)
        next_button(1)
    elif st.button("Run analysis", type="primary"):
        try:
            data = open_reviews()
            if data is None:
                st.error("Please upload a review file first.")
                st.stop()
            result = run_pipeline(data, weeks=weeks, llm=llm, start_date=start_date, end_date=end_date)
            # keep exactly what was analysed so step 5 works on the same reviews and window
            ss.csv_text = upload.getvalue().decode("utf-8-sig") if src == UPLOAD_LABEL else open(SAMPLE, encoding="utf-8-sig").read()
            ss.window = ({"mode": "custom", "start": start_date.isoformat(), "end": end_date.isoformat()}
                         if period == CUSTOM and start_date and end_date else {"mode": "weeks", "weeks": weeks})
            ss.chosen = {"src": src, "period": period, "file": upload.name if upload is not None else None, "covers": covers,
                         "start": start_date.isoformat() if start_date else None, "end": end_date.isoformat() if end_date else None}
            ss.n8n = None
            ss.result = result
        except Exception as e:
            st.error(f"Could not analyse this file: {e}")
            st.stop()
        go(2)  # show the results straight away
        st.rerun()


def page_2():
    step(2, "What the reviews say", "Everything below is counted from the reviews you chose. Nothing is guessed.")

    n, rc = ins.n_window, ins.rating_counts
    unhappy = rc[1] + rc[2]
    if ins.recent_avg and ins.earlier_avg:
        diff = round(ins.recent_avg - ins.earlier_avg, 2)
        trend = (f'<span class="up">Up {diff:.2f}</span> in the latest 7 days' if diff > 0
                 else f'<span class="down">Down {abs(diff):.2f}</span> in the latest 7 days' if diff < 0
                 else "Unchanged in the latest 7 days")
    else:
        trend = "1 is worst, 5 is best"

    st.markdown('<div class="sub2">Reviews analysed</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="kpis">'
        f'<div class="kpi"><div class="k">Reviews</div><div class="v">{n:,}</div><div class="d">With 6 or more words</div></div>'
        f'<div class="kpi"><div class="k">Average rating</div><div class="v">{ins.avg_rating:.2f} <small>/ 5</small></div><div class="d">{trend}</div></div>'
        f'<div class="kpi"><div class="k">Unhappy</div><div class="v">{round(100 * unhappy / n)}<small>%</small></div><div class="d">{unhappy:,} reviews rated 1 or 2</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub2">Themes</div><div class="sub2s">What reviewers talk about, ordered by how many unhappy reviews each has. Unhappy means rated 1 to 3. The numbered top 3 are used in the weekly pulse.</div>',
        unsafe_allow_html=True,
    )


    def theme_row(i, t):
        top = i <= 3
        mark = f'<div class="rk top">{i}</div>' if top else '<div class="rk">–</div>'
        return (
            f'<div class="tr">{mark}<div class="tn">{html.escape(t["name"])}</div>'
            f'<div class="r num">{t["count"]:,}<span class="mu">{t["share"]}%</span></div>'
            f'<div class="r num">{t["avg_rating"]:.2f}</div><div class="r num">{t["pain"]:,}</div></div>'
        )


    st.markdown(
        '<div class="tbl"><div class="hd"><div></div><div>Theme</div><div class="r">Reviews</div><div class="r">Avg rating</div><div class="r">Unhappy</div></div>'
        + "".join(theme_row(i, t) for i, t in enumerate(ins.themes, 1))
        + "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="note">{ins.unclustered:,} reviews did not fit any theme clearly and are not counted in this table.</div>', unsafe_allow_html=True)

    st.markdown('<div class="sub2">What customers say</div><div class="sub2s">Real sentences from reviews, copied word for word. One for each top theme.</div>', unsafe_allow_html=True)
    for q in ins.quotes:
        helpful = f" · {q['helpful']} found this helpful" if q.get("helpful") else ""
        st.markdown(
            f'<div class="qc"><div class="chip">{html.escape(THEMES.get(q.get("theme"), "Customer review"))}</div>'
            f'<div class="qt">“{html.escape(q["text"])}”</div>'
            f'<div class="qm">Rated {q["rating"]} out of 5 · {fmt_day(q["date"])}{helpful}</div></div>',
            unsafe_allow_html=True,
        )

    f = ins.fee
    st.markdown('<div class="sub2">Fee confusion</div><div class="sub2s">The charge reviewers understand least. The fee explainer in step 4 is written about it.</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="fee"><div class="chip">Most confusing charge</div>'
        f'<div class="fl">{html.escape(f["label"])}</div>'
        f'<div class="fi">{html.escape(f["issue"])}</div>'
        '<div class="tiles">'
        f'<div class="tile"><div class="n">{f["confusion_reviews"]}</div><div class="t">reviews say charges are hidden or unclear, out of {f["fee_mentions"]} that mention a fee</div></div>'
        f'<div class="tile"><div class="n">{f["price_complaints"]}</div><div class="t">more only say brokerage is too high</div></div>'
        f'<div class="tile"><div class="n">{f["pct_of_window"]}%</div><div class="t">of all analysed reviews mention a fee or charge</div></div>'
        '</div></div>',
        unsafe_allow_html=True,
    )
    next_button(2)


def show_problems():
    problems = validate(r["pulse_md"], ex)
    if problems:  # only speak up when a rule is broken
        st.error("Constraint check failed: " + "; ".join(problems))


def page_3():
    step(3, "Weekly product pulse", "For the product team. Under 250 words.")
    st.markdown(pulse_html(r["pulse_md"]), unsafe_allow_html=True)
    st.caption(f"{r['pulse_words']} words (limit 250).")
    show_problems()
    next_button(3)


def page_4():
    step(4, "Fee explainer", "For the support team. Neutral wording and two official links.")
    st.markdown(explainer_html(ex["text"]), unsafe_allow_html=True)
    show_problems()
    next_button(4)


def audit(decision, data):
    os.makedirs(OUT, exist_ok=True)
    rec = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": decision, "source": "workflow",
           "entry_date": data["entry"]["date"], "reviews_analysed": data["reviews_analysed"]}
    with open(AUDIT, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")


def decide(decision):
    try:
        with st.spinner("Saving the entry and creating the draft..." if decision == "approve" else "Cancelling..."):
            result = n8n_client.decide(ss.n8n["data"]["resume_url"], decision)
    except n8n_client.N8nError as e:
        st.error(f"Could not finish: {e}")
        st.stop()
    audit(decision, ss.n8n["data"])
    ss.n8n = {**ss.n8n, "status": "approved" if decision == "approve" else "rejected", "result": result}
    st.rerun()


def start_over():
    ss.result = ss.csv_text = ss.window = ss.n8n = ss.chosen = None
    ss.step, ss.seen = 1, []
    ss.top_n += 1
    st.rerun()


def page_5():
    step(5, "Review and execute", "Read what will be saved, then execute. Nothing is saved or drafted until you confirm.")
    g = ss.n8n
    if g is None or g["status"] == "pending":
        st.markdown('<div class="sub2s" style="margin-bottom:0">Two things will happen. Open either one to read it in full.</div>', unsafe_allow_html=True)
        with st.expander("Review the notes entry"):
            st.markdown(notes_preview(r["entry"]), unsafe_allow_html=True)
        with st.expander("Review the email draft"):
            st.markdown(email_preview(r["email"]["subject"], r["email"]["body"]), unsafe_allow_html=True)

    if g is None:
        spacer(10)
        if st.button("Execute", type="primary"):
            try:
                with st.spinner("Preparing the notes entry and the email draft..."):
                    data = n8n_client.start(N8N_URL, ss.csv_text, ss.window)
            except n8n_client.N8nError as e:
                st.error(str(e))
                st.stop()
            ss.n8n = {"status": "pending", "data": data, "result": None}
            st.rerun()
        st.markdown('<div class="note">To use different reviews or dates, start over below.</div>', unsafe_allow_html=True)
        if st.button("Start a new weekly pulse analysis", key="reset_idle"):
            start_over()
    elif g["status"] == "pending":
        d = g["data"]
        same = d["reviews_analysed"] == ins.n_window and abs(d["average_rating"] - ins.avg_rating) < 0.005
        if not same:  # stay quiet when everything agrees
            st.warning(f"The prepared entry covers {d['reviews_analysed']:,} reviews, average {d['average_rating']:.2f}, which differs from the analysis above. Check before confirming.")
        st.markdown(
            '<div class="gate"><b>Your confirmation is needed.</b> '
            f'Based on {d["reviews_analysed"]:,} reviews (average {d["average_rating"]:.2f}). Nothing has been saved yet. '
            'Confirm to add the entry to the team notes and create the email draft. No email is sent.</div>',
            unsafe_allow_html=True,
        )
        a, b = st.columns([3, 2])
        if a.button("Save entry and create draft", type="primary", use_container_width=True):
            decide("approve")
        if b.button("Cancel", use_container_width=True):
            decide("reject")
    elif g["status"] == "approved":
        res = g["result"] or {}
        mid = re.sub(r"[^A-Za-z0-9_-]", "", str(res.get("message_id", "")))
        gmail = f"https://mail.google.com/mail/#drafts?compose={mid}" if mid else "https://mail.google.com/mail/#drafts"
        doc = f"https://docs.google.com/document/d/{DOC_ID}/edit"
        st.markdown(
            '<div class="ok"><b>Approved and done.</b>'
            '<div class="done"><div class="dk">✓</div><div>Entry added at the top of the team notes document</div></div>'
            '<div class="done"><div class="dk">✓</div><div>Email draft created in Gmail. It has not been sent.</div></div></div>'
            '<div class="lk">'
            f'<a href="{doc}" target="_blank" rel="noopener"><b>Open the team notes ↗</b><span>Google Doc, newest entry first</span></a>'
            f'<a href="{gmail}" target="_blank" rel="noopener"><b>Open the email draft ↗</b><span>Gmail, ready for you to address and send</span></a></div>',
            unsafe_allow_html=True,
        )
        spacer(30)
        if st.button("Start a new weekly pulse analysis"):
            start_over()
    elif g["status"] == "rejected":
        st.markdown('<div class="no"><b>Cancelled.</b> No entry was added and no draft was created.</div>', unsafe_allow_html=True)
        spacer(20)
        c1, c2 = st.columns(2)
        if c1.button("Review again", use_container_width=True):
            ss.n8n = None
            st.rerun()
        if c2.button("Start a new weekly pulse analysis", key="reset_rej", use_container_width=True):
            start_over()



def sidebar():
    """The left rail: the five steps, with the open one highlighted. Steps 2 to 5 open once the analysis has run."""
    ready = ss.result is not None
    approved = bool(ss.n8n) and ss.n8n.get("status") == "approved"
    css = f'.st-key-nav_{ss.step} button, .st-key-nav_{ss.step} button:hover, .st-key-nav_{ss.step} button:disabled {{ background:#EDF3F0 !important; border:1px solid #0F5C4A !important; color:#0B3F33 !important; font-weight:700 !important; }}'
    with st.sidebar:
        st.markdown('<div class="brand">Groww<br>Weekly Pulse</div><div class="bsub">Play Store reviews into a weekly pulse and a fee explainer.</div><div class="slab">Steps</div>', unsafe_allow_html=True)
        for n, label in STEPS:
            if n == ss.step:
                icon = ":material/arrow_circle_right:"
            elif (n == 1 and ready) or (n in (2, 3, 4) and n in ss.seen) or (n == 5 and approved):
                icon = ":material/check_circle:"
                css += f' .st-key-nav_{n} button span[data-testid="stIconMaterial"] {{ color:#0F5C4A; }}'
            else:
                icon = ":material/radio_button_unchecked:"
            st.button(label, key=f"nav_{n}", icon=icon, on_click=go, args=(n,), use_container_width=True, disabled=(n > 1 and not ready))
        if ready:
            cov = (ss.chosen or {}).get("covers", "")
            st.markdown(
                f'<div class="cur"><div class="k">This analysis</div>{ss.result["insights"].n_window:,} reviews'
                + (f"<br>{html.escape(cov)}" if cov else "")
                + '<br><span class="m">Locked until you start a new one in step 5.</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown('<div class="fine">Internal tool. Public reviews only. Nothing is shared without approval.</div>', unsafe_allow_html=True)
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


r = ss.result
if r is None:
    ss.step = 1  # nothing to show in steps 2 to 5 until reviews have been analysed
    ins = ex = None
else:
    ins, ex = r["insights"], r["explainer"]
sidebar()
{1: page_1, 2: page_2, 3: page_3, 4: page_4, 5: page_5}[ss.step]()
if ss.top_n:
    scroll_to_top(ss.top_n)

st.markdown(
    '<div style="text-align:center;color:#5F6B85;font-size:12px;margin-top:30px">Based on public Play Store reviews. Fee facts come from Groww\'s own pages and may change; '
    "see the linked sources. Not investment advice.</div>",
    unsafe_allow_html=True,
)
