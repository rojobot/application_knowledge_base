#!/usr/bin/env python3
"""
archi_check -- verify an ArchiMate Open Exchange file will import cleanly into Archi 5.7.

Replicates, from the Archi release_5.7.0 source:
  * XMLModelImporter  -- required <elements>, known xsi:types, resolvable ids, element-only node refs,
                         relationship-only connection refs, integer bounds and bendpoints (Integer.valueOf),
                         viewpoint names Archi recognises, viewRef targets that exist
                         (a navigable View Reference must be a Label with no elementRef)
  * ModelChecker      -- every id set and unique; diagram connection ends must be the relationship's
                         source/target elements (errors ModelChecker_14 / _27 make Archi refuse the model)
  * relationships.xml -- relationship allowed between the two concept types (Archi's validator)
  * viewpoints.xml    -- concept allowed in the view's viewpoint (Junction and Grouping always allowed),
                         otherwise Archi shows it ghosted
  * junction rule     -- all relationships on a junction share one type
  * nesting           -- child nodes lie inside their parent (Archi converts absolute -> relative bounds)

    python archi_check.py ../../dist/web/output/archimate/OFC_ERP_C2C_archimate.xml --rules ../../dist/web/output/archi/xsd/archi-5.7
Exit code 0 = no errors (warnings allowed), 1 = errors.
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

A = "{http://www.opengroup.org/xsd/archimate/3.0/}"
XT = "{http://www.w3.org/2001/XMLSchema-instance}type"
LETTER = {"Access": "a", "Aggregation": "g", "Assignment": "i", "Association": "o", "Composition": "c",
          "Flow": "f", "Influence": "n", "Realization": "r", "Serving": "v", "Specialization": "s", "Triggering": "t"}
APP_ELEMENTS = {"ApplicationComponent", "ApplicationCollaboration", "ApplicationInterface", "ApplicationFunction",
                "ApplicationInteraction", "ApplicationProcess", "ApplicationEvent", "ApplicationService", "DataObject"}
MACROS = {"$ApplicationElements$": APP_ELEMENTS}


def load_rules(d: Path):
    java = (d / "XMLTypeMapper.java").read_text(encoding="utf-8")
    # Archi 5.7 registers elements and relationships in one map (ElementsMapping)
    all_types = set(re.findall(r'ElementsMapping\.put\("(\w+)"', java))
    rel_types = all_types & set(LETTER)
    elem_types = all_types - rel_types
    vp_names = set(re.findall(r'ViewPointsMapping\.put\("\w+",\s*"([^"]+)"\)', java))
    allowed = {}
    for src in ET.parse(d / "relationships.xml").getroot():
        for tg in src:
            allowed[(src.get("concept"), tg.get("concept"))] = tg.get("relations") or ""
    vps = {}
    for vp in ET.parse(d / "viewpoints.xml").getroot():
        kids = [c.text for c in vp]
        name, concepts = kids[0], set()
        for c in kids[1:]:
            concepts |= MACROS.get(c, {c})
        vps[name] = concepts | {"Junction", "Grouping"}
    return elem_types, rel_types, vp_names, allowed, vps


def check(xml_path: Path, rules_dir: Path):
    elem_types, rel_types, vp_names, allowed, vps = load_rules(rules_dir)
    errors, warnings = [], []
    root = ET.parse(xml_path).getroot()
    if root.tag != A + "model":
        errors.append("root element is not {http://www.opengroup.org/xsd/archimate/3.0/}model")
    ids = defaultdict(int)
    for el in root.iter():
        if el.get("identifier"):
            ids[el.get("identifier")] += 1
    for i, n in ids.items():
        if n > 1:
            errors.append(f"duplicate identifier {i}")

    elements_el = root.find(A + "elements")
    if elements_el is None:
        errors.append("missing <elements> (XMLModelImporter_0)")
        return errors, warnings, {}
    etype = {}
    for e in elements_el.findall(A + "element"):
        t = e.get(XT)
        if t not in elem_types:
            errors.append(f"unknown element type {t} ({e.get('identifier')})")
        if not e.get("identifier"):
            errors.append("element without identifier")
        etype[e.get("identifier")] = t
    norm = lambda t: "Junction" if t in ("AndJunction", "OrJunction") else t
    rels = {}
    junction_types = defaultdict(set)
    rel_el = root.find(A + "relationships")
    for r in (rel_el.findall(A + "relationship") if rel_el is not None else []):
        t, s, d = r.get(XT), r.get("source"), r.get("target")
        if t not in rel_types:
            errors.append(f"unknown relationship type {t}")
            continue
        if s not in etype or d not in etype:
            errors.append(f"relationship {r.get('identifier')} has unresolved end (XMLModelImporter_3/4)")
            continue
        rels[r.get("identifier")] = (t, s, d)
        pair = (norm(etype[s]), norm(etype[d]))
        if LETTER[t] not in allowed.get(pair, ""):
            errors.append(f"{t} not allowed {pair[0]} -> {pair[1]} ({r.get('identifier')})")
        for end in (s, d):
            if norm(etype[end]) == "Junction":
                junction_types[end].add(t)
    for j, ts in junction_types.items():
        if len(ts) > 1:
            warnings.append(f"junction {j} mixes relationship types {sorted(ts)}")

    pdefs = {p.get("identifier") for p in root.iter(A + "propertyDefinition")}
    for p in root.iter(A + "property"):
        if p.get("propertyDefinitionRef") not in pdefs:
            warnings.append(f"property refers to undefined definition {p.get('propertyDefinitionRef')} (silently dropped)")

    def intval(v):
        return v is not None and re.fullmatch(r"-?\d+", v) is not None

    stats = {"views": 0, "nodes": 0, "connections": 0, "bendpoints": 0}
    view_ids = {v.get("identifier") for v in root.iter(A + "view")}
    for view in root.iter(A + "view"):
        stats["views"] += 1
        vname = view.findtext(A + "name")
        vp = view.get("viewpoint")
        if vp and vp not in vp_names:
            errors.append(f"view '{vname}': viewpoint '{vp}' not recognised by Archi 5.7")
        allowed_concepts = vps.get(vp) if vp else None
        node_elem = {}

        def walk(node, parent_box):
            stats["nodes"] += 1
            nid, ref = node.get("identifier"), node.get("elementRef")
            box = [node.get(k) for k in ("x", "y", "w", "h")]
            if not all(intval(v) for v in box):
                errors.append(f"view '{vname}': node {nid} bounds missing or not integers (XMLModelImporter_6)")
                return
            x, y, w, h = map(int, box)
            for vr in node.findall(A + "viewRef"):
                target = vr.get("ref")
                if target not in view_ids:
                    errors.append(f"view '{vname}': node {nid} viewRef '{target}' is not a view (XMLModelImporter_15)")
                # Archi creates a navigable View Reference only from a Label. A viewRef
                # on an Element is dropped, so the shape does not open the other view.
                if node.get(XT) != "Label" or ref:
                    warnings.append(f"view '{vname}': node {nid} viewRef is ignored by Archi 5.7 (needs a Label with no elementRef)")
            if ref:
                if ref not in etype:
                    errors.append(f"view '{vname}': node {nid} elementRef {ref} is not an element (XMLModelImporter_5)")
                    return
                node_elem[nid] = ref
                if allowed_concepts is not None and norm(etype[ref]) not in allowed_concepts:
                    warnings.append(f"view '{vname}': {etype[ref]} not in viewpoint '{vp}' (shown ghosted)")
            if parent_box:
                px, py, pw, ph = parent_box
                if x < px or y < py or x + w > px + pw or y + h > py + ph:
                    warnings.append(f"view '{vname}': node {nid} extends outside its parent (clipped in Archi)")
            for child in node.findall(A + "node"):
                walk(child, (x, y, w, h))

        for n in view.findall(A + "node"):
            walk(n, None)
        for c in view.findall(A + "connection"):
            stats["connections"] += 1
            rr, s, d = c.get("relationshipRef"), c.get("source"), c.get("target")
            if rr not in rels:
                errors.append(f"view '{vname}': connection {c.get('identifier')} relationshipRef not a relationship (XMLModelImporter_7)")
                continue
            if s not in node_elem or d not in node_elem:
                errors.append(f"view '{vname}': connection {c.get('identifier')} end is not an ArchiMate node in this view (XMLModelImporter_9-12)")
                continue
            _, rs, rd = rels[rr]
            if node_elem[s] != rs:
                errors.append(f"view '{vname}': connection {c.get('identifier')} source node != relationship source (ModelChecker_14)")
            if node_elem[d] != rd:
                errors.append(f"view '{vname}': connection {c.get('identifier')} target node != relationship target (ModelChecker_27)")
            for bp in c.findall(A + "bendpoint"):
                stats["bendpoints"] += 1
                if not (intval(bp.get("x")) and intval(bp.get("y"))):
                    errors.append(f"view '{vname}': bendpoint not integer (XMLModelImporter_13)")
    stats.update(elements=len(etype), relationships=len(rels))
    return errors, warnings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--rules", type=Path, required=True, help="folder with Archi 5.7 relationships.xml, viewpoints.xml, XMLTypeMapper.java")
    a = ap.parse_args(argv)
    errors, warnings, stats = check(a.file, a.rules)
    print(f"{a.file.name}: " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"Archi 5.7 check: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
