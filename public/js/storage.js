import { CASES, adjectiveAllows, fitsPlace, slotNumbers } from "./fill.js";
import { resolve } from "./tasks.js";

export const SETTINGS_KEY = "lt-endings:settings";

export const DEFAULT_SETTINGS = {
  kinds: ["noun", "combo"], cases: [...CASES], number: "both", answerMode: "choice",
  size: 10, irregular: false, showCase: false, showTranslation: false,
};

const KINDS = ["noun", "combo", "numeral", "pronoun", "demonstrative", "question"];

const subset = (v, allowed) => {
  if (!Array.isArray(v)) return null;
  const out = [...new Set(v)].filter((x) => allowed.includes(x));
  return out.length ? out : null;
};
const oneOf = (v, allowed) => (allowed.includes(v) ? v : null);

export function loadSettings(store) {
  let raw = null;
  try {
    raw = JSON.parse((store ?? globalThis.localStorage).getItem(SETTINGS_KEY));
  } catch (e) {
    raw = null;
  }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) raw = {};
  const D = DEFAULT_SETTINGS;
  const flag = (k) => (typeof raw[k] === "boolean" ? raw[k] : D[k]);
  return {
    kinds: subset(raw.kinds, KINDS) ?? [...D.kinds],
    cases: subset(raw.cases, CASES) ?? [...D.cases],
    number: oneOf(raw.number, ["sg", "pl", "both"]) ?? D.number,
    answerMode: oneOf(raw.answerMode, ["choice", "ending"]) ?? D.answerMode,
    size: oneOf(raw.size, [10, 15, 20]) ?? D.size,
    irregular: flag("irregular"),
    showCase: flag("showCase"),
    showTranslation: flag("showTranslation"),
  };
}

export function saveSettings(settings, store) {
  try {
    (store ?? globalThis.localStorage).setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch (e) {
    // storage unavailable or full: settings simply aren't persisted
  }
}

export const SESSION_KEY = "lt-endings:session";

const isTemplate = (r) => !!r && typeof r.lt === "string" && !!r.slots && typeof r.slots === "object";
const isNoun = (r) => !!r && !!r.forms && typeof r.gender === "string";
const isAdjective = (r) => !!r && !!r.forms && typeof r.lemma_m === "string";
const isDemonstrative = (r) => !!r && !!r.forms && r.demonstrative === true;
const isPronoun = (r) => !!r && !!r.forms && typeof r.lemma === "string" && "person" in r;

// A batch saved before a data update may hold a pair that is no longer approved: a noun outside its place's
// `approved` list (or in a number not approved), an adjective whose `exclude` now has the noun or whose `numbers`
// no longer has the number of a two-number noun.
function pairsApproved(spec, data) {
  const template = data.byId.get(spec.templateId);
  return Object.entries(spec.fills).every(([name, fill]) => {
    if (fill.pronounId !== undefined) return true;
    const slot = template.slots[name];
    const noun = data.byId.get(fill.nounId);
    if (!slot) return false;
    if (slot.approved && !(fill.num !== undefined ? fitsPlace(slot, noun, { irregular: true })
      : slotNumbers(slot, noun).includes(fill.number))) return false;
    if (fill.adjId == null) return true;
    const adj = data.byId.get(fill.adjId);
    return !(adj.exclude || []).includes(noun.lemma) && adjectiveAllows(adj, fill.number, noun);
  });
}

function specResolves(spec, data) {
  try {
    if (!spec || typeof spec !== "object" || !spec.fills || typeof spec.fills !== "object") return false;
    if (!isTemplate(data.byId.get(spec.templateId))) return false;
    for (const fill of Object.values(spec.fills)) {
      if (fill && fill.pronounId !== undefined) {
        if (!isPronoun(data.byId.get(fill.pronounId))) return false;
        continue;
      }
      if (!fill || !isNoun(data.byId.get(fill.nounId))) return false;
      if (fill.demId != null && !isDemonstrative(data.byId.get(fill.demId))) return false;
      if (fill.adjId != null && !isAdjective(data.byId.get(fill.adjId))) return false;
    }
    if (!pairsApproved(spec, data)) return false;
    resolve(spec, data);
    return true;
  } catch (e) {
    return false;
  }
}

const validAnswer = (a) => a === null || (!!a && typeof a === "object" && typeof a.correct === "boolean"
  && Array.isArray(a.partsCorrect) && a.partsCorrect.every((x) => typeof x === "boolean")
  && typeof a.given === "string");

export function clearSession(store) {
  try {
    (store ?? globalThis.localStorage).removeItem(SESSION_KEY);
  } catch (e) {
    // storage unavailable: nothing to clear
  }
}

export function saveSession(session, store) {
  try {
    (store ?? globalThis.localStorage).setItem(SESSION_KEY, JSON.stringify({
      version: 1, specs: session.tasks.map((t) => t.spec), index: session.index, answers: session.answers,
    }));
  } catch (e) {
    // storage unavailable or full: the batch simply isn't resumable
  }
}

// Returns { specs, index, answers } or null; a stale or damaged record is removed.
export function loadSession(data, store) {
  let raw = null;
  try {
    raw = (store ?? globalThis.localStorage).getItem(SESSION_KEY);
  } catch (e) {
    return null;
  }
  if (raw === null || raw === undefined) return null;
  let ok = null;
  try {
    const s = JSON.parse(raw);
    if (s && typeof s === "object" && s.version === 1 && Array.isArray(s.specs) && s.specs.length
        && Array.isArray(s.answers) && s.answers.length === s.specs.length && s.answers.every(validAnswer)
        && s.specs.every((spec) => specResolves(spec, data))) {
      ok = { specs: s.specs, index: Number.isInteger(s.index) ? s.index : 0, answers: s.answers };
    }
  } catch (e) {
    ok = null;
  }
  if (!ok) clearSession(store);
  return ok;
}
