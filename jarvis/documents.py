from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .config import OUTPUT_DIR


CYAN = "00C8E8"
NAVY = "071A2B"
BLUE = "146C94"


def _safe_name(title: str) -> str:
    name = re.sub(r"[^A-Za-z0-9 _-]", "", title).strip()[:60]
    return name or "JARVIS document"


def _output_paths(title: str) -> tuple[Path, Path]:
    folder = OUTPUT_DIR / datetime.now().strftime("%Y-%m-%d")
    folder.mkdir(parents=True, exist_ok=True)
    stem = _safe_name(title)
    docx_path = folder / f"{stem}.docx"
    pdf_path = folder / f"{stem}.pdf"
    counter = 2
    while docx_path.exists() or pdf_path.exists():
        docx_path = folder / f"{stem} {counter}.docx"
        pdf_path = folder / f"{stem} {counter}.pdf"
        counter += 1
    return docx_path, pdf_path


def _shade(cell, colour: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), colour)
    properties.append(shading)


def create_document(title: str, content: str, poster: bool = True) -> dict[str, str]:
    if not content.strip():
        raise ValueError("Document content cannot be empty.")
    docx_path, pdf_path = _output_paths(title)
    document = Document()
    section = document.sections[0]
    if poster:
        section.orientation = WD_ORIENT.LANDSCAPE
        section.page_width, section.page_height = section.page_height, section.page_width
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)

    banner = document.add_table(rows=1, cols=1)
    cell = banner.cell(0, 0)
    _shade(cell, NAVY)
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(title.strip() or "JARVIS Poster")
    run.bold = True
    run.font.name = "Aptos Display"
    run.font.size = Pt(30 if poster else 24)
    run.font.color.rgb = RGBColor.from_string(CYAN)

    document.add_paragraph()
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            document.add_paragraph()
            continue
        heading = re.match(r"^#{1,4}\s+(.+)", line)
        bullet = re.match(r"^(?:[-*•]|\d+[.)])\s+(.+)", line)
        if heading:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(heading.group(1))
            run.bold = True
            run.font.size = Pt(18 if poster else 15)
            run.font.color.rgb = RGBColor.from_string(BLUE)
        elif bullet:
            paragraph = document.add_paragraph(style="List Bullet")
            run = paragraph.add_run(bullet.group(1))
            run.font.size = Pt(13 if poster else 11)
        else:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(re.sub(r"\*\*(.*?)\*\*", r"\1", line))
            run.font.size = Pt(12 if poster else 11)
        run.font.name = "Aptos"
    footer = document.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer_run = footer.add_run("Created with JARVIS")
    footer_run.font.size = Pt(8)
    footer_run.font.color.rgb = RGBColor.from_string(BLUE)
    document.save(docx_path)
    _create_pdf(title, content, pdf_path, poster)
    return {"docx": str(docx_path), "pdf": str(pdf_path), "folder": str(docx_path.parent)}


def _create_pdf(title: str, content: str, path: Path, poster: bool) -> None:
    from reportlab.lib.pagesizes import landscape

    page_size = landscape(A4) if poster else A4
    pdf = canvas.Canvas(str(path), pagesize=page_size)
    width, height = page_size
    margin = 38
    pdf.setFillColor(HexColor("#071A2B"))
    pdf.rect(0, height - 105, width, 105, stroke=0, fill=1)
    pdf.setFillColor(HexColor("#00C8E8"))
    pdf.setFont("Helvetica-Bold", 27 if poster else 23)
    title_lines = _wrap(title, pdf._fontname, pdf._fontsize, width - margin * 2)
    y = height - 50
    for line in title_lines[:2]:
        pdf.drawCentredString(width / 2, y, line)
        y -= 29
    pdf.setStrokeColor(HexColor("#00C8E8"))
    pdf.setLineWidth(2)
    pdf.line(margin, height - 116, width - margin, height - 116)
    y = height - 145
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            y -= 9
            continue
        heading = re.match(r"^#{1,4}\s+(.+)", line)
        bullet = re.match(r"^(?:[-*•]|\d+[.)])\s+(.+)", line)
        if heading:
            pdf.setFont("Helvetica-Bold", 16)
            pdf.setFillColor(HexColor("#146C94"))
            line = heading.group(1)
            prefix = ""
            gap = 23
        elif bullet:
            pdf.setFont("Helvetica", 11)
            pdf.setFillColor(HexColor("#14212B"))
            line = bullet.group(1)
            prefix = "• "
            gap = 16
        else:
            pdf.setFont("Helvetica", 11)
            pdf.setFillColor(HexColor("#14212B"))
            line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
            prefix = ""
            gap = 16
        for wrapped in _wrap(prefix + line, pdf._fontname, pdf._fontsize, width - margin * 2):
            if y < 45:
                pdf.setFont("Helvetica-Oblique", 8)
                pdf.drawRightString(width - margin, 20, "Created with JARVIS")
                pdf.showPage()
                y = height - 45
                pdf.setFont("Helvetica", 11)
                pdf.setFillColor(HexColor("#14212B"))
            pdf.drawString(margin, y, wrapped)
            y -= gap
        y -= 4
    pdf.setFont("Helvetica-Oblique", 8)
    pdf.setFillColor(HexColor("#146C94"))
    pdf.drawRightString(width - margin, 20, "Created with JARVIS")
    pdf.save()


def _wrap(text: str, font: str, size: int, width: float) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines, current = [], words[0]
    for word in words[1:]:
        trial = current + " " + word
        if stringWidth(trial, font, size) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def open_file(path: str) -> None:
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(path)
    os.startfile(str(target))
