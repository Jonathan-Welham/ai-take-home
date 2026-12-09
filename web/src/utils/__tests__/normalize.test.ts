import assert from "node:assert/strict";
import {
  canonicalKey,
  hasValue,
  isKnownStatus,
  normalizeDocType,
  normalizeProduct,
  normalizeStatus,
  parseConfidence,
} from "../normalize.js";
import { test } from "./runner.js";

test("normalizeStatus maps every status spelling in the seed data", () => {
  assert.equal(normalizeStatus("pending"), "pending");
  assert.equal(normalizeStatus("Pending"), "pending");
  assert.equal(normalizeStatus("PENDING"), "pending");
  assert.equal(normalizeStatus("in_review"), "in_review");
  assert.equal(normalizeStatus("In Review"), "in_review");
  assert.equal(normalizeStatus("complete"), "complete");
  assert.equal(normalizeStatus("Complete"), "complete");
});

test("normalizeStatus treats NULL as no status", () => {
  assert.equal(normalizeStatus(null), null);
});

test("normalizeStatus tolerates case, spaces, hyphens and underscores", () => {
  assert.equal(normalizeStatus("in-review"), "in_review");
  assert.equal(normalizeStatus("  IN   REVIEW "), "in_review");
  assert.equal(normalizeStatus("in__review"), "in_review");
});

test("normalizeStatus returns null for unknown or blank values", () => {
  assert.equal(normalizeStatus("on_hold"), null);
  assert.equal(normalizeStatus(""), null);
  assert.equal(normalizeStatus("   "), null);
});

test("isKnownStatus is true only for values normalizeStatus recognises", () => {
  assert.equal(isKnownStatus("In Review"), true);
  assert.equal(isKnownStatus(null), false);
  assert.equal(isKnownStatus("on_hold"), false);
});

test("normalizeProduct maps the seed products and NULL", () => {
  assert.equal(normalizeProduct("reverse"), "reverse");
  assert.equal(normalizeProduct("forward"), "forward");
  assert.equal(normalizeProduct("FORWARD"), "forward");
  assert.equal(normalizeProduct(null), null);
});

test("normalizeProduct returns null for unknown values", () => {
  assert.equal(normalizeProduct("reverse_plus"), null);
});

test("normalizeDocType returns the canonical snake_case key", () => {
  assert.equal(normalizeDocType("pay_stub"), "pay_stub");
  assert.equal(normalizeDocType("bank_statement"), "bank_statement");
  assert.equal(normalizeDocType("photo_id"), "photo_id");
  assert.equal(normalizeDocType("w2"), "w2");
  assert.equal(normalizeDocType("homeowners_insurance"), "homeowners_insurance");
  assert.equal(normalizeDocType("property_tax_bill"), "property_tax_bill");
  assert.equal(normalizeDocType("counseling_certificate"), "counseling_certificate");
  assert.equal(normalizeDocType("letter_of_explanation"), "letter_of_explanation");
});

test("normalizeDocType maps NULL and blank to null", () => {
  assert.equal(normalizeDocType(null), null);
  assert.equal(normalizeDocType("   "), null);
});

test("normalizeDocType accepts spelling variants of the same type", () => {
  assert.equal(normalizeDocType("W-2"), "w2");
  assert.equal(normalizeDocType("Bank Statement"), "bank_statement");
});

test("parseConfidence reads every confidence text in the seed data", () => {
  assert.equal(parseConfidence("0.94"), 0.94);
  assert.equal(parseConfidence("88%"), 0.88);
  assert.equal(parseConfidence("95%"), 0.95);
  assert.equal(parseConfidence("0.9"), 0.9);
  assert.equal(parseConfidence(null), null);
});

test("parseConfidence accepts leading-dot decimals, spaced percents and padding", () => {
  assert.equal(parseConfidence(".9"), 0.9);
  assert.equal(parseConfidence("88 %"), 0.88);
  assert.equal(parseConfidence("  0.7 "), 0.7);
});

test("parseConfidence accepts numeric fractions", () => {
  assert.equal(parseConfidence(0.94), 0.94);
  assert.equal(parseConfidence(0), 0);
  assert.equal(parseConfidence(1), 1);
});

test("parseConfidence rejects garbage text", () => {
  assert.equal(parseConfidence("garbage"), null);
  assert.equal(parseConfidence("abc"), null);
  assert.equal(parseConfidence(""), null);
  assert.equal(parseConfidence("   "), null);
  assert.equal(parseConfidence("1e-1"), null);
  assert.equal(parseConfidence("-0.5"), null);
});

test("parseConfidence rejects a bare integer above 1 as ambiguous", () => {
  assert.equal(parseConfidence("94"), null);
});

test("parseConfidence rejects values outside 0 to 1 or 0% to 100%", () => {
  assert.equal(parseConfidence("1.5"), null);
  assert.equal(parseConfidence("150%"), null);
  assert.equal(parseConfidence(1.5), null);
});

test("parseConfidence rejects NaN and infinite numbers", () => {
  assert.equal(parseConfidence(NaN), null);
  assert.equal(parseConfidence(Infinity), null);
});

test("canonicalKey lowercases and joins words with underscores", () => {
  assert.equal(canonicalKey(" In Review "), "in_review");
  assert.equal(canonicalKey("in-review"), "in_review");
});

test("hasValue is false for null and blank strings", () => {
  assert.equal(hasValue(null), false);
  assert.equal(hasValue("  "), false);
  assert.equal(hasValue("x"), true);
});
