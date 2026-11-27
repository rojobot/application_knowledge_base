// Word copy of a workshop briefing pack written by workshop_briefing.py (landscape Letter).
//   node briefing_docx.js ../../dist/web/output/by_application/OFC/_shared/briefings/Workshop_Briefing_ERP.md [more .md files]
// Writes the .docx next to each .md. Needs the docx package (`npm install docx`).
// Handles the markdown the generator writes: # and ## headings, paragraphs, *italic* lines, **bold** captions and
// spans, `code`, bullet lists and pipe tables.
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, HeadingLevel,
  PageOrientation, LevelFormat, BorderStyle, Footer, AlignmentType, PageNumber,
} = require('docx');

const FONT = 'Arial';
const ACCENT = '1F4E79';
const PAGE_W = 15840, MARGIN = 1080, CONTENT_W = PAGE_W - 2 * MARGIN;

function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith('**')) out.push(new TextRun({ text: t.slice(2, -2), ...base, bold: true }));
    else if (t.startsWith('`')) out.push(new TextRun({ text: t.slice(1, -1), ...base, font: 'Consolas' }));
    else out.push(new TextRun({ text: t.slice(1, -1), ...base, italics: true }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const splitRow = (l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());

// Relative column weights by header, so the long text columns get the room.
const WEIGHT = {
  Item: 40, Count: 12, Module: 16, Status: 14, 'Why it needs a decision': 34, 'Opening question': 34, Decision: 8,
  Rows: 5, 'Why they need a decision': 32, Examples: 26, 'Linked questions': 18, Open: 5,
  ID: 9, Issue: 24, Detail: 52, Fact: 20, Owner: 8, 'Current value': 36, Source: 26,
  Questionnaire: 34, Questions: 8, 'Feeds catalogs': 24, Readiness: 14,
};

function table(rows) {
  const header = rows[0];
  const raw = header.map((h) => WEIGHT[h] ?? 12);
  const sum = raw.reduce((a, b) => a + b, 0);
  const cols = raw.map((r) => Math.floor((r / sum) * CONTENT_W));
  cols[cols.length - 1] += CONTENT_W - cols.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: 'BFBFBF' };
  const borders = { top: border, bottom: border, left: border, right: border };
  const cell = (text, i, head, zebra) => new TableCell({
    width: { size: cols[i], type: WidthType.DXA },
    borders,
    shading: head ? { type: ShadingType.CLEAR, color: 'auto', fill: ACCENT }
      : zebra ? { type: ShadingType.CLEAR, color: 'auto', fill: 'F2F6FA' } : undefined,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    children: [new Paragraph({ spacing: { after: 0 },
      children: runs(text, head ? { bold: true, color: 'FFFFFF', size: 16 } : { size: 16 }) })],
  });
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: cols,
    rows: rows.map((r, ri) => new TableRow({
      tableHeader: ri === 0,
      cantSplit: true,
      children: header.map((_, i) => cell(r[i] ?? '', i, ri === 0, ri > 0 && ri % 2 === 0)),
    })),
  });
}

function convert(src) {
  const lines = fs.readFileSync(src, 'utf8').split(/\r?\n/);
  const title = (lines.find((l) => l.startsWith('# ')) || '# Workshop briefing').slice(2);
  const body = [];
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (!l.trim()) continue;
    if (l.startsWith('# ')) body.push(new Paragraph({ heading: HeadingLevel.TITLE, children: runs(l.slice(2)) }));
    else if (l.startsWith('## ')) body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: runs(l.slice(3)) }));
    else if (/^- /.test(l)) body.push(new Paragraph({ numbering: { reference: 'bullets', level: 0 }, children: runs(l.slice(2)) }));
    else if (l.startsWith('|')) {
      const rows = [];
      while (i < lines.length && lines[i].startsWith('|')) {
        if (!/^\|[\s|:-]+\|$/.test(lines[i].trim())) rows.push(splitRow(lines[i]));
        i++;
      }
      i--;
      body.push(table(rows));
      body.push(new Paragraph({ spacing: { after: 60 }, children: [] }));
    } else {
      // A line that is only bold text captions the table below it.
      const caption = /^\*\*[^*]+\*\*$/.test(l.trim());
      body.push(new Paragraph({ keepNext: caption,
        spacing: caption ? { before: 160, after: 80 } : undefined, children: runs(l) }));
    }
  }
  const doc = new Document({
    creator: 'ERP Discovery',
    title,
    styles: {
      default: { document: { run: { font: FONT, size: 20 }, paragraph: { spacing: { after: 100 } } } },
      paragraphStyles: [
        { id: 'Title', name: 'Title', basedOn: 'Normal', next: 'Normal',
          run: { size: 36, bold: true, color: ACCENT }, paragraph: { spacing: { after: 160 } } },
        { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true,
          run: { size: 26, bold: true, color: ACCENT },
          paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 0 } },
      ],
    },
    numbering: { config: [{ reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•',
      alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 260 } } } }] }] },
    sections: [{
      properties: { page: { size: { width: 12240, height: PAGE_W, orientation: PageOrientation.LANDSCAPE },
        margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
        new TextRun({ text: `${title}  |  Privileged and confidential  |  Page `, size: 16, color: '808080' }),
        new TextRun({ children: [PageNumber.CURRENT], size: 16, color: '808080' })] })] }) },
      children: body,
    }],
  });
  const out = src.replace(/\.md$/, '.docx');
  return Packer.toBuffer(doc).then((b) => { fs.writeFileSync(out, b); console.log('wrote', path.basename(out)); });
}

Promise.all(process.argv.slice(2).map(convert)).catch((e) => { console.error(e); process.exit(1); });
