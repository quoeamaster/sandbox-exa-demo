import io
import logging
import subprocess
import sys

import pytest
from pypdf import PdfReader

from app.sample import sample_pdf
from app.theme import FONTS


@pytest.fixture(scope="module")
def sample() -> PdfReader:
    return PdfReader(io.BytesIO(sample_pdf()))


def test_fonts_are_embedded(sample):
    embedded = set()
    for page in sample.pages:
        for font in page["/Resources"]["/Font"].values():
            for descendant in font.get_object().get("/DescendantFonts", []):
                descriptor = descendant.get_object()["/FontDescriptor"].get_object()
                if {"/FontFile", "/FontFile2", "/FontFile3"} & descriptor.keys():
                    embedded.add(str(descriptor["/FontName"]).replace("-", " "))

    for family in FONTS.values():
        assert any(family in name for name in embedded), (family, embedded)


def test_sample_is_a4(sample):
    box = sample.pages[0].mediabox
    assert (round(box.width), round(box.height)) == (595, 842)


def test_long_table_repeats_its_header(sample):
    texts = [page.extract_text() for page in sample.pages]
    table_pages = [text for text in texts if "Placeholder" in text]

    assert len(table_pages) >= 2
    assert all("Category" in text for text in table_pages)


def test_page_numbers(sample):
    count = len(sample.pages)
    for number, page in enumerate(sample.pages, start=1):
        assert f"{number} / {count}" in page.extract_text()


def test_weasyprint_accepts_the_whole_style(caplog):
    """WeasyPrint logs a warning for CSS it ignores and files it cannot load."""
    with caplog.at_level(logging.WARNING, logger="weasyprint"):
        logging.getLogger("weasyprint").propagate = True
        sample_pdf()

    assert [record.getMessage() for record in caplog.records] == []


def test_sample_command_writes_a_pdf(tmp_path):
    output = tmp_path / "sample.pdf"
    subprocess.run([sys.executable, "-m", "app.sample", str(output)], check=True)

    assert output.read_bytes().startswith(b"%PDF-")
