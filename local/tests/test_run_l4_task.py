"""run_l4_task: reply parsing, normalising, retry-with-errors and prompt pieces (scripted fake model, no network)."""
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / "generator"))

import merge_l4_fragment as mg  # noqa: E402
import run_l4_task as r  # noqa: E402

ROLES = {"A_USER": {"name": "User"}, "A_ADMIN": {"name": "Admin"}}

GOOD = {"status": "ok", "notes": "", "steps": [
    {"id": "S01", "name": "Start", "type": "startEvent", "lane": "A_USER", "page": 3, "next": [{"to": "S02"}]},
    {"id": "S02", "name": "Decide", "type": "exclusiveGateway", "lane": "A_USER", "page": 3,
     "next": [{"to": "S03", "label": "Yes"}, {"to": "E01", "label": "No"}]},
    {"id": "S03", "name": "Do it", "type": "userTask", "lane": "A_ADMIN", "page": 4, "notes": "",
     "next": [{"to": "E01"}]},
    {"id": "E01", "name": "End", "type": "endEvent", "lane": "A_USER", "page": 4},
]}
BAD = json.loads(json.dumps(GOOD))
BAD["steps"][1]["next"][1]["label"] = ""          # gateway branch without a label

TASK = {"id": "T-1", "module": "TST", "area": "TST-A", "area_name": "Area"}
L3 = {"id": "TST-A-01", "name": "One", "page": 3}


class Replies(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(r.parse_reply('{"status": "skip"}')["status"], "skip")

    def test_fenced_and_think_tags_and_prose(self):
        text = '<think>hmm {"x": 1}</think>\nHere you go:\n```json\n{"status": "ok", "steps": []}\n```\nDone.'
        self.assertEqual(r.parse_reply(text)["status"], "ok")

    def test_no_json_raises(self):
        with self.assertRaises(ValueError):
            r.parse_reply("I could not do that")

    def test_normalise_plain_targets_and_labels(self):
        body = r.normalise(GOOD)
        steps = {s["id"]: s for s in body["steps"]}
        self.assertEqual(steps["S01"]["next"], ["S02"])
        self.assertEqual(steps["S02"]["next"][0], {"to": "S03", "label": "Yes"})
        self.assertNotIn("notes", steps["S03"])             # empty strings are dropped
        self.assertNotIn("next", steps["E01"])               # end events carry no next

    def test_skip_has_no_steps(self):
        self.assertNotIn("steps", r.normalise({"status": "skip", "reason": "reference table", "steps": []}))


class Prompt(unittest.TestCase):
    def test_split_sections(self):
        text = ("##### TASK x\n\n##### L3 A-01 | One | printed pages 1-2\n=== printed page 1 ===\nfoo\n\n"
                "##### L3 A-02 | Two | printed pages 2-3\n=== printed page 2 ===\nbar\n")
        got = r.split_sections(text)
        self.assertEqual(set(got), {"A-01", "A-02"})
        self.assertIn("foo", got["A-01"])
        self.assertNotIn("bar", got["A-01"])

    def test_messages_carry_rules_lanes_source_and_errors(self):
        msgs = r.build_messages(r.role_list(ROLES), "EXAMPLE", TASK, L3, "SOURCE TEXT", None, None)
        self.assertEqual(msgs[0]["role"], "system")
        self.assertIn("Do not invent", msgs[0]["content"])
        self.assertIn("A_ADMIN: Admin", msgs[0]["content"])
        self.assertIn("SOURCE TEXT", msgs[1]["content"])
        retry = r.build_messages("x", "y", TASK, L3, "s", ["S02: branch needs a label"], "{prior}")
        self.assertEqual([m["role"] for m in retry], ["system", "user", "assistant", "user"])
        self.assertIn("S02: branch needs a label", retry[-1]["content"])

    def test_schema_restricts_lanes_and_types(self):
        s = r.schema(["A_USER"])
        step = s["properties"]["steps"]["items"]["properties"]
        self.assertEqual(step["lane"]["enum"], ["A_USER"])
        self.assertIn("exclusiveGateway", step["type"]["enum"])


class MissingStart(unittest.TestCase):
    def test_start_is_added_in_front_when_missing(self):
        body = r.normalise(GOOD)
        body["steps"] = [x for x in body["steps"] if x["type"] != "startEvent"]
        fixed = r.add_missing_start(body, "One")
        self.assertEqual(fixed["steps"][0]["type"], "startEvent")
        self.assertEqual(fixed["steps"][0]["next"], ["S02"])
        self.assertEqual(mg.validate_steps(fixed["steps"], set(ROLES), set()), [])

    def test_existing_or_two_starts_are_left_alone(self):
        body = r.normalise(GOOD)
        self.assertEqual(r.add_missing_start(body, "One"), body)
        twice = dict(body, steps=body["steps"] + [dict(body["steps"][0], id="S09")])
        self.assertEqual(r.add_missing_start(twice, "One"), twice)


class Lanes(unittest.TestCase):
    def test_hcm_flows_are_not_offered_finance_roles(self):
        roles_path = r.ROLES
        cat_path = r.REPO / "data" / "collected" / "catalog" / "wfs.yaml"
        if not roles_path.exists() or not cat_path.exists():
            self.skipTest("repo data not present")
        import yaml
        roles = yaml.safe_load(roles_path.read_text(encoding="utf-8"))["roles"]
        cat = yaml.safe_load(cat_path.read_bytes().decode("utf-8"))
        sub = r.pillar_lanes({"pillar": "HCM"}, roles, cat)
        self.assertIn("HR_APP_ADMIN", sub)          # the catalog's own proposed role
        self.assertNotIn("AP_MGR", sub)
        self.assertNotIn("SYS_FIN", sub)
        self.assertLess(len(sub), len(roles))

    def test_lane_pool_gives_hcm_a_short_list_and_payroll_modules_extras(self):
        if not r.LANE_POOLS.exists():
            self.skipTest("lane pools not present")
        import yaml
        roles = yaml.safe_load(r.ROLES.read_text(encoding="utf-8"))["roles"]
        cat = {"areas": [{"processes": [{"primary_role": "HR_APP_ADMIN"}]}]}
        wfs = r.pillar_lanes({"pillar": "HCM", "module": "WFS"}, roles, cat)
        for finance in ("AP_MGR", "SYS_FIN", "CASH_MGR", "PAY_PROC"):
            self.assertNotIn(finance, wfs)
        for needed in ("HR_APP_ADMIN", "EMPLOYEE", "LINE_MGR", "SYS_HCM"):
            self.assertIn(needed, wfs)
        opi = r.pillar_lanes({"pillar": "HCM", "module": "OPI"}, roles, cat)
        self.assertIn("PAY_PROC", opi)

    def test_proposed_role_is_in_the_prompt(self):
        msgs = r.build_messages("x", "y", TASK, dict(L3, proposed_role="HR_APP_ADMIN"), "s", None, None)
        self.assertIn("Proposed main role for this process: HR_APP_ADMIN", msgs[1]["content"])
        msgs = r.build_messages("x", "y", TASK, L3, "s", None, None)
        self.assertNotIn("Proposed main role", msgs[1]["content"])

    def test_rules_cover_independent_tasks_reference_sections_and_note_wording(self):
        self.assertIn("Which task?", r.RULES)
        self.assertIn("reference table", r.RULES)
        self.assertIn('Never mention yourself', r.RULES)


class Drafting(unittest.TestCase):
    def run_draft(self, replies):
        calls = []

        def fake_chat(base, model, messages, lanes, use_schema, max_tokens, timeout):
            calls.append(messages)
            reply = replies[len(calls) - 1]
            if isinstance(reply, Exception):
                raise reply
            return reply if isinstance(reply, str) else json.dumps(reply)

        a = SimpleNamespace(chat=fake_chat, base="b", model="m", no_schema=False, max_tokens=100, timeout=1)
        out = r.draft_l3(a, TASK, L3, "src", r.role_list(ROLES), "ex", sorted(ROLES), ROLES, set(), io.StringIO())
        return out, calls

    def test_good_first_time(self):
        (outcome, body), calls = self.run_draft([GOOD])
        self.assertEqual(outcome, "ok")
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(body["steps"]), 4)

    def test_invalid_then_fixed_on_retry_with_errors_fed_back(self):
        (outcome, body), calls = self.run_draft([BAD, GOOD])
        self.assertEqual(outcome, "ok")
        self.assertEqual(len(calls), 2)
        self.assertIn("label", calls[1][-1]["content"])

    def test_invalid_three_times_is_rejected_with_reason(self):
        (outcome, body), calls = self.run_draft([BAD, BAD, BAD])
        self.assertTrue(outcome.startswith("rejected"))
        self.assertIsNone(body)
        self.assertEqual(len(calls), 3)

    def test_garbage_then_good(self):
        (outcome, _), calls = self.run_draft(["sorry, no JSON", GOOD])
        self.assertEqual(outcome, "ok")

    def test_skip_is_passed_through(self):
        (outcome, body), _ = self.run_draft([{"status": "skip", "reason": "feature list"}])
        self.assertEqual((outcome, body["reason"]), ("skip", "feature list"))

    def test_server_down_is_an_error_not_a_crash(self):
        (outcome, body), calls = self.run_draft([urllib.error.URLError("refused")])
        self.assertTrue(outcome.startswith("error"))
        self.assertEqual(len(calls), 1)

    def test_cut_off_reply_is_retried_once_asking_for_a_shorter_flow(self):
        (outcome, body), calls = self.run_draft([r.ReplyTruncated("cut off"), GOOD])
        self.assertEqual(outcome, "ok")
        self.assertEqual(len(calls), 2)
        self.assertIn("at most 10 steps", calls[1][-1]["content"])

    def test_cut_off_three_times_is_an_error(self):
        (outcome, body), calls = self.run_draft([r.ReplyTruncated("cut off")] * 3)
        self.assertTrue(outcome.startswith("error: cut off"))
        self.assertIsNone(body)
        self.assertEqual(len(calls), 3)

    def test_notes_that_talk_about_the_model_are_sent_back(self):
        chatty = json.loads(json.dumps(GOOD))
        chatty["notes"] = "The model represents only the explicit procedure."
        (outcome, body), calls = self.run_draft([chatty, GOOD])
        self.assertEqual(outcome, "ok")
        self.assertEqual(len(calls), 2)
        self.assertIn("the model", calls[1][-1]["content"].lower())

    def test_end_event_next_is_repaired_not_rejected(self):
        sloppy = json.loads(json.dumps(GOOD))
        sloppy["steps"][-1]["next"] = []
        (outcome, body), calls = self.run_draft([sloppy])
        self.assertEqual(outcome, "ok")
        self.assertEqual(len(calls), 1)
        self.assertNotIn("next", body["steps"][-1])

    def test_no_think_switch_is_sent_by_default_and_can_be_turned_off(self):
        seen = []

        def fake_chat(base, model, messages, lanes, use_schema, max_tokens, timeout):
            seen.append(messages[0]["content"])
            return json.dumps(GOOD)

        for flag, expect in ((None, True), (False, False)):
            a = SimpleNamespace(chat=fake_chat, base="b", model="m", no_schema=False, max_tokens=100, timeout=1)
            if flag is not None:
                a.no_think = flag
            r.draft_l3(a, TASK, L3, "src", r.role_list(ROLES), "ex", sorted(ROLES), ROLES, set(), io.StringIO())
            self.assertEqual(seen[-1].startswith("/no_think"), expect)

    def test_a_reply_that_validates_would_also_pass_the_merge_tool(self):
        (outcome, body), _ = self.run_draft([GOOD])
        self.assertEqual(mg.validate_steps(body["steps"], set(ROLES), set()), [])


if __name__ == "__main__":
    unittest.main()
