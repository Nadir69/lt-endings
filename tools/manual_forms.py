"""Hand-written declension tables (stage 2a, design 5.3): irregular words and words whose forms neither Wiktionary
nor the rules give reliably. Every table is checked cell by cell against a second source (links in `source`).

A noun record: lemma, gender, number, pattern, irregular, forms{sg,pl}{V,K,N,G,Į,Vt}, source, and optionally
countable (default true) and replaces_wiktionary. An adjective record: lemma_m, lemma_f, pattern, irregular,
forms{m,f}{sg,pl}{...}, source, and optionally list_lemma (the word-list lemma when it is not lemma_m: ištekėjusi)
and replaces_wiktionary. Both may have not_distractors: forms the generated distractors would offer but that are
real words (the VDU analyser reads them: kitoki, šaknių); they are never offered. A cell is a string or a list of variants (the first is the main form). No vocative (Š).
"""
import yaml
from patterns import ADJ_ENDINGS, NOUN_ENDINGS, adj_distractors, noun_distractors

CASES6 = ("V", "K", "N", "G", "Į", "Vt")
NUMBERS = {"both": ("sg", "pl"), "sg_only": ("sg",), "pl_only": ("pl",)}
# n_pron / a_pron: pronominal (definite) forms — miegamasis, baigiamasis; a_part: participles (miręs).
NOUN_PATTERNS = set(NOUN_ENDINGS) | {"n_pron"}
ADJ_PATTERNS = set(ADJ_ENDINGS) | {"a_part", "a_pron"}
MIN_SOURCES = 2
RULES_SOURCE = "tools/rules.py"     # the table is by pattern (appendices A, B); the second source is a link


def load_manual_forms(path):
    with open(str(path), encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def is_adj(item):
    return "lemma_m" in item


def list_lemma(item):
    """The word-list lemma the record stands for."""
    return item.get("list_lemma") or (item.get("lemma_m") if is_adj(item) else item.get("lemma"))


def key(item):
    return list_lemma(item), "adj" if is_adj(item) else "noun"


def as_lists(forms):
    """Cells as lists of variants (the shape of the Wiktionary and rule forms)."""
    return {k: ([v] if isinstance(v, str) else list(v)) if not isinstance(v, dict) else as_lists(v)
            for k, v in forms.items()}


def _cell_ok(cell):
    variants = [cell] if isinstance(cell, str) else cell
    return (isinstance(variants, list) and bool(variants)
            and all(isinstance(v, str) and v.strip() and v == v.strip() for v in variants))


def _block_problems(where, block, path):
    if not isinstance(block, dict):
        return ["%s: нет %s" % (where, path)]
    out = []
    for case in CASES6:
        if case not in block or not _cell_ok(block[case]):
            out.append("%s: пустая или неверная клетка %s.%s" % (where, path, case))
    out += ["%s: лишний падеж %s.%s (Š не строится)" % (where, path, c) for c in block if c not in CASES6]
    return out


def _main(cell):
    return cell if isinstance(cell, str) else (cell[0] if cell else None)


def validate_manual_forms(items, noun_lemmas, adj_lemmas, wiktionary=frozenset()):
    """Problems of the records: every cell filled, known pattern/gender/number, at least two source links, the
    lemma in list 01/02, no record for a word with a usable Wiktionary table unless `replaces_wiktionary` says
    what is wrong in it. `wiktionary`: {(lemma, "noun"|"adj")} of the words that have such a table."""
    problems, seen = [], set()
    for item in items:
        k = key(item)
        where = "%s (%s)" % k
        if k in seen:
            problems.append("%s: повтор записи" % where)
        seen.add(k)
        if k[0] not in (adj_lemmas if k[1] == "adj" else noun_lemmas):
            problems.append("%s: леммы %s нет в списке %s" % (where, k[0], "02" if k[1] == "adj" else "01"))
        source = item.get("source") if isinstance(item.get("source"), list) else []
        links = [s for s in source if isinstance(s, str) and s.startswith(("http://", "https://"))]
        valid = links + [s for s in source if s == RULES_SOURCE]
        if not links or len(set(valid)) < MIN_SOURCES or len(valid) != len(source):
            problems.append("%s: source — нужны не меньше %d источников (таблица и второй источник): ссылки или %s, "
                            "хотя бы одна ссылка" % (where, MIN_SOURCES, RULES_SOURCE))
        if not isinstance(item.get("irregular"), bool):
            problems.append("%s: irregular должен быть true или false" % where)
        if k in wiktionary and not str(item.get("replaces_wiktionary") or "").strip():
            problems.append("%s: у слова есть таблица Викисловаря; ручная запись только с replaces_wiktionary "
                            "(что в ней неверно)" % where)
        forms = item.get("forms")
        if not isinstance(forms, dict):
            problems.append("%s: нет forms" % where)
            continue
        if k[1] == "noun":
            if item.get("pattern") not in NOUN_PATTERNS:
                problems.append("%s: неизвестный pattern %r" % (where, item.get("pattern")))
            if item.get("gender") not in ("m", "f"):
                problems.append("%s: неверный gender %r" % (where, item.get("gender")))
            numbers = NUMBERS.get(item.get("number"))
            if numbers is None:
                problems.append("%s: неверный number %r" % (where, item.get("number")))
                continue
            for n in numbers:
                problems += _block_problems(where, forms.get(n), n)
            problems += ["%s: лишнее число %s при number %s" % (where, n, item["number"])
                         for n in forms if n not in numbers]
            first = forms.get(numbers[0])
            if isinstance(first, dict) and _main(first.get("V")) != item.get("lemma"):
                problems.append("%s: V %s.V не равна лемме" % (where, numbers[0]))
        else:
            if item.get("pattern") not in ADJ_PATTERNS:
                problems.append("%s: неизвестный pattern %r" % (where, item.get("pattern")))
            for g in ("m", "f"):
                for n in ("sg", "pl"):
                    problems += _block_problems(where, (forms.get(g) or {}).get(n), "%s.%s" % (g, n))
                sg = (forms.get(g) or {}).get("sg")
                lemma = item.get("lemma_" + g)
                if isinstance(sg, dict) and _main(sg.get("V")) != lemma:
                    problems.append("%s: lemma_%s %r не равна %s.sg.V" % (where, g, lemma, g))
            problems += ["%s: лишний ключ forms.%s" % (where, g) for g in forms if g not in ("m", "f")]
        nd = item.get("not_distractors", [])
        if not isinstance(nd, list) or not all(isinstance(w, str) and w.strip() for w in nd):
            problems.append("%s: not_distractors — список форм" % where)
    return problems


def _short_forms(base, endings, forms):
    """Non-pronominal a_as forms on `base` for each cell of `forms` (miegamojo -> miegamo): the likely error."""
    return {n: {c: [base + endings[n][c]] for c in cells} for n, cells in forms.items()}


def _drop_correct(distractors, correct):
    if isinstance(distractors, list):
        return [d for d in distractors if d not in correct][:2]
    return {k: _drop_correct(v, correct) for k, v in distractors.items()}


def _strings(forms):
    out = set()
    for v in forms.values():
        out |= _strings(v) if isinstance(v, dict) else set(v)
    return out


def _empty(forms):
    return {k: (_empty(v) if isinstance(v, dict) else []) for k, v in forms.items()}


def manual_distractors(item):
    """Distractors shaped like the forms, never a correct form nor one of `not_distractors`; empty cells where the
    pattern gives none. (The build also drops those ispell-lt accepts.)"""
    correct = _strings(as_lists(item["forms"])) | set(item.get("not_distractors") or [])
    return _drop_correct(_generated(item), correct)


def _generated(item):
    forms = as_lists(item["forms"])
    pattern = item["pattern"]
    lemma = list_lemma(item)
    if pattern == "n_uo" and not is_adj(item) and "pl" in forms:
        # šuo, mėnuo: the stem of the other cases (šun-, mėnes-) with hard first-declension endings — the learner
        # error «šuno», «mėneso» (cf. kelo for kelio). Not the -er- pattern (šers, mėnė are not plausible).
        pl_v = forms["pl"]["V"][0]
        base = next(pl_v[:-len(e)] for e in ("iai", "ys", "ai") if pl_v.endswith(e))
        table = {n: dict(NOUN_ENDINGS["n_as"][n], Vt="e" if n == "sg" else NOUN_ENDINGS["n_as"][n]["Vt"])
                 for n in ("sg", "pl")}
        return {n: {c: [base + table[n][c]] for c in cells} for n, cells in forms.items()}
    if pattern in ("n_pron", "a_pron"):
        stem = item.get("lemma_m", lemma)
        base = next(stem[:-len(e)] for e in ("asis", "ysis", "oji") if stem.endswith(e))
        if pattern == "n_pron":
            return _short_forms(base, ADJ_ENDINGS["a_as"][item["gender"]], forms)
        return {g: _short_forms(base, ADJ_ENDINGS["a_as"][g], forms[g]) for g in forms}
    try:
        if is_adj(item):
            lemma_m = item["lemma_m"]
            if lemma_m.endswith("oks") and pattern == "a_as":
                lemma_m = lemma_m[:-1] + "ias"      # kitoks declines like a soft -ias stem: kitokio, kitokiam
            return adj_distractors(lemma_m, pattern, forms)
        return noun_distractors(item["lemma"], pattern, forms)
    except (ValueError, KeyError):
        return _empty(forms)
