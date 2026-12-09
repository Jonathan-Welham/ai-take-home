import assert from "node:assert/strict";
import { formatPercent, humanize } from "../humanize.js";
import { test } from "./runner.js";

test("humanize turns snake_case into sentence case", () => {
  assert.equal(humanize("pay_stub"), "Pay stub");
  assert.equal(humanize("in_review"), "In review");
  assert.equal(humanize("homeowners_insurance"), "Homeowners insurance");
});

test("humanize turns kebab-case and title case into sentence case", () => {
  assert.equal(humanize("homeowners-insurance"), "Homeowners insurance");
  assert.equal(humanize("Bank Statement"), "Bank statement");
  assert.equal(humanize("PHOTO_ID"), "Photo id");
});

test("humanize trims surrounding whitespace", () => {
  assert.equal(humanize("  on_hold  "), "On hold");
});

test("humanize returns an empty string for an empty input", () => {
  assert.equal(humanize(""), "");
});

test("formatPercent rounds a fraction to a whole percentage", () => {
  assert.equal(formatPercent(0.94), "94%");
  assert.equal(formatPercent(0.9), "90%");
  assert.equal(formatPercent(0.71), "71%");
});

test("formatPercent renders the boundaries 0 and 1", () => {
  assert.equal(formatPercent(0), "0%");
  assert.equal(formatPercent(1), "100%");
});
