import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { mulberry32 } from "../public/js/rng.js";
import { CASES, index } from "../public/js/fill.js";
import { resolve, formOptions, checkAnswer, placeholderWords } from "../public/js/tasks.js";
import { normalize, isAccepted } from "../public/js/answer.js";

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
const D = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });
const N = (lemma) => D.nouns.find((n) => n.lemma === lemma);
const KNYGA_STALAS = { key: "k", templateId: "padejau_ant", kind: "noun", blanks: ["a", "b"],
  fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } };

test("combo gender comes from noun", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.equal(t.hints[0].base, "geras dėdė");
  assert.equal(t.primaryFull, "geras dėdė");
  assert.deepEqual(t.tokens, [{ blank: 0 }, " miega."]);
  assert.deepEqual(t.parts.map((p) => [p.wordId, p.prefix, p.primary]), [["a_geras", "ger", "geras"], ["n_dėdė", "dėd", "dėdė"]]);
  assert.equal(t.ru, "(Хороший дядя) спит.");
});
test("combo with pluralia tantum: hint is V pl of the adjective", () => {
  const t = resolve({ key: "k", templateId: "pro", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_durys", number: "pl", adjId: "a_medinis" } } }, D);
  assert.equal(t.hints[0].base, "medinės durys");
  assert.deepEqual(t.hints[0], { base: "medinės durys", number: "pl", caseName: "Galininkas" });
  assert.equal(t.primaryFull, "medines duris");
});
test("two blanks: tokens, hints, primaryFull", () => {
  const t = resolve(KNYGA_STALAS, D);
  assert.deepEqual(t.tokens, ["Padėjau ", { blank: 0 }, " ant ", { blank: 1 }, "."]);
  assert.equal(t.primaryFull, "knygą … stalo");
  assert.equal(t.ru, "Я положил (книгу) на (стол).");
  assert.deepEqual(t.rules, ["padėti ką? → Galininkas", "ant + Kilmininkas — на чём?"]);
  assert.deepEqual(t.hints, [{ base: "knyga", number: "sg", caseName: "Galininkas" },
                             { base: "stalas", number: "sg", caseName: "Kilmininkas" }]);
});
test("filled slot shows primary form, sentence start capitalized, ru for all slots", () => {
  const t = resolve({ key: "k", templateId: "miega_po", kind: "noun", blanks: ["b"],
    fills: { a: { nounId: "n_mama", number: "sg" }, b: { nounId: "n_medis", number: "sg" } } }, D);
  assert.deepEqual(t.tokens, ["Mama miega po ", { blank: 0 }, "."]);
  assert.equal(t.ru, "(Мама) спит под (деревом).");
  assert.equal(t.primaryFull, "medžiu");
  assert.equal(t.parts.length, 1);
});
test("ru takes the first meaning only", () => {
  const t = resolve({ key: "k", templateId: "po_g", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_parkas", number: "sg" } } }, D);
  assert.equal(t.ru, "Мы гуляли по (парку).");
  const k = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["b"],
    fills: { a: { nounId: "n_kelias", number: "sg" }, b: { nounId: "n_mama", number: "sg" } } }, D);
  assert.equal(k.ru, "Иду в (дорогу) с (мамой).");
});
test("ru: agreement and number", () => {
  const ru = (templateId, fills, kind = "noun") =>
    resolve({ key: "k", templateId, kind, blanks: Object.keys(fills), fills }, D).ru;
  assert.equal(ru("po_g", { a: { nounId: "n_miškas", number: "sg" } }), "Мы гуляли по (лесу).");
  assert.equal(ru("miega", { a: { nounId: "n_katė", number: "pl" } }), "(Кошки) спят.");
  assert.equal(ru("i", { a: { nounId: "n_koncertas", number: "sg" } }), "Иду на (концерт).");
  assert.equal(ru("pro", { a: { nounId: "n_durys", number: "pl" } }), "Смотрю через (дверь).");
  const spec = { key: "k", templateId: "padejau_ant", kind: "combo", blanks: ["a"],
    fills: { a: { nounId: "n_knyga", number: "sg", adjId: "a_gražus" }, b: { nounId: "n_lova", number: "sg" } } };
  assert.equal(resolve(spec, D).ru, "Я положил (красивую книгу) на (кровать).");
});
test("ru: animate accusative, place case, word-dependent preposition", () => {
  const ru = (templateId, fills) => resolve({ key: "k", templateId, kind: "combo", blanks: ["a"], fills }, D).ru;
  assert.equal(ru("padekojau", { a: { nounId: "n_draugas", number: "pl", adjId: "a_geras" } }),
               "Я поблагодарил (хороших друзей).");
  assert.equal(ru("zaidzia", { a: { nounId: "n_miškas", number: "sg", adjId: "a_didelis" } }),
               "Дети играют в (большом лесу).");
  assert.equal(ru("esu", { a: { nounId: "n_virtuvė", number: "sg", adjId: "a_didelis" } }), "Я на (большой кухне).");
  assert.equal(ru("is", { a: { nounId: "n_virtuvė", number: "sg" } }), "Я вернулся с (кухни).");
  assert.equal(ru("skauda", { a: { nounId: "n_dantis", number: "pl" } }), "У меня болят (зубы).");
});
test("variants go into the part's accepted", () => {
  const t = resolve({ key: "k", templateId: "pas", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_duktė", number: "sg" } } }, D);
  assert.equal(t.primaryFull, "dukterį");
  const i = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["b"],
    fills: { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_duktė", number: "sg" } } }, D);
  assert.deepEqual(i.parts[0].accepted, ["dukteria", "dukterimi"]);
});

test("placeholderWords: V form in the task's number, per part", () => {
  const pl = { ...KNYGA_STALAS, fills: { ...KNYGA_STALAS.fills, b: { nounId: "n_stalas", number: "pl" } } };
  assert.deepEqual(placeholderWords(resolve(KNYGA_STALAS, D)), ["knyga", "stalas"]);
  assert.deepEqual(placeholderWords(resolve(pl, D)), ["knyga", "stalai"]);
  const combo = resolve({ key: "k", templateId: "pro", kind: "combo", blanks: ["a"],
                          fills: { a: { nounId: "n_durys", number: "pl", adjId: "a_medinis" } } }, D);
  assert.deepEqual(placeholderWords(combo), ["medinės", "durys"]);
});

test("placeholderWords: a dash when the V form would be the answer", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.deepEqual(placeholderWords(t), ["—", "—"]);
});

test("formOptions: per part, sorted, correct form included once", () => {
  const t = resolve(KNYGA_STALAS, D);
  const opts = formOptions(t, D, mulberry32(1));
  assert.equal(opts.length, 2);
  for (const [i, list] of opts.entries()) {
    assert.deepEqual(list, [...list].sort((a, b) => a.localeCompare(b, "lt")));
    assert.equal(new Set(list.map(normalize)).size, list.length);
    assert.ok(list.every((w) => w !== ""));
    assert.equal(list.filter((w) => isAccepted(w, t.parts[i].accepted)).length, 1);
  }
  assert.equal(opts[0].filter((w) => w === "knygą").length, 1);
  assert.ok(opts[0].every((w) => w.startsWith("knyg")));
  assert.ok(opts[1].includes("stalo"));
});

test("formOptions: combo has two lists (adjective, noun)", () => {
  const t = resolve({ key: "k", templateId: "pas", kind: "combo", blanks: ["a"],
    fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  const opts = formOptions(t, D, mulberry32(2));
  assert.equal(opts.length, 2);
  assert.ok(opts[0].includes("gerą") && opts[1].includes("dėdę"));
});

test("every noun × number × case and every seed: 3–5 options, exactly one accepted", () => {
  const failures = [];
  const check = (spec, data, label) => {
    const t = resolve(spec, data);
    for (let seed = 1; seed <= 5; seed++) {
      formOptions(t, data, mulberry32(seed)).forEach((list, i) => {
        const right = list.filter((w) => isAccepted(w, t.parts[i].accepted)).length;
        if (list.some((w) => w === "")) failures.push(`${label} part ${i}: empty option`);
        if (list.length < 3 || list.length > 5 || right !== 1) failures.push(`${label} part ${i} seed ${seed}: ${list.join("|")}`);
      });
    }
  };
  for (const noun of D.nouns) for (const number of Object.keys(noun.forms)) for (const caseId of CASES) {
    const template = { id: "probe", lt: "{a}.", ru: "{a}.",
                       slots: { a: { case: caseId, sem: noun.sem, number: "any", rule: "-" } } };
    const data = { ...D, byId: new Map(D.byId).set("probe", template) };
    check({ key: "k", templateId: "probe", kind: "noun", blanks: ["a"], fills: { a: { nounId: noun.id, number } } },
          data, `${noun.id} ${number} ${caseId}`);
    for (const adj of D.adjectives) {
      check({ key: "k", templateId: "probe", kind: "combo", blanks: ["a"],
              fills: { a: { nounId: noun.id, number, adjId: adj.id } } }, data, `${adj.id} ${noun.id} ${number} ${caseId}`);
    }
  }
  assert.deepEqual(failures, []);
});

test("checkAnswer per part", () => {
  const t = resolve(KNYGA_STALAS, D);
  assert.equal(N("knyga").stem_prefix, "knyg");
  assert.equal(N("stalas").stem_prefix, "stal");
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["ą", "o"] }), { correct: true, partsCorrect: [true, true] });
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: [" Ą ", "ą"] }), { correct: false, partsCorrect: [true, false] });
});
test("checkAnswer: word mode", () => {
  const t = resolve(KNYGA_STALAS, D);
  assert.deepEqual(checkAnswer(t, { mode: "word", values: ["knygą", "stalo"] }), { correct: true, partsCorrect: [true, true] });
  assert.equal(checkAnswer(t, { mode: "word", values: ["knyga", "stalo"] }).partsCorrect[0], false);
  const d = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["b"],
    fills: { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_duktė", number: "sg" } } }, D);
  assert.equal(checkAnswer(d, { mode: "word", values: ["dukterimi"] }).correct, true);
});
test("checkAnswer: combo parts", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["as", "ė"] }), { correct: true, partsCorrect: [true, true] });
});

test("three words: parts, hints and ru agree per slot", () => {
  const t = resolve({ key: "k", templateId: "padejau_ant", kind: "combo", blanks: ["a", "b"],
    fills: { a: { nounId: "n_knyga", number: "sg", adjId: "a_gražus" }, b: { nounId: "n_stalas", number: "sg" } } }, D);
  assert.equal(t.parts.length, 3);
  assert.deepEqual(t.hints.map((h) => h.base), ["graži knyga", "stalas"]);
  assert.equal(t.primaryFull, "gražią knygą … stalo");
  assert.equal(t.ru, "Я положил (красивую книгу) на (стол).");
});
