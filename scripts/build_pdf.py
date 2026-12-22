#!/usr/bin/env python3
"""
Build publication-grade A5 PDF editions of 'Code, Capital & Freedom' (DE & EN).

Usage:
    python3 scripts/build_pdf.py [--version v1.0] [--lang all|de|en] [--outdir dist]

Requirements:
    pip install reportlab pillow
"""

import argparse
import glob
import os
import re
import sys
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    HRFlowable,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Color Palette (Editorial Navy / Slate)
NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
ACCENT = colors.HexColor("#1D4ED8")
RULE = colors.HexColor("#CBD5E1")
QUOTE_BG = colors.HexColor("#F8FAFC")
CODE_BG = colors.HexColor("#F1F5F9")
TABLE_HEAD_BG = colors.HexColor("#0F172A")
TABLE_ALT_BG = colors.HexColor("#F8FAFC")


def find_font(candidates):
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def register_fonts():
    """Register editorial serif (Gelasio/DejaVu), sans (Inter/DejaVu), and mono (JetBrains/DejaVu)."""
    fonts = {
        "Body": [
            "/usr/share/fonts/truetype/gelasio-zorin-os/Gelasio-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        ],
        "Body-Bold": [
            "/usr/share/fonts/truetype/gelasio-zorin-os/Gelasio-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        ],
        "Body-Italic": [
            "/usr/share/fonts/truetype/gelasio-zorin-os/Gelasio-Italic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        ],
        "Body-BoldItalic": [
            "/usr/share/fonts/truetype/gelasio-zorin-os/Gelasio-BoldItalic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        ],
        "Sans": [
            "/usr/share/fonts/truetype/inter-zorin-os/Inter-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ],
        "Sans-Bold": [
            "/usr/share/fonts/truetype/inter-zorin-os/Inter-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ],
        "Sans-Italic": [
            "/usr/share/fonts/truetype/inter-zorin-os/Inter-Italic.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ],
        "Math": [
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
        ],
        "Mono": [
            "/usr/share/fonts/truetype/jetbrains-mono-zorin-os/JetBrainsMono-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ],
    }

    for name, paths in fonts.items():
        found = find_font(paths)
        if not found:
            raise RuntimeError(f"Could not locate TTF font for {name}. Checked: {paths}")
        pdfmetrics.registerFont(TTFont(name, found))

    pdfmetrics.registerFontFamily(
        "Body",
        normal="Body",
        bold="Body-Bold",
        italic="Body-Italic",
        boldItalic="Body-BoldItalic",
    )
    pdfmetrics.registerFontFamily(
        "Sans",
        normal="Sans",
        bold="Sans-Bold",
        italic="Sans-Italic",
        boldItalic="Sans-Bold",
    )


def latex_to_unicode(expr: str) -> str:
    """Convert LaTeX math expressions in the manuscript into crisp typographic Unicode."""
    s = expr.strip()
    # Handle \lim_{a \to b}
    s = re.sub(
        r"\\lim_\{([^}]+)\}",
        lambda m: "lim (" + latex_to_unicode(m.group(1)) + ")  ",
        s,
    )
    s = re.sub(r"\\text\{([^}]+)\}", r"\1", s)
    replacements = [
        (r"\to", "→"),
        (r"\infty", "∞"),
        (r"\Delta", "Δ"),
        (r"\times", "×"),
        (r"\cdot", "·"),
        (r"\pm", "±"),
        (r"\%", "%"),
        (r"\,", " "),
        (r"\approx", "≈"),
        (r"\neq", "≠"),
        (r"\leq", "≤"),
        (r"\geq", "≥"),
        (r"\\", ""),
    ]
    for src, dst in replacements:
        s = s.replace(src, dst)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def inline_md_to_rl(text: str) -> str:
    """Convert inline Markdown (bold, italic, links, inline code, math) to ReportLab XML."""
    # Strip GitHub emojis that aren't in serif fonts
    text = re.sub(r"[⬅️➡️📖🇬🇧🇩🇪]", "", text)

    # Protect inline code first
    code_tokens = []

    def _save_code(m):
        idx = len(code_tokens)
        code_tokens.append(f'<font name="Mono" size="8.2">{escape(m.group(1))}</font>')
        return f"@@CODE{idx}@@"

    text = re.sub(r"`([^`]+)`", _save_code, text)

    # Protect inline math ($...$) WITHOUT catching currency like "$158 trillion ... $127 trillion"
    math_tokens = []

    def _save_math(m):
        inner = m.group(1)
        # Skip if it looks like currency (starts with digit and has no backslash)
        if re.match(r"^\d", inner) and "\\" not in inner:
            return m.group(0)
        idx = len(math_tokens)
        pretty = escape(latex_to_unicode(inner))
        math_tokens.append(f'<font name="Math">{pretty}</font>')
        return f"@@MATH{idx}@@"

    text = re.sub(r"\$([^$\n]+?)\$", _save_math, text)

    # Protect links [label](url)
    link_tokens = []

    def _save_link(m):
        label, url = m.group(1), m.group(2)
        idx = len(link_tokens)
        clean_label = escape(label)
        if url.startswith("http"):
            link_tokens.append(f'<a href="{escape(url)}" color="#1D4ED8">{clean_label}</a>')
        else:
            link_tokens.append(clean_label)
        return f"@@LINK{idx}@@"

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _save_link, text)

    # Escape XML entities in remaining prose
    text = escape(text)

    # Replace Unicode arrows / math symbols in prose with Math font so Gelasio never shows tofu
    text = re.sub(
        r"([→←↔∞Δ±×≈≠≤≥])",
        r'<font name="Math">\1</font>',
        text,
    )

    # Bold + Italic (***text***)
    text = re.sub(r"\*\*\*([^*]+?)\*\*\*", r"<b><i>\1</i></b>", text)

    # Bold (**text**) — supports nested *italic* inside **bold**
    def _bold_repl(m):
        inner = m.group(1)
        inner = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<i>\1</i>", inner)
        return f"<b>{inner}</b>"

    text = re.sub(r"\*\*(.+?)\*\*", _bold_repl, text)
    # Remaining Italic (*text*)
    text = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<i>\1</i>", text)

    # Restore tokens
    for idx, tok in enumerate(link_tokens):
        text = text.replace(f"@@LINK{idx}@@", tok)
    for idx, tok in enumerate(math_tokens):
        text = text.replace(f"@@MATH{idx}@@", tok)
    for idx, tok in enumerate(code_tokens):
        text = text.replace(f"@@CODE{idx}@@", tok)

    return text


def make_styles():
    return {
        "PartLabel": ParagraphStyle(
            "PartLabel",
            fontName="Sans-Bold",
            fontSize=9,
            leading=12,
            textColor=ACCENT,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "PartTitle": ParagraphStyle(
            "PartTitle",
            fontName="Sans-Bold",
            fontSize=20,
            leading=25,
            textColor=NAVY,
            alignment=TA_LEFT,
            spaceAfter=10,
        ),
        "PartSub": ParagraphStyle(
            "PartSub",
            fontName="Body-Italic",
            fontSize=11,
            leading=16,
            textColor=SLATE,
            alignment=TA_LEFT,
        ),
        "ChapterTitle": ParagraphStyle(
            "ChapterTitle",
            fontName="Sans-Bold",
            fontSize=16.5,
            leading=21,
            textColor=NAVY,
            spaceBefore=2,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "ChapterSubtitle": ParagraphStyle(
            "ChapterSubtitle",
            fontName="Body-Italic",
            fontSize=10.5,
            leading=14.5,
            textColor=MUTED,
            spaceAfter=12,
            keepWithNext=True,
        ),
        "H2": ParagraphStyle(
            "H2",
            fontName="Sans-Bold",
            fontSize=11.5,
            leading=15.5,
            textColor=NAVY,
            spaceBefore=14,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "H3": ParagraphStyle(
            "H3",
            fontName="Sans-Bold",
            fontSize=10,
            leading=13.5,
            textColor=SLATE,
            spaceBefore=10,
            spaceAfter=3.5,
            keepWithNext=True,
        ),
        "Body": ParagraphStyle(
            "Body",
            fontName="Body",
            fontSize=9.4,
            leading=14.0,
            textColor=NAVY,
            alignment=TA_JUSTIFY,
            spaceAfter=6.5,
        ),
        "Bullet": ParagraphStyle(
            "Bullet",
            fontName="Body",
            fontSize=9.3,
            leading=13.8,
            textColor=NAVY,
            alignment=TA_LEFT,
            leftIndent=14,
            firstLineIndent=-9,
            spaceAfter=4.5,
        ),
        "Quote": ParagraphStyle(
            "Quote",
            fontName="Body-Italic",
            fontSize=9.3,
            leading=13.8,
            textColor=SLATE,
            alignment=TA_LEFT,
            spaceAfter=2,
        ),
        "DisplayMath": ParagraphStyle(
            "DisplayMath",
            fontName="Math",
            fontSize=11,
            leading=16,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceBefore=8,
            spaceAfter=10,
        ),
        "Code": ParagraphStyle(
            "Code",
            fontName="Mono",
            fontSize=6.1,
            leading=8.5,
            textColor=NAVY,
        ),
        "TableHead": ParagraphStyle(
            "TableHead",
            fontName="Sans-Bold",
            fontSize=8.0,
            leading=10.5,
            textColor=colors.white,
            alignment=TA_LEFT,
        ),
        "TableCell": ParagraphStyle(
            "TableCell",
            fontName="Body",
            fontSize=8.0,
            leading=11.0,
            textColor=NAVY,
            alignment=TA_LEFT,
        ),
        "TOCHeading": ParagraphStyle(
            "TOCHeading",
            fontName="Sans-Bold",
            fontSize=16,
            leading=20,
            textColor=NAVY,
            spaceAfter=12,
        ),
        "TOCLevel0": ParagraphStyle(
            "TOCLevel0",
            fontName="Sans-Bold",
            fontSize=8.6,
            leading=11.4,
            textColor=ACCENT,
            leftIndent=0,
            spaceBefore=4.0,
            spaceAfter=1.2,
        ),
        "TOCLevel1": ParagraphStyle(
            "TOCLevel1",
            fontName="Body",
            fontSize=8.3,
            leading=10.9,
            textColor=NAVY,
            leftIndent=8,
            firstLineIndent=-8,
            spaceAfter=1.1,
        ),
        "BibItem": ParagraphStyle(
            "BibItem",
            fontName="Body",
            fontSize=8.2,
            leading=11.5,
            textColor=SLATE,
            alignment=TA_LEFT,
            leftIndent=10,
            firstLineIndent=-10,
            spaceAfter=4,
        ),
    }


class SetChapterHeader(Flowable):
    """Zero-height flowable that updates running header before a chapter page renders."""

    def __init__(self, title: str):
        super().__init__()
        self.title = title
        self.width = 0
        self.height = 0

    def draw(self):
        pass


class BookDocTemplate(BaseDocTemplate):
    def __init__(self, filename, book_title, cover_path, **kwargs):
        super().__init__(filename, pagesize=A5, **kwargs)
        self.book_title = book_title
        self.cover_path = cover_path
        self.current_chapter = ""
        self._bookmark_counter = 0

        w, h = A5
        margin_inner = 18 * mm
        margin_outer = 15 * mm
        margin_top = 18 * mm
        margin_bottom = 17 * mm

        cover_frame = Frame(0, 0, w, h, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="cover")
        plain_frame = Frame(
            margin_inner,
            margin_bottom,
            w - margin_inner - margin_outer,
            h - margin_top - margin_bottom,
            id="plain",
        )
        body_frame = Frame(
            margin_inner,
            margin_bottom,
            w - margin_inner - margin_outer,
            h - margin_top - margin_bottom,
            id="body",
        )

        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame], onPage=self._draw_cover),
                PageTemplate(id="Plain", frames=[plain_frame], onPage=self._draw_plain),
                PageTemplate(id="Body", frames=[body_frame], onPage=self._draw_body),
            ]
        )

    def _draw_cover(self, canvas, doc):
        w, h = A5
        canvas.saveState()
        canvas.drawImage(self.cover_path, 0, 0, width=w, height=h, preserveAspectRatio=False)
        canvas.restoreState()

    def _draw_plain(self, canvas, doc):
        # Clean page without running headers or page numbers (frontmatter/part dividers)
        pass

    def _draw_body(self, canvas, doc):
        w, h = A5
        canvas.saveState()
        # Running header
        canvas.setFont("Sans", 7.2)
        canvas.setFillColor(MUTED)
        if doc.page % 2 == 0:
            header_text = self.book_title
            canvas.drawString(18 * mm, h - 12 * mm, header_text)
        else:
            header_text = self.current_chapter or self.book_title
            if len(header_text) > 58:
                header_text = header_text[:55] + "…"
            canvas.drawRightString(w - 15 * mm, h - 12 * mm, header_text)

        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.4)
        canvas.line(18 * mm, h - 13.8 * mm, w - 15 * mm, h - 13.8 * mm)

        # Page number
        canvas.setFont("Sans", 8)
        canvas.setFillColor(SLATE)
        canvas.drawCentredString(w / 2.0, 9.5 * mm, str(doc.page))
        canvas.restoreState()

    def handle_documentBegin(self):
        super().handle_documentBegin()
        self.current_chapter = ""
        self._bookmark_counter = 0

    def afterFlowable(self, flowable):
        if isinstance(flowable, SetChapterHeader):
            self.current_chapter = flowable.title
            return
        if isinstance(flowable, Paragraph):
            style = flowable.style.name
            if style == "PartTitle":
                text = getattr(flowable, "_toc_text", flowable.getPlainText())
                key = f"bk_{self._bookmark_counter}"
                self._bookmark_counter += 1
                self.canv.bookmarkPage(key)
                self.notify("TOCEntry", (0, text, self.page, key))
            elif style == "ChapterTitle":
                text = flowable.getPlainText()
                self.current_chapter = text
                key = f"bk_{self._bookmark_counter}"
                self._bookmark_counter += 1
                self.canv.bookmarkPage(key)
                self.notify("TOCEntry", (1, text, self.page, key))


def is_nav_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    return bool(
        re.match(r"^\[⬅️", s)
        or re.match(r"^\[➡️", s)
        or ("Inhaltsverzeichnis" in s and "Zurück" in s)
        or ("Table of Contents" in s and "Back" in s)
    )


def parse_markdown_file(path: str, styles: dict, is_bib: bool = False, is_frontmatter: bool = False):
    """Parse a chapter Markdown file into ReportLab flowables."""
    raw_lines = open(path, encoding="utf-8").read().splitlines()
    flowables = []
    i = 0
    n = len(raw_lines)
    content_width = A5[0] - 33 * mm  # 115mm

    seen_h1 = False

    while i < n:
        line = raw_lines[i]
        stripped = line.strip()

        # Skip blank lines and GitHub navigation links
        if not stripped or is_nav_line(stripped):
            i += 1
            continue

        # Horizontal rule
        if stripped == "---":
            # Skip HR immediately after nav bar at top/bottom
            if len(flowables) <= 2:
                i += 1
                continue
            # Check if only nav lines remain after this HR
            rest = [l.strip() for l in raw_lines[i + 1 :] if l.strip() and not is_nav_line(l)]
            if not rest:
                i += 1
                continue
            flowables.append(Spacer(1, 3))
            flowables.append(HRFlowable(width="100%", thickness=0.4, color=RULE, spaceBefore=3, spaceAfter=6))
            i += 1
            continue

        # Code / ASCII diagram block
        if stripped.startswith("```"):
            i += 1
            code_lines = []
            while i < n and not raw_lines[i].strip().startswith("```"):
                code_lines.append(raw_lines[i])
                i += 1
            i += 1  # skip closing ```
            # Trim common leading whitespace so ASCII boxes center cleanly
            non_empty = [l for l in code_lines if l.strip()]
            if non_empty:
                min_indent = min(len(l) - len(l.lstrip(" ")) for l in non_empty)
                trimmed = [l[min_indent:] if len(l) >= min_indent else l for l in code_lines]
            else:
                trimmed = code_lines
            max_len = max((len(l) for l in trimmed), default=60)
            # Fit cleanly inside 109mm inner card width (~308 pt)
            font_size = min(6.6, max(4.8, 298.0 / max(max_len * 0.61, 1)))
            code_style = ParagraphStyle(
                "DynCode",
                parent=styles["Code"],
                fontSize=font_size,
                leading=font_size * 1.32,
            )
            pre = Preformatted("\n".join(trimmed), code_style)
            box = Table([[pre]], colWidths=[content_width])
            box.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
                        ("BOX", (0, 0), (-1, -1), 0.6, RULE),
                        ("TOPPADDING", (0, 0), (-1, -1), 7),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                        ("LEFTPADDING", (0, 0), (-1, -1), 7),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ]
                )
            )
            flowables.append(Spacer(1, 4))
            flowables.append(box)
            flowables.append(Spacer(1, 8))
            continue

        # Display math block $$...$$
        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            expr = latex_to_unicode(stripped[2:-2])
            flowables.append(Paragraph(escape(expr), styles["DisplayMath"]))
            i += 1
            continue

        # Headings
        if stripped.startswith("# "):
            seen_h1 = True
            title = stripped[2:].strip()
            flowables.append(Paragraph(inline_md_to_rl(title), styles["ChapterTitle"]))
            i += 1
            continue

        if stripped.startswith("### "):
            heading = stripped[4:].strip()
            # Subtitle right under H1 (only for chapters, not frontmatter)
            if seen_h1 and len(flowables) == 1 and not is_frontmatter:
                clean_sub = heading.strip("*")
                flowables.append(Paragraph(inline_md_to_rl(clean_sub), styles["ChapterSubtitle"]))
                flowables.append(HRFlowable(width="28%", thickness=1.2, color=ACCENT, hAlign="LEFT", spaceAfter=10))
            else:
                flowables.append(Paragraph(inline_md_to_rl(heading), styles["H3"]))
            i += 1
            continue

        if stripped.startswith("## "):
            flowables.append(Paragraph(inline_md_to_rl(stripped[3:].strip()), styles["H2"]))
            i += 1
            continue

        # Blockquote (> ...)
        if stripped.startswith(">"):
            q_lines = []
            while i < n and raw_lines[i].strip().startswith(">"):
                q_lines.append(raw_lines[i].strip().lstrip(">").strip())
                i += 1
            q_html = "<br/>".join(inline_md_to_rl(l) for l in q_lines if l)
            qp = Paragraph(q_html, styles["Quote"])
            qt = Table([[qp]], colWidths=[content_width])
            qt.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), QUOTE_BG),
                        ("LINEBEFORE", (0, 0), (0, -1), 2.5, ACCENT),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (-1, -1), 9),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ]
                )
            )
            flowables.append(Spacer(1, 3))
            flowables.append(qt)
            flowables.append(Spacer(1, 7))
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", raw_lines[i + 1].strip()):
            t_lines = []
            while i < n and raw_lines[i].strip().startswith("|"):
                t_lines.append(raw_lines[i].strip())
                i += 1
            header = [c.strip() for c in t_lines[0].strip("|").split("|")]
            rows = []
            for row_line in t_lines[2:]:
                cells = [c.strip() for c in row_line.strip("|").split("|")]
                while len(cells) < len(header):
                    cells.append("")
                rows.append(cells[: len(header)])

            ncols = len(header)
            if ncols == 2:
                col_widths = [content_width * 0.45, content_width * 0.55]
            elif ncols == 3:
                col_widths = [content_width * 0.23, content_width * 0.21, content_width * 0.56]
            elif ncols == 4:
                col_widths = [content_width * 0.23, content_width * 0.20, content_width * 0.25, content_width * 0.32]
            else:
                col_widths = [content_width / ncols] * ncols

            table_data = [[Paragraph(inline_md_to_rl(h), styles["TableHead"]) for h in header]]
            for r in rows:
                table_data.append([Paragraph(inline_md_to_rl(c), styles["TableCell"]) for c in r])

            tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
            style_cmds = [
                ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEAD_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.35, RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
            for r_idx in range(1, len(table_data)):
                if r_idx % 2 == 0:
                    style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), TABLE_ALT_BG))
            tbl.setStyle(TableStyle(style_cmds))
            flowables.append(Spacer(1, 4))
            flowables.append(tbl)
            flowables.append(Spacer(1, 8))
            continue

        # Bullet or numbered list item
        m_ul = re.match(r"^(\s*)[*-]\s+(.*)$", line)
        m_ol = re.match(r"^(\s*)(\d+\.)\s+(.*)$", line)
        if m_ul or m_ol:
            if m_ul:
                indent_spaces = len(m_ul.group(1))
                marker = "•" if indent_spaces == 0 else "–"
                item_lines = [m_ul.group(2).strip()]
            else:
                indent_spaces = len(m_ol.group(1))
                marker = m_ol.group(2)
                item_lines = [m_ol.group(3).strip()]
            i += 1
            # Collect continuation lines belonging to this list item
            while i < n:
                nxt = raw_lines[i]
                nxt_s = nxt.strip()
                if (
                    not nxt_s
                    or nxt_s.startswith("#")
                    or nxt_s.startswith(">")
                    or nxt_s.startswith("|")
                    or nxt_s.startswith("```")
                    or nxt_s == "---"
                    or re.match(r"^\s*[*-]\s+", nxt)
                    or re.match(r"^\s*\d+\.\s+", nxt)
                ):
                    break
                item_lines.append(nxt_s)
                i += 1

            joined = "<br/>".join(inline_md_to_rl(l) for l in item_lines)
            base_style = styles["BibItem"] if is_bib else styles["Bullet"]
            if indent_spaces >= 2 and not is_bib:
                item_style = ParagraphStyle(
                    "SubBullet",
                    parent=base_style,
                    leftIndent=24,
                    firstLineIndent=-9,
                )
            else:
                item_style = base_style
            prefix = f"<b>{marker}</b> " if not is_bib else "• "
            flowables.append(Paragraph(prefix + joined, item_style))
            continue

        # Regular paragraph (collect consecutive non-special lines)
        p_lines = []
        while i < n:
            cur = raw_lines[i]
            cur_s = cur.strip()
            if (
                not cur_s
                or is_nav_line(cur_s)
                or cur_s == "---"
                or cur_s.startswith("#")
                or cur_s.startswith(">")
                or cur_s.startswith("```")
                or cur_s.startswith("$$")
                or cur_s.startswith("|")
                or re.match(r"^\s*[*-]\s+", cur)
                or re.match(r"^\s*\d+\.\s+", cur)
            ):
                break
            p_lines.append(cur)
            i += 1
        # Preserve intentional Markdown line breaks (two trailing spaces)
        rendered_parts = []
        for idx_l, pl in enumerate(p_lines):
            html_part = inline_md_to_rl(pl.strip())
            if idx_l < len(p_lines) - 1 and pl.endswith("  "):
                rendered_parts.append(html_part + "<br/>")
            elif idx_l < len(p_lines) - 1:
                rendered_parts.append(html_part + " ")
            else:
                rendered_parts.append(html_part)
        flowables.append(Paragraph("".join(rendered_parts), styles["Body"]))

    return flowables


def add_part_divider(story, label, title, subtitle, styles):
    story.append(NextPageTemplate("Plain"))
    story.append(PageBreak())
    story.append(Spacer(1, 52 * mm))
    story.append(Paragraph(escape(label.upper()), styles["PartLabel"]))
    p = Paragraph(escape(title), styles["PartTitle"])
    p._toc_text = f"{label}: {title}"
    story.append(p)
    story.append(HRFlowable(width="32%", thickness=1.5, color=ACCENT, hAlign="LEFT", spaceAfter=8))
    story.append(Paragraph(escape(subtitle), styles["PartSub"]))
    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())


def build_edition(lang: str, version: str, outdir: str):
    styles = make_styles()
    os.makedirs(outdir, exist_ok=True)
    lang_cover = os.path.join(ROOT, f"cover_{lang}.jpg")
    cover_path = lang_cover if os.path.exists(lang_cover) else os.path.join(ROOT, "cover_a4.jpg")

    if lang == "de":
        book_title = "Code, Kapital & Freiheit"
        toc_title = "Inhaltsverzeichnis"
        out_path = os.path.join(outdir, f"Code_Kapital_Freiheit_{version}_DE.pdf")
        frontmatter = os.path.join(ROOT, "de", "00b_ueber_dieses_buch_und_hinweise.md")
        chapters = [
            ("01_prolog_das_leise_gefaengnis_im_kopf.md", None),
            ("02_kapitel_1_das_hamsterrad_der_existenzangst.md", ("Teil I", "Die Diagnose", "Das gefesselte Potenzial")),
            ("03_kapitel_2_der_zusammenstoss_zweier_welten.md", None),
            ("04_kapitel_3_das_jahrhundert_der_maschinen.md", None),
            ("05_kapitel_4_das_extremismus_paradoxon.md", None),
            ("06_kapitel_5_was_geld_wirklich_ist.md", ("Teil II", "Die Mechanik des Finanzsystems", "Entmystifizierung & Grenzen")),
            ("07_kapitel_6_die_physik_des_geldes.md", None),
            ("08_kapitel_7_trading_verstehen_schmiermittel_statt_spielbank.md", None),
            ("09_kapitel_8_die_stimmen_des_kapitals.md", None),
            ("10_kapitel_9_waffengleichheit_fuer_jedermann.md", ("Teil III", "Das Werkzeug der Befreiung", "Mathematik, Psychologie & Schutz")),
            ("11_kapitel_10_der_groesste_feind_im_spiegel_gier.md", None),
            ("12_kapitel_11_die_unsichtbare_infrastruktur.md", None),
            ("13_kapitel_12_das_gesetz_der_abnehmenden_marge.md", ("Teil IV", "Das Gemeinwohl", "Realitätscheck & Zukunft der Menschheit")),
            ("14_kapitel_13_die_unbequemsten_fragen.md", None),
            ("15_kapitel_14_eine_welt_jenseits_der_erpressbarkeit.md", None),
            ("16_kapitel_15_der_realitaetscheck.md", None),
            ("17_epilog_das_offene_tor.md", None),
            ("18_quellen_und_literaturverzeichnis.md", None),
        ]
    else:
        book_title = "Code, Capital & Freedom"
        toc_title = "Table of Contents"
        out_path = os.path.join(outdir, f"Code_Capital_Freedom_{version}_EN.pdf")
        frontmatter = os.path.join(ROOT, "en", "00b_about_this_book_and_disclaimer.md")
        chapters = [
            ("01_prologue_the_quiet_prison_in_the_mind.md", None),
            ("02_chapter_1_the_hamster_wheel_of_existential_fear.md", ("Part I", "The Diagnosis", "Fettered Potential")),
            ("03_chapter_2_the_clash_of_two_worlds.md", None),
            ("04_chapter_3_the_century_of_machines.md", None),
            ("05_chapter_4_the_extremism_paradox.md", None),
            ("06_chapter_5_what_money_really_is.md", ("Part II", "The Mechanics of the Financial System", "Demystification & Limits")),
            ("07_chapter_6_the_physics_of_money.md", None),
            ("08_chapter_7_understanding_trading.md", None),
            ("09_chapter_8_the_voices_of_capital.md", None),
            ("10_chapter_9_a_level_playing_field.md", ("Part III", "The Tool of Liberation", "Mathematics, Psychology & Protection")),
            ("11_chapter_10_the_greatest_enemy_in_the_mirror.md", None),
            ("12_chapter_11_the_invisible_infrastructure.md", None),
            ("13_chapter_12_the_law_of_diminishing_margins.md", ("Part IV", "The Common Good", "Reality Check & Future of Humanity")),
            ("14_chapter_13_the_hardest_questions.md", None),
            ("15_chapter_14_a_world_beyond_blackmail.md", None),
            ("16_chapter_15_the_reality_check.md", None),
            ("17_epilogue_the_open_gate.md", None),
            ("18_sources_and_bibliography.md", None),
        ]

    doc = BookDocTemplate(
        out_path,
        book_title=book_title,
        cover_path=cover_path,
        title=f"{book_title} ({version})",
        author="Christopher Müller",
        subject="Open Book Edition – CC BY-NC-SA 4.0",
    )

    story = []

    # Page 1: Full-bleed Cover
    story.append(NextPageTemplate("Plain"))
    story.append(Spacer(1, 1))
    story.append(PageBreak())

    # Frontmatter: Open Book Notice, License & Disclaimer (not indexed in TOC)
    fm_flowables = parse_markdown_file(frontmatter, styles, is_bib=False, is_frontmatter=True)
    for fl in fm_flowables:
        if isinstance(fl, Paragraph) and fl.style.name == "ChapterTitle":
            fl = Paragraph(fl.text, styles["TOCHeading"])
        story.append(fl)

    # Table of Contents
    story.append(PageBreak())
    story.append(Paragraph(toc_title, styles["TOCHeading"]))
    story.append(HRFlowable(width="28%", thickness=1.2, color=ACCENT, hAlign="LEFT", spaceAfter=10))
    toc = TableOfContents()
    toc.dotsMinLevel = 1
    toc.levelStyles = [styles["TOCLevel0"], styles["TOCLevel1"]]
    story.append(toc)

    # Start numbered body pages on Prologue
    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())

    for idx, (fname, part_info) in enumerate(chapters):
        fpath = os.path.join(ROOT, lang, fname)
        # Extract H1 title upfront so running header is exact even on chapter-opening pages
        first_h1 = ""
        for raw_l in open(fpath, encoding="utf-8"):
            if raw_l.startswith("# "):
                first_h1 = raw_l[2:].strip()
                break
        if part_info is not None:
            add_part_divider(story, part_info[0], part_info[1], part_info[2], styles)
            story.append(SetChapterHeader(first_h1))
        elif idx > 0:
            story.append(SetChapterHeader(first_h1))
            story.append(PageBreak())
        else:
            story.append(SetChapterHeader(first_h1))

        is_bib = fname.startswith("18_")
        story.extend(parse_markdown_file(fpath, styles, is_bib=is_bib))

    doc.multiBuild(story)
    print(f"Built {out_path} ({doc.page} pages)")
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Build Code, Capital & Freedom PDF editions.")
    parser.add_argument("--version", default="v1.0", help="Release version tag (default: v1.0)")
    parser.add_argument("--lang", choices=["all", "de", "en"], default="all")
    parser.add_argument("--outdir", default=os.path.join(ROOT, "dist"))
    args = parser.parse_args()

    register_fonts()
    langs = ["de", "en"] if args.lang == "all" else [args.lang]
    for lang in langs:
        build_edition(lang, args.version, args.outdir)


if __name__ == "__main__":
    main()
