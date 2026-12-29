import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from app import database

NOW = datetime(2026, 12, 28, 7, 0, tzinfo=UTC)


def insert(exa_request_id="r1", title="t"):
    return database.insert_report(exa_request_id, title, "{}", "{}", NOW)


def test_creates_the_table_and_index(reports_dir):
    database.create_database()

    with closing(sqlite3.connect(reports_dir / "reports.db")) as connection:
        names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
        columns = [row[1] for row in connection.execute("PRAGMA table_info(reports)")]
        journal = connection.execute("PRAGMA journal_mode").fetchone()[0]
    assert {"reports", "idx_reports_exa_request_id"} <= names
    assert columns == ["id", "exa_request_id", "title", "status", "success", "failure_reason", "pdf_path",
                       "request_json", "response_json", "created_at"]
    assert journal == "delete"
    assert (reports_dir / "reports.db").stat().st_mode & 0o777 == 0o666


def test_creating_again_keeps_the_records():
    database.create_database()
    report_id = insert()
    database.create_database()

    assert database.get_report(report_id)["title"] == "t"


def test_unusable_folder_gives_a_clear_error(tmp_path, monkeypatch):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path / "file"))

    with pytest.raises(RuntimeError, match="REPORTS_DIR"):
        database.create_database()


def test_read_only_database_gives_a_clear_error(monkeypatch):
    monkeypatch.setattr(database.os, "access", lambda *_: False)  # chmod would not stop a root user

    with pytest.raises(RuntimeError, match="no write access"):
        database.create_database()


def test_status_changes():
    database.create_database()
    done, failed = insert(), insert()

    record = database.get_report(done)
    assert (record["status"], record["success"], record["created_at"]) == ("pending", 0, "2026-12-28T07:00:00Z")

    database.mark_done(done, "000001/report.pdf")
    record = database.get_report(done)
    assert (record["status"], record["success"], record["pdf_path"]) == ("done", 1, "000001/report.pdf")
    assert record["failure_reason"] is None

    database.mark_failed(failed, "why")
    record = database.get_report(failed)
    assert (record["status"], record["success"], record["failure_reason"]) == ("failed", 0, "why")


def test_failed_search_is_told_apart_from_a_failed_report():
    database.create_database()
    database.mark_failed(insert(), "no schema")
    report_id = database.insert_failed_search("q", '{"query": "q"}', "Exa search failed: 429", NOW)

    with closing(sqlite3.connect(database.database_path())) as connection:
        found = connection.execute("SELECT id FROM reports WHERE response_json = 'null'").fetchall()
    assert found == [(report_id,)]


@pytest.mark.parametrize("change", ["success = 1", "status = 'done'", "status = 'other'"])
def test_status_and_success_cannot_disagree(change):
    database.create_database()
    insert()

    with closing(sqlite3.connect(database.database_path())) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(f"UPDATE reports SET {change}")


def test_values_are_not_run_as_sql():
    database.create_database()
    text = "'); DROP TABLE reports; --"
    report_id = insert(text, text)

    assert [row["id"] for row in database.find_reports(text)] == [report_id]
    assert database.find_reports("' OR '1'='1") == []


def test_newest_first_by_time_then_id():
    database.create_database()
    late = database.insert_report(None, "t", "{}", "{}", NOW + timedelta(hours=1))
    first, second = insert(), insert()

    assert [row["id"] for row in database.find_reports()] == [late, second, first]
    assert [row["id"] for row in database.find_reports(limit=2)] == [late, second]


def test_unknown_id():
    database.create_database()

    assert database.get_report(99) is None
