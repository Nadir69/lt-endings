"""Personal pronouns, savęs, kas and niekas: loading, validation, comparison with the kaikki dump (pronouns stage A)."""
import json

import yaml
from lt_text import strip_accents

CASES = ("V", "K", "N", "G", "Į", "Vt")
RU_CASES = ("им", "род", "дат", "вин", "тв", "пр")
RU_CASES_N = ("род", "дат", "вин", "тв", "пр")
LEMMAS = ("aš", "tu", "jis", "ji", "mes", "jūs", "jie", "jos", "savęs", "kas", "niekas", "kažkas", "viskas")
QUESTION = ("kas", "niekas", "kažkas", "viskas")   # no person/number/gender and no Russian forms (the Russian is in the template)
_KAIKKI_CASES = {"nominative": "V", "genitive": "K", "dative": "N", "accusative": "G", "instrumental": "Į",
                 "locative": "Vt"}


def load_pronouns(path):
    """Read pronouns.yaml; adds `id` = "pron_" + lemma."""
    with open(str(path), encoding="utf-8") as f:
        items = yaml.safe_load(f) or []
    for item in items:
        item["id"] = "pron_%s" % item.get("lemma")
    return items


def _variants(cell):
    if isinstance(cell, str):
        return [cell]
    if isinstance(cell, list) and cell and all(isinstance(v, str) for v in cell):
        return cell
    return None


def validate_pronouns(items):
    """Problems: missing or repeated lemmas, bad person/number/gender, missing or malformed cases (savęs has no V)."""
    problems = []
    lemmas = [i.get("lemma") for i in items]
    for lemma in LEMMAS:
        if lemma not in lemmas:
            problems.append("нет местоимения %s" % lemma)
    for lemma in sorted({l for l in lemmas if lemmas.count(l) > 1 or l not in LEMMAS}, key=str):
        problems.append("лемма %s: повтор или не из набора" % lemma)
    for item in items:
        iid = item.get("id")
        reflexive = item.get("lemma") == "savęs"
        question = item.get("lemma") in QUESTION
        impersonal = reflexive or question
        if not item.get("source"):
            problems.append("%s: нет source" % iid)
        if item.get("person") not in ((None,) if impersonal else (1, 2, 3)):
            problems.append("%s: неверный person %r" % (iid, item.get("person")))
        if item.get("number") not in ((None,) if impersonal else ("sg", "pl")):
            problems.append("%s: неверный number %r" % (iid, item.get("number")))
        allowed_gender = ("m", "f") if item.get("person") == 3 else (None,)
        if item.get("gender") not in allowed_gender:
            problems.append("%s: неверный gender %r" % (iid, item.get("gender")))
        forms = item.get("forms") or {}
        needed = CASES[1:] if reflexive else CASES
        for case in needed:
            variants = _variants(forms.get(case))
            if forms.get(case) is None:
                problems.append("%s: нет падежа %s" % (iid, case))
            elif variants is None or any(not v.strip() for v in variants):
                problems.append("%s: пустая или неверная ячейка %s" % (iid, case))
        for case in forms:
            if case not in needed:
                problems.append("%s: лишний падеж %s" % (iid, case))
        if question:
            for key in ("ru_forms", "ru_forms_n"):
                if key in item:
                    problems.append("%s: у kas/niekas/kažkas/viskas нет %s (перевод — в шаблоне)" % (iid, key))
            continue
        ru = item.get("ru_forms") or {}
        ru_needed = RU_CASES[1:] if reflexive else RU_CASES
        if set(ru) != set(ru_needed) or any(not str(v).strip() for v in ru.values()):
            problems.append("%s: ru_forms должны быть ровно %s" % (iid, " ".join(ru_needed)))
        ru_n = item.get("ru_forms_n")
        if item.get("person") == 3:
            if not isinstance(ru_n, dict) or set(ru_n) != set(RU_CASES_N):
                problems.append("%s: ru_forms_n должны быть ровно %s" % (iid, " ".join(RU_CASES_N)))
        elif ru_n is not None:
            problems.append("%s: ru_forms_n бывают только у 3-го лица" % iid)
    return problems


def kaikki_pronoun_forms(dump_path, lemma):
    """{(number|None, case): [forms]} of the declension table of `lemma` (pos pron) in the kaikki dump.

    Personal pronouns: cells tagged singular/plural (the dual has no number tag and is dropped).
    savęs: cells without a number tag get number None; the "-" placeholder is dropped. Accents stripped, order kept.
    kas, niekas, kažkas, viskas: cells tagged singular, like the personal pronouns (the old genitives kieno, niekieno,
    kažkieno are included).
    """
    with open(str(dump_path), encoding="utf-8") as f:
        for line in f:
            if '"pron"' not in line or lemma not in line:
                continue
            d = json.loads(line)
            if d.get("pos") != "pron" or d.get("word") != lemma:
                continue
            reflexive = lemma == "savęs"
            out = {}
            for form in d.get("forms", []):
                if form.get("source") != "declension":
                    continue
                tags = set(form.get("tags", []))
                cases = [_KAIKKI_CASES[t] for t in tags if t in _KAIKKI_CASES]
                if not cases:
                    continue
                number = "sg" if "singular" in tags else "pl" if "plural" in tags else None
                if number is None and not reflexive:
                    continue
                word = strip_accents(form["form"]).strip()
                if word in ("", "-"):
                    continue
                cell = out.setdefault((number, cases[0]), [])
                if word not in cell:
                    cell.append(word)
            return out
    return {}
