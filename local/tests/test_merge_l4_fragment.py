"""merge_l4_fragment: validation, text-level insertion and the rexflow check."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

LOCAL = Path(__file__).resolve().parents[1]
REPO = LOCAL.parent
sys.path.insert(0, str(LOCAL / "generator"))

import merge_l4_fragment as m  # noqa: E402

ROLES = {"A_USER", "A_ADMIN"}

CATALOG = (
    "# header comment\r\n"
    "guide:\r\n"
    "  id: TST\r\n"
    "refs:\r\n"
    "  r1: {title: T, release: 26D, url: \"https://example.invalid\"}\r\n"
    "areas:\r\n"
    "  - id: TST-A\r\n"
    "    name: Area\r\n"
    "    processes:\r\n"
    "      - id: TST-A-01\r\n"
    "        name: One\r\n"
    "        page: 3\r\n"
    "        node_type: process\r\n"
    "        status: skeleton\r\n"
    "      - id: TST-A-02\r\n"
    "        name: Two\r\n"
    "        page: 4\r\n"
    "        node_type: process\r\n"
    "        status: skeleton\r\n"
    "        notes: existing note\r\n"
    "      - {id: TST-A-03, name: \"Three, flow\", page: 5, node_type: process,\r\n"
    "         primary_role: A_USER, relevance: standard}\r\n"
    "      - id: TST-A-04\r\n"
    "        name: Four\r\n"
    "        page: 6\r\n"
    "        node_type: process\r\n"
    "        status: l4-draft\r\n"
    "        steps:\r\n"
    "          - {id: S01, name: x, type: startEvent, lane: A_USER, page: 6, next: [E01]}\r\n"
    "          - {id: E01, name: y, type: endEvent, lane: A_USER, page: 6}\r\n"
)

GOOD = [
    {"id": "S01", "name": "Start", "type": "startEvent", "lane": "A_USER", "page": 3, "next": ["S02"]},
    {"id": "S02", "name": "Decide?", "type": "exclusiveGateway", "lane": "A_USER", "page": 3,
     "next": [{"to": "S03", "label": "Yes"}, {"to": "E01", "label": "No"}]},
    {"id": "S03", "name": "Do it, \"quoted\"", "type": "userTask", "lane": "A_ADMIN", "ref": "r1",
     "notes": "a note", "next": ["E01"]},
    {"id": "E01", "name": "End", "type": "endEvent", "lane": "A_USER", "page": 3},
]


def steps(**changes):
    out = [dict(s) for s in GOOD]
    for k, v in changes.items():
        sid, field = k.split("__")
        for s in out:
            if s["id"] == sid:
                if v is None:
                    s.pop(field, None)
                else:
                    s[field] = v
    return out


class ValidateSteps(unittest.TestCase):
    def errs(self, st):
        return m.validate_steps(st, ROLES, {"r1"})

    def test_good_flow_is_valid(self):
        self.assertEqual(self.errs(GOOD), [])

    def test_unknown_lane(self):
        self.assertTrue(any("lane" in e for e in self.errs(steps(S01__lane="NOPE"))))

    def test_missing_page_and_ref(self):
        self.assertTrue(any("page or ref" in e for e in self.errs(steps(S01__page=None))))

    def test_unknown_ref(self):
        self.assertTrue(any("ref" in e for e in self.errs(steps(S03__ref="zzz"))))

    def test_gateway_branch_needs_label(self):
        bad = steps(S02__next=[{"to": "S03", "label": "Yes"}, {"to": "E01", "label": ""}])
        self.assertTrue(any("label" in e for e in self.errs(bad)))

    def test_dangling_next(self):
        self.assertTrue(any("does not exist" in e for e in self.errs(steps(S01__next=["S99"]))))

    def test_unreachable_step(self):
        st = steps() + [{"id": "S09", "name": "Orphan", "type": "userTask", "lane": "A_USER", "page": 3,
                         "next": ["E01"]}]
        self.assertTrue(any("not reachable" in e for e in self.errs(st)))

    def test_needs_an_end_event(self):
        only_start = [dict(GOOD[0], next=["S01"])]
        self.assertTrue(any("endEvent" in e for e in self.errs(only_start)))

    def test_end_event_cannot_have_next(self):
        self.assertTrue(any("endEvent" in e for e in self.errs(steps(E01__next=["S01"]))))

    def test_bad_ids_and_page_types(self):
        self.assertTrue(self.errs(steps(S01__id="X1")))
        self.assertTrue(any("page" in e for e in self.errs(steps(S01__page="3"))))


class MergeText(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.cat = self.tmp / "tst.yaml"
        self.cat.write_bytes(CATALOG.encode("utf-8"))
        self.roles = self.tmp / "roles.yaml"
        self.roles.write_text(yaml.safe_dump({"roles": {r: {"name": r} for r in ROLES}}), encoding="utf-8")
        self.frag = self.tmp / "frag.yaml"

    def run_merge(self, fragment, **kw):
        self.frag.write_text(yaml.safe_dump(fragment, sort_keys=False), encoding="utf-8")
        kw.setdefault("run_check", False)
        return m.merge(self.cat, self.frag, self.roles, **kw)

    def index(self):
        data = yaml.safe_load(self.cat.read_bytes().decode("utf-8"))
        return {p["id"]: p for a in data["areas"] for p in a["processes"]}

    def test_block_entry_gets_steps_status_and_keeps_crlf(self):
        res, code = self.run_merge({"TST-A-01": {"status": "ok", "steps": GOOD}})
        self.assertEqual(code, 0, res)
        raw = self.cat.read_bytes().decode("utf-8")
        self.assertNotIn("\n", raw.replace("\r\n", ""))
        e = self.index()["TST-A-01"]
        self.assertEqual(e["status"], "l4-draft")
        self.assertEqual([s["id"] for s in e["steps"]], ["S01", "S02", "S03", "E01"])
        self.assertEqual(e["steps"][2]["name"], 'Do it, "quoted"')
        self.assertEqual(e["steps"][1]["next"][0], {"to": "S03", "label": "Yes"})
        self.assertTrue(raw.startswith("# header comment\r\n"))

    def test_flow_style_entry_is_converted_and_kept(self):
        res, code = self.run_merge({"TST-A-03": {"status": "ok", "steps": GOOD}})
        self.assertEqual(code, 0, res)
        e = self.index()["TST-A-03"]
        self.assertEqual(e["name"], "Three, flow")
        self.assertEqual(e["primary_role"], "A_USER")
        self.assertEqual(e["status"], "l4-draft")
        self.assertEqual(len(e["steps"]), 4)

    def test_other_entries_untouched(self):
        self.run_merge({"TST-A-01": {"status": "ok", "steps": GOOD}})
        idx = self.index()
        self.assertEqual(idx["TST-A-02"]["status"], "skeleton")
        self.assertNotIn("steps", idx["TST-A-02"])
        self.assertEqual(len(idx["TST-A-04"]["steps"]), 2)

    def test_existing_steps_are_never_overwritten(self):
        before = self.cat.read_bytes()
        res, code = self.run_merge({"TST-A-04": {"status": "ok", "steps": GOOD}})
        self.assertEqual(code, 3)
        self.assertIn("already has steps", res["rejected"][0]["errors"][0])
        self.assertEqual(self.cat.read_bytes(), before)

    def test_unknown_l3_is_rejected_and_good_one_still_merges(self):
        res, code = self.run_merge({"TST-A-01": {"status": "ok", "steps": GOOD},
                                    "TST-X-99": {"status": "ok", "steps": GOOD}})
        self.assertEqual(code, 3)
        self.assertEqual([x["id"] for x in res["merged"]], ["TST-A-01"])
        self.assertEqual(res["rejected"][0]["id"], "TST-X-99")

    def test_strict_merges_nothing_when_anything_is_rejected(self):
        before = self.cat.read_bytes()
        res, code = self.run_merge({"TST-A-01": {"status": "ok", "steps": GOOD},
                                    "TST-X-99": {"status": "ok", "steps": GOOD}}, strict=True)
        self.assertEqual(code, 3)
        self.assertEqual(self.cat.read_bytes(), before)

    def test_skip_needs_a_reason_and_leaves_a_note_but_no_steps(self):
        res, code = self.run_merge({"TST-A-01": {"status": "skip", "reason": "reference table."}})
        self.assertEqual(code, 0)
        self.assertEqual(res["skipped"][0]["id"], "TST-A-01")
        e = self.index()["TST-A-01"]
        self.assertNotIn("steps", e)
        self.assertEqual(e["status"], "skeleton")
        self.assertIn("No L4 flow built: reference table. Confirm at review.", e["notes"])
        self.assertEqual(e["node_type"], "process")                       # never changed automatically
        res, code = self.run_merge({"TST-A-02": {"status": "skip", "reason": "x"}})
        self.assertEqual(self.index()["TST-A-02"]["notes"], "existing note")
        res, code = self.run_merge({"TST-A-03": {"status": "skip"}})
        self.assertEqual(code, 3)

    def test_existing_notes_are_not_overwritten_new_notes_added(self):
        self.run_merge({"TST-A-02": {"status": "ok", "notes": "model note", "steps": GOOD},
                        "TST-A-01": {"status": "ok", "notes": "model note", "steps": GOOD}})
        idx = self.index()
        self.assertEqual(idx["TST-A-02"]["notes"], "existing note")
        self.assertEqual(idx["TST-A-01"]["notes"], "model note")

    def test_dry_run_writes_nothing_and_backup_is_made_on_write(self):
        before = self.cat.read_bytes()
        res, _ = self.run_merge({"TST-A-01": {"status": "ok", "steps": GOOD}}, dry_run=True)
        self.assertFalse(res["written"])
        self.assertEqual(self.cat.read_bytes(), before)
        res, _ = self.run_merge({"TST-A-01": {"status": "ok", "steps": GOOD}})
        self.assertTrue(res["written"])
        backups = list((self.tmp / ".backup").glob("tst_*.yaml"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), before)


class RealCatalogCheck(unittest.TestCase):
    """Runs the real rexflow --check on a copy of a small skeleton catalog."""

    def test_good_fragment_passes_check_and_bad_lane_is_rejected(self):
        src = REPO / "data" / "collected" / "catalog" / "wfs.yaml"
        roles = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
        if not src.exists() or not roles.exists():
            self.skipTest("wfs.yaml or roles not present")
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        cat = tmp / "wfs.yaml"
        shutil.copy2(src, cat)
        data = yaml.safe_load(cat.read_bytes().decode("utf-8"))
        todo = [p for a in data["areas"] for p in a.get("processes", [])
                if not p.get("steps") and p.get("node_type", "process") == "process"]
        if len(todo) < 2:
            self.skipTest("wfs.yaml has no unbuilt processes left; this test needs two")
        target, other = todo[0], todo[1]
        lane = target.get("primary_role") or "HR_APP_ADMIN"
        page = int(target["page"])
        flow = [
            {"id": "S01", "name": "Start", "type": "startEvent", "lane": lane, "page": page, "next": ["S02"]},
            {"id": "S02", "name": "Do the task", "type": "userTask", "lane": lane, "page": page, "next": ["E01"]},
            {"id": "E01", "name": "Done", "type": "endEvent", "lane": lane, "page": page},
        ]
        frag = tmp / "frag.yaml"
        frag.write_text(yaml.safe_dump({target["id"]: {"status": "ok", "steps": flow}}, sort_keys=False),
                        encoding="utf-8")
        res, code = m.merge(cat, frag, roles)
        self.assertEqual((code, res["check"]), (0, "ok"), res)
        self.assertTrue(res["written"])
        bad = [dict(s, lane="NO_SUCH_LANE") for s in flow]
        frag.write_text(yaml.safe_dump({other["id"]: {"status": "ok", "steps": bad}}, sort_keys=False),
                        encoding="utf-8")
        res, code = m.merge(cat, frag, roles)
        self.assertEqual(code, 3)
        self.assertFalse(res["written"])


if __name__ == "__main__":
    unittest.main()
