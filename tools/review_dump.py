"""Write the naturalness review material: every candidate pair nobody has reviewed yet, as sentences.

One file per template with unreviewed candidates (<template id>.md): every candidate of a gated place in each
number the place allows (a numeral place: with 1, a random 2-9 and the place's max), the other place filled with a
random approved word; and adjectives.md: every unreviewed adjective + noun pair in the nominative singular (plural
for a plural-only noun or a plural-only adjective; a pair the adjective's `numbers` rules out is left out: the app
never makes it).
Sentences are rendered by the app's own code (tools/render_specs.mjs, needs node).

--approved writes every approved combination instead (each approved word in each approved number, same sentences),
for an independent check: the files say nothing about decisions, other lists or reasons.

--lemmas FILE (one lemma per line) keeps only these words: in a template file the word under review is from the
list (the other place is filled as usual); in adjectives.md the noun or the adjective (lemma_m) of a pair is.

Usage (repo root): .venv/bin/python tools/review_dump.py --out DIR [--approved] [--templates id,...] [--lemmas FILE] [--data DIR]
Use --data of an `--all` build (built into a temporary folder) to review the whole dictionary.
"""
import argparse
import copy
import json
import random
import subprocess
import sys
from pathlib import Path

from naturalness import (adj_candidates, approved, candidates, gate_adjectives, gate_templates, is_gated,
                         load_naturalness, template_decisions, text_key, unreviewed)
from templates import load_templates, slot_numbers

ROOT = Path(__file__).resolve().parents[1]
DATA_FILES = ("nouns", "adjectives", "numerals", "pronouns", "demonstratives")


def _ru_gloss(adj):
    """The adjective's Russian as the app renders it: masc. nominative of ru_forms (overrides included)."""
    return adj["ru_forms"]["m"]["им"]


def _primary(cell):
    return cell[0] if isinstance(cell, list) else cell


def _load(data_dir):
    return {name: json.loads((Path(data_dir) / ("%s.json" % name)).read_text(encoding="utf-8"))["items"]
            for name in DATA_FILES}


def numeral_values(slot, rng):
    """1, a random 2-9 (below the max when the max is 9 or less) and the place's max (default 1000)."""
    top = slot.get("max", 1000)
    few = list(range(2, min(9, top) + 1))
    values = [1] + [rng.choice([v for v in few if v != top] or few)] if few else [1]
    return values + ([top] if top not in values else [])


def _other_fill(template, name, used, nouns, approved_by_slot, rng, strict=False):
    """A fill for a place that is not under review: a random approved word, else a random candidate (strict: a
    gated place takes approved words only, None if there is none)."""
    slot = template["slots"][name]
    by_lemma = {n["lemma"]: n for n in nouns}
    pool = [(by_lemma[a["lemma"]], a["numbers"]) for a in approved_by_slot[name] if a["lemma"] not in used]
    if not pool and not (strict and is_gated(slot)):
        pool = [(n, slot_numbers(slot, n)) for n in candidates(slot, nouns) if n["lemma"] not in used]
    if not pool:
        return None
    noun, numbers = rng.choice(pool)
    return {"nounId": noun["id"], "number": rng.choice(numbers)}


def template_specs(template, nouns, nat, rng, which="unreviewed"):
    """[(place, lemma, label, spec)] for every unreviewed (which="approved": approved) candidate of the template's
    gated places."""
    decisions = template_decisions(nat, template) or {}
    approved_by_slot = {name: approved(slot, nouns, decisions.get(name)) if is_gated(slot) else []
                        for name, slot in template["slots"].items()}
    out = []
    for name, slot in template["slots"].items():
        if not is_gated(slot):
            continue
        if which == "approved":
            numbers = {a["lemma"]: a["numbers"] for a in approved_by_slot[name]}
        else:
            numbers = {lemma: None for lemma in unreviewed(slot, nouns, decisions.get(name))}
        for noun in [n for n in candidates(slot, nouns) if n["lemma"] in numbers]:
            if slot.get("numeral") is True:
                variants = [(str(v), {"nounId": noun["id"], "num": v}) for v in numeral_values(slot, rng)]
            else:
                variants = [(x, {"nounId": noun["id"], "number": x})
                            for x in numbers[noun["lemma"]] or slot_numbers(slot, noun)]
            for label, fill in variants:
                fills, ok = {name: fill}, True
                for other in template["slots"]:
                    if other != name:
                        f = _other_fill(template, other, {noun["lemma"]}, nouns, approved_by_slot, rng,
                                        strict=which == "approved")
                        ok = ok and f is not None
                        fills[other] = f
                if ok:
                    out.append((name, noun["lemma"], label, {"templateId": template["id"], "fills": fills}))
    return out


def render(specs, data, templates):
    """[{lt, ru}] for the specs, by the app's code."""
    payload = dict(data, templates=templates, specs=specs)
    res = subprocess.run(["node", str(ROOT / "tools" / "render_specs.mjs")], input=json.dumps(payload),
                         capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def _slot_line(name, slot):
    if slot.get("numeral") is True:
        number = "числительное до %d" % slot.get("max", 1000)
    else:
        number = "число %s" % slot["number"]
    exclude = ", кроме %s" % ", ".join(slot["exclude"]) if slot.get("exclude") else ""
    return "## Место %s: %s, sem: %s%s; %s. %s" % (name, slot["case"], ", ".join(slot["sem"]), exclude, number,
                                                  slot["rule"])


def template_file(template, rows, sentences, nat, which="unreviewed"):
    L = ["# %s: %s" % (template["id"], template["lt"]), "", "Перевод: %s" % template["ru"]]
    if which != "approved":
        L += ["", "Решения: `%s: {text: '%s', <место>: {ok: [...], no: [...], doubt: [...]}}` в "
              "data-src/naturalness*.yaml; `{лемма: sg}` в ok — только это число." % (template["id"],
                                                                                      text_key(template))]
        if template["id"] in nat["templates"] and template_decisions(nat, template) is None:
            L += ["", "Текст шаблона изменился после проверки: прежние решения не действуют."]
    count = "Слов: %d." if which == "approved" else "Непроверенных слов: %d."
    for name, slot in template["slots"].items():
        mine = [(r, s) for r, s in zip(rows, sentences) if r[0] == name]
        if not mine:
            continue
        L += ["", _slot_line(name, slot), "", count % len({r[1] for r, _ in mine}), ""]
        L += ["- %s (%s): %s — %s" % (r[1], r[2], s["lt"], s["ru"]) for r, s in mine]
    return "\n".join(L) + "\n"


def pair_numbers(adj, noun):
    """The numbers the pair can stand in: the noun's own (plural-only; an uncountable noun only in the singular);
    for a noun with both numbers, those the adjective's `numbers` (overrides.adjective_numbers: vienintelis — sg)
    allows ([] if none). A one-number noun keeps its number (pirmieji metai: one year), as in the app."""
    if noun["number"] != "both":
        return ["pl"] if noun["number"] == "pl_only" else ["sg"]
    own = ["sg"] if noun.get("countable") is False else ["sg", "pl"]
    return [n for n in own if n in adj.get("numbers", ("sg", "pl"))]


def _possible(adj, nouns):
    """Tag candidates the adjective can stand with in some number."""
    return [n for n in adj_candidates(adj, nouns) if pair_numbers(adj, n)]


def adjective_pair(adj, noun):
    """'geras gripas — хороший грипп': nominative singular (plural for a plural-only noun or adjective)."""
    number = pair_numbers(adj, noun)[0]
    lt = "%s %s" % (_primary(adj["forms"][noun["gender"]][number]["V"]), _primary(noun["forms"][number]["V"]))
    ru_number = noun.get("ru_number") or number
    ru_adj = adj["ru_forms"]["pl" if ru_number == "pl" else noun["ru_gender"]]["им"]
    return "%s — %s %s" % (lt, ru_adj, noun["ru_forms"][ru_number]["им"])


def _listed(lemmas, adj, noun_lemma):
    """--lemmas: is the noun or the adjective of the pair in the list (None: no list, every pair)."""
    return lemmas is None or noun_lemma in lemmas or adj["lemma_m"] in lemmas


def adjectives_file(adjectives, nouns, nat, lemmas=None):
    by_lemma = {n["lemma"]: n for n in nouns}
    todo = dict(gate_adjectives([dict(a) for a in adjectives], nouns, nat))
    todo = {key: [lemma for lemma in left if pair_numbers(a, by_lemma[lemma]) and _listed(lemmas, a, lemma)]
            for a in adjectives for key, left in [(a["id"], todo.get(a["id"], []))]}
    L = ["# Прилагательное + существительное: непроверенные пары", "",
         "Решения: `adjectives: {<id>: {ok: [...], no: [...], doubt: [...]}}` в data-src/naturalness*.yaml "
         "(леммы существительных). В задание попадает только пара из ok.", ""]
    total = 0
    for a in adjectives:
        if not a.get("tags"):
            continue
        left = todo.get(a["id"], [])
        if lemmas is not None and not left:
            continue
        total += len(left)
        L += ["## %s (%s) — %s, теги: %s; непроверенных %d / %d" % (
            a["lemma_m"], _ru_gloss(a), a["id"], ", ".join(a["tags"]), len(left), len(_possible(a, nouns))), ""]
        L += ["- %s" % adjective_pair(a, by_lemma[lemma]) for lemma in left] or ["нет"]
        L.append("")
    L.insert(2, "Всего непроверенных пар: %d." % total)
    L.insert(3, "")
    return "\n".join(L).rstrip("\n") + "\n"


def approved_adjectives_file(adjectives, nouns, nat, lemmas=None):
    """Every approved adjective + noun pair, nominative singular; nothing about decisions."""
    by_lemma = {n["lemma"]: n for n in nouns}
    gated = [dict(a) for a in adjectives if a.get("tags")]
    gate_adjectives(gated, nouns, nat)
    L = ["# Прилагательное + существительное", ""]
    total = 0
    for a in gated:
        exclude = set(a["exclude"])
        pairs = [n["lemma"] for n in _possible(a, nouns)
                 if n["lemma"] not in exclude and _listed(lemmas, a, n["lemma"])]
        if not pairs:
            continue
        total += len(pairs)
        L += ["## %s (%s) — %s; пар: %d" % (a["lemma_m"], _ru_gloss(a), a["id"], len(pairs)), ""]
        L += ["- %s" % adjective_pair(a, by_lemma[lemma]) for lemma in pairs]
        L.append("")
    L.insert(2, "Всего пар: %d." % total)
    L.insert(3, "")
    return "\n".join(L).rstrip("\n") + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="Write unreviewed naturalness candidates as sentences")
    p.add_argument("--out", required=True, help="folder for the review files (created)")
    p.add_argument("--templates", help="comma-separated template ids (default: all)")
    p.add_argument("--data", default=str(ROOT / "public" / "data"), help="built data folder (nouns.json, ...)")
    p.add_argument("--naturalness", default=str(ROOT / "data-src" / "naturalness.yaml"),
                   help="main decisions file; *.yaml / *.yml in the folder of the same name are added")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--approved", action="store_true",
                   help="write every approved combination instead (for an independent check)")
    p.add_argument("--lemmas", help="file with one lemma per line: only these words")
    a = p.parse_args(argv)

    data = _load(a.data)
    templates = load_templates(ROOT / "data-src" / "templates.yaml")
    nat_path = Path(a.naturalness)
    try:
        nat = load_naturalness(nat_path, nat_path.with_suffix(""), nat_path.parent / "picked")
    except ValueError as e:
        sys.exit("naturalness problems:\n- %s" % e)
    if a.templates:
        wanted = a.templates.split(",")
        unknown = [w for w in wanted if w not in {t["id"] for t in templates}]
        if unknown:
            sys.exit("unknown templates: %s" % ", ".join(unknown))
        chosen = [t for t in templates if t["id"] in wanted]
    else:
        chosen = templates
    lemmas = None
    if a.lemmas:
        lemmas = {line.strip() for line in Path(a.lemmas).read_text(encoding="utf-8").splitlines() if line.strip()}
        unknown = lemmas - {n["lemma"] for n in data["nouns"]} - {x["lemma_m"] for x in data["adjectives"]}
        if unknown:
            print("unknown lemmas: %s" % ", ".join(sorted(unknown)), file=sys.stderr)
    rng = random.Random(a.seed)
    which = "approved" if a.approved else "unreviewed"
    if a.approved:          # only what the build publishes: a gated place with fewer than MIN_WORDS words drops it
        published = {t["id"] for t in gate_templates(copy.deepcopy(chosen), data["nouns"], nat)[0]}
        chosen = [t for t in chosen if t["id"] in published]
    jobs = [(t, template_specs(t, data["nouns"], nat, rng, which)) for t in chosen]
    if lemmas is not None:
        jobs = [(t, [r for r in rows if r[1] in lemmas]) for t, rows in jobs]
    jobs = [(t, rows) for t, rows in jobs if rows]
    sentences = render([spec for _, rows in jobs for *_, spec in rows], data, templates) if jobs else []
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pos = 0
    for t, rows in jobs:
        (out / ("%s.md" % t["id"])).write_text(template_file(t, rows, sentences[pos:pos + len(rows)], nat, which),
                                               encoding="utf-8")
        pos += len(rows)
    adjectives = (approved_adjectives_file if a.approved else adjectives_file)(data["adjectives"], data["nouns"], nat, lemmas)
    (out / "adjectives.md").write_text(adjectives, encoding="utf-8")
    print("templates with %s combinations: %d, sentences: %d, files in %s"
          % (which, len(jobs), len(sentences), out))


if __name__ == "__main__":
    main()
