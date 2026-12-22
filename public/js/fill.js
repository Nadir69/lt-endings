// Filling sentence templates with words: which nouns fit a slot, which slots become blanks (FR-2).
import { pick } from "./rng.js";
import { pickValue } from "./numerals.js";

export const CASES = ["V", "K", "N", "G", "Į", "Vt"];
export const CASE_NAMES = { V: "Vardininkas", K: "Kilmininkas", N: "Naudininkas", G: "Galininkas",
                            Į: "Įnagininkas", Vt: "Vietininkas" };

const AVAILABLE = { both: ["sg", "pl"], sg_only: ["sg"], pl_only: ["pl"] };

export function index(raw) {
  const byId = new Map();
  const numerals = raw.numerals || [];
  const pronouns = raw.pronouns || [];
  const demonstratives = raw.demonstratives || [];
  for (const item of [...raw.nouns, ...raw.adjectives, ...numerals, ...pronouns, ...demonstratives, ...raw.templates]) {
    byId.set(item.id, item);
  }
  const numeralByValue = new Map(numerals.map((n) => [n.value, n]));
  const pronounByLemma = new Map(pronouns.map((p) => [p.lemma, p]));
  return { nouns: raw.nouns, adjectives: raw.adjectives, templates: raw.templates, numerals, numeralByValue,
           pronouns, pronounByLemma, demonstratives, byId };
}

// The entry {lemma, numbers} of a noun in a place's `approved` list (the generator writes it from
// data-src/naturalness*.yaml: only reviewed natural pairs), or undefined.
const approvedEntry = (slot, noun) => slot.approved.find((a) => a.lemma === noun.lemma);

// Same rule as slot_numbers in tools/templates.py; a place with `approved` keeps only the word's approved numbers.
export function slotNumbers(slot, noun) {
  let available = [...AVAILABLE[noun.number]];
  const countable = noun.countable !== false;
  if (!countable) available = available.filter((n) => n === "sg");
  if (slot.approved) {
    const entry = approvedEntry(slot, noun);
    available = entry ? available.filter((n) => entry.numbers.includes(n)) : [];
  }
  const rule = slot.number;
  if (rule === "sg") return available.filter((n) => n === "sg");
  if (rule === "pl") return available.filter((n) => n === "pl");
  if (rule === "daug") return available.filter((n) => n === (countable ? "pl" : "sg"));
  return available;
}

// Same as eligible_nouns in tools/templates.py (an explicit `nouns` list replaces `sem`, an `approved` list replaces
// both), except irregular words pass when settings.irregular is on.
// One rule for "this noun fits this place" (settings.irregular decides about irregular words).
export function fitsPlace(slot, noun, settings) {
  // A numeral place has no number rule: only countable nouns that have both numbers fit.
  const fits = slot.numeral ? noun.countable !== false && noun.number === "both" : slotNumbers(slot, noun).length > 0;
  const inClass = slot.approved ? approvedEntry(slot, noun) !== undefined
    : slot.nouns ? slot.nouns.includes(noun.lemma) : noun.sem.some((s) => slot.sem.includes(s));
  return fits && inClass
    && !(slot.exclude || []).includes(noun.lemma)
    && (settings.irregular || !noun.irregular);
}
export const fitsNumeralPlace = fitsPlace;

export function eligible(slot, data, settings) {
  return data.nouns.filter((n) => fitsPlace(slot, n, settings));
}

// An adjective's `exclude`: nouns it may not stand with (every tag candidate not approved as natural).
const EXCLUDE = new WeakMap();
const excludes = (adj, noun) => {
  let set = EXCLUDE.get(adj);
  if (!set) EXCLUDE.set(adj, set = new Set(adj.exclude || []));
  return set.has(noun.lemma);
};

// An adjective's `numbers`: the noun numbers it stands with (overrides.adjective_numbers: vienintelis — sg only).
// It binds only a noun with both numbers: a plural-only noun names one thing (pirmieji metai, paskutinės atostogos).
export const adjectiveAllows = (adj, number, noun) => noun.number !== "both"
  || (adj.numbers ?? ["sg", "pl"]).includes(number);

// Adjectives that may stand with the noun; with `number`, only those that allow it.
export function adjectivesFor(noun, data, settings, number) {
  return data.adjectives.filter((a) => (a.tags.includes("any") || a.tags.some((t) => noun.sem.includes(t)))
    && !excludes(a, noun)
    && (settings.irregular || !a.irregular)
    && (number === undefined || adjectiveAllows(a, number, noun)));
}

function specKey(templateId, kind, blanks, fills) {
  // Chosen by the fill's fields, not by the kind: the question kind has both shapes.
  const first = Object.values(fills)[0];
  if (first && first.pronounId !== undefined) {
    const [[name, f]] = Object.entries(fills);
    return `${templateId}|${kind}|${name}|${name}=${f.pronounId}`;
  }
  const slots = Object.entries(fills)
    .map(([name, f]) => `${name}=${f.nounId}/${f.num !== undefined ? "#" + f.num : f.number}${f.adjId ? "/" + f.adjId : ""}${f.demId ? "/" + f.demId : ""}`);
  return `${templateId}|${kind}|${blanks.join(",")}|${slots.join(";")}`;
}

// "numeral" task: one numeral place, a noun that fits it, a number picked by rule balance.
function makeNumeralTask(template, data, settings, rng) {
  const names = Object.keys(template.slots);
  if (names.length !== 1 || template.slots[names[0]].numeral !== true) return null;
  const slot = template.slots[names[0]];
  if (!settings.cases.includes(slot.case)) return null;
  const noun = pick(eligible(slot, data, settings), rng);
  if (!noun) return null;
  const num = pickValue(rng, slot.max ?? 1000);
  const fills = { [names[0]]: { nounId: noun.id, num } };
  return { key: specKey(template.id, "numeral", names, fills), templateId: template.id, kind: "numeral",
           blanks: names, fills };
}

// Number filter for pronouns: sg → aš, tu, jis, ji; pl → mes, jūs, jie, jos; savęs (number null) fits any.
export function pronounFitsNumber(pron, number) {
  return pron.number === null || number === "both" || pron.number === number;
}

// "pronoun" task: the one pronoun place of the template, a pronoun from its list that passes the number filter.
function makePronounTask(template, data, settings, rng, kind = "pronoun") {
  if (!hasPronoun(template) || isQuestion(template) !== (kind === "question")) return null;
  const [[name, slot]] = Object.entries(template.slots);
  if (!settings.cases.includes(slot.case)) return null;
  const pron = pick(slot.pronouns.map((l) => data.pronounByLemma.get(l))
    .filter((p) => p && pronounFitsNumber(p, settings.number)), rng);
  if (!pron) return null;
  const fills = { [name]: { pronounId: pron.id } };
  return { key: specKey(template.id, kind, [name], fills), templateId: template.id, kind,
           blanks: [name], fills };
}

// Words of a "+ noun" place that has no `demonstratives` list (the data also holds koks, kuris, kiekvienas).
export const DEFAULT_DEMONSTRATIVES = ["tas", "šis", "šitas"];

// "demonstrative" task: the one demonstrative + noun place; a noun from its list, a number allowed by the place
// and the number filter, a random demonstrative from the place's list (default tas, šis, šitas).
function makeDemonstrativeTask(template, data, settings, rng, kind = "demonstrative") {
  if (!hasDemonstrative(template) || isQuestion(template) !== (kind === "question")) return null;
  const [[name, slot]] = Object.entries(template.slots);
  if (!settings.cases.includes(slot.case)) return null;
  const allowed = settings.number === "both" ? ["sg", "pl"] : [settings.number];
  const numbersOf = (noun) => slotNumbers(slot, noun).filter((n) => allowed.includes(n));
  const noun = pick(eligible(slot, data, settings).filter((n) => numbersOf(n).length > 0), rng);
  const dem = pick(data.demonstratives.filter((d) => (slot.demonstratives ?? DEFAULT_DEMONSTRATIVES).includes(d.lemma_m)), rng);
  if (!noun || !dem) return null;
  const fills = { [name]: { nounId: noun.id, number: pick(numbersOf(noun), rng), demId: dem.id } };
  return { key: specKey(template.id, kind, [name], fills), templateId: template.id,
           kind, blanks: [name], fills };
}

export function makeTask(template, kind, data, settings, rng) {
  if (kind === "numeral") return makeNumeralTask(template, data, settings, rng);
  if (kind === "pronoun") return makePronounTask(template, data, settings, rng);
  if (kind === "demonstrative") return makeDemonstrativeTask(template, data, settings, rng);
  if (kind === "question") {   // one place: a pronoun (kas, niekas) or a demonstrative + noun (koks, kuris, kiekvienas)
    return hasPronoun(template) ? makePronounTask(template, data, settings, rng, kind)
      : makeDemonstrativeTask(template, data, settings, rng, kind);
  }
  if (hasNumeral(template)) return null;   // numeral places belong to the numeral kind only
  if (hasPronoun(template)) return null;   // pronoun places belong to the pronoun kind only
  if (hasDemonstrative(template)) return null;   // demonstrative places belong to the demonstrative kind only
  const names = Object.keys(template.slots);
  const allowed = settings.number === "both" ? ["sg", "pl"] : [settings.number];
  const blankNumbers = (slot, noun) => slotNumbers(slot, noun).filter((n) => allowed.includes(n));
  // Numbers of a blank with an adjective: those some fitting adjective allows (vienintelis keeps the noun sg).
  const adjNumbers = (slot, noun) => {
    const adjs = adjectivesFor(noun, data, settings);
    return blankNumbers(slot, noun).filter((num) => adjs.some((a) => adjectiveAllows(a, num, noun)));
  };
  const pools = {};
  for (const name of names) pools[name] = eligible(template.slots[name], data, settings);
  // Nouns that can stand in a blank; withAdj keeps only those that have a fitting adjective in an allowed number.
  const blankPool = (name, withAdj = kind === "combo") => {
    const slot = template.slots[name];
    if (!settings.cases.includes(slot.case)) return [];
    return pools[name].filter((n) => (withAdj ? adjNumbers(slot, n) : blankNumbers(slot, n)).length > 0);
  };

  const sets = names.map((n) => [n]).filter((set) => blankPool(set[0]).length > 0);
  if (names.length === 2) {
    if (kind === "noun" && names.every((n) => blankPool(n).length > 0)) sets.push(names);
    // combo, both places: adjective + noun in one place, a plain noun in the other (three words)
    if (kind === "combo" && names.every((n) => blankPool(n, false).length > 0)
        && names.some((n) => blankPool(n, true).length > 0)) sets.push(names);
  }
  const blanks = pick(sets, rng);
  if (!blanks) return null;
  // The one place that gets the adjective.
  const adjSlot = kind === "combo" ? pick(blanks.filter((n) => blankPool(n, true).length > 0), rng) : null;

  const chosen = {};
  const used = new Set();
  const order = [...blanks, ...names.filter((n) => !blanks.includes(n))];
  for (const name of order) {
    const slot = template.slots[name];
    const isBlank = blanks.includes(name);
    const noun = pick((isBlank ? blankPool(name, name === adjSlot) : pools[name]).filter((n) => !used.has(n.id)), rng);
    if (!noun) return null;
    used.add(noun.id);
    const numbers = name === adjSlot ? adjNumbers(slot, noun) : isBlank ? blankNumbers(slot, noun)
      : slotNumbers(slot, noun);
    const fill = { nounId: noun.id, number: pick(numbers, rng) };
    if (name === adjSlot) fill.adjId = pick(adjectivesFor(noun, data, settings, fill.number), rng).id;
    chosen[name] = fill;
  }
  const fills = {};
  for (const name of names) fills[name] = chosen[name];
  return { key: specKey(template.id, kind, blanks, fills), templateId: template.id, kind, blanks, fills };
}

// A template with a numeral place: used only by the numeral kind, never by "noun" / "combo".
export const hasNumeral = (template) => Object.values(template.slots).some((s) => s.numeral === true);
// A template with a pronoun place ({case, pronouns, rule}): used only by the pronoun kind.
export const hasPronoun = (template) => Object.values(template.slots).some((s) => Array.isArray(s.pronouns));
// A template with a demonstrative + noun place ({case, nouns, number, demonstrative: true, rule}).
export const hasDemonstrative = (t) => Object.values(t.slots).some((s) => s.demonstrative === true);
// A template of the question / negative pronoun training (kas, niekas, koks, kuris, kiekvienas): only its own kind takes it.
export const isQuestion = (t) => t.question === true;

export function makeBatch(data, settings, size, rng) {
  const batch = [];
  const seen = new Set();
  const plain = data.templates.filter((t) => !hasNumeral(t) && !hasPronoun(t) && !hasDemonstrative(t));   // other kinds' templates
  const withNumeral = data.templates.filter((t) => hasNumeral(t) && Object.values(t.slots).every((s) => settings.cases.includes(s.case)));
  const withPronoun = data.templates.filter((t) => hasPronoun(t) && !isQuestion(t)
    && Object.values(t.slots).every((s) => settings.cases.includes(s.case)));
  const withDemonstrative = data.templates.filter((t) => hasDemonstrative(t) && !isQuestion(t)
    && Object.values(t.slots).every((s) => settings.cases.includes(s.case)));
  const withQuestion = data.templates.filter((t) => isQuestion(t)
    && Object.values(t.slots).every((s) => settings.cases.includes(s.case)));
  if (!settings.kinds.length) return batch;
  for (let attempt = 0; attempt < 20 * size && batch.length < size; attempt++) {
    const kind = pick(settings.kinds, rng);
    const templates = kind === "numeral" ? withNumeral : kind === "pronoun" ? withPronoun
      : kind === "demonstrative" ? withDemonstrative : kind === "question" ? withQuestion : plain;
    if (!templates.length) continue;
    const spec = makeTask(pick(templates, rng), kind, data, settings, rng);
    if (!spec || seen.has(spec.key)) continue;
    seen.add(spec.key);
    batch.push(spec);
  }
  return batch;
}
