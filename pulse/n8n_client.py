"""Tiny client for the n8n workflow (standard library only, no extra install).

The workflow lives on n8n Cloud. Two calls:
  start()  POST the reviews CSV to the workflow's webhook. n8n analyses it, answers with the preview
           and a one-time resume link, then PAUSES at its approval gate.
  decide() POST "approve" or "reject" to that resume link. Only "approve" makes n8n add the Google Doc
           entry and create the Gmail draft (it never sends).
"""
import json
import urllib.error
import urllib.request

DEFAULT_URL = "https://ashitaasortee.app.n8n.cloud/webhook/groww-pulse"


class N8nError(Exception):
    pass


def _post(url, payload, timeout):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(raw).get("message") or raw
        except ValueError:
            msg = raw
        if e.code == 404:
            msg = ("The workflow is not switched on yet. In the workflow tool, click Publish "
                   "(or click Execute workflow first if you are using the test address). " + str(msg)[:200])
        raise N8nError(f"The workflow answered {e.code}: {str(msg)[:400]}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise N8nError(f"Could not reach the workflow: {getattr(e, 'reason', e)}") from None
    try:
        return json.loads(raw)
    except ValueError:
        raise N8nError(f"The workflow sent a reply the app could not read: {raw[:300]}") from None


def start(url, csv_text, window):
    """Send the reviews. Returns n8n's preview (entry, email, counts) plus resume_url."""
    data = _post(url, {"csv_text": csv_text, "window": window}, timeout=90)
    if not isinstance(data, dict) or not data.get("resume_url") or "entry" not in data:
        raise N8nError("The workflow replied, but not with a preview. Check its last run: " + json.dumps(data)[:300])
    return data


def decide(resume_url, decision):
    """decision is 'approve' or 'reject'. Returns n8n's final answer, e.g. {'status': 'approved', 'draft_id': ...}."""
    if decision not in ("approve", "reject"):
        raise ValueError("decision must be 'approve' or 'reject'")
    return _post(resume_url, {"decision": decision}, timeout=120)
