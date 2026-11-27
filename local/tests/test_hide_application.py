"""Hiding an application on one site (site_visibility.yaml hidden_in and redact, local/viewer/visibility.py). The checks of the
Hub's static export are in test_hide_application_hub.py (REX / BPH split)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(TESTS.parent / "viewer"))

from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()
import app_overview  # noqa: E402
from visibility import Visibility  # noqa: E402
from hide_fixture import PILLARS  # noqa: E402

ROLES = {"roles": {
    "CLERK": {"name": "Clerk", "kind": "role"},
    "SYS_B": {"name": "Bee", "kind": "system"},
    "B_USER": {"name": "BeeCorp user", "kind": "role"},
}}


def catalog(module_id: str, name: str, notes: str = "", steps=None, role: str = "CLERK") -> dict:
    proc = {"id": f"{module_id}-ONE-01", "name": f"{name} process", "node_type": "process", "primary_role": role,
            "notes": notes}
    if steps:
        proc["steps"] = steps
    return {"guide": {"id": module_id, "name": name, "title": name, "url": "https://example.com/guide"},
            "areas": [{"id": f"{module_id}-ONE", "name": f"{name} area", "processes": [proc]}]}


CROSS_STEPS = [
    {"id": "S01", "name": "Start", "type": "startEvent", "lane": "CLERK", "page": 1, "next": ["S02"]},
    {"id": "S02", "name": "Send the fees to Bee", "type": "serviceTask", "lane": "SYS_B", "page": 1,
     "notes": "BeeCorp posts the journal.", "next": ["S03"]},
    {"id": "S03", "name": "End", "type": "endEvent", "lane": "B_USER", "page": 1},
]


def make_fixture(root: Path) -> Path:
    (root / "catalog").mkdir(parents=True)
    (root / "roles.yaml").write_text(yaml.safe_dump(ROLES), encoding="utf-8")
    cats = {"AAA": catalog("AAA", "Alpha ledger"),
            "BZZ": catalog("BZZ", "Bee permits", notes="All about BeeCorp."),
            "XAP-T": catalog("XAP-T", "Alpha and Bee close",
                             notes="Proposal: BeeCorp sends fees to Alpha. A Beehive is not a term.", steps=CROSS_STEPS)}
    for mid, cat in cats.items():
        (root / "catalog" / f"{mid.lower()}.yaml").write_text(yaml.safe_dump(cat, sort_keys=False), encoding="utf-8")
    (root / "discovery.yaml").write_text(yaml.safe_dump({
        "roles": "roles.yaml", "catalogs": [{"catalog": f"catalog/{m.lower()}.yaml"} for m in cats]}), encoding="utf-8")
    pillars = root / "pillars.yaml"
    pillars.write_text(yaml.safe_dump(PILLARS, sort_keys=False), encoding="utf-8")
    return pillars


def tree_modules(tree: dict) -> set:
    return {m["id"] for app in tree["applications"] for p in app["pillars"] for m in p["modules"]}


class IndexTests(unittest.TestCase):
    def index(self, site: str):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        pillars = make_fixture(root)
        idx = server.CatalogIndex(root, site=site, pillars=pillars)
        idx.reload()
        mine = ("aaa.yaml", "bbb.yaml", "xap-t.yaml", "pillars.yaml", "applications.yaml")
        self.assertEqual([e for e in idx.errors if e.startswith(mine)], [])
        return idx

    def test_lite_leaves_the_hidden_module_out_of_the_tree(self):
        idx = self.index("lite")
        tree = idx.public_tree(False)
        self.assertNotIn("BZZ", tree_modules(tree))
        self.assertNotIn("B", [a["id"] for a in tree["applications"]])
        self.assertEqual(tree_modules(tree), {"AAA", "XAP-T"})
        self.assertIsNone(idx.process("BZZ-ONE-01", False))
        self.assertEqual(idx.visibility.hidden_apps, {"B"})
        self.assertEqual(idx.visibility.hidden_modules, {"BZZ"})

    def test_the_cross_application_process_stays_with_the_name_redacted(self):
        idx = self.index("lite")
        detail = idx.process("XAP-T-ONE-01", False)
        self.assertIsNotNone(detail)
        self.assertIn("Other system sends fees", detail["notes"])
        self.assertIn("Beehive", detail["notes"])
        step = next(s for s in detail["steps"] if s["id"] == "S02")
        self.assertEqual(step["notes"], "Other system posts the journal.")
        self.assertEqual(step["name"], "Send the fees to Other system")
        # The SYS_B lane is printed as the neutral label in the flow; B_USER (not in lanes) keeps its redacted name.
        self.assertIn("Other system", detail["mermaid"])
        self.assertIn("Other system user", detail["mermaid"])
        text = json.dumps([detail, idx.public_tree(False), idx.public_roles(False)])
        self.assertEqual(Visibility.from_pillars(PILLARS, "lite").find_terms(text), [])
        names = [p["name"] for p in detail["participants"]]
        self.assertIn("Other system user", names)

    def test_application_notes_and_pillar_names_are_redacted(self):
        idx = self.index("lite")
        x = next(a for a in idx.public_tree(False)["applications"] if a["id"] == "X")
        self.assertEqual(x["note"], "Flows between Alpha and Other system.")
        self.assertEqual(x["pillars"][0]["name"], "Alpha to Other system")

    def test_lane_label(self):
        vis = Visibility.from_pillars(PILLARS, "lite")
        self.assertEqual(vis.lane_label("SYS_B", "Anything"), "Other system")
        self.assertEqual(vis.lane_label("B_USER", "BeeCorp user"), "Other system user")
        self.assertEqual(vis.lane_label("CLERK", "Clerk"), "Clerk")

    def test_full_hides_nothing(self):
        idx = self.index("full")
        tree = idx.public_tree(False)
        self.assertEqual(tree_modules(tree), {"AAA", "BZZ", "XAP-T"})
        self.assertIn("BeeCorp sends", idx.process("XAP-T-ONE-01", False)["notes"])
        self.assertFalse(idx.visibility.active)

    def test_local_applies_only_when_hidden_in_lists_local(self):
        idx = self.index("local")
        self.assertIn("BZZ", tree_modules(idx.public_tree(False)))


class RedactTests(unittest.TestCase):
    def setUp(self):
        self.vis = Visibility.from_pillars(PILLARS, "lite")

    def test_whole_word_and_case_insensitive(self):
        self.assertEqual(self.vis.redact("bee and BEE"), "Other system and Other system")
        self.assertEqual(self.vis.redact("A Beehive and Bees"), "A Beehive and Bees")

    def test_names_label_spots_a_redacted_path(self):
        self.assertTrue(self.vis.names_label(self.vis.redact("docs/Bee_Scope.md")))
        self.assertFalse(self.vis.names_label("docs/Close.md"))

    def test_longest_term_first(self):
        self.assertEqual(self.vis.redact("BeeCorp"), "Other system")
        self.assertEqual(self.vis.terms, ["BeeCorp", "Bee"])

    def test_identifiers_keep_an_identifier_form(self):
        self.assertEqual(self.vis.redact("SYS_B lane SYS_BEE"), "Other_system lane SYS_Other_system")

    def test_multi_word_terms(self):
        vis = Visibility.from_pillars({"applications": [{"id": "P", "name": "P", "hidden_in": ["lite"], "redact": {
            "terms": ["POSSE", "POSSE PLS", "Computronix"], "as": "Permitting system"}}]}, "lite")
        self.assertEqual(vis.redact("Computronix POSSE  PLS and POSSE"), "Permitting system Permitting system and Permitting system")

    def test_bad_site_and_label(self):
        with self.assertRaises(ValueError):
            Visibility.from_pillars(PILLARS, "web")
        with self.assertRaises(ValueError):
            Visibility.from_pillars({"applications": [{"id": "P", "name": "P", "hidden_in": ["lite"],
                                                       "redact": {"terms": ["P"], "as": "<b>"}}]}, "lite")

    def test_the_real_rules_hide_what_site_visibility_yaml_lists(self):
        # Owner 2026-11-21: the WordPress site publishes every application (its admin page decides what is shown), so
        # hidden_in is empty today; the count follows the file rather than a number.
        rules = yaml.safe_load((TESTS.parent / "viewer" / "site_visibility.yaml").read_text(encoding="utf-8"))
        for site in ("local", "full", "lite"):
            listed = {a for a, r in rules["applications"].items() if site in ((r or {}).get("hidden_in") or [])}
            vis = Visibility.load(site)
            self.assertEqual(vis.hidden_apps, listed, site)
            self.assertEqual(vis.active, bool(listed), site)
        self.assertIn("redact", rules["applications"]["POSSE"])   # kept so build-time hiding is one command away

    def test_the_real_redact_rules_hide_posse_on_lite(self):
        from posse_hidden import posse_hidden_lite
        lite = posse_hidden_lite()
        self.assertIn("POSSE", lite.hidden_apps)
        self.assertIn("POS-PLS", lite.hidden_modules)
        self.assertEqual(lite.redact("POSSE PLS by Computronix for SYS_POSSE"),
                         "Permitting system by Permitting system for Permitting_system")
        self.assertEqual(lite.guard_hits("they possess it"), [])


class LeakGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        self.vis = Visibility.from_pillars(PILLARS, "lite")

    def test_fails_on_an_html_file(self):
        (self.site / "page.html").write_text("<p>Run by BeeCorp</p>", encoding="utf-8")
        self.assertEqual(self.vis.find_leaks(self.site), [("page.html", "BeeCorp")])
        self.assertTrue(self.vis.check_site(self.site))

    def test_fails_inside_an_xlsx(self):
        import openpyxl
        book = openpyxl.Workbook()
        book.active["A1"] = "Fees from BeeCorp"
        book.save(self.site / "ERP_TST_fit_gap.xlsx")
        self.assertEqual(self.vis.find_leaks(self.site), [("ERP_TST_fit_gap.xlsx", "BeeCorp")])
        self.assertFalse(self.vis.publishable(self.site / "ERP_TST_fit_gap.xlsx"))

    def test_fails_on_a_file_name(self):
        (self.site / "documents").mkdir()
        (self.site / "documents" / "Bee_Scope.html").write_text("clean", encoding="utf-8")
        self.assertEqual(self.vis.find_leaks(self.site), [("documents/Bee_Scope.html", "Bee")])

    def test_passes_on_clean_files(self):
        import openpyxl
        (self.site / "page.html").write_text("<p>A Beehive, run by Other system</p>", encoding="utf-8")
        (self.site / "data.json").write_text('{"lane": "Other_system"}', encoding="utf-8")
        book = openpyxl.Workbook()
        book.active["A1"] = "Fees from Other system"
        book.save(self.site / "clean.xlsx")
        self.assertEqual(self.vis.find_leaks(self.site), [])
        self.assertTrue(self.vis.publishable(self.site / "clean.xlsx"))

    def test_nothing_to_check_when_nothing_is_hidden(self):
        (self.site / "page.html").write_text("BeeCorp", encoding="utf-8")
        self.assertEqual(Visibility.from_pillars(PILLARS, "full").find_leaks(self.site), [])

    def test_command_line_exit_code(self):
        import visibility
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pillars = Path(tmp.name) / "pillars.yaml"
        pillars.write_text(yaml.safe_dump(PILLARS), encoding="utf-8")
        (self.site / "page.html").write_text("BeeCorp", encoding="utf-8")
        self.assertEqual(visibility.main(["--site", "lite", "--pillars", str(pillars), str(self.site)]), 1)
        (self.site / "page.html").write_text("clean", encoding="utf-8")
        self.assertEqual(visibility.main(["--site", "lite", "--pillars", str(pillars), str(self.site)]), 0)


class OverviewTests(unittest.TestCase):
    CONFIG = {"nodes": {"A": {"label": "Alpha", "x": 100, "y": 100}, "B": {"label": "Bee", "x": 500, "y": 500},
                        "OIC": {"x": 300, "y": 300}, "AIS": {"x": 600, "y": 300}},
              "hubs": [{"id": "OIC", "name": "Hub one", "services": []}, {"id": "AIS", "name": "Hub two", "services": []}],
              "connections": [{"from": "B", "to": "A", "via": "OIC", "what": "BeeCorp journals", "catalog": "XAP-T"},
                              {"from": "B", "to": "A", "via": "OIC", "what": "Bee-only flow", "catalog": "BZZ"}]}

    def test_hidden_application_and_its_connections_are_left_out(self):
        vis = Visibility.from_pillars(PILLARS, "lite")
        payload = app_overview.app_overview_payload(PILLARS["applications"], [], config=self.CONFIG, visibility=vis)
        self.assertNotIn("B", payload["applications"])
        self.assertEqual(payload["connections"], [])
        self.assertNotIn("Other system", json.dumps(payload))   # no neutral box carrying the redact label
        self.assertEqual(vis.find_terms(json.dumps(payload)), [])

    def test_full_draws_the_application(self):
        vis = Visibility.from_pillars(PILLARS, "full")
        payload = app_overview.app_overview_payload(PILLARS["applications"], [], config=self.CONFIG, visibility=vis)
        self.assertIn("B", payload["applications"])
        self.assertEqual(len(payload["connections"]), 2)


HIDDEN_NO_REDACT = {"applications": [
    {"id": "CEE", "name": "Cee Systems", "hidden_in": ["lite"], "pillars": [{"id": "CP", "name": "C pillar", "modules": ["CEE-MOD"]}]}]}


class ReviewFixTests(unittest.TestCase):
    """The fixes asked for by the review of the first version."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        self.vis = Visibility.from_pillars(PILLARS, "lite")

    def test_a_module_id_leak_is_caught_and_redacted(self):
        (self.site / "capabilities-data.js").write_text('modules: ["AAA", "BZZ"]', encoding="utf-8")
        self.assertEqual(self.vis.find_leaks(self.site), [("capabilities-data.js", "BZZ")])
        self.assertNotIn("BZZ", self.vis.redact("see BZZ-ONE-01"))

    def test_a_role_key_leak_is_caught(self):
        (self.site / "p.json").write_text('{"lane": "SYS_B"}', encoding="utf-8")
        self.assertEqual(self.vis.find_leaks(self.site), [("p.json", "SYS_B")])

    def test_guard_uses_substrings_with_an_allowlist(self):
        (self.site / "a.html").write_text("BeeCorps and a Beehive", encoding="utf-8")
        self.assertEqual(self.vis.find_leaks(self.site), [("a.html", "BeeCorp")])
        (self.site / "a.html").write_text("Bees and a Beehive", encoding="utf-8")
        self.assertEqual(self.vis.find_leaks(self.site), [("a.html", "Bee")])

    def test_a_hidden_app_with_no_redact_block_gets_default_terms(self):
        vis = Visibility.from_pillars(HIDDEN_NO_REDACT, "lite")
        self.assertIn("CEE", vis.guard_terms)
        self.assertIn("Cee Systems", vis.guard_terms)
        self.assertIn("CEE-MOD", vis.guard_terms)
        self.assertEqual(vis.redact("Run by Cee Systems"), "Run by Other system")
        (self.site / "a.html").write_text("Cee Systems", encoding="utf-8")
        self.assertTrue(vis.find_leaks(self.site))

    def test_an_unreadable_file_fails(self):
        (self.site / "bad.json").write_bytes(b"\xff\xfe\x00")   # a UTF-16 BOM, then half a character
        leaks = self.vis.find_leaks(self.site)
        self.assertEqual(leaks[0][0], "bad.json")
        self.assertIn("unreadable", leaks[0][1])

    def test_an_unknown_file_type_fails_and_images_pass(self):
        (self.site / "x.dat").write_bytes(b"anything")
        (self.site / "x.png").write_bytes(b"\x89PNG")
        self.assertEqual([rel for rel, _t in self.vis.find_leaks(self.site)], ["x.dat"])

    def test_cp1252_text_is_checked_and_redacted_in_its_encoding(self):
        vis = Visibility.from_pillars({"applications": [{"id": "POSSE", "name": "POSSE", "hidden_in": ["lite"], "redact": {
            "terms": ["POSSE"], "as": "Permitting system"}}]}, "lite")
        data = "POSSE fee café".encode("cp1252")
        self.assertEqual(len(data), 14)
        (self.site / "fees.csv").write_bytes(data)
        self.assertTrue(vis.check_site(self.site))
        self.assertEqual(vis.redact_tree(self.site), ["fees.csv"])
        self.assertEqual((self.site / "fees.csv").read_bytes(), "Permitting system fee café".encode("cp1252"))
        self.assertEqual(vis.check_site(self.site), [])

    def test_utf16_text_is_checked(self):
        (self.site / "u.txt").write_bytes("BeeCorp".encode("utf-16"))
        self.assertIn(("u.txt", "BeeCorp"), self.vis.find_leaks(self.site))

    def test_pdf_is_name_checked_only_and_logged(self):
        (self.site / "guide.pdf").write_bytes(b"%PDF BeeCorp")
        self.assertEqual(self.vis.find_leaks(self.site), [])
        self.assertEqual(self.vis.name_checked, ["guide.pdf"])

    def test_labels_with_quotes_are_rejected(self):
        with self.assertRaises(ValueError):
            Visibility.from_pillars({"applications": [{"id": "P", "name": "P", "hidden_in": ["lite"],
                                                       "redact": {"terms": ["Pee"], "as": "O'Brien"}}]}, "lite")

    def test_keys_that_redact_to_the_same_label_are_merged(self):
        self.assertEqual(self.vis.redact_value({"Bee": [1], "BeeCorp": [2], "x": 1}), {"Other system": [1, 2], "x": 1})
        with self.assertRaises(ValueError):
            self.vis.redact_value({"Bee": 1, "BeeCorp": 2})

    def test_two_lanes_get_distinct_identifiers(self):
        vis = Visibility.from_pillars({"applications": [{"id": "P", "name": "P", "hidden_in": ["lite"], "redact": {
            "terms": ["POSSE"], "as": "Permitting system", "lanes": ["SYS_POSSE", "POSSE_USER"]}}]}, "lite")
        a, b = vis.redact("SYS_POSSE"), vis.redact("POSSE_USER")
        self.assertNotEqual(a, b)
        self.assertEqual(vis.guard_hits(a + " " + b), [])


class OfficeRedactionTests(unittest.TestCase):
    def test_roles_row_removed_text_redacted_and_file_still_opens(self):
        import openpyxl
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src, dst = Path(tmp.name) / "fit_gap.xlsx", Path(tmp.name) / "out" / "fit_gap.xlsx"
        book = openpyxl.Workbook()
        book.active.title = "Process Catalog"
        book.active.append(["XAP-T-ONE-01", "Fees from BeeCorp"])
        book.active["C1"] = "Scope"
        book.active["C1"].hyperlink = "docs/Bee_Scope.md"
        roles = book.create_sheet("Roles")
        roles.append(["Key", "Name", "Note"])
        roles.append(["CLERK", "Clerk", ""])
        roles.append(["SYS_B", "Bee", "BeeCorp platform"])
        book.save(src)
        vis = Visibility.from_pillars(PILLARS, "lite")
        self.assertTrue(vis.copy_out(src, dst, "fit_gap.xlsx"))
        out = openpyxl.load_workbook(dst)
        self.assertEqual([r[0] for r in out["Roles"].iter_rows(values_only=True)], ["Key", "CLERK"])
        self.assertEqual(out["Process Catalog"]["B1"].value, "Fees from Other system")
        self.assertIsNone(out["Process Catalog"]["C1"].hyperlink)
        self.assertEqual(vis.find_leaks(dst.parent), [])
        self.assertEqual(vis.omitted, [])

    def test_an_unreadable_office_file_is_omitted(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src, dst = Path(tmp.name) / "deck.pptx", Path(tmp.name) / "out" / "deck.pptx"
        src.write_text("not a zip", encoding="utf-8")
        vis = Visibility.from_pillars(PILLARS, "lite")
        self.assertFalse(vis.copy_out(src, dst, "deck.pptx"))
        self.assertFalse(dst.exists())
        self.assertEqual(len(vis.omitted), 1)


def make_docx(path: Path, body: str) -> None:
    import zipfile
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/'
                                          'package/2006/content-types"/>')
        z.writestr("word/document.xml", body)


SPLIT = ('<?xml version="1.0"?><w:document xmlns:w="w"><w:body><w:p><w:r><w:t>Fees from Bee</w:t></w:r>'
         '<w:r><w:t>Corp&amp;Co</w:t></w:r></w:p></w:body></w:document>')


class SplitRunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.vis = Visibility.from_pillars(PILLARS, "lite")

    def test_a_term_split_across_runs_fails_the_guard(self):
        make_docx(self.base / "doc.docx", SPLIT.replace("Fees from Bee", "Fees from Bi").replace("Corp", "Corp"))
        self.assertEqual(self.vis.find_leaks(self.base), [])          # "Bi" + "Corp": nothing
        make_docx(self.base / "doc.docx", SPLIT)
        self.assertIn(("doc.docx", "BeeCorp"), self.vis.find_leaks(self.base))

    def test_a_split_term_is_omitted_on_publication(self):
        make_docx(self.base / "doc.docx", SPLIT.replace("Fees from Bee", "Fees from Bi").replace("<w:t>Corp", "<w:t>BeeC</w:t>"
                                                                                               "</w:r><w:r><w:t>orp"))
        out = self.base / "out" / "doc.docx"
        self.assertFalse(self.vis.copy_out(self.base / "doc.docx", out, "doc.docx"))
        self.assertFalse(out.exists())
        self.assertIn("BeeCorp", self.vis.omitted[0])

    def test_an_xml_part_that_does_not_parse_is_omitted(self):
        make_docx(self.base / "bad.docx", "<w:document><w:body>clean</w:document>")
        out = self.base / "out" / "bad.docx"
        self.assertFalse(self.vis.copy_out(self.base / "bad.docx", out, "bad.docx"))
        self.assertFalse(out.exists())
        self.assertIn("not valid XML", self.vis.omitted[0])


if __name__ == "__main__":
    unittest.main()
