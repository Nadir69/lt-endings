// Forms table for a wrong answer: pure data (no DOM). Every form is read from the JSON, nothing is declined here.
import { asList, splitEnding } from "./answer.js";
import { CASES, CASE_NAMES } from "./fill.js";
import { nounTarget } from "./numerals.js";

const NUMBERS = ["sg", "pl"];
const LABELS = { sg: "Vns.", pl: "Dgs." };
const GENDER_LABELS = { m: "Vyr.", f: "Mot." };

const joined = (cell) => asList(cell).join(" / ");

// A numeral place: a table for the numeral and one for the noun, each only if that word was wrong.
function numeralTables(task, slot, blank, partsCorrect, data, noun, num) {
  const template = data.byId.get(task.spec.templateId);
  const slotCase = template.slots[slot].case;
  const out = [];
  const wrongOf = (pred) => task.parts.some((p, i) => p.slot === slot && pred(p) && !partsCorrect[i]);
  const row = (caseId, required, cells) => ({ caseId, caseName: CASE_NAMES[caseId], isTaskCase: caseId === required, cells });
  if (wrongOf((p) => p.numeral)) {
    const part = task.parts.find((p) => p.slot === slot && p.numeral);
    const rec = data.byId.get(part.wordId);
    const caseIds = slotCase === "V" ? ["V"] : ["V", slotCase];
    const same = caseIds.every((c) => joined(rec.forms.m[c]) === joined(rec.forms.f[c]));
    const columns = same ? ["m"] : ["m", "f"];
    const labels = same ? { m: "" } : GENDER_LABELS;
    const rows = caseIds.map((c) => row(c, slotCase, Object.fromEntries(columns.map((g) => [g,
      [{ forms: asList(rec.forms[g][c]).map((f) => splitEnding(f, rec.stem_prefix[g])) }]]))));
    out.push({ blank, title: rec.lemma, columns, labels, rows });
  }
  if (wrongOf((p) => !p.numeral)) {
    const required = nounTarget(num, slotCase).caseId;
    const caseIds = required === "V" ? ["V"] : ["V", required];
    const part = task.parts.find((p) => p.slot === slot && !p.numeral);
    const columns = NUMBERS.filter((n) => noun.forms[n]);
    const rows = caseIds.map((c) => row(c, required, Object.fromEntries(columns.map((n) => [n,
      [{ forms: asList(noun.forms[n][c]).map((f) => splitEnding(f, part.prefix)) }]]))));
    out.push({ blank, title: noun.lemma, columns, labels: LABELS, rows });
  }
  return out;
}

// A pronoun: every case it has, one column, whole words (no stem to split off).
function pronounTable(pron, taskCase, blank) {
  const rows = CASES.filter((c) => pron.forms[c] !== undefined).map((c) => ({
    caseId: c, caseName: CASE_NAMES[c], isTaskCase: c === taskCase,
    cells: { all: [{ forms: asList(pron.forms[c]).map((f) => ({ stem: "", ending: f })) }] },
  }));
  return { blank, title: pron.lemma, columns: ["all"], labels: { all: "" }, rows };
}

// One table per blank where at least one word is wrong, in blank order.
export function paradigmTables(task, partsCorrect, data) {
  const template = data.byId.get(task.spec.templateId);
  const slots = [...new Set(task.parts.map((p) => p.slot))];
  const tables = [];
  slots.forEach((slot, blank) => {
    const own = task.parts.filter((p) => p.slot === slot);
    if (own.every((p) => partsCorrect[task.parts.indexOf(p)])) return;
    const fill = task.spec.fills[slot];
    if (fill.pronounId !== undefined) {
      tables.push(pronounTable(data.byId.get(fill.pronounId), template.slots[slot].case, blank));
      return;
    }
    const noun = data.byId.get(fill.nounId);
    if (fill.num !== undefined) {
      numeralTables(task, slot, blank, partsCorrect, data, noun, fill.num).forEach((t) => tables.push(t));
      return;
    }
    const taskCase = template.slots[slot].case;
    const columns = NUMBERS.filter((n) => noun.forms[n]);
    const caseIds = taskCase === "V" ? ["V"] : ["V", taskCase];
    const rows = caseIds.map((caseId) => {
      const cells = {};
      for (const n of columns) {
        cells[n] = own.map((p) => {
          const word = data.byId.get(p.wordId);
          const forms = word === noun ? word.forms : word.forms[noun.gender];
          return { forms: asList(forms[n][caseId]).map((f) => splitEnding(f, p.prefix)) };
        });
      }
      return { caseId, caseName: CASE_NAMES[caseId], isTaskCase: caseId === taskCase, cells };
    });
    tables.push({ blank, title: task.hints[blank].base, columns, labels: LABELS, rows });
  });
  return tables;
}
