// Renders task specs as whole sentences the way the app shows them (tools/review_dump.py calls it).
// stdin: {nouns, adjectives, numerals, pronouns, demonstratives, templates, specs: [{templateId, fills}]}
// stdout: [{lt, ru}] in the order of specs. Every place is filled (no blanks).
import fs from "node:fs";
import { index } from "../public/js/fill.js";
import { resolve } from "../public/js/tasks.js";

const input = JSON.parse(fs.readFileSync(0, "utf8"));
const data = index(input);
const out = input.specs.map((s) => {
  const template = data.byId.get(s.templateId);
  const names = [...template.lt.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).filter((n) => n in s.fills);
  const task = resolve({ key: "r", templateId: s.templateId, kind: "review", blanks: names, fills: s.fills }, data);
  const lt = task.tokens.map((t) => (typeof t === "string" ? t
    : task.parts.filter((p) => p.slot === names[t.blank]).map((p) => p.primary).join(" "))).join("");
  return { lt: lt[0].toUpperCase() + lt.slice(1), ru: task.ru };
});
process.stdout.write(JSON.stringify(out));
