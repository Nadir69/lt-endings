"""Demonstratives tas/šis/šitas, koks/kuris/kiekvienas: loading, validation, kaikki comparison (stages B, C)."""
import json
import os

import yaml
from lt_text import strip_accents

CASES = ("V", "K", "N", "G", "Į", "Vt")
LEMMAS = ("tas", "šis", "šitas", "koks", "kuris", "kiekvienas")
_KAIKKI_CASES = {"nominative": "V", "genitive": "K", "dative": "N", "accusative": "G", "instrumental": "Į",
                 "locative": "Vt"}
_KAIKKI_GENDERS = {"masculine": "m", "feminine": "f"}


def load_demonstratives(path):
    """Read demonstratives.yaml; adds `id` = "dem_" + lemma_m and `demonstrative` = True."""
    with open(str(path), encoding="utf-8") as f:
        items = yaml.safe_load(f) or []
    for item in items:
        item["id"] = "dem_%s" % item.get("lemma_m")
        item["demonstrative"] = True
    return items


def _variants(cell):
    if isinstance(cell, str):
        return [cell]
    if isinstance(cell, list) and cell and all(isinstance(v, str) for v in cell):
        return cell
    return None


def validate_demonstratives(items):
    """Problems: missing or extra lemmas, missing source/lemma_f/ru, bad cells, stem_prefix not common to all forms."""
    problems = []
    lemmas = [i.get("lemma_m") for i in items]
    for lemma in LEMMAS:
        if lemma not in lemmas:
            problems.append("нет указательного %s" % lemma)
    for lemma in sorted({l for l in lemmas if lemmas.count(l) > 1 or l not in LEMMAS}, key=str):
        problems.append("лемма %s: повтор или не из набора" % lemma)
    for item in items:
        iid = item.get("id")
        for key in ("lemma_f", "ru", "source"):
            if not item.get(key):
                problems.append("%s: нет %s" % (iid, key))
        forms = item.get("forms") or {}
        strings = []
        if set(forms) != {"m", "f"}:
            problems.append("%s: роды должны быть ровно m f" % iid)
        for g in ("m", "f"):
            if set(forms.get(g) or {}) != {"sg", "pl"}:
                problems.append("%s: у рода %s числа должны быть ровно sg pl" % (iid, g))
                continue
            for n in ("sg", "pl"):
                cells = forms[g][n] or {}
                for case in CASES:
                    variants = _variants(cells.get(case))
                    if cells.get(case) is None:
                        problems.append("%s: нет падежа %s/%s/%s" % (iid, g, n, case))
                    elif variants is None or any(not v.strip() for v in variants):
                        problems.append("%s: пустая или неверная ячейка %s/%s/%s" % (iid, g, n, case))
                    else:
                        strings += variants
                for case in cells:
                    if case not in CASES:
                        problems.append("%s: лишний падеж %s/%s/%s" % (iid, g, n, case))
        if strings and item.get("stem_prefix") != os.path.commonprefix(strings):
            problems.append("%s: stem_prefix %r не общий префикс всех форм (%r)"
                            % (iid, item.get("stem_prefix"), os.path.commonprefix(strings)))
    return problems


def kaikki_demonstrative_forms(dump_path, lemma):
    """{(gender, number, case): [forms]} of the declension table of `lemma` in the kaikki dump.

    The entry is the one with word == lemma and pos pron/det/adj that has the most forms (tas, šis, kuris,
    kiekvienas: pron; šitas: det; koks: adj).
    Cells carry gender, number and case tags; others are dropped. Accents stripped, order kept, duplicates removed.
    """
    best = None
    with open(str(dump_path), encoding="utf-8") as f:
        for line in f:
            if lemma not in line or not ('"pron"' in line or '"det"' in line or '"adj"' in line):
                continue
            d = json.loads(line)
            if d.get("word") != lemma or d.get("pos") not in ("pron", "det", "adj"):
                continue
            if best is None or len(d.get("forms", [])) > len(best.get("forms", [])):
                best = d
    out = {}
    for form in (best or {}).get("forms", []):
        tags = set(form.get("tags", []))
        cases = [_KAIKKI_CASES[t] for t in tags if t in _KAIKKI_CASES]
        genders = [_KAIKKI_GENDERS[t] for t in tags if t in _KAIKKI_GENDERS]
        number = "sg" if "singular" in tags else "pl" if "plural" in tags else None
        if not cases or not genders or number is None:
            continue
        word = strip_accents(form["form"]).strip()
        if word in ("", "-"):
            continue
        cell = out.setdefault((genders[0], number, cases[0]), [])
        if word not in cell:
            cell.append(word)
    return out
