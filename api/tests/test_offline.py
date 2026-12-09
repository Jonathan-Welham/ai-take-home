"""Tests for the offline classifier and extractor."""

from app.services import offline


def test_classifies_a_w2_before_a_pay_stub():
    doc_type, _ = offline.classify("Form W-2 Wage and Tax Statement 2025 Wages 88,000.00")
    assert doc_type == "w2"


def test_classifies_a_driver_license():
    doc_type, _ = offline.classify("STATE OF NEVADA DRIVER LICENSE SMITH JOHN")
    assert doc_type == "photo_id"


def test_unrecognised_content_falls_back_to_other():
    doc_type, confidence = offline.classify("INVOICE Roofing repair 4,200.00")
    assert doc_type == "other"
    assert confidence < 0.5


def test_extracts_gross_pay_from_a_pay_stub():
    fields = offline.extract("pay_stub", "Gross Pay: 2,180.00\nNet Pay: 1,702.44")
    assert fields["gross_pay"] == "2180.00"


def test_missing_fields_are_omitted_not_nulled():
    fields = offline.extract("pay_stub", "no amounts here at all")
    assert "gross_pay" not in fields


def test_extracts_every_field_from_each_seed_layout():
    stub = offline.extract("pay_stub", "BLUE RIDGE CONTRACTORS\nT W\nPay Period 08/01-08/14/2026\nGross 3,840.00\nNet 2,901.22")
    assert stub == {"employer": "BLUE RIDGE CONTRACTORS", "gross_pay": "3840.00",
                    "net_pay": "2901.22", "period_end": "08/14/2026"}

    bank = offline.extract("bank_statement", "COMMERCE BANK OF THE SOUTHWEST\nStatement Period 07/2026\nAccount ****1188\nEnding 22,910.40")
    assert bank == {"institution": "COMMERCE BANK OF THE SOUTHWEST",
                    "ending_balance": "22910.40", "account_last4": "1188"}

    w2 = offline.extract("w2", "Form W-2 2025\nTOMASZ W\nWages 94,200.00\nBLUE RIDGE CONTRACTORS")
    assert w2 == {"employer": "BLUE RIDGE CONTRACTORS", "wages": "94200.00", "tax_year": "2025"}

    pid = offline.extract("photo_id", "OREGON\nDRIVER LICENSE\nFERREIRA YOLANDA M\nDOB 06/19/1979")
    assert pid == {"full_name": "FERREIRA YOLANDA M", "date_of_birth": "06/19/1979"}

    ins = offline.extract("homeowners_insurance", "HOMEOWNERS POLICY DECLARATION\nPolicy No HO-882145\nDwelling Coverage: 420,000\nAnnual Premium: 1,844.00")
    assert ins == {"policy_number": "HO-882145", "coverage_amount": "420000", "annual_premium": "1844.00"}

    tax = offline.extract("property_tax_bill", "Parcel 0264-331-09\nAnnual Tax: 6,140.28")
    assert tax == {"parcel": "0264-331-09", "annual_tax": "6140.28"}

    cert = offline.extract("counseling_certificate", "Agency: Prairie Housing Alliance\nCompleted: 07/22/2026")
    assert cert == {"agency": "Prairie Housing Alliance", "completed_on": "07/22/2026"}


def test_ytd_and_beginning_amounts_are_not_mistaken_for_current():
    stub = offline.extract("pay_stub", "ACME\nYTD Gross: 30,520.00\nGross Pay: 2,180.00")
    assert stub["gross_pay"] == "2180.00"
    bank = offline.extract("bank_statement", "X BANK\nBeginning Balance: 1.00\nBalance 9.00")
    assert bank["ending_balance"] == "9.00"
