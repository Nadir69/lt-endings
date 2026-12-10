// Filling sentence templates with words: which nouns fit a slot, which slots become blanks (FR-2).
import { pick } from "./rng.js";

export const CASES = ["V", "K", "N", "G", "Į", "Vt"];
export const CASE_NAMES = { V: "Vardininkas", K: "Kilmininkas", N: "Naudininkas", G: "Galininkas",
                            Į: "Įnagininkas", Vt: "Vietininkas" };

const AVAILABLE = { both: ["sg", "pl"], sg_only: ["sg"], pl_only: ["pl"] };

export function index(raw) {
  const byId = new Map();
  for (const item of [...raw.nouns, ...raw.adjectives, ...raw.templates]) byId.set(item.id, item);
  return { nouns: raw.nouns, adjectives: raw.adjectives, templates: raw.templates, byId };
}

// Same rule as slot_numbers in tools/templates.py.
export function slotNumbers(slot, noun) {
  let available = [...AVAILABLE[noun.number]];
  const countable = noun.countable !== false;
  if (!countable) available = available.filter((n) => n === "sg");
  const rule = slot.number;
  if (rule === "sg") return available.filter((n) => n === "sg");
  if (rule === "pl") return available.filter((n) => n === "pl");
  if (rule === "daug") return available.filter((n) => n === (countable ? "pl" : "sg"));
  return available;
}

// Same as eligible_nouns in tools/templates.py, except irregular words pass when settings.irregular is on.
export function eligible(slot, data, settings) {
  const exclude = slot.exclude || [];
  return data.nouns.filter((n) => n.sem.some((s) => slot.sem.includes(s))
    && !exclude.includes(n.lemma)
    && (settings.irregular || !n.irregular)
    && slotNumbers(slot, n).length > 0);
}

export function adjectivesFor(noun, data, settings) {
  return data.adjectives.filter((a) => (a.tags.includes("any") || a.tags.some((t) => noun.sem.includes(t)))
    && (settings.irregular || !a.irregular));
}

function specKey(templateId, kind, blanks, fills) {
  const slots = Object.entries(fills)
    .map(([name, f]) => `${name}=${f.nounId}/${f.number}${f.adjId ? "/" + f.adjId : ""}`);
  return `${templateId}|${kind}|${blanks.join(",")}|${slots.join(";")}`;
}

export function makeTask(template, kind, data, settings, rng) {
  const names = Object.keys(template.slots);
  const allowed = settings.number === "both" ? ["sg", "pl"] : [settings.number];
  const blankNumbers = (slot, noun) => slotNumbers(slot, noun).filter((n) => allowed.includes(n));
  const pools = {};
  for (const name of names) pools[name] = eligible(template.slots[name], data, settings);
  const blankPool = (name) => {
    const slot = template.slots[name];
    if (!settings.cases.includes(slot.case)) return [];
    return pools[name].filter((n) => blankNumbers(slot, n).length > 0
      && (kind !== "combo" || adjectivesFor(n, data, settings).length > 0));
  };

  const sets = names.map((n) => [n]);
  if (kind === "noun" && names.length === 2) sets.push(names);
  const blanks = pick(sets.filter((set) => set.every((n) => blankPool(n).length > 0)), rng);
  if (!blanks) return null;

  const chosen = {};
  const used = new Set();
  const order = [...blanks, ...names.filter((n) => !blanks.includes(n))];
  for (const name of order) {
    const slot = template.slots[name];
    const isBlank = blanks.includes(name);
    const noun = pick((isBlank ? blankPool(name) : pools[name]).filter((n) => !used.has(n.id)), rng);
    if (!noun) return null;
    used.add(noun.id);
    const fill = { nounId: noun.id, number: pick(isBlank ? blankNumbers(slot, noun) : slotNumbers(slot, noun), rng) };
    if (isBlank && kind === "combo") fill.adjId = pick(adjectivesFor(noun, data, settings), rng).id;
    chosen[name] = fill;
  }
  const fills = {};
  for (const name of names) fills[name] = chosen[name];
  return { key: specKey(template.id, kind, blanks, fills), templateId: template.id, kind, blanks, fills };
}

export function makeBatch(data, settings, size, rng) {
  const batch = [];
  const seen = new Set();
  if (!settings.kinds.length || !data.templates.length) return batch;
  for (let attempt = 0; attempt < 20 * size && batch.length < size; attempt++) {
    const kind = pick(settings.kinds, rng);
    const spec = makeTask(pick(data.templates, rng), kind, data, settings, rng);
    if (!spec || seen.has(spec.key)) continue;
    seen.add(spec.key);
    batch.push(spec);
  }
  return batch;
}
