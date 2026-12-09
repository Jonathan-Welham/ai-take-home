import type { ReactNode } from "react";
import type { Tone } from "../lib/format";

export default function Pill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}
