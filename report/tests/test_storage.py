import pytest

from app import storage


def test_saves_the_pdf_in_a_folder_named_after_the_id(reports_dir):
    relative = storage.save_pdf(7, b"%PDF-x")

    assert relative == "000007/report.pdf"
    assert (reports_dir / relative).read_bytes() == b"%PDF-x"
    assert storage.find_pdf(relative) == reports_dir / relative


def test_files_are_open_to_every_user(reports_dir):
    path = reports_dir / storage.save_pdf(1, b"x")

    assert path.stat().st_mode & 0o777 == 0o666
    assert path.parent.stat().st_mode & 0o777 == 0o777


def test_an_existing_folder_is_not_overwritten(reports_dir):
    storage.save_pdf(1, b"old")

    with pytest.raises(FileExistsError):
        storage.save_pdf(1, b"new")
    assert (reports_dir / "000001/report.pdf").read_bytes() == b"old"


@pytest.mark.parametrize("pdf_path", [None, "000009/report.pdf"])
def test_find_pdf_without_a_file(pdf_path):
    assert storage.find_pdf(pdf_path) is None


def test_default_folder(monkeypatch):
    monkeypatch.delenv("REPORTS_DIR")

    assert str(storage.reports_dir()) == "/reports"
