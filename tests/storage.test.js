import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_SETTINGS, loadSettings, saveSettings } from "../public/js/storage.js";

const KEY = "lt-endings:settings";
const fakeStore = (init = {}) => ({
  data: { ...init },
  getItem(k) { return k in this.data ? this.data[k] : null; },
  setItem(k, v) { this.data[k] = String(v); },
});
const DEF = { kinds: ["noun", "combo"], cases: ["V", "K", "N", "G", "Į", "Vt"], number: "both",
              answerMode: "choice", size: 10, irregular: false, showCase: false, showTranslation: false };

test("defaults match the spec", () => {
  assert.deepEqual(DEFAULT_SETTINGS, DEF);
});
test("settings fall back per field", () => {
  const store = fakeStore({ [KEY]: JSON.stringify({ cases: ["K", "Š"], size: 7, kinds: [] }) });
  const s = loadSettings(store);
  assert.deepEqual(s.cases, ["K"]);
  assert.equal(s.size, 10);
  assert.deepEqual(s.kinds, DEFAULT_SETTINGS.kinds);
});
test("broken json gives defaults", () => {
  assert.deepEqual(loadSettings(fakeStore({ [KEY]: "{" })), DEFAULT_SETTINGS);
  assert.deepEqual(loadSettings(fakeStore()), DEFAULT_SETTINGS);
  assert.deepEqual(loadSettings(fakeStore({ [KEY]: "null" })), DEFAULT_SETTINGS);
});
test("old kinds with adj, bad flags and unknown keys", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["adj"], irregular: "yes", showCase: true,
    number: "dual", answerMode: "ending", size: 20, junk: 1 }) }));
  assert.deepEqual(s, { ...DEF, showCase: true, answerMode: "ending", size: 20 });
});
test("valid values are kept", () => {
  const v = { kinds: ["combo"], cases: ["G", "V"], number: "pl", answerMode: "ending", size: 15,
              irregular: true, showCase: true, showTranslation: true };
  assert.deepEqual(loadSettings(fakeStore({ [KEY]: JSON.stringify(v) })), v);
});
test("save then load round trip", () => {
  const store = fakeStore();
  const v = { ...DEF, size: 15, cases: ["K"] };
  saveSettings(v, store);
  assert.deepEqual(JSON.parse(store.data[KEY]), v);
  assert.deepEqual(loadSettings(store), v);
});
test("throwing storage does not throw", () => {
  const bad = { getItem() { throw new Error("denied"); }, setItem() { throw new Error("full"); } };
  assert.deepEqual(loadSettings(bad), DEFAULT_SETTINGS);
  assert.doesNotThrow(() => saveSettings(DEF, bad));
});
test("loaded defaults are not shared with DEFAULT_SETTINGS", () => {
  const s = loadSettings(fakeStore());
  s.cases.push("X");
  assert.deepEqual(DEFAULT_SETTINGS.cases, DEF.cases);
});
test("reading globalThis.localStorage may throw (SecurityError)", () => {
  const orig = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  Object.defineProperty(globalThis, "localStorage", { get() { throw new Error("SecurityError"); }, configurable: true });
  try {
    assert.deepEqual(loadSettings(), DEFAULT_SETTINGS);
    assert.doesNotThrow(() => saveSettings(DEFAULT_SETTINGS));
  } finally {
    if (orig) Object.defineProperty(globalThis, "localStorage", orig);
    else delete globalThis.localStorage;
  }
});
test("duplicate kinds and cases are removed, order kept", () => {
  const s = loadSettings(fakeStore({ [KEY]: JSON.stringify({ kinds: ["combo", "combo", "noun"], cases: ["K", "V", "K"] }) }));
  assert.deepEqual(s.kinds, ["combo", "noun"]);
  assert.deepEqual(s.cases, ["K", "V"]);
});
