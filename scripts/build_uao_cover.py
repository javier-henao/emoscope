"""Genera la portada institucional UAO para el documento M2.

Usa el banner oficial de la plantilla UAO (logo, color crema y fotografías del
campus) y compone una portada A4 con la tipografía y los datos del proyecto.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BANNER = ROOT / "docs" / "figures" / "uao_banner.png"
OUT = ROOT / "docs" / "figures" / "cover_uao.png"

CREAM = "#FBF5EC"
RED = "#FF051E"
MAROON = "#8A1428"
BURGUNDY = "#AC0B32"
INK = "#2B2320"
MUTED = "#6E5A55"

BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
REGULAR = "/System/Library/Fonts/Supplemental/Arial.ttf"
ITALIC = "/System/Library/Fonts/Supplemental/Arial Italic.ttf"

WIDTH, HEIGHT = 2480, 3508  # A4 a 300 dpi


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_lines(
    draw: ImageDraw.ImageDraw, lines: list[str], x: int, y: int, fnt, fill: str, line_height: int
) -> int:
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += line_height
    return y


def build() -> None:
    if not BANNER.is_file():
        raise FileNotFoundError(f"Falta el banner UAO: {BANNER}")

    image = Image.new("RGB", (WIDTH, HEIGHT), CREAM)
    draw = ImageDraw.Draw(image)

    banner = Image.open(BANNER).convert("RGB")
    banner_height = round(banner.height * WIDTH / banner.width)
    banner = banner.resize((WIDTH, banner_height), Image.Resampling.LANCZOS)
    image.paste(banner, (0, 0))

    draw.rectangle((180, 1450, 2300, 1455), fill=MAROON)

    label = font(BOLD, 32)
    draw.text((250, 1512), "DOCUMENTO TÉCNICO · MÓDULO 2", font=label, fill=RED)

    title = font(BOLD, 112)
    title_lines = wrap(draw, "EmoScope: el termómetro emocional de tus clientes", title, 2080)
    y = draw_lines(draw, title_lines, 250, 1575, title, RED, 126)

    subtitle = font(BOLD, 54)
    y += 24
    draw.text((250, y), "Documento técnico del proyecto de IA-ML", font=subtitle, fill=MAROON)
    y += 78

    program = font(REGULAR, 38)
    draw.text(
        (250, y),
        "Desarrollo de Proyectos de Inteligencia Artificial · 2026-6B",
        font=program,
        fill=INK,
    )

    draw.rectangle((250, y + 70, 2230, y + 74), fill="#E4CFC5")

    info_top = y + 120
    section = font(BOLD, 28)
    value = font(REGULAR, 40)
    rows = [
        ("EQUIPO", "Daniela Olave · Jorge Enrique Gutiérrez Ramírez · Javier Henao Hernández"),
        ("DOCENTE", "Jan Polanco Velasco"),
        ("FACULTAD", "Facultad de Ingeniería · Universidad Autónoma de Occidente"),
        ("FECHA", "Cali, Colombia · 15 de diciembre de 2026"),
        ("VERSIÓN", "1.0"),
    ]
    for index, (heading, detail) in enumerate(rows):
        row_y = info_top + index * 122
        draw.text((250, row_y), heading, font=section, fill=BURGUNDY)
        draw.text((250, row_y + 40), detail, font=value, fill=INK)

    description = font(ITALIC, 38)
    draw.text(
        (250, info_top + 5 * 122 + 24),
        "Definición, alcance, arquitectura, cronograma, estimación y riesgos.",
        font=description,
        fill=MAROON,
    )

    abstract_top = info_top + 5 * 122 + 110
    draw.rectangle((250, abstract_top, 2230, abstract_top + 3), fill="#E4CFC5")
    abstract = font(REGULAR, 32)
    abstract_lines = wrap(
        draw,
        "Una aplicación mobile-first que clasifica sentimiento y emoción de comentarios "
        "en español y prioriza las quejas urgentes para revisión humana, sin entrenar "
        "modelos desde cero.",
        abstract,
        1980,
    )
    draw_lines(draw, abstract_lines, 250, abstract_top + 28, abstract, MUTED, 46)

    draw.rectangle((0, HEIGHT - 78, WIDTH, HEIGHT), fill=MAROON)
    note = font(REGULAR, 30)
    note_lines = wrap(
        draw,
        "Documento académico. Modelos preentrenados con licencia académica/no comercial; "
        "no se usa en producción comercial.",
        note,
        2060,
    )
    draw_lines(draw, note_lines, 250, HEIGHT - 210, note, MUTED, 42)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUT, optimize=True)
    print(f"Portada UAO generada: {OUT}")


if __name__ == "__main__":
    build()
