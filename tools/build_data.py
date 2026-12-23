"""Build public/data/{nouns,adjectives,templates,numerals,pronouns}.json and report.md from the kaikki subset and the word lists."""
import argparse
import datetime
import json
import random
import shutil
import sys
from pathlib import Path

import yaml
from kaikki import adj_forms, noun_forms, pick_entry, read_subset
from patterns import adj_distractors, adj_pattern, noun_distractors, noun_pattern, stem_prefix
from numerals import CASES, load_numerals, numeral_prefix, validate_numerals
from demonstratives import load_demonstratives, validate_demonstratives
from pronouns import load_pronouns, validate_pronouns
from spelling import check_spelling
from russian import ADJ_CELLS, RU_CASES, adj_ru, loc2_notes, noun_ru, render_ru, ru_lemma
from templates import (CLASSES, eligible_nouns, fixed_words, has_demonstrative, has_numeral, has_pronoun, is_question,
                       load_templates, lt_sentence, sample_fills, slot_demonstratives, validate_templates)
from rules import CASES6, RuleResult, derive_ne, feminine_lemma, rule_adj, rule_noun, spelling_notes
from manual_forms import as_lists, load_manual_forms, manual_distractors, validate_manual_forms
from naturalness import (doubts, gate_adjectives, gate_templates, load_naturalness, needed_nouns,
                         validate_naturalness)
from wordlists import parse_adjectives, parse_countries, parse_nouns

SOURCE_LABEL = {"wiktionary": "Викисловарь", "rule": "по образцу", "derived": "производное", "manual": "вручную"}
MANUAL_MARKER = "<!-- ручные пометки: генератор сохраняет всё ниже этой строки -->"
WORDLIST_FILES = ("01_nouns.md", "02_adjectives.md", "14_sekmes_a1_phrases.md", "15_countries.md")

# Default `sem` class by word-list section (spec 3.1); other sections give no class.
TOPIC_SEM = {
    "people": ["person"], "family": ["person"], "professions": ["person"],
    "animals": ["animal"], "city": ["place"], "transport": ["transport"], "food": ["food"],
    "clothes": ["clothing"], "body": ["body"], "time": ["time"],
    "countries": ["country"],
}


def sync_wordlists(src_dir, dst_dir):
    """Copy the word-list files; return [(name, source mtime ISO date)]. [] if src_dir is missing."""
    src_dir, dst_dir = Path(src_dir), Path(dst_dir)
    if not src_dir.is_dir():
        return []
    synced = []
    for name in WORDLIST_FILES:
        src = src_dir / name
        shutil.copyfile(str(src), str(dst_dir / name))
        synced.append((name, datetime.date.fromtimestamp(src.stat().st_mtime).isoformat()))
    return synced


def _collapse(forms):
    """Cell with one variant -> string, with several -> list."""
    return {
        key: (value[0] if len(value) == 1 else list(value)) if isinstance(value, list) else _collapse(value)
        for key, value in forms.items()
    }


def _with_manual_ru(ru, lemma, ov):
    """Apply the partial `overrides.ru_forms` of the lemma over the pymorphy3 forms; note it in the problems.

    Returns the set of (key, cell) set by hand.
    """
    manual = (ov.get("ru_forms") or {}).get(lemma) or {}
    cells = []
    for key, part in manual.items():
        for cell, form in part.items():
            ru["ru_forms"].setdefault(key, {})[cell] = form
            cells.append((key, cell))
    if cells:
        ru["problems"].append("формы из overrides.ru_forms: %s" % ", ".join("%s.%s" % c for c in cells))
    return set(cells)


def check_ru_overrides(ov, noun_rows, adj_rows):
    """Problems of ru_forms / ru_na / ru_number / ru_gender / ru_animate in overrides: unknown lemma, cell, number,
    gender or animacy."""
    nouns, adjs = {r.lemma for r in noun_rows}, {r.lemma_m for r in adj_rows}
    problems = []
    for lemma, part in (ov.get("ru_forms") or {}).items():
        if lemma in nouns:
            keys, cells = ("sg", "pl"), RU_CASES
        elif lemma in adjs:
            keys, cells = ("m", "f", "n", "pl"), ADJ_CELLS
        else:
            problems.append("ru_forms: %s нет в списках слов" % lemma)
            continue
        for key, forms in (part or {}).items():
            if key not in keys or not isinstance(forms, dict):
                problems.append("ru_forms: %s: неизвестный ключ %s (нужен один из: %s)" % (lemma, key, " ".join(keys)))
                continue
            problems += ["ru_forms: %s: неизвестная ячейка %s.%s" % (lemma, key, c) for c in forms if c not in cells]
    problems += ["ru_na: %s нет в списке сущ." % lemma for lemma in ov.get("ru_na") or [] if lemma not in nouns]
    for lemma in ov.get("plural_only") or []:
        if lemma not in nouns:
            problems.append("plural_only: %s нет в списке сущ." % lemma)
        elif not lemma.endswith("ys"):
            problems.append("plural_only: %s — нужна лемма на -ys (остальные мн. ч. видны по окончанию)" % lemma)
    for lemma, number in (ov.get("ru_number") or {}).items():
        if lemma not in nouns:
            problems.append("ru_number: %s нет в списке сущ." % lemma)
        if number not in ("sg", "pl"):
            problems.append("ru_number: %s: число %s, нужно sg или pl" % (lemma, number))
    for lemma, gender in (ov.get("ru_gender") or {}).items():
        if lemma not in nouns:
            problems.append("ru_gender: %s нет в списке сущ." % lemma)
        if gender not in ("m", "f", "n"):
            problems.append("ru_gender: %s: род %s, нужно m, f или n" % (lemma, gender))
    for lemma, animate in (ov.get("ru_animate") or {}).items():
        if lemma not in nouns:
            problems.append("ru_animate: %s нет в списке сущ." % lemma)
        if animate not in (True, False):
            problems.append("ru_animate: %s: нужно true или false" % lemma)
    return problems


def check_class_overrides(ov, noun_rows, adj_rows):
    """Problems of sem / adjective_tags / countable / adjective_numbers in overrides: unknown lemma or class, a value
    of the wrong kind."""
    nouns, adjs = {r.lemma for r in noun_rows}, {r.lemma_m for r in adj_rows}
    problems = []
    for key, known, extra in (("sem", nouns, ()), ("adjective_tags", adjs, ("any",))):
        for lemma, classes in (ov.get(key) or {}).items():
            if lemma not in known:
                problems.append("%s: %s нет в списке %s" % (key, lemma, "сущ." if key == "sem" else "прил."))
            if not isinstance(classes, list):
                problems.append("%s: %s — нужен список классов" % (key, lemma))
                continue
            problems += ["%s: %s: неизвестный класс '%s'" % (key, lemma, c) for c in classes
                         if c not in CLASSES and c not in extra]
    for lemma, value in (ov.get("countable") or {}).items():
        if lemma not in nouns:
            problems.append("countable: %s нет в списке сущ." % lemma)
        if value is not False:
            problems.append("countable: %s: только false" % lemma)
    for lemma, number in (ov.get("adjective_numbers") or {}).items():
        if lemma not in adjs:
            problems.append("adjective_numbers: %s нет в списке прил." % lemma)
        if number not in ("sg", "pl"):
            problems.append("adjective_numbers: %s: число %s, нужно sg или pl" % (lemma, number))
    return problems


def _noun_record(row, forms, pattern, gender, number, countable, lemma, ov, source, irregular=False,
                 distractors=None):
    sem = (ov.get("sem") or {}).get(row.lemma)
    if sem is None:
        sem = TOPIC_SEM.get(row.topic, [])
    countable = (ov.get("countable") or {}).get(row.lemma, countable)
    ru = noun_ru(ru_lemma(row.ru))
    ru["problems"] += loc2_notes(ru["ru_forms"], skip=_with_manual_ru(ru, row.lemma, ov))
    ru_gender = (ov.get("ru_gender") or {}).get(row.lemma)
    if ru_gender is not None:           # common gender («коллега» for kolegė) or forms of another word in ru_forms
        ru["ru_gender"] = ru_gender
        ru["problems"].append("род из overrides.ru_gender: %s" % ru_gender)
    ru_animate = (ov.get("ru_animate") or {}).get(row.lemma)
    if ru_animate is not None:          # a gloss pymorphy3 does not parse as a noun («люди», «больной»)
        ru["ru_animate"] = ru_animate
        ru["problems"].append("одушевлённость из overrides.ru_animate: %s" % ru_animate)
    return {
        "id": "n_" + row.lemma,
        "lemma": row.lemma,
        "ru": row.ru,
        "gender": gender,
        "pattern": pattern,
        "number": number,
        "countable": countable,
        "irregular": irregular or row.lemma in (ov.get("irregular") or []),
        "topic": row.topic,
        "sem": list(sem),
        "source": source,
        "stem_prefix": stem_prefix(forms),
        "forms": _collapse(forms),
        "distractors": noun_distractors(lemma, pattern, forms) if distractors is None else distractors,
        "ru_forms": ru["ru_forms"],
        "ru_gender": ru["ru_gender"],
        "ru_animate": ru["ru_animate"],
        "ru_number": (ov.get("ru_number") or {}).get(row.lemma),
        "ru_na": row.lemma in (ov.get("ru_na") or []),
        "ru_problems": ru["problems"],        # for the report; main() removes it before writing JSON
    }


def build_noun(row, entry, ov):
    nf = noun_forms(entry)
    pattern = noun_pattern(nf.forms)
    lemma = nf.forms["sg"]["V"][0] if "sg" in nf.forms else row.lemma
    return _noun_record(row, nf.forms, pattern, nf.gender, nf.number, nf.countable, lemma, ov, "wiktionary")


def build_rule_noun(row, result, ov, source="rule"):
    """Record of a noun whose forms come from `rules.rule_noun` (no vocative)."""
    return _noun_record(row, result.forms, result.pattern, result.gender, result.number, result.number != "sg_only",
                        row.lemma, ov, source)


def _adj_record(row, forms, pattern, ov, source, irregular=False, distractors=None):
    ru = adj_ru(ru_lemma(row.ru))
    _with_manual_ru(ru, row.lemma_m, ov)
    return {
        "id": "a_" + row.lemma_m,                     # the word-list lemma (a_ištekėjusi)
        "lemma_m": forms["m"]["sg"]["V"][0] if source == "manual" else row.lemma_m,
        "lemma_f": forms["f"]["sg"]["V"][0],
        "ru": row.ru,
        "pattern": pattern,
        "irregular": irregular or row.lemma_m in (ov.get("irregular") or []),
        "tags": list((ov.get("adjective_tags") or {}).get(row.lemma_m, [])),
        # the noun numbers the adjective stands with (overrides.adjective_numbers: vienintelis «единственный» — sg)
        "numbers": [n for n in ("sg", "pl") if (ov.get("adjective_numbers") or {}).get(row.lemma_m, n) == n],
        "source": source,
        "stem_prefix": stem_prefix(forms),
        "forms": _collapse(forms),
        "distractors": adj_distractors(row.lemma_m, pattern, forms) if distractors is None else distractors,
        "ru_forms": ru["ru_forms"],
        "ru_problems": ru["problems"],        # for the report; main() removes it before writing JSON
    }


def build_adj(row, entry, ov):
    af = adj_forms(entry)
    return _adj_record(row, af.forms, adj_pattern(row.lemma_m, af.template), ov, "wiktionary")


def build_rule_adj(row, result, ov, source="rule"):
    """Record of an adjective whose forms come from `rules.rule_adj` or `rules.derive_ne` (no vocative)."""
    return _adj_record(row, result.forms, result.pattern, ov, source)


def build_manual(pos, row, item, ov):
    """Record of a word from `data-src/manual_forms.yaml` (no vocative)."""
    forms = as_lists(item["forms"])
    if pos == "noun":
        return _noun_record(row, forms, item["pattern"], item["gender"], item["number"], item.get("countable", True),
                            row.lemma, ov, "manual", item["irregular"], manual_distractors(item))
    return _adj_record(row, forms, item["pattern"], ov, "manual", item["irregular"], manual_distractors(item))


def check_manual_distractors(records, dict_base):
    """Drop the distractors of manual records that are real words: ispell-lt accepts them (pamota, žmonos, miegamo).
    Without a dictionary nothing is checked, so none are offered. Returns [(lemma, [dropped])]."""
    def strings(d):
        return [w for v in d.values() for w in (strings(v) if isinstance(v, dict) else v)]
    words = sorted({w for rec in records for w in strings(rec["distractors"])})
    accepted = set(words) - check_spelling(words, dict_base) if dict_base is not None and words else set(words)

    def keep(d):
        return {k: keep(v) if isinstance(v, dict) else [w for w in v if w not in accepted] for k, v in d.items()}
    dropped = []
    for rec in records:
        gone = sorted(set(strings(rec["distractors"])) & accepted)
        rec["distractors"] = keep(rec["distractors"])
        if gone and dict_base is not None:
            dropped.append((rec["id"].split("_", 1)[1], gone))
    return dropped


def wiktionary_vs_rule(words, dict_base):
    """Cells where a Wiktionary form is rejected by ispell-lt while the rule form of the cell is accepted and differs.

    `words`: {key: (Wiktionary forms, RuleResult or None)}. Returns {key: [(cell, Wiktionary form, rule form)]};
    keys without such cells are absent. One Hunspell run for all words; Š is not compared (rules do not build it).
    """
    pairs = {}
    for k, (forms, result) in words.items():
        if result is None:
            continue
        rule_cells = dict(_cells(result.forms))
        pairs[k] = [(path, vs, rule_cells[path][0]) for path, vs in _cells(forms)
                    if path[-1] in CASES6 and rule_cells.get(path)]
    strings = sorted({w for cells in pairs.values() for _, vs, r in cells for w in vs + [r]})
    bad = check_spelling(strings, dict_base) if strings else set()
    out = {}
    for k, cells in pairs.items():
        found = [("/".join(path), v, r) for path, vs, r in cells for v in vs if v in bad and r not in bad and r != v]
        if found:
            out[k] = found
    return out


def _blank_cells(forms):
    """True if a cell of a Wiktionary table has no form (vyresnis: every cell is «—»)."""
    return any(not vs or not any(ch.isalpha() for v in vs for ch in v) for _, vs in _cells(forms))


def _usable_table(entries, pos):
    """Wiktionary forms (NounForms / AdjForms) of a supported, non-blank table, else None."""
    entry = pick_entry(entries)[0]
    if entry is None:
        return None
    try:
        forms = noun_forms(entry) if pos == "noun" else adj_forms(entry)
    except Exception:
        return None
    return None if _blank_cells(forms.forms) else forms


REASON_IRREGULAR = "нерегулярное слово: формы вручную (п. 5.3)"
REASON_UNSUPPORTED = "тип не поддержан правилами: -uo, -er-, причастия, местоименные формы, несклоняемые"
REASON_NO_ISPELL = "ispell-lt не запускался: нет --hunspell-dict, формы по образцу не подтверждены"


def rule_candidate(pos, row, ov, subset):
    """Forms by rule for a word without a usable Wiktionary table: (source, RuleResult, reasons to defer).

    source is "rule" or "derived" (ne- + a base with a Wiktionary table); RuleResult is None when no table can be
    proposed. ispell-lt is checked later for all candidates at once.
    """
    lemma = row[0]
    if lemma in (ov.get("irregular") or []):
        return "rule", None, [REASON_IRREGULAR]
    if pos == "noun":
        result = rule_noun(lemma, row.ru, ov)
        source = "rule"
        if result is not None and row.topic == "countries":
            result = result._replace(forms={"sg": result.forms["sg"]}, number="sg_only")
    else:
        result, source = None, "rule"
        base = lemma[2:] if lemma.startswith("ne") else None
        base_forms = _usable_table(subset.get((base, "adj"), []), "adj") if base else None
        if base_forms is not None and adj_pattern(base, base_forms.template) != "a_part":
            forms = derive_ne(lemma, base, base_forms.forms)
            result = RuleResult(forms, adj_pattern(base, base_forms.template), None, "both", [])
            source = "derived"
        else:
            lemma_f = feminine_lemma(lemma, row.f_suffix)
            result = rule_adj(lemma, lemma_f, ov) if lemma_f else None
    if result is None:
        return source, None, [REASON_UNSUPPORTED]
    return source, result, list(result.notes)


def check_duplicates(rows):
    seen, dups = set(), []
    for r in rows:
        if r[0] in seen:
            dups.append(r[0])
        seen.add(r[0])
    if dups:
        raise ValueError("duplicate lemmas in word lists: %s" % ", ".join(sorted(set(dups))))


def _cells(forms, prefix=()):
    """Yield (cell path, variants) for every cell of a forms dict."""
    for key, value in forms.items():
        if isinstance(value, list):
            yield prefix + (key,), value
        else:
            for item in _cells(value, prefix + (key,)):
                yield item


def _write_json(path, items, built):
    with open(str(path), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "built": built, "items": items}, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


def with_manual_notes(generated, report_path):
    """Append to the generated report everything from the marker line to the end of the existing report."""
    manual = MANUAL_MARKER + "\n"
    path = Path(report_path)
    if path.is_file():
        old = path.read_text(encoding="utf-8")
        pos = old.find(MANUAL_MARKER)
        if pos != -1:
            manual = old[pos:]
    return generated + manual


def _russian_section(ru_problems):
    L = ["", "## Русские формы", "",
         "Разбор pymorphy3: слова, которые он не узнал или разобрал неоднозначно, второй предложный, отличный "
         "от обычного, и ручные формы. "
         "Исправления — `ru_forms` в `data-src/overrides.yaml`.", ""]
    return L + (["- %s (%s): %s" % p for p in ru_problems] or ["нет"])


def _templates_section(templates, nouns, pronouns=(), demonstratives=()):
    L = ["", "## Шаблоны", "",
         "Шаблонов: %d. Подходящих слов по местам и 3 примера (основные формы) с переводом; у шаблонов с "
         "местоимением — пример с каждым допустимым местоимением; у шаблонов с указательным — пример с каждым "
         "словом списка; у шаблонов подэтапа C (question) — со всеми словами списка места." % len(templates)]
    for i, t in enumerate(templates, 1):
        if has_demonstrative(t):
            (slot,) = t["slots"].values()
            L += ["", "### %d. %s: %s" % (i, t["id"], t["lt"]), "",
                  ("Вопросительные + сущ. (%s). Слова: %s. Число: %s. Правило: %s"
                   % (", ".join(slot_demonstratives(slot)), ", ".join(slot["nouns"]), slot["number"], slot["rule"])
                   if is_question(t) else
                   "Указательные + сущ. Слова: %s. Число: %s. Правило: %s"
                   % (", ".join(slot["nouns"]), slot["number"], slot["rule"])), ""]
            L += ["- %s — %s" % (lt_sentence(t, f), render_ru(t, f))
                  for f in sample_fills(t, nouns, random.Random(i), demonstratives=demonstratives)]
            continue
        if has_pronoun(t):
            (slot,) = t["slots"].values()
            L += ["", "### %d. %s: %s" % (i, t["id"], t["lt"]), "",
                  "%s: %s. Правило: %s" % ("Вопросительные и отрицательные" if is_question(t) else "Местоимения",
                                           ", ".join(slot["pronouns"]), slot["rule"]), ""]
            L += ["- %s — %s" % (lt_sentence(t, f), render_ru(t, f))
                  for f in sample_fills(t, nouns, random.Random(i), pronouns=pronouns)]
            continue
        counts = ", ".join("%s: %d" % (name, len(eligible_nouns(slot, nouns))) for name, slot in t["slots"].items())
        L += ["", "### %d. %s: %s" % (i, t["id"], t["lt"]), "", "Подходящих слов: %s." % counts, ""]
        if has_numeral(t):
            words = ", ".join(sorted(n["lemma"] for slot in t["slots"].values() for n in eligible_nouns(slot, nouns)))
            L += ["Слова: %s. Примеры с числами — `node tools/numeral_samples.mjs`." % words]
            continue
        L += ["- %s — %s" % (lt_sentence(t, f), render_ru(t, f)) for f in sample_fills(t, nouns, random.Random(i))]
    return L


def _naturalness_section(gate, adj_todo, doubtful):
    """Sections of the naturalness gate (tools/naturalness.py): unreviewed pairs, doubts, templates left out."""
    todo = gate["unreviewed"]
    total = sum(len(v) for _, places in todo for v in places.values())
    adj_total = sum(len(v) for _, v in adj_todo)
    L = ["", "## Непроверенные сочетания", "",
         "Кандидаты по `sem` (у прилагательных — по тегам), которых нет ни в ok, ни в no, ни в doubt "
         "(`data-src/naturalness*.yaml`) и среди подобранных (`data-src/picked/`); в задания не попадают. "
         "Материал для проверки — "
         "`tools/review_dump.py`. Шаблон × место: %d; прилагательное × сущ.: %d." % (total, adj_total), ""]
    L += ["- %s: %s" % (tid, ", ".join("%s — %d" % (name, len(v)) for name, v in places.items()))
          for tid, places in todo] or ["шаблоны: нет"]
    L += [""] + (["- %s: %d" % (aid, len(v)) for aid, v in adj_todo if v] or ["прилагательные: нет"])
    L += ["", "## Сомнительные", "", "Пары из doubt (в задания не попадают) с пояснением из комментария.", ""]
    L += ["- %s: %s%s" % (where, lemma, " — " + note if note else "") for where, lemma, note in doubtful] or ["нет"]
    L += ["", "## Шаблоны без слов", "",
          "У места меньше 2 одобренных обычных слов: шаблон не попадает в templates.json.", ""]
    L += ["- %s (одобрено: %s)" % (tid, ", ".join("%s — %d" % c for c in counts.items()))
          for tid, counts in gate["no_words"]] or ["нет"]
    L += ["", "## Текст изменился", "", "Текст шаблона не совпадает с ключом text: прежние решения не действуют.", ""]
    L += ["- %s" % tid for tid in gate["text_changed"]] or ["нет"]
    return L


def _numerals_section(numerals):
    cell = lambda v: " / ".join(v) if isinstance(v, list) else v
    L = ["", "## Числительные", "",
         "Формы вручную, `data-src/numerals.yaml`; каждая сверена с источником (ссылки ниже). "
         "Вариант через «/» — допустимая параллельная форма (первый — основной). Составные 21–99 собираются в приложении.",
         "", "| число | лемма | род | V | K | N | G | Į | Vt |", "|---|---|---|---|---|---|---|---|---|"]
    for item in numerals:
        genders = ("m", "f") if item["forms"]["m"] != item["forms"]["f"] else ("m",)
        for g in genders:
            label = g if len(genders) == 2 else "m = f"
            L.append("| %s | %s | %s | %s |" % (item["value"], item["lemma"], label,
                                                " | ".join(cell(item["forms"][g][c]) for c in CASES)))
    L += ["", "Источники:", ""]
    for item in numerals:
        L.append("- %s %s: %s" % (item["value"], item["lemma"], ", ".join(item["source"])))
    return L


def _pronouns_section(pronouns):
    cell = lambda v: " / ".join(v) if isinstance(v, list) else v
    L = ["", "## Местоимения", "",
         "Формы вручную, `data-src/pronouns.yaml`; тест сверяет каждую ячейку с выгрузкой Викисловаря. "
         "Вариант через «/» — допустимая параллельная форма (первый — основной).",
         "", "| лемма | V | K | N | G | Į | Vt |", "|---|---|---|---|---|---|---|"]
    for item in pronouns:
        L.append("| %s | %s |" % (item["lemma"], " | ".join(cell(item["forms"][c]) if c in item["forms"] else "—"
                                                          for c in CASES)))
    L += ["", "Источники:", ""]
    L += ["- %s: %s" % (item["lemma"], ", ".join(item["source"])) for item in pronouns]
    return L


def _demonstratives_section(demonstratives):
    cell = lambda v: " / ".join(v) if isinstance(v, list) else v
    L = ["", "## Указательные местоимения", "",
         "Формы вручную, `data-src/demonstratives.yaml`; тест сверяет каждую ячейку с выгрузкой Викисловаря. "
         "Вариант через «/» — допустимая параллельная форма (первый — основной).",
         "", "| лемма | род | число | V | K | N | G | Į | Vt |", "|---|---|---|---|---|---|---|---|---|"]
    for item in demonstratives:
        for g in ("m", "f"):
            for n in ("sg", "pl"):
                L.append("| %s | %s | %s | %s |" % (item["lemma_m"] if g == "m" else item["lemma_f"], g, n, " | ".join(
                    cell(item["forms"][g][n][c]) for c in CASES)))
    L += ["", "Источники:", ""]
    L += ["- %s: %s" % (item["lemma_m"], ", ".join(item["source"])) for item in demonstratives]
    return L


def _stats(items, missing, failed, by_rule, deferred, against_rule=()):
    wikt = {pos: sum(1 for r in items[pos] if r["source"] == "wiktionary") for pos in ("noun", "adj")}
    rule = {pos: sum(1 for w in by_rule if w[1] == pos) for pos in ("noun", "adj")}
    manual = sum(1 for pos in ("noun", "adj") for r in items[pos] if r["source"] == "manual")
    return (wikt["noun"], wikt["adj"], len(missing), len(failed), rule["noun"], rule["adj"], manual,
            len(against_rule), len(deferred))


def _flat(cells):
    return " ".join(v[0] for v in cells.values())


def _proposed(result):
    """One-line table of a deferred word (first form of each cell, V K N G Į Vt)."""
    if result is None:
        return ""
    forms = result.forms
    if "m" in forms:
        parts = [("м. ед.", forms["m"]["sg"]), ("м. мн.", forms["m"]["pl"]),
                 ("ж. ед.", forms["f"]["sg"]), ("ж. мн.", forms["f"]["pl"])]
    else:
        parts = [(label, forms[n]) for n, label in (("sg", "ед."), ("pl", "мн.")) if n in forms]
    return " — %s: %s" % (result.pattern, "; ".join("%s %s" % (label, _flat(cells)) for label, cells in parts))


def _against_rule_section(against_rule, replaced):
    L = ["", "## Викисловарь расходится с правилом", "",
         "Форму таблицы Викисловаря ispell-lt не принимает, а форму той же клетки по образцу (`tools/rules.py`) "
         "принимает — слово не публикуется, пока его не заменит ручная запись (`data-src/manual_forms.yaml`, "
         "поле `replaces_wiktionary`).", ""]
    if against_rule:
        L += ["### Не опубликованы (%d)" % len(against_rule), ""]
        for (lemma, pos), cells in sorted(against_rule.items()):
            L.append("- %s (%s): %s" % (lemma, pos, "; ".join("%s: Викисловарь «%s», по образцу «%s»" % c
                                                                 for c in cells)))
    else:
        L.append("Не опубликованных нет.")
    L += ["", "### Заменены ручной записью (%d)" % len(replaced), ""]
    L += ["- %s (%s): %s" % r for r in replaced] or ["(пусто)"]
    return L


def _manual_section(manual_rows, dropped_distractors=(), checked=True):
    L = ["", "## Ручные формы", "",
         "Таблицы вручную, `data-src/manual_forms.yaml`: каждая клетка сверена со вторым источником (ссылки). "
         "Š не строится.", ""]
    if not manual_rows:
        return L + ["(пусто)"]
    L += ["| слово | часть речи | тип | источники |", "|---|---|---|---|"]
    L += ["| %s | %s | %s | %s |" % (lemma, pos, pattern, ", ".join(source))
          for lemma, pos, pattern, source in manual_rows]
    L += ["", "### Неверные варианты, которые оказались словами", ""]
    if not checked:
        return L + ["ispell-lt не запускался (нет `--hunspell-dict`): неверные варианты ручных слов не предлагаются."]
    L += ["ispell-lt принимает эти формы — они не предлагаются как неверные (настоящие слова). Формы, которые "
          "знает анализатор ВДУ, исключены в данных (`not_distractors`).", ""]
    return L + (["- %s: %s" % (lemma, ", ".join(words)) for lemma, words in dropped_distractors] or ["(пусто)"])


def _rules_section(by_rule, deferred):
    L = ["", "## Слова по образцу", "",
         "Слова без таблицы Викисловаря: формы по окончаниям приложений A и B (`tools/rules.py`), каждая форма "
         "принята ispell-lt; Š не строится. «производное» — ne- + основа с таблицей Викисловаря.", ""]
    if by_rule:
        L += ["| тип | слов | слова |", "|---|---|---|"]
        for pattern in sorted({w[2] for w in by_rule}):
            words = ["%s%s" % (w[0], " (производное)" if w[3] == "derived" else "") for w in by_rule if w[2] == pattern]
            L.append("| %s | %d | %s |" % (pattern, len(words), ", ".join(words)))
    else:
        L.append("(пусто)")
    L += ["", "## Отложены", "",
          "Формы не подтверждены — слова нет в данных (п. 5.2). Причины по группам; предлагаемая таблица (V K N G Į "
          "Vt) — для сверки со вторым источником.", ""]
    if not deferred:
        return L + ["(пусто)"]
    groups = {}
    for lemma, pos, reasons, result in deferred:
        groups.setdefault(reasons[0].split(":")[0], []).append((lemma, pos, reasons, result))
    for group, words in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0])):
        L += ["", "### %s (%d)" % (group, len(words)), ""]
        L += ["- %s (%s): %s%s" % (lemma, pos, "; ".join(reasons), _proposed(result))
              for lemma, pos, reasons, result in words]
    return L


def _report(synced, meta, table, missing, ambiguous, spelling, variants, hunspell_dict, built, no_tags,
            templates=(), nouns=(), ru_problems=(), numerals=(), pronouns=(), demonstratives=(), failed=(), stats=None,
            by_rule=(), deferred=(), against_rule=None, replaced=(), manual_rows=(),
            dropped_distractors=(), gate=None, adj_todo=(), doubtful=(), no_sem=(), left_out=()):
    L = ["# Отчёт генератора", "", "Собрано: %s" % built, "", "## Списки слов", ""]
    if synced:
        L += ["Скопированы из `../wordlists/`:", ""]
        L += ["- `%s` (изменён %s)" % (n, d) for n, d in synced]
    else:
        L.append("Копия не обновлялась (источник `../wordlists/` недоступен).")
    L += ["", "## Источник форм (kaikki.org / Викисловарь)", "",
          "- URL: %s" % meta["source_url"], "- скачано: %s" % meta["downloaded"], "- sha256: `%s`" % meta["sha256"],
          "", "## Слова", "", "| лемма | часть речи | тип | число | источник |", "|---|---|---|---|---|"]
    L += ["| %s | %s | %s | %s | %s |" % row for row in table]
    if stats:
        L += ["", "Из Викисловаря: сущ. %d, прил. %d; без таблицы: %d; не удалось разобрать: %d; по образцу: сущ. %d, "
                  "прил. %d; вручную: %d; Викисловарь расходится с правилом: %d; отложено: %d." % stats]
    L += ["", "## Не найдено в Викисловаре", "", "Эти слова идут по образцу или в «Отложены» (ниже).", ""]
    L += ["- %s (%s)" % m for m in missing] or ["(пусто)"]
    L += ["", "## Не удалось разобрать", "",
          "Таблица Викисловаря не разобрана; слово идёт по образцу или в «Отложены».", ""]
    L += ["- %s (%s): %s" % f for f in failed] or ["(пусто)"]
    L += _manual_section(manual_rows, dropped_distractors, hunspell_dict is not None)
    L += _rules_section(by_rule, deferred)
    if against_rule is None:
        L += ["", "## Викисловарь расходится с правилом", "", "Проверка пропущена: не задан `--hunspell-dict`."]
    else:
        L += _against_rule_section(against_rule, replaced)
    L += ["", "## Неоднозначные статьи", ""] + (["- %s (%s)" % a for a in ambiguous] or ["(пусто)"])
    L += ["", "## Не прошли ispell-lt", ""]
    if hunspell_dict is None:
        L.append("Проверка пропущена: не задан `--hunspell-dict`.")
    else:
        L += ["Словарь: `%s`. Только отметка, формы не меняются (п. 3.2)." % hunspell_dict, ""]
        if spelling:
            L += ["| слово | ячейка | форма |", "|---|---|---|"] + ["| %s | %s | %s |" % s for s in spelling]
        else:
            L.append("(пусто)")
    L += ["", "## Существительные без явного sem", "",
          "Класс взят по разделу словаря; разметка — `sem` в `data-src/overrides.yaml` (может быть пустой).", ""]
    L += ["- %s" % w for w in no_sem] or ["нет"]
    L += ["", "## Прилагательные без тегов (не участвуют в сочетаниях)", ""]
    L += ["- %s" % w for w in no_tags] or ["нет"]
    L += ["", "## Варианты форм", ""]
    if variants:
        L += ["| слово | ячейка | варианты |", "|---|---|---|"] + ["| %s | %s | %s |" % v for v in variants]
    else:
        L.append("(пусто)")
    L += _russian_section(ru_problems)
    if gate is not None:
        L += _naturalness_section(gate, adj_todo, doubtful)
    L += ["", "## Существительные вне заданий", "",
          "Непроверенных сочетаний у них нет, но ни одно место опубликованных шаблонов их не берёт. "
          "Не попали в nouns.json: %d." % len(left_out), "", ", ".join(left_out) or "нет"]
    L += _templates_section(templates, nouns, pronouns, demonstratives)
    L += _numerals_section(numerals)
    L += _pronouns_section(pronouns)
    L += _demonstratives_section(demonstratives)
    return "\n".join(L) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="Build the trainer data files")
    p.add_argument("--only", help="file with one lemma per line (exactly one of --all / --only)")
    p.add_argument("--all", action="store_true", help="build every lemma of the lists 01, 02 and countries.txt")
    p.add_argument("--hunspell-dict", default=None, help="dictionary path without .aff/.dic")
    p.add_argument("--wordlists-src", default="../wordlists")
    p.add_argument("--subset", default="data-src/kaikki-subset.jsonl")
    p.add_argument("--out", default="public/data")
    p.add_argument("--report", default="report.md")
    p.add_argument("--manual", default="data-src/manual_forms.yaml", help="hand-written declension tables")
    p.add_argument("--naturalness", default="data-src/naturalness.yaml",
                   help="reviewed pairs; *.yaml / *.yml in the folder of the same name (data-src/naturalness/) "
                        "are added, and the hand-picked pairs of the folder picked/ next to it")
    a = p.parse_args(argv)
    if a.all == (a.only is not None):
        p.error("exactly one of --all or --only FILE is required")

    wl_dir = Path("data-src/wordlists")
    # Copy the source word lists only when writing the published data; a trial build to another folder keeps them.
    synced = sync_wordlists(a.wordlists_src, wl_dir) if Path(a.out) == Path("public/data") else []
    nouns = parse_nouns(wl_dir / "01_nouns.md")
    with open("data-src/countries.txt", encoding="utf-8") as f:
        nouns += parse_countries(wl_dir / "15_countries.md", f.read().split())
    adjs = parse_adjectives(wl_dir / "02_adjectives.md")
    check_duplicates(nouns)
    check_duplicates(adjs)

    known = {r.lemma for r in nouns} | {r.lemma_m for r in adjs}
    if a.all:
        only = known
    else:
        with open(a.only, encoding="utf-8") as f:
            only = [w.strip() for w in f if w.strip()]
        unknown = [w for w in only if w not in known]
        if unknown:
            sys.exit("lemmas from --only not in the word lists: %s" % ", ".join(unknown))
        only = set(only)

    with open("data-src/overrides.yaml", encoding="utf-8") as f:
        ov = yaml.safe_load(f) or {}
    ov_problems = check_ru_overrides(ov, nouns, adjs) + check_class_overrides(ov, nouns, adjs)
    if ov_problems:
        sys.exit("overrides problems:\n" + "\n".join("- " + p for p in ov_problems))
    with open(a.subset.replace(".jsonl", ".meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    subset = read_subset(a.subset)

    manual_items = load_manual_forms(a.manual)
    with_table = {(r[0], pos) for pos, rows in (("noun", nouns), ("adj", adjs)) for r in rows
                  if _usable_table(subset.get((r[0], pos), []), pos) is not None}
    problems = validate_manual_forms(manual_items, {r.lemma for r in nouns}, {r.lemma_m for r in adjs}, with_table)
    if problems:
        sys.exit("manual form problems:\n" + "\n".join("- " + p for p in problems))
    manual = {}
    for item in manual_items:
        lemma = item.get("list_lemma") or item.get("lemma_m") or item.get("lemma")
        manual[(lemma, "adj" if "lemma_m" in item else "noun")] = item

    items = {"noun": [], "adj": []}
    table, missing, ambiguous, variants, checks, ru_problems, failed = [], [], [], [], [], [], []
    pending, deferred, by_rule = {}, [], []   # (lemma, pos) -> (source, RuleResult); (lemma, pos, reasons, result)
    order = []                                # (pos, row, record or None, forms) in word-list order
    for pos, rows, build in (("noun", nouns, build_noun), ("adj", adjs, build_adj)):
        for row in rows:
            lemma = row[0]
            if lemma not in only:
                continue
            if (lemma, pos) in manual:      # a hand-written table wins over Wiktionary and the rules
                item = manual[(lemma, pos)]
                order.append((pos, row, build_manual(pos, row, item, ov), as_lists(item["forms"])))
                continue
            entry, amb = pick_entry(subset.get((lemma, pos), []))
            rec = None
            if entry is None:
                missing.append((lemma, pos))
            else:
                if amb:
                    ambiguous.append((lemma, pos))
                try:
                    forms = noun_forms(entry) if pos == "noun" else adj_forms(entry)
                    if _blank_cells(forms.forms):
                        raise ValueError("в таблице есть ячейки без формы")
                    rec = build(row, entry, ov)
                except Exception as e:      # one bad entry must not stop the whole build; it goes to the report
                    failed.append((lemma, pos, "%s: %s" % (type(e).__name__, e)))
            if rec is None:                 # no usable Wiktionary table: forms by pattern, or deferred
                source, result, reasons = rule_candidate(pos, row, ov, subset)
                if reasons:
                    deferred.append((lemma, pos, reasons, result))
                    continue
                pending[(lemma, pos)] = (source, result)
            order.append((pos, row, rec, None if rec is None else forms.forms))

    # Forms by pattern are published only when ispell-lt accepts every one of them (design 5.2).
    if a.hunspell_dict is None:
        rule_notes = {key: [REASON_NO_ISPELL] for key in pending}
    else:
        rule_notes = spelling_notes({key: (key[0], result) for key, (_, result) in pending.items()}, a.hunspell_dict)

    # A Wiktionary table whose form ispell-lt rejects where the rule form is accepted is not published (Wiktionary
    # typos: pussesserė, šlapii, darbuotoje); a manual record with `replaces_wiktionary` takes its place.
    against_rule = {}
    if a.hunspell_dict is not None:
        wikt = {}
        for pos, row, rec, forms in order:
            # Irregular words (duktė: dukteria) do not follow the rule; only regular ones are compared with it.
            if rec is not None and rec["source"] == "wiktionary" and not rec["irregular"]:
                lemma = row[0]
                result = rule_noun(lemma, row.ru, ov) if pos == "noun" else rule_adj(lemma, rec["lemma_f"], ov)
                wikt[(lemma, pos)] = (forms, result)
        against_rule = wiktionary_vs_rule(wikt, a.hunspell_dict)
    dropped_distractors = check_manual_distractors(
        [rec for _, _, rec, _ in order if rec is not None and rec["source"] == "manual"], a.hunspell_dict)

    for pos, row, rec, forms in order:
        lemma = row[0]
        if (lemma, pos) in against_rule:
            continue
        if rec is None:
            source, result = pending[(lemma, pos)]
            if (lemma, pos) in rule_notes:
                deferred.append((lemma, pos, rule_notes[(lemma, pos)], result))
                continue
            rec = (build_rule_noun if pos == "noun" else build_rule_adj)(row, result, ov, source)
            by_rule.append((lemma, pos, rec["pattern"], source))
        else:
            for path, vs in _cells(forms):
                cell = "/".join(path)
                if len(vs) > 1:
                    variants.append((lemma, cell, ", ".join(vs)))
                checks += [(lemma, cell, v) for v in vs]
        ru_problems += [(lemma, ru_lemma(row.ru), p) for p in rec.pop("ru_problems")]
        items[pos].append(rec)
        kind = rec["pattern"] + (" (irregular)" if rec["irregular"] else "")
        number = rec["number"] if pos == "noun" else "both"
        table.append((lemma, pos, kind, number, SOURCE_LABEL[rec["source"]]))

    numerals = load_numerals("data-src/numerals.yaml")
    problems = validate_numerals(numerals)
    if problems:
        sys.exit("numeral problems:\n" + "\n".join("- " + p for p in problems))
    for item in numerals:
        item["stem_prefix"] = {g: numeral_prefix(item["forms"][g]) for g in ("m", "f")}
        for g in ("m", "f"):
            if g == "f" and item["forms"]["f"] == item["forms"]["m"]:
                continue                       # no gender: the same forms, check once
            for case, cell in item["forms"][g].items():
                checks += [(item["lemma"], "%s/%s" % (g, case), v) for v in ([cell] if isinstance(cell, str) else cell)]

    pronouns = load_pronouns("data-src/pronouns.yaml")
    problems = validate_pronouns(pronouns)
    if problems:
        sys.exit("pronoun problems:\n" + "\n".join("- " + p for p in problems))
    for item in pronouns:
        for case, cell in item["forms"].items():
            checks += [(item["lemma"], "pron/%s" % case, v) for v in ([cell] if isinstance(cell, str) else cell)]

    demonstratives = load_demonstratives("data-src/demonstratives.yaml")
    problems = validate_demonstratives(demonstratives)
    if problems:
        sys.exit("demonstrative problems:\n" + "\n".join("- " + p for p in problems))
    for item in demonstratives:
        ru = adj_ru(ru_lemma(item["ru"]))
        item["ru_forms"] = ru["ru_forms"]
        ru_problems += [(item["lemma_m"], ru_lemma(item["ru"]), p) for p in ru["problems"]]
        for g in ("m", "f"):
            for n in ("sg", "pl"):
                for case, cell in item["forms"][g][n].items():
                    checks += [(item["lemma_m"], "dem/%s/%s/%s" % (g, n, case), v)
                               for v in ([cell] if isinstance(cell, str) else cell)]

    manual_rows = [(lemma, pos, r["pattern"], manual[(lemma, pos)]["source"])
                   for pos in ("noun", "adj") for r in items[pos] if r["source"] == "manual"
                   for lemma in [r["id"].split("_", 1)[1]]]
    replaced = [(lemma, pos, item["replaces_wiktionary"]) for (lemma, pos), item in sorted(manual.items())
                if item.get("replaces_wiktionary") and lemma in only]
    no_tags = [r["lemma_m"] for r in items["adj"] if not r["tags"]]
    no_sem = [r["lemma"] for r in items["noun"] if r["lemma"] not in (ov.get("sem") or {})]
    spelling = []
    if a.hunspell_dict is not None:
        bad = check_spelling(sorted({c[2] for c in checks}), a.hunspell_dict)
        spelling = [c for c in checks if c[2] in bad]

    templates = load_templates("data-src/templates.yaml")
    problems = validate_templates(templates, items["noun"], pronouns, demonstratives)
    if problems:
        sys.exit("template problems:\n" + "\n".join("- " + p for p in problems))
    if a.hunspell_dict is not None:
        words = sorted({w for t in templates for w in fixed_words(t)})
        bad = check_spelling(words, a.hunspell_dict)
        if bad:
            where = ["%s (%s)" % (w, ", ".join(t["id"] for t in templates if w in fixed_words(t)))
                     for w in sorted(bad)]
            sys.exit("fixed template words rejected by ispell-lt: " + "; ".join(where))

    # The naturalness gate: only reviewed `ok` pairs reach templates.json (`approved`) and adjectives.json (`exclude`).
    try:
        nat = load_naturalness(a.naturalness, Path(a.naturalness).with_suffix(""),
                               Path(a.naturalness).parent / "picked")
    except ValueError as e:
        sys.exit("naturalness problems:\n- %s" % e)
    problems = validate_naturalness(nat, templates, items["noun"], items["adj"], known_nouns={r.lemma for r in nouns},
                                    known_adjs={"a_" + r.lemma_m for r in adjs})
    if problems:
        sys.exit("naturalness problems:\n" + "\n".join("- " + p for p in problems))
    templates, gate = gate_templates(templates, items["noun"], nat)
    adj_todo = gate_adjectives(items["adj"], items["noun"], nat)
    needed = needed_nouns(templates, gate, adj_todo)
    published = [n for n in items["noun"] if n["lemma"] in needed]
    left_out = [n["lemma"] for n in items["noun"] if n["lemma"] not in needed]
    for adj in items["adj"]:
        adj["exclude"] = [lemma for lemma in adj["exclude"] if lemma in needed]

    built = datetime.date.today().isoformat()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    _write_json(out / "nouns.json", published, built)
    _write_json(out / "adjectives.json", items["adj"], built)
    _write_json(out / "templates.json", templates, built)
    _write_json(out / "numerals.json", [{k: v for k, v in n.items() if k != "source"} for n in numerals], built)
    _write_json(out / "pronouns.json", [{k: v for k, v in p.items() if k != "source"} for p in pronouns], built)
    _write_json(out / "demonstratives.json", [{k: v for k, v in d.items() if k != "source"} for d in demonstratives],
                built)
    report = _report(synced, meta, table, missing, ambiguous, spelling, variants, a.hunspell_dict, built, no_tags,
                     templates, items["noun"], ru_problems, numerals, pronouns, demonstratives, failed,
                     _stats(items, missing, failed, by_rule, deferred, against_rule), by_rule, deferred,
                     against_rule if a.hunspell_dict is not None else None, replaced, manual_rows,
                     dropped_distractors, gate, adj_todo, doubts(nat), no_sem, left_out)
    report = with_manual_notes(report, a.report)
    with open(a.report, "w", encoding="utf-8") as f:
        f.write(report)
    print("manual: %d, wiktionary vs rule: %d" % (len(manual_rows), len(against_rule)))
    print("naturalness: unreviewed place pairs %d, adjective pairs %d; templates without words: %d"
          % (sum(len(v) for _, places in gate["unreviewed"] for v in places.values()),
             sum(len(v) for _, v in adj_todo), len(gate["no_words"])))
    print("nouns: %d (published %d), adjectives: %d, templates: %d, numerals: %d, pronouns: %d, missing: %d, "
          "failed: %d, by rule: %d, deferred: %d, spelling flags: %d"
          % (len(items["noun"]), len(published), len(items["adj"]), len(templates), len(numerals), len(pronouns),
             len(missing), len(failed), len(by_rule), len(deferred), len(spelling)))


if __name__ == "__main__":
    main()
