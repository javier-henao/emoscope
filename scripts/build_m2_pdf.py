"""Genera el PDF del documento técnico M2 desde el Markdown fuente.

El parser cubre el subconjunto de Markdown que usa el documento: títulos,
párrafos, listas, tablas y bloques de código. Así el PDF se regenera con
`make pdf` y no se edita a mano.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    CondPageBreak,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus import (
    Image as RLImage,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "M2_EmoScope_Documento_Tecnico.md"
OUT = ROOT / "docs" / "M2_EmoScope_Documento_Tecnico.pdf"

INK = colors.HexColor("#2B2320")
MUTED = colors.HexColor("#6E5A55")
BRAND = colors.HexColor("#8A1428")
ACCENT = colors.HexColor("#FF051E")
LINE = colors.HexColor("#E4CFC5")
SOFT = colors.HexColor("#FBF5EC")
WHITE = colors.white

styles = getSampleStyleSheet()
S = {
    "Body": ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=11,
        leading=16.5,
        textColor=INK,
        spaceAfter=5,
        alignment=TA_LEFT,
    ),
    "H1": ParagraphStyle(
        "H1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=BRAND,
        spaceBefore=4,
        spaceAfter=8,
        keepWithNext=1,
    ),
    "H2": ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=INK,
        spaceBefore=10,
        spaceAfter=5,
        keepWithNext=1,
    ),
    "H3": ParagraphStyle(
        "H3",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=13.5,
        textColor=BRAND,
        spaceBefore=7,
        spaceAfter=3,
    ),
    "Bullet": ParagraphStyle(
        "Bullet",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.6,
        leading=15.5,
        textColor=INK,
        leftIndent=13,
        bulletIndent=1,
        spaceAfter=3,
    ),
    "Table": ParagraphStyle(
        "Table",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=INK,
    ),
    "TableHead": ParagraphStyle(
        "TableHead",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=7.4,
        leading=9.3,
        textColor=WHITE,
    ),
    "Caption": ParagraphStyle(
        "Caption",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11.5,
        textColor=BRAND,
        spaceBefore=2,
        spaceAfter=3,
    ),
    "Code": ParagraphStyle(
        "Code",
        parent=styles["BodyText"],
        fontName="Courier",
        fontSize=7.4,
        leading=9.5,
        textColor=INK,
        backColor=SOFT,
        borderColor=LINE,
        borderWidth=0.4,
        borderPadding=4,
        spaceBefore=3,
        spaceAfter=5,
    ),
    "CoverLabel": ParagraphStyle(
        "CoverLabel",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11.5,
        textColor=WHITE,
    ),
    "CoverTitle": ParagraphStyle(
        "CoverTitle",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=WHITE,
        spaceBefore=8,
        spaceAfter=6,
    ),
    "CoverSubtitle": ParagraphStyle(
        "CoverSubtitle",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=13,
        leading=17,
        textColor=WHITE,
    ),
    "CoverMeta": ParagraphStyle(
        "CoverMeta",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=WHITE,
    ),
    "CoverLabelDark": ParagraphStyle(
        "CoverLabelDark",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=ACCENT,
    ),
    "CoverTitleDark": ParagraphStyle(
        "CoverTitleDark",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=23,
        textColor=BRAND,
        spaceAfter=4,
    ),
    "CoverSubDark": ParagraphStyle(
        "CoverSubDark",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=BRAND,
    ),
    "CoverMetaDark": ParagraphStyle(
        "CoverMetaDark",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=MUTED,
    ),
    "CoverInfo": ParagraphStyle(
        "CoverInfo",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=11,
        textColor=INK,
    ),
    "CoverNote": ParagraphStyle(
        "CoverNote",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=MUTED,
    ),
    "CoverAbstract": ParagraphStyle(
        "CoverAbstract",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=MUTED,
    ),
    "TOCTitle": ParagraphStyle(
        "TOCTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=BRAND,
        spaceAfter=8,
    ),
}


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r'<font name="Courier">\1</font>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", text)
    return text


def table_flowable(rows: list[list[str]]) -> Table | None:
    header, body = rows[0], rows[1:]
    if not header:
        return None
    cols = len(header)
    data = [[Paragraph(inline(cell), S["TableHead"]) for cell in header]]
    for row in body:
        padded = row + [""] * (cols - len(row))
        data.append([Paragraph(inline(cell), S["Table"]) for cell in padded[:cols]])
    width = 160 * mm
    if header[0] == "Tarea" and "Dur. (d)" in header:
        widths = [
            28 * mm,
            14 * mm,
            36 * mm,
            13 * mm,
            13 * mm,
            13 * mm,
            13 * mm,
            16 * mm,
            14 * mm,
        ]
    elif header[0] == "Riesgo":
        widths = [43 * mm, 13 * mm, 16 * mm, 56 * mm, 17 * mm, 15 * mm]
    elif header[0] == "ID" and cols == 6:
        widths = [17 * mm, 31 * mm, 62 * mm, 14 * mm, 20 * mm, 16 * mm]
    elif cols == 2:
        widths = [48 * mm, 112 * mm]
    elif cols == 3:
        widths = [38 * mm, 66 * mm, 56 * mm]
    elif cols == 4:
        widths = [30 * mm, 34 * mm, 36 * mm, 60 * mm]
    elif cols == 7:
        widths = [46 * mm, 19 * mm, 19 * mm, 19 * mm, 19 * mm, 19 * mm, 19 * mm]
    else:
        widths = [width / cols] * cols
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("BACKGROUND", (0, 0), (-1, 0), BRAND),
    ]
    for index in range(1, len(data)):
        if index % 2 == 0:
            commands.append(("BACKGROUND", (0, index), (-1, index), colors.HexColor("#FBF5EC")))
    table.setStyle(TableStyle(commands))
    return table


def cover() -> list:
    banner = RLImage(
        str(ROOT / "docs" / "figures" / "uao_banner.png"),
        width=160 * mm,
        height=90 * mm,
    )
    banner.hAlign = "CENTER"
    label = Paragraph("DOCUMENTO TÉCNICO · MÓDULO 2", S["CoverLabelDark"])
    title = Paragraph("EmoScope: el termómetro emocional de tus clientes", S["CoverTitleDark"])
    subtitle = Paragraph("Documento técnico del proyecto de IA-ML", S["CoverSubDark"])
    program = Paragraph(
        "Desarrollo de Proyectos de Inteligencia Artificial · 2026-6B", S["CoverMetaDark"]
    )
    info = Table(
        [
            [
                Paragraph("<b>Equipo</b>", S["CoverInfo"]),
                Paragraph(
                    "Daniela Olave · Jorge Enrique Gutiérrez Ramírez · Javier Henao Hernández",
                    S["CoverInfo"],
                ),
            ],
            [
                Paragraph("<b>Docente</b>", S["CoverInfo"]),
                Paragraph("Jan Polanco Velasco", S["CoverInfo"]),
            ],
            [
                Paragraph("<b>Facultad</b>", S["CoverInfo"]),
                Paragraph(
                    "Facultad de Ingeniería · Universidad Autónoma de Occidente", S["CoverInfo"]
                ),
            ],
            [
                Paragraph("<b>Fecha</b>", S["CoverInfo"]),
                Paragraph("Cali, Colombia · 15 de diciembre de 2026", S["CoverInfo"]),
            ],
            [
                Paragraph("<b>Entrega</b>", S["CoverInfo"]),
                Paragraph("Módulo 2 · Documento técnico · Versión 1.0", S["CoverInfo"]),
            ],
        ],
        colWidths=[30 * mm, 130 * mm],
        hAlign="LEFT",
    )
    info.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
            ]
        )
    )
    note = Table(
        [
            [
                Paragraph(
                    "Documento académico. El modelo se consume preentrenado y su licencia es "
                    "no comercial/investigación; no se usa en producción comercial.",
                    S["CoverNote"],
                )
            ]
        ],
        colWidths=[160 * mm],
    )
    note.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("LINEBEFORE", (0, 0), (0, -1), 4, ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return [
        Spacer(1, 2 * mm),
        banner,
        Spacer(1, 4 * mm),
        label,
        title,
        subtitle,
        program,
        Spacer(1, 4 * mm),
        info,
        Spacer(1, 3 * mm),
        Paragraph(
            "Una aplicación mobile-first que clasifica sentimiento y emoción de comentarios "
            "en español y prioriza las quejas urgentes para revisión humana, sin entrenar "
            "modelos desde cero.",
            S["CoverAbstract"],
        ),
        Spacer(1, 3 * mm),
        note,
        PageBreak(),
    ]


def on_cover(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(BRAND)
    canvas.rect(0, 0, A4[0], 10 * mm, fill=1, stroke=0)
    canvas.setFillColor(WHITE)
    canvas.setFont("Helvetica", 7.2)
    canvas.drawString(25 * mm, 6 * mm, "UAO · Documento técnico M2")
    canvas.drawRightString(A4[0] - 25 * mm, 6 * mm, "EmoScope · 2026")
    canvas.restoreState()


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.line(25 * mm, A4[1] - 18 * mm, A4[0] - 25 * mm, A4[1] - 18 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(25 * mm, A4[1] - 15 * mm, "EmoScope · Documento técnico M2")
    canvas.drawRightString(A4[0] - 25 * mm, A4[1] - 15 * mm, "UAO · 2026")
    canvas.line(25 * mm, 17 * mm, A4[0] - 25 * mm, 17 * mm)
    canvas.drawString(25 * mm, 12 * mm, "Documento técnico M2 · 15 de diciembre de 2026")
    canvas.drawRightString(A4[0] - 25 * mm, 12 * mm, f"Página {doc.page}")
    canvas.restoreState()


class Doc(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph):
            if flowable.style.name == "H1":
                self.notify("TOCEntry", (0, flowable.getPlainText(), self.page))
            elif flowable.style.name == "H2":
                self.notify("TOCEntry", (1, flowable.getPlainText(), self.page))


def parse_markdown(text: str) -> list:
    lines = text.splitlines()
    story: list = []
    paragraph: list[str] = []
    table_rows: list[list[str]] = []
    code_lines: list[str] = []
    in_code = False

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            joined = " ".join(part.strip() for part in paragraph).strip()
            if joined:
                if joined.startswith("**Tabla") or joined.startswith("**Figura"):
                    if joined.startswith("**Tabla 9") or joined.startswith("**Tabla 10"):
                        story.append(CondPageBreak(60 * mm))
                    story.append(Paragraph(inline(joined), S["Caption"]))
                else:
                    story.append(Paragraph(inline(joined), S["Body"]))
            paragraph = []

    def flush_table() -> None:
        nonlocal table_rows
        if table_rows:
            # Elimina la fila separadora de Markdown (|---|---|)
            rows = table_rows
            if len(rows) >= 2 and all(re.fullmatch(r":?-{3,}:?", c.strip()) for c in rows[1]):
                rows = [rows[0], *rows[2:]]
            flow = table_flowable(rows)
            if flow is not None:
                story.append(flow)
                story.append(Spacer(1, 4 * mm))
            table_rows = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                story.append(Preformatted("\n".join(code_lines), S["Code"]))
                code_lines = []
                in_code = False
            else:
                flush_paragraph()
                flush_table()
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not stripped:
            flush_paragraph()
            flush_table()
            continue
        if stripped.startswith("|"):
            flush_paragraph()
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            table_rows.append(cells)
            continue
        flush_table()
        image_match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if image_match:
            flush_paragraph()
            _, source = image_match.groups()
            image_path = SOURCE.parent / source
            if image_path.is_file():
                from PIL import Image as PILImage

                with PILImage.open(image_path) as raw:
                    pixel_width, pixel_height = raw.size
                max_width, max_height = 160 * mm, 95 * mm
                scale = min(max_width / pixel_width, max_height / pixel_height)
                story.append(
                    RLImage(
                        str(image_path),
                        width=pixel_width * scale,
                        height=pixel_height * scale,
                    )
                )
                story.append(Spacer(1, 2 * mm))
        elif stripped.startswith("### "):
            flush_paragraph()
            story.append(Paragraph(inline(stripped[4:]), S["H3"]))
        elif stripped.startswith("## "):
            flush_paragraph()
            story.append(Paragraph(inline(stripped[3:]), S["H2"]))
        elif stripped.startswith("# "):
            flush_paragraph()
            story.append(Paragraph(inline(stripped[2:]), S["H1"]))
        elif stripped.startswith("- ") or stripped.startswith("* "):
            flush_paragraph()
            story.append(Paragraph(inline(stripped[2:]), S["Bullet"], bulletText="•"))
        elif re.match(r"^\d+\.\s", stripped):
            flush_paragraph()
            story.append(Paragraph(inline(stripped), S["Bullet"]))
        else:
            paragraph.append(stripped)

    flush_paragraph()
    flush_table()
    if code_lines:
        story.append(Preformatted("\n".join(code_lines), S["Code"]))

    return story


def build() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    doc = Doc(
        str(OUT),
        pagesize=A4,
        leftMargin=25 * mm,
        rightMargin=25 * mm,
        topMargin=25 * mm,
        bottomMargin=25 * mm,
        title="EmoScope · Documento técnico M2",
        author="Javier Henao",
        subject="Definición del proyecto de IA-ML · Módulo 2",
        onFirstPage=on_cover,
        onLaterPages=on_page,
    )
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(
            "TOC1",
            fontName="Helvetica-Bold",
            fontSize=9.2,
            leading=11.6,
            textColor=INK,
            spaceBefore=2,
        ),
        ParagraphStyle(
            "TOC2",
            fontName="Helvetica",
            fontSize=7.8,
            leading=9.6,
            textColor=INK,
            leftIndent=14,
        ),
    ]
    story = cover()
    story.append(Paragraph("Contenido", S["TOCTitle"]))
    story.append(Spacer(1, 3 * mm))
    story.append(toc)
    story.append(PageBreak())
    story.extend(parse_markdown(text))
    doc.multiBuild(story)
    print(f"PDF generado: {OUT}")


if __name__ == "__main__":
    build()
