import csv
import os
import tempfile
import unittest
from datetime import date

from pulse import generate as G
from pulse.approval import ApprovalGate, ApprovalRequired, McpStdioClient, build_actions, server_cmd
from pulse.mcp_server import TOOLS
from pulse.review_intel import analyse

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "data", "groww_reviews_8wk.csv")


def _all_texts():
    with open(CSV, encoding="utf-8-sig", newline="") as f:
        return [" ".join(r["review_text"].split()) for r in csv.DictReader(f)]


class TestInsights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ins = analyse(CSV)
        cls.res = G.run_pipeline(CSV, run_date=date(2026, 12, 1))

    def test_max_five_themes_and_top_three(self):
        self.assertLessEqual(len(self.ins.themes), 5)
        self.assertEqual(len(self.ins.top_themes), 3)

    def test_three_quotes_are_verbatim_real_reviews(self):
        self.assertEqual(len(self.ins.quotes), 3)
        texts = _all_texts()
        for q in self.ins.quotes:
            self.assertTrue(any(q["text"] in t for t in texts), q["text"])

    def test_fee_issue_found_and_has_verified_facts(self):
        self.assertIsNotNone(self.ins.fee)
        self.assertIn(self.ins.fee["type"], G.FEE_FACTS)
        self.assertGreater(self.ins.fee["confusion_reviews"], 0)

    def test_custom_date_range(self):
        ins = analyse(CSV, start_date=date(2026, 11, 10), end_date=date(2026, 11, 20))
        self.assertGreaterEqual(ins.window_start, date(2026, 11, 10))
        self.assertLessEqual(ins.window_end, date(2026, 11, 20))
        self.assertLess(ins.n_window, self.ins.n_window)

    def test_custom_date_range_errors(self):
        with self.assertRaises(ValueError):
            analyse(CSV, start_date=date(2026, 11, 20), end_date=date(2026, 11, 10))
        with self.assertRaises(ValueError):
            analyse(CSV, start_date=date(2025, 1, 1), end_date=date(2025, 1, 31))

    def test_window_dates(self):
        self.assertEqual(self.ins.window_end, date(2026, 11, 30))
        self.assertLessEqual((self.ins.window_end - self.ins.window_start).days, 12 * 7)


class TestOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = G.run_pipeline(CSV, run_date=date(2026, 12, 1))

    def test_pulse_word_limit(self):
        self.assertLessEqual(G.word_count(self.res["pulse_md"]), 250)
        self.assertEqual(self.res["pulse_words"], G.word_count(self.res["pulse_md"]))

    def test_pulse_has_required_sections(self):
        md = self.res["pulse_md"]
        for s in ["Top themes", "User quotes", "Key observation", "Action ideas"]:
            self.assertIn(s, md)
        self.assertEqual(sum(1 for l in md.splitlines() if l[:3] in ("1. ", "2. ", "3. ")), 6)  # 3 themes + 3 actions

    def test_explainer_constraints(self):
        ex = self.res["explainer"]
        self.assertLessEqual(len(ex["bullets"]), 6)
        self.assertEqual(len(ex["sources"]), 2)
        self.assertTrue(ex["text"].endswith("Last checked: 2026-12-01"))
        self.assertEqual(G.validate(self.res["pulse_md"], ex, _all_texts()), [])

    def test_unverified_fee_type_is_refused(self):
        with self.assertRaises(ValueError):
            G.make_explainer("mtf")

    def test_email_subject_and_body(self):
        self.assertEqual(self.res["email"]["subject"], "Weekly Product Pulse + Customer Clarification — 1 Dec 2026")
        self.assertIn("Weekly Product Pulse", self.res["email"]["body"])
        self.assertIn("Last checked:", self.res["email"]["body"])

    def test_notes_entry_fields(self):
        self.assertEqual(set(self.res["entry"]), {"date", "top_themes", "weekly_pulse", "identified_fee_issue", "explanation_bullets", "source_links"})


class TestLlmValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = G.run_pipeline(CSV, run_date=date(2026, 12, 1))

    def test_good_rewrite_is_accepted(self):
        good = ("## Key observation\nSupport and money movement lead the pain; fee transparency is a recurring theme.\n"
                "## Action ideas\n1. Show itemised charges before confirm.\n2. Track transfers with ETAs.\n3. Alert on lag at open.")
        out = G._llm_pulse(self.res["insights"], self.res["pulse_md"], lambda s, u: good)
        self.assertIsNotNone(out)
        self.assertLessEqual(G.word_count(out), 250)

    def test_invented_number_is_rejected(self):
        bad = "## Key observation\n99999 users left.\n## Action ideas\n1. a\n2. b\n3. c"
        self.assertIsNone(G._llm_pulse(self.res["insights"], self.res["pulse_md"], lambda s, u: bad))

    def test_bullets_with_new_numbers_or_links_rejected(self):
        b = G.FEE_FACTS["brokerage_statutory"]["bullets"]
        self.assertIsNone(G._llm_bullets(b, lambda s, u: "- Brokerage is 77%\n- ok"))
        self.assertIsNone(G._llm_bullets(b, lambda s, u: "- see http://x.com"))

    def test_llm_failure_falls_back(self):
        def boom(s, u):
            raise RuntimeError("api down")
        self.assertIsNone(G._llm_pulse(self.res["insights"], self.res["pulse_md"], boom))


class TestApprovalGateAndMcp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = G.run_pipeline(CSV, run_date=date(2026, 12, 1))

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.notes = os.path.join(self.tmp, "notes", "log.md")
        self.drafts = os.path.join(self.tmp, "drafts")
        self.client = McpStdioClient(server_cmd(self.notes, self.drafts), cwd=HERE)

    def tearDown(self):
        self.client.close()

    def test_server_has_no_send_tool(self):
        names = [t["name"] for t in self.client.list_tools()]
        self.assertEqual(sorted(names), ["append_to_notes", "create_email_draft"])
        self.assertFalse(any("send" in n for n in names))
        self.assertEqual([t["name"] for t in TOOLS], names)

    def test_nothing_runs_without_approval(self):
        g = ApprovalGate()
        g.propose(build_actions(self.res))
        with self.assertRaises(ApprovalRequired):
            g.execute(self.client)
        self.assertFalse(os.path.exists(self.notes))
        self.assertFalse(os.path.exists(self.drafts))

    def test_rejected_never_runs(self):
        g = ApprovalGate()
        g.propose(build_actions(self.res))
        g.reject()
        with self.assertRaises(ApprovalRequired):
            g.execute(self.client)
        self.assertFalse(os.path.exists(self.notes))

    def test_tampering_after_approval_is_blocked(self):
        g = ApprovalGate()
        g.propose(build_actions(self.res))
        g.approve()
        g.actions[1]["arguments"]["body"] += "\nINJECTED"
        with self.assertRaises(ApprovalRequired):
            g.execute(self.client)
        self.assertFalse(os.path.exists(self.drafts))

    def test_approved_run_appends_note_and_creates_draft_not_sent(self):
        audit = os.path.join(self.tmp, "audit.jsonl")
        g = ApprovalGate(audit_path=audit)
        g.propose(build_actions(self.res))
        g.approve()
        out = g.execute(self.client)
        self.assertEqual([o["tool"] for o in out], ["append_to_notes", "create_email_draft"])
        with open(self.notes, encoding="utf-8") as f:
            txt = f.read()
        for field in ["Top themes", "Identified fee issue", "Weekly pulse", "Explanation bullets", "Source links", '"date": "2026-12-01"']:
            self.assertIn(field, txt)
        drafts = os.listdir(self.drafts)
        self.assertEqual(len(drafts), 1)
        with open(os.path.join(self.drafts, drafts[0]), encoding="utf-8") as f:
            eml = f.read()
        self.assertIn("X-Unsent: 1", eml)
        self.assertIn("Subject: Weekly Product Pulse + Customer Clarification", eml.replace("=?utf-8?q?", "").replace("?=", "")[:400] + eml)
        with open(audit, encoding="utf-8") as f:
            self.assertEqual(len(f.read().strip().splitlines()), 2)  # approved + executed

    def test_cannot_execute_twice(self):
        g = ApprovalGate()
        g.propose(build_actions(self.res))
        g.approve()
        g.execute(self.client)
        with self.assertRaises(ApprovalRequired):
            g.execute(self.client)


if __name__ == "__main__":
    unittest.main()
