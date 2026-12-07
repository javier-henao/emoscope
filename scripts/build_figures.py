"""Genera las figuras del documento M2 (PNG, sin dependencias pesadas)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "figures"

BRAND = "#0B4F4A"
ACCENT = "#A63A17"
INK = "#14211F"
MUTED = "#4C5F5B"
LINE = "#C9D6D1"
SOFT = "#F4F6F3"
WHITE = "#FFFFFF"


def _font_path(*candidates: str) -> str:
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    raise FileNotFoundError("No se encontró una fuente Arial/DejaVu para las figuras.")


BOLD = _font_path(
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
REGULAR = _font_path(
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def centered(draw: ImageDraw.ImageDraw, box, text: str, fnt, fill=INK, spacing=4) -> None:
    left, top, right, bottom = box
    lines = text.split("\n")
    heights = [draw.textbbox((0, 0), line, font=fnt)[3] for line in lines]
    total = sum(heights) + spacing * (len(lines) - 1)
    y = top + (bottom - top - total) / 2
    for line, height in zip(lines, heights, strict=True):
        width = draw.textbbox((0, 0), line, font=fnt)[2]
        draw.text((left + (right - left - width) / 2, y), line, font=fnt, fill=fill)
        y += height + spacing


def arrow(draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int) -> None:
    draw.line((x1, y1, x2 - 9, y2), fill=BRAND, width=4)
    draw.polygon([(x2, y2), (x2 - 14, y2 - 9), (x2 - 14, y2 + 9)], fill=BRAND)


def pipeline() -> None:
    width, height = 1500, 430
    image = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, 8), fill=BRAND)

    stages = [
        ("1", "Entrada", "texto\no CSV"),
        ("2", "Validación", "límites\n+ PII"),
        ("3", "Inferencia", "sentimiento\n+ emoción"),
        ("4", "Urgencia", "regla\n+ motivo"),
        ("5", "Salida", "UI / API\n+ historial"),
    ]
    margin, gap, top, box_h = 40, 22, 68, 242
    box_w = (width - 2 * margin - 4 * gap) // 5
    f_title = font(BOLD, 40)
    f_body = font(REGULAR, 28)
    f_num = font(BOLD, 28)
    for index, (number, title, body) in enumerate(stages):
        x = margin + index * (box_w + gap)
        draw.rounded_rectangle(
            (x, top, x + box_w, top + box_h), radius=16, fill=SOFT, outline=LINE, width=2
        )
        draw.rounded_rectangle((x, top, x + box_w, top + 10), radius=5, fill=BRAND)
        draw.ellipse((x + 16, top + 24, x + 66, top + 74), fill=BRAND)
        tw = draw.textbbox((0, 0), number, font=f_num)[2]
        draw.text((x + 41 - tw / 2, top + 34), number, font=f_num, fill=WHITE)
        centered(draw, (x + 8, top + 84, x + box_w - 8, top + 146), title, f_title)
        centered(draw, (x + 8, top + 150, x + box_w - 8, top + 230), body, f_body, MUTED)
        if index < len(stages) - 1:
            arrow(draw, x + box_w + 3, top + box_h // 2, x + box_w + gap - 3, top + box_h // 2)

    note = font(REGULAR, 24)
    draw.text(
        (margin, 338), "CPU · sin generación de texto · modelo preentrenado", font=note, fill=MUTED
    )
    draw.text(
        (margin, 374),
        "Licencia académica / no comercial · revisión humana obligatoria",
        font=note,
        fill=ACCENT,
    )
    draw.line((margin, 414, width - margin, 414), fill=LINE, width=2)
    image.save(OUT / "pipeline.png", optimize=True)


def gantt() -> None:
    width, height = 1500, 900
    image = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, 8), fill=BRAND)

    tasks = [
        ("ES-01 Repo estándar", 0.0, 1.0, True),
        ("ES-02 Model Card / licencia", 0.0, 1.0, True),
        ("ES-03 Adaptador de inferencia", 0.0, 2.0, True),
        ("ES-04 API y contrato", 0.0, 2.0, False),
        ("ES-05 Regla de urgencia", 1.0, 2.0, True),
        ("ES-06 Ingesta CSV / PII", 1.0, 2.0, False),
        ("ES-07 Historial SQLite", 1.0, 2.0, False),
        ("ES-08 UI mobile-first", 1.0, 3.0, False),
        ("ES-09 Pruebas 200+", 2.0, 4.0, True),
        ("ES-10 Docker y CI", 1.0, 3.0, False),
        ("ES-11 Documento PDF", 3.0, 5.0, True),
        ("ES-12 Kanban y evidencias", 3.0, 5.0, False),
    ]
    weeks = [
        "S1\n7-13 dic",
        "S2\n14-20 dic",
        "S3\n21-27 dic",
        "S4\n28 dic-3 ene",
        "S5\n4-10 ene",
        "S6\n11-17 ene",
    ]

    left, right = 420, 1470
    top, row_h = 152, 56
    chart_w = right - left
    week_w = chart_w / 6
    f_title = font(BOLD, 36)
    f_label = font(REGULAR, 24)
    f_head = font(BOLD, 21)
    f_legend = font(REGULAR, 20)

    draw.text((34, 30), "EmoScope · plan de 6 sprints", font=f_title, fill=INK)
    draw.text(
        (34, 78),
        "Ruta crítica en naranja · 12 tickets · 50 puntos · 200 horas",
        font=font(REGULAR, 22),
        fill=MUTED,
    )

    for index, label in enumerate(weeks):
        x = left + index * week_w
        centered(draw, (x, 106, x + week_w, 148), label, f_head, MUTED if index % 2 else INK)
        if index:
            draw.line((x, top - 6, x, top + len(tasks) * row_h), fill=LINE, width=1)

    draw.line((left, top - 6, right, top - 6), fill=LINE, width=2)
    for index, (label, start, end, critical) in enumerate(tasks):
        y = top + index * row_h
        if index % 2 == 0:
            draw.rectangle((left, y, right, y + row_h), fill="#FAFBFA")
        draw.text((34, y + 15), label, font=f_label, fill=INK)
        x1 = left + start * week_w + 4
        x2 = left + end * week_w - 4
        color = ACCENT if critical else "#7FA8A1"
        draw.rounded_rectangle((x1, y + 14, x2, y + 42), radius=8, fill=color)
        draw.line((left, y + row_h, right, y + row_h), fill="#EDF2F0", width=1)

    legend_y = top + len(tasks) * row_h + 24
    draw.rounded_rectangle((left, legend_y, left + 30, legend_y + 20), radius=5, fill=ACCENT)
    draw.text((left + 40, legend_y - 2), "Tarea crítica (holgura 0)", font=f_legend, fill=INK)
    draw.rounded_rectangle(
        (left + 310, legend_y, left + 340, legend_y + 20), radius=5, fill="#7FA8A1"
    )
    draw.text((left + 350, legend_y - 2), "Tarea con holgura", font=f_legend, fill=INK)
    draw.text((left + 565, legend_y - 2), "Fuente: docs/CRONOGRAMA.md", font=f_legend, fill=MUTED)

    image.save(OUT / "gantt.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    pipeline()
    gantt()
    print(f"Figuras generadas en {OUT}")
