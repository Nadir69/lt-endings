import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { ruleOf } from "../public/js/numerals.js";
import { mulberry32, shuffle, pick, sample } from "../public/js/rng.js";
import { CASES, CASE_NAMES, index, slotNumbers, eligible, adjectivesFor, makeTask, makeBatch, hasNumeral, hasPronoun, hasDemonstrative, DEFAULT_DEMONSTRATIVES, isQuestion, fitsPlace, pronounFitsNumber } from "../public/js/fill.js";

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
const D = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });
const N = (lemma) => D.nouns.find((n) => n.lemma === lemma);
const T = (id) => D.templates.find((t) => t.id === id);
const DEF = { kinds: ["noun", "combo"], cases: ["V", "K", "N", "G", "Į", "Vt"], number: "both",
              answerMode: "choice", size: 10, irregular: false, showCase: false, showTranslation: false };

test("constants", () => {
  assert.deepEqual(CASES, ["V", "K", "N", "G", "Į", "Vt"]);
  assert.equal(CASE_NAMES.Vt, "Vietininkas");
});
test("index builds byId over all records", () => {
  assert.equal(D.byId.get("n_knyga").lemma, "knyga");
  assert.equal(D.byId.get("a_geras").lemma_m, "geras");
});
test("rng is deterministic and helpers stay in range", () => {
  const a = mulberry32(42), b = mulberry32(42);
  for (let i = 0; i < 5; i++) assert.equal(a(), b());
  const arr = [1, 2, 3, 4, 5];
  assert.deepEqual([...shuffle(arr, mulberry32(1))].sort(), arr);
  assert.deepEqual(arr, [1, 2, 3, 4, 5]);
  assert.ok(arr.includes(pick(arr, mulberry32(2))));
  assert.equal(new Set(sample(arr, 3, mulberry32(3))).size, 3);
});
test("slotNumbers mirrors python rule", () => {
  assert.deepEqual(slotNumbers({ number: "any" }, N("pusryčiai")), ["pl"]);
  assert.deepEqual(slotNumbers({ number: "daug" }, { ...N("knyga"), countable: false }), ["sg"]);
  assert.deepEqual(slotNumbers({ number: "daug" }, N("knyga")), ["pl"]);
  assert.deepEqual(slotNumbers({ number: "any" }, N("knyga")), ["sg", "pl"]);
  assert.deepEqual(slotNumbers({ number: "sg" }, N("pusryčiai")), []);
  assert.deepEqual(slotNumbers({ number: "pl" }, { ...N("knyga"), countable: false }), []);
});
test("eligible: sem, exclude, irregular by flag", () => {
  const slot = { case: "G", sem: ["object"], number: "any", exclude: ["akmuo"] };
  const lemmas = eligible(slot, D, DEF).map((n) => n.lemma);
  assert.ok(lemmas.includes("knyga"));
  assert.ok(!lemmas.includes("akmuo"));
  const person = { case: "N", sem: ["person"], number: "any" };
  assert.ok(!eligible(person, D, DEF).some((n) => n.lemma === "duktė"));
  assert.ok(eligible(person, D, { ...DEF, irregular: true }).some((n) => n.lemma === "duktė"));
});
test("adjectivesFor: 'any' or matching tags", () => {
  const forLangas = adjectivesFor(N("langas"), D, DEF).map((a) => a.id);
  assert.ok(forLangas.includes("a_medinis") && forLangas.includes("a_geras"));
  assert.ok(!forLangas.includes("a_pavargęs"));
  assert.ok(adjectivesFor(N("mama"), D, DEF).some((a) => a.id === "a_pavargęs"));
});
test("tasks respect case and number filters", () => {
  const s = { ...DEF, cases: ["K"], number: "pl" };
  const batch = makeBatch(D, s, 20, mulberry32(3));
  assert.ok(batch.length > 0);
  for (const spec of batch)
    for (const slot of spec.blanks) {
      assert.equal(T(spec.templateId).slots[slot].case, "K");
      assert.equal(spec.fills[slot].number, "pl");
    }
});
test("no template fits → empty batch, terminates", () => {
  assert.deepEqual(makeBatch(D, { ...DEF, cases: ["Vt"], number: "pl" }, 10, mulberry32(1)), []);
});
test("irregular hidden by default everywhere", () => {
  for (const spec of makeBatch(D, DEF, 20, mulberry32(5)))
    for (const f of Object.values(spec.fills)) assert.notEqual(f.nounId, "n_duktė");
});
test("distinct words in one sentence", () => {
  for (let seed = 1; seed <= 30; seed++) {
    const spec = makeTask(T("einu_su"), "noun", D, DEF, mulberry32(seed));
    if (spec) assert.notEqual(spec.fills.a.nounId, spec.fills.b.nounId);
  }
});
test("batch: unique keys, filled slots valid, deterministic by seed", () => {
  const batch = makeBatch(D, DEF, 20, mulberry32(9));
  assert.equal(batch.length, 20);
  assert.equal(new Set(batch.map((s) => s.key)).size, 20);
  for (const spec of batch) {
    const t = T(spec.templateId);
    assert.deepEqual(Object.keys(spec.fills).sort(), Object.keys(t.slots).sort());
    for (const [slot, f] of Object.entries(spec.fills)) {
      assert.ok(slotNumbers(t.slots[slot], D.byId.get(f.nounId)).includes(f.number));
      if (spec.kind === "noun") assert.ok(!("adjId" in f), `${spec.key}: noun task with adjId`);
    }
    if (spec.kind === "combo") {
      const withAdj = Object.entries(spec.fills).filter(([, f]) => "adjId" in f).map(([n]) => n);
      assert.equal(withAdj.length, 1, `${spec.key}: exactly one adjId`);
      assert.ok(spec.blanks.includes(withAdj[0]), `${spec.key}: adjId on a blank slot`);
    }
  }
  assert.deepEqual(makeBatch(D, DEF, 20, mulberry32(9)), batch);
});
test("combo: blank noun has a fitting adjective", () => {
  for (let seed = 1; seed <= 30; seed++) {
    const spec = makeTask(T("pro"), "combo", D, DEF, mulberry32(seed));
    assert.ok(spec);
    const f = spec.fills[spec.blanks.find((n) => spec.fills[n].adjId)];
    assert.ok(adjectivesFor(D.byId.get(f.nounId), D, DEF).some((a) => a.id === f.adjId));
  }
});

test("combo: up to three words, exactly one adjective", () => {
  const settings = { ...DEF, kinds: ["combo"] };
  const tpl = D.byId.get("padejau_ant");
  let three = 0;
  for (let seed = 1; seed <= 200; seed++) {
    const spec = makeTask(tpl, "combo", D, settings, mulberry32(seed));
    if (!spec) continue;
    const withAdj = spec.blanks.filter((n) => spec.fills[n].adjId);
    assert.equal(withAdj.length, 1);
    assert.ok(Object.keys(spec.fills).every((n) => spec.blanks.includes(n) || !spec.fills[n].adjId));
    if (spec.blanks.length === 2) three += 1;
  }
  assert.ok(three > 0);
});

test("noun kind never gets an adjective", () => {
  for (const tpl of D.templates) {
    for (let seed = 1; seed <= 200; seed++) {
      const spec = makeTask(tpl, "noun", D, DEF, mulberry32(seed));
      if (!spec) continue;
      assert.ok(Object.values(spec.fills).every((f) => !f.adjId));
    }
  }
});

test("noun and combo never use numeral templates", () => {
  const numeral = D.templates.filter(hasNumeral);
  assert.ok(numeral.length >= 12);
  for (const t of numeral) for (const kind of ["noun", "combo"]) {
    assert.equal(makeTask(t, kind, D, DEF, mulberry32(1)), null);
  }
  for (let seed = 1; seed <= 200; seed++) {
    for (const spec of makeBatch(D, DEF, 10, mulberry32(seed))) {
      assert.ok(!hasNumeral(D.byId.get(spec.templateId)), spec.templateId);
    }
  }
});

test("noun, combo and numeral kinds never use pronoun templates", () => {
  const all = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                      templates: load("templates") });
  const pron = all.templates.filter(hasPronoun);
  assert.ok(pron.length >= 15);
  for (const t of pron) for (const kind of ["noun", "combo", "numeral"]) {
    assert.equal(makeTask(t, kind, all, DEF, mulberry32(1)), null, `${t.id} ${kind}`);
  }
  for (const kinds of [["noun"], ["combo"], ["numeral"]]) {
    for (let seed = 1; seed <= 200; seed++) {
      for (const spec of makeBatch(all, { ...DEF, kinds }, 10, mulberry32(seed))) {
        assert.ok(!hasPronoun(all.byId.get(spec.templateId)), spec.templateId);
      }
    }
  }
});

// ---- numeral kind ----
const DNUM = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                     templates: load("templates") });
test("numeral kind uses only numeral templates and ignores the number filter", () => {
  const batch = makeBatch(DNUM, { ...DEF, kinds: ["numeral"], number: "sg" }, 10, mulberry32(7));
  assert.ok(batch.length > 0);
  for (const spec of batch) {
    assert.equal(spec.kind, "numeral");
    assert.ok(hasNumeral(DNUM.byId.get(spec.templateId)));
    assert.ok(Number.isInteger(spec.fills.a.num));
    assert.ok(spec.key.includes(`#${spec.fills.a.num}`));
  }
  assert.ok(batch.some((s) => ruleOf(s.fills.a.num) !== "one"));
});
test("numeral kind respects the template max and the case filter", () => {
  const batch = makeBatch(DNUM, { ...DEF, kinds: ["numeral"], cases: ["Į", "Vt"] }, 40, mulberry32(3));
  for (const spec of batch) {
    const slot = DNUM.byId.get(spec.templateId).slots.a;
    assert.ok(["Į", "Vt"].includes(slot.case));
    assert.ok(spec.fills.a.num <= (slot.max ?? 1000));
  }
});
test("numeral kind with cases lacking numeral templates gives an empty batch", () => {
  const onlyPlain = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                            templates: load("templates").filter((t) => !hasNumeral(t) || t.slots.a.case !== "Į") });
  assert.deepEqual(makeBatch(onlyPlain, { ...DEF, kinds: ["numeral"], cases: ["Į"] }, 10, mulberry32(1)), []);
  assert.deepEqual(makeBatch(DNUM, { ...DEF, kinds: ["numeral"], cases: [] }, 10, mulberry32(1)), []);
});
test("numeral places take only countable nouns with both numbers", () => {
  for (const t of DNUM.templates.filter(hasNumeral)) {
    const nouns = eligible(t.slots.a, DNUM, { irregular: true });
    assert.ok(nouns.length >= 2, t.id);
    assert.ok(nouns.every((n) => n.countable !== false && n.number === "both"));
  }
  assert.ok(!eligible(T("sk_atejau").slots.a, DNUM, { irregular: true }).some((n) => n.lemma === "knyga"));
});

test("person numeral templates never offer family nouns, even with irregular on", () => {
  const people = DNUM.templates.filter((t) => hasNumeral(t) && t.slots.a.sem.includes("person"));
  assert.ok(people.length >= 6);
  for (const t of people) {
    const lemmas = eligible(t.slots.a, DNUM, { irregular: true }).map((n) => n.lemma);
    for (const l of ["mama", "sūnus", "dėdė", "brolis", "duktė"]) assert.ok(!lemmas.includes(l), `${t.id} ${l}`);
  }
});

test("other kinds never use demonstrative templates", () => {
  const all = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                      templates: load("templates"), pronouns: load("pronouns") });
  assert.equal(all.templates.filter((t) => hasDemonstrative(t) && !isQuestion(t)).length, 19);
  assert.equal(all.templates.filter(hasDemonstrative).length, 32);   // 13 more in the question kind
  for (const kind of ["noun", "combo", "numeral", "pronoun"]) {
    for (let seed = 1; seed <= 200; seed++) {
      for (const spec of makeBatch(all, { ...DEF, kinds: [kind] }, 10, mulberry32(seed))) {
        assert.ok(!hasDemonstrative(all.byId.get(spec.templateId)), `${kind} ${spec.templateId}`);
      }
    }
  }
  for (const t of all.templates.filter(hasDemonstrative)) {
    for (const kind of ["noun", "combo", "numeral", "pronoun"]) {
      assert.equal(makeTask(t, kind, all, DEF, mulberry32(1)), null, `${t.id} ${kind}`);
    }
  }
});

test("fitsPlace: nouns list replaces sem", () => {
  const slot = { case: "G", nouns: ["knyga", "dovana"], number: "any", rule: "r" };
  const S = { irregular: false };
  assert.ok(fitsPlace(slot, N("knyga"), S) && fitsPlace(slot, N("dovana"), S));
  assert.ok(!fitsPlace(slot, N("stalas"), S));
  assert.ok(!fitsPlace({ ...slot, number: "pl" }, N("pusryčiai"), S));
});

// ---- pronoun kind ----
const DPR = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                    templates: load("templates"), pronouns: load("pronouns") });
const PR = { ...DEF, kinds: ["pronoun"] };
const lemmaOf = (spec) => DPR.byId.get(Object.values(spec.fills)[0].pronounId).lemma;

test("index: pronouns, pronounByLemma, byId", () => {
  assert.equal(DPR.pronouns.length, 13);
  assert.equal(DPR.pronounByLemma.get("aš").id, "pron_aš");
  assert.equal(DPR.byId.get("pron_savęs").lemma, "savęs");
});
test("index without pronouns still works", () => {
  const d = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });
  assert.deepEqual(d.pronouns, []);
  assert.equal(d.pronounByLemma.size, 0);
});
test("pronounFitsNumber: savęs fits any number", () => {
  const p = (l) => DPR.pronounByLemma.get(l);
  assert.ok(pronounFitsNumber(p("aš"), "sg") && !pronounFitsNumber(p("aš"), "pl") && pronounFitsNumber(p("aš"), "both"));
  assert.ok(pronounFitsNumber(p("jos"), "pl") && !pronounFitsNumber(p("jos"), "sg"));
  for (const n of ["sg", "pl", "both"]) assert.ok(pronounFitsNumber(p("savęs"), n));
});
test("pronoun kind uses only pronoun templates", () => {
  let n = 0;
  for (let seed = 1; n < 200; seed++) {
    for (const spec of makeBatch(DPR, PR, 10, mulberry32(seed))) {
      assert.ok(hasPronoun(DPR.byId.get(spec.templateId)), spec.templateId);
      assert.equal(spec.kind, "pronoun");
      const [name] = spec.blanks;
      assert.equal(spec.key, `${spec.templateId}|pronoun|${name}|${name}=${spec.fills[name].pronounId}`);
      n++;
    }
  }
});
test("pronoun lemma comes from the place's list", () => {
  for (let seed = 1; seed <= 100; seed++) {
    for (const spec of makeBatch(DPR, PR, 10, mulberry32(seed))) {
      const slot = Object.values(DPR.byId.get(spec.templateId).slots)[0];
      assert.ok(slot.pronouns.includes(lemmaOf(spec)), `${spec.templateId} ${lemmaOf(spec)}`);
    }
  }
});
test("pronoun kind respects the number filter; savęs passes any", () => {
  const seen = new Set();
  for (let seed = 1; seed <= 100; seed++) {
    for (const spec of makeBatch(DPR, { ...PR, number: "pl" }, 10, mulberry32(seed))) {
      assert.ok(["mes", "jūs", "jie", "jos", "savęs"].includes(lemmaOf(spec)), lemmaOf(spec));
      seen.add(spec.templateId);
    }
  }
  assert.ok(seen.has("pr_nemato"));
});
test("pronoun kind respects the case filter", () => {
  for (let seed = 1; seed <= 50; seed++) {
    for (const spec of makeBatch(DPR, { ...PR, cases: ["Į"] }, 10, mulberry32(seed))) {
      assert.equal(Object.values(DPR.byId.get(spec.templateId).slots)[0].case, "Į");
    }
  }
});
test("pronoun kind with only Vardininkas gives an empty batch", () => {
  assert.deepEqual(makeBatch(DPR, { ...PR, cases: ["V"] }, 10, mulberry32(1)), []);
});

// ---- demonstrative kind ----
const DDM = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                    templates: load("templates"), pronouns: load("pronouns"),
                    demonstratives: load("demonstratives") });
const DM = { ...DEF, kinds: ["demonstrative"] };
const dmBatches = (settings, count) => {
  const specs = [];
  for (let seed = 1; specs.length < count; seed++) specs.push(...makeBatch(DDM, settings, 10, mulberry32(seed)));
  return specs;
};

test("demonstrative kind uses only demonstrative templates", () => {
  for (const spec of dmBatches(DM, 200)) {
    const template = DDM.byId.get(spec.templateId);
    assert.ok(hasDemonstrative(template), spec.templateId);
    assert.equal(spec.kind, "demonstrative");
    const [name] = spec.blanks;
    const fill = spec.fills[name];
    assert.ok(["dem_tas", "dem_šis", "dem_šitas"].includes(fill.demId), fill.demId);
    assert.ok(template.slots[name].nouns.includes(DDM.byId.get(fill.nounId).lemma));
    assert.equal(spec.key, `${spec.templateId}|demonstrative|${name}|${name}=${fill.nounId}/${fill.number}/${fill.demId}`);
  }
});
test("all three demonstratives and both numbers occur", () => {
  const ids = new Set(), numbers = new Set();
  for (const spec of dmBatches(DM, 300)) {
    const fill = Object.values(spec.fills)[0];
    ids.add(fill.demId);
    numbers.add(fill.number);
  }
  assert.deepEqual([...ids].sort(), ["dem_tas", "dem_šis", "dem_šitas"].sort());
  assert.deepEqual([...numbers].sort(), ["pl", "sg"]);
});
test("demonstrative kind picks only the default list even with koks, kuris, kiekvienas in the data", () => {
  assert.deepEqual(DEFAULT_DEMONSTRATIVES, ["tas", "šis", "šitas"]);
  assert.ok(DDM.demonstratives.some((d) => d.lemma_m === "koks"));
  const ids = new Set(dmBatches(DM, 600).map((s) => Object.values(s.fills)[0].demId));
  assert.deepEqual([...ids].sort(), ["dem_tas", "dem_šis", "dem_šitas"].sort());
});
test("demonstrative kind respects number and case filters", () => {
  const numberAny = (t) => Object.values(t.slots).every((s) => s.number === "any");
  for (const spec of dmBatches({ ...DM, number: "pl" }, 100)) {
    assert.equal(Object.values(spec.fills)[0].number, "pl");
    assert.ok(numberAny(DDM.byId.get(spec.templateId)), spec.templateId);
  }
  assert.equal(makeBatch(DDM, { ...DM, number: "pl" }, 10, mulberry32(1)).length, 10);
  const ids = new Set(dmBatches({ ...DM, cases: ["Vt"] }, 100).map((s) => s.templateId));
  assert.deepEqual([...ids].sort(), ["dm_buvai", "dm_dirba", "dm_zmoniu"]);
});
test("index without demonstratives still works", () => {
  const d = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });
  assert.deepEqual(d.demonstratives, []);
  assert.deepEqual(makeBatch(d, DM, 10, mulberry32(1)), []);
});

// ---- question templates ----
test("pronoun and demonstrative kinds never use question templates", () => {
  assert.ok(DDM.templates.some(isQuestion));
  assert.ok(!isQuestion(T("dm_laukiu")) && !isQuestion(T("pr_pas")));
  for (const kind of ["pronoun", "demonstrative"]) {
    const settings = { ...DEF, kinds: [kind] };
    let checked = 0;
    for (let seed = 1; checked < 300; seed++) {
      for (const spec of makeBatch(DDM, settings, 10, mulberry32(seed))) {
        assert.ok(!isQuestion(DDM.byId.get(spec.templateId)), `${kind}: ${spec.templateId}`);
        checked++;
      }
    }
  }
  for (const t of DDM.templates.filter(isQuestion)) {
    for (const kind of ["pronoun", "demonstrative", "noun", "combo"]) {
      assert.equal(makeTask(t, kind, DDM, { ...DEF, kinds: [kind] }, mulberry32(1)), null, `${t.id} ${kind}`);
    }
  }
});
test("a place with its own demonstratives list overrides the default", () => {
  const t = { id: "x", lt: "{a} x", ru: "{a:вин}",
              slots: { a: { case: "G", nouns: ["knyga", "dovana"], number: "sg", demonstrative: true,
                            demonstratives: ["kiekvienas"], rule: "r" } } };
  for (let seed = 1; seed < 30; seed++) {
    const spec = makeTask(t, "demonstrative", DDM, { ...DM }, mulberry32(seed));
    assert.equal(spec.fills.a.demId, "dem_kiekvienas");
  }
});

// ---- question kind ----
const Q = { ...DEF, kinds: ["question"] };
const qSpecs = (settings, count) => {
  const specs = [];
  for (let seed = 1; specs.length < count; seed++) specs.push(...makeBatch(DDM, settings, 10, mulberry32(seed)));
  return specs;
};
test("question kind uses only question templates, both task shapes occur", () => {
  const specs = qSpecs(Q, 300);
  for (const spec of specs) {
    assert.equal(spec.kind, "question");
    assert.ok(isQuestion(DDM.byId.get(spec.templateId)), spec.templateId);
  }
  assert.ok(specs.some((s) => s.fills.a?.pronounId || Object.values(s.fills).some((f) => f.pronounId)));
  assert.ok(specs.some((s) => Object.values(s.fills).some((f) => f.demId)));
  for (const spec of specs) {
    const [[name, f]] = Object.entries(spec.fills);
    const key = f.pronounId ? `${spec.templateId}|question|${name}|${name}=${f.pronounId}`
      : `${spec.templateId}|question|${name}|${name}=${f.nounId}/${f.number}/${f.demId}`;
    assert.equal(spec.key, key);
  }
});
test("question kind: kas/niekas pass any number, kiekvienas only in sg templates", () => {
  const settings = { ...Q, number: "pl" };
  const specs = qSpecs(settings, 300);
  const ids = new Set(specs.flatMap((s) => Object.values(s.fills).map((f) => f.pronounId || f.demId)));
  assert.ok(!ids.has("dem_kiekvienas"));
  assert.ok(ids.has("pron_kas") && ids.has("pron_niekas"));
  assert.ok(ids.has("pron_kažkas") && ids.has("pron_viskas"));
  assert.equal(makeBatch(DDM, settings, 10, mulberry32(5)).length, 10);
});
test("question kind with only Vardininkas gives only q_patinka and q_gauna", () => {
  const specs = qSpecs({ ...Q, cases: ["V"] }, 100);
  assert.deepEqual([...new Set(specs.map((s) => s.templateId))].sort(), ["q_gauna", "q_patinka"]);
});
test("pronoun lemma and demonstrative come from the place's lists", () => {
  for (const spec of qSpecs(Q, 300)) {
    const t = DDM.byId.get(spec.templateId);
    const [[name, f]] = Object.entries(spec.fills);
    const slot = t.slots[name];
    if (f.pronounId) assert.ok(slot.pronouns.includes(DDM.byId.get(f.pronounId).lemma), spec.templateId);
    else assert.ok(slot.demonstratives.includes(DDM.byId.get(f.demId).lemma_m), spec.templateId);
  }
});

// ---- naturalness gate: `approved` places and adjective `exclude` (stage 2a) ----
const approvedData = (patch) => {
  const templates = load("templates").map((t) => (patch[t.id]
    ? { ...t, slots: Object.fromEntries(Object.entries(t.slots).map(([k, s]) => [k, { ...s, ...patch[t.id][k] }])) }
    : t));
  return index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"), templates });
};

test("fitsPlace: approved replaces sem", () => {
  const slot = { case: "G", sem: ["object"], number: "any", rule: "r",
                 approved: [{ lemma: "mama", numbers: ["sg", "pl"] }, { lemma: "duktė", numbers: ["sg"] }] };
  const S = { irregular: false };
  assert.ok(fitsPlace(slot, N("mama"), S));
  assert.ok(!fitsPlace(slot, N("knyga"), S));                // in sem, not approved
  assert.ok(!fitsPlace(slot, N("duktė"), S));                // approved, irregular hidden by the flag
  assert.ok(fitsPlace(slot, N("duktė"), { irregular: true }));
  assert.deepEqual(slotNumbers(slot, N("duktė")), ["sg"]);
  assert.deepEqual(slotNumbers(slot, N("knyga")), []);
  assert.deepEqual(slotNumbers({ ...slot, number: "pl" }, N("duktė")), []);
  const num = { case: "K", numeral: true, sem: ["object"], approved: [{ lemma: "mama", numbers: ["sg", "pl"] }] };
  assert.ok(fitsPlace(num, N("mama"), S) && !fitsPlace(num, N("knyga"), S));
});

test("approved places: only approved words in their numbers, in 300 tasks", () => {
  const approved = [{ lemma: "draugas", numbers: ["sg"] }, { lemma: "mama", numbers: ["pl"] },
                    { lemma: "mergaitė", numbers: ["sg", "pl"] }];
  const D2 = approvedData({ padekojau: { a: { approved } },
    einu_su: { a: { approved: [{ lemma: "parkas", numbers: ["sg"] }, { lemma: "mokykla", numbers: ["sg"] }] },
               b: { approved } } });
  const only = { ...D2, templates: D2.templates.filter((t) => ["padekojau", "einu_su"].includes(t.id)) };
  const allowed = new Map([["draugas", ["sg"]], ["mama", ["pl"]], ["mergaitė", ["sg", "pl"]],
                           ["parkas", ["sg"]], ["mokykla", ["sg"]]]);
  let n = 0;
  const seen = new Set();
  for (let seed = 1; n < 300; seed++) {
    for (const spec of makeBatch(only, { ...DEF, irregular: true }, 10, mulberry32(seed))) {
      for (const fill of Object.values(spec.fills)) {
        const noun = D2.byId.get(fill.nounId);
        assert.ok(allowed.has(noun.lemma), noun.lemma);
        assert.ok(allowed.get(noun.lemma).includes(fill.number), `${noun.lemma} ${fill.number}`);
        seen.add(`${noun.lemma}/${fill.number}`);
      }
      n++;
    }
  }
  for (const k of ["draugas/sg", "mama/pl", "mergaitė/sg", "mergaitė/pl", "parkas/sg"]) assert.ok(seen.has(k), k);
});

test("adjectivesFor skips nouns in the adjective's exclude", () => {
  const adjectives = load("adjectives").map((a) => (a.id === "a_medinis" ? { ...a, exclude: ["langas"] } : a));
  const D3 = index({ nouns: load("nouns"), adjectives, templates: load("templates") });
  const forLangas = adjectivesFor(N("langas"), D3, DEF).map((a) => a.id);
  assert.ok(!forLangas.includes("a_medinis") && forLangas.includes("a_geras"));
  assert.ok(adjectivesFor(N("stalas"), D3, DEF).some((a) => a.id === "a_medinis"));
  for (let seed = 1; seed <= 100; seed++) {
    for (const spec of makeBatch(D3, { ...DEF, kinds: ["combo"] }, 10, mulberry32(seed))) {
      for (const f of Object.values(spec.fills)) {
        assert.ok(!(f.adjId === "a_medinis" && f.nounId === "n_langas"));
      }
    }
  }
});

test("an adjective with numbers: ['sg'] never stands with the plural of a noun that has both numbers", () => {
  // a_geras (tags on almost every class) made singular-only: every combo draw that picks it keeps the noun sg;
  // a plural-only noun (pusryčiai: one breakfast) still gets it in its plural; with the number setting "pl" it is chosen
  // only for plural-only nouns.
  const adjectives = load("adjectives").map((a) => (a.id === "a_geras" ? { ...a, numbers: ["sg"] } : a));
  const D4 = index({ nouns: load("nouns"), adjectives, templates: load("templates") });
  assert.ok(!adjectivesFor(N("knyga"), D4, DEF, "pl").some((a) => a.id === "a_geras"));
  assert.ok(adjectivesFor(N("knyga"), D4, DEF, "sg").some((a) => a.id === "a_geras"));
  assert.ok(adjectivesFor(N("knyga"), D4, DEF).some((a) => a.id === "a_geras"));   // no number: tags and exclude only
  assert.ok(adjectivesFor(N("pusryčiai"), D4, DEF, "pl").some((a) => a.id === "a_geras"));
  let geras = 0, plural = 0;
  for (let seed = 1; seed <= 400; seed++) {
    for (const spec of makeBatch(D4, { ...DEF, kinds: ["combo"] }, 10, mulberry32(seed))) {
      for (const f of Object.values(spec.fills)) {
        if (!f.adjId) continue;
        const adj = D4.byId.get(f.adjId);
        assert.ok((adj.numbers ?? ["sg", "pl"]).includes(f.number) || D4.byId.get(f.nounId).number !== "both",
          `${spec.key}`);
        if (f.adjId === "a_geras") geras++;
        if (f.number === "pl") plural++;
      }
    }
  }
  assert.ok(geras > 50 && plural > 300, `geras ${geras}, plural ${plural}`);   // still chosen; other adjectives go pl
  for (let seed = 1; seed <= 100; seed++) {
    for (const spec of makeBatch(D4, { ...DEF, kinds: ["combo"], number: "pl" }, 10, mulberry32(seed))) {
      assert.ok(Object.values(spec.fills).every((f) => (!f.adjId || f.number === "pl")
        && (f.adjId !== "a_geras" || D4.byId.get(f.nounId).number === "pl_only")));
    }
  }
});

test("published singular-only adjectives (vienintelis, antras, ...) keep a two-number noun singular", () => {
  const sgOnly = D.adjectives.filter((a) => a.numbers && !a.numbers.includes("pl")).map((a) => a.id);
  for (const id of ["a_vienintelis", "a_antras", "a_pirmas", "a_paskutinis"]) assert.ok(sgOnly.includes(id), id);
  const seen = new Set();
  let pluralOnly = 0;   // plural-only nouns (metai, atostogos, vestuvės) keep their plural with these adjectives
  for (let seed = 1; seed <= 1500; seed++) {
    for (const spec of makeBatch(D, { ...DEF, kinds: ["combo"] }, 10, mulberry32(seed))) {
      for (const f of Object.values(spec.fills)) {
        if (!sgOnly.includes(f.adjId)) continue;
        const noun = D.byId.get(f.nounId);
        assert.equal(f.number, noun.number === "pl_only" ? "pl" : "sg", spec.key);
        if (noun.number === "pl_only") pluralOnly++;
        seen.add(f.adjId);
      }
    }
  }
  assert.ok(seen.has("a_vienintelis") && seen.has("a_antras"), [...seen].join(","));
  assert.ok(pluralOnly > 0);
});
