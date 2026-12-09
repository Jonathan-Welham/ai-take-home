export type Tone = "neutral" | "muted" | "warn" | "danger" | "ok";

export type Labeled = { label: string; tone: Tone };

export type Confidence = { label: string; value: number | null; isLow: boolean };

export const LOW_CONFIDENCE_THRESHOLD = 0.75;

const UNKNOWN_LABEL = "Unknown";
const NOT_SET_LABEL = "Not set";
const UNCLASSIFIED_LABEL = "Unclassified";
const NO_VALUE_LABEL = "—";

const STATUS_LABELS = new Map([
  ["pending", "Pending"],
  ["in_review", "In review"],
  ["complete", "Complete"],
]);

const PRODUCT_LABELS = new Map([
  ["reverse", "Reverse"],
  ["forward", "Forward"],
]);

const DOC_TYPE_LABELS = new Map([
  ["w2", "W-2"],
  ["photo_id", "Photo ID"],
]);

const DECIMAL_PATTERN = /^\d*\.?\d+$/;
const PERCENT_PATTERN = /^(\d*\.?\d+)\s*%$/;

function hasValue(raw: string | null): raw is string {
  return raw !== null && raw.trim() !== "";
}

function canonicalKey(raw: string): string {
  return raw.trim().toLowerCase().replace(/[\s-]+/g, "_");
}

function humanize(raw: string): string {
  const text = raw.trim().replace(/[\s_-]+/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatStatus(raw: string | null): Labeled {
  if (!hasValue(raw)) return { label: UNKNOWN_LABEL, tone: "muted" };
  const key = canonicalKey(raw);
  return { label: STATUS_LABELS.get(key) ?? humanize(raw), tone: "neutral" };
}

export function formatProduct(raw: string | null): Labeled {
  if (!hasValue(raw)) return { label: NOT_SET_LABEL, tone: "muted" };
  const key = canonicalKey(raw);
  return { label: PRODUCT_LABELS.get(key) ?? humanize(raw), tone: "neutral" };
}

export function formatDocType(raw: string | null): string {
  if (!hasValue(raw)) return UNCLASSIFIED_LABEL;
  const key = canonicalKey(raw);
  return DOC_TYPE_LABELS.get(key) ?? humanize(raw);
}

function parseConfidence(raw: string | null): number | null {
  if (!hasValue(raw)) return null;
  const text = raw.trim();
  let value = NaN;
  const percent = PERCENT_PATTERN.exec(text);
  if (percent) {
    value = Number(percent[1]) / 100;
  } else if (DECIMAL_PATTERN.test(text)) {
    value = Number(text);
  }
  return value >= 0 && value <= 1 ? value : null;
}

export function formatConfidence(raw: string | null): Confidence {
  const value = parseConfidence(raw);
  if (value === null) return { label: NO_VALUE_LABEL, value: null, isLow: false };
  return {
    label: `${Math.round(value * 100)}%`,
    value,
    isLow: value < LOW_CONFIDENCE_THRESHOLD,
  };
}
