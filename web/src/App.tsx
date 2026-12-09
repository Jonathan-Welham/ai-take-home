import { useCallback, useEffect, useState } from "react";
import LoanList from "./components/LoanList";
import DocumentList, { type Detail } from "./components/DocumentList";
import DocumentDetail from "./components/DocumentDetail";
import {
  listLoans,
  getLoan,
  getMissing,
  classifyPending,
  describeError,
  type Loan,
} from "./lib/api";

export default function App() {
  const [loans, setLoans] = useState<Loan[] | null>(null);
  const [loansError, setLoansError] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [detailReloads, setDetailReloads] = useState(0);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadLoans = useCallback(() => {
    setLoansError(null);
    return listLoans()
      .then(setLoans)
      .catch((e) => setLoansError(describeError(e)));
  }, []);

  useEffect(() => {
    loadLoans();
  }, [loadLoans]);

  useEffect(() => {
    if (selected === null) {
      setDetail(null);
      return;
    }
    let current = true;
    setDetail({ status: "loading" });
    Promise.all([getLoan(selected), getMissing(selected)])
      .then(([loan, missing]) => {
        if (current) setDetail({ status: "ready", documents: loan.documents, missing });
      })
      .catch((e) => {
        if (current) setDetail({ status: "error", message: describeError(e) });
      });
    return () => {
      current = false;
    };
  }, [selected, detailReloads]);

  const reloadDetail = () => setDetailReloads((n) => n + 1);

  function selectLoan(id: number) {
    setSelected(id);
    setSelectedDocId(null);
  }

  async function runClassifier() {
    setBusy(true);
    setResult(null);
    setActionError(null);
    try {
      const { classified } = await classifyPending();
      // Say what happened. Most of what this changes is not on screen -- the
      // loan list shows counts, not types -- so without this the button looks
      // like it did nothing.
      setResult(
        classified.length === 0
          ? "Nothing to classify. Everything already has a type."
          : `Classified ${classified.length} document${
              classified.length === 1 ? "" : "s"
            }.`
      );
      reloadDetail();
      await loadLoans();
    } catch (e) {
      setActionError(describeError(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="wrap">
      <h1>Loan Intake Triage</h1>
      <p className="sub">
        Documents arrive against a loan file, get classified, and the file is
        checked against a per-product checklist.
      </p>

      <div className="actions">
        <button onClick={runClassifier} disabled={busy}>
          {busy ? "Classifying…" : "Classify unclassified documents"}
        </button>
        {result && <span className="result">{result}</span>}
        {actionError && <span className="result error" role="alert">{actionError}</span>}
      </div>

      <div className="grid">
        <LoanList
          loans={loans}
          error={loansError}
          onRetry={loadLoans}
          selected={selected}
          onSelect={selectLoan}
        />
        <DocumentList
          detail={detail}
          onRetry={reloadDetail}
          selectedDocId={selectedDocId}
          onSelectDoc={setSelectedDocId}
        />
      </div>

      {selectedDocId !== null && (
        <DocumentDetail key={`${selectedDocId}-${detailReloads}`} docId={selectedDocId} />
      )}
    </div>
  );
}
