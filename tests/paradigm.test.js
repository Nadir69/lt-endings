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
  const t = resolve({ key: "k", templateId: "po_k", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_pusryčiai", number: "pl" } } }, D);
  assert.deepEqual(paradigmTables(t, [false], D)[0].columns, ["pl"]);
  const m = resolve({ key: "k", templateId: "miega", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_mama", number: "sg" } } }, D);
  assert.deepEqual(paradigmTables(m, [false], D)[0].rows.map((r) => [r.caseId, r.isTaskCase]), [["V", true]]);
});

test("a country (sg_only): no plural column", () => {
  const country = { id: "n_Vokietija", lemma: "Vokietija", gender: "f", number: "sg_only", countable: false,
    irregular: false, sem: ["country"], stem_prefix: "Vokietij",
    forms: { sg: { V: "Vokietija", K: "Vokietijos", N: "Vokietijai", G: "Vokietiją", "Į": "Vokietija", Vt: "Vokietijoje" } },
    ru_forms: { sg: { "вин": "Германию" } }, ru_gender: "f", ru_animate: false, ru_number: null, ru_na: false };
  const template = { id: "vaziuoju_i", lt: "Važiuoju į {a}.", ru: "Еду {в|на@a} {a:вин}.",
    slots: { a: { case: "G", sem: ["country"], number: "sg", rule: "į (Ką?) + Galininkas — куда?" } } };
  const DC = index({ nouns: [country], adjectives: [], templates: [template] });
  const t = resolve({ key: "k", templateId: "vaziuoju_i", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_Vokietija", number: "sg" } } }, DC);
  const [tb] = paradigmTables(t, [false], DC);
  assert.deepEqual(tb.columns, ["sg"]);
  assert.deepEqual(tb.rows[1].cells, { sg: [{ forms: [{ stem: "Vokietij", ending: "ą" }] }] });
});

test("variants shown; only blanks with a wrong word; correct answer → no tables", () => {
  const t = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["a", "b"],
    fills: { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_duktė", number: "sg" } } }, D);
  const tbs = paradigmTables(t, [true, false], D);
  assert.deepEqual(tbs.map((x) => x.blank), [1]);
  assert.equal(text(tbs[0].rows[1].cells.sg), "dukteria / dukterimi");
  assert.deepEqual(paradigmTables(t, [true, true], D), []);
});

test("numeral: tables for wrong numeral and noun", () => {
  // 22 and 30 in Įnagininkas: sk_atejau's max (9 since the naturalness review) lifted for the test
  const templates = load("templates").map((t) => (t.id === "sk_atejau"
    ? { ...t, slots: { a: { ...t.slots.a, max: 1000 } } } : t));
  const DN = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"), templates });
  const mk = (num) => resolve({ key: "k", templateId: "sk_atejau", kind: "numeral", blanks: ["a"],
    fills: { a: { nounId: "n_mergaitė", num } } }, DN);
  const t22 = mk(22);
  const [num, noun, ...rest] = paradigmTables(t22, [false, false], DN);
  assert.equal(rest.length, 0);
  assert.equal(num.labels.m, "Vyr.");
  assert.equal(num.labels.f, "Mot.");
  assert.deepEqual(num.columns, ["m", "f"]);
  assert.deepEqual(num.rows.map((r) => r.caseId), ["V", "Į"]);
  assert.equal(text(num.rows[1].cells.m), "dviem");
  assert.deepEqual(noun.rows.map((r) => r.caseId), ["V", "Į"]);
  assert.equal(noun.labels.sg, "Vns.");
  assert.equal(text(noun.rows[1].cells.pl), "mergaitėmis");
  assert.deepEqual(paradigmTables(t22, [true, false], DN).map((x) => x.title), ["mergaitė"]);
  assert.deepEqual(paradigmTables(t22, [false, true], DN).map((x) => x.title), ["du"]);
  assert.deepEqual(paradigmTables(t22, [true, true], DN), []);
  const [n30, k30] = paradigmTables(mk(30), [false, false], DN);
  assert.deepEqual(k30.rows.map((r) => [r.caseId, r.isTaskCase]), [["V", false], ["K", true]]);
  assert.deepEqual(n30.columns, ["m"]);
  assert.equal(n30.labels.m, "");
});

test("old tables carry sg/pl labels", () => {
  const t = resolve({ key: "k", templateId: "uz_g", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_knyga", number: "sg" } } }, D);
  assert.deepEqual(paradigmTables(t, [false], D)[0].labels, { sg: "Vns.", pl: "Dgs." });
});

const DP = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                   pronouns: load("pronouns") });
const pron = (templateId, lemma) => resolve({ key: "k", templateId, kind: "pronoun", blanks: ["a"],
  fills: { a: { pronounId: `pron_${lemma}` } } }, DP);

test("pronoun table: all cases, one column, task case marked", () => {
  const t = pron("pr_myli", "aš");
  const [tb] = paradigmTables(t, [false], DP);
  assert.equal(tb.title, "aš");
  assert.deepEqual(tb.columns, ["all"]);
  assert.deepEqual(tb.rows.map((r) => r.caseId), ["V", "K", "N", "G", "Į", "Vt"]);
  assert.deepEqual(tb.rows.filter((r) => r.isTaskCase).map((r) => r.caseId), ["G"]);
  assert.equal(text(tb.rows.find((r) => r.caseId === "Į").cells.all), "manimi / manim");
  assert.deepEqual(tb.rows[0].cells.all[0].forms[0], { stem: "", ending: "aš" });
  const [sv] = paradigmTables(pron("pr_nemato", "savęs"), [false], DP);
  assert.deepEqual(sv.rows.map((r) => r.caseId), ["K", "N", "G", "Į", "Vt"]);
  assert.deepEqual(paradigmTables(t, [true], DP), []);
});

test("demonstrative table: pronoun in the noun's gender", () => {
  const DD = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                     demonstratives: load("demonstratives") });
  const t = resolve({ key: "k", templateId: "dm_matai", kind: "demonstrative", blanks: ["a"],
    fills: { a: { nounId: "n_katė", number: "sg", demId: "dem_šis" } } }, DD);
  const tbs = paradigmTables(t, [false, false], DD);
  assert.equal(tbs.length, 1);
  assert.equal(tbs[0].title, "ši katė");
  assert.deepEqual(tbs[0].rows.map((r) => r.caseId), ["V", "G"]);
  assert.deepEqual(tbs[0].rows[1].cells.sg.map((w) => w.forms.map((f) => [f.stem, f.ending])),
    [[["š", "ią"]], [["ka", "tę"]]]);
});

const DQ = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                   pronouns: load("pronouns"), demonstratives: load("demonstratives") });
test("kas table: six cases, one column", () => {
  const t = resolve({ key: "k", templateId: "q_matai", kind: "question", blanks: ["a"],
    fills: { a: { pronounId: "pron_kas" } } }, DQ);
  const [tb] = paradigmTables(t, [false], DQ);
  assert.equal(tb.title, "kas");
  assert.deepEqual(tb.columns, ["all"]);
  assert.equal(tb.rows.length, 6);
  assert.deepEqual(tb.rows.filter((r) => r.isTaskCase).map((r) => r.caseId), ["G"]);
});
test("kiekvienas table shows kiekviename first", () => {
  const t = resolve({ key: "k", templateId: "q_kiekvienam", kind: "question", blanks: ["a"],
    fills: { a: { nounId: "n_draugas", number: "sg", demId: "dem_kiekvienas" } } }, DQ);
  const [tb] = paradigmTables(t, [false, false], DQ);
  assert.equal(tb.title, "kiekvienas draugas");
  assert.deepEqual(tb.rows.map((r) => r.caseId), ["V", "N"]);
  const dem = DQ.byId.get("dem_kiekvienas");
  assert.equal(asListText(dem.forms.m.sg.Vt), "kiekviename / kiekvienam");
});
const asListText = (c) => [].concat(c).join(" / ");
