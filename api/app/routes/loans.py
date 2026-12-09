"""Routes for loan files and the missing-document report."""

from fastapi import APIRouter, HTTPException

from app import db
from app.services import checklist, classifier, duplicates

router = APIRouter(prefix="/loans", tags=["loans"])


@router.get("")
def list_loans():
    """List every loan file with a count of its documents."""
    return db.query(
        """SELECT lf.id, lf.reference, lf.borrower_name, lf.product,
                  lf.status, lf.opened_at,
                  count(d.id) AS document_count
             FROM loan_file lf
             LEFT JOIN document d ON d.loan_file_id = lf.id
            GROUP BY lf.id
            ORDER BY lf.opened_at DESC"""
    )


@router.get("/{loan_id}")
def get_loan(loan_id: int):
    """Return one loan file with its documents."""
    rows = db.query("SELECT * FROM loan_file WHERE id = %s", (loan_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="loan file not found")

    loan = rows[0]
    documents = db.query(
        """SELECT id, filename, doc_type, confidence, uploaded_at
             FROM document WHERE loan_file_id = %s ORDER BY uploaded_at""",
        (loan_id,),
    )
    loan["documents"] = [classifier.with_review_flag(d) for d in documents]
    return loan


@router.get("/{loan_id}/missing")
def missing_documents(loan_id: int):
    """Report whether this loan file is complete against its product's checklist.

    `status` is complete, incomplete, or cannot_evaluate. See
    app/services/checklist.py for the rules.
    """
    rows = db.query("SELECT * FROM loan_file WHERE id = %s", (loan_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="loan file not found")

    loan = rows[0]
    documents = db.query(
        "SELECT id, doc_type FROM document WHERE loan_file_id = %s ORDER BY id",
        (loan_id,),
    )
    verdict = checklist.evaluate(loan["product"], _required_types(loan["product"]), documents)

    return {
        "loan_file_id": loan_id,
        "reference": loan["reference"],
        "product": loan["product"],
        **verdict,
    }


def _required_types(product: str | None) -> list[str]:
    if product is None:
        return []
    rows = db.query(
        "SELECT doc_type FROM checklist_item WHERE product = %s AND required = true",
        (product,),
    )
    return [r["doc_type"] for r in rows]


@router.get("/{loan_id}/duplicates")
def duplicate_documents(loan_id: int):
    """Group documents on this loan file that have identical extracted text.

    Read-only. Nothing is deleted or hidden; the caller decides what to do.
    """
    rows = db.query("SELECT * FROM loan_file WHERE id = %s", (loan_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="loan file not found")

    loan = rows[0]
    documents = db.query(
        """SELECT id, filename, content, uploaded_at
             FROM document WHERE loan_file_id = %s""",
        (loan_id,),
    )

    return {
        "loan_file_id": loan_id,
        "reference": loan["reference"],
        "duplicate_groups": duplicates.find_duplicates(documents),
    }
