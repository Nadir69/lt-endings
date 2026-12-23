"""List what got worse for the words of an older build: lost words and templates, changed or removed forms, lost
approved pairs. Additions are not listed.

Usage: .venv/bin/python tools/compare_data.py OLD_DIR NEW_DIR   (exit 1 if there is anything to list)
"""
import json
import sys
from pathlib import Path


def _leaves(value, path):
    """(dotted path, value) of every cell; a list of variants is one cell."""
    if not isinstance(value, dict):
        yield path, value
        return
    for key, sub in value.items():
        yield from _leaves(sub, "%s.%s" % (path, key))


def _lost(where, field, old, new):
    gone = [x for x in old if x not in new]
    return ["%s: %s: пропало %s" % (where, field, ", ".join(gone))] if gone else []


def _words(old, new, old_nouns):
    """Lines for the nouns or the adjectives, matched by id."""
    by_id = {w["id"]: w for w in new}
    out = []
    for w in old:
        where = "%s (%s)" % (w.get("lemma") or w["lemma_m"], w["id"])
        now = by_id.get(w["id"])
        if now is None:
            out.append("%s: слово исчезло" % where)
            continue
        for field in ("forms", "ru_forms"):
            cells = dict(_leaves(now.get(field, {}), field))
            out += ["%s: %s: было %s, стало %s" % (where, path, value, cells.get(path, "ничего"))
                    for path, value in _leaves(w.get(field, {}), field) if cells.get(path) != value]
        # the app pairs an adjective with a noun by tags × sem, minus `exclude`
        for field in ("sem", "tags", "numbers"):
            out += _lost(where, field, w.get(field, []), now.get(field, []))
        added = [x for x in now.get("exclude", []) if x in old_nouns and x not in w.get("exclude", [])]
        if added:
            out.append("%s: в exclude добавилось: %s" % (where, ", ".join(added)))
    return out


def _templates(old, new):
    by_id = {t["id"]: t for t in new}
    out = []
    for t in old:
        if t["id"] not in by_id:
            out.append("шаблон %s исчез" % t["id"])
            continue
        for name, slot in t["slots"].items():
            where = "%s, место %s" % (t["id"], name)
            now = by_id[t["id"]]["slots"].get(name, {})
            numbers = {a["lemma"]: a["numbers"] for a in now.get("approved", [])}
            for a in slot.get("approved", []):
                if a["lemma"] not in numbers:
                    out.append("%s: пропала пара с %s" % (where, a["lemma"]))
                else:
                    out += _lost("%s: %s" % (where, a["lemma"]), "numbers", a["numbers"], numbers[a["lemma"]])
            out += ["%s: пропала пара с %s" % (where, x) for x in slot.get("nouns", []) if x not in now.get("nouns", [])]
    return out


def compare(old, new):
    """old, new: {"nouns": [...], "adjectives": [...], "templates": [...]} (the `items` of the built files)."""
    old_nouns = {n["lemma"] for n in old["nouns"]}
    return (_words(old["nouns"], new["nouns"], old_nouns) + _words(old["adjectives"], new["adjectives"], old_nouns)
            + _templates(old["templates"], new["templates"]))


def main(argv=None):
    old_dir, new_dir = argv if argv is not None else sys.argv[1:]
    old, new = ({name: json.loads((Path(d) / ("%s.json" % name)).read_text(encoding="utf-8"))["items"]
                 for name in ("nouns", "adjectives", "templates")} for d in (old_dir, new_dir))
    lines = compare(old, new)
    for line in lines:
        print(line)
    sys.exit(1 if lines else 0)


if __name__ == "__main__":
    main()
