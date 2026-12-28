"""Write a report from a request + response file, as PDF and HTML.

Usage: uv run python -m app.sample_report <request.json> <response.json> <out-dir>
           [--name NAME] [--no-summary]

Writes <out-dir>/<name>.pdf and <name>.html. `--no-summary` drops `output.content.summary`, to show
the fallback to findings. Nothing here calls Exa.
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from app.compose import compose_html
from app.models import ExaRequest, ExaResponse
from app.render import html_to_pdf
from app.transform import build_report


def write_samples(
    request_file: Path,
    response_file: Path,
    out_dir: Path,
    name: str,
    no_summary: bool = False,
) -> list[Path]:
    """Write the report as PDF and as standalone HTML; return the two paths."""
    raw = json.loads(response_file.read_text())
    if no_summary and isinstance((raw.get("output") or {}).get("content"), dict):
        raw["output"]["content"].pop("summary", None)
    request = ExaRequest.model_validate(json.loads(request_file.read_text()))
    report = build_report(request, ExaResponse.model_validate(raw), datetime.now(UTC))

    out_dir.mkdir(parents=True, exist_ok=True)
    pdf, html = out_dir / f"{name}.pdf", out_dir / f"{name}.html"
    pdf.write_bytes(html_to_pdf(compose_html(report)))
    html.write_text(compose_html(report, standalone=True))
    return [pdf, html]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.sample_report")
    parser.add_argument("request", type=Path)
    parser.add_argument("response", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--name", default="report")
    parser.add_argument("--no-summary", action="store_true")
    args = parser.parse_args()

    for path in write_samples(args.request, args.response, args.out_dir, args.name, args.no_summary):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
