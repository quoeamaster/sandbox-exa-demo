"""Files in the report repository (PRD 005d): `REPORTS_DIR/{report id, 6 digits}/report.pdf`."""

import os
from pathlib import Path

DEFAULT_REPORTS_DIR = "/reports"
PDF_NAME = "report.pdf"

# Open to every user: on Linux the prod container writes as uid 10001, and the host user must still be
# able to manage the files. Set with chmod, because the process umask would restrict a creation mode.
DIR_MODE = 0o777
FILE_MODE = 0o666


def reports_dir() -> Path:
    """The report repository. Read on every call, so tests can point it to a temporary folder."""
    return Path(os.environ.get("REPORTS_DIR") or DEFAULT_REPORTS_DIR)


def folder_name(report_id: int) -> str:
    return f"{report_id:06d}"


def save_pdf(report_id: int, pdf: bytes) -> str:
    """Write the PDF into a new folder and return its path relative to the report repository.

    :raises FileExistsError: if the report's folder already exists: an old report is never replaced.
    """
    relative = Path(folder_name(report_id)) / PDF_NAME
    path = reports_dir() / relative
    path.parent.mkdir()
    path.parent.chmod(DIR_MODE)
    path.write_bytes(pdf)
    path.chmod(FILE_MODE)
    return relative.as_posix()


def find_pdf(pdf_path: str | None) -> Path | None:
    """The absolute path of a saved PDF; None if the report has none or the file is gone."""
    if not pdf_path:
        return None
    path = reports_dir() / pdf_path
    return path if path.is_file() else None
