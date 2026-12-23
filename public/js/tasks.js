// A task spec turned into what the screen shows: sentence tokens, hints, answer parts, ending options, checking.
import { asList, isAccepted, normalize } from "./answer.js";
import { CASES, CASE_NAMES, fitsNumeralPlace } from "./fill.js";
import { shuffle } from "./rng.js";
import { VALUES, nounTarget, numeralParts, ruNounCell, ruPaucal, ruleOf, ruleText } from "./numerals.js";

const PLACEHOLDER = /\{(\w+)\}/g;
const SLOT_SEP = " … ";
const OTHER = { sg: "pl", pl: "sg", m: "f", f: "m" };

const primary = (cell) => asList(cell)[0];

// The word that agrees with the noun in a combo: an adjective, or a demonstrative (same record shape).
const modifierId = (fill) => fill.adjId ?? fill.demId;

// Russian translation (spec 3.4), the same rule as tools/russian.py render_ru: `{a:вин}` → "(form)",
// `{спит|спят:a}` → by the Russian number of slot a, `{в|на@a}` → second variant if the noun has ru_na.
const RU_TOKEN = /\{([^{}]*)\}/g;
const RU_SLOT = /^([A-Za-z0-9_]+):([^|:@]+)$/;
const RU_LITERAL = /^([A-Za-z0-9_]+)="([^"]*)"$/;   // ready Russian text for a place without ru_forms (kas, niekas)
const RU_CHOICE = /^([^|:@]*(?:\|[^|:@]*)+)([:@])([A-Za-z0-9_]+)$/;

const ruNumber = (fill, noun) => noun.ru_number || fill.number;

// A pronoun place: `дат` → ru_forms, `дат+н` → ru_forms_n (3rd person after a preposition) if present.
function ruPronoun(fill, arg, data) {
  const pron = data.byId.get(fill.pronounId);
  if (!pron.ru_forms) throw new Error(`pronoun ${pron.lemma} has no ru_forms: use a literal {a="…"} token`);
  const [caseRu, mark] = arg.split("+");
  const forms = mark && pron.ru_forms_n ? pron.ru_forms_n : pron.ru_forms;
  return `(${forms[caseRu]})`;
}

function ruPhrase(fill, caseRu, data) {
  if (fill.pronounId !== undefined) return ruPronoun(fill, caseRu, data);
  const noun = data.byId.get(fill.nounId);
  if (fill.num !== undefined) {   // numeral: digits + the noun form by Russian rules
    const cell = ruNounCell(fill.num, caseRu, noun.ru_animate);
    const forms = noun.ru_forms;
    if (cell.number === "sg" && cell.caseRu === "род" && caseRu !== "род") {   // after 2-4: «2 чайных ложки»
      return `(${fill.num} ${ruPaucal(forms.sg.род, forms.pl.род)})`;
    }
    return `(${fill.num} ${forms[cell.number][cell.caseRu]})`;
  }
  const number = ruNumber(fill, noun);
  const words = [noun.ru_forms[number][caseRu]];
  if (modifierId(fill)) {
    let cell = caseRu === "мест" ? "пр" : caseRu;
    if (cell === "вин") cell = noun.ru_animate ? "вин_од" : "вин_неод";
    words.unshift(data.byId.get(modifierId(fill)).ru_forms[number === "pl" ? "pl" : noun.ru_gender][cell]);
  }
  return `(${words.join(" ")})`;
}

function renderRu(template, fills, data) {
  const text = template.ru.replace(RU_TOKEN, (token, body) => {
    const literal = body.match(RU_LITERAL);
    if (literal) return `(${literal[2]})`;
    const slot = body.match(RU_SLOT);
    if (slot) return ruPhrase(fills[slot[1]], slot[2], data);
    const choice = body.match(RU_CHOICE);
    if (!choice) return token;
    const [, variants, kind, name] = choice;
    const [first, second] = variants.split("|");
    const noun = data.byId.get(fills[name].nounId);
    if (kind === ":") return ruNumber(fills[name], noun) === "sg" ? first : second;
    return noun.ru_na ? second : first;
  });
  return euphony(text).replace(/\p{L}/u, (c) => c.toUpperCase());
}

// Preposition euphony, the same rule as tools/russian.py euphony: only a one-letter preposition right before a filled
// word «(…)», its capital kept. с/в → со/во before с, з, ш, ж / в, ф + consonant; с, к, в → со, ко, во before the whole
// words of EUPHONY_WORDS only (the case matters: «ко дню», but «к дням», «в дне», «к дворцу», «с дворцом», «в сон»);
// о → об before а, о, у, э, и, обо before мне, всём, всех, всё. к before к/г + consonant stays («к кровати»).
// с → со also before щ and льв- («со щенком», «со львом»).
const CONSONANTS = "бвгджзйклмнпрстфхцчшщ";
const EUPHONY_GROUP = { с: "сзшж", в: "вф", к: "" };
const EUPHONY_WORDS = {
  к: new Set("дню сну снам двору мне всему всем всей второму второй вторым".split(" ")),
  в: new Set(("сне снах сны дворе дворах двор двора дворы дворце дворцах "
    + "мне всём всей всех всё вторник второй втором второе вторую вторые вторых").split(" ")),
  с: new Set(("сном снами двором дворами мной всем всеми всей всего всех "
    + "второй второго вторым вторыми вторых").split(" ")),
};
const EUPHONY = /(?<![\p{L}\p{N}_-])([сСкКвВоО]) \((\p{L}[\p{L}\p{N}_-]*)/gu;

function euphonic(prep, word) {
  const p = prep.toLowerCase();
  const w = word.toLowerCase();
  if (p === "о") {
    if (["мне", "всём", "всех", "всё"].includes(w)) return "обо";
    return "аоуэи".includes(w[0]) ? "об" : "о";
  }
  if (w.length > 1 && EUPHONY_GROUP[p].includes(w[0]) && CONSONANTS.includes(w[1])) return p + "о";
  if (EUPHONY_WORDS[p].has(w) || (p === "с" && /^(щ|льв)/.test(w))) return p + "о";
  return p;
}

export function euphony(text) {
  return text.replace(EUPHONY, (m, prep, word) => {
    let out = euphonic(prep, word);
    if (prep !== prep.toLowerCase()) out = out[0].toUpperCase() + out.slice(1);
    return `${out} (${word}`;
  });
}

// Words of one slot in sentence order: [adjective, noun] for a combo, [noun] otherwise.
function slotWords(template, name, fill, data) {
  const caseId = template.slots[name].case;
  if (fill.pronounId !== undefined) {
    const pron = data.byId.get(fill.pronounId);
    // the frame shows the nominative; savęs has none and shows its dictionary form (Kilmininkas)
    const vForm = primary(pron.forms.V ?? pron.forms.K);
    return { noun: null, pron, caseId, words: [{ word: pron, isAdj: false, pronoun: true, cell: pron.forms[caseId], vForm }] };
  }
  const noun = data.byId.get(fill.nounId);
  if (fill.num !== undefined) return numeralSlotWords(template.slots[name], fill, noun, data);
  const words = [];
  if (modifierId(fill)) {
    const adj = data.byId.get(modifierId(fill));
    const forms = adj.forms[noun.gender][fill.number];
    words.push({ word: adj, isAdj: true, cell: forms[caseId], vForm: primary(forms.V) });
  }
  words.push({ word: noun, isAdj: false, cell: noun.forms[fill.number][caseId], vForm: primary(noun.forms[fill.number].V) });
  return { noun, caseId, words };
}

// A numeral place: [numeral (its last word only, for a composite), noun in the form the number requires].
// The tens word of a composite (dvidešimt in 22) stays plain text in `fixedText`.
function numeralSlotWords(slot, fill, noun, data) {
  const num = fill.num;
  if (!VALUES.includes(num)) throw new Error(`numeral not supported: ${num}`);
  if (num > (slot.max ?? 1000)) throw new Error(`numeral ${num} is above the place maximum`);
  // the irregular setting is the caller's business: any noun the place can take is fine here
  if (!fitsNumeralPlace(slot, noun, { irregular: true })) throw new Error(`noun ${noun.id} does not fit the place`);
  const { fixed, word } = numeralParts(num);
  const rec = data.numeralByValue.get(word);
  const target = nounTarget(num, slot.case);
  const g = noun.gender;
  const fixedText = fixed === null ? "" : primary(data.numeralByValue.get(fixed).forms.m.V);
  return { noun, caseId: slot.case, num, fixedText, words: [
    { word: rec, isAdj: false, numeral: true, cell: rec.forms[g][slot.case], vForm: primary(rec.forms[g].V) },
    { word: noun, isAdj: false, target, cell: noun.forms[target.number][target.caseId],
      vForm: primary(noun.forms.sg.V) },
  ] };
}

// Words aligned with parts → "w1 w2 … w3": one slot joined by spaces, slots by " … ".
function joinParts(parts, words) {
  const groups = [];
  parts.forEach((p, i) => {
    if (i > 0 && parts[i - 1].slot === p.slot) groups[groups.length - 1].push(words[i]);
    else groups.push([words[i]]);
  });
  return groups.map((g) => g.join(" ")).join(SLOT_SEP);
}

export function resolve(spec, data) {
  const template = data.byId.get(spec.templateId);
  const order = [...template.lt.matchAll(PLACEHOLDER)].map((m) => m[1]);
  const blanks = order.filter((name) => spec.blanks.includes(name));
  const slots = {};
  for (const name of order) slots[name] = slotWords(template, name, spec.fills[name], data);

  const tokens = [];
  const push = (s) => {
    if (!s) return;
    if (typeof tokens[tokens.length - 1] === "string") tokens[tokens.length - 1] += s;
    else tokens.push(s);
  };
  let last = 0;
  for (const m of template.lt.matchAll(PLACEHOLDER)) {
    push(template.lt.slice(last, m.index));
    const name = m[1];
    const fixedText = slots[name].fixedText;
    if (blanks.includes(name)) {
      if (fixedText) push(fixedText + " ");
      tokens.push({ blank: blanks.indexOf(name) });
    } else push([fixedText, ...slots[name].words.map((w) => primary(w.cell))].filter(Boolean).join(" "));
    last = m.index + m[0].length;
  }
  push(template.lt.slice(last));
  if (typeof tokens[0] === "string") tokens[0] = tokens[0][0].toUpperCase() + tokens[0].slice(1);

  const hints = blanks.map((name) => {
    const { noun, caseId, words } = slots[name];
    if (slots[name].pron) return { base: slots[name].pron.lemma, number: null, caseName: CASE_NAMES[caseId] };
    if (slots[name].num !== undefined) {
      return { base: `${slots[name].num} + ${noun.lemma}`, number: null, caseName: CASE_NAMES[caseId] };
    }
    const adj = words.find((w) => w.isAdj);
    const adjBase = adj && primary(adj.word.forms[noun.gender][noun.number === "pl_only" ? "pl" : "sg"].V);
    return { base: adj ? `${adjBase} ${noun.lemma}` : noun.lemma, number: spec.fills[name].number,
             caseName: CASE_NAMES[caseId] };
  });

  const ru = renderRu(template, spec.fills, data);

  const parts = blanks.flatMap((name) => slots[name].words.map((w) => {
    const accepted = asList(w.cell);
    const part = { slot: name, wordId: w.word.id, prefix: w.word.stem_prefix, accepted, primary: accepted[0],
                   vForm: w.vForm };
    if (w.numeral) {
      part.prefix = w.word.stem_prefix[slots[name].noun.gender];
      part.numeral = true;
    }
    if (w.target) part.target = w.target;
    if (w.pronoun) {
      part.prefix = "";     // no common stem: the whole form is typed or picked
      part.pronoun = true;
    }
    return part;
  }));

  return {
    spec,
    tokens,
    hints,
    ru,
    parts,
    rules: blanks.map((name) => template.slots[name].rule),
    nounGenders: blanks.map((name) => (slots[name].noun
      ? { lemma: slots[name].noun.lemma, gender: slots[name].noun.gender } : null)),
    numeralRule: blanks.map((name) => slots[name].num).filter((n) => n !== undefined).map(ruleText)[0] ?? null,
    primaryFull: joinParts(parts, parts.map((p) => p.primary)),
  };
}

// Wrong words for one part in FR-3 priority order: cell distractors, adjective of the other gender,
// other cases of the same number, the same case in the other number. Never a form accepted for the part.
function wrongWords(task, part, data, rng) {
  const template = data.byId.get(task.spec.templateId);
  const fill = task.spec.fills[part.slot];
  const caseId = template.slots[part.slot].case;
  if (fill.num !== undefined) return numeralWrongWords(part, caseId, fill, data, rng);
  if (fill.pronounId !== undefined) return pronounWrongWords(part, caseId, data.byId.get(fill.pronounId), data, rng);
  const number = fill.number;
  const word = data.byId.get(part.wordId);
  const isAdj = part.wordId === modifierId(fill);
  const gender = isAdj ? data.byId.get(fill.nounId).gender : null;
  const forms = isAdj ? word.forms[gender] : word.forms;
  const distractors = (isAdj ? word.distractors?.[gender] : word.distractors) || {};

  const groups = [
    distractors[number]?.[caseId] || [],
    isAdj ? [primary(word.forms[OTHER[gender]][number][caseId])] : [],
    CASES.filter((c) => c !== caseId && forms[number][c] !== undefined).map((c) => primary(forms[number][c])),
    forms[OTHER[number]]?.[caseId] !== undefined ? [primary(forms[OTHER[number]][caseId])] : [],
  ];
  const seen = new Set(part.accepted.map(normalize));
  const out = [];
  for (const w of groups.flatMap((g) => shuffle(g, rng))) {
    const n = normalize(w);
    if (seen.has(n)) continue;
    seen.add(n);
    out.push(w);
  }
  return out;
}

// Numeral task: the numeral gets the other gender and other cases; the noun gets the form of the misapplied
// rule first (spec 3), then its usual distractors, other cases of the required number, the other number.
function numeralWrongWords(part, caseId, fill, data, rng) {
  const word = data.byId.get(part.wordId);
  let groups;
  if (part.numeral) {
    const g = data.byId.get(fill.nounId).gender;
    groups = [[primary(word.forms[OTHER[g]][caseId])],
              CASES.filter((c) => c !== caseId).map((c) => primary(word.forms[g][c]))];
  } else {
    const { number, caseId: target } = part.target;
    const rule = ruleOf(fill.num);
    const misapplied = (rule === "few" ? ["sg"] : rule === "one" ? ["pl"] : ["pl", "sg"])
      .map((n) => primary(word.forms[n][caseId]));
    groups = [misapplied, word.distractors?.[number]?.[target] || [],
              CASES.filter((c) => c !== target).map((c) => primary(word.forms[number][c])),
              [primary(word.forms[OTHER[number]][target])]];
  }
  const seen = new Set(part.accepted.map(normalize));
  const out = [];
  for (const w of groups.flatMap((g) => shuffle(g, rng))) {
    const n = normalize(w);
    if (seen.has(n)) continue;
    seen.add(n);
    out.push(w);
  }
  return out;
}

// Pronoun: first the Kilmininkas ↔ Galininkas pair of the same pronoun (the likeliest confusion), then the same
// case of the other gender (jį ↔ ją), then the other cases; never Vardininkas (it is already in the frame).
// The first two groups are not shuffled behind the third, so the 4-word cut keeps them.
const PAIR = { K: "G", G: "K" };
function pronounWrongWords(part, caseId, pron, data, rng) {
  const other = pron.person === 3
    ? data.pronouns.find((p) => p.person === 3 && p.number === pron.number && p.gender !== pron.gender) : null;
  const groups = [
    PAIR[caseId] && pron.forms[PAIR[caseId]] !== undefined ? [primary(pron.forms[PAIR[caseId]])] : [],
    other ? [primary(other.forms[caseId])] : [],
    shuffle(CASES.filter((c) => c !== "V" && c !== caseId && c !== PAIR[caseId] && pron.forms[c] !== undefined)
      .map((c) => primary(pron.forms[c])), rng),
  ];
  const seen = new Set(part.accepted.map(normalize));
  const out = [];
  for (const w of groups.flat()) {
    const n = normalize(w);
    if (seen.has(n)) continue;
    seen.add(n);
    out.push(w);
  }
  return out;
}

// Whole word forms offered in the dropdown of each part: the correct one plus up to 4 wrong ones (FR-3
// priority); no repeats, sorted alphabetically so position gives no hint. A numeral offers every accepted
// variant (dešimties and the undeclined dešimt): the learner may pick either.
export function formOptions(task, data, rng) {
  return task.parts.map((part) => {
    const wrong = wrongWords(task, part, data, rng).slice(0, 4);
    const seen = new Set();
    const out = [];
    for (const w of [...(part.numeral ? part.accepted : [part.primary]), ...wrong]) {
      const n = normalize(w);
      if (seen.has(n)) continue;
      seen.add(n);
      out.push(w);
    }
    return out.sort((x, y) => x.localeCompare(y, "lt"));
  });
}

// What an untouched picker shows for each part: always the word's Vardininkas (noun in the task's number,
// adjective and numeral in the noun's gender), even when it is the answer — the form must still be picked from
// the list (user's choice 2026-12-18, replaces the "—" of design 7.3.1).
export function placeholderWords(task) {
  return task.parts.map((p) => p.vForm);
}

// Whole words of a response: "word" values are the forms as chosen, "ending" values get the stem prefix.
export function responseWords(task, response) {
  return task.parts.map((p, i) => {
    const v = String(response.values[i] ?? "").trim();
    return response.mode === "word" ? v : p.prefix + v;
  });
}

export function checkAnswer(task, response) {
  const words = responseWords(task, response);
  const partsCorrect = task.parts.map((p, i) => isAccepted(words[i], p.accepted));
  return { correct: partsCorrect.every(Boolean), partsCorrect };
}
