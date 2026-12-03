"""CLI: reviews CSV -> insights -> weekly pulse + fee explainer -> APPROVAL PROMPT -> MCP actions.

  python3 run_pulse.py                       # asks for approval in the terminal
  python3 run_pulse.py --reject              # demo: shows the gate blocking everything
  python3 run_pulse.py --yes                 # non-interactive approval (CI / demo scripts only)
"""
import argparse
import json
import os
import sys

from pulse.approval import ApprovalGate, ApprovalRequired, McpStdioClient, build_actions, server_cmd
from pulse.generate import get_llm, run_pipeline, validate

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=os.path.join(HERE, "data", "groww_reviews_8wk.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "outputs"))
    ap.add_argument("--weeks", type=int, default=12)
    ap.add_argument("--yes", action="store_true", help="approve without prompting")
    ap.add_argument("--reject", action="store_true", help="reject without prompting")
    a = ap.parse_args()

    r = run_pipeline(a.csv, weeks=a.weeks, llm=get_llm())
    ins, ex = r["insights"], r["explainer"]
    os.makedirs(a.out, exist_ok=True)
    stamp = r["run_date"].isoformat()
    with open(os.path.join(a.out, f"weekly_pulse_{stamp}.md"), "w", encoding="utf-8") as f:
        f.write(r["pulse_md"] + "\n")
    with open(os.path.join(a.out, f"fee_explainer_{stamp}.md"), "w", encoding="utf-8") as f:
        f.write(ex["text"] + "\n")

    print(f"Reviews analysed: {ins.n_window} ({ins.window_start} to {ins.window_end}), unclustered: {ins.unclustered}")
    print("Top themes:", "; ".join(t["name"] for t in ins.top_themes))
    print(f"Fee issue: {ins.fee['label']} ({ins.fee['confusion_reviews']} of {ins.fee['fee_mentions']} fee-related reviews)\n")
    print(r["pulse_md"], f"\n[{r['pulse_words']} words]\n")
    print(ex["text"], "\n")
    probs = validate(r["pulse_md"], ex)
    print("Constraint check:", "OK" if not probs else probs, "\n")

    gate = ApprovalGate(audit_path=os.path.join(a.out, "approvals.jsonl"))
    gate.propose(build_actions(r))
    print("=" * 60, "\nAPPROVAL REQUIRED - nothing has been written or drafted yet.\nPending MCP actions:")
    for act in gate.actions:
        print(f"  - {act['tool']}")
    print("=" * 60)
    if a.yes:
        ans = "y"
    elif a.reject:
        ans = "n"
    else:
        ans = input("Approve these two actions? [y/N] ").strip().lower()

    if ans != "y":
        gate.reject()
        print("Rejected. No notes appended, no draft created.")
        try:
            gate.execute(None)
        except ApprovalRequired as e:
            print("Gate check:", e)
        return 0

    gate.approve()
    client = McpStdioClient(server_cmd(os.path.join(a.out, "notes", "weekly_pulse_log.md"), os.path.join(a.out, "drafts")), cwd=HERE)
    try:
        for res in gate.execute(client):
            print(f"[MCP] {res['tool']}: {res['result']}")
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
