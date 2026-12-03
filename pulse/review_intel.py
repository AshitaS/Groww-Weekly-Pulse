"""Step 1 - Review Intelligence Layer (rule-based, deterministic, no API key needed).

Input : a public reviews CSV with columns date, rating, helpful_votes, review_text.
Output: `Insights` - max 5 themes, top 3 themes, 3 verbatim quotes, 1 fee/charge confusion.

Method (kept simple on purpose so every number can be traced to a review):
1. Keep reviews inside the last N weeks (default 12) of the newest review date.
2. Score each review against five keyword lexicons (English + common Hinglish spellings).
3. Assign each review to ONE theme (a real partition). Reviews with no signal stay "unclustered".
4. Top 3 themes = most "pain" (reviews rated 3 stars or lower), so praise cannot crowd out problems.
5. Quotes are verbatim sentences from real reviews (never edited, only trimmed to a whole sentence).
6. The fee issue is the fee/charge type with the most "confusion" reviews (opacity language + fee words).
"""
import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

# --------------------------------------------------------------------------- themes
THEMES = {
    "ease": "Ease of use & beginner-friendly (praise)",
    "charges": "Charges, brokerage & fee transparency",
    "performance": "App performance & order execution",
    "support_money": "Customer support & money movement",
    "features": "Feature requests & UX gaps",
}
PRIORITY = ["charges", "performance", "support_money", "features"]  # tie-break order for issue themes

_BROKERAGE = r"bro[ck]+(?:e|a)?r?(?:a|e)?ge?\b|brokr?age|brocrej|brockege|brokarage|brockarage|brokerage"
LEXICON = {
    "charges": [
        _BROKERAGE, r"\bbroker charges?\b", r"\bcharg(?:e|es|ed|ing)\b", r"\bfees?\b", r"\bstt\b", r"\bgst\b",
        r"stamp duty", r"\bdp\b", r"\bamc\b", r"hidden", r"deduct\w*", r"\btax(?:es)?\b",
        r"expensive|costly|jayada|jada lete", r"\bpenalt(?:y|ies)\b",
    ],
    "performance": [
        r"\blag(?:s|ging|ged|gy)?\b|\blegg?ed\b|\bslow\w*|\bhang\w*|\bhung\b|\bcrash\w*|glitch\w*|\bbugs?\b|buggy|atak\w*",
        r"not (?:loading|working|opening|updating|responding)|\bloding\b|\bstuck\b|freez\w*|\bserver\b|network issue|technical (?:fault|issue|problem)|\berror\b",
        r"\bdelay\w*", r"stop ?loss|\bsl\b|not (?:been )?execut\w*|\btrigger\w*|order (?:not|stuck)",
        r"wrong (?:balance|price|data)|incorrect|false data|not (?:live|real[- ]?time)",
        r"unable to login|cannot login|can'?t login|login (?:issue|problem)|manipulat\w*|rigged",
    ],
    "support_money": [
        r"customer (?:support|care|service)|\bsupport\b|\bticket\b|complain\w*|no (?:response|reply)|respond\w*|\brude\b|unresponsive|call ?back|ai agent|chat support",
        r"withdraw\w*|\bdeposit\w*|credited|\brefund\w*|\btransfer\w*|\bupi\b|\bbank\b|\busd\b|dollar|\bpayment\w*|add(?:ing)? money|money (?:not|is|was)|frozen|\bkyc\b|account (?:opening|freeze|blocked)",
        r"\bscam\w*|\bfraud\w*|\bchor\b|\bloot\w*",
    ],
    "features": [
        r"(?:please|kindly|pls|plz) (?:add|provide|bring|include|implement|give|make|keep)|should (?:have|add|provide|show)|would be (?:great|nice|helpful)|i (?:want|need|would like)",
        r"new feature|feature (?:request|is missing|not)|missing feature|no feature|\bmissing\b|not available|\bno option\b|option (?:to|is not|isn'?t|not|missing)|add(?:ing)? (?:an? |the )?(?:option|feature)|suggest\w*|\brequest\b|\bwish\b|\bswp\b|indicator|landscape|home button|\bbookmark",
    ],
    "features_ui": [  # UI words only count as a gap when the review is not positive (rating <= 3)
        r"\bui\b|\bux\b|interface|dashboard|portfolio|notification|\bsection\b|confusing|cluttered",
    ],
    "ease": [
        r"\beasy\b|\bsimple\b|user[- ]?friendly|beginner\w*|biggner|\bbest\b|\bgood\b|\bgreat\b|excellent|\blove\w*|\bsmooth\w*|\bnice\b",
        r"awesome|amazing|superb|fantastic|wonderful|helpful|\bclean\b|intuitive|\btrust\w*|\bsafe\b|secure|recommend\w*|perfect|accha|achha|badhiya|\bmast\b",
    ],
}
_COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in LEXICON.items()}

# --------------------------------------------------------------------------- fee / charge confusion
FEE_WORDS = re.compile(
    _BROKERAGE + r"|\bcharg(?:e|es|ed|ing)\b|\bfees?\b|\bstt\b|\bgst\b|stamp duty|\bdp\b|deduct\w*|hidden|\btax(?:es)?\b|\bamc\b|\binterest\b|\bmtf\b|penalt\w*|square[- ]?off",
    re.I,
)
OPACITY = re.compile(
    r"hidden|not (?:clearly )?(?:display|shown|show|mention|explain|visible|disclos)\w*|never (?:display|show)|without (?:prior )?(?:notice|consent|informing|telling)"
    r"|unclear|confus\w*|transparen\w*|surpris\w*|(?:don'?t|do not|dont) understand|no idea|unnecessary|irrelevant|small amounts|without (?:any )?reason|not (?:properly )?(?:showing|explained)|deluding|how much",
    re.I,
)
FEE_TYPES = {  # first match wins, so more specific types come first
    "mtf": re.compile(r"\bmtf\b|delayed payment|square[- ]?off|\binterest\b", re.I),
    "account": re.compile(r"\bamc\b|account opening|maintenance|subscription|\bapi\b", re.I),
    "brokerage_statutory": re.compile(
        _BROKERAGE + r"|\bcharg(?:e|es|ed|ing)\b|\bfees?\b|\bstt\b|\bgst\b|stamp duty|\bdp\b|deduct\w*|hidden|\btax(?:es)?\b|statutory|penalt\w*", re.I),
}
FEE_TYPE_LABEL = {
    "brokerage_statutory": "Brokerage & statutory charges (STT, GST, stamp duty, DP charges) on trades",
    "mtf": "MTF interest / delayed payment / auto square-off charges",
    "account": "Account / AMC / API / subscription charges",
}
PRICE_COMPLAINT = re.compile(r"(?:brok\w*|charges?|fees?).{0,40}(?:high|more|costly|expensive|jayada|jada|too much|reduce|kam)|(?:high|costly|expensive|jayada|too much).{0,40}(?:brok\w*|charges?|fees?)", re.I)


@dataclass
class Review:
    date: date
    rating: int
    helpful: int
    text: str
    theme: str = "unclustered"
    scores: dict = field(default_factory=dict)


@dataclass
class Insights:
    window_start: date
    window_end: date
    n_window: int
    n_total_rows: int
    avg_rating: float
    themes: list            # ordered list of dicts (max 5), by pain
    top_themes: list        # 3 dicts
    quotes: list            # 3 dicts {text, rating, date, theme}
    fee: dict               # fee issue summary
    fee_quotes: list        # up to 2 extra verbatim fee quotes
    unclustered: int
    last_week: dict         # {theme_key: count} for the latest 7 days
    prior_weekly_avg: dict  # {theme_key: avg per week before that}
    last_week_range: tuple
    rating_counts: dict = field(default_factory=dict)   # {1..5: n}
    recent_avg: float = 0.0     # average rating of the latest 7 days
    earlier_avg: float = 0.0    # average rating before that


# --------------------------------------------------------------------------- loading
def load_reviews(path_or_file, weeks=12, min_words=6, start_date=None, end_date=None):
    """Read the CSV and keep substantive reviews (>= min_words).

    By default only the last `weeks` weeks (counted back from the newest review) are kept.
    If start_date and/or end_date are given they replace the weeks rule (both ends inclusive).
    """
    f = open(path_or_file, encoding="utf-8-sig", newline="") if isinstance(path_or_file, str) else path_or_file
    rows = list(csv.DictReader(f))
    if isinstance(path_or_file, str):
        f.close()
    need = {"date", "rating", "review_text"}
    if not rows or not need <= set(rows[0].keys()):
        raise ValueError("CSV needs columns: date, rating, review_text (optional: helpful_votes)")
    revs = []
    for r in rows:
        try:
            d = date.fromisoformat(r["date"].strip()[:10])
            rating = int(float(r["rating"]))
        except (ValueError, TypeError):
            continue
        text = " ".join((r["review_text"] or "").split())
        if len(text.split()) < min_words:
            continue
        try:
            helpful = int(float(r.get("helpful_votes") or 0))
        except ValueError:
            helpful = 0
        revs.append(Review(d, rating, helpful, text))
    if not revs:
        raise ValueError("No usable reviews found in the CSV")
    if start_date or end_date:
        lo = start_date or min(r.date for r in revs)
        hi = end_date or max(r.date for r in revs)
        if lo > hi:
            raise ValueError("The start date must be on or before the end date")
        kept = [r for r in revs if lo <= r.date <= hi]
        if not kept:
            raise ValueError(f"No reviews between {lo.isoformat()} and {hi.isoformat()}")
        return kept, len(rows), min(r.date for r in kept), max(r.date for r in kept)
    end = max(r.date for r in revs)
    start = end - timedelta(weeks=weeks) + timedelta(days=1)
    kept = [r for r in revs if r.date >= start]
    start = min(r.date for r in kept)
    return kept, len(rows), start, end


# --------------------------------------------------------------------------- clustering
def _score(text, rating=3):
    s = {k: sum(1 for rx in rxs if rx.search(text)) for k, rxs in _COMPILED.items() if k != "features_ui"}
    if rating <= 3:
        s["features"] += sum(1 for rx in _COMPILED["features_ui"] if rx.search(text))
    return s


def assign_theme(rev):
    s = _score(rev.text, rev.rating)
    rev.scores = s
    issue = {k: s[k] for k in PRIORITY}
    best_issue = max(issue.values())
    if best_issue >= 1:
        if rev.rating >= 4 and s["ease"] >= 2 and best_issue < 2:
            return "ease"
        return next(k for k in PRIORITY if issue[k] == best_issue)
    if s["ease"] >= 1 and rev.rating >= 3:
        return "ease"
    return "unclustered"


# --------------------------------------------------------------------------- quotes
_SENT = re.compile(r"(?<=[.!?])\s+")


def best_sentence(text, theme, max_words=28):
    """Return a verbatim whole sentence (or the whole review) that best matches the theme."""
    if len(text.split()) <= max_words:
        return text
    best, best_s = None, -1
    for sent in _SENT.split(text):
        w = len(sent.split())
        if not 6 <= w <= max_words:
            continue
        sc = sum(1 for rx in _COMPILED.get(theme, []) if rx.search(sent)) + (0.1 if sent[:1].isupper() else 0)
        if sc > best_s:
            best, best_s = sent.strip(), sc
    return best


def pick_quote(revs, theme, used=()):
    """Most-helpful low-rated review in the theme that is English (Latin script) and yields a short verbatim sentence."""
    pool = [r for r in revs if r.theme == theme and r.rating <= 3 and r.text not in used and _latin(r.text)]
    pool.sort(key=lambda r: (-r.helpful, -sum(r.scores.get(theme, 0) for _ in [0]), len(r.text)))
    for r in pool:
        q = best_sentence(r.text, theme)
        if q and len(q.split()) >= 6 and _is_verbatim(q, r.text):
            return {"text": q, "rating": r.rating, "date": r.date.isoformat(), "helpful": r.helpful, "theme": theme, "full_review": r.text}
    return None


def _latin(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) > 0.9


def _is_verbatim(q, text):
    return q in text


# --------------------------------------------------------------------------- fee confusion
def analyse_fee(revs):
    fee_revs = [r for r in revs if FEE_WORDS.search(r.text)]
    by_type = defaultdict(lambda: {"mentions": 0, "confusion": 0, "price_complaints": 0, "low_rated": 0})
    confusion_revs = defaultdict(list)
    for r in fee_revs:
        t = next((k for k, rx in FEE_TYPES.items() if rx.search(r.text)), "brokerage_statutory")
        b = by_type[t]
        b["mentions"] += 1
        if r.rating <= 2:
            b["low_rated"] += 1
        if OPACITY.search(r.text):
            b["confusion"] += 1
            confusion_revs[t].append(r)
        elif PRICE_COMPLAINT.search(r.text):
            b["price_complaints"] += 1
    if not by_type:
        return None, []
    top = max(by_type, key=lambda k: (by_type[k]["confusion"], by_type[k]["mentions"]))
    pool = [r for r in confusion_revs[top] if r.rating <= 3 and _latin(r.text)]
    pool.sort(key=lambda r: (-r.helpful, len(r.text)))
    quotes = []
    for r in pool:
        q = best_sentence(r.text, "charges")
        if q and len(q.split()) >= 6 and _is_verbatim(q, r.text) and OPACITY.search(q):
            quotes.append({"text": q, "rating": r.rating, "date": r.date.isoformat(), "helpful": r.helpful, "theme": "charges", "full_review": r.text})
        if len(quotes) == 2:
            break
    stats = by_type[top]
    fee = {
        "type": top,
        "label": FEE_TYPE_LABEL[top],
        "issue": "Users say charges are not itemised at order time and only become visible after the trade (contract note / transactions page), so deductions feel unexpected.",
        "fee_mentions": len(fee_revs),
        "confusion_reviews": stats["confusion"],
        "price_complaints": stats["price_complaints"],
        "mentions_for_type": stats["mentions"],
        "pct_of_window": 0.0,
        "by_type": {k: dict(v) for k, v in by_type.items()},
    }
    return fee, quotes


def _avg(xs):
    return round(sum(xs) / len(xs), 2) if xs else 0.0


# --------------------------------------------------------------------------- main entry
def analyse(path_or_file, weeks=12, min_words=6, start_date=None, end_date=None):
    revs, n_rows, start, end = load_reviews(path_or_file, weeks, min_words, start_date, end_date)
    for r in revs:
        r.theme = assign_theme(r)

    stats = {}
    for k in THEMES:
        rs = [r for r in revs if r.theme == k]
        stats[k] = {
            "key": k, "name": THEMES[k], "count": len(rs),
            "avg_rating": round(sum(r.rating for r in rs) / len(rs), 2) if rs else 0.0,
            "pain": sum(1 for r in rs if r.rating <= 3),
        }
    clustered = sum(s["count"] for s in stats.values())
    for s in stats.values():
        s["share"] = round(100 * s["count"] / clustered, 1) if clustered else 0.0
    themes = sorted(stats.values(), key=lambda s: (-s["pain"], -s["count"]))[:5]
    top3 = themes[:3]

    # trend: latest 7 days vs weekly average of the earlier days
    lw_start = end - timedelta(days=6)
    last, prior = Counter(), Counter()
    for r in revs:
        (last if r.date >= lw_start else prior)[r.theme] += 1
    prior_weeks = max(1, ((lw_start - start).days) / 7)
    prior_avg = {k: round(prior[k] / prior_weeks, 1) for k in THEMES}

    # 3 quotes: one per top theme (most helpful low-rated verbatim sentence)
    quotes, used = [], set()
    for t in top3:
        q = pick_quote(revs, t["key"], used)
        if q:
            quotes.append(q)
            used.add(q["full_review"])

    fee, fee_quotes = analyse_fee(revs)
    if fee:
        fee["pct_of_window"] = round(100 * fee["fee_mentions"] / len(revs), 1)
        # a fee-confusion quote should be among the 3 quotes if the charges theme is in the top 3 but had no usable quote
        if fee_quotes and not any(q["theme"] == "charges" for q in quotes):
            quotes = (quotes + [fee_quotes[0]])[:3]

    return Insights(
        window_start=start, window_end=end, n_window=len(revs), n_total_rows=n_rows,
        avg_rating=round(sum(r.rating for r in revs) / len(revs), 2),
        themes=themes, top_themes=top3, quotes=quotes[:3], fee=fee, fee_quotes=fee_quotes,
        unclustered=len(revs) - clustered, last_week={k: last[k] for k in THEMES},
        prior_weekly_avg=prior_avg, last_week_range=(lw_start, end),
        rating_counts={n: sum(1 for r in revs if r.rating == n) for n in (1, 2, 3, 4, 5)},
        recent_avg=_avg([r.rating for r in revs if r.date >= lw_start]),
        earlier_avg=_avg([r.rating for r in revs if r.date < lw_start]),
    )
