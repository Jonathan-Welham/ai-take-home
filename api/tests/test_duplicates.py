"""Tests for duplicate document detection."""

from datetime import datetime

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.services import duplicates

BANK_STATEMENT = (
    "COMMERCE BANK OF THE SOUTHWEST\n"
    "Statement Period 07/2026\n"
    "Account ****1188\n"
    "Ending 22,910.40"
)

FIRST_MERIDIAN = (
    "FIRST MERIDIAN BANK\n"
    "Statement Period: July 2026\n"
    "Account ending 4417\n"
    "Beginning Balance: 12,884.10\n"
    "Ending Balance: 11,203.77"
)

SCAN_0001_PAY_STUB = (
    "ACME PAYROLL SERVICES\n"
    "Employee: M. HALLOWAY\n"
    "Pay Period: 07/01/2026 - 07/15/2026\n"
    "Gross Pay: 2,180.00\n"
    "Net Pay: 1,702.44\n"
    "YTD Gross: 30,520.00"
)

STUB1 = (
    "CASCADE HEALTH SYSTEMS\n"
    "Y FERREIRA\n"
    "Pay date 08/07/2026\n"
    "Gross 3,250.00\n"
    "Net 2,441.88"
)

STUB2 = (
    "CASCADE HEALTH SYSTEMS\n"
    "Y FERREIRA\n"
    "Pay date 07/24/2026\n"
    "Gross 3,250.00\n"
    "Net 2,441.88"
)


def _doc(doc_id, filename, content, uploaded_at="2026-08-19T08:46:00"):
    return {
        "id": doc_id,
        "filename": filename,
        "content": content,
        "uploaded_at": datetime.fromisoformat(uploaded_at),
    }


def test_normalize_ignores_case_and_whitespace():
    assert duplicates.normalize("  Account\t****1188 \r\n  Ending  ") == "account ****1188 ending"


def test_fingerprint_matches_for_case_and_whitespace_variants():
    variant = "  commerce bank of the southwest\n\nstatement period 07/2026\tACCOUNT ****1188 ending 22,910.40 "
    assert duplicates.fingerprint(variant) == duplicates.fingerprint(BANK_STATEMENT)


def test_fingerprint_differs_when_a_distinguishing_field_differs():
    assert duplicates.fingerprint(STUB1) != duplicates.fingerprint(STUB2)


def test_three_identical_uploads_form_one_group_canonical_is_first_upload():
    documents = [
        _doc(39, "upload (2).pdf", BANK_STATEMENT, "2026-08-19T08:53:00"),
        _doc(37, "upload.pdf", BANK_STATEMENT, "2026-08-19T08:46:00"),
        _doc(38, "upload (1).pdf", BANK_STATEMENT, "2026-08-19T08:51:00"),
    ]

    groups = duplicates.find_duplicates(documents)

    assert groups == [
        {
            "canonical_id": 37,
            "duplicate_ids": [38, 39],
            "filenames": ["upload.pdf", "upload (1).pdf", "upload (2).pdf"],
            "reason": "identical_content",
        }
    ]


def test_renamed_resubmission_is_grouped_and_earliest_upload_is_canonical():
    documents = [
        _doc(5, "first_meridian_july.pdf", FIRST_MERIDIAN, "2026-08-09T08:20:00"),
        _doc(2, "scan_0002.pdf", FIRST_MERIDIAN, "2026-08-03T09:14:00"),
        _doc(1, "scan_0001.pdf", SCAN_0001_PAY_STUB, "2026-08-03T09:14:00"),
    ]

    groups = duplicates.find_duplicates(documents)

    assert len(groups) == 1
    assert groups[0]["canonical_id"] == 2
    assert groups[0]["duplicate_ids"] == [5]
    assert groups[0]["filenames"] == ["scan_0002.pdf", "first_meridian_july.pdf"]


def test_equal_upload_times_are_broken_by_lowest_id():
    same_time = "2026-08-19T08:46:00"
    documents = [
        _doc(9, "copy.pdf", BANK_STATEMENT, same_time),
        _doc(4, "original.pdf", BANK_STATEMENT, same_time),
    ]

    groups = duplicates.find_duplicates(documents)

    assert groups[0]["canonical_id"] == 4
    assert groups[0]["duplicate_ids"] == [9]


def test_consecutive_pay_stubs_with_different_pay_dates_are_not_duplicates():
    documents = [
        _doc(17, "stub1.pdf", STUB1, "2026-08-07T16:22:00"),
        _doc(18, "stub2.pdf", STUB2, "2026-08-07T16:22:00"),
    ]

    assert duplicates.find_duplicates(documents) == []


def test_a_single_document_has_no_duplicates():
    assert duplicates.find_duplicates([_doc(1, "scan.pdf", BANK_STATEMENT)]) == []


def test_route_reports_duplicate_groups_for_a_loan_file(monkeypatch):
    loan_rows = [{"id": 11, "reference": "LF-10031"}]
    document_rows = [
        _doc(37, "upload.pdf", BANK_STATEMENT, "2026-08-19T08:46:00"),
        _doc(38, "upload (1).pdf", BANK_STATEMENT, "2026-08-19T08:51:00"),
    ]

    def fake_query(sql, params=()):
        if "FROM loan_file" in sql:
            return loan_rows if params == (11,) else []
        return document_rows

    monkeypatch.setattr(db, "query", fake_query)

    response = TestClient(app).get("/loans/11/duplicates")

    assert response.status_code == 200
    body = response.json()
    assert body["loan_file_id"] == 11
    assert body["reference"] == "LF-10031"
    assert body["duplicate_groups"][0]["canonical_id"] == 37
    assert body["duplicate_groups"][0]["duplicate_ids"] == [38]


def test_route_returns_404_for_a_missing_loan_file(monkeypatch):
    monkeypatch.setattr(db, "query", lambda sql, params=(): [])

    response = TestClient(app).get("/loans/999/duplicates")

    assert response.status_code == 404
