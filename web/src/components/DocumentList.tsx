import type { KeyboardEvent } from "react";
import type { Doc, Missing } from "../lib/api";
import { confidenceTitle, formatConfidence, formatDocType, storedTitle } from "../lib/format";
import Pill from "./Pill";
import ReviewFlag from "./ReviewFlag";
import StatusMessage from "./StatusMessage";

export type Detail =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; documents: Doc[]; missing: Missing };

type Selection = { selectedDocId: number | null; onSelectDoc: (id: number) => void };

export default function DocumentList({
  detail,
  onRetry,
  selectedDocId,
  onSelectDoc,
}: {
  detail: Detail | null;
  onRetry: () => void;
} & Selection) {
  return (
    <div className="card">
      <h2>Documents</h2>
      {detail === null && (
        <StatusMessage kind="empty" message="Select a loan file to see its documents." />
      )}
      {detail?.status === "loading" && (
        <StatusMessage kind="loading" message="Loading documents…" />
      )}
      {detail?.status === "error" && (
        <StatusMessage kind="error" message={detail.message} onRetry={onRetry} />
      )}
      {detail?.status === "ready" && (
        <DocumentsReady
          documents={detail.documents}
          missing={detail.missing}
          selectedDocId={selectedDocId}
          onSelectDoc={onSelectDoc}
        />
      )}
    </div>
  );
}

function activateOnEnterOrSpace(event: KeyboardEvent, activate: () => void) {
  if (event.key !== "Enter" && event.key !== " ") return;
  event.preventDefault();
  activate();
}

function DocumentsReady({
  documents,
  missing,
  selectedDocId,
  onSelectDoc,
}: { documents: Doc[]; missing: Missing } & Selection) {
  return (
    <>
      {missing.missing.length > 0 && (
        <div className="bar">
          <span style={{ color: "var(--muted)", fontSize: 12 }}>Missing:</span>
          {missing.missing.map((m) => {
            const label = formatDocType(m);
            return (
              <Pill key={m} tone="warn" title={storedTitle(m, label)}>{label}</Pill>
            );
          })}
        </div>
      )}
      {documents.length === 0 ? (
        <StatusMessage kind="empty" message="No documents on this file yet." />
      ) : (
        <table>
          <thead>
            <tr>
              <th>File</th>
              <th>Type</th>
              <th className="num">Conf.</th>
            </tr>
          </thead>
          <tbody>
            {documents.map((d) => {
              const docType = formatDocType(d.doc_type);
              const confidence = formatConfidence(d.confidence);
              return (
                <tr
                  key={d.id}
                  className={selectedDocId === d.id ? "sel" : undefined}
                  tabIndex={0}
                  aria-current={selectedDocId === d.id ? "true" : undefined}
                  onClick={() => onSelectDoc(d.id)}
                  onKeyDown={(event) => activateOnEnterOrSpace(event, () => onSelectDoc(d.id))}
                >
                  <td><code>{d.filename}</code></td>
                  <td
                    className={d.doc_type === null ? "muted" : undefined}
                    title={storedTitle(d.doc_type, docType)}
                  >
                    {docType}
                  </td>
                  <td
                    className={`num${confidence.value === null ? " muted" : ""}`}
                    title={confidenceTitle(confidence)}
                  >
                    {confidence.label}
                    <ReviewFlag needsReview={d.needs_review} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </>
  );
}
