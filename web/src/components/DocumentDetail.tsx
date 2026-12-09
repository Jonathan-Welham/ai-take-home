import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  extractDocument,
  getDocument,
  type DocumentDetail as DocumentDetailRecord,
  type Extraction,
} from "../lib/api";
import { confidenceTitle, formatConfidence, formatDocType, storedTitle } from "../lib/format";
import Pill from "./Pill";
import ReviewFlag from "./ReviewFlag";
import StatusMessage from "./StatusMessage";

type FieldRow = { name: string; value: string | null };

// The panel knows which action failed, so it can be more specific than the
// app-wide describeError for the statuses these two endpoints return.
const ERROR_BY_STATUS: Record<number, string> = {
  404: "This document no longer exists.",
  409: "This document has no type yet. Classify it first.",
  502: "The extraction service returned an unreadable answer. Try again.",
};

function describeDocumentError(error: unknown, action: string): string {
  if (error instanceof ApiError) {
    return ERROR_BY_STATUS[error.status] ?? `${action} failed: ${error.message}`;
  }
  return `${action} failed. Try again.`;
}

// Rows arrive ordered by id, so if a field appears more than once (legacy runs
// from before extraction replaced its rows) the latest value wins.
function splitFieldRows(expected: string[], extractions: Extraction[]) {
  const values = new Map(extractions.map((e) => [e.field_name, e.field_value]));
  const expectedRows: FieldRow[] = expected.map((name) => ({
    name,
    value: values.get(name) ?? null,
  }));
  const extraRows: FieldRow[] = [...values]
    .filter(([name]) => !expected.includes(name))
    .map(([name, value]) => ({ name, value }));
  return { expectedRows, extraRows };
}

const formatTimestamp = (value: string) => new Date(value).toLocaleString();

function FieldValue({ value }: { value: string | null }) {
  return value ? <code>{value}</code> : <Pill tone="warn">Not found</Pill>;
}

function FieldsTable({ expectedRows, extraRows }: { expectedRows: FieldRow[]; extraRows: FieldRow[] }) {
  if (expectedRows.length === 0 && extraRows.length === 0) {
    return <StatusMessage kind="empty" message="This document type has no expected fields." />;
  }

  return (
    <table className="fields">
      <thead>
        <tr>
          <th>Field</th>
          <th>Value</th>
        </tr>
      </thead>
      <tbody>
        {expectedRows.map((row) => (
          <tr key={row.name}>
            <td><code>{row.name}</code></td>
            <td><FieldValue value={row.value} /></td>
          </tr>
        ))}
        {extraRows.map((row) => (
          <tr key={row.name}>
            <td>
              <code>{row.name}</code>
              <Pill tone="muted">Not requested</Pill>
            </td>
            <td><FieldValue value={row.value} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function DocumentDetail({ docId }: { docId: number }) {
  const [doc, setDoc] = useState<DocumentDetailRecord | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloads, setReloads] = useState(0);
  const [extracting, setExtracting] = useState(false);
  const [extractError, setExtractError] = useState<string | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let current = true;
    setLoadError(null);
    getDocument(docId)
      .then((loaded) => current && setDoc(loaded))
      .catch((e) => current && setLoadError(describeDocumentError(e, "Loading the document")));
    return () => {
      current = false;
    };
  }, [docId, reloads]);

  useEffect(() => {
    panelRef.current?.scrollIntoView({ block: "nearest" });
  }, [docId]);

  const retryLoad = useCallback(() => setReloads((n) => n + 1), []);

  async function runExtraction() {
    setExtracting(true);
    setExtractError(null);
    try {
      await extractDocument(docId);
      setDoc(await getDocument(docId));
    } catch (e) {
      setExtractError(describeDocumentError(e, "Extraction"));
    } finally {
      setExtracting(false);
    }
  }

  if (doc === null) {
    return (
      <div className="card detail" ref={panelRef}>
        <h2>Document review</h2>
        {loadError ? (
          <StatusMessage kind="error" message={loadError} onRetry={retryLoad} />
        ) : (
          <StatusMessage kind="loading" message="Loading document…" />
        )}
      </div>
    );
  }

  const canExtract = doc.doc_type !== null;
  const confidence = formatConfidence(doc.confidence);
  const docType = formatDocType(doc.doc_type);
  const { expectedRows, extraRows } = splitFieldRows(doc.expected_fields, doc.extractions);
  const lastRun = doc.extractions[doc.extractions.length - 1];

  return (
    <div className="card detail" ref={panelRef}>
      <h2>Document review</h2>

      <div className="detail-meta">
        <span><code>{doc.filename}</code></span>
        <span title={storedTitle(doc.doc_type, docType)}>Type: {docType}</span>
        <span title={confidenceTitle(confidence)}>
          Confidence: {confidence.label}
          <ReviewFlag needsReview={doc.needs_review} />
        </span>
        <span>Uploaded {formatTimestamp(doc.uploaded_at)}</span>
        {lastRun && <span>Extracted {formatTimestamp(lastRun.extracted_at)}</span>}
      </div>

      <div className="detail-actions">
        <button onClick={runExtraction} disabled={!canExtract || extracting}>
          {extracting ? "Extracting…" : "Run extraction"}
        </button>
        <span className="result">
          {canExtract
            ? "Replaces any fields stored from an earlier run."
            : "Classify this document first. Extraction depends on its type."}
        </span>
        {extractError && <span className="result error" role="alert">{extractError}</span>}
      </div>

      <div className="detail-body">
        <section>
          <h3 className="section-label">Source text</h3>
          <pre className="source">{doc.content}</pre>
        </section>
        <section>
          <h3 className="section-label">Extracted fields</h3>
          {doc.extractions.length === 0 && (
            <p className="note">No fields are stored for this document yet.</p>
          )}
          <FieldsTable expectedRows={expectedRows} extraRows={extraRows} />
        </section>
      </div>
    </div>
  );
}
