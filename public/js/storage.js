import { CASES } from "./fill.js";

export const SETTINGS_KEY = "lt-endings:settings";

export const DEFAULT_SETTINGS = {
  kinds: ["noun", "combo"], cases: [...CASES], number: "both", answerMode: "choice",
  size: 10, irregular: false, showCase: false, showTranslation: false,
};

const KINDS = ["noun", "combo"];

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
