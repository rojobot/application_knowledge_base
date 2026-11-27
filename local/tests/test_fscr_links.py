"""Oracle setup tasks (FSCR) linked to Hub processes (BACKLOG OCP-04), REX half: the matcher, hand-reviewed links and the
snapshot builder. Uses small in-memory catalogs, so it never reads the FSCR clone."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import fscr_links  # noqa: E402


def index_of(catalogs: dict) -> fscr_links.CatalogIndex:
    """A CatalogIndex over {catalog: [(L3, name, [(step, name)], notes)]} instead of the YAML files."""
    index = fscr_links.CatalogIndex(folder=Path("unused"))
    for catalog, procs in catalogs.items():
        index.cache[catalog] = [(pid, fscr_links.padded(name), [(sid, fscr_links.padded(s)) for sid, s in steps],
                                 fscr_links.padded(notes)) for pid, name, steps, notes in procs]
    return index


INDEX = index_of({
    "GHR": [
        ("GHR-ORG-01", "Departments", [("S01", "Create the department"), ("S02", "Assign a manager")], ""),
        ("GHR-ORG-02", "Manage Grade Ladders", [("S01", "Define grade steps")], "Grade rates come from the grade ladder"),
        ("GHR-ORG-03", "Locations and their addresses", [("S01", "Enter the address")], ""),
    ],
    "PYC": [
        ("PYC-ELE-01", "Earnings elements", [("S01", "Create the element"), ("S02", "Review the element")], ""),
        ("PYC-ELE-02", "Deduction elements", [("S01", "Create the element")], ""),
    ],
})

OFFERINGS = {"ORA_GLOBAL_HUMAN_RESOURCES": {"name": "Global Human Resources", "catalogs": ["GHR"], "areas": {}}}


class WordTests(unittest.TestCase):
    def test_core_drops_the_leading_verb_and_plural(self):
        self.assertEqual(fscr_links.core("Manage Departments"), " department ")
        self.assertEqual(fscr_links.core("Define Grade Ladders"), " grade ladder ")

    def test_double_s_is_not_a_plural(self):
        self.assertEqual(fscr_links.words("Class address"), ["class", "address"])


class MatchTests(unittest.TestCase):
    def test_exact_process_name_is_linked(self):
        self.assertEqual(fscr_links.match("Manage Departments", ["GHR"], INDEX), (["GHR-ORG-01"], "process", "linked"))

    def test_whole_name_with_verb_matches_a_process(self):
        self.assertEqual(fscr_links.match("Manage Grade Ladders", ["GHR"], INDEX)[2], "linked")

    def test_one_step_hit_is_linked(self):
        self.assertEqual(fscr_links.match("Assign Manager", ["GHR"], INDEX), (["GHR-ORG-01/S02"], "step", "linked"))

    def test_generic_one_word_name_with_many_steps_is_proposed(self):
        links, kind, status = fscr_links.match("Manage Elements", ["PYC"], INDEX)
        self.assertEqual((kind, status), ("step", "proposed"))
        self.assertEqual(len(links), 3)

    def test_name_contained_in_a_process_name_is_proposed(self):
        self.assertEqual(fscr_links.match("Manage Locations", ["GHR"], INDEX), (["GHR-ORG-03"], "name", "proposed"))

    def test_notes_match_is_proposed(self):
        self.assertEqual(fscr_links.match("Grade Rates", ["GHR"], INDEX), (["GHR-ORG-02"], "notes", "proposed"))

    def test_no_match_is_unlinked_and_no_catalog_is_a_gap(self):
        self.assertEqual(fscr_links.match("Manage Pulse Surveys", ["GHR"], INDEX), ([], "", "unlinked"))
        self.assertEqual(fscr_links.match("Manage Departments", [], INDEX), ([], "", "gap"))

    def test_links_are_capped(self):
        many = index_of({"X": [(f"X-A-{i:02d}", "Things", [(f"S{j:02d}", "Widget") for j in range(1, 4)], "")
                               for i in range(1, 5)]})
        self.assertEqual(len(fscr_links.match("Manage Widgets", ["X"], many)[0]), fscr_links.MAX_LINKS)


def project_dir(tasks: list) -> Path:
    root = Path(tempfile.mkdtemp()) / "test-project"
    path = root / fscr_links.SEQUENCE
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"setup_task_sequence": tasks}), encoding="utf-8")
    return root


def task(code, name, area="Workforce Structures"):
    return {"offering": "Global Human Resources", "offering_short_code": "GHR", "functional_area": area,
            "task_list_item_id": code + "_1", "task_code": code, "task_name": name, "phase": "Phase 1", "sequence": 1}


class BuildLinksTests(unittest.TestCase):
    def test_reviewed_link_wins_over_the_matcher(self):
        folder = project_dir([task("PER_DEPT", "Manage Departments"), task("PER_LOC", "Manage Locations")])
        reviewed = {"PER_LOC": {"links": ["GHR-ORG-03/S01"], "note": "checked"}}
        doc = fscr_links.build_links(folder, OFFERINGS, INDEX, reviewed)
        by_code = {t["code"]: t for t in doc["tasks"]}
        self.assertEqual((by_code["PER_DEPT"]["status"], by_code["PER_DEPT"]["links"]), ("linked", ["GHR-ORG-01"]))
        self.assertEqual((by_code["PER_LOC"]["status"], by_code["PER_LOC"]["links"]), ("reviewed", ["GHR-ORG-03/S01"]))
        self.assertEqual(doc["counts"]["linked"] + doc["counts"]["reviewed"], 2)
        self.assertEqual(doc["project"], "test-project")

    def test_common_setup_is_marked_unless_a_process_has_its_name(self):
        folder = project_dir([task("L1", "Manage Person Lookups"), task("L2", "Manage Departments")])
        doc = fscr_links.build_links(folder, OFFERINGS, INDEX, {})
        self.assertEqual([t["status"] for t in doc["tasks"]], ["common", "linked"])

    def test_other_catalogs_are_tried_when_the_own_ones_find_nothing(self):
        offerings = dict(OFFERINGS, ORA_PAYROLL={"name": "Global Payroll", "catalogs": ["PYC"], "areas": {}})
        folder = project_dir([dict(task("D1", "Manage Departments"), offering="Global Payroll")])
        t = fscr_links.build_links(folder, offerings, INDEX, {})["tasks"][0]
        self.assertEqual((t["status"], t["match"], t["links"]), ("linked", "other process", ["GHR-ORG-01"]))

    def test_a_task_code_takes_its_best_result_everywhere(self):
        index = index_of({"GHR": INDEX.cache["GHR"], "PYC": INDEX.cache["PYC"]})
        offerings = dict(OFFERINGS, ORA_PAYROLL={"name": "Global Payroll", "catalogs": ["PYC"], "areas": {}})
        folder = project_dir([dict(task("G1", "Grade Rates"), offering="Global Payroll"), task("G1", "Grade Rates")])
        tasks = fscr_links.build_links(folder, offerings, index, {})["tasks"]
        self.assertEqual({t["status"] for t in tasks}, {"proposed"})
        self.assertEqual(tasks[0]["links"], tasks[1]["links"])

    def test_unmapped_offering_is_a_gap(self):
        folder = project_dir([dict(task("X_1", "Manage Departments"), offering="HCM Communicate")])
        self.assertEqual(fscr_links.build_links(folder, OFFERINGS, INDEX, {})["tasks"][0]["status"], "gap")


class ReviewedTests(unittest.TestCase):
    def test_reviewed_file_parses(self):
        self.assertIsInstance(fscr_links.load_reviewed(), dict)


if __name__ == "__main__":
    unittest.main()
