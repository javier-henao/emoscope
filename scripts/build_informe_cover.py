"""Genera la portada institucional UAO del informe final de EmoScope.

Reutiliza el banner oficial de la plantilla UAO (logo, color crema y fotografías
del campus) y compone una portada A4 con la identidad visual del proyecto.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BANNER = ROOT / "docs" / "figures" / "uao_banner.png"
OUT = ROOT / "docs" / "figures" / "cover_informe.jpg"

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
    draw.text((250, 1512), "INFORME FINAL · PROYECTO DE IA-ML", font=label, fill=RED)

    title = font(BOLD, 108)
    title_lines = wrap(draw, "EmoScope: el termómetro emocional de tus clientes", title, 2080)
    y = draw_lines(draw, title_lines, 250, 1575, title, RED, 122)

    subtitle = font(BOLD, 50)
    y += 24
    draw.text(
        (250, y),
        "Informe final: producto, arquitectura, Hugging Face, pruebas y operación",
        font=subtitle,
        fill=MAROON,
    )
    y += 76

    program = font(REGULAR, 38)
    draw.text(
        (250, y),
        "Desarrollo de Proyectos de Inteligencia Artificial · 2026-6B",
        font=program,
        fill=INK,
    )

    draw.rectangle((250, y + 64, 2230, y + 68), fill="#E4CFC5")

    info_top = y + 112
    section = font(BOLD, 28)
    value = font(REGULAR, 40)
    rows = [
        ("EQUIPO", "Daniela Olave · Jorge Enrique Gutiérrez Ramírez · Javier Henao Hernández"),
        ("DOCENTE", "Jan Polanco Velasco"),
        ("FACULTAD", "Facultad de Ingeniería · Universidad Autónoma de Occidente"),
        ("FECHA", "Cali, Colombia · 16 de diciembre de 2026"),
        ("VERSIÓN", "1.0"),
    ]
    for index, (heading, detail) in enumerate(rows):
        row_y = info_top + index * 112
        draw.text((250, row_y), heading, font=section, fill=BURGUNDY)
        draw.text((250, row_y + 38), detail, font=value, fill=INK)

    description = font(ITALIC, 36)
    draw.text(
        (250, info_top + 5 * 112 + 24),
        "Entrega final: código, pruebas unitarias, servicios, despliegue y evidencias.",
        font=description,
        fill=MAROON,
    )

    abstract_top = info_top + 5 * 112 + 106
    draw.rectangle((250, abstract_top, 2230, abstract_top + 3), fill="#E4CFC5")
    abstract = font(REGULAR, 32)
    abstract_lines = wrap(
        draw,
        "Una aplicación web mobile-first que clasifica sentimiento y emoción de comentarios "
        "en español, prioriza quejas urgentes para revisión humana y demuestra el ciclo "
        "completo de IA: Hugging Face, MLflow, pruebas, CI/CD y operación en la nube.",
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
    image.save(OUT, "JPEG", quality=88, optimize=True, progressive=True)
    print(f"Portada UAO del informe generada: {OUT}")


if __name__ == "__main__":
    build()
