// A task spec turned into what the screen shows: sentence tokens, hints, answer parts, choices, checking.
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
    words.push({ word: adj, isAdj: true, cell: adj.forms[noun.gender][fill.number][caseId] });
  }
  words.push({ word: noun, isAdj: false, cell: noun.forms[fill.number][caseId] });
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
    return { slot: name, wordId: w.word.id, prefix: w.word.stem_prefix, accepted, primary: accepted[0] };
  }));
  const combos = parts.reduce((acc, p) => acc.flatMap((ws) => p.accepted.map((a) => [...ws, a])), [[]]);

  return {
    spec,
    tokens,
    hints,
    ru,
    parts,
    rules: blanks.map((name) => template.slots[name].rule),
    acceptedFull: combos.map((ws) => joinParts(parts, ws)),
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

export function makeChoices(task, data, rng) {
  const correct = task.parts.map((p) => p.primary);
  const pools = task.parts.map((p) => wrongWords(task, p, data, rng));
  const replaced = (i, w) => correct.map((c, j) => (j === i ? w : c));

  // Candidate wrong fillings, best first. With several parts: one option per part where only that word is
  // wrong, then one where every word is wrong, then the rest.
  const candidates = [];
  if (task.parts.length === 1) {
    for (const w of pools[0]) candidates.push([w]);
  } else {
    const depth = Math.max(...pools.map((p) => p.length));
    for (let k = 0; k < depth; k++) {
      const singles = [];
      pools.forEach((pool, i) => { if (k < pool.length) singles.push(replaced(i, pool[k])); });
      candidates.push(...shuffle(singles, rng));
      if (pools.every((pool) => pool.length)) candidates.push(pools.map((pool) => pool[(k + 1) % pool.length]));
    }
  }

  const seen = new Set([normalize(task.primaryFull)]);
  const wrong = [];
  for (const words of candidates) {
    if (wrong.length === 3) break;
    const s = joinParts(task.parts, words);
    if (seen.has(normalize(s)) || isAccepted(s, task.acceptedFull)) continue;
    seen.add(normalize(s));
    wrong.push(s);
  }
  return shuffle([task.primaryFull, ...wrong], rng);
}

// Choice response → one word per part, or null where the word count of a slot does not match.
function choiceWords(task, value) {
  const groups = value.trim().split(/\s*…\s*/).map((g) => g.split(/\s+/));
  const slots = [...new Set(task.parts.map((p) => p.slot))];
  if (groups.length !== slots.length) return task.parts.map(() => null);
  return task.parts.map((p) => {
    const g = groups[slots.indexOf(p.slot)];
    const own = task.parts.filter((q) => q.slot === p.slot);
    return g.length === own.length ? g[own.indexOf(p)] : null;
  });
}

export function checkAnswer(task, response) {
  const partsCorrect = response.mode === "choice"
    ? choiceWords(task, response.value).map((w, i) => w !== null && isAccepted(w, task.parts[i].accepted))
    : task.parts.map((p, i) => isAccepted(p.prefix + String(response.values[i] ?? "").trim(), p.accepted));
  return { correct: partsCorrect.every(Boolean), partsCorrect };
}
