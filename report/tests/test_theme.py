import re

from app.render import ASSETS_DIR
from app.theme import COLORS, FONTS, TEXT_STYLES, css_variables

STYLESHEET = (ASSETS_DIR / "report.css").read_text()


def test_css_variables_match_the_tokens():
    css = css_variables()

    for name, value in COLORS.items():
        assert f"--color-{name}: {value};" in css
    for name, family in FONTS.items():
        assert f'--font-{name}: "{family}";' in css
    for name, style in TEXT_STYLES.items():
        assert f"--{name}-size: {style.size};" in css
        assert f"--{name}-weight: {style.weight};" in css
        assert f"--{name}-color: var(--color-{style.color});" in css


def test_stylesheet_uses_only_defined_variables():
    defined = set(re.findall(r"(--[\w-]+):", css_variables()))
    used = set(re.findall(r"var\((--[\w-]+)\)", STYLESHEET))

    assert used
    assert used <= defined


def test_stylesheet_has_no_hard_coded_colours():
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", STYLESHEET)


def test_every_font_is_declared_and_bundled_with_its_licence():
    for family in FONTS.values():
        assert f'@font-face {{ font-family: "{family}";' in STYLESHEET
    files = re.findall(r'url\("(fonts/[^"]+)"\)', STYLESHEET)
    assert len(files) == len(set(FONTS.values()))
    for file in files:
        path = ASSETS_DIR / file
        assert path.is_file()
        assert (path.parent / f"{path.stem}-OFL.txt").is_file()
