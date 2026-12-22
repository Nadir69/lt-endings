// Numeral agreement rules (Lithuanian and Russian) and a balanced number picker. Pure functions.
import { pick } from "./rng.js";

const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);
const TENS = [30, 40, 50, 60, 70, 80, 90];

const ONE_SIMPLE = [1];
const ONE_COMPOSITE = [21, 31, 41, 51, 61, 71, 81, 91];
const FEW_SIMPLE = range(2, 9);
const FEW_COMPOSITE = range(2, 9).flatMap((d) => [20, 30, 40, 50, 60, 70, 80, 90].map((t) => t + d));
const MANY = [...range(10, 20), ...TENS, 100, 1000];

export const VALUES = [...ONE_SIMPLE, ...ONE_COMPOSITE, ...FEW_SIMPLE, ...FEW_COMPOSITE, ...MANY]
  .sort((a, b) => a - b);

export function ruleOf(value) {
  if (value >= 100 || value % 10 === 0 || (value > 10 && value < 20)) return "many";
  return value % 10 === 1 ? "one" : "few";
}

export function numeralParts(value) {
  if (value > 20 && value < 100 && value % 10 !== 0) {
    return { fixed: value - (value % 10), word: value % 10 };
  }
  return { fixed: null, word: value };
}

export function nounTarget(value, caseId) {
  const rule = ruleOf(value);
  if (rule === "many") return { number: "pl", caseId: "K" };
  return { number: rule === "one" ? "sg" : "pl", caseId };
}

export function ruNounCell(value, caseRu, animate) {
  if (value === 1000) return { number: "pl", caseRu: "род" };
  const last = value % 10;
  const teen = value % 100 >= 11 && value % 100 <= 14;
  const one = last === 1 && value % 100 !== 11;
  const twoToFour = last >= 2 && last <= 4 && !teen;
  if (caseRu === "им" || (caseRu === "вин" && !animate)) {
    if (one) return { number: "sg", caseRu };
    if (twoToFour) return { number: "sg", caseRu: "род" };
    return { number: "pl", caseRu: "род" };
  }
  if (caseRu === "вин" && animate) {
    if (one) return { number: "sg", caseRu };
    if (twoToFour && value > 4) return { number: "sg", caseRu: "род" };
    return { number: "pl", caseRu: "род" };
  }
  return { number: one ? "sg" : "pl", caseRu };
}

// The phrase after 2-4 where the noun takes the genitive singular (ruNounCell → sg, род in the nominative or
// accusative): an adjective (also a noun declined like one, «пирожное») takes the genitive plural — «2 чайных ложки»,
// «2 пирожных». sg / pl: the genitive singular / plural of the whole phrase; a word whose two forms end like an
// adjective's takes the plural one. The same rule as tools/russian.py ru_paucal.
const ADJ_GEN_SG = /(ого|его|ой|ей)$/;
const ADJ_GEN_PL = /(ых|их)$/;
export function ruPaucal(sg, pl) {
  const sgWords = sg.split(" ");
  const plWords = pl.split(" ");
  if (sgWords.length !== plWords.length) return sg;   // never in the data: test_russian.py checks every noun
  return sgWords.map((s, i) => (ADJ_GEN_SG.test(s) && ADJ_GEN_PL.test(plWords[i]) ? plWords[i] : s)).join(" ");
}

// Even split across the rules available under max; inside one/few simple vs composite evenly;
// inside many uniformly.
export function pickValue(rng, max = 1000) {
  const ok = (list) => list.filter((v) => v <= max);
  const groups = {
    one: [ok(ONE_SIMPLE), ok(ONE_COMPOSITE)],
    few: [ok(FEW_SIMPLE), ok(FEW_COMPOSITE)],
    many: [ok(MANY)],
  };
  const rules = Object.keys(groups).filter((r) => groups[r].some((g) => g.length));
  const subs = groups[pick(rules, rng)].filter((g) => g.length);
  return pick(pick(subs, rng), rng);
}

export function ruleText(value) {
  const rule = ruleOf(value);
  if (rule === "many") return `${value}: 10–20, десятки, 100, 1000 → Kilmininkas мн. ч.`;
  const word = value % 10;
  const tail = rule === "one" ? "ед. ч., тот же падеж" : "мн. ч., тот же падеж";
  return numeralParts(value).fixed === null
    ? `${value} → ${tail}`
    : `${value}: последнее слово — ${word} → ${tail}`;
}
