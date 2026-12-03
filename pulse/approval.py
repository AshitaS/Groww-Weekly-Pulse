"""MCP client + approval gate (human-in-the-loop).

Flow:  propose(actions) -> person reviews the exact payloads -> approve() / reject() -> execute()

* execute() refuses to run unless approve() was called on THIS proposal.
* The approval is bound to a SHA-256 digest of the exact tool calls; if anything is changed after
  approval, execute() refuses (so approving one thing can never authorise another).
* Every decision is appended to an audit log (JSON lines).
"""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone


class ApprovalRequired(Exception):
    """Raised when an action is attempted without a matching approval."""


class McpStdioClient:
    """Minimal MCP client: spawns a stdio server, does the initialize handshake, calls tools."""

    def __init__(self, cmd, cwd=None):
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, bufsize=1, cwd=cwd)
        self._id = 0
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "pulse-host", "version": "1.0.0"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, obj):
        self.proc.stdin.write(json.dumps(obj) + "\n")
        self.proc.stdin.flush()

    def _rpc(self, method, params=None):
        self._id += 1
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}})
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("MCP server closed: " + self.proc.stderr.read()[:300])
        resp = json.loads(line)
        if "error" in resp:
            raise RuntimeError(resp["error"]["message"])
        return resp["result"]

    def list_tools(self):
        return self._rpc("tools/list")["tools"]

    def call_tool(self, name, arguments):
        res = self._rpc("tools/call", {"name": name, "arguments": arguments})
        text = "".join(c.get("text", "") for c in res.get("content", []))
        if res.get("isError"):
            raise RuntimeError(text)
        return text

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()
        for pipe in (self.proc.stdout, self.proc.stderr):
            try:
                pipe.close()
            except Exception:
                pass


def server_cmd(notes_path, drafts_dir):
    return [sys.executable, "-m", "pulse.mcp_server", "--notes", notes_path, "--drafts", drafts_dir]


def digest(actions):
    return hashlib.sha256(json.dumps(actions, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


class ApprovalGate:
    def __init__(self, audit_path=None):
        self.actions = []
        self.status = "none"  # none | pending | approved | rejected | executed
        self._digest = None
        self._approved_digest = None
        self.audit_path = audit_path

    # -- 1) propose
    def propose(self, actions):
        """actions: list of {"tool": str, "arguments": dict}. Nothing is executed here."""
        self.actions = json.loads(json.dumps(actions))  # deep copy
        self._digest = digest(self.actions)
        self._approved_digest = None
        self.status = "pending"
        return self._digest

    # -- 2) decide
    def approve(self, approver="user"):
        if self.status != "pending":
            raise ApprovalRequired("Nothing is pending approval")
        self._approved_digest = self._digest
        self.status = "approved"
        self._log("approved", approver)

    def reject(self, approver="user"):
        if self.status != "pending":
            raise ApprovalRequired("Nothing is pending approval")
        self.status = "rejected"
        self._log("rejected", approver)

    # -- 3) execute (only if approved and unchanged)
    def execute(self, client):
        if self.status != "approved" or self._approved_digest is None:
            raise ApprovalRequired("Approval required before any action runs")
        if digest(self.actions) != self._approved_digest:
            raise ApprovalRequired("Actions changed after approval; approve again")
        results = []
        for a in self.actions:
            results.append({"tool": a["tool"], "result": client.call_tool(a["tool"], a["arguments"])})
        self.status = "executed"
        self._log("executed", "system")
        return results

    def _log(self, decision, who):
        if not self.audit_path:
            return
        os.makedirs(os.path.dirname(self.audit_path) or ".", exist_ok=True)
        rec = {"ts": datetime.now(timezone.utc).isoformat(), "decision": decision, "by": who,
               "digest": self._digest, "tools": [a["tool"] for a in self.actions]}
        with open(self.audit_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")


def build_actions(result):
    """The two required MCP actions, built from the pipeline result."""
    return [
        {"tool": "append_to_notes", "arguments": {"entry": result["entry"]}},
        {"tool": "create_email_draft", "arguments": {"subject": result["email"]["subject"], "body": result["email"]["body"]}},
    ]
