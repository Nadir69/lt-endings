import test from "node:test";
import assert from "node:assert/strict";
import { capitalizeFirst, genderText, hintText } from "../public/js/app.js";

const hint = { base: "knyga", number: "sg", caseName: "Kilmininkas" };

test("hintText: base and number", () => {
  assert.equal(hintText(hint, false), "knyga · ед. ч.");
});

test("hintText: with case, plural", () => {
  assert.equal(hintText({ ...hint, number: "pl" }, true), "knyga · Kilmininkas · мн. ч.");
});

test("capitalizeFirst", () => {
  assert.equal(capitalizeFirst("ąžuolas"), "Ąžuolas");
  assert.equal(capitalizeFirst("___ x"), "___ x");
});

test("hintText: numeral hint prints no number", () => {
  const h = { base: "22 + mergaitė", number: null, caseName: "Įnagininkas" };
  assert.equal(hintText(h, false), "22 + mergaitė");
  assert.equal(hintText(h, true), "22 + mergaitė · Įnagininkas");
});

test("genderText: noun lemma with its gender", () => {
  assert.equal(genderText({ lemma: "parduotuvė", gender: "f" }), "parduotuvė — ж. р.");
  assert.equal(genderText({ lemma: "dėdė", gender: "m" }), "dėdė — м. р.");
});
