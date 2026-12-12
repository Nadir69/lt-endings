// A task spec turned into what the screen shows: sentence tokens, hints, answer parts, ending options, checking.
import { asList, isAccepted, normalize } from "./answer.js";
import { CASES, CASE_NAMES } from "./fill.js";
import { shuffle } from "./rng.js";

const PLACEHOLDER = /\{(\w+)\}/g;
const SLOT_SEP = " … ";
const OTHER = { sg: "pl", pl: "sg", m: "f", f: "m" };

const primary = (cell) => asList(cell)[0];

// Russian translation (spec 3.4), the same rule as tools/russian.py render_ru: `{a:вин}` → "(form)",
// `{спит|спят:a}` → by the Russian number of slot a, `{в|на@a}` → second variant if the noun has ru_na.
const RU_TOKEN = /\{([^{}]*)\}/g;
const RU_SLOT = /^([A-Za-z0-9_]+):([^|:@]+)$/;
const RU_CHOICE = /^([^|:@]*(?:\|[^|:@]*)+)([:@])([A-Za-z0-9_]+)$/;

const ruNumber = (fill, noun) => noun.ru_number || fill.number;

function ruPhrase(fill, caseRu, data) {
  const noun = data.byId.get(fill.nounId);
  const number = ruNumber(fill, noun);
  const words = [noun.ru_forms[number][caseRu]];
  if (fill.adjId) {
    let cell = caseRu === "мест" ? "пр" : caseRu;
    if (cell === "вин") cell = noun.ru_animate ? "вин_од" : "вин_неод";
    words.unshift(data.byId.get(fill.adjId).ru_forms[number === "pl" ? "pl" : noun.ru_gender][cell]);
  }
  return `(${words.join(" ")})`;
}

function renderRu(template, fills, data) {
  const text = template.ru.replace(RU_TOKEN, (token, body) => {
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
  return text.replace(/\p{L}/u, (c) => c.toUpperCase());
}

// Words of one slot in sentence order: [adjective, noun] for a combo, [noun] otherwise.
function slotWords(template, name, fill, data) {
  const noun = data.byId.get(fill.nounId);
  const caseId = template.slots[name].case;
  const words = [];
  if (fill.adjId) {
    const adj = data.byId.get(fill.adjId);
    const forms = adj.forms[noun.gender][fill.number];
    words.push({ word: adj, isAdj: true, cell: forms[caseId], vForm: primary(forms.V) });
  }
  words.push({ word: noun, isAdj: false, cell: noun.forms[fill.number][caseId], vForm: primary(noun.forms[fill.number].V) });
  return { noun, caseId, words };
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
    if (blanks.includes(name)) tokens.push({ blank: blanks.indexOf(name) });
    else push(slots[name].words.map((w) => primary(w.cell)).join(" "));
    last = m.index + m[0].length;
  }
  push(template.lt.slice(last));
  if (typeof tokens[0] === "string") tokens[0] = tokens[0][0].toUpperCase() + tokens[0].slice(1);

  const hints = blanks.map((name) => {
    const { noun, caseId, words } = slots[name];
    const adj = words.find((w) => w.isAdj);
    const adjBase = adj && primary(adj.word.forms[noun.gender][noun.number === "pl_only" ? "pl" : "sg"].V);
    return { base: adj ? `${adjBase} ${noun.lemma}` : noun.lemma, number: spec.fills[name].number,
             caseName: CASE_NAMES[caseId] };
  });

  const ru = renderRu(template, spec.fills, data);

  const parts = blanks.flatMap((name) => slots[name].words.map((w) => {
    const accepted = asList(w.cell);
    return { slot: name, wordId: w.word.id, prefix: w.word.stem_prefix, accepted, primary: accepted[0], vForm: w.vForm };
  }));

  return {
    spec,
    tokens,
    hints,
    ru,
    parts,
    rules: blanks.map((name) => template.slots[name].rule),
    primaryFull: joinParts(parts, parts.map((p) => p.primary)),
  };
}

// Wrong words for one part in FR-3 priority order: cell distractors, adjective of the other gender,
// other cases of the same number, the same case in the other number. Never a form accepted for the part.
function wrongWords(task, part, data, rng) {
  const template = data.byId.get(task.spec.templateId);
  const fill = task.spec.fills[part.slot];
  const caseId = template.slots[part.slot].case;
  const number = fill.number;
  const word = data.byId.get(part.wordId);
  const isAdj = part.wordId === fill.adjId;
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

// Whole word forms offered in the dropdown of each part: the correct one plus up to 4 wrong ones (FR-3
// priority); no repeats, sorted alphabetically so position gives no hint.
export function formOptions(task, data, rng) {
  return task.parts.map((part) => {
    const wrong = wrongWords(task, part, data, rng).slice(0, 4);
    const seen = new Set();
    const out = [];
    for (const w of [part.primary, ...wrong]) {
      const n = normalize(w);
      if (seen.has(n)) continue;
      seen.add(n);
      out.push(w);
    }
    return out.sort((x, y) => x.localeCompare(y, "lt"));
  });
}

// What an untouched dropdown shows for each part: the word's Vardininkas in the task's number, or "—" when that
// form is itself an accepted answer (a Vardininkas task), so the placeholder never gives the answer away.
export function placeholderWords(task) {
  return task.parts.map((p) => (isAccepted(p.vForm, p.accepted) ? "—" : p.vForm));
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
