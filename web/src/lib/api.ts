const BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

export type Loan = {
  id: number;
  reference: string;
  borrower_name: string;
  product: string | null;
  status: string | null;
  opened_at: string;
  document_count: number;
};

export type Doc = {
  id: number;
  loan_file_id: number;
  filename: string;
  doc_type: string | null;
  confidence: string | null;
  uploaded_at: string;
  classified_at: string | null;
  /** Decided by the API: classified and confidence at/below the threshold or unreadable. */
  needs_review: boolean;
};

export type Extraction = {
  field_name: string;
  field_value: string | null;
  extracted_at: string;
};

export type DocumentDetail = Doc & {
  content: string;
  expected_fields: string[];
  extractions: Extraction[];
};

export type Missing = {
  loan_file_id: number;
  reference: string;
  product: string | null;
  missing: string[];
};

const NETWORK_MESSAGE = "Can't reach the server. Check that the API is running.";
const SERVER_MESSAGE = "The server had a problem. Try again in a moment.";
const NOT_FOUND_MESSAGE = "Not found";
const UNEXPECTED_MESSAGE = "Something went wrong. Try again.";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function messageForStatus(status: number): string {
  if (status === 404) return NOT_FOUND_MESSAGE;
  if (status >= 500) return SERVER_MESSAGE;
  return `Request failed (${status}).`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new ApiError(0, NETWORK_MESSAGE);
  }
  if (!res.ok) throw new ApiError(res.status, messageForStatus(res.status));
  return res.json();
}

const get = <T>(path: string) => request<T>(path);

const post = <T>(path: string) => request<T>(path, { method: "POST" });

export function describeError(e: unknown): string {
  return e instanceof ApiError ? e.message : UNEXPECTED_MESSAGE;
}

export const listLoans = () => get<Loan[]>("/loans");
export const getLoan = (id: number) =>
  get<Loan & { documents: Doc[] }>(`/loans/${id}`);
export const getMissing = (id: number) => get<Missing>(`/loans/${id}/missing`);
export const getDocument = (id: number) => get<DocumentDetail>(`/documents/${id}`);
export const extractDocument = (id: number) =>
  post<Record<string, string | null>>(`/documents/${id}/extract`);
export type ClassifyResult = { doc_type: string | null; confidence: number | null };

export const classifyDoc = (id: number) =>
  post<ClassifyResult>(`/documents/${id}/classify`);
export const classifyPending = () =>
  post<{ classified: ClassifyResult[] }>("/documents/classify-pending");
