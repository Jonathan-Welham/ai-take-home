import type { ReactNode } from "react";
import type { Tone } from "../lib/format";

export default function Pill({
  tone,
  title,
  children,
}: {
  tone: Tone;
  title?: string;
  children: ReactNode;
}) {
  return <span className={`pill ${tone}`} title={title}>{children}</span>;
}
