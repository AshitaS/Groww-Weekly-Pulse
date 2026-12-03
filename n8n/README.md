# n8n workflow: Groww Weekly Pulse (approval-gated)

`groww_weekly_pulse.n8n.json` is the same flow as the Streamlit app, built for n8n Cloud. **The Streamlit app starts it and shows the approval buttons.** There is no form or chat page in n8n.

## Import
1. In n8n: **Workflows > Create workflow > ⋯ menu > Import from file** and choose `groww_weekly_pulse.n8n.json`.
2. Open **Add entry to Google Doc** (Google Docs OAuth2 credential) and **Create Gmail draft (not sent)** and pick your Google credentials. The Doc ID is already filled in.
3. Click **Publish**. The webhook address is then `https://<your-n8n>.app.n8n.cloud/webhook/groww-pulse`.
4. The live app already points at this workflow. To run your own copy, start it with `python3 -m streamlit run pulse_app.py`; if your n8n address differs, set it first: `N8N_WEBHOOK_URL=https://<your-n8n>.app.n8n.cloud/webhook/groww-pulse`.

## How a run goes
1. In the app (the live one at https://groww-weekly-pulse.streamlit.app/, or your own copy) run the analysis, then open the two reviews in Step 5 (notes entry and email draft), then press **Execute**.
2. The app POSTs the reviews CSV and the chosen window to the webhook.
3. n8n analyses the reviews, answers with the preview, and then **pauses** at the approval gate. Nothing is saved yet.
4. The app asks for a confirmation. **Save entry and create draft** or **Cancel** resumes the paused run through its one-time link.
5. Only the confirmation adds the Google Doc entry and creates the Gmail draft. Nothing is ever sent. The app then shows buttons that open the Doc and the Gmail draft (the draft link is built from the `message_id` the workflow returns).

| Node | What it does |
|---|---|
| Pulse request (from the app) | Webhook, POST. Receives `{csv_text, window}` |
| Analyse reviews | Themes, quotes, fee issue, pulse (250 words or fewer), fee explainer, email and Doc entry |
| Send preview to the app | Returns the preview and the resume link to the app |
| Approval gate (waits for the app) | Wait node. The run sleeps here until the app posts `{decision}` |
| Approved? | `approve` goes on, anything else ends with `{status: rejected}` |
| Format Doc entry | Builds the Google Docs requests (`format_doc_node_code.js`): a formatted entry with headings, numbered themes, quote blocks, bullets and links |
| Add entry to Google Doc | HTTP request to the Docs API `batchUpdate`. Inserts the entry at the **top** of the Doc, newest first, so every run shows up where people look. Earlier entries are untouched |
| Create Gmail draft (not sent) | Creates a draft only. There is no send step anywhere |
| Result: approved / rejected | The final answer the app shows: `status`, `draft_id`, `message_id`, `doc_id` |

Window options sent by the app: `{"mode":"weeks","weeks":4}` or `{"mode":"custom","start":"2026-11-10","end":"2026-11-20"}`.

## Why JavaScript
n8n Cloud blocks every import in its Python node (even `re` and `csv`), so the Python pipeline cannot run there.
`analysis_core.js` is a line-by-line port of `pulse/review_intel.py` and `pulse/generate.py`; `analyse_node_code.js` is that code plus the webhook wrapper, exactly as pasted into the **Analyse reviews** node.
On `data/groww_reviews_8wk.csv` it matches the Python output (1,505 reviews, average 3.33, 242-word pulse; the same email, Doc entry, explainer, theme counts and fee numbers; checked for all reviews, last 4 weeks and custom ranges).

## Note on access
The webhook has no password. Anyone who knows the address can start an analysis, and only a run that is then approved writes to your Doc and Gmail. If you share the address, set **Authentication** on the webhook node (Header Auth) and send the header from the app. The live app is public too: anyone who opens it can run an analysis and approve it, which adds an entry to the Doc and creates another Gmail draft. Share the app link only with people you are happy to do that.

## Sharing the Doc
The workflow cannot change who may open the Doc. In Google Docs choose **Share > General access > Anyone with the link > Viewer** once; every later entry is visible to the same people.
