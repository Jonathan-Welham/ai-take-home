export type LoanStatus = "pending" | "in_review" | "complete";

export type Product = "reverse" | "forward";

export const LOAN_STATUSES: readonly LoanStatus[] = ["pending", "in_review", "complete"];

export const PRODUCTS: readonly Product[] = ["reverse", "forward"];

const DOC_TYPE_ALIASES: ReadonlyMap<string, string> = new Map([["w_2", "w2"]]);

const DECIMAL_PATTERN = /^\d*\.?\d+$/;
const PERCENT_PATTERN = /^(\d*\.?\d+)\s*%$/;
const KEY_SEPARATOR_PATTERN = /[\s_-]+/g;

export function hasValue(raw: string | null): raw is string {
  return raw !== null && raw.trim() !== "";
}

export function canonicalKey(raw: string): string {
  return raw.trim().toLowerCase().replace(KEY_SEPARATOR_PATTERN, "_");
}

function matchCanonical<T extends string>(raw: string | null, options: readonly T[]): T | null {
  if (!hasValue(raw)) return null;
  const key = canonicalKey(raw);
  return options.find((option) => option === key) ?? null;
}

export function normalizeStatus(raw: string | null): LoanStatus | null {
  return matchCanonical(raw, LOAN_STATUSES);
}

export function isKnownStatus(raw: string | null): boolean {
  return normalizeStatus(raw) !== null;
}

export function normalizeProduct(raw: string | null): Product | null {
  return matchCanonical(raw, PRODUCTS);
}

export function normalizeDocType(raw: string | null): string | null {
  if (!hasValue(raw)) return null;
  const key = canonicalKey(raw);
  return DOC_TYPE_ALIASES.get(key) ?? key;
}

const MAX_CONFIDENCE = 1;

function fractionOrNull(value: number): number | null {
  return Number.isFinite(value) && value >= 0 && value <= MAX_CONFIDENCE ? value : null;
}

/**
 * Accepts a fraction ("0.94", ".9", 0.94) or a percentage ("88%", "88 %").
 * Returns null for anything else. A bare integer above 1 ("94") is ambiguous:
 * it could be 94% or an out-of-range fraction, so it is rejected rather than guessed.
 */
export function parseConfidence(raw: string | number | null): number | null {
  if (typeof raw === "number") return fractionOrNull(raw);
  if (!hasValue(raw)) return null;
  const text = raw.trim();
  const percent = PERCENT_PATTERN.exec(text);
  if (percent) return fractionOrNull(Number(percent[1]) / 100);
  if (DECIMAL_PATTERN.test(text)) return fractionOrNull(Number(text));
  return null;
}
