"""A tiny MCP server (JSON-RPC 2.0 over stdio, newline-delimited) exposing exactly two tools:

  append_to_notes    - append one weekly entry to a Notes/Doc file
  create_email_draft - save an email DRAFT as an .eml file

There is deliberately NO send tool and no SMTP code: a draft can never leave the machine from here.
The server does not decide who may call it. Human approval is enforced by the host (pulse/approval.py).

Run:  python -m pulse.mcp_server --notes outputs/notes/weekly_pulse_log.md --drafts outputs/drafts
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from email.message import EmailMessage

PROTOCOL = "2025-06-18"
ENTRY_FIELDS = ["date", "top_themes", "weekly_pulse", "identified_fee_issue", "explanation_bullets", "source_links"]

TOOLS = [
    {
        "name": "append_to_notes",
        "description": "Append one weekly entry (date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets, source_links) to the team Notes/Doc.",
        "inputSchema": {
            "type": "object",
            "properties": {"entry": {"type": "object", "description": "The weekly entry", "required": ENTRY_FIELDS}},
            "required": ["entry"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "create_email_draft",
        "description": "Create an email draft (never sends). Saved as an .eml file.",
        "inputSchema": {
            "type": "object",
            "properties": {"subject": {"type": "string"}, "body": {"type": "string"}, "to": {"type": "string"}},
            "required": ["subject", "body"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
]


def _append_to_notes(path, entry):
    missing = [k for k in ENTRY_FIELDS if k not in entry]
    if missing:
        raise ValueError(f"entry is missing fields: {missing}")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    n = 1
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            n = len(re.findall(r"^## Entry ", f.read(), re.M)) + 1
    md = [f"\n## Entry {n}: {entry['date']}\n",
          "**Top themes**\n" + "\n".join(f"- {t}" for t in entry["top_themes"]) + "\n",
          "**Identified fee issue**\n" + entry["identified_fee_issue"] + "\n",
          "**Weekly pulse**\n\n" + entry["weekly_pulse"] + "\n",
          "**Explanation bullets**\n" + "\n".join(f"- {b}" for b in entry["explanation_bullets"]) + "\n",
          "**Source links**\n" + "\n".join(f"- {u}" for u in entry["source_links"]) + "\n",
          "```json\n" + json.dumps(entry, ensure_ascii=False, indent=2) + "\n```\n", "\n---\n"]
    new_file = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        if new_file:
            f.write("# Weekly Product Pulse log\n")
        f.write("\n".join(md))
    return f"Appended entry {n} to {path}"


def _create_email_draft(folder, subject, body, to=""):
    os.makedirs(folder, exist_ok=True)
    msg = EmailMessage()
    msg["Subject"] = subject
    if to:
        msg["To"] = to
    msg["X-Unsent"] = "1"  # mail clients open this as an unsent draft
    msg["X-Draft"] = "true; not sent"
    msg.set_content(body)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = os.path.join(folder, f"draft_{stamp}.eml")
    with open(path, "wb") as f:
        f.write(bytes(msg))
    return f"Draft saved (not sent): {path}"


def handle(req, notes_path, drafts_dir):
    """Handle one JSON-RPC request dict. Returns a response dict, or None for notifications."""
    method, rid = req.get("method"), req.get("id")
    if rid is None:  # notification (e.g. notifications/initialized)
        return None
    try:
        if method == "initialize":
            result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "pulse-notes-and-drafts", "version": "1.0.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name, args = req["params"]["name"], req["params"].get("arguments", {})
            try:
                if name == "append_to_notes":
                    text = _append_to_notes(notes_path, args["entry"])
                elif name == "create_email_draft":
                    text = _create_email_draft(drafts_dir, args["subject"], args["body"], args.get("to", ""))
                else:
                    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": f"Unknown tool: {name}"}}
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            except Exception as e:  # tool-level failure is reported in the result, per MCP
                result = {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    except Exception as e:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32603, "message": str(e)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", default="outputs/notes/weekly_pulse_log.md")
    ap.add_argument("--drafts", default="outputs/drafts")
    a = ap.parse_args()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(req, a.notes, a.drafts)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
