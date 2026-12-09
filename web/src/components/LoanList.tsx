import type { Loan } from "../lib/api";
import { formatProduct, formatStatus, storedTitle } from "../lib/format";
import Pill from "./Pill";
import StatusMessage from "./StatusMessage";

export default function LoanList({
  loans,
  error,
  onRetry,
  selected,
  onSelect,
}: {
  loans: Loan[] | null;
  error: string | null;
  onRetry: () => void;
  selected: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <div className="card">
      <h2>Loan files</h2>
      {error && <StatusMessage kind="error" message={error} onRetry={onRetry} />}
      {loans === null ? (
        error ? null : <StatusMessage kind="loading" message="Loading loan files…" />
      ) : loans.length === 0 ? (
        <StatusMessage kind="empty" message="No loan files yet." />
      ) : (
        <table>
          <thead>
            <tr>
              <th>Reference</th>
              <th>Borrower</th>
              <th>Product</th>
              <th>Status</th>
              <th className="num">Docs</th>
            </tr>
          </thead>
          <tbody>
            {loans.map((l) => {
              const product = formatProduct(l.product);
              const status = formatStatus(l.status);
              return (
                <tr
                  key={l.id}
                  className={selected === l.id ? "sel" : ""}
                  onClick={() => onSelect(l.id)}
                >
                  <td><code>{l.reference}</code></td>
                  <td>{l.borrower_name}</td>
                  <td>
                    <Pill tone={product.tone} title={storedTitle(product.raw, product.label)}>
                      {product.label}
                    </Pill>
                  </td>
                  <td>
                    <Pill tone={status.tone} title={storedTitle(status.raw, status.label)}>
                      {status.label}
                    </Pill>
                  </td>
                  <td className="num">{l.document_count}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
