# 005a · report · Create visual style template

- **Service:** `report` (Python 3.13, FastAPI, WeasyPrint)
- **Status:** Approved
- **Parent:** `005-report-generate-pdf-from-exa-response`
- **Type:** sub-PRD (one PR, ~8 source files, plus tests, font files and `uv.lock`)

## Goal

One reusable visual style for every report, based on https://antithesis.com/, proven by a sample PDF
that shows each element.

## Scope

**In**
- Minimal `report` scaffold: `pyproject.toml`, `app/main.py` with `GET /health`.
- Design tokens, stylesheet, bundled fonts, bar-chart helper.
- A sample page with placeholder content, and a command that renders it to PDF.

**Out**
- Exa parsing, the real report layout, the report endpoint, storage (005b to 005d).
- Dark theme, multiple themes, chart types other than horizontal bar, cover page, logo.
- Exa logos or specific font files.

## Design

Site values were read from its CSS on 2026-12-25. Sizes are adapted from screen px to A4 pt.

### Palette

| token | hex | use | origin |
|---|---|---|---|
| `paper` | `#fcfbf9` | page background | site |
| `ink` | `#16031b` | body text, h3 | site |
| `plum` | `#310834` | h1, h2 | site |
| `ink-muted` | `#5b4d5e` | captions, chart labels, quotes | site's 70% ink, flattened |
| `ink-subtle` | `#7a687b` | page number | site |
| `eyebrow` | `#984956` | small label above h1 | site |
| `accent` | `#ffa091` | separator, quote bar; **never text** (1.9:1 contrast) | site |
| `accent-tint` | `#fcf4f1` | quote background | site's 8% accent, flattened |
| `surface` | `#f1efed` | table header | site's 5% ink, flattened |
| `border` | `#e5e2e3` | table rows, chart axis | site's 10% ink, flattened |

All text colours reach at least 4.5:1 on `paper`.

### Typography

The site's fonts are Stringer (headings), Onsite (body) and Onsite SemiMono (labels). We have no
licence for them, so we bundle open fonts (SIL OFL), each with its licence file.

| element | font | size / line height | weight | tracking | colour |
|---|---|---|---|---|---|
| h1 | Newsreader | 30pt / 1.1 | 300 | -0.03em | `plum` |
| h2 | Newsreader | 20pt / 1.2 | 300 | -0.02em | `plum` |
| h3 | Newsreader | 14pt / 1.3 | 400 | -0.01em | `ink` |
| body | Noto Sans | 10pt / 1.5 | 400 | 0 | `ink` |
| table | Noto Sans | 9pt / 1.5 | 400, header 500 | 0 | `ink` |
| caption | Noto Sans | 8.5pt / 1.4 | 400 | 0 | `ink-muted` |
| eyebrow | Noto Sans, uppercase | 8pt / 1.5 | 400 | 0.05em | `eyebrow` |

### Elements

- **Page:** A4, margins 20mm top/bottom and 18mm sides, `page / pages` bottom right.
- **Separator (`hr`):** 1pt line, transparent -> `accent` at 25% to 75% -> transparent, as on the site.
  18pt of space above and below.
- **Table:** full width, `surface` header, 0.5pt `border` line under each row, no vertical lines,
  numbers right-aligned. The header repeats on each page and rows never split across pages.
- **Quote / highlight:** 2.25pt `accent` bar on the left, `accent-tint` background.
- **Image:** full column width at most, 9pt rounded corners (the site's 12px), caption below.
- **Graph:** horizontal bars, 3px rounded, one colour per series, value at the bar's end, no gridlines.
  Text is always ink, never the series colour.
- **Page breaks:** a heading stays with what follows it; graphs, quotes and images do not split.

### Graph colours

A single series uses `#685dea`. For several, assign in this fixed order; beyond five, group as "Other".

`#e66e5c` coral · `#685dea` violet · `#1b9aa8` teal · `#982f5c` bordeaux · `#9c7a11` ochre

Coral, violet and bordeaux are site colours. Teal and ochre were added to complete the set, which passes
colour-blind separation and 3:1 contrast checks on `paper`.

## How Python applies the styles

WeasyPrint, already set up in `docker/report.dockerfile`, converts HTML + CSS to PDF. So an h1 style
is an ordinary CSS rule; no PDF drawing code is needed. The fonts are embedded in the PDF.

| approach | how | verdict |
|---|---|---|
| A. Plain stylesheet | every value in `report.css` | simplest, but graph colours must be duplicated in Python |
| **B. Python tokens + stylesheet** | tokens in Python, emitted as CSS variables; `report.css` uses `var(--…)`; graphs read the same tokens | **recommended**: one place to change a value |
| C. Inline styles | Python writes `style="…"` on each element | repetitive, hard to restyle |
| D. ReportLab | `ParagraphStyle(fontName=…, fontSize=…, textColor=…)` objects, no HTML | full control, but layout is hand-coded and WeasyPrint is dropped |

Why B over A: in a WeasyPrint 70.0 test, inline SVG graphs ignored the page's CSS (class and `var()`
fills came out black). Graphs therefore need literal colours from Python.

Example for h1 (sketch):

```python
# theme.py
TOKENS = {"plum": "#310834", "font-heading": "Newsreader", "h1-size": "30pt"}

def css_variables() -> str:
    return ":root{" + "".join(f"--{k}:{v};" for k, v in TOKENS.items()) + "}"
```
```css
/* report.css */
@font-face { font-family: Newsreader; src: url(fonts/Newsreader.ttf); }
h1 { font-family: var(--font-heading); font-size: var(--h1-size); font-weight: 300; color: var(--plum); }
```
```python
HTML(string=html, base_url=ASSETS_DIR).write_pdf(path, stylesheets=[...])
```

The site's `hsl(from …)` tints are not supported by WeasyPrint, hence the flattened hex values above.

### Files

```
report/
  pyproject.toml
  app/main.py              # /health
  app/theme.py             # tokens -> CSS variables
  app/charts.py            # bar chart -> SVG
  app/render.py            # template + CSS -> PDF bytes
  app/sample.py            # uv run python -m app.sample <output.pdf>
  app/assets/report.css
  app/assets/sample.html   # Jinja2 template
  app/assets/fonts/        # 2 fonts + licences
  tests/
```

## Acceptance criteria

- The sample command writes a PDF showing every element above, and the owner approves its look.
- Tests check that: the PDF embeds both fonts; the CSS variables match the tokens; graph fills are
  token colours; a long table repeats its header on page 2; `/health` returns 200. No network access.
- `docker compose --profile prod build report` succeeds, and the container (uid 10001) can write to
  `/reports` (both deferred from PRD 004).

## Decisions

- Approach B: Python tokens + stylesheet.
- Page background: off-white `#fcfbf9`.
- Fonts, after the sample reviews: Newsreader for h1 to h3, Noto Sans for everything else.
  No CJK support in this phase. Noto Sans also covers Greek and Cyrillic; Newsreader does not, so
  headings in those scripts would fall back to another font.

## Open questions

- None.
