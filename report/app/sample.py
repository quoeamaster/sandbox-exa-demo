"""Write a sample PDF that shows every element of the report style, with placeholder content.

Usage: uv run python -m app.sample <output.pdf>
"""

import sys
from pathlib import Path

from app.charts import bar_chart
from app.render import render_pdf

CATEGORIES = ["Alpha", "Beta", "Gamma", "A longer category name that wraps"]


def sample_pdf() -> bytes:
    """Return the sample PDF. Its table is long enough to continue on another page."""
    return render_pdf(
        "sample.html",
        rows=[(f"Item {number}", "Placeholder", f"{number * 137:,}") for number in range(1, 41)],
        single_chart=bar_chart(CATEGORIES, {"Value": [82, 64, 41, 23]}),
        multi_chart=bar_chart(
            CATEGORIES[:3],
            {
                "First": [82, 64, 41],
                "Second": [70, 58, 49],
                "Third": [55, 61, 30],
                "Fourth": [38, 45, 52],
                "Other": [20, 12, 17],
            },
        ),
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m app.sample <output.pdf>")
    Path(sys.argv[1]).write_bytes(sample_pdf())
    print(f"wrote {sys.argv[1]}")
