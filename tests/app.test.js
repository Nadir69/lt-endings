import test from "node:test";
import assert from "node:assert/strict";
import { capitalizeFirst, feedbackLines, genderText, hintText } from "../public/js/app.js";
import fs from "node:fs";
import { index } from "../public/js/fill.js";
import { resolve } from "../public/js/tasks.js";

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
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

const two = { parts: [{ slot: "a" }, { slot: "b" }], rules: ["padėti ką? → Galininkas", "ant (Ko?) + Kilmininkas — на чём?"],
              nounGenders: [{ lemma: "knyga", gender: "f" }, { lemma: "stalas", gender: "m" }], numeralRule: null };

test("feedbackLines: right answer lists every place", () => {
  assert.deepEqual(feedbackLines(two, [true, true]),
    ["¹ padėti ką? → Galininkas", "¹ knyga — ж. р.", "² ant (Ko?) + Kilmininkas — на чём?", "² stalas — м. р."]);
});

test("feedbackLines: wrong answer lists only places with a mistake", () => {
  assert.deepEqual(feedbackLines(two, [true, false]), ["² ant (Ko?) + Kilmininkas — на чём?", "² stalas — м. р."]);
});

test("feedbackLines: numeral rule once, no marks for one place", () => {
  const t = { parts: [{ slot: "a", numeral: true }, { slot: "a" }], rules: ["yra (Kas?) + Vardininkas — что есть?"],
              nounGenders: [{ lemma: "mokykla", gender: "f" }],
              numeralRule: "71: последнее слово — 1 → ед. ч., тот же падеж" };
  assert.deepEqual(feedbackLines(t, [true, true]),
    ["yra (Kas?) + Vardininkas — что есть?", "mokykla — ж. р.", "71: последнее слово — 1 → ед. ч., тот же падеж"]);
});

test("feedbackLines: pronoun place has a rule line and no gender line", () => {
  const task = { parts: [{ slot: "a" }], rules: ["pas (Ką?) + Galininkas — к кому?"], nounGenders: [null], numeralRule: null };
  assert.deepEqual(feedbackLines(task, [true]), ["pas (Ką?) + Galininkas — к кому?"]);
  assert.deepEqual(feedbackLines(task, [false]), ["pas (Ką?) + Galininkas — к кому?"]);
});

test("feedbackLines: demonstrative place has a rule line and a gender line", () => {
  const DD = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                     demonstratives: load("demonstratives") });
  const t = resolve({ key: "k", templateId: "dm_matai", kind: "demonstrative", blanks: ["a"],
    fills: { a: { nounId: "n_katė", number: "sg", demId: "dem_tas" } } }, DD);
  assert.deepEqual(feedbackLines(t, [true, true]), ["matyti ką? → Galininkas", "katė — ж. р."]);
});
