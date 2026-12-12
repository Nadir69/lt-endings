// Forms table for a wrong answer: pure data (no DOM). Every form is read from the JSON, nothing is declined here.
import { asList, splitEnding } from "./answer.js";
import { CASE_NAMES } from "./fill.js";

const NUMBERS = ["sg", "pl"];

// One table per blank where at least one word is wrong, in blank order.
export function paradigmTables(task, partsCorrect, data) {
  const template = data.byId.get(task.spec.templateId);
  const slots = [...new Set(task.parts.map((p) => p.slot))];
  const tables = [];
  slots.forEach((slot, blank) => {
    const own = task.parts.filter((p) => p.slot === slot);
    if (own.every((p) => partsCorrect[task.parts.indexOf(p)])) return;
    const noun = data.byId.get(task.spec.fills[slot].nounId);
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
    tables.push({ blank, title: task.hints[blank].base, columns, rows });
  });
  return tables;
}
