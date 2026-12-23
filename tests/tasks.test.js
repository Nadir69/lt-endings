import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { mulberry32 } from "../public/js/rng.js";
import { CASES, index, eligible, hasNumeral } from "../public/js/fill.js";
import { ruleText, ruleOf, ruPaucal } from "../public/js/numerals.js";
import { asList } from "../public/js/answer.js";
import { resolve, formOptions, checkAnswer, placeholderWords, euphony } from "../public/js/tasks.js";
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
  const t = resolve({ key: "k", templateId: "daug", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_salotos", number: "pl", adjId: "a_geras" } } }, D);
  assert.equal(t.hints[0].base, "geros salotos");
  assert.deepEqual(t.hints[0], { base: "geros salotos", number: "pl", caseName: "Kilmininkas" });
  assert.equal(t.primaryFull, "gerų salotų");
});
test("two blanks: tokens, hints, primaryFull", () => {
  const t = resolve(KNYGA_STALAS, D);
  assert.deepEqual(t.tokens, ["Padėjau ", { blank: 0 }, " ant ", { blank: 1 }, "."]);
  assert.equal(t.primaryFull, "knygą … stalo");
  assert.equal(t.ru, "Я положил (книгу) на (стол).");
  assert.deepEqual(t.rules, ["padėti ką? → Galininkas", "ant (Ko?) + Kilmininkas — на чём?"]);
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
    fills: { a: { nounId: "n_sodyba", number: "sg" }, b: { nounId: "n_mama", number: "sg" } } }, D);
  assert.equal(k.ru, "Иду в (усадьбу) с (мамой).");
});
test("ru: agreement and number", () => {
  const ru = (templateId, fills, kind = "noun") =>
    resolve({ key: "k", templateId, kind, blanks: Object.keys(fills), fills }, D).ru;
  assert.equal(ru("po_g", { a: { nounId: "n_miškas", number: "sg" } }), "Мы гуляли по (лесу).");
  assert.equal(ru("miega", { a: { nounId: "n_katė", number: "pl" } }), "(Кошки) спят.");
  assert.equal(ru("i", { a: { nounId: "n_koncertas", number: "sg" } }), "Иду на (концерт).");
  assert.equal(ru("po_k", { a: { nounId: "n_pusryčiai", number: "pl" } }), "После (завтрака) иду домой.");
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
  const combo = resolve({ key: "k", templateId: "daug", kind: "combo", blanks: ["a"],
                          fills: { a: { nounId: "n_salotos", number: "pl", adjId: "a_geras" } } }, D);
  assert.deepEqual(placeholderWords(combo), ["geros", "salotos"]);
});

test("placeholderWords: the V form even when it is the answer", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.deepEqual(placeholderWords(t), ["geras", "dėdė"]);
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
  const probe = (noun, caseId) => {
    const template = { id: "probe", lt: "{a}.", ru: "{a}.",
                       slots: { a: { case: caseId, sem: noun.sem, number: "any", rule: "-" } } };
    return { ...D, byId: new Map(D.byId).set("probe", template) };
  };
  for (const noun of D.nouns) for (const number of Object.keys(noun.forms)) for (const caseId of CASES) {
    check({ key: "k", templateId: "probe", kind: "noun", blanks: ["a"], fills: { a: { nounId: noun.id, number } } },
          probe(noun, caseId), `${noun.id} ${number} ${caseId}`);
  }
  // An adjective's options depend on its case, number and the noun's gender only: every adjective with one noun of
  // each gender (all 850 x 191 pairs of the whole dictionary take minutes).
  for (const gender of ["m", "f"]) {
    const noun = D.nouns.find((n) => n.gender === gender && n.number === "both");
    for (const number of ["sg", "pl"]) for (const caseId of CASES) for (const adj of D.adjectives) {
      check({ key: "k", templateId: "probe", kind: "combo", blanks: ["a"],
              fills: { a: { nounId: noun.id, number, adjId: adj.id } } }, probe(noun, caseId),
            `${adj.id} ${noun.id} ${number} ${caseId}`);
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

// ---- numeral + noun tasks ----
const primaryOf = (c) => asList(c)[0];
// Composite numerals in Įnagininkas: no published place allows them since the naturalness max (sk_atejau 9), so
// these tests lift that place's max to 1000.
const liftMax = (t) => (t.id === "sk_atejau" ? { ...t, slots: { a: { ...t.slots.a, max: 1000 } } } : t);
const DN = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                   templates: load("templates").map(liftMax) });
const numSpec = (templateId, lemma, num) => ({ key: "k", templateId, kind: "numeral", blanks: ["a"],
  fills: { a: { nounId: DN.nouns.find((n) => n.lemma === lemma).id, num } } });
const numTask = (templateId, lemma, num) => resolve(numSpec(templateId, lemma, num), DN);
// sk_mieste_nera is not published since task 6c (negation with an exact numeral): its Kilmininkas place is rebuilt
// from sk_mieste (same words, max 20) with the template's own text.
const MIESTE = DN.byId.get("sk_mieste");
const DNERA = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
  templates: [{ ...MIESTE, id: "sk_mieste_nera", lt: "Mieste nėra {a}.", ru: "В городе нет {a:род}.",
                slots: { a: { ...MIESTE.slots.a, case: "K" } } }] });
const neraTask = (lemma, num) => resolve(numSpec("sk_mieste_nera", lemma, num), DNERA);

test("numeral: 22 + mergaitė in Įnagininkas", () => {
  const t = numTask("sk_atejau", "mergaitė", 22);
  assert.deepEqual(t.tokens, ["Atėjau su dvidešimt ", { blank: 0 }, "."]);
  assert.deepEqual(t.parts.map((p) => p.primary), ["dviem", "mergaitėmis"]);
  assert.deepEqual(t.hints[0], { base: "22 + mergaitė", number: null, caseName: "Įnagininkas" });
  assert.deepEqual(placeholderWords(t), ["dvi", "mergaitė"]);
  assert.equal(t.rules.length, 1);
  assert.equal(t.numeralRule, ruleText(22));
  assert.equal(t.ru, "Я пришёл с (22 девочками).");
});
test("numeral: 30 needs Kilmininkas plural; misapplied form offered", () => {
  const t = numTask("sk_atejau", "mergaitė", 30);
  assert.equal(t.parts[1].primary, "mergaičių");
  for (let seed = 1; seed <= 5; seed++) assert.ok(formOptions(t, DN, mulberry32(seed))[1].includes("mergaitėmis"));
});
test("numeral: standalone 20 declines in oblique cases", () => {
  const t = numTask("sk_atejau", "mergaitė", 20);
  assert.equal(t.parts.length, 2);
  assert.equal(t.parts[0].primary, DN.numeralByValue.get(20).forms.f.Į[0]);
  assert.deepEqual(t.tokens, ["Atėjau su ", { blank: 0 }, "."]);
  // every accepted variant can be picked, next to wrong forms
  for (const [task, data] of [[t, DN], [neraTask("parduotuvė", 20), DNERA], [neraTask("parduotuvė", 10), DNERA]]) {
    const accepted = task.parts[0].accepted;
    assert.ok(accepted.length > 1);
    for (let seed = 1; seed <= 20; seed++) {
      const options = formOptions(task, data, mulberry32(seed))[0];
      assert.deepEqual(options.filter((w) => isAccepted(w, accepted)).sort(), [...accepted].sort());
      assert.equal(new Set(options).size, options.length);
      assert.ok(options.length - accepted.length >= 3);
    }
  }
});
test("numeral: a standalone ten shows its undeclined variant as placeholder, not a dash", () => {
  for (const t of [numTask("sk_atejau", "mergaitė", 20), neraTask("parduotuvė", 20)]) {   // Įnagininkas and Kilmininkas
    assert.ok(isAccepted("dvidešimt", t.parts[0].accepted));
    assert.equal(placeholderWords(t)[0], "dvidešimt");
  }
});
test("numeral: gender of the numeral follows the noun", () => {
  assert.equal(placeholderWords(numTask("sk_atejau", "draugas", 2))[0], "du");
  assert.equal(placeholderWords(numTask("sk_atejau", "mergaitė", 2))[0], "dvi");
});
test("numeral: resolve rejects bad num and unfit noun", () => {
  for (const num of [0, 7.5, 101]) assert.throws(() => numTask("sk_atejau", "mergaitė", num));
  assert.throws(() => numTask("sk_atejau", "knyga", 2));
  assert.throws(() => numTask("sk_zaidziau", "mergaitė", 30));   // above the template max of 9
  assert.equal(numTask("sk_zaidziau", "mergaitė", 9).numeralRule, ruleText(9));
  assert.equal(resolve(KNYGA_STALAS, DN).numeralRule, null);
});
test("numeral: choice token follows the noun (в|на)", () => {
  const t = numTask("sk_buvau", "mokykla", 5);
  assert.match(t.ru, /^Я был (в|на) \(5 /);
});
test("numeral: stage 1b specs still resolve", () => {
  assert.equal(resolve(KNYGA_STALAS, DN).primaryFull, "knygą … stalo");
});
test("numeral: every template x eligible noun x number gives 2-4 wrong options and every accepted numeral variant", () => {
  const checked = [];
  for (const tpl of DN.templates.filter(hasNumeral)) {
    const slot = tpl.slots.a;
    const nouns = eligible(slot, DN, { irregular: true });
    assert.ok(nouns.length >= 2, tpl.id);
    for (const noun of nouns) for (const num of [1, 2, 5, 11, 20, 21, 22, 30, 100, 1000].filter((v) => v <= (slot.max ?? 1000))) {
      const t = resolve({ key: "k", templateId: tpl.id, kind: "numeral", blanks: ["a"],
                          fills: { a: { nounId: noun.id, num } } }, DN);
      for (let seed = 1; seed <= 3; seed++) {
        const options = formOptions(t, DN, mulberry32(seed));
        t.parts.forEach((p, i) => {
          const id = `${tpl.id} ${noun.lemma} ${num} part ${i}`;
          const o = options[i];
          const right = o.filter((w) => isAccepted(w, p.accepted));
          const wrongCount = o.length - right.length;
          assert.ok(wrongCount >= 2 && wrongCount <= 4, `${id}: ${o}`);
          assert.ok(o.every(Boolean), id);
          assert.deepEqual(right.sort(), (p.numeral ? [...p.accepted] : [p.primary]).sort(), id);
          if (p.target) {
            const mis = { one: ["pl"], few: ["sg"], many: ["pl", "sg"] }[ruleOf(num)]
              .map((n) => primaryOf(noun.forms[n][tpl.slots.a.case]));
            for (const w of mis) if (!isAccepted(w, p.accepted)) assert.ok(o.includes(w), `${id}: misapplied ${w}`);
          }
        });
        checked.push(1);
      }
    }
  }
  assert.ok(checked.length > 500);
});
// After 2-4 in the nominative / inanimate accusative (and 22-24... in the animate accusative) the noun stands in the
// genitive singular, an adjective in the genitive plural: [genitive sg phrase, genitive pl phrase, the phrase].
// The same table as tools/tests/test_russian.py.
const RU_PAUCAL = [
  ["чайной ложки", "чайных ложек", "чайных ложки"],
  ["крашеного пасхального яйца", "крашеных пасхальных яиц", "крашеных пасхальных яйца"],
  ["шариковой ручки", "шариковых ручек", "шариковых ручки"],
  ["пирожного", "пирожных", "пирожных"],
  ["столовой", "столовых", "столовых"],
  ["книжного магазина", "книжных магазинов", "книжных магазина"],
  ["маленького котёнка", "маленьких котят", "маленьких котёнка"],
  ["синей ручки", "синих ручек", "синих ручки"],
  ["стола", "столов", "стола"],
  ["кофе", "кофе", "кофе"],
  ["бутылки воды", "бутылок воды", "бутылки воды"],
  ["чашки горячего чая", "чашек горячего чая", "чашки горячего чая"],
  ["Иванова дня", "ивановых дней", "Иванова дня"],
  ["дня рождения", "дней рождения", "дня рождения"],
  ["часов", "часов", "часов"],
  ["сладкого перца", "сладких", "сладкого перца"],   // words do not align: the singular as is
];
test("ru after 2-4: adjective in the genitive plural, noun in the genitive singular", () => {
  assert.deepEqual(RU_PAUCAL.map(([sg, pl]) => ruPaucal(sg, pl)), RU_PAUCAL.map(([, , want]) => want));
});
test("numeral ru: multiword glosses and nouns declined like adjectives (same as test_russian.py)", () => {
  assert.equal(numTask("sk_mieste", "valgykla", 1).ru, "В городе есть (1 столовая).");
  assert.equal(numTask("sk_mieste", "valgykla", 2).ru, "В городе есть (2 столовых).");
  assert.equal(numTask("sk_mieste", "knygynas", 3).ru, "В городе есть (3 книжных магазина).");
  assert.equal(numTask("sk_mieste", "knygynas", 5).ru, "В городе есть (5 книжных магазинов).");
  assert.equal(neraTask("knygynas", 2).ru, "В городе нет (2 книжных магазинов).");
  assert.equal(numTask("sk_nupirkau", "paprika", 2).ru, "Я купил (2 болгарских перца).");
  assert.equal(numTask("sk_nupirkau", "paprika", 1).ru, "Я купил (1 болгарский перец).");
  assert.equal(numTask("sk_laukiu", "pusbrolis", 2).ru, "Я жду (2 двоюродных братьев).");
  assert.equal(numTask("sk_atejau", "pusbrolis", 3).ru, "Я пришёл с (3 двоюродными братьями).");
  assert.match(numTask("sk_buvau", "valgykla", 2).ru, / \(2 столовых\)\.$/);
  // animate accusative: 21 → accusative sg, 22 → genitive sg with the adjective in the plural, 2 → genitive pl
  const tpl = DN.byId.get("sk_padekojau");
  const kitten = { ...DN.nouns.find((n) => n.lemma === "pusbrolis"), id: "n_kitten",
    ru_forms: { sg: { вин: "маленького котёнка", род: "маленького котёнка" }, pl: { род: "маленьких котят" } } };
  const slot = { ...tpl.slots.a, max: 1000, approved: [{ lemma: "pusbrolis", numbers: ["sg", "pl"] }] };
  const DK = index({ nouns: [...load("nouns"), kitten], adjectives: load("adjectives"), numerals: load("numerals"),
                     templates: [{ ...tpl, ru: "Вижу {a:вин}.", slots: { a: slot } }] });
  const see = (num) => resolve({ key: "k", templateId: "sk_padekojau", kind: "numeral", blanks: ["a"],
                                 fills: { a: { nounId: "n_kitten", num } } }, DK).ru;
  assert.equal(see(21), "Вижу (21 маленького котёнка).");
  assert.equal(see(22), "Вижу (22 маленьких котёнка).");
  assert.equal(see(2), "Вижу (2 маленьких котят).");
});
test("numeral: Vardininkas task shows the V forms of both words, even the answer", () => {
  const t = numTask("sk_mieste", "parduotuvė", 19);
  assert.deepEqual(placeholderWords(t), ["devyniolika", "parduotuvė"]);
  assert.deepEqual(placeholderWords(numTask("sk_parke", "eglė", 21)), ["viena", "eglė"]);   // eglė is the answer, shown anyway (2026-12-18)
});
test("nounGenders: lemma and gender of each blank's noun", () => {
  assert.deepEqual(resolve(KNYGA_STALAS, D).nounGenders, [{ lemma: "knyga", gender: "f" }, { lemma: "stalas", gender: "m" }]);
  const combo = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                          fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.deepEqual(combo.nounGenders, [{ lemma: "dėdė", gender: "m" }]);
  assert.deepEqual(numTask("sk_mieste", "parduotuvė", 19).nounGenders, [{ lemma: "parduotuvė", gender: "f" }]);
});

// ---- pronouns ----
const DP = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                   pronouns: load("pronouns") });
const pron = (templateId, lemma) => resolve({ key: "k", templateId, kind: "pronoun", blanks: ["a"],
  fills: { a: { pronounId: `pron_${lemma}` } } }, DP);

test("pronoun task: parts, hint, placeholder, translation", () => {
  const t = pron("pr_pas", "jis");
  assert.deepEqual(t.parts[0].accepted, ["jį"]);
  assert.equal(t.parts[0].prefix, "");
  assert.equal(t.parts[0].vForm, "jis");
  assert.equal(t.parts[0].pronoun, true);
  assert.equal(t.parts[0].wordId, "pron_jis");
  assert.deepEqual(t.hints[0], { base: "jis", number: null, caseName: "Galininkas" });
  assert.deepEqual(placeholderWords(t), ["jis"]);
  assert.equal(t.ru, "Иду к (нему).");
  assert.deepEqual(t.nounGenders, [null]);
  assert.deepEqual(t.rules, ["pas (Ką?) + Galininkas — к кому?"]);
  assert.equal(pron("pr_laukiu", "tu").ru, "Жду (тебя).");
});
test("savęs placeholder is savęs", () => {
  assert.deepEqual(placeholderWords(pron("pr_nemato", "savęs")), ["savęs"]);
});
test("pronoun options: K/G pair and other gender are always there, no V, no variant of the answer", () => {
  for (let seed = 1; seed <= 50; seed++) {
    const t = pron("pr_pas", "jis");
    const [list] = formOptions(t, DP, mulberry32(seed));
    assert.equal(list.length, 5);
    for (const w of ["jį", "jo", "ją"]) assert.ok(list.includes(w), `${seed}: ${list}`);
    assert.ok(!list.includes("jis"));
    const [mine] = formOptions(pron("pr_didziuojasi", "aš"), DP, mulberry32(seed));
    assert.ok(mine.includes("manimi") && !mine.includes("manim") && !mine.includes("aš"), `${seed}: ${mine}`);
  }
});
test("pronoun ending mode takes the whole word and every variant", () => {
  const t = pron("pr_didziuojasi", "aš");
  assert.ok(checkAnswer(t, { mode: "ending", values: ["manim"] }).correct);
  assert.ok(checkAnswer(t, { mode: "ending", values: ["manimi"] }).correct);
  assert.ok(!checkAnswer(t, { mode: "ending", values: ["mane"] }).correct);
});
test("sentence-initial pronoun blank", () => {
  const t = pron("pr_ypatingo", "tu");
  assert.deepEqual(t.tokens[0], { blank: 0 });
  assert.equal(t.primaryFull, "tavyje");
  assert.equal(t.ru, "В (тебе) есть что-то особенное.");
});
test("every pronoun template x allowed pronoun gives 3-5 options with one accepted", () => {
  for (const tpl of DP.templates.filter((t) => Object.values(t.slots).some((s) => s.pronouns))) {
    for (const lemma of tpl.slots.a.pronouns) {
      const t = pron(tpl.id, lemma);
      const [list] = formOptions(t, DP, mulberry32(7));
      assert.ok(list.length >= 3 && list.length <= 5, `${tpl.id} ${lemma}: ${list}`);
      assert.equal(list.filter((w) => isAccepted(w, t.parts[0].accepted)).length, 1, `${tpl.id} ${lemma}`);
    }
  }
});

// ---- demonstratives + noun ----
const DD = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                   demonstratives: load("demonstratives") });
const dem = (templateId, lemma, number, demLemma) => resolve({ key: "k", templateId, kind: "demonstrative",
  blanks: ["a"], fills: { a: { nounId: DD.nouns.find((n) => n.lemma === lemma).id, number, demId: `dem_${demLemma}` } } }, DD);

test("demonstrative task: parts, hint, placeholder, translation", () => {
  const t = dem("dm_nupirkau", "knyga", "sg", "tas");
  assert.deepEqual(t.parts.map((p) => p.accepted), [["tą"], ["knygą"]]);
  assert.equal(t.parts[0].prefix, "t");
  assert.equal(t.hints[0].base, "ta knyga");
  assert.deepEqual(placeholderWords(t), ["ta", "knyga"]);
  assert.equal(t.ru, "Вчера я купил (ту книгу).");
  assert.deepEqual(t.nounGenders, [{ lemma: "knyga", gender: "f" }]);
});
test("demonstrative ru: animate accusative and place case", () => {
  assert.equal(dem("dm_laukiu", "draugas", "sg", "tas").ru, "Я жду (того друга).");
  assert.equal(dem("dm_buvai", "miškas", "sg", "šis").ru, "Ты был в (этом лесу)?");
});
test("demonstrative variants: šitam accepted in Vietininkas", () => {
  const t = dem("dm_buvai", "parkas", "sg", "šitas");
  assert.deepEqual(t.parts[0].accepted, ["šitame", "šitam"]);
  assert.ok(checkAnswer(t, { mode: "ending", values: ["am", "e"] }).partsCorrect[0]);
});
test("sentence-initial demonstrative blank", () => {
  const t = dem("dm_dirba", "mokykla", "sg", "tas");
  assert.deepEqual(t.tokens[0], { blank: 0 });
  assert.equal(t.primaryFull, "toje mokykloje");
});
test("every demonstrative template x noun x demonstrative x number: 3-5 options, exactly one accepted", () => {
  const failures = [];
  for (const tpl of DD.templates.filter((x) => Object.values(x.slots).some((s) => s.demonstrative))) {
    const slot = tpl.slots.a;
    for (const lemma of slot.nouns) for (const d of DD.demonstratives) {
      const noun = DD.nouns.find((n) => n.lemma === lemma);
      const numbers = slot.number === "any" ? Object.keys(noun.forms) : [slot.number];
      for (const number of numbers) {
        const t = resolve({ key: "k", templateId: tpl.id, kind: "demonstrative", blanks: ["a"],
          fills: { a: { nounId: noun.id, number, demId: d.id } } }, DD);
        for (let seed = 1; seed <= 5; seed++) {
          formOptions(t, DD, mulberry32(seed)).forEach((list, i) => {
            const right = list.filter((w) => isAccepted(w, t.parts[i].accepted)).length;
            if (list.length < 3 || list.length > 5 || right !== 1) {
              failures.push(`${tpl.id} ${lemma} ${number} ${d.id} part ${i} seed ${seed}: ${list.join("|")}`);
            }
          });
        }
      }
    }
  }
  assert.deepEqual(failures, []);
});

test("literal Russian token: capital after the bracket, no ru_forms needed", () => {
  const dq = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                     pronouns: load("pronouns"), demonstratives: load("demonstratives") });
  const q = (templateId, lemma) => resolve({ key: "k", templateId, kind: "pronoun", blanks: ["a"],
    fills: { a: { pronounId: `pron_${lemma}` } } }, dq);
  assert.equal(q("q_lauki", "kas").ru, "(Кого) ты ждёшь?");
  assert.equal(q("q_kalbejai", "kas").ru, "С (кем) ты говорил?");
  assert.equal(q("q_negalvoju", "niekas").ru, "Я (ни о чём) не думаю.");
});

// ---- question / negative pronouns (kas, niekas, kažkas, viskas; koks, kuris, kiekvienas + noun) ----
const DQ = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates"),
                   pronouns: load("pronouns"), demonstratives: load("demonstratives") });
const qp = (templateId, lemma) => resolve({ key: "k", templateId, kind: "question", blanks: ["a"],
  fills: { a: { pronounId: `pron_${lemma}` } } }, DQ);
const qd = (templateId, lemma, number, demLemma) => resolve({ key: "k", templateId, kind: "question", blanks: ["a"],
  fills: { a: { nounId: DQ.nouns.find((n) => n.lemma === lemma).id, number, demId: `dem_${demLemma}` } } }, DQ);

test("kas task: parts, placeholder, translation", () => {
  const t = qp("q_kalbejai", "kas");
  assert.deepEqual(t.parts[0].accepted, ["kuo"]);
  assert.equal(t.parts[0].prefix, "");
  assert.deepEqual(placeholderWords(t), ["kas"]);
  assert.equal(t.ru, "С (кем) ты говорил?");
});
test("sentence-initial question blank", () => {
  const t = qp("q_lauki", "kas");
  assert.deepEqual(t.tokens[0], { blank: 0 });
  assert.equal(t.primaryFull, "ko");
  assert.equal(t.ru, "(Кого) ты ждёшь?");
});
test("niekas variants: niekuo / nieku, the variant is not offered as a wrong word", () => {
  const t = qp("q_nekalbejau", "niekas");
  assert.deepEqual(t.parts[0].accepted, ["niekuo", "nieku"]);
  for (let seed = 1; seed <= 20; seed++) {
    const [list] = formOptions(t, DQ, mulberry32(seed));
    assert.ok(list.includes("niekuo") && !list.includes("nieku") && !list.includes("niekas"), `${seed}: ${list}`);
  }
});
test("koks + noun: parts, stem, hint, translation", () => {
  const t = qd("q_pirksi", "knyga", "sg", "koks");
  assert.deepEqual(t.parts.map((p) => p.accepted), [["kokią"], ["knygą"]]);
  assert.equal(t.parts[0].prefix, "kok");
  assert.equal(t.hints[0].base, "kokia knyga");
  assert.equal(t.ru, "(Какую книгу) ты купишь?");
});
test("kuris + noun: stem kur", () => {
  const t = qd("q_is", "parduotuvė", "sg", "kuris");
  assert.equal(t.parts[0].prefix, "kur");
  assert.deepEqual(t.parts[0].accepted, ["kurios"]);
  assert.equal(t.ru, "Из (которого магазина) ты вернулся?");
});
test("every question template x allowed word x number: 3-5 options, exactly one accepted", () => {
  const failures = [];
  const check = (t, label) => {
    for (let seed = 1; seed <= 5; seed++) {
      formOptions(t, DQ, mulberry32(seed)).forEach((list, i) => {
        const right = list.filter((w) => isAccepted(w, t.parts[i].accepted)).length;
        const dup = new Set(list.map(normalize)).size !== list.length;
        if (list.length < 3 || list.length > 5 || right !== 1 || dup) {
          failures.push(`${label} part ${i} seed ${seed}: ${list.join("|")}`);
        }
      });
    }
  };
  const templates = DQ.templates.filter((x) => x.question === true);
  assert.equal(templates.length, 42);
  for (const tpl of templates) {
    const slot = tpl.slots.a;
    if (slot.pronouns) {
      for (const lemma of slot.pronouns) check(qp(tpl.id, lemma), `${tpl.id} ${lemma}`);
      continue;
    }
    for (const lemma of slot.nouns) for (const d of DQ.demonstratives.filter((x) => slot.demonstratives.includes(x.lemma_m))) {
      const noun = DQ.nouns.find((n) => n.lemma === lemma);
      const numbers = slot.number === "any" ? Object.keys(noun.forms) : [slot.number];
      for (const number of numbers) check(qd(tpl.id, lemma, number, d.lemma_m), `${tpl.id} ${lemma} ${number} ${d.id}`);
    }
  }
  assert.deepEqual(failures, []);
});

// Preposition euphony (project 6.3, moved into 2a): the same table as tools/tests/test_russian.py.
const EUPHONY = [
  ["Иду с (студентом).", "Иду со (студентом)."],
  ["Гуляю с (старым другом).", "Гуляю со (старым другом)."],
  ["Иду к (второму).", "Иду ко (второму)."],
  ["Готовлюсь к (дню рождения).", "Готовлюсь ко (дню рождения)."],
  ["Пришёл в (вторник).", "Пришёл во (вторник)."],
  ["Я в (Франции).", "Я во (Франции)."],
  ["Он с (мной).", "Он со (мной)."],
  ["Иди к (мне).", "Иди ко (мне)."],
  ["Это в (мне).", "Это во (мне)."],
  ["Я с (всем).", "Я со (всем)."],
  ["Иду к (всем).", "Иду ко (всем)."],
  ["Дело в (всём).", "Дело во (всём)."],
  ["Думаю о (огурце).", "Думаю об (огурце)."],
  ["Говорю о (мне).", "Говорю обо (мне)."],
  ["Говорю о (всём).", "Говорю обо (всём)."],
  ["Думаю о (всех).", "Думаю обо (всех)."],
  ["Думаю о (истории).", "Думаю об (истории)."],
  ["Иду в (двор).", "Иду во (двор)."],
  ["Дети играют в (дворе).", "Дети играют во (дворе)."],
  ["Я вернулся с (станции).", "Я вернулся со (станции)."],
  ["Я вернулся с (стадиона).", "Я вернулся со (стадиона)."],
  ["Иду с (зверем).", "Иду со (зверем)."],
  ["С (старым другом) гуляю.", "Со (старым другом) гуляю."],
  ["В (Франции) тепло.", "Во (Франции) тепло."],
  ["О (аптеке) знаю.", "Об (аптеке) знаю."],
  ["Иду с (другом).", "Иду с (другом)."],
  ["Иду к (другу).", "Иду к (другу)."],
  ["Иду в (парк).", "Иду в (парк)."],
  ["Думаю о (доме).", "Думаю о (доме)."],
  ["Думаю о (5 огурцах).", "Думаю о (5 огурцах)."],
  ["Иду с (2 студентами).", "Иду с (2 студентами)."],
  ["Иду к (кровати).", "Иду к (кровати)."],
  ["Поздравил с (днём рождения).", "Поздравил с (днём рождения)."],
  ["Я в (Вильнюсе).", "Я в (Вильнюсе)."],
  ["Иду с (сыном).", "Иду с (сыном)."],
  ["Я в (вагоне).", "Я в (вагоне)."],
  ["Живу в (стране).", "Живу в (стране)."],
  ["Иду с (стариком) и с (мамой).", "Иду со (стариком) и с (мамой)."],
  ["Иду с (братом) с (сестрой) и с (студентом).", "Иду с (братом) с (сестрой) и со (студентом)."],
  ["Вас (студентом) звали.", "Вас (студентом) звали."],
  ["Иду к (дням) рождения.", "Иду к (дням) рождения."],
  ["Это в (дне).", "Это в (дне)."],
  ["Это в (днях).", "Это в (днях)."],
  ["Иду к (дворцу).", "Иду к (дворцу)."],
  ["Иду с (дворцом).", "Иду с (дворцом)."],
  ["Иду в (сон).", "Иду в (сон)."],
  ["Иду к (двору).", "Иду ко (двору)."],
  ["Иду к (снам).", "Иду ко (снам)."],
  ["Иду к (всему).", "Иду ко (всему)."],
  ["Иду к (всей) группе.", "Иду ко (всей) группе."],
  ["Иду к (второй).", "Иду ко (второй)."],
  ["Это в (снах).", "Это во (снах)."],
  ["Это в (сны).", "Это во (сны)."],
  ["Я в (дворах).", "Я во (дворах)."],
  ["Я в (всей) группе.", "Я во (всей) группе."],
  ["Я в (всех).", "Я во (всех)."],
  ["Я в (втором).", "Я во (втором)."],
  ["Иду к (вторым ученикам).", "Иду ко (вторым ученикам)."],
  ["Иду с (вторыми детьми).", "Иду со (вторыми детьми)."],
  ["Иду с (вторым гостем).", "Иду со (вторым гостем)."],
  ["Иду с (второй подругой).", "Иду со (второй подругой)."],
  ["Иду с (второго урока).", "Иду со (второго урока)."],
  ["Иду с (вторых уроков).", "Иду со (вторых уроков)."],
  ["Я в (вторых классах).", "Я во (вторых классах)."],
  ["Смотрю в (вторые окна).", "Смотрю во (вторые окна)."],
  ["Иду с (сном).", "Иду со (сном)."],
  ["Иду с (двором).", "Иду со (двором)."],
  ["Иду с (всеми).", "Иду со (всеми)."],
  ["Иду с (всего).", "Иду со (всего)."],
  ["Иду с (всей) группой.", "Иду со (всей) группой."],
  ["Иду с (всех).", "Иду со (всех)."],
  ["Лежу в (сне).", "Лежу во (сне)."],
  ["Иду к (сну).", "Иду ко (сну)."],
  ["Иду к (дню).", "Иду ко (дню)."],
  ["Я в (дворе).", "Я во (дворе)."],
  ["Я в (дворце).", "Я во (дворце)."],
  ["Иду к (снегу).", "Иду к (снегу)."],
  ["Лежу в (снегу).", "Лежу в (снегу)."],
  ["Это было в (дни) праздника.", "Это было в (дни) праздника."],
  ["Иду к (дворникам).", "Иду к (дворникам)."],
  ["Иду в (с).", "Иду в (с)."],
  ["Иду с (щенком).", "Иду со (щенком)."],
  ["Иду с (щенками).", "Иду со (щенками)."],
  ["Иду с (львом).", "Иду со (львом)."],
  ["Иду с (львами).", "Иду со (львами)."],
  ["С (щедрым другом) гуляю.", "Со (щедрым другом) гуляю."],
  ["Иду с (лисой).", "Иду с (лисой)."],
  ["Иду с (человеком).", "Иду с (человеком)."],
  ["Иду к (щенку).", "Иду к (щенку)."],
  ["Это в (щенке).", "Это в (щенке)."],
];

test("ru: preposition euphony before the filled word", () => {
  assert.deepEqual(EUPHONY.map(([src]) => euphony(src)), EUPHONY.map(([, want]) => want));
});

test("ru: euphony in a resolved task", () => {
  const fills = { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_studentas", number: "sg" } };
  const t = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["b"], fills }, D);
  assert.equal(t.ru, "Иду в (парк) со (студентом).");
});
