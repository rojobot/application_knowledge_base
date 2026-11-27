"""Per-module configuration context file for an AI interviewer."""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "generator"))
sys.path.insert(0, str(HERE / "viewer"))

import config_context  # noqa: E402
from config_support import configuration_support  # noqa: E402

SCOPE_NOTE = "Decision 2026-10-17: out of scope under A5 for this client"


def catalog(extra_proc=None, plain_only=False):
    procs = [
        {"id": "TST-AAA-01", "name": "Configure payment terms", "page": 12, "node_type": "process",
         "relevance": "out", "relevance_note": SCOPE_NOTE, "notes": "Terms the supplier invoices follow.",
         "steps": [{"id": "S01", "name": "Open Manage Payment Terms", "type": "userTask", "notes": "Enter the term name and days."}]},
        {"id": "TST-AAA-02", "name": "Set up approval rules", "page": 20, "node_type": "process", "steps": []},
        {"id": "TST-AAA-03", "name": "Create an invoice", "page": 30, "node_type": "process", "steps": []},
    ]
    if plain_only:
        procs = procs[2:]
    if extra_proc:
        procs.append(extra_proc)
    return {"guide": {"id": "TST", "name": "Test Module", "title": "Test Guide", "target_release": "26C",
                      "source_doc": "https://example.test/guide.pdf"},
            "refs": {}, "areas": [{"id": "TST-AAA", "name": "Payables", "processes": procs}]}


MODULE = {"id": "TST", "name": "Test Module", "application": "Test App", "pillar": "Test Pillar"}
FACTS = {"pay_days": {"label": "Standard payment days", "owner": "AP", "value": "Net 30"}}
ANSWERS = {"TST-AAA-Q1": {"text": "How many days do you give suppliers to be paid?", "answer": "Thirty days",
                          "status": "Captured", "facts": ["pay_days"], "processes": ["TST-AAA-01"]}}


def write(cat=None, facts=None, answers=None):
    tmp = tempfile.mkdtemp()
    out = Path(tmp) / "TST_config_context.md"
    config_context.write_config_context(MODULE, cat or catalog(), FACTS if facts is None else facts,
                                        ANSWERS if answers is None else answers, out, today="2026-11-07")
    return out.read_text(encoding="utf-8")


def section(text, heading, nxt=None):
    start = text.index(heading)
    return text[start:text.index(nxt, start)] if nxt else text[start:]


class ConfigContextTests(unittest.TestCase):
    def test_five_headings_in_order(self):
        text = write()
        heads = [line for line in text.splitlines() if line.startswith(("# ", "## "))]
        self.assertEqual(heads, ["# Test Module (TST): configuration context for an AI interviewer",
                                 "## How to run this interview", "## Module", "## Candidate configuration tasks",
                                 "## Result to return"])
        self.assertTrue(text.startswith("# Test Module (TST): configuration context for an AI interviewer"))
        self.assertIn("2026-11-07", text.splitlines()[2])
        self.assertIn("config_context.py", text.splitlines()[2])

    def test_only_configuration_tasks_are_listed(self):
        tasks = section(write(), "## Candidate configuration tasks", "## Result to return")
        self.assertIn("TST-AAA-01", tasks)
        self.assertIn("TST-AAA-02", tasks)
        self.assertNotIn("TST-AAA-03", tasks)

    def test_step_question_answer_and_fact_sit_under_the_right_task(self):
        tasks = section(write(), "## Candidate configuration tasks", "## Result to return")
        first = section(tasks, "### TST-AAA-01", "### TST-AAA-02")
        second = tasks[tasks.index("### TST-AAA-02"):]
        self.assertIn("S01 Open Manage Payment Terms: Enter the term name and days.", first)
        self.assertIn("Terms the supplier invoices follow.", first)
        self.assertIn("p.12 (https://example.test/guide.pdf)", first)
        self.assertIn("TST-AAA-Q1", first)
        self.assertIn("Thirty days", first)
        self.assertIn("Captured", first)
        self.assertIn("pay_days", first)
        self.assertIn("Net 30", first)
        self.assertNotIn("TST-AAA-Q1", second)
        self.assertNotIn("Net 30", second)

    def test_result_table_header_and_passed_list(self):
        result = section(write(), "## Result to return")
        self.assertIn("| Task ID | Task | Needed (Yes / No / Unknown) | Reason (quote the answer or fact) | "
                      "Open parameters | Suggested owner |", result)
        self.assertIn("Passed or unanswered", result)

    def test_no_match_writes_the_single_line(self):
        text = write(catalog(plain_only=True))
        self.assertIn("No configuration tasks were found in this module's catalog.", text)
        self.assertNotIn("### ", section(text, "## Candidate configuration tasks", "## Result to return"))

    def test_task_set_equals_the_viewer_matcher(self):
        cat = catalog({"id": "TST-AAA-04", "name": "Support contacts", "node_type": "process", "steps": []})
        cat["areas"].append({"id": "TST-BBB", "name": "Configuration options",
                             "processes": [{"id": "TST-BBB-01", "name": "Anything", "node_type": "process"},
                                           {"id": "TST-BBB-02", "name": "Ask a question", "node_type": "questions"}]})
        app = {"id": "A", "pillars": [{"id": "P", "name": "P", "modules": [
            {"id": "TST", "name": "Test Module", "overview": [], "areas": cat["areas"]}]}]}
        viewer_ids = [link["id"] for pillar in configuration_support(app)["pillars"]
                      for module in pillar["modules"] for link in module["links"]]
        text = write(cat)
        listed = [line.split()[1] for line in text.splitlines() if line.startswith("### TST-")]
        self.assertEqual(sorted(listed), sorted(viewer_ids))
        self.assertEqual(sorted(proc["id"] for _, proc in config_context.config_tasks(cat)), sorted(viewer_ids))

    def test_pipe_in_a_task_name_is_escaped_in_the_result_table(self):
        cat = catalog({"id": "TST-AAA-04", "name": "Configure A | B rules", "node_type": "process", "steps": []})
        result = section(write(cat), "## Result to return")
        self.assertIn(r"| TST-AAA-04 | Configure A \| B rules |", result)

    def test_fact_named_in_the_task_notes_is_listed(self):
        cat = catalog()
        cat["areas"][0]["processes"][1]["notes"] = "The interim system is one entity (shared fact pay_days)."
        text = write(cat)
        second = text[text.index("### TST-AAA-02"):]
        self.assertIn("pay_days", second)
        self.assertIn("Net 30", second)

    def test_scope_never_filters_and_scope_text_is_not_copied(self):
        cat = catalog()
        cat["areas"][0]["processes"][1].update({"relevance": "out", "admin_only": True, "in_scope": False})
        module = dict(MODULE, application_note="Out of scope for this client", pillar_note="out of scope")
        tmp = Path(tempfile.mkdtemp()) / "TST_config_context.md"
        config_context.write_config_context(module, cat, FACTS, ANSWERS, tmp, today="2026-11-07")
        text = tmp.read_text(encoding="utf-8")
        self.assertIn("TST-AAA-01", text)     # relevance: out, still listed
        self.assertIn("TST-AAA-02", text)     # admin_only, still listed
        self.assertNotIn(SCOPE_NOTE, text)
        self.assertNotIn("A5", text)
        self.assertNotIn("out of scope", text.lower())
        self.assertNotIn("relevance", text.lower())
        self.assertIn("Treat every task as in scope. Scope decisions are not part of this interview.", text)


if __name__ == "__main__":
    unittest.main()
