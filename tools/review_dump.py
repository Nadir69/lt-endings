"""Write the naturalness review material: every candidate pair nobody has reviewed yet, as sentences.

One file per template with unreviewed candidates (<template id>.md): every candidate of a gated place in each
number the place allows (a numeral place: with 1, a random 2-9 and the place's max), the other place filled with a
random approved word; and adjectives.md: every unreviewed adjective + noun pair in the nominative singular.
Sentences are rendered by the app's own code (tools/render_specs.mjs, needs node).

Usage (repo root): .venv/bin/python tools/review_dump.py --out DIR [--templates id,...] [--data public/data]
Use --data of an `--all` build (built into a temporary folder) to review the whole dictionary.
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

from naturalness import (adj_candidates, approved, candidates, gate_adjectives, is_gated, load_naturalness,
                         template_decisions, text_key, unreviewed)
from templates import load_templates, slot_numbers

ROOT = Path(__file__).resolve().parents[1]
DATA_FILES = ("nouns", "adjectives", "numerals", "pronouns", "demonstratives")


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


def _other_fill(template, name, used, nouns, approved_by_slot, rng):
    """A fill for a place that is not under review: a random approved word, else a random candidate."""
    slot = template["slots"][name]
    by_lemma = {n["lemma"]: n for n in nouns}
    pool = [(by_lemma[a["lemma"]], a["numbers"]) for a in approved_by_slot[name] if a["lemma"] not in used]
    if not pool:
        pool = [(n, slot_numbers(slot, n)) for n in candidates(slot, nouns) if n["lemma"] not in used]
    if not pool:
        return None
    noun, numbers = rng.choice(pool)
    return {"nounId": noun["id"], "number": rng.choice(numbers)}


def template_specs(template, nouns, nat, rng):
    """[(place, lemma, label, spec)] for every unreviewed candidate of the template's gated places."""
    decisions = template_decisions(nat, template) or {}
    approved_by_slot = {name: approved(slot, nouns, decisions.get(name)) if is_gated(slot) else []
                        for name, slot in template["slots"].items()}
    out = []
    for name, slot in template["slots"].items():
        if not is_gated(slot):
            continue
        todo = set(unreviewed(slot, nouns, decisions.get(name)))
        for noun in [n for n in candidates(slot, nouns) if n["lemma"] in todo]:
            if slot.get("numeral") is True:
                variants = [(str(v), {"nounId": noun["id"], "num": v}) for v in numeral_values(slot, rng)]
            else:
                variants = [(x, {"nounId": noun["id"], "number": x}) for x in slot_numbers(slot, noun)]
            for label, fill in variants:
                fills, ok = {name: fill}, True
                for other in template["slots"]:
                    if other != name:
                        f = _other_fill(template, other, {noun["lemma"]}, nouns, approved_by_slot, rng)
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


def template_file(template, rows, sentences, nat):
    changed = template["id"] in nat["templates"] and template_decisions(nat, template) is None
    L = ["# %s: %s" % (template["id"], template["lt"]), "", "Перевод: %s" % template["ru"], "",
         "Решения: `%s: {text: '%s', <место>: {ok: [...], no: [...], doubt: [...]}}` в data-src/naturalness*.yaml; "
         "`{лемма: sg}` в ok — только это число." % (template["id"], text_key(template))]
    if changed:
        L += ["", "Текст шаблона изменился после проверки: прежние решения не действуют."]
    for name, slot in template["slots"].items():
        mine = [(r, s) for r, s in zip(rows, sentences) if r[0] == name]
        if not mine:
            continue
        L += ["", _slot_line(name, slot), "", "Непроверенных слов: %d." % len({r[1] for r, _ in mine}), ""]
        L += ["- %s (%s): %s — %s" % (r[1], r[2], s["lt"], s["ru"]) for r, s in mine]
    return "\n".join(L) + "\n"


def adjective_pair(adj, noun):
    """'geras gripas — хороший грипп': nominative singular (plural for a plural-only noun)."""
    number = "pl" if noun["number"] == "pl_only" else "sg"
    lt = "%s %s" % (_primary(adj["forms"][noun["gender"]][number]["V"]), _primary(noun["forms"][number]["V"]))
    ru_number = noun.get("ru_number") or number
    ru_adj = adj["ru_forms"]["pl" if ru_number == "pl" else noun["ru_gender"]]["им"]
    return "%s — %s %s" % (lt, ru_adj, noun["ru_forms"][ru_number]["им"])


def adjectives_file(adjectives, nouns, nat):
    by_lemma = {n["lemma"]: n for n in nouns}
    todo = dict(gate_adjectives([dict(a) for a in adjectives], nouns, nat))
    L = ["# Прилагательное + существительное: непроверенные пары", "",
         "Решения: `adjectives: {<id>: {ok: [...], no: [...], doubt: [...]}}` в data-src/naturalness*.yaml "
         "(леммы существительных). В задание попадает только пара из ok.", ""]
    total = 0
    for a in adjectives:
        if not a.get("tags"):
            continue
        left = todo.get(a["id"], [])
        total += len(left)
        L += ["## %s (%s) — %s, теги: %s; непроверенных %d / %d" % (
            a["lemma_m"], a["ru"], a["id"], ", ".join(a["tags"]), len(left), len(adj_candidates(a, nouns))), ""]
        L += ["- %s" % adjective_pair(a, by_lemma[lemma]) for lemma in left] or ["нет"]
        L.append("")
    L.insert(2, "Всего непроверенных пар: %d." % total)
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
    a = p.parse_args(argv)

    data = _load(a.data)
    templates = load_templates(ROOT / "data-src" / "templates.yaml")
    nat_path = Path(a.naturalness)
    nat = load_naturalness(nat_path, nat_path.with_suffix(""))
    if a.templates:
        wanted = a.templates.split(",")
        unknown = [w for w in wanted if w not in {t["id"] for t in templates}]
        if unknown:
            sys.exit("unknown templates: %s" % ", ".join(unknown))
        chosen = [t for t in templates if t["id"] in wanted]
    else:
        chosen = templates
    rng = random.Random(a.seed)
    jobs = [(t, template_specs(t, data["nouns"], nat, rng)) for t in chosen]
    jobs = [(t, rows) for t, rows in jobs if rows]
    sentences = render([spec for _, rows in jobs for *_, spec in rows], data, templates) if jobs else []
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pos = 0
    for t, rows in jobs:
        (out / ("%s.md" % t["id"])).write_text(template_file(t, rows, sentences[pos:pos + len(rows)], nat),
                                               encoding="utf-8")
        pos += len(rows)
    (out / "adjectives.md").write_text(adjectives_file(data["adjectives"], data["nouns"], nat), encoding="utf-8")
    print("templates with unreviewed candidates: %d, sentences: %d, files in %s"
          % (len(jobs), len(sentences), out))


if __name__ == "__main__":
    main()
