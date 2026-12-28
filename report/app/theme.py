"""Design tokens: the one place that holds the report's colours, fonts and type scale.

`report.css` reads them as CSS variables (see `css_variables`); `charts.py` reads them directly,
because WeasyPrint does not apply the page's CSS to inline SVG.
"""

from dataclasses import dataclass

COLORS = {
    "paper": "#fcfbf9",
    "ink": "#16031b",
    "plum": "#310834",
    "ink-muted": "#5b4d5e",
    "ink-subtle": "#7a687b",
    "eyebrow": "#984956",
    "accent": "#ffa091",  # decoration only: too light for text
    "accent-tint": "#fcf4f1",
    "surface": "#f1efed",
    "border": "#e5e2e3",
    "exa-blue": "#1018eb",  # the Exa mark's own colour (assets/exa-mark.svg); not for text
}

# Graph fills. The order is what makes neighbours distinguishable for colour-blind readers: keep it.
SINGLE_SERIES_COLOR = "#685dea"
SERIES_COLORS = ("#e66e5c", "#685dea", "#1b9aa8", "#982f5c", "#9c7a11")

# Family names match the @font-face rules in report.css.
FONTS = {
    "heading": "Newsreader",
    "body": "Noto Sans",
    "mono": "Noto Sans Mono",
}


@dataclass(frozen=True)
class TextStyle:
    """How one kind of text looks. `font` and `color` are keys of FONTS and COLORS."""

    font: str
    size: str
    line_height: str
    weight: int
    tracking: str
    color: str


TEXT_STYLES = {
    "h1": TextStyle("heading", "30pt", "1.1", 300, "-0.03em", "plum"),
    "h2": TextStyle("heading", "20pt", "1.2", 300, "-0.02em", "plum"),
    "h3": TextStyle("heading", "14pt", "1.3", 400, "-0.01em", "ink"),
    "body": TextStyle("body", "10pt", "1.5", 400, "0", "ink"),
    "table": TextStyle("body", "9pt", "1.5", 400, "0", "ink"),
    "caption": TextStyle("body", "8.5pt", "1.4", 400, "0", "ink-muted"),
    "eyebrow": TextStyle("body", "8pt", "1.5", 400, "0.05em", "eyebrow"),
    "code": TextStyle("mono", "7pt", "1.35", 400, "0", "ink"),
}


def css_variables() -> str:
    """Return the tokens as a CSS `:root` rule, e.g. `--color-plum`, `--font-body`, `--h1-size`."""
    variables = {f"color-{name}": value for name, value in COLORS.items()}
    variables |= {f"font-{name}": f'"{family}"' for name, family in FONTS.items()}
    for name, style in TEXT_STYLES.items():
        variables |= {
            f"{name}-font": f"var(--font-{style.font})",
            f"{name}-size": style.size,
            f"{name}-line-height": style.line_height,
            f"{name}-weight": str(style.weight),
            f"{name}-tracking": style.tracking,
            f"{name}-color": f"var(--color-{style.color})",
        }
    body = "\n".join(f"  --{name}: {value};" for name, value in variables.items())
    return f":root {{\n{body}\n}}\n"
