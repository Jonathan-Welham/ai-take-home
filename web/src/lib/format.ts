import {
  hasValue,
  normalizeDocType,
  normalizeProduct,
  normalizeStatus,
  parseConfidence,
  type LoanStatus,
  type Product,
} from "../utils/normalize";
import { formatPercent, humanize } from "../utils/humanize";

export type Tone = "neutral" | "muted" | "warn" | "danger" | "ok";

export type Labeled = { label: string; tone: Tone; raw: string | null };

export type Confidence = { label: string; value: number | null; isLow: boolean; raw: string | null };

export const LOW_CONFIDENCE_THRESHOLD = 0.75;

const UNKNOWN_LABEL = "Unknown";
const NOT_SET_LABEL = "Not set";
const UNCLASSIFIED_LABEL = "Unclassified";
const NO_VALUE_LABEL = "—";

const STATUS_LABELS: Record<LoanStatus, string> = {
  pending: "Pending",
  in_review: "In review",
  complete: "Complete",
};

const PRODUCT_LABELS: Record<Product, string> = {
  reverse: "Reverse",
  forward: "Forward",
};

const DOC_TYPE_LABELS = new Map([
  ["w2", "W-2"],
  ["photo_id", "Photo ID"],
]);

export function formatStatus(raw: string | null): Labeled {
  const status = normalizeStatus(raw);
  if (status !== null) return { label: STATUS_LABELS[status], tone: "neutral", raw };
  if (!hasValue(raw)) return { label: UNKNOWN_LABEL, tone: "muted", raw };
  return { label: humanize(raw), tone: "neutral", raw };
}

export function formatProduct(raw: string | null): Labeled {
  const product = normalizeProduct(raw);
  if (product !== null) return { label: PRODUCT_LABELS[product], tone: "neutral", raw };
  if (!hasValue(raw)) return { label: NOT_SET_LABEL, tone: "muted", raw };
  return { label: humanize(raw), tone: "neutral", raw };
}

export function formatDocType(raw: string | null): string {
  const docType = normalizeDocType(raw);
  if (docType === null) return UNCLASSIFIED_LABEL;
  return DOC_TYPE_LABELS.get(docType) ?? humanize(docType);
}

export function formatConfidence(raw: string | null): Confidence {
  const value = parseConfidence(raw);
  if (value === null) return { label: NO_VALUE_LABEL, value: null, isLow: false, raw };
  return {
    label: formatPercent(value),
    value,
    isLow: value < LOW_CONFIDENCE_THRESHOLD,
    raw,
  };
}

export function storedTitle(raw: string | null, label: string): string | undefined {
  if (raw === label) return undefined;
  return `Stored as: ${raw ?? "NULL"}`;
}

export function confidenceTitle(confidence: Confidence): string | undefined {
  if (confidence.value !== null) return storedTitle(confidence.raw, confidence.label);
  if (!hasValue(confidence.raw)) return undefined;
  return `Unreadable value: '${confidence.raw}'`;
}
