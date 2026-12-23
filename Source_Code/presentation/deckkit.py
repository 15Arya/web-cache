"""Drawing helpers for the journey deck (python-pptx). Used by build_journey_deck.py."""
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

NAVY = RGBColor(0x14, 0x21, 0x3D)
TEAL = RGBColor(0x0E, 0x7C, 0x86)
TEAL_L = RGBColor(0xDC, 0xEF, 0xF0)
AMBER = RGBColor(0xE8, 0x8F, 0x12)
AMBER_L = RGBColor(0xFC, 0xEE, 0xD6)
RED = RGBColor(0xD6, 0x3F, 0x3E)
RED_L = RGBColor(0xF9, 0xE0, 0xDF)
GREEN = RGBColor(0x23, 0x9A, 0x62)
GREEN_L = RGBColor(0xDD, 0xF2, 0xE7)
BLUE = RGBColor(0x2A, 0x78, 0xD6)
LIGHT = RGBColor(0xF1, 0xF4, 0xF8)
LINE = RGBColor(0xD5, 0xDB, 0xE3)
MID = RGBColor(0x5B, 0x67, 0x7A)
GRAY = RGBColor(0x9A, 0xA3, 0xB0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ICE = RGBColor(0xB9, 0xD8, 0xDC)
HEAD, BODY, MONO = "Cambria", "Calibri", "Courier New"

SECTIONS = ["Background", "Extension 1", "Extension 2", "Cost", "Go cache", "Real world", "Verdict"]
FOOTER = "SIEVE → SIEVE-AD  ·  COL724/COL7524 Advanced Computer Networks"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
_count = [0]


def hexs(c):
    return str(c)


# ---------- text ----------
def _runs(p, line, size, color, bold, font, italic):
    parts = line.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run()
        r.text = part
        f = r.font
        f.size, f.name, f.italic = Pt(size), font, italic
        f.bold = (not bold) if i % 2 == 1 else bold
        f.color.rgb = color


def text(s, x, y, w, h, lines, size=16, color=NAVY, bold=False, align=PP_ALIGN.LEFT,
         font=BODY, anchor=MSO_ANCHOR.TOP, italic=False, bullets=False, space=6, line_spacing=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    lines = lines if isinstance(lines, list) else [lines]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        if line_spacing:
            p.line_spacing = line_spacing
        if bullets:
            _bullet(p, size)
        _runs(p, line, size, color, bold, font, italic)
    return tb


def _bullet(p, size):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(Pt(size * 1.1))))
    pPr.set("indent", str(-int(Pt(size * 1.1))))
    clr = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(clr, qn("a:srgbClr"), val=hexs(TEAL))
    etree.SubElement(pPr, qn("a:buFont"), typeface="Arial")
    etree.SubElement(pPr, qn("a:buChar"), char="•")


# ---------- shapes ----------
def shape(s, x, y, w, h, fill=LIGHT, kind=MSO_SHAPE.ROUNDED_RECTANGLE, line=None, radius=0.08, lw=1.5):
    sh = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.shadow.inherit = False
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(lw)
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    return sh


def label(s, x, y, w, h, lines, fill=LIGHT, color=NAVY, size=15, bold=False,
          kind=MSO_SHAPE.ROUNDED_RECTANGLE, line=None, align=PP_ALIGN.CENTER, font=BODY,
          first_bold=True, anchor=MSO_ANCHOR.MIDDLE, radius=0.08, margin=0.1):
    sh = shape(s, x, y, w, h, fill, kind, line, radius)
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    tf.vertical_anchor = anchor
    lines = lines if isinstance(lines, list) else [lines]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        _runs(p, ln, size if i == 0 else max(size - 2, 11), color,
              bold or (first_bold and i == 0 and len(lines) > 1), font, False)
    return sh


def arrow(s, x1, y1, x2, y2, color=MID, width=2.0, dash=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    if dash:
        etree.SubElement(ln, qn("a:prstDash"), val="dash")
    etree.SubElement(ln, qn("a:tailEnd"), type="triangle", w="med", len="med")
    return c


def line(s, x1, y1, x2, y2, color=LINE, width=1.5):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    return c


def circle(s, x, y, d, txt, fill=TEAL, color=WHITE, size=14, line=None):
    return label(s, x, y, d, d, txt, fill=fill, color=color, size=size, bold=True,
                 kind=MSO_SHAPE.OVAL, line=line, margin=0)


def pic(s, path, x, y, w, h, align="center"):
    iw, ih = Image.open(path).size
    r = min(w / iw, h / ih)
    pw, ph = iw * r, ih * r
    px = x + (w - pw) / 2 if align == "center" else x
    py = y + (h - ph) / 2
    return s.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))


def stat(s, x, y, w, h, big, small, fill=LIGHT, color=TEAL, big_size=36, small_color=NAVY, small_size=13):
    shape(s, x, y, w, h, fill)
    text(s, x + 0.15, y + 0.12, w - 0.3, h * 0.55, big, size=big_size, color=color, bold=True,
         font=HEAD, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER, space=0)
    text(s, x + 0.15, y + 0.12 + h * 0.55, w - 0.3, h * 0.42 - 0.2, small, size=small_size,
         color=small_color, align=PP_ALIGN.CENTER, space=2)


def code(s, x, y, w, h, src, size=14):
    shape(s, x, y, w, h, NAVY, radius=0.04)
    tb = text(s, x + 0.25, y + 0.2, w - 0.5, h - 0.4, src.split("\n"), size=size, color=WHITE,
              font=MONO, space=1)
    for p in tb.text_frame.paragraphs:
        for r in p.runs:
            if r.text.lstrip().startswith("#") or "//" in r.text:
                pass
    return tb


def table(s, x, y, w, rows, col_w=None, size=13, row_h=0.36, header_fill=NAVY, highlight=None,
          first_col_bold=True, aligns=None):
    nr, nc = len(rows), len(rows[0])
    gt = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    tbl = gt.table
    tblPr = tbl._tbl.tblPr
    for a in ("bandRow", "firstRow"):
        tblPr.set(a, "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is not None:
        sid.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # No Style, Table Grid
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Inches(cw)
    for r in range(nr):
        tbl.rows[r].height = Inches(row_h)
        for c in range(nc):
            cell = tbl.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
            elif highlight and r in highlight:
                cell.fill.fore_color.rgb = highlight[r]
            else:
                cell.fill.fore_color.rgb = WHITE if r % 2 else LIGHT
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = (aligns[c] if aligns else (PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER))
            _runs(p, str(rows[r][c]), size, WHITE if r == 0 else NAVY,
                  r == 0 or (first_col_bold and c == 0), BODY, False)
            _cell_border(cell)
    return gt


def _cell_border(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        ln = etree.SubElement(tcPr, qn(tag), w="6350")
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=hexs(LINE))
    # a:solidFill for the cell must come after borders; move it
    fill = tcPr.find(qn("a:solidFill"))
    if fill is not None:
        tcPr.remove(fill)
        tcPr.append(fill)


# ---------- charts ----------
def bar_chart(s, x, y, w, h, cats, series, horizontal=True, colors=None, point_colors=None,
              number_format='0.0', stacked=False, legend=False, title=None, max_v=None, min_v=None,
              label_size=12, gap=60, show_values=True, axis_visible=True):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    if stacked:
        kind = XL_CHART_TYPE.BAR_STACKED if horizontal else XL_CHART_TYPE.COLUMN_STACKED
    else:
        kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    gf = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.font.size = Pt(label_size)
    ch.font.name = BODY
    ch.font.color.rgb = NAVY
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(label_size)
    if title:
        ch.has_title = True
        ch.chart_title.text_frame.text = title
        tp = ch.chart_title.text_frame.paragraphs[0]
        tp.runs[0].font.size = Pt(label_size + 1)
        tp.runs[0].font.bold = True
        tp.runs[0].font.color.rgb = NAVY
    else:
        ch.has_title = False
    plot = ch.plots[0]
    plot.gap_width = gap
    if stacked:
        plot.overlap = 100
    if show_values:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.number_format = number_format
        dl.number_format_is_linked = False
        dl.font.size = Pt(label_size)
        dl.position = XL_LABEL_POSITION.CENTER if stacked else XL_LABEL_POSITION.OUTSIDE_END
    va = ch.value_axis
    va.has_major_gridlines = False
    va.visible = axis_visible
    va.tick_labels.font.size = Pt(label_size - 1)
    va.tick_labels.font.color.rgb = MID
    va.format.line.fill.background()
    if max_v is not None:
        va.maximum_scale = max_v
    if min_v is not None:
        va.minimum_scale = min_v
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(label_size)
    ca.tick_labels.font.color.rgb = NAVY
    ca.format.line.color.rgb = LINE
    ca.has_major_gridlines = False
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    if horizontal:
        ca.reverse_order = True
        # keep value axis at the bottom after reversing
        crosses = va._element if False else None
    for i, ser in enumerate(plot.series):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = (colors or [TEAL, GRAY, AMBER, RED])[i]
        ser.invert_if_negative = False
        if stacked and show_values:
            ser.data_labels.show_value = True
            ser.data_labels.font.size = Pt(label_size)
            ser.data_labels.font.color.rgb = WHITE
            ser.data_labels.font.bold = True
            ser.data_labels.number_format = number_format
            ser.data_labels.number_format_is_linked = False
            ser.data_labels.position = XL_LABEL_POSITION.CENTER
    if point_colors:
        for i, col in point_colors.items():
            pt = plot.series[0].points[i]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = col
    return ch


# ---------- slide frames ----------
def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


def _num(s, dark=False):
    _count[0] += 1
    text(s, 12.23, 7.02, 0.5, 0.3, str(_count[0]), size=11, color=ICE if dark else GRAY,
         align=PP_ALIGN.RIGHT)


def _bg(s, color):
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = color


def tracker(s, sec, dark=False):
    """The journey strip: 7 pills, current section highlighted."""
    pw, gap = 0.80, 0.05
    x0 = 12.73 - (pw * 7 + gap * 6)
    for i, name in enumerate(SECTIONS):
        x = x0 + i * (pw + gap)
        if i == sec:
            fill, col, ln = TEAL, WHITE, None
        elif i < sec:
            fill, col, ln = (RGBColor(0x2B, 0x3A, 0x5C) if dark else TEAL_L), (WHITE if dark else TEAL), None
        else:
            fill, col, ln = (NAVY if dark else WHITE), (GRAY if dark else GRAY), (RGBColor(0x3A, 0x48, 0x66) if dark else LINE)
        sh = label(s, x, 0.3, pw, 0.27, name, fill=fill, color=col, size=9, bold=(i == sec),
                   line=ln, radius=0.5, margin=0.02)
        sh.line.width = Pt(0.75)


def content(sec, kicker, title, dark=False):
    s = prs.slides.add_slide(BLANK)
    _bg(s, NAVY if dark else WHITE)
    if sec is not None:
        tracker(s, sec, dark)
    text(s, 0.6, 0.33, 6.0, 0.3, kicker.upper(), size=12, color=ICE if dark else TEAL, bold=True)
    text(s, 0.6, 0.72, 12.1, 0.75, title, size=30, color=WHITE if dark else NAVY, bold=True, font=HEAD,
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.6, 7.02, 9.0, 0.3, FOOTER, size=10, color=ICE if dark else GRAY)
    _num(s, dark)
    return s


def bridge_panel(s, learned, question, next_sec):
    """Right-hand navy panel used on the last slide of each section."""
    x, y, w, h = 9.0, 1.75, 3.73, 5.0
    shape(s, x, y, w, h, NAVY, radius=0.05)
    text(s, x + 0.3, y + 0.3, w - 0.6, 0.3, "WHAT WE NOW KNOW", size=11, color=ICE, bold=True)
    text(s, x + 0.3, y + 0.65, w - 0.6, 1.7, learned, size=14, color=WHITE, space=5)
    line(s, x + 0.3, y + 2.5, x + w - 0.3, y + 2.5, color=RGBColor(0x3A, 0x48, 0x66), width=1)
    text(s, x + 0.3, y + 2.7, w - 0.6, 0.3, "NEXT QUESTION", size=11, color=AMBER, bold=True)
    text(s, x + 0.3, y + 3.05, w - 0.6, 1.3, question, size=17, color=WHITE, bold=True, font=HEAD)
    label(s, x + 0.3, y + h - 0.7, w - 0.6, 0.42, f"→  Section {next_sec + 1}: {SECTIONS[next_sec]}",
          fill=TEAL, color=WHITE, size=13, bold=True, radius=0.5)


def save(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    prs.save(path)
    return _count[0]
