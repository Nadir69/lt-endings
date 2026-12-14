// Prints "lt — ru" samples of numeral + noun tasks: every numeral template x chosen numbers, a random fitting noun.
// Usage (repo root): node tools/numeral_samples.mjs
import fs from "node:fs";
import { mulberry32, pick } from "../public/js/rng.js";
import { index, eligible, hasNumeral } from "../public/js/fill.js";
import { resolve } from "../public/js/tasks.js";

const load = (name) => JSON.parse(fs.readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), "utf8")).items;
const data = index({ nouns: load("nouns"), adjectives: load("adjectives"), numerals: load("numerals"),
                     templates: load("templates") });
const rng = mulberry32(2026);
const NUMBERS = [1, 2, 5, 11, 21, 22, 30, 100, 1000];

for (const template of data.templates.filter(hasNumeral)) {
  const slot = template.slots.a;
  const nouns = eligible(slot, data, { irregular: true });
  console.log(`\n${template.id}  [${slot.case}, nouns: ${nouns.map((n) => n.lemma).join(" ")}${slot.max ? `, max ${slot.max}` : ""}]`);
  for (const num of NUMBERS.filter((v) => v <= (slot.max ?? 1000))) {
    const noun = pick(nouns, rng);
    const task = resolve({ key: "s", templateId: template.id, kind: "numeral", blanks: ["a"],
                           fills: { a: { nounId: noun.id, num } } }, data);
    const lt = task.tokens.map((t) => (typeof t === "string" ? t : task.primaryFull)).join("");
    console.log(`  ${String(num).padStart(4)}  ${lt} — ${task.ru}`);
  }
}
