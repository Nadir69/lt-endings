import test from "node:test";
import assert from "node:assert/strict";
import { normalize, asList, isAccepted, splitEnding, insertAt } from "../public/js/answer.js";

test("strict diacritics", () => {
  assert.equal(isAccepted("gera", ["gerą"]), false);
  assert.equal(isAccepted("gerą", ["gerą"]), true);
});
test("android input quirks", () => {
  assert.equal(isAccepted("Nakčiai ", ["nakčiai"]), true);
  assert.equal(isAccepted("  NAKČIAI", ["nakčiai"]), true);
  assert.equal(isAccepted("dėdė", ["dėdė"]), true); // e + U+0307 = ė
  assert.equal(normalize("dėdė"), "dėdė");
});
test("variants", () => {
  assert.equal(isAccepted("nakčių", asList(["naktų", "nakčių"])), true);
  assert.deepEqual(asList("naktų"), ["naktų"]);
});
test("splitEnding", () => {
  assert.deepEqual(splitEnding("nakčiai", "nak"), { stem: "nak", ending: "čiai" });
});
test("splitEnding with non-matching prefix", () => {
  assert.deepEqual(splitEnding("eiti", "nak"), { stem: "", ending: "eiti" });
});
test("insertAt replaces selection and moves caret", () => {
  assert.deepEqual(insertAt("nak", 3, 3, "č"), { value: "nakč", caret: 4 });
  assert.deepEqual(insertAt("naXis", 2, 3, "č"), { value: "načis", caret: 3 });
});
test("insertAt clamps out-of-range positions", () => {
  assert.deepEqual(insertAt("nak", 10, 12, "č"), { value: "nakč", caret: 4 });
  assert.deepEqual(insertAt("nak", -5, 1, "č"), { value: "čak", caret: 1 });
});
