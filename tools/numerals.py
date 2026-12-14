"""Numeral word forms: loading, validation and the stem prefix for ending input (stage 1c, spec 1)."""
import os

import yaml

CASES = ("V", "K", "N", "G", "Į", "Vt")
GENDERS = ("m", "f")
VALUES = tuple(range(1, 20)) + tuple(range(20, 100, 10)) + (100, 1000)


def load_numerals(path):
    """Read numerals.yaml; a missing `f` is a copy of `m`. Adds `id`."""
    with open(str(path), encoding="utf-8") as f:
        items = yaml.safe_load(f) or []
    for item in items:
        forms = item.get("forms") or {}
        if "m" in forms and "f" not in forms:
            forms["f"] = dict(forms["m"])
        item["id"] = "num_%s" % item.get("value")
    return items


def _variants(cell):
    """Variants of a cell: a string or a list of strings; None when the cell is not of that shape."""
    if isinstance(cell, str):
        return [cell]
    if isinstance(cell, list) and cell and all(isinstance(v, str) for v in cell):
        return cell
    return None


def numeral_prefix(forms):
    """Longest common start of all forms of one gender, shortened while some form equals it.

    Unlike nouns, no ending may be empty (keturi -> "ketur", du -> "d", dvi -> "dv").
    """
    words = [w for cell in forms.values() for w in _variants(cell)]
    prefix = os.path.commonprefix(words)
    while prefix and prefix in words:
        prefix = prefix[:-1]
    return prefix


def validate_numerals(items):
    """Problems of the numeral list: missing or repeated values, missing genders, cases, empty or malformed cells."""
    problems = []
    values = [i.get("value") for i in items]
    for v in VALUES:
        if v not in values:
            problems.append("нет числительного %d" % v)
    for v in sorted({v for v in values if values.count(v) > 1 or v not in VALUES}, key=str):
        problems.append("значение %s: повтор или не из набора" % v)
    for item in items:
        iid = item.get("id") or "num_%s" % item.get("value")
        if not item.get("lemma"):
            problems.append("%s: нет lemma" % iid)
        if not item.get("source"):
            problems.append("%s: нет source" % iid)
        for g in GENDERS:
            gforms = (item.get("forms") or {}).get(g)
            if not isinstance(gforms, dict):
                problems.append("%s: нет форм рода %s" % (iid, g))
                continue
            for case in CASES:
                cell = gforms.get(case)
                variants = _variants(cell)
                if cell is None:
                    problems.append("%s: нет падежа %s.%s" % (iid, g, case))
                elif variants is None or any(not v.strip() for v in variants):
                    problems.append("%s: пустая или неверная ячейка %s.%s" % (iid, g, case))
            for case in gforms:
                if case not in CASES:
                    problems.append("%s: неизвестный падеж %s.%s" % (iid, g, case))
    return problems
