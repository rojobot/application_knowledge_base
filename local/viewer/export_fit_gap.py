"""Publishable copy of a fit-gap workbook: the answer columns (and anything that refers to them) are removed.

The generated workbook keeps a "Linked Answers" column among the assessment columns. The site must not carry answers,
so the exporter publishes a sanitized copy instead of the original. After writing the copy, the same header check
that blocks the original runs again; a copy that still matches is deleted and not published.

Removed: every column whose row-1 header looks like an answer column, every sheet whose name does, and every formula,
defined name, validation, conditional format, hyperlink or table that refers to a removed column or sheet. References
to the columns after a removed column are shifted left so the remaining formulas keep their meaning.
"""
from __future__ import annotations

import re
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.formatting.formatting import ConditionalFormattingList
from openpyxl.utils import column_index_from_string, get_column_letter

import export_checks as checks

_SHEET = r"(?:(?:'((?:[^']|'')+)'|([A-Za-z_][A-Za-z0-9_.]*))!)?"
_CELL = r"(\$?)([A-Z]{1,3})(\$?)(\d+)"
# groups: 1,2 sheet; 3-6 first cell; 7-10 optional second cell
_REF = re.compile(r"(?<![A-Za-z0-9_.'!$])" + _SHEET + _CELL + r"(?::" + _CELL + r")?(?![A-Za-z0-9_(])")
_WHOLE_COLS = re.compile(r"(?<![A-Za-z0-9_.])" + _SHEET + r"\$?[A-Z]{1,3}:\$?[A-Z]{1,3}(?![A-Za-z0-9_(\d])")
_STRINGS = re.compile(r'("(?:[^"]|"")*")')


class Reveals(Exception):
    """A formula refers to a removed column or sheet."""


def _sheet_of(m, own: str) -> str:
    return (m.group(1) or "").replace("''", "'") or m.group(2) or own


def _shift(letters: str, removed: list) -> str:
    col = column_index_from_string(letters)
    if col in removed:
        raise Reveals
    return get_column_letter(col - sum(1 for r in removed if r < col))


def rewrite_formula(text: str, own: str, removed: dict, dropped: set) -> str:
    """The formula with column references shifted for removed columns. Raises Reveals if it refers to a removed one."""
    def cell(m):
        sheet = _sheet_of(m, own)
        if sheet in dropped:
            raise Reveals
        cols = removed.get(sheet)
        if not cols:
            return m.group(0)
        prefix = m.group(0)[: m.start(3) - m.start()]
        out = prefix + m.group(3) + _shift(m.group(4), cols) + m.group(5) + m.group(6)
        if m.group(7) is not None:
            out += ":" + m.group(7) + _shift(m.group(8), cols) + m.group(9) + m.group(10)
        return out

    def whole(m):
        sheet = _sheet_of(m, own)
        if sheet in dropped or removed.get(sheet):
            raise Reveals  # a whole-column range cannot be shifted safely
        return m.group(0)

    parts = _STRINGS.split(text)
    for i in range(0, len(parts), 2):
        _WHOLE_COLS.sub(whole, parts[i])
        parts[i] = _REF.sub(cell, parts[i])
    return "".join(parts)


def _range(ref: str, own: str, removed: dict, dropped: set):
    """A cell range on its own sheet, shifted; None when it lies in a removed column."""
    try:
        return rewrite_formula(ref, own, removed, dropped)
    except Reveals:
        return None


def _new_col(col: int, removed: list) -> int:
    return col - sum(1 for r in removed if r < col)


def sanitize_fit_gap(src: Path, dest: Path) -> list:
    """Write a copy of src to dest without answer content. Returns the header cells of dest that still look like answers."""
    wb = load_workbook(src)
    removed: dict = {}
    dropped: set = {ws.title for ws in wb.worksheets if checks.ANSWER_COLUMN.search(ws.title)}
    for ws in wb.worksheets:
        if ws.title in dropped:
            continue
        cols = [c.column for c in ws[1] if _is_answer(c.value)] if ws.max_row else []
        if cols:
            removed[ws.title] = sorted(cols)
    for title in dropped:
        del wb[title]
    if not wb.worksheets:
        return ["no sheet left after removing answer sheets"]

    for name in list(wb.defined_names):
        try:
            rewrite_formula(wb.defined_names[name].attr_text or "", "", removed, dropped)
        except Reveals:
            del wb.defined_names[name]
            continue
        if checks.ANSWER_COLUMN.search(name):
            del wb.defined_names[name]

    for ws in wb.worksheets:
        # Formulas and links first (they may point at columns about to disappear), then the columns themselves.
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    try:
                        c.value = rewrite_formula(c.value, ws.title, removed, dropped)
                    except Reveals:
                        c.value = None
                if c.hyperlink is not None and c.hyperlink.location:
                    try:
                        rewrite_formula(c.hyperlink.location, ws.title, removed, dropped)
                    except Reveals:
                        c.hyperlink = None
        for dv in list(ws.data_validations.dataValidation):
            try:
                ranges = [_range(str(r), ws.title, removed, dropped) for r in dv.sqref.ranges]
                if dv.formula1:
                    dv.formula1 = rewrite_formula(dv.formula1, ws.title, removed, dropped)
                if dv.formula2:
                    dv.formula2 = rewrite_formula(dv.formula2, ws.title, removed, dropped)
            except Reveals:
                ranges = []
            ranges = [r for r in ranges if r]
            if ranges:
                dv.sqref = type(dv.sqref)(" ".join(ranges))
            else:
                ws.data_validations.dataValidation.remove(dv)
        kept = []
        for cf in ws.conditional_formatting:
            ranges = [r for r in (_range(str(x), ws.title, removed, dropped) for x in cf.sqref.ranges) if r]
            try:
                for rule in cf.rules:
                    rule.formula = [rewrite_formula(f, ws.title, removed, dropped) for f in (rule.formula or [])]
            except Reveals:
                continue
            if ranges:
                kept.append((" ".join(ranges), cf.rules))
        ws.conditional_formatting = ConditionalFormattingList()
        for sqref, rules in kept:
            for rule in rules:
                ws.conditional_formatting.add(sqref, rule)

        cols = removed.get(ws.title)
        if not cols:
            continue
        for name in list(ws.tables):
            del ws.tables[name]
        widths = {column_index_from_string(k): v.width for k, v in ws.column_dimensions.items() if v.width}
        merged = [str(r) for r in ws.merged_cells.ranges]
        for r in merged:
            ws.unmerge_cells(r)
        old_max = ws.max_column
        for col in reversed(cols):
            ws.delete_cols(col)
        for i in range(1, old_max + 1):
            ws.column_dimensions.pop(get_column_letter(i), None)
        for i, width in widths.items():
            if i not in cols:
                ws.column_dimensions[get_column_letter(_new_col(i, cols))].width = width
        for r in merged:
            new = _range(r, ws.title, removed, dropped)
            if new:
                ws.merge_cells(new)
        if ws.auto_filter.ref:
            ws.auto_filter.ref = _range(ws.auto_filter.ref, ws.title, removed, dropped)
        if ws.freeze_panes:
            ws.freeze_panes = _range(ws.freeze_panes, ws.title, removed, dropped)
    wb.save(dest)
    wb.close()
    return checks.fit_gap_answer_columns(dest)


def _is_answer(value) -> bool:
    return isinstance(value, str) and bool(checks.ANSWER_COLUMN.search(value))


def publishable_copy(src: Path, dest: Path) -> list:
    """Write the sanitized copy of src to dest. Returns leftover answer headers; dest is deleted when any remain."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    left = sanitize_fit_gap(src, dest)
    if left:
        dest.unlink(missing_ok=True)
    return left
