# Weekly Product Pulse (Milestone 5): reviews → pulse + fee explainer → approval-gated MCP

**Prototype (live app, no sign-in):** https://groww-weekly-pulse.streamlit.app/ · **Code:** https://github.com/AshitaS/Groww-Weekly-Pulse

Built on the product from Milestone 4 (Groww). This folder is self-contained: it does not import any Milestone 4 code.

Same product as Milestone 4 (**Groww**, the app whose FAQ widget the M4 assistant simulates). This module turns raw Groww Play Store reviews into (1) an internal weekly product pulse and (2) a support-ready explainer for the fee users are most confused about, then logs and shares both **only after a human approves**.

## What fee issue was identified from the reviews
**Brokerage and statutory charges (STT, GST, stamp duty, DP charges) on stock orders.**
Of 164 fee-related reviews in the window, **17 explicitly call charges hidden, unclear or not displayed**; a further 58 only say brokerage is high (a price complaint, not confusion, so not counted as confusion). Typical wording: users say brokerage and taxes are not shown before they confirm an order and only show up later as deductions.
The explainer therefore covers what the charges are, who sets them, and where Groww shows them (verified on Groww's own pages on 2026-12-01).

Theme results (1,505 substantive reviews, 4 Oct – 30 Nov 2026, avg 3.33★): top 3 themes by pain (reviews rated ≤3★) are **Customer support & money movement** (204), **App performance & order execution** (175) and **Charges, brokerage & fee transparency** (146).

## How to run
```bash
python3 -m pip install -r requirements.txt     # streamlit (+ optional anthropic)
python3 -m unittest test_pulse                 # 22 tests
python3 run_pulse.py                           # CLI, asks "Approve these two actions? [y/N]"
python3 -m streamlit run pulse_app.py          # web app, no sign-in
```
The live prototype is deployed on Streamlit Community Cloud from the GitHub repo above (main file `pulse_app.py`).
Optional wording layer: set `ANTHROPIC_API_KEY` (model via `MF_FAQ_MODEL`). Output is validated (≤250 words, no invented numbers, 3 numbered actions) and falls back to the rule-based text. Without a key everything is deterministic.

## Run it through n8n (default in the app)
Step 5 of the app now uses the n8n workflow in `n8n/` (see `n8n/README.md`). The app sends the reviews to an n8n webhook, n8n analyses them and **pauses at its approval gate**, the app asks for a confirmation, and "Save entry and create draft" or "Cancel" resumes the run. Only the confirmation adds the Google Doc entry (at the top, newest first) and creates the Gmail draft, then the app offers buttons that open both. The review choices in Step 1 are frozen after Run until you start over in Step 5. Every decision is also logged locally to `outputs/approvals.jsonl`. Set `N8N_WEBHOOK_URL` if your n8n address differs from the default. The local Python gate and MCP server below still power the CLI (`run_pulse.py`) and the tests.

## Where MCP approval happens
The approval-gated actions (append to a Google Doc, create a Gmail draft) are run by **n8n**, the workflow automation tool used for this milestone. The Streamlit app collects the approval and n8n performs the two actions only after it. n8n's Google Docs and Gmail connections hold the sign-ins, so the app itself never handles any credentials.

| Where | What |
|---|---|
| `pulse_app.py`, **Step 5 · Review and execute** | Shows the exact payloads (the Notes entry and the email draft) to read first. **Execute** starts the n8n workflow, which then waits. Nothing is written until **Save entry and create draft** is clicked; **Cancel** writes nothing. |
| `n8n/groww_weekly_pulse.n8n.json` · node **Approval gate (waits for the app)** | The workflow's own gate (a Wait node). The Google Doc and Gmail nodes sit after it and only run on an approve decision. No send step exists anywhere. |
| `run_pulse.py` | Terminal prompt `Approve these two actions? [y/N]` (`--reject` demonstrates the block). |
| `pulse/approval.py` → `ApprovalGate` | The enforcement. `execute()` refuses unless `approve()` was called, refuses if the payload changed after approval (SHA-256 digest), refuses a second run, and logs every decision to `outputs/approvals.jsonl`. |
| `pulse/mcp_server.py` | A real MCP server (JSON-RPC over stdio) with exactly two tools: `append_to_notes` and `create_email_draft`. It has **no send tool**, so the draft can never be sent from here. |

After approval the app appends the entry `{date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets, source_links}` to `outputs/notes/weekly_pulse_log.md` and saves the email as an `.eml` draft in `outputs/drafts/`.

**Real Google run (for the submission screenshots):** the web app has no sign-in of its own; with the n8n workflow, n8n holds the Google connections. Earlier the same two actions were run once through Claude's Google Docs and Gmail connectors after the approval was given in chat (the app now does this through n8n): entry appended to the Google Doc "Milestone 5" (`https://docs.google.com/document/d/1u-LuilSkxTqgKYLSDW8-QkzlSbsPLBmbwoISvYYOs_g/edit`) and a Gmail draft created (subject "Weekly Product Pulse + Customer Clarification — 1 Dec 2026", no recipient, not sent).

## How it works
1. **Collect:** public Play Store reviews of Groww, sorted newest, via the Play Store "See all reviews" dialog: 7,160 reviews, 4 Oct – 30 Nov 2026 (about 130 a day, so 8 weeks is already a large set). Reviews under 6 words ("good", "nice app") are dropped, leaving **1,505** in `data/groww_reviews_8wk.csv`. In the full 7,160, 5,612 are 5★ and 697 are 1★.
2. **Review intelligence** (`pulse/review_intel.py`, rule-based): keyword lexicons (English plus common Hinglish spellings) put each review in one of 5 themes; reviews with no signal stay unclustered. Top 3 = most reviews rated ≤3★. Quotes are whole sentences copied verbatim from real reviews (a test checks each one is a substring of a review). The fee issue is the fee/charge type with the most "confusion" reviews (fee words plus opacity words such as hidden / not displayed / unclear).
3. **Pulse** (`pulse/generate.py`): ≤250 words (strict token count, currently 242): top themes with week-over-week trend, 3 quotes, key observation, 3 action ideas.
4. **Fee explainer**: ≤6 bullets, neutral and facts-only, 2 official Groww links, `Last checked: 2026-12-01`. Only facts in `FEE_FACTS` can appear, and a fee type without verified facts is refused.
5. **Approval gate → MCP actions.**

## Files
`pulse_app.py` UI · `run_pulse.py` CLI · `pulse/review_intel.py` · `pulse/generate.py` · `pulse/approval.py` · `pulse/mcp_server.py` · `test_pulse.py` · `.streamlit/config.toml` (light theme) · `n8n/` (workflow and its README) · `requirements.txt` (same as Milestone 4) · `data/groww_reviews_8wk.csv` · `outputs/` (pulse, explainer, notes log, `.eml` draft, approval audit log, email draft text) · `SOURCES_pulse.md`

## Known limits
- Theme clustering is keyword-based, so it is approximate; about a quarter of reviews (349 of 1,505) have no clear theme, and Hindi/Gujarati-script reviews are mostly unclustered. Counts are indicative, not exact.
- Quotes are picked from English-script reviews (most helpful low-rated review per theme).
- The CSV holds reviews of 6+ words, not all 7,160 collected; short reviews are overwhelmingly praise.
- Groww's pages show slightly different exchange transaction charge figures in different places, so that figure is **left out** of the explainer; check the pricing page for it.
- Fee facts can change; "Last checked" is the date they were read from Groww's pages, not the date the app runs.
- The 22 tests cover the analysis, the gate and the MCP server. The Streamlit page itself is checked by running the app. The optional Claude layer is validated by tests with a fake model but was not run against the live API.
- Reviews are public; reviewer names are not stored.
- Not investment advice.
