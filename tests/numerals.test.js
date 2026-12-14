import { test } from "node:test";
import assert from "node:assert/strict";
import { VALUES, ruleOf, numeralParts, nounTarget, ruNounCell, pickValue, ruleText } from "../public/js/numerals.js";
import { mulberry32 } from "../public/js/rng.js";

test("ruleOf", () => {
  for (const v of [1, 21, 91]) assert.equal(ruleOf(v), "one");
  for (const v of [2, 9, 22, 99]) assert.equal(ruleOf(v), "few");
  for (const v of [10, 11, 15, 19, 20, 30, 100, 1000]) assert.equal(ruleOf(v), "many");
});

test("numeralParts", () => {
  assert.deepEqual(numeralParts(22), { fixed: 20, word: 2 });
  assert.deepEqual(numeralParts(91), { fixed: 90, word: 1 });
  assert.deepEqual(numeralParts(30), { fixed: null, word: 30 });
  assert.deepEqual(numeralParts(13), { fixed: null, word: 13 });
  assert.deepEqual(numeralParts(1000), { fixed: null, word: 1000 });
  assert.deepEqual(numeralParts(7), { fixed: null, word: 7 });
});

test("nounTarget", () => {
  assert.deepEqual(nounTarget(1, "Į"), { number: "sg", caseId: "Į" });
  assert.deepEqual(nounTarget(22, "Į"), { number: "pl", caseId: "Į" });
  assert.deepEqual(nounTarget(30, "Į"), { number: "pl", caseId: "K" });
  assert.deepEqual(nounTarget(11, "V"), { number: "pl", caseId: "K" });
});

test("ruNounCell inanimate", () => {
  const c = (n, caseRu, caseRuOut) => ({ number: n, caseRu: caseRuOut ?? caseRu });
  assert.deepEqual(ruNounCell(1, "им"), c("sg", "им"));
  assert.deepEqual(ruNounCell(22, "им"), c("sg", "род"));
  assert.deepEqual(ruNounCell(12, "вин"), c("pl", "род"));
  assert.deepEqual(ruNounCell(5, "вин"), c("pl", "род"));
  assert.deepEqual(ruNounCell(1000, "тв"), c("pl", "род"));
  assert.deepEqual(ruNounCell(22, "тв"), c("pl", "тв"));
  assert.deepEqual(ruNounCell(21, "дат"), c("sg", "дат"));
});

test("ruNounCell animate accusative", () => {
  assert.deepEqual(ruNounCell(1, "вин", true), { number: "sg", caseRu: "вин" });
  assert.deepEqual(ruNounCell(11, "вин", true), { number: "pl", caseRu: "род" });
  assert.deepEqual(ruNounCell(2, "вин", true), { number: "pl", caseRu: "род" });
  assert.deepEqual(ruNounCell(22, "вин", true), { number: "sg", caseRu: "род" });
  assert.deepEqual(ruNounCell(5, "вин", true), { number: "pl", caseRu: "род" });
});

test("pickValue balances rules", () => {
  const n = 3000;
  const cnt = { one: 0, few: 0, many: 0 };
  let fewComposite = 0;
  for (let seed = 1; seed <= n; seed++) {
    const v = pickValue(mulberry32(seed));
    assert.ok(VALUES.includes(v), `${v} in VALUES`);
    cnt[ruleOf(v)]++;
    if (ruleOf(v) === "few" && numeralParts(v).fixed !== null) fewComposite++;
  }
  for (const r of Object.keys(cnt)) {
    const share = cnt[r] / n;
    assert.ok(share > 0.28 && share < 0.39, `${r} share ${share}`);
  }
  const fc = fewComposite / cnt.few;
  assert.ok(fc > 0.4 && fc < 0.6, `few composite ${fc}`);
});

test("pickValue respects max", () => {
  const cnt = { one: 0, few: 0, many: 0 };
  const n = 2000;
  for (let seed = 1; seed <= n; seed++) {
    const v = pickValue(mulberry32(seed), 9);
    assert.ok(v >= 1 && v <= 9);
    cnt[ruleOf(v)]++;
  }
  assert.equal(cnt.many, 0);
  assert.ok(Math.abs(cnt.one / n - 0.5) < 0.06, `one ${cnt.one / n}`);
  for (let seed = 1; seed <= 500; seed++) assert.ok(pickValue(mulberry32(seed), 30) <= 30);
});

test("ruleText", () => {
  assert.equal(ruleText(1), "1 → ед. ч., тот же падеж");
  assert.equal(ruleText(21), "21: последнее слово — 1 → ед. ч., тот же падеж");
  assert.equal(ruleText(2), "2 → мн. ч., тот же падеж");
  assert.equal(ruleText(22), "22: последнее слово — 2 → мн. ч., тот же падеж");
  assert.equal(ruleText(30), "30: 10–20, десятки, 100, 1000 → Kilmininkas мн. ч.");
});
