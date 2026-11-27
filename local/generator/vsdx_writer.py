"""
vsdx_writer -- write Visio drawings (.vsdx) of the L4 flows, from the same layout as the BPMN files.

One file per catalog: an index page plus one page per business process that has L4 steps.
  * Pool and swimlanes as rectangles with rotated lane labels.
  * Tasks as rounded rectangles (automated steps shaded), gateways as diamonds, events as circles
    (end events with a heavier line). Gateway and event names sit in a label under the shape.
  * Sequence flows as glued Dynamic connectors with arrowheads; branch labels are connector text.
  * Shape Data on every step: Catalog ID, Step Type, Lane, Source, Application Service, Notes.

Built on a Visio-created template (templates/visio_base.vsdx): its document, style, window and master parts
are reused, so the package matches what Visio itself writes. No BPMN stencils are used. Connectors are Visio
Dynamic connectors glued to their shapes, so they follow when shapes move.
"""
from __future__ import annotations

import math
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from rexflow import is_process_flow, iter_processes, layout, shape_kind, step_label, step_src

NS = "http://schemas.microsoft.com/office/visio/2012/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PX = 96.0          # layout pixels per inch
MARGIN = 0.5       # inches around the pool
FONT_IN = 8 / 72   # 8 pt text


def _x(v) -> str:
    return escape(str(v), {'"': "&quot;"})


def _cell(n, v, u=None):
    return f'<Cell N="{n}" V="{v}"' + (f' U="{u}"' if u else "") + "/>"


class Page:
    def __init__(self, width_in, height_in):
        self.w, self.h = width_in, height_in
        self.shapes, self.connects, self.next_id = [], [], 1

    def _id(self):
        i = self.next_id
        self.next_id += 1
        return i

    # coordinates: layout px (top-left origin, y down) -> page inches (bottom-left origin, y up)
    def X(self, px):
        return MARGIN + px / PX

    def Y(self, py):
        return self.h - MARGIN - py / PX

    def box(self, x, y, w, h, text="", fill=None, line_w=0.75, rounding=0.0, geom="rect", angle=0.0,
            no_line=False, no_fill=False, size=FONT_IN, bold=False, data=None, valign=1, halign=1):
        """x, y, w, h in layout px (top-left). Adds a 2-D shape."""
        sid = self._id()
        W, H = w / PX, h / PX
        pinx, piny = self.X(x + w / 2), self.Y(y + h / 2)
        if angle:  # rotated label: the unrotated box is h wide and w tall
            W, H = h / PX, w / PX
        c = [_cell("PinX", f"{pinx:.4f}"), _cell("PinY", f"{piny:.4f}"), _cell("Width", f"{W:.4f}"),
             _cell("Height", f"{H:.4f}"), _cell("LocPinX", f"{W / 2:.4f}"), _cell("LocPinY", f"{H / 2:.4f}"),
             _cell("Angle", f"{angle:.6f}"), _cell("LineWeight", f"{line_w / 72:.5f}"), _cell("LineColor", "#404040"),
             _cell("LinePattern", "0" if no_line else "1"), _cell("FillPattern", "0" if no_fill else "1"),
             _cell("FillForegnd", fill or "#FFFFFF"), _cell("Rounding", f"{rounding:.4f}"),
             _cell("VerticalAlign", str(valign)), _cell("LeftMargin", "0.03"), _cell("RightMargin", "0.03"),
             _cell("TopMargin", "0.02"), _cell("BottomMargin", "0.02")]
        sec = [f'<Section N="Character"><Row IX="0">{_cell("Size", f"{size:.4f}")}'
               f'{_cell("Style", "1" if bold else "0")}{_cell("Color", "#000000")}</Row></Section>',
               f'<Section N="Paragraph"><Row IX="0">{_cell("HorzAlign", str(halign))}</Row></Section>']
        g = [f'<Section N="Geometry" IX="0">{_cell("NoFill", "1" if no_fill else "0")}'
             f'{_cell("NoLine", "1" if no_line else "0")}{_cell("NoShow", "0")}']
        if geom == "rect":
            pts = [(0, 0), (W, 0), (W, H), (0, H), (0, 0)]
        elif geom == "diamond":
            pts = [(W / 2, 0), (W, H / 2), (W / 2, H), (0, H / 2), (W / 2, 0)]
        else:
            pts = None
        if pts:
            g.append(f'<Row T="MoveTo" IX="1">{_cell("X", f"{pts[0][0]:.4f}")}{_cell("Y", f"{pts[0][1]:.4f}")}</Row>')
            for i, (px_, py_) in enumerate(pts[1:], 2):
                g.append(f'<Row T="LineTo" IX="{i}">{_cell("X", f"{px_:.4f}")}{_cell("Y", f"{py_:.4f}")}</Row>')
        else:  # ellipse
            g.append(f'<Row T="Ellipse" IX="1">{_cell("X", f"{W / 2:.4f}")}{_cell("Y", f"{H / 2:.4f}")}'
                     f'{_cell("A", f"{W:.4f}")}{_cell("B", f"{H / 2:.4f}")}{_cell("C", f"{W / 2:.4f}")}'
                     f'{_cell("D", f"{H:.4f}")}</Row>')
        g.append("</Section>")
        if data:
            rows = []
            for i, (k, v) in enumerate(data):
                if v in (None, ""):
                    continue
                rows.append(f'<Row N="{k.replace(" ", "")}">{_cell("Label", _x(k))}'
                            f'{_cell("Value", _x(v), "STR")}{_cell("Type", "0")}{_cell("SortKey", str(i))}</Row>')
            sec.append('<Section N="Property">' + "".join(rows) + "</Section>")
        txt = f"<Text>{_x(text)}</Text>" if text else ""
        self.shapes.append(f'<Shape ID="{sid}" NameU="Shape{sid}" Type="Shape" LineStyle="3" FillStyle="3" TextStyle="3">'
                           + "".join(c) + "".join(sec) + "".join(g) + txt + "</Shape>")
        return sid

    def connector(self, pts_px, from_id, to_id, label=""):
        """Glued Dynamic connector (template master 2) from shape from_id to shape to_id. Geometry starts
        as the pipeline's routed polyline; Visio re-routes it (right-angle) when either shape moves."""
        sid = self._id()
        P = [(self.X(x), self.Y(y)) for x, y in pts_px]
        (bx, by), (ex, ey) = P[0], P[-1]
        W, H = ex - bx, ey - by
        c = [f'<Cell N="PinX" V="{(bx + ex) / 2:.4f}" F="Inh"/>', f'<Cell N="PinY" V="{(by + ey) / 2:.4f}" F="Inh"/>',
             f'<Cell N="Width" V="{W:.4f}" F="GUARD(EndX-BeginX)"/>', f'<Cell N="Height" V="{H:.4f}" F="GUARD(EndY-BeginY)"/>',
             f'<Cell N="LocPinX" V="{W / 2:.4f}" F="Inh"/>', f'<Cell N="LocPinY" V="{H / 2:.4f}" F="Inh"/>',
             f'<Cell N="BeginX" V="{bx:.4f}" F="_WALKGLUE(BegTrigger,EndTrigger,WalkPreference)"/>',
             f'<Cell N="BeginY" V="{by:.4f}" F="_WALKGLUE(BegTrigger,EndTrigger,WalkPreference)"/>',
             f'<Cell N="EndX" V="{ex:.4f}" F="_WALKGLUE(EndTrigger,BegTrigger,WalkPreference)"/>',
             f'<Cell N="EndY" V="{ey:.4f}" F="_WALKGLUE(EndTrigger,BegTrigger,WalkPreference)"/>',
             _cell("LayerMember", "0"),
             f'<Cell N="BegTrigger" V="2" F="_XFTRIGGER(Sheet.{from_id}!EventXFMod)"/>',
             f'<Cell N="EndTrigger" V="2" F="_XFTRIGGER(Sheet.{to_id}!EventXFMod)"/>',
             _cell("ShapeRouteStyle", "1"), _cell("ConFixedCode", "6"), _cell("ConLineRouteExt", "1"),
             _cell("LineWeight", f"{0.75 / 72:.5f}"), _cell("LineColor", "#404040"), _cell("EndArrow", "13"),
             f'<Section N="Character"><Row IX="0">{_cell("Size", f"{7 / 72:.4f}")}</Row></Section>']
        g = ['<Section N="Geometry" IX="0">']
        for i, (px_, py_) in enumerate(P, 1):
            g.append(f'<Row T="{"MoveTo" if i == 1 else "LineTo"}" IX="{i}">'
                     f'{_cell("X", f"{px_ - bx:.4f}")}{_cell("Y", f"{py_ - by:.4f}")}</Row>')
        for i in range(len(P) + 1, 4):   # the master has 3 rows; delete any this route doesn't use
            g.append(f'<Row T="LineTo" IX="{i}" Del="1"/>')
        g.append("</Section>")
        txt = f"<Text>{_x(label)}</Text>" if label else ""
        self.shapes.append(f'<Shape ID="{sid}" NameU="Dynamic connector.{sid}" Name="Dynamic connector.{sid}" '
                           f'Type="Shape" Master="2">' + "".join(c) + "".join(g) + txt + "</Shape>")
        self.connects.append(f'<Connect FromSheet="{sid}" FromCell="EndX" FromPart="12" ToSheet="{to_id}" ToCell="PinX" ToPart="3"/>')
        self.connects.append(f'<Connect FromSheet="{sid}" FromCell="BeginX" FromPart="9" ToSheet="{from_id}" ToCell="PinX" ToPart="3"/>')
        return sid

    def xml(self):
        return (f'<?xml version="1.0" encoding="utf-8"?><PageContents xmlns="{NS}" xmlns:r="{RNS}" xml:space="preserve">'
                "<Shapes>" + "".join(self.shapes) + "</Shapes>"
                + ("<Connects>" + "".join(self.connects) + "</Connects>" if self.connects else "") + "</PageContents>")


def _flow_page(cat, proc):
    roles = cat["roles"]
    L = layout(proc, roles)
    pool = L["pool"]
    wpx = pool["x"] + pool["w"] + 20
    hpx = pool["y"] + pool["h"] + 60
    pg = Page(wpx / PX + 2 * MARGIN, hpx / PX + 2 * MARGIN)
    # title
    pg.box(pool["x"], 0, pool["w"], 30, f"{proc['id']} {proc['name']}", no_line=True, no_fill=True,
           size=12 / 72, bold=True, halign=0)
    # pool and lanes
    pg.box(pool["x"], pool["y"], pool["w"], pool["h"], "", no_fill=True, line_w=1.25)
    pg.box(pool["x"], pool["y"], 30, pool["h"], cat["guide"]["name"], fill="#F2F2F2", angle=math.pi / 2, size=9 / 72, bold=True)
    for r, b in L["lane_boxes"].items():
        pg.box(b["x"], b["y"], b["w"], b["h"], "", no_fill=True)
        pg.box(b["x"], b["y"], 30, b["h"], roles[r]["name"], fill="#F7F7F7", angle=math.pi / 2, size=8 / 72)
    sid_of = {}
    for st in proc["steps"]:
        b = L["boxes"][st["id"]]
        kind = shape_kind(st["type"])
        lane = roles[st["lane"]]
        data = [("Catalog ID", st["full_id"]), ("Step Type", st["type"]), ("Lane", lane["name"]),
                ("Source", step_src(cat, st)), ("Application Service", st.get("app_service")), ("Notes", st.get("notes"))]
        if kind == "task":
            fill = "#EEF2FB" if lane["kind"] == "system" else "#FFFFFF"
            sid_of[st["id"]] = pg.box(b["x"], b["y"], b["w"], b["h"], step_label(st), fill=fill, rounding=0.08, data=data)
        else:
            geom = "diamond" if kind == "gateway" else "ellipse"
            fill = "#FFF4D6" if kind == "gateway" else "#E8F4EA"
            lw = 2.25 if st["type"] == "endEvent" else 0.75
            sid_of[st["id"]] = pg.box(b["x"], b["y"], b["w"], b["h"], "", fill=fill, geom=geom, line_w=lw, data=data)
            pg.box(b["cx"] - 70, b["y"] + b["h"] + 3, 140, 34, step_label(st), no_line=True, no_fill=True,
                   size=7 / 72, valign=0)
    for e in L["edges"]:
        pg.connector(e["pts"], sid_of[e["src"]], sid_of[e["dst"]], e["label"])
    return pg


def _index_page(cat, procs):
    lines = [f"{cat['guide']['id']} {cat['guide']['name']} — {cat['guide']['title']}", ""]
    lines += [f"{p['id']}  {p['name']}  ({len(p['steps'])} steps, status {p['status']})" for p in procs]
    lines += ["", "Generated from the process catalog; edit the catalog and regenerate rather than editing flows here.",
              "Step shapes carry Shape Data (Catalog ID, Source, Notes). Connectors are glued Dynamic connectors."]
    h = 60 + 18 * len(lines)
    pg = Page(11, max(8.5, h / PX + 2 * MARGIN))
    pg.box(0, 0, 900, 30, "Contents", no_line=True, no_fill=True, size=14 / 72, bold=True, halign=0)
    pg.box(0, 40, 900, 18 * len(lines), "\n".join(lines), no_line=True, no_fill=True, size=10 / 72, halign=0, valign=0)
    return pg


TEMPLATE = Path(__file__).parent / "templates" / "visio_base.vsdx"
KEEP_PARTS = ["visio/document.xml", "visio/masters/masters.xml", "visio/masters/master1.xml",
              "visio/masters/_rels/masters.xml.rels", "visio/windows.xml"]


def _page_sheet(pg):
    return ('<PageSheet LineStyle="0" FillStyle="0" TextStyle="0">'
            f'{_cell("PageWidth", f"{pg.w:.4f}")}{_cell("PageHeight", f"{pg.h:.4f}")}'
            f'{_cell("ShdwOffsetX", "0.125")}{_cell("ShdwOffsetY", "-0.125")}'
            '<Cell N="PageScale" V="1" U="IN"/><Cell N="DrawingScale" V="1" U="IN"/>'
            f'{_cell("DrawingSizeType", "0")}{_cell("DrawingScaleType", "0")}{_cell("InhibitSnap", "0")}'
            f'{_cell("UIVisibility", "0")}{_cell("ShdwType", "0")}{_cell("DrawingResizeType", "1")}{_cell("PageShapeSplit", "1")}'
            '<Section N="Layer"><Row IX="0"><Cell N="Name" V="Connector"/><Cell N="Color" V="255"/><Cell N="Status" V="0"/>'
            '<Cell N="Visible" V="1"/><Cell N="Print" V="1"/><Cell N="Active" V="0"/><Cell N="Lock" V="0"/><Cell N="Snap" V="1"/>'
            '<Cell N="Glue" V="1"/><Cell N="NameUniv" V="Connector"/><Cell N="ColorTrans" V="0"/></Row></Section>'
            '</PageSheet>')


def write_vsdx(cat, out: Path) -> Path:
    procs = [p for _, p in iter_processes(cat) if is_process_flow(p)]
    pages = [("Contents", _index_page(cat, procs))] + [(p["id"], _flow_page(cat, p)) for p in procs]
    tpl = zipfile.ZipFile(TEMPLATE)
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    ct = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/visio/document.xml" ContentType="application/vnd.ms-visio.drawing.main+xml"/>'
          '<Override PartName="/visio/masters/masters.xml" ContentType="application/vnd.ms-visio.masters+xml"/>'
          '<Override PartName="/visio/masters/master1.xml" ContentType="application/vnd.ms-visio.master+xml"/>'
          '<Override PartName="/visio/pages/pages.xml" ContentType="application/vnd.ms-visio.pages+xml"/>']
    ct += [f'<Override PartName="/visio/pages/page{i}.xml" ContentType="application/vnd.ms-visio.page+xml"/>'
           for i in range(1, len(pages) + 1)]
    ct += ['<Override PartName="/visio/windows.xml" ContentType="application/vnd.ms-visio.windows+xml"/>'
           '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
           '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
           '</Types>']
    rels = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{rel_ns}">'
            '<Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/document" Target="visio/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            '</Relationships>')
    doc_rels = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{rel_ns}">'
                '<Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/masters" Target="masters/masters.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.microsoft.com/visio/2010/relationships/pages" Target="pages/pages.xml"/>'
                '<Relationship Id="rId3" Type="http://schemas.microsoft.com/visio/2010/relationships/windows" Target="windows.xml"/>'
                '</Relationships>')
    pages_xml = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Pages xmlns="{NS}" xmlns:r="{RNS}" xml:space="preserve">']
    pages_rels = [f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{rel_ns}">']
    for i, (name, pg) in enumerate(pages, 1):
        pages_xml.append(f'<Page ID="{i - 1}" NameU="{_x(name)}" IsCustomNameU="1" Name="{_x(name)}" IsCustomName="1">'
                         f'{_page_sheet(pg)}<Rel r:id="rId{i}"/></Page>')
        pages_rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.microsoft.com/visio/2010/relationships/page" Target="page{i}.xml"/>')
    pages_xml.append("</Pages>")
    pages_rels.append("</Relationships>")
    page_rel = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{rel_ns}">'
                '<Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/master" Target="../masters/master1.xml"/>'
                '</Relationships>')
    g = cat["guide"]
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + _x(f"{g['id']} {g['name']} process flows") +
            '</dc:title><dc:creator>rexflow</dc:creator></cp:coreProperties>')
    names = "".join(f"<vt:lpstr>{_x(n)}</vt:lpstr>" for n, _ in pages)
    app = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties '
           'xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
           'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><Template></Template>'
           '<Application>Microsoft Visio</Application><ScaleCrop>false</ScaleCrop><HeadingPairs><vt:vector size="4" baseType="variant">'
           f'<vt:variant><vt:lpstr>Pages</vt:lpstr></vt:variant><vt:variant><vt:i4>{len(pages)}</vt:i4></vt:variant>'
           '<vt:variant><vt:lpstr>Masters</vt:lpstr></vt:variant><vt:variant><vt:i4>1</vt:i4></vt:variant></vt:vector></HeadingPairs>'
           f'<TitlesOfParts><vt:vector size="{len(pages) + 1}" baseType="lpstr">{names}<vt:lpstr>Dynamic connector</vt:lpstr>'
           '</vt:vector></TitlesOfParts><LinksUpToDate>false</LinksUpToDate><SharedDoc>false</SharedDoc>'
           '<HyperlinksChanged>false</HyperlinksChanged><AppVersion>16.0000</AppVersion></Properties>')
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "".join(ct))
        z.writestr("_rels/.rels", rels)
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app)
        for part in KEEP_PARTS:
            z.writestr(part, tpl.read(part))
        z.writestr("visio/_rels/document.xml.rels", doc_rels)
        z.writestr("visio/pages/pages.xml", "".join(pages_xml))
        z.writestr("visio/pages/_rels/pages.xml.rels", "".join(pages_rels))
        for i, (_, pg) in enumerate(pages, 1):
            z.writestr(f"visio/pages/page{i}.xml", pg.xml())
            z.writestr(f"visio/pages/_rels/page{i}.xml.rels", page_rel)
    return out
