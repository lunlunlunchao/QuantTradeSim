"""Dependency-light chart images for TC1-style reports (Pillow only)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

COLORS = [
    (37, 99, 235),
    (220, 38, 38),
    (5, 150, 105),
    (217, 119, 6),
    (124, 58, 237),
]

GRID = (229, 231, 235)
TEXT = (107, 114, 128)
DARK = (17, 24, 39)


def _range(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 1.0
    low, high = min(values), max(values)
    if high == low:
        high = low + 1.0
    return low, high


def draw_multi_panel(path: Path, title: str, panels: list[dict], width: int = 1200) -> Path:
    """Draw stacked panels. Each panel: {label, values, baseline?, color?, bars?}."""
    panel_h = 190
    header = 50
    height = header + len(panels) * panel_h + 30
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.text((20, 15), title, fill=DARK)

    for index, panel in enumerate(panels):
        y0 = header + index * panel_h
        values = panel.get("values", [])
        baseline = panel.get("baseline") or []
        if not values:
            continue
        low, high = _range(list(values) + list(baseline))
        left, right = 90, width - 30
        top, bottom = y0 + 15, y0 + panel_h - 25

        draw.text((5, y0 + 20), panel.get("label", ""), fill=TEXT)
        draw.rectangle([(left, top), (right, bottom)], outline=GRID)
        for frac in (0.0, 0.5, 1.0):
            y = bottom - (bottom - top) * frac
            draw.line([(left, y), (right, y)], fill=GRID, width=1)
            draw.text((8, y - 6), f"{low + (high - low) * frac:,.2f}", fill=TEXT)

        def xy(v: float, i: int) -> tuple[int, int]:
            x = left + (right - left) * i / max(1, len(values) - 1)
            y = bottom - (bottom - top) * (v - low) / (high - low)
            return int(x), int(y)

        if panel.get("bars"):
            bar_w = max(1, (right - left) // max(1, len(values)) - 1)
            zero_y = bottom - (bottom - top) * (0 - low) / (high - low)
            for i, value in enumerate(values):
                x, y = xy(value, i)
                draw.rectangle([(x, min(y, zero_y)), (x + bar_w, max(y, zero_y))], fill=panel.get("color", COLORS[0]))
        else:
            draw.line([xy(v, i) for i, v in enumerate(values)], fill=panel.get("color", COLORS[0]), width=2)
            if baseline:
                draw.line(
                    [xy(v, i) for i, v in enumerate(baseline[: len(values)])],
                    fill=panel.get("baseline_color", (156, 163, 175)),
                    width=1,
                )

    image.save(path)
    return path


def draw_overlay_curves(
    path: Path, title: str, curves: list[tuple[str, list[float]]], width: int = 1200
) -> Path:
    """TC2 style: many runs normalised to 1.0 at their own start."""
    height = 520
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.text((20, 15), title, fill=DARK)
    left, right, top, bottom = 80, width - 30, 50, height - 70

    normalised = []
    for label, values in curves:
        if len(values) < 2 or values[0] == 0:
            continue
        normalised.append((label, [v / values[0] for v in values]))
    if not normalised:
        image.save(path)
        return path

    all_values = [v for _, series in normalised for v in series]
    low, high = _range(all_values)
    draw.rectangle([(left, top), (right, bottom)], outline=GRID)
    for frac in (0.0, 0.5, 1.0):
        y = bottom - (bottom - top) * frac
        draw.line([(left, y), (right, y)], fill=GRID, width=1)
        draw.text((8, y - 6), f"{low + (high - low) * frac:.2f}", fill=TEXT)

    for index, (_, series) in enumerate(normalised):
        points = []
        for i, value in enumerate(series):
            x = left + (right - left) * i / max(1, len(series) - 1)
            y = bottom - (bottom - top) * (value - low) / (high - low)
            points.append((int(x), int(y)))
        draw.line(points, fill=COLORS[index % len(COLORS)], width=1)

    for index, (label, _) in enumerate(normalised):
        x = left + index * 140
        if x > right - 100:
            break
        draw.rectangle([(x, height - 45), (x + 14, height - 33)], fill=COLORS[index % len(COLORS)])
        draw.text((x + 20, height - 47), label, fill=TEXT)

    image.save(path)
    return path


def draw_bar_series(path: Path, title: str, values: list[float], width: int = 1200) -> Path:
    """TC3 style: bar chart of returns across rolling windows."""
    height = 420
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.text((20, 15), title, fill=DARK)
    left, right, top, bottom = 80, width - 30, 50, height - 60
    low, high = _range(list(values) + [0.0])
    draw.rectangle([(left, top), (right, bottom)], outline=GRID)
    for frac in (0.0, 0.5, 1.0):
        y = bottom - (bottom - top) * frac
        draw.line([(left, y), (right, y)], fill=GRID, width=1)
        draw.text((8, y - 6), f"{(low + (high - low) * frac) * 100:.0f}%", fill=TEXT)

    zero_y = bottom - (bottom - top) * (0.0 - low) / (high - low)
    draw.line([(left, zero_y), (right, zero_y)], fill=(156, 163, 175), width=2)
    slot = (right - left) / max(1, len(values))
    bar_w = max(1, int(slot) - 2)
    for i, value in enumerate(values):
        x = left + int(slot * i)
        y = bottom - (bottom - top) * (value - low) / (high - low)
        color = (5, 150, 105) if value >= 0 else (220, 38, 38)
        draw.rectangle([(x, min(y, zero_y)), (x + bar_w, max(y, zero_y))], fill=color)

    image.save(path)
    return path
