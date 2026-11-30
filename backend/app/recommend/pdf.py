"""Render the practice sheet to PDF with fpdf2 + HarfBuzz shaping (correct Telugu conjuncts)."""

from __future__ import annotations

import contextlib
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from ..config import get_settings
from .sheet import SheetData

TELUGU = "NotoTelugu"
LATIN = "Nunito"


def _hex(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _add_font(pdf: FPDF, family: str, path: Path, style: str, weight: int) -> None:
    try:
        pdf.add_font(family, style=style, fname=str(path), variations={"wght": weight})
    except TypeError:  # fpdf2 < 2.8.5: no variable-font instancing
        pdf.add_font(family, style=style, fname=str(path))


class SheetPDF(FPDF):
    def __init__(self) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        fonts = get_settings().fonts_dir
        _add_font(self, TELUGU, fonts / "NotoSansTelugu.ttf", "", 400)
        _add_font(self, TELUGU, fonts / "NotoSansTelugu.ttf", "B", 700)
        _add_font(self, LATIN, fonts / "Nunito.ttf", "", 400)
        _add_font(self, LATIN, fonts / "Nunito.ttf", "B", 700)
        self.set_fallback_fonts([LATIN, TELUGU])
        # uharfbuzz missing -> text still renders, conjuncts may not shape
        with contextlib.suppress(Exception):
            self.set_text_shaping(True)
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(16, 16, 16)

    def bilingual(self, labels: dict, size: float = 11, style: str = "") -> None:
        te = labels.get("te", "")
        en = labels.get("en", "")
        self.set_font(TELUGU, style, size)
        self.cell(0, 8, f"{te}  ·  {en}" if te and en else te or en, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def heading(self, labels: dict) -> None:
        self.ln(2)
        self.set_text_color(240, 112, 45)
        self.bilingual(labels, 13, "B")
        self.set_text_color(30, 30, 30)
        self.set_draw_color(240, 112, 45)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)

    def footer(self) -> None:  # noqa: D401 - fpdf hook
        self.set_y(-12)
        self.set_font(LATIN, "", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, "Every Child Reads · generated on our server · TISC 2026 Challenge 06", align="C")


def render_sheet_pdf(sheet: SheetData) -> bytes:
    pdf = SheetPDF()
    pdf.add_page()
    lang = sheet.lang
    body_font = TELUGU if lang == "te" else LATIN

    # Header band
    pdf.set_fill_color(255, 248, 238)
    pdf.rect(0, 0, pdf.w, 34, style="F")
    pdf.set_y(9)
    pdf.set_font(TELUGU, "B", 18)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 10, f"{sheet.title['te']}  ·  {sheet.title['en']}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(LATIN, "", 10)
    pdf.set_text_color(90, 90, 90)
    name = sheet.child_name.get("en") or sheet.child_name.get("te", "")
    pdf.cell(
        0,
        6,
        f"{name}   ·   {sheet.class_label}   ·   {sheet.school_name.get('en', '')}   ·   {sheet.date}",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(6)

    # Level badge + stats
    r, g, b = _hex(sheet.level_color)
    pdf.set_fill_color(r, g, b)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(TELUGU, "B", 12)
    badge = f"{sheet.level_label['te']} · {sheet.level_label['en']}"
    pdf.cell(pdf.get_string_width(badge) + 10, 10, badge, fill=True, align="C")
    pdf.set_text_color(30, 30, 30)
    pdf.set_font(LATIN, "", 10)
    stats = sheet.stats
    parts = []
    if stats.get("wcpm") is not None:
        parts.append(f"WCPM {stats['wcpm']}")
    if stats.get("accuracy") is not None:
        parts.append(f"Accuracy {round(stats['accuracy'] * 100)}%")
    if stats.get("words_correct") is not None:
        parts.append(f"{stats['words_correct']}/{stats.get('words_attempted', 0)} words")
    pdf.cell(0, 10, "     " + "   ·   ".join(parts), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    # Group + activity
    pdf.heading({"te": sheet.group_label["te"], "en": sheet.group_label["en"]})
    pdf.set_font(TELUGU, "B", 11)
    pdf.cell(
        0,
        7,
        f"{sheet.activity['title']['te']}  ·  {sheet.activity['title']['en']}  ({sheet.activity['minutes']} min)",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font(TELUGU, "", 10.5)
    for step in sheet.activity["steps"].get("te", []):
        pdf.multi_cell(0, 6.5, f"•  {step}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(LATIN, "", 9.5)
    pdf.set_text_color(90, 90, 90)
    for step in sheet.activity["steps"].get("en", []):
        pdf.multi_cell(0, 5.5, f"•  {step}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(30, 30, 30)

    # Error words
    if sheet.error_words:
        pdf.heading(sheet.sections["error_words"])
        pdf.set_font(body_font, "B", 18)
        line = ""
        for w in sheet.error_words:
            candidate = (line + "     " if line else "") + w["expected"]
            if pdf.get_string_width(candidate) > pdf.w - pdf.l_margin - pdf.r_margin:
                pdf.cell(0, 12, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                line = w["expected"]
            else:
                line = candidate
        if line:
            pdf.cell(0, 12, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Drills
    if sheet.drills:
        pdf.heading(sheet.sections["drills"])
        for d in sheet.drills:
            pdf.set_font(TELUGU, "B", 11)
            pdf.cell(
                0, 7, f"{d['label'].get('te', '')}  ·  {d['label'].get('en', '')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT
            )
            pdf.set_font(body_font, "", 15)
            pdf.multi_cell(0, 10, "     ".join(d["items"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            tip = d.get("tip", {}).get("te") or d.get("tip", {}).get("en")
            if tip:
                pdf.set_font(TELUGU, "", 9.5)
                pdf.set_text_color(90, 90, 90)
                pdf.multi_cell(0, 5.5, tip, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                pdf.set_text_color(30, 30, 30)
            pdf.ln(1)

    # Re-read
    pdf.heading(sheet.sections["reread"])
    pdf.set_font(body_font, "B", 11)
    pdf.cell(0, 7, sheet.reread_title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(body_font, "", 14)
    pdf.multi_cell(0, 9.5, sheet.reread, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Parents
    pdf.heading(sheet.sections["parent"])
    pdf.set_font(TELUGU, "", 10.5)
    pdf.multi_cell(0, 6.5, sheet.parent_note["te"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(LATIN, "", 9.5)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(0, 5.5, sheet.parent_note["en"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    return bytes(pdf.output())
