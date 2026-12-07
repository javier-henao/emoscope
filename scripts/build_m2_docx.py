"""Genera la versión Word del documento técnico M2.

El contenido se lee desde el Markdown fuente para que PDF y DOCX no se
desincronicen. Word actualiza el índice y los campos al abrir el archivo; el
script deja `w:updateFields` activo y un índice TOC real.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentType
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_LINE_SPACING,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "M2_EmoScope_Documento_Tecnico.md"
OUT = ROOT / "docs" / "M2_EmoScope_Documento_Tecnico.docx"

BRAND = RGBColor(0x0B, 0x4F, 0x4A)
ACCENT = RGBColor(0xA6, 0x3A, 0x17)
INK = RGBColor(0x14, 0x21, 0x1F)
MUTED = RGBColor(0x4C, 0x5F, 0x5B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

BRAND_HEX = "0B4F4A"
ACCENT_HEX = "A63A17"
LINE_HEX = "C9D6D1"
SOFT_HEX = "F4F6F3"
PALE_HEX = "EAF1EE"

CONTENT_WIDTH_CM = 16.0


def set_cell_shading(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), hex_color)
    tc_pr.append(shading)


def set_cell_margins(
    cell, top: int = 40, bottom: int = 40, left: int = 70, right: int = 70
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = OxmlElement("w:tcMar")
    for tag, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        margins.append(node)
    tc_pr.append(margins)


def set_table_borders(table, color: str = LINE_HEX, size: int = 4) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)
        borders.append(node)
    tbl_pr.append(borders)


def remove_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "nil")
        borders.append(node)
    tbl_pr.append(borders)


def set_table_width(table, width_cm: float = CONTENT_WIDTH_CM) -> None:
    tbl_pr = table._tbl.tblPr
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), str(int(width_cm / 2.54 * 1440)))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_pr.append(tbl_w)


def set_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def _field_run(paragraph, element):
    run = paragraph.add_run()
    run._r.append(element)
    return run


def add_field(paragraph, instruction: str, placeholder: str = "1") -> None:
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    _field_run(paragraph, begin)

    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    _field_run(paragraph, instr)

    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    _field_run(paragraph, separate)

    text = OxmlElement("w:t")
    text.text = placeholder
    _field_run(paragraph, text)

    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    _field_run(paragraph, end)


def add_toc(paragraph) -> None:
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    _field_run(paragraph, begin)

    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\z \\u '
    _field_run(paragraph, instr)

    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    _field_run(paragraph, separate)

    placeholder = OxmlElement("w:t")
    placeholder.text = "El índice se actualizará al abrir el documento en Word."
    _field_run(paragraph, placeholder)

    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    _field_run(paragraph, end)


def set_update_fields(document: DocumentType) -> None:
    settings = document.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)


def set_run_font(run, name: str = "Arial", size: float | None = None) -> None:
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)


def add_inline(
    paragraph,
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    size: float | None = None,
    color: RGBColor | None = None,
) -> None:
    pattern = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
    position = 0
    for match in pattern.finditer(text):
        if match.start() > position:
            _add_run(paragraph, text[position : match.start()], bold, italic, size, color)
        token = match.group(0)
        if token.startswith("**"):
            _add_run(paragraph, token[2:-2], True, italic, size, color)
        elif token.startswith("`"):
            _add_run(paragraph, token[1:-1], bold, italic, size, color, code=True)
        else:
            _add_run(paragraph, token[1:-1], bold, True, size, color)
        position = match.end()
    if position < len(text):
        _add_run(paragraph, text[position:], bold, italic, size, color)


def _add_run(
    paragraph,
    text: str,
    bold: bool,
    italic: bool,
    size: float | None,
    color: RGBColor | None,
    *,
    code: bool = False,
) -> None:
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    set_run_font(run, "Consolas" if code else "Arial", size)
    if color is not None:
        run.font.color.rgb = color


def add_paragraph_border(
    paragraph, edge: str = "bottom", color: str = LINE_HEX, size: int = 6, space: int = 4
) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = p_pr.find(qn("w:pBdr"))
    if borders is None:
        borders = OxmlElement("w:pBdr")
        p_pr.append(borders)
    node = OxmlElement(f"w:{edge}")
    node.set(qn("w:val"), "single")
    node.set(qn("w:sz"), str(size))
    node.set(qn("w:space"), str(space))
    node.set(qn("w:color"), color)
    borders.append(node)


def configure_styles(document: DocumentType) -> None:
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11)
    normal.font.color.rgb = INK
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.space_before = Pt(0)
    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Arial")

    heading1 = styles["Heading 1"]
    heading1.font.name = "Arial"
    heading1.font.size = Pt(18)
    heading1.font.bold = True
    heading1.font.color.rgb = BRAND
    heading1.paragraph_format.space_before = Pt(16)
    heading1.paragraph_format.space_after = Pt(7)
    heading1.paragraph_format.keep_with_next = True
    heading1.paragraph_format.line_spacing = 1.15

    heading2 = styles["Heading 2"]
    heading2.font.name = "Arial"
    heading2.font.size = Pt(13)
    heading2.font.bold = True
    heading2.font.color.rgb = INK
    heading2.paragraph_format.space_before = Pt(12)
    heading2.paragraph_format.space_after = Pt(5)
    heading2.paragraph_format.keep_with_next = True
    heading2.paragraph_format.line_spacing = 1.15

    heading3 = styles["Heading 3"]
    heading3.font.name = "Arial"
    heading3.font.size = Pt(11.5)
    heading3.font.bold = True
    heading3.font.color.rgb = BRAND
    heading3.paragraph_format.space_before = Pt(9)
    heading3.paragraph_format.space_after = Pt(4)
    heading3.paragraph_format.keep_with_next = True

    caption = styles.add_style("EmoScope Caption", 1)
    caption.font.name = "Arial"
    caption.font.size = Pt(8.5)
    caption.font.bold = True
    caption.font.color.rgb = BRAND
    caption.paragraph_format.space_before = Pt(2)
    caption.paragraph_format.space_after = Pt(4)
    caption.paragraph_format.line_spacing = 1.0
    caption.paragraph_format.keep_with_next = True

    for style_name in ("List Bullet",):
        style = styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(11)
        style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        style.paragraph_format.space_after = Pt(3)

    for name, size, left_indent, bold in (
        ("TOC 1", 10, 0, True),
        ("TOC 2", 9, 0.55, False),
    ):
        try:
            style = styles[name]
        except KeyError:
            style = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = styles["Normal"]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.color.rgb = INK
        style.paragraph_format.line_spacing = 1.0
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(2)
        style.paragraph_format.left_indent = Cm(left_indent)
        style.paragraph_format.tab_stops.add_tab_stop(
            Cm(CONTENT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )


def configure_section(section) -> None:
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.25)
    section.different_first_page_header_footer = True


def configure_header_footer(section) -> None:
    header = section.header
    paragraph = header.paragraphs[0]
    paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
    add_inline(paragraph, "EmoScope · Documento técnico M2", size=7.5, color=MUTED)
    paragraph.add_run("\t")
    add_inline(paragraph, "UAO · 2026", size=7.5, color=MUTED)
    add_paragraph_border(paragraph, "bottom", LINE_HEX, 4, 2)

    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
    add_inline(paragraph, "Documento técnico M2 · 7 de diciembre de 2026", size=7.5, color=MUTED)
    paragraph.add_run("\t")
    add_inline(paragraph, "Página ", size=7.5, color=MUTED)
    add_field(paragraph, " PAGE ", "1")
    add_inline(paragraph, " de ", size=7.5, color=MUTED)
    add_field(paragraph, " NUMPAGES ", "1")
    for run in paragraph.runs:
        set_run_font(run, "Arial", 7.5)
        if run.font.color.rgb is None:
            run.font.color.rgb = MUTED


def add_cover(document: DocumentType) -> None:
    block = document.add_table(rows=1, cols=1)
    block.alignment = WD_TABLE_ALIGNMENT.CENTER
    block.autofit = False
    remove_table_borders(block)
    block.columns[0].width = Cm(16)
    cell = block.cell(0, 0)
    cell.width = Cm(16)
    set_cell_shading(cell, BRAND_HEX)
    set_cell_margins(cell, 500, 500, 450, 450)
    block.rows[0].height = Cm(9.8)
    block.rows[0].height_rule = WD_ROW_HEIGHT_RULE.EXACTLY

    label = cell.paragraphs[0]
    label.paragraph_format.space_after = Pt(3)
    add_inline(label, "UNIVERSIDAD AUTÓNOMA DE OCCIDENTE", bold=True, size=9, color=WHITE)
    course = cell.add_paragraph()
    course.paragraph_format.space_after = Pt(28)
    add_inline(
        course,
        "Desarrollo de Proyectos de Inteligencia Artificial · Módulo 2",
        bold=True,
        size=9,
        color=WHITE,
    )
    title = cell.add_paragraph()
    title.paragraph_format.space_after = Pt(8)
    add_inline(
        title, "EmoScope: el termómetro emocional de tus clientes", bold=True, size=24, color=WHITE
    )
    subtitle = cell.add_paragraph()
    subtitle.paragraph_format.space_after = Pt(30)
    add_inline(subtitle, "Documento técnico del proyecto de IA-ML", size=13, color=WHITE)
    footer = cell.add_paragraph()
    add_inline(
        footer,
        "Definición, alcance, arquitectura, cronograma, estimación y riesgos",
        size=9,
        color=WHITE,
    )

    document.add_paragraph().paragraph_format.space_after = Pt(12)
    info = document.add_table(rows=6, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    info.autofit = False
    remove_table_borders(info)
    info.columns[0].width = Cm(3.2)
    info.columns[1].width = Cm(12.8)
    rows = [
        ("Equipo", "Daniela Olave · Jorge Enrique Gutiérrez Ramírez · Javier Henao Hernández"),
        ("Docente", "Jan Polanco Velasco"),
        ("Curso", "Desarrollo de Proyectos de Inteligencia Artificial · 2026-6B"),
        ("Entrega", "Módulo 2 · 35 % de la nota final · Documento técnico"),
        ("Fecha", "7 de diciembre de 2026"),
        ("Versión", "1.0"),
    ]
    for index, (label_text, value) in enumerate(rows):
        row = info.rows[index]
        row.cells[0].width = Cm(3.2)
        row.cells[1].width = Cm(12.8)
        for cell, text, bold in (
            (row.cells[0], label_text, True),
            (row.cells[1], value, False),
        ):
            set_cell_margins(cell, 45, 45, 0, 60)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.line_spacing = 1.0
            add_inline(paragraph, text, bold=bold, size=10)
        if index < len(rows) - 1:
            add_paragraph_border(row.cells[0].paragraphs[0], "bottom", LINE_HEX, 4, 3)
            add_paragraph_border(row.cells[1].paragraphs[0], "bottom", LINE_HEX, 4, 3)

    document.add_paragraph().paragraph_format.space_after = Pt(10)
    note = document.add_table(rows=1, cols=1)
    note.alignment = WD_TABLE_ALIGNMENT.CENTER
    note.autofit = False
    remove_table_borders(note)
    note.columns[0].width = Cm(16)
    cell = note.cell(0, 0)
    cell.width = Cm(16)
    set_cell_shading(cell, SOFT_HEX)
    set_cell_margins(cell, 100, 100, 160, 160)
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.15
    add_inline(
        paragraph,
        "Documento académico. El modelo se consume preentrenado y su licencia es "
        "no comercial/investigación; no se usa en producción comercial.",
        size=9.5,
    )
    add_paragraph_border(paragraph, "left", ACCENT_HEX, 24, 6)

    document.add_page_break()


def add_toc_page(document: DocumentType) -> None:
    title = document.add_paragraph()
    title.paragraph_format.space_before = Pt(0)
    title.paragraph_format.space_after = Pt(10)
    add_inline(title, "Contenido", bold=True, size=18, color=BRAND)
    toc = document.add_paragraph()
    toc.paragraph_format.line_spacing = 1.15
    add_toc(toc)
    document.add_page_break()


def add_table(document: DocumentType, rows: list[list[str]]) -> None:
    if not rows:
        return
    header, body = rows[0], rows[1:]
    table = document.add_table(rows=len(body) + 1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    set_table_width(table)
    widths = column_widths(header, len(header))
    for index, width in enumerate(widths):
        table.columns[index].width = Cm(width)
    for row_index in range(len(body) + 1):
        set_row_cant_split(table.rows[row_index])
    set_repeat_header(table.rows[0])

    for col_index, text in enumerate(header):
        cell = table.cell(0, col_index)
        cell.width = Cm(widths[col_index])
        set_cell_shading(cell, BRAND_HEX)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.space_after = Pt(0)
        add_inline(paragraph, text, bold=True, size=7.5, color=WHITE)

    for row_index, row in enumerate(body, start=1):
        for col_index in range(len(header)):
            cell = table.cell(row_index, col_index)
            cell.width = Cm(widths[col_index])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_margins(cell)
            if row_index % 2 == 0:
                set_cell_shading(cell, "FAFBFA")
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.line_spacing = 1.0
            paragraph.paragraph_format.space_after = Pt(0)
            text = row[col_index] if col_index < len(row) else ""
            add_inline(paragraph, text, size=7.5)

    document.add_paragraph().paragraph_format.space_after = Pt(4)


def column_widths(header: list[str], cols: int) -> list[float]:
    if header[0] == "Tarea" and "Dur. (d)" in header:
        return [2.8, 1.4, 3.6, 1.3, 1.3, 1.3, 1.3, 1.6, 1.4]
    if header[0] == "Riesgo":
        return [4.3, 1.3, 1.6, 5.6, 1.7, 1.5]
    if header[0] == "ID" and cols == 6:
        return [1.7, 3.1, 6.2, 1.4, 2.0, 1.6]
    if cols == 2:
        return [4.8, 11.2]
    if cols == 3:
        return [3.8, 6.6, 5.6]
    if cols == 4:
        return [3.0, 3.4, 3.6, 6.0]
    if cols == 7:
        return [4.6, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9]
    return [CONTENT_WIDTH_CM / cols] * cols


def add_image(document: DocumentType, path: Path) -> None:
    if not path.is_file():
        return
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run()
    run.add_picture(str(path), width=Cm(CONTENT_WIDTH_CM))


def _flush_paragraph(document: DocumentType, lines: list[str]) -> None:
    if not lines:
        return
    joined = " ".join(line.strip() for line in lines).strip()
    lines.clear()
    if not joined:
        return
    if joined.startswith("**Tabla") or joined.startswith("**Figura"):
        paragraph = document.add_paragraph(style="EmoScope Caption")
        add_inline(paragraph, joined, size=8.5, color=BRAND)
        return
    paragraph = document.add_paragraph()
    add_inline(paragraph, joined)


def _flush_table(document: DocumentType, rows: list[list[str]]) -> None:
    if not rows:
        return
    body = rows
    if len(rows) >= 2 and all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in rows[1]):
        body = [rows[0], *rows[2:]]
    add_table(document, body)
    rows.clear()


def parse_document(document: DocumentType, text: str) -> None:
    lines = text.splitlines()
    paragraph: list[str] = []
    table_rows: list[list[str]] = []
    in_code = False
    code_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                for code_line in code_lines:
                    code_paragraph = document.add_paragraph()
                    code_paragraph.paragraph_format.line_spacing = 1.0
                    code_paragraph.paragraph_format.space_after = Pt(0)
                    run = code_paragraph.add_run(code_line)
                    set_run_font(run, "Consolas", 9)
                code_lines.clear()
                in_code = False
            else:
                _flush_paragraph(document, paragraph)
                _flush_table(document, table_rows)
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not stripped:
            _flush_paragraph(document, paragraph)
            _flush_table(document, table_rows)
            continue
        if stripped.startswith("|"):
            _flush_paragraph(document, paragraph)
            table_rows.append([cell.strip() for cell in stripped.strip("|").split("|")])
            continue
        _flush_table(document, table_rows)
        if stripped.startswith("### "):
            _flush_paragraph(document, paragraph)
            document.add_heading(stripped[4:], level=3)
        elif stripped.startswith("## "):
            _flush_paragraph(document, paragraph)
            document.add_heading(stripped[3:], level=2)
        elif stripped.startswith("# "):
            _flush_paragraph(document, paragraph)
            heading = document.add_heading(stripped[2:], level=1)
            add_paragraph_border(heading, "bottom", BRAND_HEX, 8, 4)
        elif stripped.startswith("- ") or stripped.startswith("* "):
            _flush_paragraph(document, paragraph)
            item = document.add_paragraph(style="List Bullet")
            add_inline(item, stripped[2:])
        elif re.match(r"^\d+\.\s", stripped):
            _flush_paragraph(document, paragraph)
            item = document.add_paragraph()
            item.paragraph_format.left_indent = Cm(0.8)
            item.paragraph_format.first_line_indent = Cm(-0.8)
            item.paragraph_format.tab_stops.add_tab_stop(Cm(0.8))
            add_inline(item, re.sub(r"^(\d+)\.\s", r"\1.\t", stripped))
        else:
            image_match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
            if image_match:
                _flush_paragraph(document, paragraph)
                _flush_table(document, table_rows)
                add_image(document, SOURCE.parent / image_match.group(2))
            else:
                paragraph.append(stripped)

    _flush_paragraph(document, paragraph)
    _flush_table(document, table_rows)


def build() -> None:
    document = Document()
    configure_section(document.sections[0])
    configure_styles(document)
    configure_header_footer(document.sections[0])
    document.core_properties.title = "EmoScope · Documento técnico M2"
    document.core_properties.author = "Javier Henao"
    document.core_properties.subject = "Definición del proyecto de IA-ML · Módulo 2"
    document.core_properties.comments = "Documento académico; modelos no comerciales."

    add_cover(document)
    add_toc_page(document)
    parse_document(document, SOURCE.read_text(encoding="utf-8"))

    # La sección ya tiene encabezado/pie; Word actualiza el TOC al abrir.
    set_update_fields(document)
    document.save(OUT)
    print(f"DOCX generado: {OUT}")


if __name__ == "__main__":
    build()
