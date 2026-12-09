import Pill from "./Pill";

// The API decides needs_review (one threshold, one boundary rule); the UI only
// shows it. Text, not colour alone, carries the meaning.
export default function ReviewFlag({ needsReview }: { needsReview: boolean }) {
  if (!needsReview) return null;
  return (
    <Pill tone="warn" title="Confidence is at or below the review threshold, or could not be read">
      Needs review
    </Pill>
  );
}
