"""Charts as inline SVG, styled from the design tokens."""

import math
from collections.abc import Mapping, Sequence
from textwrap import wrap

from markupsafe import Markup, escape

from app.theme import COLORS, FONTS, SERIES_COLORS, SINGLE_SERIES_COLOR

# Sizes in CSS px (96 per inch). WIDTH is the text column of an A4 page with 18mm side margins.
WIDTH = 657
LABEL_WIDTH = 150
VALUE_WIDTH = 80
BAR_HEIGHT = 18
BAR_GAP = 2
GROUP_GAP = 14
LEGEND_ROW_HEIGHT = 24
FONT_SIZE = 12
LINE_HEIGHT = 15
LABEL_CHARS = 20
LABEL_LINES = 2


def bar_chart(categories: Sequence[str], series: Mapping[str, Sequence[float]]) -> Markup:
    """Draw a horizontal bar chart. Two or more series are grouped per category, with a legend. (might not need to render charts for the moment though)

    :param categories: one label per group of bars, top to bottom. Long labels are wrapped, then cut.
    :param series: series name -> one value per category. Colours follow the order of the series.
    :return: an `<svg>` element, safe to insert in a template.
    :raises ValueError: if there is nothing to draw, a series does not have one value per category,
        a value is negative or not finite, or there are more series than colours
        (the caller must then combine some, e.g. as "Other").
    """
    _check(categories, series)
    colors = (SINGLE_SERIES_COLOR,) if len(series) == 1 else SERIES_COLORS
    largest = max(max(values) for values in series.values())
    scale = (WIDTH - LABEL_WIDTH - VALUE_WIDTH) / largest if largest else 0

    parts: list[Markup] = []
    top = 0
    if len(series) > 1:
        parts, top = _legend(list(series), colors)

    bars_height = len(series) * (BAR_HEIGHT + BAR_GAP) - BAR_GAP
    group_height = max(bars_height, LABEL_LINES * LINE_HEIGHT)
    y = top
    for index, category in enumerate(categories):
        y += GROUP_GAP // 2
        middle = y + group_height / 2
        lines = wrap(category, LABEL_CHARS, max_lines=LABEL_LINES, placeholder="…")
        for number, line in enumerate(lines):
            center = middle + (number - (len(lines) - 1) / 2) * LINE_HEIGHT
            parts.append(_text(0, center, line, "ink-muted"))
        bar_y = middle - bars_height / 2
        for values, color in zip(series.values(), colors):
            length = values[index] * scale
            parts.append(
                Markup('<rect x="{}" y="{:.1f}" width="{:.1f}" height="{}" rx="3" fill="{}"/>').format(
                    LABEL_WIDTH, bar_y, length, BAR_HEIGHT, color
                )
            )
            value = _format(values[index])
            parts.append(_text(LABEL_WIDTH + length + 8, bar_y + BAR_HEIGHT / 2, value, "ink"))
            bar_y += BAR_HEIGHT + BAR_GAP
        y += group_height + GROUP_GAP // 2

    axis = Markup('<rect x="{}" y="{}" width="1" height="{}" fill="{}"/>').format(
        LABEL_WIDTH - 1, top, y - top, COLORS["border"]
    )
    return Markup(
        '<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{1}" viewBox="0 0 {0} {1}">{2}{3}</svg>'
    ).format(WIDTH, y, axis, Markup("").join(parts))


def _check(categories: Sequence[str], series: Mapping[str, Sequence[float]]) -> None:
    if not categories or not series:
        raise ValueError("a bar chart needs at least one category and one series")
    if len(series) > len(SERIES_COLORS):
        raise ValueError(f"at most {len(SERIES_COLORS)} series, got {len(series)}: combine some as 'Other'")
    for name, values in series.items():
        if len(values) != len(categories):
            raise ValueError(f"series {name!r} has {len(values)} values for {len(categories)} categories")
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise ValueError(f"series {name!r} has a negative or non-finite value")


def _legend(names: list[str], colors: Sequence[str]) -> tuple[list[Markup], int]:
    """Return the legend's parts and its height; three entries per row."""
    parts = []
    for index, (name, color) in enumerate(zip(names, colors)):
        row, column = divmod(index, 3)
        x = column * WIDTH // 3
        y = row * LEGEND_ROW_HEIGHT + 2
        parts.append(
            Markup('<rect x="{}" y="{}" width="12" height="12" rx="3" fill="{}"/>').format(x, y, color)
        )
        label = name if len(name) <= 30 else name[:29] + "…"
        parts.append(_text(x + 18, y + 6, label, "ink-muted"))
    rows = math.ceil(len(names) / 3)
    return parts, rows * LEGEND_ROW_HEIGHT


def _text(x: float, center: float, content: str, color: str) -> Markup:
    """Return text whose digits and capitals are vertically centred on `center`."""
    return Markup('<text x="{:.1f}" y="{:.1f}" font-family="{}" font-size="{}" fill="{}">{}</text>').format(
        x, center + FONT_SIZE * 0.35, FONTS["body"], FONT_SIZE, COLORS[color], escape(content)
    )


def _format(value: float) -> str:
    """Format with thousands separators and at most two decimals: 1234.5 -> 1,234.5."""
    text = f"{value:,.2f}"
    return text.rstrip("0").rstrip(".")
