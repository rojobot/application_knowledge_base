"""Render a guide's test scripts YAML to Excel, and validate it against the catalog and the shared taxonomy.

  python render_test_scripts.py ../../dist/web/output/by_application/OFC/ERP/C2C/c2c_test_scripts.yaml [--strict]

Writes <guide>_test_scripts.xlsx beside the YAML (Overview, Navigation Taxonomy, Test Script Mapping).
Errors (exit 2): unknown Navigation_ID, unknown or non-user/manual Catalog_ID, script on a non-process L3,
duplicate script ID, missing page or expected result. Coverage gaps (L3 processes without a script) are
reported, and are an error only with --strict. The previous workbook is copied to .backup/ first.
"""
import argparse
import re
import shutil
import sys
import time
from pathlib import Path

import layout
import openpyxl
import yaml
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = layout.COLLECTED
TAX_COLS = ['Navigation_ID', 'Module_Pillar', 'Functional_Area', 'Target_Page_Name', 'Navigation_Method',
            'Menu_Path_Hierarchy', 'Task_Drawer_Action', 'Deep_Link_URL_Pattern', 'UI_Framework',
            'Required_Role_Privilege', 'Page_Load_Identifier', 'Quarterly_Patch_Impact', 'Active_Status', 'Source']
MAP_COLS = ['Test_Script_ID', 'Business_Process_Area', 'Test_Scenario_Name', 'Test_Step_Num', 'Step_Description',
            'Navigation_ID_Ref', 'Target_Page_Name', 'Menu_Path', 'Override_Nav_Method', 'Automation_Keyword', 'Execution_Type',
            'Expected_Result', 'Catalog_ID', 'Source_Page', 'Script_Status', 'Path', 'Notes / Preconditions']
GUIDE_TEXT = [
    ('Navigation Taxonomy and Test Script Mapping', True),
    ('Scripts reference a Navigation_ID and never hardcode menu paths. A Fusion patch only changes the Navigation Taxonomy sheet.', False),
    ('Source of truth: the YAML files in this folder. This workbook is rendered; do not edit it by hand.', False),
    ('Unverified: a taxonomy row nobody has confirmed in a live environment. A blank taxonomy cell means the Oracle guide does not state the value.', False),
    ('Menu_Path is the click path when the guide states one, otherwise the navigate sentence from the guide. It is not invented.', False),
    ('Expected_Result comes from the guide text; Source_Page is the printed page in the 26C PDF. Automated steps are folded into the expected result.', False),
    ('Catalog_ID is the L4 step (<L3 id>-Snn) in the process catalog, so a failing step traces back to its flow.', False),
]


def load(p):
    return yaml.safe_load(open(p, encoding='utf-8'))


def navigation_path(nav_row, catalog_step):
    """Click path or navigate sentence the guide already states. Empty when it states neither."""
    menu = ((nav_row or {}).get('menu_path_hierarchy') or '').strip()
    if menu:
        return menu
    text = ' '.join(x for x in ((catalog_step or {}).get('name'), (catalog_step or {}).get('notes')) if x)
    found = re.search(r'Navigator > [^.\n]+', text)
    if found:
        return re.sub(r'\s+', ' ', found.group(0)).strip()
    found = re.search(r'Path(?:\s+[A-Z])?:\s*([^.\n]+)', text)
    if found:
        return found.group(1).strip()
    found = re.search(r"'([^']*Navigat[^']*)'", (nav_row or {}).get('source') or '', re.I)
    return found.group(1) if found else ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scripts')
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--taxonomy', default=str(ROOT / 'reference' / 'navigation_taxonomy.yaml'))
    a = ap.parse_args()
    sp = Path(a.scripts)
    d = load(sp)
    cat = load(ROOT / d['catalog'])
    tax = load(a.taxonomy)['navigation']
    nav = {t['navigation_id']: t for t in tax}
    l3, step = {}, {}
    for ar in cat['areas']:
        for p in ar.get('processes') or []:
            l3[p['id']] = p
            for s in p.get('steps') or []:
                step[p['id'] + '-' + s['id']] = s
    errs, seen, covered, rows = [], set(), set(), []
    for sc in d['scripts']:
        if sc['id'] in seen:
            errs.append('duplicate script id ' + sc['id'])
        seen.add(sc['id'])
        p = l3.get(sc['process'])
        if not p:
            errs.append('%s: unknown L3 %s' % (sc['id'], sc['process']))
        elif p.get('node_type') != 'process':
            errs.append('%s: %s is a %s, not a process' % (sc['id'], sc['process'], p.get('node_type')))
        covered.add(sc['process'])
        for i, st in enumerate(sc['steps'], 1):
            tag = '%s step %s' % (sc['id'], st.get('n'))
            if st.get('n') != i:
                errs.append(tag + ': steps must be numbered 1..n in order')
            cid = st['catalog_id']
            cs = step.get(cid)
            if not cs:
                errs.append('%s: unknown Catalog_ID %s' % (tag, cid))
            elif cs['type'] not in ('userTask', 'manualTask'):
                errs.append('%s: %s is a %s; only user and manual tasks become steps' % (tag, cid, cs['type']))
            elif not cid.startswith(sc['process'] + '-'):
                errs.append('%s: %s does not belong to %s' % (tag, cid, sc['process']))
            n = st.get('nav')
            if n and n not in nav:
                errs.append('%s: unknown Navigation_ID %s' % (tag, n))
            cite = st.get('page')
            if not isinstance(cite, int):
                cite = st.get('section')
                if not cite:
                    errs.append(tag + ': missing source page')
            if not st.get('expected'):
                errs.append(tag + ': missing expected result')
            notes = [x for x in (sc.get('preconditions') if i == 1 else None, st.get('notes')) if x]
            row = nav.get(n) if n else None
            rows.append([sc['id'], sc['area'], sc['name'], st['n'], st['description'], n or 'N/A (no screen)',
                         row['target_page_name'] if row else None,
                         navigation_path(row, cs) or 'The guide does not state a menu path',
                         st.get('nav_override'), st.get('keyword'),
                         st['execution'], st.get('expected'), cid, cite, sc['status'], sc.get('path'),
                         '; '.join(notes) or None])
    procs = [i for i, p in l3.items() if p.get('node_type') == 'process']
    gaps = [i for i in procs if i not in covered]
    used = {r[5] for r in rows}
    unused = [i for i in nav if i not in used]

    wb = openpyxl.Workbook()
    hdr_fill, hdr_font = PatternFill('solid', fgColor='203864'), Font(bold=True, color='FFFFFF')

    def sheet(title, cols, data, widths):
        ws = wb.create_sheet(title)
        for j, c in enumerate(cols, 2):
            cell = ws.cell(row=2, column=j, value=c)
            cell.fill, cell.font = hdr_fill, hdr_font
            cell.alignment = Alignment(wrap_text=True, vertical='center')
        for i, r in enumerate(data, 3):
            for j, v in enumerate(r, 2):
                ws.cell(row=i, column=j, value=v).alignment = Alignment(wrap_text=True, vertical='top')
        ws.column_dimensions['A'].width = 3
        for j, w in enumerate(widths, 2):
            ws.column_dimensions[get_column_letter(j)].width = w
        ws.freeze_panes = 'C3'

    ov = wb.active
    ov.title = 'Overview & Guide'
    for i, (t, bold) in enumerate(GUIDE_TEXT, 2):
        c = ov.cell(row=i, column=2, value=t)
        c.font = Font(bold=bold, size=14 if bold else 11)
        c.alignment = Alignment(wrap_text=True, vertical='top')
    ov.column_dimensions['B'].width = 120
    sheet('Navigation Taxonomy', TAX_COLS, [[t.get(c.lower()) for c in TAX_COLS] for t in tax],
          [18, 20, 20, 30, 16, 40, 28, 24, 14, 22, 20, 18, 16, 50])
    sheet('Test Script Mapping', MAP_COLS, rows,
          [18, 22, 36, 8, 48, 18, 26, 55, 14, 16, 12, 60, 18, 8, 12, 28, 40])

    out = sp.with_suffix('.xlsx')
    if out.exists():
        b = out.parent / '.backup'
        b.mkdir(exist_ok=True)
        shutil.copy2(out, b / ('%s_%s.xlsx' % (out.stem, time.strftime('%Y%m%d_%H%M%S'))))
    wb.save(out)
    unver = sum(1 for t in tax if t.get('active_status') == 'Unverified')
    print('scripts: %d, steps: %d, taxonomy rows: %d (%d Unverified)' % (len(d['scripts']), len(rows), len(nav), unver))
    print('coverage: %d of %d process L3s have a script; %d without' % (len(covered & set(procs)), len(procs), len(gaps)))
    if unused:
        print('unused taxonomy rows:', ', '.join(unused))
    for e in errs:
        print('ERROR', e)
    print('wrote', out)
    sys.exit(2 if errs or (a.strict and gaps) else 0)


main()
