"""The ATS CV layout: one clean, single-column template every CV is rendered in.

This file holds ONLY the layout (fonts, colours, spacing, section order). No
person's details live here -- the content always comes from the user's own
profile in the local database, which is never committed. So anyone using the
app gets the same proven ATS format, filled with their own facts.

Layout, top to bottom:
    NAME                       (letter-spaced capitals, accent colour, centred)
    Headline                   (bold)
    Location | Phone | Email   (grey)
    Website | LinkedIn         (grey)
    Availability note          (grey italic, optional)
    PROFESSIONAL SUMMARY       (spaced capitals + rule, accent colour)
    CORE COMPETENCIES          ("Category: skill, skill, ...")
    PROFESSIONAL EXPERIENCE    ("Role | Company", italic "Location | Dates",
                                italic one-line context, bullets)
    EDUCATION & CERTIFICATIONS ("Degree — School | Date")
    LANGUAGES                  (optional)

ATS rules kept throughout: real text (no images or text boxes), one column,
no tables, standard section names, simple bullets, a standard font.
"""
from __future__ import annotations

import re
from pathlib import Path

TEMPLATE = {
    "accent": "#24406B",       # name, section headings, company names
    "ink": "#1E1E1E",          # body text
    "muted": "#666666",        # contact lines, location/dates, context lines
    "rule": "#24406B",
    "page": "letter",
    "margins_in": (0.75, 0.75, 0.6, 0.6),  # left, right, top, bottom
    "sizes": {
        "name": 20, "headline": 11, "contact": 9.5, "heading": 11,
        "body": 10, "role": 10.5, "meta": 9.5,
    },
    "name_spacing": 2.2,       # points between letters in the name
    "heading_spacing": 1.2,    # points between letters in section headings
    "sections": {
        "summary": "Professional Summary",
        "skills": "Core Competencies",
        "experience": "Professional Experience",
        "education": "Education & Certifications",
        "languages": "Languages",
    },
}

FONT_DIR = Path(__file__).resolve().parent / "fonts" / "lato"

# Results and numbers ATS readers (and people) scan for: "6x", "11%", "44M+",
# "26,000+", "PKR 14M", "$1.2M". Bolded in the rendered CV.
_METRIC = re.compile(
    r"(?<![\w$])(?:(?:PKR|USD|EUR|GBP|AED|SAR|INR|Rs\.?|[$€£])\s?)?"
    r"\d[\d,.]*\s?(?:[xX]\b|%|[KMB]\+?(?![a-z])|\+)"
)


def _fonts() -> dict:
    """Register Lato (bundled, SIL Open Font License) for the PDF; fall back to
    Helvetica if the font files are missing."""
    try:
        from reportlab.lib.fonts import addMapping
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        files = {
            "Lato": "Lato-Regular.ttf",
            "Lato-Bold": "Lato-Bold.ttf",
            "Lato-Italic": "Lato-Italic.ttf",
            "Lato-BoldItalic": "Lato-BoldItalic.ttf",
        }
        if all((FONT_DIR / f).exists() for f in files.values()):
            registered = set(pdfmetrics.getRegisteredFontNames())
            for name, f in files.items():
                if name not in registered:
                    pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / f)))
            addMapping("Lato", 0, 0, "Lato")
            addMapping("Lato", 1, 0, "Lato-Bold")
            addMapping("Lato", 0, 1, "Lato-Italic")
            addMapping("Lato", 1, 1, "Lato-BoldItalic")
            return {"regular": "Lato", "bold": "Lato-Bold", "italic": "Lato-Italic"}
    except Exception:
        pass
    return {"regular": "Helvetica", "bold": "Helvetica-Bold", "italic": "Helvetica-Oblique"}


def esc(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def bold_metrics_markup(text: str) -> str:
    """Escape for reportlab and wrap metric tokens in <b>."""
    out, last = [], 0
    for m in _METRIC.finditer(text or ""):
        out.append(esc(text[last:m.start()]))
        out.append(f"<b>{esc(m.group(0))}</b>")
        last = m.end()
    out.append(esc((text or "")[last:]))
    return "".join(out)


def metric_spans(text: str) -> list[tuple[str, bool]]:
    """Split text into (piece, is_metric) runs -- for the Word version."""
    spans, last = [], 0
    for m in _METRIC.finditer(text or ""):
        if m.start() > last:
            spans.append((text[last:m.start()], False))
        spans.append((m.group(0), True))
        last = m.end()
    if last < len(text or ""):
        spans.append((text[last:], False))
    return spans


def _join(*parts: str, sep: str = "  |  ") -> str:
    return sep.join(p.strip() for p in parts if p and p.strip())


# ---------------------------------------------------------------- PDF ----

def build_pdf(cv: dict, path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

    t = TEMPLATE
    f = _fonts()
    accent = colors.HexColor(t["accent"])
    ink = colors.HexColor(t["ink"])
    muted = colors.HexColor(t["muted"])
    sz = t["sizes"]

    class SpacedLine(Flowable):
        """Letter-spaced text drawn as ONE string (PDF character spacing), so
        ATS readers still read 'JANE DOE', not 'J A N E D O E'. Optional rule
        underneath for section headings."""

        def __init__(self, text, font, size, color, spacing, center=False, rule=False):
            super().__init__()
            self.text, self.font, self.size = text, font, size
            self.color, self.spacing, self.center, self.rule = color, spacing, center, rule

        def wrap(self, aw, ah):
            self.aw = aw
            return aw, self.size + (6 if self.rule else 2)

        def draw(self):
            c = self.canv
            c.setFillColor(self.color)
            c.setFont(self.font, self.size)
            y = 5 if self.rule else 1
            if self.center:
                from reportlab.pdfbase.pdfmetrics import stringWidth

                w = stringWidth(self.text, self.font, self.size) + self.spacing * (len(self.text) - 1)
                c.drawString((self.aw - w) / 2, y, self.text, charSpace=self.spacing)
            else:
                c.drawString(0, y, self.text, charSpace=self.spacing)
            if self.rule:
                c.setStrokeColor(t["rule"] and colors.HexColor(t["rule"]))
                c.setLineWidth(0.9)
                c.line(0, 1, self.aw, 1)

    def st(name, **kw):
        base = dict(fontName=f["regular"], fontSize=sz["body"], leading=sz["body"] * 1.42, textColor=ink)
        base.update(kw)
        return ParagraphStyle(name, **base)

    headline = st("headline", fontName=f["bold"], fontSize=sz["headline"], alignment=1, spaceAfter=2)
    contact = st("contact", fontSize=sz["contact"], textColor=muted, alignment=1, leading=sz["contact"] * 1.35)
    note = st("note", fontName=f["italic"], fontSize=sz["contact"], textColor=muted, alignment=1)
    body = st("body", spaceAfter=3)
    comp = st("comp", spaceAfter=3)
    role = st("role", fontName=f["bold"], fontSize=sz["role"], spaceBefore=7, spaceAfter=0)
    meta = st("meta", fontName=f["italic"], fontSize=sz["meta"], textColor=muted, spaceAfter=0, leading=sz["meta"] * 1.35)
    bullet = st("bullet", leftIndent=16, bulletIndent=5, spaceAfter=2, bulletFontName=f["bold"])
    edu = st("edu", spaceAfter=1)

    lm, rm, tm, bm = t["margins_in"]
    doc = SimpleDocTemplate(
        str(path), pagesize=A4 if t["page"] == "a4" else letter,
        leftMargin=lm * inch, rightMargin=rm * inch, topMargin=tm * inch, bottomMargin=bm * inch,
        title=cv.get("name") or "CV", author=cv.get("name") or "",
    )
    hexa = t["accent"]
    story = []

    story.append(SpacedLine((cv.get("name") or "").upper(), f["bold"], sz["name"], accent, t["name_spacing"], center=True))
    story.append(Spacer(1, 4))
    if cv.get("title"):
        story.append(Paragraph(esc(cv["title"]), headline))
    for line in (cv.get("contact"), cv.get("contact2")):
        if line:
            story.append(Paragraph(esc(line), contact))
    if cv.get("availability"):
        story.append(Paragraph(esc(cv["availability"]), note))

    def heading(key):
        story.append(Spacer(1, 9))
        story.append(SpacedLine(t["sections"][key].upper(), f["bold"], sz["heading"], accent, t["heading_spacing"], rule=True))
        story.append(Spacer(1, 5))

    if cv.get("summary"):
        heading("summary")
        story.append(Paragraph(esc(cv["summary"]), body))

    if cv.get("skills_by_cat"):
        heading("skills")
        for cat, names in cv["skills_by_cat"]:
            story.append(Paragraph(f"<b>{esc(cat)}:</b> {esc(', '.join(names))}", comp))

    if cv.get("experiences"):
        heading("experience")
        for exp in cv["experiences"]:
            head = f"{esc(exp.get('role', ''))}"
            if exp.get("company"):
                head += f'  <font color="#999999">|</font>  <font color="{hexa}">{esc(exp["company"])}</font>'
            block = [Paragraph(head, role)]
            m = _join(exp.get("location", ""), exp.get("dates", ""))
            if m:
                block.append(Paragraph(esc(m), meta))
            if exp.get("context"):
                block.append(Paragraph(esc(exp["context"]), meta))
            bl = exp.get("bullets") or []
            if bl:
                block.append(Spacer(1, 2))
                block.append(Paragraph(bold_metrics_markup(bl[0]), bullet, bulletText="•"))
            story.append(KeepTogether(block))  # never strand a role title at a page end
            for b in bl[1:]:
                story.append(Paragraph(bold_metrics_markup(b), bullet, bulletText="•"))

    edus = cv.get("education") or []
    certs = cv.get("certifications") or []
    if edus or certs:
        heading("education")
        for e in edus:
            where = ", ".join(x for x in [e.get("school"), e.get("location")] if x)
            line = f"<b>{esc(e.get('degree', ''))}</b>"
            if where:
                line += f"  —  {esc(where)}"
            if e.get("dates"):
                line += f'  <font color="#999999">|</font>  {esc(e["dates"])}'
            story.append(Paragraph(line, edu))
        for c in certs:
            line = f"<b>{esc(c.get('name', ''))}</b>"
            if c.get("issuer"):
                line += f"  —  {esc(c['issuer'])}"
            if c.get("date"):
                line += f'  <font color="#999999">|</font>  {esc(c["date"])}'
            story.append(Paragraph(line, edu))

    if cv.get("languages"):
        heading("languages")
        story.append(Paragraph(esc(", ".join(cv["languages"])), body))

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story)


# --------------------------------------------------------------- DOCX ----

def build_docx(cv: dict, path: Path) -> None:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    t = TEMPLATE
    sz = t["sizes"]

    def rgb(hexa):
        h = hexa.lstrip("#")
        return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    ACCENT, INK, MUTED = rgb(t["accent"]), rgb(t["ink"]), rgb(t["muted"])
    FONT = "Lato"  # Word falls back to a standard sans font if Lato is not installed

    d = docx.Document()
    sec = d.sections[0]
    lm, rm, tm, bm = t["margins_in"]
    sec.left_margin, sec.right_margin = Inches(lm), Inches(rm)
    sec.top_margin, sec.bottom_margin = Inches(tm), Inches(bm)
    normal = d.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(sz["body"])
    normal.font.color.rgb = INK
    normal.paragraph_format.space_after = Pt(2)
    normal.paragraph_format.line_spacing = 1.15

    def para(align=None, after=2, before=0):
        p = d.add_paragraph()
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.space_before = Pt(before)
        return p

    def run(p, text, size=None, bold=False, italic=False, color=None, spacing=None):
        r = p.add_run(text)
        r.font.name = FONT
        r.font.size = Pt(size or sz["body"])
        r.bold, r.italic = bold, italic
        if color is not None:
            r.font.color.rgb = color
        if spacing:
            rpr = r._element.get_or_add_rPr()
            sp = OxmlElement("w:spacing")
            sp.set(qn("w:val"), str(int(spacing * 20)))  # twentieths of a point
            rpr.append(sp)
        return r

    def bottom_rule(p):
        ppr = p._p.get_or_add_pPr()
        bdr = OxmlElement("w:pBdr")
        b = OxmlElement("w:bottom")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "8")
        b.set(qn("w:space"), "2")
        b.set(qn("w:color"), t["rule"].lstrip("#"))
        bdr.append(b)
        ppr.append(bdr)

    def heading(key):
        p = para(after=4, before=10)
        run(p, t["sections"][key].upper(), size=sz["heading"], bold=True, color=ACCENT, spacing=t["heading_spacing"])
        bottom_rule(p)

    run(para("center", after=2), (cv.get("name") or "").upper(), size=sz["name"], bold=True, color=ACCENT, spacing=t["name_spacing"])
    if cv.get("title"):
        run(para("center", after=1), cv["title"], size=sz["headline"], bold=True)
    for line in (cv.get("contact"), cv.get("contact2")):
        if line:
            run(para("center", after=0), line, size=sz["contact"], color=MUTED)
    if cv.get("availability"):
        run(para("center", after=0), cv["availability"], size=sz["contact"], italic=True, color=MUTED)

    if cv.get("summary"):
        heading("summary")
        run(para(after=2), cv["summary"])

    if cv.get("skills_by_cat"):
        heading("skills")
        for cat, names in cv["skills_by_cat"]:
            p = para(after=2)
            run(p, f"{cat}: ", bold=True)
            run(p, ", ".join(names))

    if cv.get("experiences"):
        heading("experience")
        for exp in cv["experiences"]:
            p = para(after=0, before=6)
            p.paragraph_format.keep_with_next = True
            run(p, exp.get("role", ""), size=sz["role"], bold=True)
            if exp.get("company"):
                run(p, "  |  ", size=sz["role"], color=MUTED)
                run(p, exp["company"], size=sz["role"], bold=True, color=ACCENT)
            m = _join(exp.get("location", ""), exp.get("dates", ""))
            if m:
                mp = para(after=0)
                mp.paragraph_format.keep_with_next = True
                run(mp, m, size=sz["meta"], italic=True, color=MUTED)
            if exp.get("context"):
                cp = para(after=1)
                cp.paragraph_format.keep_with_next = True
                run(cp, exp["context"], size=sz["meta"], italic=True, color=MUTED)
            for b in exp.get("bullets") or []:
                bp = d.add_paragraph(style="List Bullet")
                bp.paragraph_format.space_after = Pt(1)
                for piece, is_metric in metric_spans(b):
                    run(bp, piece, bold=is_metric)

    edus = cv.get("education") or []
    certs = cv.get("certifications") or []
    if edus or certs:
        heading("education")
        for e in edus:
            p = para(after=1)
            run(p, e.get("degree", ""), bold=True)
            where = ", ".join(x for x in [e.get("school"), e.get("location")] if x)
            if where:
                run(p, f"  —  {where}", color=MUTED)
            if e.get("dates"):
                run(p, f"  |  {e['dates']}", color=MUTED)
        for c in certs:
            p = para(after=1)
            run(p, c.get("name", ""), bold=True)
            if c.get("issuer"):
                run(p, f"  —  {c['issuer']}", color=MUTED)
            if c.get("date"):
                run(p, f"  |  {c['date']}", color=MUTED)

    if cv.get("languages"):
        heading("languages")
        run(para(), ", ".join(cv["languages"]))

    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(path))
