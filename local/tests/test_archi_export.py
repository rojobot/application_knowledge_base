"""ArchiMate export: pillar-prefixed file names and the Pillar / Application / Module / Primary Role /
In Scope attributes."""
import contextlib
import io
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))

import rexflow  # noqa: E402
import layout  # noqa: E402

NS = "{http://www.opengroup.org/xsd/archimate/3.0/}"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
CATALOG = REPO / "data" / "collected" / "catalog" / "pyc.yaml"
ROLES = REPO / "data" / "collected" / "roles" / "oracle_roles.yaml"
PROCESS_LEVEL = {"BusinessProcess", "BusinessEvent", "OrJunction", "AndJunction"}
NEW_ATTRIBUTES = ["Pillar", "Application", "Module", "Primary Role", "In Scope"]


def run_export(out, flags, *extra):
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        code = rexflow.main(["--catalog", str(CATALOG), "--roles", str(ROLES), "--out", str(out),
                             "--formats", "archimate", "--flags", str(flags), *extra])
    return code, buf.getvalue()


def read_model(path):
    """(property definition names, {element identifier: (xsi:type, {property name: value})})"""
    root = ET.parse(path).getroot()
    names = {d.get("identifier"): d.find(NS + "name").text for d in root.iter(NS + "propertyDefinition")}
    elements = {}
    for el in root.iter(NS + "element"):
        props = {names[p.get("propertyDefinitionRef")]: p.find(NS + "value").text
                 for p in el.iter(NS + "property")}
        elements[el.get("identifier")] = (el.get(XSI_TYPE), props)
    return names, elements


def roll_up(flags):
    return "Yes" if flags and all(flags) else ("No" if not any(flags) else "Partial")


class IdentifierScopeTests(unittest.TestCase):
    """Identifiers must not repeat across ArchiMate files, or an import into an existing Archi model aborts with
    'Found object with same id but different class'."""

    def test_no_identifier_is_shared_between_two_models(self):
        ids = []
        with tempfile.TemporaryDirectory() as td:
            for name in ("pyc", "ben"):
                cat = REPO / "data" / "collected" / "catalog" / f"{name}.yaml"
                with contextlib.redirect_stdout(io.StringIO()):
                    rexflow.main(["--catalog", str(cat), "--roles", str(ROLES), "--out", td,
                                  "--formats", "archimate", "--flags", str(Path(td) / "none.yaml")])
            for path in sorted((Path(td) / "archimate").rglob("*_archimate.xml")):
                root = ET.parse(path).getroot()
                ids.append({e.get("identifier") for e in root.iter() if e.get("identifier")
                            and not e.get("identifier").startswith("propid-")})
        self.assertEqual(len(ids), 2)
        self.assertEqual(ids[0] & ids[1], set())

    def test_relationship_and_actor_identifiers_carry_the_catalog_id(self):
        with tempfile.TemporaryDirectory() as td:
            run_export(td, Path(td) / "none.yaml")
            root = ET.parse(next((Path(td) / "archimate").rglob("*_archimate.xml"))).getroot()
            rels = [r.get("identifier") for r in root.iter(NS + "relationship")]
            self.assertTrue(rels and all(r.startswith("id-rel-PYC-") for r in rels))
            actors = [e.get("identifier") for e in root.iter(NS + "element") if e.get("identifier").startswith("id-PYC-actor-")]
            self.assertTrue(actors)


class LayoutTests(unittest.TestCase):
    def test_pillar_lookup(self):
        self.assertEqual(layout.pillar_of("GLG"), "ERP")
        self.assertEqual(layout.pillar_of("pyc"), "HCM")
        self.assertEqual(layout.pillar_of("PRO"), "SCM")
        self.assertEqual(layout.pillar_of("ISC"), "XCT")
        self.assertEqual(layout.pillar_of("ZZZ"), "UNASSIGNED")

    def test_archi_filename_is_prefixed_with_the_pillar(self):
        self.assertEqual(layout.archi_filename("GLG"), "OFC_ERP_GLG_archimate.xml")
        self.assertEqual(layout.archi_filename("pyc"), "OFC_HCM_PYC_archimate.xml")
        self.assertEqual(layout.archi_filename("zzz"), "OFC_UNASSIGNED_ZZZ_archimate.xml")
        self.assertEqual(layout.archi_filename("ATN-EAM"), "EAM_AMO_ATN-EAM_archimate.xml")
        self.assertEqual(layout.archi_dir("GLG").parts[-2:], ("output", "archimate"))
        self.assertEqual(layout.archi_dir("EVD").parts[-2:], ("output", "archimate"))

    def test_fitgap_visio_and_review_names_include_the_pillar(self):
        self.assertEqual(layout.module_filename("C2C", "fit_gap.xlsx"), "ERP_C2C_fit_gap.xlsx")
        self.assertEqual(layout.module_filename("pyc", "process_flows.vsdx"), "HCM_PYC_process_flows.vsdx")
        self.assertEqual(layout.module_filename("PRO", "review.md"), "SCM_PRO_review.md")
        self.assertEqual(layout.module_filename("zzz", "fit_gap.xlsx"), "UNASSIGNED_ZZZ_fit_gap.xlsx")

    def test_application_lookup_is_unchanged(self):
        self.assertEqual(layout.application_of("GLG"), "OFC")
        self.assertEqual(layout.application_of("ZZZ"), "OFC")


class ArchiExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rexflow.load(CATALOG, ROLES)
        procs = list(rexflow.iter_processes(cls.cat))
        cls.area, cls.flow = next((a, p) for a, p in procs if rexflow.is_process_flow(p))
        cls.other = next(p for _, p in procs if p["id"] != cls.flow["id"])
        cls.with_role = next(p for _, p in procs if p.get("primary_role"))
        cls.first_step = cls.flow["steps"][0]
        cls.second_step = cls.flow["steps"][1]

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name)
        self.flags = self.out / "process_flags.yaml"
        self.flags.write_text(yaml.safe_dump({
            "processes": {self.flow["id"]: {"in_scope": True, "admin_only": False}},
            "steps_out": [f"{self.flow['id']}/{self.first_step['id']}"],
        }), encoding="utf-8")

    def export(self):
        code, text = run_export(self.out, self.flags)
        self.assertEqual(code, 0, text)
        return text, layout.archi_dir("PYC", self.out) / "OFC_HCM_PYC_archimate.xml"

    def test_strategy_folder_carries_the_application_blurb(self):
        _, path = self.export()
        text = path.read_text(encoding="utf-8")
        self.assertIn("<label xml:lang=\"en\">Strategy</label>", text)
        self.assertIn("published about Oracle Fusion Cloud", text)
        self.assertNotIn("published about Octave EAM", text)

    def test_file_name_is_prefixed_with_the_pillar(self):
        _, path = self.export()
        self.assertTrue(path.is_file())
        self.assertFalse((layout.archi_dir("PYC", self.out) / "PYC_archimate.xml").exists())
        self.assertFalse((layout.module_dir("PYC", self.out) / "OFC_HCM_PYC_archimate.xml").exists())

    def test_new_property_definitions_keep_the_existing_ids(self):
        _, path = self.export()
        names, _ = read_model(path)
        self.assertEqual(names["propid-1"], "Catalog ID")
        self.assertEqual(names["propid-16"], "Notes")
        self.assertEqual([names[f"propid-{i}"] for i in range(17, 22)], NEW_ATTRIBUTES)
        self.assertIn("Source URL", names.values())  # the Source detail attributes are kept

    def test_process_elements_carry_pillar_application_and_module(self):
        _, path = self.export()
        _, elements = read_model(path)
        process_level = {k: v for k, v in elements.items() if v[0] in PROCESS_LEVEL}
        self.assertGreater(len(process_level), 10)
        for key, (_typ, props) in process_level.items():
            self.assertEqual((props.get("Pillar"), props.get("Application"), props.get("Module")),
                             ("HCM", "OFC", "PYC"), key)

    def test_actors_services_and_groupings_do_not_carry_the_new_attributes(self):
        _, path = self.export()
        _, elements = read_model(path)
        others = {k: v for k, v in elements.items() if v[0] not in PROCESS_LEVEL}
        self.assertTrue(others)
        for key, (_typ, props) in others.items():
            for name in NEW_ATTRIBUTES:
                self.assertNotIn(name, props, key)

    def test_primary_role_is_on_level_3_only(self):
        _, path = self.export()
        _, elements = read_model(path)
        role_name = self.cat["roles"][self.with_role["primary_role"]]["name"]
        self.assertEqual(elements[rexflow.Archi.eid(self.with_role["id"])][1]["Primary Role"], role_name)
        for key, (_typ, props) in elements.items():
            if props.get("Level") != "L3":
                self.assertNotIn("Primary Role", props, key)

    def test_in_scope_follows_the_viewer_flags(self):
        _, path = self.export()
        _, elements = read_model(path)
        eid = rexflow.Archi.eid

        def scope(key):
            return elements[eid(key)][1]["In Scope"]

        self.assertEqual(scope(self.flow["id"]), "Yes")
        self.assertEqual(scope(self.other["id"]), "No")
        self.assertEqual(scope(self.first_step["full_id"]), "No")  # listed in steps_out
        self.assertEqual(scope(self.second_step["full_id"]), "Yes")  # follows its process
        area_flags = [p["id"] == self.flow["id"] for p in self.area["processes"]]
        self.assertEqual(scope(self.area["id"]), roll_up(area_flags))
        all_flags = [p["id"] == self.flow["id"] for _, p in rexflow.iter_processes(self.cat)]
        self.assertEqual(scope(self.cat["guide"]["id"]), roll_up(all_flags))

    def test_missing_flags_file_means_nothing_is_in_scope(self):
        code, _ = run_export(self.out, self.out / "no_such_flags.yaml")
        self.assertEqual(code, 0)
        _, elements = read_model(layout.archi_dir("PYC", self.out) / "OFC_HCM_PYC_archimate.xml")
        values = {props["In Scope"] for _typ, props in elements.values() if "In Scope" in props}
        self.assertEqual(values, {"No"})

    def test_level_4_boxes_document_their_source(self):
        _, path = self.export()
        root = ET.parse(path).getroot()
        names = {d.get("identifier"): d.find(NS + "name").text for d in root.iter(NS + "propertyDefinition")}
        seen = 0
        for el in root.iter(NS + "element"):
            props = {names[p.get("propertyDefinitionRef")]: p.find(NS + "value").text
                     for p in el.iter(NS + "property")}
            doc = el.find(NS + "documentation")
            if props.get("Level") == "L4":
                seen += 1
                self.assertIsNotNone(doc, el.get("identifier"))
                self.assertIn(props["Source"], doc.text)
                self.assertIn(props["Source URL"], doc.text)
            else:
                self.assertIsNone(doc, el.get("identifier"))
        self.assertGreater(seen, 0)

    def test_every_property_reference_is_defined(self):
        _, path = self.export()
        root = ET.parse(path).getroot()
        defined = {d.get("identifier") for d in root.iter(NS + "propertyDefinition")}
        used = {p.get("propertyDefinitionRef") for p in root.iter(NS + "property")}
        self.assertTrue(used <= defined)

    def test_earlier_exports_of_the_module_are_removed_and_other_modules_are_kept(self):
        archi = layout.module_dir("PYC", self.out)
        archi.mkdir(parents=True)
        for name in ("PYC_archimate.xml", "SCM_PYC_archimate.xml", "GLG_archimate.xml", "OFC_ERP_GLG_archimate.xml"):
            (archi / name).write_text("<old/>", encoding="utf-8")
        text, path = self.export()
        self.assertTrue(path.is_file())
        self.assertFalse((archi / "PYC_archimate.xml").exists())
        self.assertFalse((archi / "SCM_PYC_archimate.xml").exists())
        self.assertTrue((archi / "GLG_archimate.xml").exists())
        self.assertTrue((archi / "OFC_ERP_GLG_archimate.xml").exists())
        self.assertIn("removed", text)

    def test_module_without_a_pillar_is_prefixed_unassigned_and_warned_about(self):
        pillars = self.out / "applications.yaml"
        pillars.write_text(yaml.safe_dump({"applications": [
            {"id": "OFC", "name": "Oracle", "pillars": [{"id": "ERP", "name": "ERP", "modules": ["GLG"]}]}]}),
            encoding="utf-8")
        with mock.patch.object(layout, "APPLICATIONS", pillars):
            code, text = run_export(self.out, self.flags)
        self.assertEqual(code, 0, text)
        path = self.out / "archimate" / "OFC_UNASSIGNED_PYC_archimate.xml"
        self.assertTrue(path.is_file())
        self.assertIn("UNASSIGNED", text)
        _, elements = read_model(path)
        self.assertEqual(elements[rexflow.Archi.eid("PYC")][1]["Pillar"], "UNASSIGNED")


class L4DocumentationTests(unittest.TestCase):
    def test_a_pdf_page_cites_the_guide_and_its_url(self):
        cat = {"guide": {"title": "Administering Payroll", "source_release": "26C", "source_doc": "http://pdf"},
               "refs": {}}
        self.assertEqual(rexflow.step_documentation(cat, {"page": 11}), "26C PDF p.11\nhttp://pdf")

    def test_a_web_topic_cites_the_topic_and_its_url(self):
        cat = {"guide": {"title": "Help", "source_release": "12.4", "source_doc": "http://book"},
               "refs": {"t": {"title": "Creating headers [id]", "release": "12.4", "url": "http://topic"}}}
        self.assertEqual(rexflow.step_documentation(cat, {"ref": "t"}),
                         "12.4 web: Creating headers [id]\nhttp://topic")

    def test_a_referenced_pdf_cites_that_document(self):
        cat = {"guide": {"title": "Own guide", "source_release": "26C", "source_doc": "http://own"},
               "refs": {"other": {"title": "Implementing Global Payroll", "release": "26A", "url": "http://other"}}}
        self.assertEqual(rexflow.step_documentation(cat, {"doc": "other", "page": 4}),
                         "26A PDF Implementing Global Payroll p.4\nhttp://other")


if __name__ == "__main__":
    unittest.main()
