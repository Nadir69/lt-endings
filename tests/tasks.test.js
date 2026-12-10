import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { mulberry32 } from "../public/js/rng.js";
import { CASES, index } from "../public/js/fill.js";
import { resolve, makeChoices, checkAnswer } from "../public/js/tasks.js";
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
test("variants go into accepted and acceptedFull", () => {
  const t = resolve({ key: "k", templateId: "pas", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_duktė", number: "sg" } } }, D);
  assert.equal(t.primaryFull, "dukterį");
  const i = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["b"],
    fills: { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_duktė", number: "sg" } } }, D);
  assert.deepEqual(i.parts[0].accepted, ["dukteria", "dukterimi"]);
  assert.deepEqual(i.acceptedFull, ["dukteria", "dukterimi"]);
});
test("choices: one correct, unique, syncretism safe", () => {
  const specs = [
    { templateId: "tarp", kind: "noun", blanks: ["a"], fills: { a: { nounId: "n_medis", number: "pl" } } },
    { templateId: "miega", kind: "combo", blanks: ["a"], fills: { a: { nounId: "n_mama", number: "sg", adjId: "a_geras" } } },
    { templateId: "padejau_ant", kind: "noun", blanks: ["a", "b"],
      fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } },
  ];
  for (const sp of specs) for (let seed = 1; seed <= 40; seed++) {
    const t = resolve({ key: "k", ...sp }, D), ch = makeChoices(t, D, mulberry32(seed));
    assert.equal(ch.filter((c) => isAccepted(c, t.acceptedFull)).length, 1);
    assert.equal(new Set(ch.map(normalize)).size, ch.length);
    assert.ok(ch.length >= 3 && ch.length <= 4);
  }
});
test("two-blank choices include a one-wrong-word option", () => {
  const t = resolve(KNYGA_STALAS, D);
  const ch = makeChoices(t, D, mulberry32(7));
  assert.ok(ch.some((c) => c.startsWith("knygą … ") && c !== "knygą … stalo"
                      || c.endsWith(" … stalo") && c !== "knygą … stalo"));
});
test("two-part choices: one-wrong and both-wrong options, any seed", () => {
  const combo = { key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                  fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } };
  for (const spec of [KNYGA_STALAS, combo]) for (let seed = 1; seed <= 20; seed++) {
    const t = resolve(spec, D);
    const wrongCounts = makeChoices(t, D, mulberry32(seed))
      .map((c) => checkAnswer(t, { mode: "choice", value: c }).partsCorrect.filter((ok) => !ok).length);
    assert.equal(wrongCounts.filter((n) => n === 0).length, 1);
    assert.ok(wrongCounts.includes(1));
    assert.ok(wrongCounts.includes(2));
  }
});
test("syncretic forms and variants are never offered as wrong", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_mama", number: "sg" } } }, D); // V sg = Į sg
  const pl = resolve({ key: "k", templateId: "daug", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_naktis", number: "pl" } } }, D);
  for (let seed = 1; seed <= 20; seed++) {
    for (const task of [t, pl]) {
      const ch = makeChoices(task, D, mulberry32(seed));
      assert.equal(ch.filter((c) => isAccepted(c, task.acceptedFull)).length, 1);
    }
  }
});
test("checkAnswer per part", () => {
  const t = resolve(KNYGA_STALAS, D);
  assert.equal(N("knyga").stem_prefix, "knyg");
  assert.equal(N("stalas").stem_prefix, "stal");
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["ą", "o"] }), { correct: true, partsCorrect: [true, true] });
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: [" Ą ", "ą"] }), { correct: false, partsCorrect: [true, false] });
  assert.deepEqual(checkAnswer(t, { mode: "choice", value: "knygą … stalą" }), { correct: false, partsCorrect: [true, false] });
  assert.deepEqual(checkAnswer(t, { mode: "choice", value: "knygą … stalo" }), { correct: true, partsCorrect: [true, true] });
});
test("checkAnswer: combo parts and wrong word count", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.deepEqual(checkAnswer(t, { mode: "choice", value: "gera dėdė" }), { correct: false, partsCorrect: [false, true] });
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["as", "ė"] }), { correct: true, partsCorrect: [true, true] });
  assert.deepEqual(checkAnswer(t, { mode: "choice", value: "dėdė" }), { correct: false, partsCorrect: [false, false] });
  const two = resolve(KNYGA_STALAS, D);
  assert.deepEqual(checkAnswer(two, { mode: "choice", value: "knygą stalo" }), { correct: false, partsCorrect: [false, false] });
});
test("every noun × number × case: ≥3 options, exactly one accepted", () => {
  const failures = [];
  for (const noun of D.nouns) for (const number of Object.keys(noun.forms)) for (const caseId of CASES) {
    const template = { id: "probe", lt: "{a}.", ru: "{a}.",
                       slots: { a: { case: caseId, sem: noun.sem, number: "any", rule: "-" } } };
    const data = { ...D, byId: new Map(D.byId).set("probe", template) };
    const t = resolve({ key: "k", templateId: "probe", kind: "noun", blanks: ["a"],
                        fills: { a: { nounId: noun.id, number } } }, data);
    for (let seed = 1; seed <= 3; seed++) {
      const ch = makeChoices(t, data, mulberry32(seed));
      const ok = ch.length >= 3 && ch.filter((c) => isAccepted(c, t.acceptedFull)).length === 1;
      if (!ok) failures.push(`${noun.id} ${number} ${caseId} seed ${seed}: ${ch.join(" | ")}`);
    }
  }
  assert.deepEqual(failures, []);
});
