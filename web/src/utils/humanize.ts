const SEPARATOR_PATTERN = /[\s_-]+/g;

export function humanize(raw: string): string {
  const text = raw.trim().replace(SEPARATOR_PATTERN, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}
