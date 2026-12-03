"""Steps 2 + 3 - Weekly Product Pulse (<= 250 words) and Fee Explainer (<= 6 bullets).

Everything is deterministic and validated. An optional Claude layer (ANTHROPIC_API_KEY) may reword the
key observation, the action ideas and the explainer bullets, but its output is accepted ONLY if it passes
the same validators; otherwise the rule-based text is used. A bad model reply can never change a fact.
"""
import json
import os
import re
from datetime import date

from .review_intel import Insights, best_sentence

MODEL = os.environ.get("MF_FAQ_MODEL", "claude-sonnet-5-5")
PULSE_WORD_LIMIT = 250
MAX_BULLETS = 6

# --------------------------------------------------------------------------- verified fee facts
# Read from Groww's own pages on FACTS_VERIFIED_ON. Only these facts may appear in the explainer.
FACTS_VERIFIED_ON = "2026-12-01"
SRC_PRICING = "https://groww.in/pricing"
SRC_WHERE_TO_SEE = "https://groww.in/help/stocks/sx-pricing/where-can-i-see-the-fees-i-ve-been-charged--43"
FEE_FACTS = {
    "brokerage_statutory": {
        "title": "Brokerage and statutory charges on Groww stock orders",
        "bullets": [
            "Brokerage is Groww's fee per executed equity order on the standard plan: the lower of ₹20 or 0.1% of the order value, with a minimum of ₹5.",
            "Statutory charges are added on top and are set by the exchanges, SEBI and the government, not by Groww: STT, stamp duty, exchange transaction charges, SEBI turnover charge and the Investor Protection Fund Trust charge.",
            "GST at 18% applies to brokerage, DP charges, exchange transaction charges, SEBI turnover charges and the Investor Protection Fund Trust charge.",
            "STT is 0.1% on delivery orders (buy and sell) and 0.025% on the sell side of intraday orders.",
            "DP charges apply only to delivery sells, per sell transaction: depository ₹3.5 (₹3.25 for women account holders) plus Groww ₹16.5 (₹0 if the debit value is under ₹100), plus GST. Intraday DP charges are ₹0.",
            "Charges for an order appear under All Transactions only after market hours, once the bill is posted; the Stock Margin page shows consolidated charges for orders placed during the session, and the contract note is emailed at the end of the day.",
        ],
        "sources": [SRC_PRICING, SRC_WHERE_TO_SEE],
        "extra": "Account opening and maintenance charges are ₹0, and the Brokerage Calculator linked on the pricing page estimates charges before a trade.",
    }
}

ACTIONS = {
    "fee": "Show an itemised charge estimate (brokerage, STT, GST, stamp duty, DP) on the order-review screen before confirm, and link the charges explainer from order details.",
    "support_money": "Add live status and ETA tracking for deposits, withdrawals and US-stock transfers, with automatic ticket updates.",
    "performance": "Add an in-app status banner and alerting for chart and order lag at market open and close; audit stop-loss trigger vs execution logs.",
    "features": "Group the most requested gaps (SWP tracking, chart saving, indicators) into a quarterly roadmap and publish it.",
    "ease": "Protect the beginner onboarding flow that users praise; run it as a regression check before releases.",
}

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _d(d):
    return f"{d.day} {MONTHS[d.month - 1]}"


def _dy(d):
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _trend(last, prior_avg):
    if prior_avg <= 0:
        return "new"
    pct = round(100 * (last - prior_avg) / prior_avg)
    if abs(pct) < 15:
        return "flat"
    return f"{'up' if pct > 0 else 'down'} {abs(pct)}%"


def word_count(text):
    """Strictest count: every whitespace-separated token, including markdown markers."""
    return len(text.split())


# --------------------------------------------------------------------------- pulse
def _observation(ins: Insights):
    t = {x["key"]: x for x in ins.top_themes}
    lead = ins.top_themes[0]
    lw = ins.last_week[lead["key"]]
    tr = _trend(lw, ins.prior_weekly_avg[lead["key"]])
    parts = [f"{lead['name']} leads the pain ({lw} reviews last week, {tr} vs the prior weekly average)."]
    if ins.fee:
        f = ins.fee
        parts.append(
            f"On fees, {f['confusion_reviews']} of {f['fee_mentions']} fee-related reviews call charges hidden or unclear: "
            f"users report brokerage and statutory charges are not itemised before an order and surface only afterwards."
        )
    return " ".join(parts)


def _actions(ins: Insights):
    keys = [t["key"] for t in ins.top_themes if t["key"] != "charges"][:2]
    out = [ACTIONS["fee"]] + [ACTIONS[k] for k in keys]
    return out[:3]


def build_pulse(ins: Insights, max_quote_words=28, compact=False):
    lw_a, lw_b = ins.last_week_range
    lines = [f"# Weekly Product Pulse: {_d(lw_a)}–{_dy(lw_b)}"]
    if not compact:
        lines.append(f"Groww Play Store, {ins.n_window:,} reviews ({_d(ins.window_start)}–{_dy(ins.window_end)}), avg {ins.avg_rating:.2f}.")
    lines.append("## Top themes")
    for i, t in enumerate(ins.top_themes, 1):
        tr = _trend(ins.last_week[t["key"]], ins.prior_weekly_avg[t["key"]])
        lines.append(f"{i}. **{t['name']}**: {t['count']} reviews, avg {t['avg_rating']:.2f}, {tr}.")
    lines.append("## User quotes")
    for q in ins.quotes:
        text = q["text"]
        if len(text.split()) > max_quote_words:
            alt = best_sentence(q["full_review"], q["theme"], max_quote_words)
            text = alt if alt else text
        lines.append(f"> \"{text}\" (rated {q['rating']}, {_d(date.fromisoformat(q['date']))})")
    lines.append("## Key observation")
    lines.append(_observation(ins))
    lines.append("## Action ideas")
    for i, a in enumerate(_actions(ins), 1):
        lines.append(f"{i}. {a}")
    return "\n".join(lines)


def make_pulse(ins: Insights, llm=None):
    """Return (markdown, word_count, used_llm). Shrinks deterministically until <= 250 words."""
    for mq, compact in [(28, False), (28, True), (22, True), (16, True)]:
        md = build_pulse(ins, mq, compact)
        if word_count(md) <= PULSE_WORD_LIMIT:
            break
    used = False
    if llm is not None:
        better = _llm_pulse(ins, md, llm)
        if better:
            md, used = better, True
    return md, word_count(md), used


# --------------------------------------------------------------------------- explainer
def make_explainer(fee_type, llm=None, checked_on=None):
    facts = FEE_FACTS.get(fee_type)
    if facts is None:
        raise ValueError(f"No verified facts for fee type '{fee_type}'. Verify it against official sources before generating.")
    bullets = list(facts["bullets"])
    used = False
    if llm is not None:
        better = _llm_bullets(bullets, llm)
        if better:
            bullets, used = better, True
    checked = checked_on or FACTS_VERIFIED_ON
    text = f"### {facts['title']}\n" + "\n".join(f"- {b}" for b in bullets)
    text += "\n\nSources:\n" + "\n".join(f"- {u}" for u in facts["sources"]) + f"\n\nLast checked: {checked}"
    return {"title": facts["title"], "bullets": bullets, "sources": facts["sources"], "last_checked": checked,
            "text": text, "used_llm": used, "extra": facts["extra"]}


# --------------------------------------------------------------------------- optional Claude layer
def get_llm():
    """Return a callable(system, user)->str or None when no key is set (fully rule-based)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    client = anthropic.Anthropic()

    def call(system, user):
        msg = client.messages.create(model=MODEL, max_tokens=700, system=system, messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()

    return call


def _nums(text):
    return set(re.findall(r"\d[\d,.]*", text))


def _llm_pulse(ins, base_md, llm):
    """Let the model rewrite only 'Key observation' and 'Action ideas'; accept only if validators pass."""
    system = ("You write a weekly product pulse. Output ONLY the two sections '## Key observation' and '## Action ideas' "
              "(3 numbered actions). Use only the facts in the PASSAGE. Neutral tone. Do not add numbers that are not in the PASSAGE. "
              "Keep both sections under 110 words in total.")
    try:
        out = llm(system, "PASSAGE:\n" + base_md)
    except Exception:
        return None
    if "## Key observation" not in out or "## Action ideas" not in out:
        return None
    head = base_md.split("## Key observation")[0]
    cand = head + out[out.index("## Key observation"):]
    if word_count(cand) > PULSE_WORD_LIMIT or not _nums(out) <= _nums(base_md):
        return None
    if len(re.findall(r"^\d+\. ", out.split("## Action ideas")[1], re.M)) != 3:
        return None
    return cand


def _llm_bullets(bullets, llm):
    system = ("Rewrite the facts as at most 6 short neutral bullet points, one per line starting with '- '. Facts only. "
              "No advice, no opinions, no new numbers, no links.")
    try:
        out = llm(system, "FACTS:\n" + "\n".join(f"- {b}" for b in bullets))
    except Exception:
        return None
    new = [l[2:].strip() for l in out.splitlines() if l.startswith("- ")]
    if not new or len(new) > MAX_BULLETS or "http" in out.lower():
        return None
    if not _nums(" ".join(new)) <= _nums(" ".join(bullets)):
        return None
    return new


# --------------------------------------------------------------------------- validation
def validate(pulse_md, explainer, quotes_source_texts=()):
    """Return a list of problems (empty list = all constraints met)."""
    problems = []
    if word_count(pulse_md) > PULSE_WORD_LIMIT:
        problems.append(f"pulse has {word_count(pulse_md)} words (> {PULSE_WORD_LIMIT})")
    if len(explainer["bullets"]) > MAX_BULLETS:
        problems.append("explainer has more than 6 bullets")
    if len(explainer["sources"]) != 2 or not all(u.startswith("https://") for u in explainer["sources"]):
        problems.append("explainer needs exactly 2 https source links")
    if not re.search(r"Last checked: \d{4}-\d{2}-\d{2}$", explainer["text"]):
        problems.append("missing 'Last checked: <date>'")
    for q in re.findall(r'> "(.+?)" \(', pulse_md):
        if quotes_source_texts and not any(q in s for s in quotes_source_texts):
            problems.append(f"quote not found verbatim in any review: {q[:50]}")
    return problems


# --------------------------------------------------------------------------- entry + email + notes
def email_subject(run_date):
    return f"Weekly Product Pulse + Customer Clarification — {_dy(run_date)}"


def email_body(pulse_md, explainer):
    snippet = "\n".join(f"- {b}" for b in explainer["bullets"])
    return (
        "Hi team,\n\nPlease find this week's product pulse and a reusable support snippet below. (Draft only, not sent.)\n\n"
        "=== WEEKLY PRODUCT PULSE ===\n" + pulse_md + "\n\n"
        "=== FEE EXPLAINER (reusable support snippet) ===\n" + explainer["title"] + "\n" + snippet + "\n\n"
        "Sources:\n" + "\n".join(explainer["sources"]) + f"\n\nLast checked: {explainer['last_checked']}\n"
    )


def notes_entry(ins: Insights, pulse_md, explainer, run_date):
    f = ins.fee
    return {
        "date": run_date.isoformat(),
        "top_themes": [f"{t['name']} ({t['count']} reviews, avg {t['avg_rating']:.2f})" for t in ins.top_themes],
        "weekly_pulse": pulse_md,
        "identified_fee_issue": f"{f['label']}: {f['issue']} ({f['confusion_reviews']} of {f['fee_mentions']} fee-related reviews call charges hidden or unclear)",
        "explanation_bullets": explainer["bullets"],
        "source_links": explainer["sources"],
    }


def run_pipeline(csv_path_or_file, weeks=12, run_date=None, llm=None, start_date=None, end_date=None):
    from .review_intel import analyse
    run_date = run_date or date.today()
    ins = analyse(csv_path_or_file, weeks=weeks, start_date=start_date, end_date=end_date)
    if not ins.fee:
        raise ValueError("No fee-related reviews found in the window")
    pulse_md, wc, used_llm = make_pulse(ins, llm)
    explainer = make_explainer(ins.fee["type"], llm)
    entry = notes_entry(ins, pulse_md, explainer, run_date)
    email = {"subject": email_subject(run_date), "body": email_body(pulse_md, explainer)}
    return {"insights": ins, "pulse_md": pulse_md, "pulse_words": wc, "explainer": explainer, "entry": entry,
            "email": email, "run_date": run_date, "used_llm": used_llm or explainer["used_llm"]}


if __name__ == "__main__":  # quick manual run: python -m pulse.generate data/groww_reviews_8wk.csv
    import sys
    r = run_pipeline(sys.argv[1])
    print(r["pulse_md"], f"\n\n[{r['pulse_words']} words]\n")
    print(r["explainer"]["text"])
    print(json.dumps(r["entry"], ensure_ascii=False, indent=2)[:400])
