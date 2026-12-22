import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { index, makeBatch } from "../public/js/fill.js";
import { mulberry32 } from "../public/js/rng.js";
import { resolve } from "../public/js/tasks.js";
import { answerCurrent, createSession } from "../public/js/session.js";
import { DEFAULT_SETTINGS, SESSION_KEY, clearSession, loadSession, loadSettings, saveSession, saveSettings }
  from "../public/js/storage.js";

const KEY = "lt-endings:settings";
const fakeStore = (init = {}) => ({
  data: { ...init },
  getItem(k) { return k in this.data ? this.data[k] : null; },
  setItem(k, v) { this.data[k] = String(v); },
  removeItem(k) { delete this.data[k]; },
});
const DEF = { kinds: ["noun", "combo"], cases: ["V", "K", "N", "G", "Į", "Vt"], number: "both",
              answerMode: "choice", size: 10, irregular: false, showCase: false, showTranslation: false };

test("defaults match the spec", () => {
  assert.deepEqual(DEFAULT_SETTINGS, DEF);
});
test("settings fall back per field", () => {
  const store = fakeStore({ [KEY]: JSON.stringify({ cases: ["K", "Š"], size: 7, kinds: [] }) });
  const s = loadSettings(store);
  assert.deepEqual(s.cases, ["K"]);
  assert.equal(s.size, 10);
  assert.deepEqual(s.kinds, DEFAULT_SETTINGS.kinds);
});
test("broken json gives defaults", () => {
  assert.deepEqual(loadSettings(fakeStore({ [KEY]: "{" })), DEFAULT_SETTINGS);
  assert.deepEqual(loadSettings(fakeStore()), DEFAULT_SETTINGS);
  assert.deepEqual(loadSettings(fakeStore({ [KEY]: "null" })), DEFAULT_SETTINGS);
});
test("old kinds with adj, bad flags and unknown keys", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["adj"], irregular: "yes", showCase: true,
    number: "dual", answerMode: "ending", size: 20, junk: 1 }) }));
  assert.deepEqual(s, { ...DEF, showCase: true, answerMode: "ending", size: 20 });
});
test("valid values are kept", () => {
  const v = { kinds: ["combo"], cases: ["G", "V"], number: "pl", answerMode: "ending", size: 15,
              irregular: true, showCase: true, showTranslation: true };
  assert.deepEqual(loadSettings(fakeStore({ [KEY]: JSON.stringify(v) })), v);
});
test("save then load round trip", () => {
  const store = fakeStore();
  const v = { ...DEF, size: 15, cases: ["K"] };
  saveSettings(v, store);
  assert.deepEqual(JSON.parse(store.data[KEY]), v);
  assert.deepEqual(loadSettings(store), v);
});
test("throwing storage does not throw", () => {
  const bad = { getItem() { throw new Error("denied"); }, setItem() { throw new Error("full"); } };
  assert.deepEqual(loadSettings(bad), DEFAULT_SETTINGS);
  assert.doesNotThrow(() => saveSettings(DEF, bad));
});
test("loaded defaults are not shared with DEFAULT_SETTINGS", () => {
  const s = loadSettings(fakeStore());
  s.cases.push("X");
  assert.deepEqual(DEFAULT_SETTINGS.cases, DEF.cases);
});
test("reading globalThis.localStorage may throw (SecurityError)", () => {
  const orig = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  Object.defineProperty(globalThis, "localStorage", { get() { throw new Error("SecurityError"); }, configurable: true });
  try {
    assert.deepEqual(loadSettings(), DEFAULT_SETTINGS);
    assert.doesNotThrow(() => saveSettings(DEFAULT_SETTINGS));
  } finally {
    if (orig) Object.defineProperty(globalThis, "localStorage", orig);
    else delete globalThis.localStorage;
  }
});
test("duplicate kinds and cases are removed, order kept", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["combo", "combo", "noun"], cases: ["K", "V", "K"] }) }));
  assert.deepEqual(s.kinds, ["combo", "noun"]);
  assert.deepEqual(s.cases, ["K", "V"]);
});

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
const D = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });
const memStore = fakeStore;
const KNYGA_SPEC = { key: "k1", templateId: "uz_g", kind: "noun", blanks: ["a"],
  fills: { a: { nounId: "n_knyga", number: "sg" } } };
const KNYGA_SPEC2 = { key: "k2", templateId: "uz_g", kind: "noun", blanks: ["a"],
  fills: { a: { nounId: "n_knyga", number: "pl" } } };

test("session round trip and validation", () => {
  const store = memStore();
  const tasks = [resolve(KNYGA_SPEC, D), resolve(KNYGA_SPEC2, D)];
  const s = createSession(tasks);
  answerCurrent(s, { mode: "ending", values: ["ą"] });
  saveSession(s, store);
  const back = loadSession(D, store);
  assert.deepEqual(back.specs, tasks.map((t) => t.spec));
  assert.equal(back.answers[0].correct, true);
  assert.equal(back.answers[1], null);
  assert.equal(back.index, 0);
});

test("unknown word, broken json, wrong version → null and removed", () => {
  for (const raw of [
    JSON.stringify({ version: 1, specs: [{ ...KNYGA_SPEC, fills: { a: { nounId: "n_nera", number: "sg" } } }],
                     index: 0, answers: [null] }),
    "{oops",
    JSON.stringify({ version: 2, specs: [KNYGA_SPEC], index: 0, answers: [null] }),
  ]) {
    const store = memStore({ [SESSION_KEY]: raw });
    assert.equal(loadSession(D, store), null);
    assert.equal(store.getItem(SESSION_KEY), null);
  }
});

test("wrong record kinds, bad answers, empty specs → null and removed", () => {
  const ok = { version: 1, specs: [KNYGA_SPEC], index: 0, answers: [null] };
  const good = { correct: true, partsCorrect: [true], given: "knygą" };
  const bad = [
    { ...ok, specs: [{ ...KNYGA_SPEC, templateId: "n_knyga" }] },
    { ...ok, specs: [{ ...KNYGA_SPEC, fills: { a: { nounId: "uz_g", number: "sg" } } }] },
    { ...ok, specs: [{ ...KNYGA_SPEC, fills: { a: { nounId: "n_knyga", number: "sg", adjId: "n_knyga" } } }] },
    { ...ok, specs: [{ ...KNYGA_SPEC, fills: {} }] },
    { ...ok, specs: [] },
    { ...ok, answers: [] },
    { ...ok, answers: [{ correct: "yes", partsCorrect: [true], given: "x" }] },
    { ...ok, answers: [{ correct: true, partsCorrect: [1], given: "x" }] },
    { ...ok, answers: [{ correct: true, partsCorrect: [true] }] },
    "null",
  ];
  for (const b of bad) {
    const store = memStore({ [SESSION_KEY]: typeof b === "string" ? b : JSON.stringify(b) });
    assert.equal(loadSession(D, store), null, JSON.stringify(b));
    assert.equal(store.getItem(SESSION_KEY), null);
  }
  const store = memStore({ [SESSION_KEY]: JSON.stringify({ ...ok, answers: [good] }) });
  assert.notEqual(loadSession(D, store), null);
  clearSession(store);
  assert.equal(store.getItem(SESSION_KEY), null);
});

test("throwing storage: save and load do not throw", () => {
  const boom = () => { throw new Error("denied"); };
  const store = { getItem: boom, setItem: boom, removeItem: boom };
  const s = createSession([resolve(KNYGA_SPEC, D)]);
  assert.doesNotThrow(() => saveSession(s, store));
  assert.equal(loadSession(D, store), null);
  assert.doesNotThrow(() => clearSession(store));
});

test("kinds with numeral is saved; numeral sessions validate num", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["numeral", "bogus"] }) }));
  assert.deepEqual(s.kinds, ["numeral"]);
  const DN = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                     templates: load("templates") });
  const numSpec = (num) => ({ key: "k", templateId: "sk_daviau", kind: "numeral", blanks: ["a"],
    fills: { a: { nounId: "n_mergaitė", num } } });
  const rec = (spec) => ({ version: 1, specs: [spec], index: 0, answers: [null] });
  // a stage 1b batch (no num) still loads, also with the numeral data present
  assert.notEqual(loadSession(DN, memStore({ [SESSION_KEY]: JSON.stringify(rec(KNYGA_SPEC)) })), null);
  assert.notEqual(loadSession(DN, memStore({ [SESSION_KEY]: JSON.stringify(rec(numSpec(22))) })), null);
  for (const num of [7.5, 0]) {
    const store = memStore({ [SESSION_KEY]: JSON.stringify(rec(numSpec(num))) });
    assert.equal(loadSession(DN, store), null);
    assert.equal(store.getItem(SESSION_KEY), null);
  }
});
test("pronoun kind is kept, unknown kinds still dropped", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["pronoun", "verb"] }) }));
  assert.deepEqual(s.kinds, ["pronoun"]);
});
test("a pronoun batch survives save and load", () => {
  const DP = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                     pronouns: load("pronouns") });
  const spec = { key: "pr_pas|pronoun|a|a=pron_jis", templateId: "pr_pas", kind: "pronoun", blanks: ["a"],
                 fills: { a: { pronounId: "pron_jis" } } };
  const store = fakeStore();
  const session = createSession([resolve(spec, DP)]);
  answerCurrent(session, { mode: "word", values: ["jį"] });
  saveSession(session, store);
  const back = loadSession(DP, store);
  assert.ok(back, "pronoun session dropped on load");
  assert.deepEqual(back.specs, [spec]);
  const broken = { ...spec, fills: { a: { pronounId: "pron_mano" } } };
  store.setItem(SESSION_KEY, JSON.stringify({ version: 1, specs: [broken], index: 0, answers: [null] }));
  assert.equal(loadSession(DP, store), null);
});
test("demonstrative kind is kept in settings", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["demonstrative"] }) }));
  assert.deepEqual(s.kinds, ["demonstrative"]);
});
test("a demonstrative batch: unknown demId is dropped, known one is restored", () => {
  const DD = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                     demonstratives: load("demonstratives") });
  const spec = { key: "dm_dirba|demonstrative|a|a=n_knyga/sg/dem_tas", templateId: "dm_dirba", kind: "demonstrative",
                 blanks: ["a"], fills: { a: { nounId: "n_knyga", number: "sg", demId: "dem_tas" } } };
  const store = fakeStore();
  store.setItem(SESSION_KEY, JSON.stringify({ version: 1, specs: [spec], index: 0, answers: [null] }));
  assert.deepEqual(loadSession(DD, store).specs, [spec]);
  const broken = { ...spec, fills: { a: { ...spec.fills.a, demId: "dem_nėra" } } };
  store.setItem(SESSION_KEY, JSON.stringify({ version: 1, specs: [broken], index: 0, answers: [null] }));
  assert.equal(loadSession(DD, store), null);
});
test("question kind is kept in settings", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["question"] }) }));
  assert.deepEqual(s.kinds, ["question"]);
});
test("a question batch of both shapes is restored, a broken one is dropped", () => {
  const DQ = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                     pronouns: load("pronouns"), demonstratives: load("demonstratives") });
  const mk = (kind, seed) => makeBatch(DQ, { kinds: [kind], cases: ["V", "K", "N", "G", "Į", "Vt"], number: "both",
    answerMode: "choice", size: 10, irregular: false, showCase: false, showTranslation: false }, 10, mulberry32(seed));
  const specs = mk("question", 3);
  assert.ok(specs.some((s) => s.fills[s.blanks[0]].pronounId) && specs.some((s) => s.fills[s.blanks[0]].demId));
  const store = fakeStore();
  store.setItem(SESSION_KEY, JSON.stringify({ version: 1, specs, index: 0, answers: specs.map(() => null) }));
  assert.deepEqual(loadSession(DQ, store).specs, specs);
  const broken = specs.map((s) => ({ ...s, fills: { a: { pronounId: "pron_nėra" } } }));
  store.setItem(SESSION_KEY, JSON.stringify({ version: 1, specs: broken, index: 0, answers: specs.map(() => null) }));
  assert.equal(loadSession(DQ, store), null);
});

test("a saved batch with a template or pair the data no longer has is dropped, never throws", () => {
  const DN = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                     templates: load("templates") });
  const rec = (spec) => JSON.stringify({ version: 1, specs: [spec], index: 0, answers: [null] });
  const gone = { ...KNYGA_SPEC, templateId: "uz_g_removed" };
  // the template exists but knyga is no longer approved in its place / only in the plural / the adjective excludes it
  const templates = load("templates").map((t) => (t.id === "uz_g"
    ? { ...t, slots: { a: { ...t.slots.a, approved: [{ lemma: "dovana", numbers: ["sg", "pl"] },
                                                         { lemma: "knyga", numbers: ["pl"] }] } } } : t));
  const adjectives = load("adjectives").map((a) => (a.id === "a_geras" ? { ...a, exclude: ["knyga"] } : a));
  const DG = index({ nouns: load("nouns"), adjectives, numerals: load("numerals"), templates });
  const withAdj = { ...KNYGA_SPEC2, kind: "combo",
                    fills: { a: { nounId: "n_knyga", number: "pl", adjId: "a_geras" } } };
  for (const [data, spec] of [[DN, gone], [DG, KNYGA_SPEC], [DG, withAdj]]) {
    const store = fakeStore({ [SESSION_KEY]: rec(spec) });
    assert.doesNotThrow(() => loadSession(data, store));
    assert.equal(loadSession(data, fakeStore({ [SESSION_KEY]: rec(spec) })), null, JSON.stringify(spec));
  }
  assert.notEqual(loadSession(DG, fakeStore({ [SESSION_KEY]: rec(KNYGA_SPEC2) })), null);   // knyga pl still approved
});

test("a saved spec whose adjective now allows only the other number is dropped", () => {
  const rec = (spec) => JSON.stringify({ version: 1, specs: [spec], index: 0, answers: [null] });
  const adjectives = load("adjectives").map((a) => (a.id === "a_geras" ? { ...a, numbers: ["sg"] } : a));
  const DS = index({ nouns: load("nouns"), adjectives, templates: load("templates") });
  const spec = (number) => ({ ...KNYGA_SPEC, key: `g-${number}`, kind: "combo",
                              fills: { a: { nounId: "n_knyga", number, adjId: "a_geras" } } });
  assert.notEqual(loadSession(D, fakeStore({ [SESSION_KEY]: rec(spec("pl")) })), null);   // old data: kept
  assert.equal(loadSession(DS, fakeStore({ [SESSION_KEY]: rec(spec("pl")) })), null);
  assert.notEqual(loadSession(DS, fakeStore({ [SESSION_KEY]: rec(spec("sg")) })), null);
  // a plural-only noun keeps its singular-only adjective: «Po (pirmųjų pusryčių) einu namo»
  const pusryciai = { key: "p", templateId: "po_k", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_pusryčiai", number: "pl", adjId: "a_pirmas" } } };
  assert.deepEqual(D.byId.get("a_pirmas").numbers, ["sg"]);
  assert.notEqual(loadSession(D, fakeStore({ [SESSION_KEY]: rec(pusryciai) })), null);
});
