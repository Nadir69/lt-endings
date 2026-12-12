import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { index } from "../public/js/fill.js";
import { resolve } from "../public/js/tasks.js";
import { paradigmTables } from "../public/js/paradigm.js";

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
const D = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });

const text = (cell) => cell.map((w) => w.forms.map((f) => f.stem + f.ending).join(" / ")).join(" ");

test("one noun, G: rows V and G, both numbers, endings split", () => {
  const t = resolve({ key: "k", templateId: "uz_g", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_knyga", number: "sg" } } }, D);
  const [tb] = paradigmTables(t, [false], D);
  assert.equal(tb.blank, 0);
  assert.equal(tb.title, "knyga");
  assert.deepEqual(tb.columns, ["sg", "pl"]);
  assert.deepEqual(tb.rows.map((r) => [r.caseId, r.caseName, r.isTaskCase]),
    [["V", "Vardininkas", false], ["G", "Galininkas", true]]);
  assert.deepEqual(tb.rows[1].cells.sg, [{ forms: [{ stem: "knyg", ending: "ą" }] }]);
  assert.equal(text(tb.rows[1].cells.pl), "knygas");
  assert.equal(text(tb.rows[0].cells.pl), "knygos");
});

test("combo: adjective in the noun's gender, one table", () => {
  const t = resolve({ key: "k", templateId: "pas", kind: "combo", blanks: ["a"],
    fills: { a: { nounId: "n_dėdė", number: "pl", adjId: "a_geras" } } }, D);
  const tbs = paradigmTables(t, [true, false], D);
  assert.equal(tbs.length, 1);
  assert.equal(tbs[0].title, "geras dėdė");
  assert.equal(text(tbs[0].rows[1].cells.sg), "gerą dėdę");
  assert.equal(text(tbs[0].rows[1].cells.pl), "gerus dėdes");
});

test("pluralia tantum: one column; V task case: one row", () => {
  const t = resolve({ key: "k", templateId: "pro", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_durys", number: "pl" } } }, D);
  assert.deepEqual(paradigmTables(t, [false], D)[0].columns, ["pl"]);
  const m = resolve({ key: "k", templateId: "miega", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_mama", number: "sg" } } }, D);
  assert.deepEqual(paradigmTables(m, [false], D)[0].rows.map((r) => [r.caseId, r.isTaskCase]), [["V", true]]);
});

test("variants shown; only blanks with a wrong word; correct answer → no tables", () => {
  const t = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["a", "b"],
    fills: { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_duktė", number: "sg" } } }, D);
  const tbs = paradigmTables(t, [true, false], D);
  assert.deepEqual(tbs.map((x) => x.blank), [1]);
  assert.equal(text(tbs[0].rows[1].cells.sg), "dukteria / dukterimi");
  assert.deepEqual(paradigmTables(t, [true, true], D), []);
});
