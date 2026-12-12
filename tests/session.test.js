import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { index } from "../public/js/fill.js";
import { resolve } from "../public/js/tasks.js";
import { createSession, answerCurrent, next, summary, mistakeSpecs, resumeIndex, restoreSession } from "../public/js/session.js";

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
const D = index({ nouns: load("nouns"), adjectives: load("adjectives"), templates: load("templates") });

const T1 = resolve({ key: "k1", templateId: "padejau_ant", kind: "noun", blanks: ["a", "b"],
  fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } }, D);
const T2 = resolve({ key: "k2", templateId: "miega_po", kind: "noun", blanks: ["b"],
  fills: { a: { nounId: "n_mama", number: "sg" }, b: { nounId: "n_medis", number: "sg" } } }, D);
const TG = resolve({ key: "k3", templateId: "pas", kind: "combo", blanks: ["a"],
  fills: { a: { nounId: "n_mama", number: "sg", adjId: "a_geras" } } }, D);

const WRONG = { mode: "ending", values: ["a", "as"] };
const RIGHT = { mode: "ending", values: ["ą", "o"] };
const RIGHT2 = { mode: "ending", values: ["žiu"] };

test("double answer is ignored", () => {
  const s = createSession([T1, T2]);
  assert.ok(answerCurrent(s, WRONG));
  assert.equal(answerCurrent(s, RIGHT), null);
  next(s); answerCurrent(s, RIGHT2);
  assert.deepEqual(summary(s).score, 1);
  assert.deepEqual(mistakeSpecs(s), [T1.spec]);
});
test("result carries correctness and given string", () => {
  const s = createSession([T1]);
  const r = answerCurrent(s, WRONG);
  assert.equal(r.correct, false);
  assert.deepEqual(r.partsCorrect, [false, false]);
  assert.equal(r.given, "knyga … stalas");
});
test("given for word mode is the chosen forms as they are", () => {
  const s = createSession([T1]);
  const r = answerCurrent(s, { mode: "word", values: ["knyga", "stalas"] });
  assert.equal(r.given, "knyga … stalas");
  assert.deepEqual(r.partsCorrect, [false, false]);
});
test("next reports the end, answer after the end is null", () => {
  const s = createSession([T1, T2]);
  answerCurrent(s, RIGHT);
  assert.equal(next(s), true);
  answerCurrent(s, RIGHT2);
  assert.equal(next(s), false);
  assert.equal(answerCurrent(s, RIGHT2), null);
  assert.deepEqual(summary(s), { score: 2, total: 2, mistakes: [] });
});
test("unanswered tasks are not mistakes but count in total", () => {
  const s = createSession([T1, T2]);
  answerCurrent(s, RIGHT);
  assert.deepEqual(summary(s), { score: 1, total: 2, mistakes: [] });
});
test("summary lists given and expected", () => {
  const s = createSession([TG]);
  answerCurrent(s, { mode: "ending", values: ["a", TG.parts[1].primary.slice(TG.parts[1].prefix.length)] });
  assert.deepEqual(summary(s).mistakes,
    [{ sentence: "Einu pas ___ ___.", given: "gera mamą", expected: "gerą mamą" }]);
});
test("mistakes for two blanks use ellipsis; sentence start capitalized; ending given", () => {
  const s = createSession([T1, T2]);
  answerCurrent(s, WRONG); next(s);
  answerCurrent(s, { mode: "ending", values: ["is"] });
  assert.deepEqual(summary(s).mistakes, [
    { sentence: "Padėjau ___ ant ___.", given: "knyga … stalas", expected: "knygą … stalo" },
    { sentence: "Mama miega po ___.", given: "medis", expected: "medžiu" },
  ]);
});
test("answerCurrent on an empty session returns null", () => {
  assert.equal(answerCurrent(createSession([]), RIGHT), null);
});

test("resumeIndex: first unanswered, or length when all answered", () => {
  assert.equal(resumeIndex([{ correct: true }, null, null]), 1);
  assert.equal(resumeIndex([{ correct: true }, { correct: false }]), 2);
});

test("restoreSession: clamps index; summary correct after resume", () => {
  const tasks = [T1, T2];
  const answers = [{ correct: true, partsCorrect: [true], given: "x" }, { correct: false, partsCorrect: [false], given: "y" }];
  const s = restoreSession(tasks, answers);
  assert.equal(s.index, 1);
  const sum = summary(s);
  assert.equal(sum.score, 1);
  assert.equal(sum.total, 2);
  assert.equal(sum.mistakes.length, 1);
  assert.equal(restoreSession(tasks, [null, null]).index, 0);
});
