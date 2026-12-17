"""Genera el informe final Word de EmoScope con branding UAO.

Reutiliza los estilos y helpers de ``build_m2_docx.py`` para mantener la misma
identidad visual institucional (banner, colores, tipografía y tablas) y lee el
contenido desde ``docs/INFORME_FINAL_EMOSCOPE.md``.
"""

from __future__ import annotations

from pathlib import Path

import build_m2_docx as base
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.shared import Cm

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "INFORME_FINAL_EMOSCOPE.md"
OUT = ROOT / "docs" / "INFORME_FINAL_EMOSCOPE.docx"
COVER = ROOT / "docs" / "figures" / "cover_informe.jpg"


def configure_header_footer(section) -> None:
    """Encabezado y pie con identidad UAO para el informe final."""
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    header = section.header.paragraphs[0]
    header.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
    base.add_inline(header, "EmoScope · Informe final del proyecto", size=7.5, color=base.MUTED)
    header.add_run("\t")
    base.add_inline(header, "UAO · 2026", size=7.5, color=base.MUTED)
    base.add_paragraph_border(header, "bottom", base.LINE_HEX, 4, 2)

    footer = section.footer.paragraphs[0]
    footer.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
    base.add_inline(
        footer,
        "Informe final · 16 de diciembre de 2026",
        size=7.5,
        color=base.MUTED,
    )
    footer.add_run("\t")
    base.add_inline(footer, "Página ", size=7.5, color=base.MUTED)
    base.add_field(footer, " PAGE ", "1")
    base.add_inline(footer, " de ", size=7.5, color=base.MUTED)
    base.add_field(footer, " NUMPAGES ", "1")
    for run in footer.runs:
        base.set_run_font(run, "Arial", 7.5)
        if run.font.color.rgb is None:
            run.font.color.rgb = base.MUTED


def build() -> None:
    if not COVER.is_file():
        raise FileNotFoundError(f"Falta la portada UAO del informe: {COVER}")

    # Los helpers del generador M2 leen estos módulos globales.
    base.SOURCE = SOURCE
    base.OUT = OUT
    base.COVER = COVER

    document = Document()
    base.configure_styles(document)
    document.core_properties.title = "EmoScope · Informe final del proyecto"
    document.core_properties.author = (
        "Daniela Olave Alarcón; Jorge Enrique Gutiérrez Ramírez; Javier Henao Hernández"
    )
    document.core_properties.subject = (
        "Informe final: arquitectura, Hugging Face, pruebas, servicios y operación"
    )
    document.core_properties.comments = (
        "Documento académico; modelos preentrenados con licencia académica/no comercial."
    )

    base.add_cover(document)
    body = document.add_section(WD_SECTION.NEW_PAGE)
    base.configure_section(body)
    configure_header_footer(body)
    base.add_toc_page(document)
    base.parse_document(document, SOURCE.read_text(encoding="utf-8"))

    # Word actualiza el índice y los campos de numeración al abrir.
    base.set_update_fields(document)
    document.save(OUT)
    print(f"Informe DOCX generado: {OUT}")


if __name__ == "__main__":
    build()
