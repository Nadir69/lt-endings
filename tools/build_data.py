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
from templates import (eligible_nouns, fixed_words, has_demonstrative, has_numeral, has_pronoun, is_question, load_templates,
                       lt_sentence, sample_fills, slot_demonstratives, validate_templates)
from wordlists import parse_adjectives, parse_nouns

MANUAL_MARKER = "<!-- ручные пометки: генератор сохраняет всё ниже этой строки -->"
WORDLIST_FILES = ("01_nouns.md", "02_adjectives.md", "14_sekmes_a1_phrases.md")

# Default `sem` class by word-list section (spec 3.1); other sections give no class.
TOPIC_SEM = {
    "people": ["person"], "family": ["person"], "professions": ["person"],
    "animals": ["animal"], "city": ["place"], "transport": ["transport"], "food": ["food"],
    "clothes": ["clothing"], "body": ["body"], "time": ["time"],
}


def sync_wordlists(src_dir, dst_dir):
    """Copy the three word-list files; return [(name, source mtime ISO date)]. [] if src_dir is missing."""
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
    """Problems of ru_forms / ru_na / ru_number in overrides: unknown lemma, cell or number."""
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
    for lemma, number in (ov.get("ru_number") or {}).items():
        if lemma not in nouns:
            problems.append("ru_number: %s нет в списке сущ." % lemma)
        if number not in ("sg", "pl"):
            problems.append("ru_number: %s: число %s, нужно sg или pl" % (lemma, number))
    return problems


def build_noun(row, entry, ov):
    nf = noun_forms(entry)
    pattern = noun_pattern(nf.forms)
    lemma = nf.forms["sg"]["V"][0] if "sg" in nf.forms else row.lemma
    sem = (ov.get("sem") or {}).get(row.lemma)
    if sem is None:
        sem = TOPIC_SEM.get(row.topic, [])
    countable = (ov.get("countable") or {}).get(row.lemma, nf.countable)
    ru = noun_ru(ru_lemma(row.ru))
    ru["problems"] += loc2_notes(ru["ru_forms"], skip=_with_manual_ru(ru, row.lemma, ov))
    return {
        "id": "n_" + row.lemma,
        "lemma": row.lemma,
        "ru": row.ru,
        "gender": nf.gender,
        "pattern": pattern,
        "number": nf.number,
        "countable": countable,
        "irregular": row.lemma in (ov.get("irregular") or []),
        "topic": row.topic,
        "sem": list(sem),
        "stem_prefix": stem_prefix(nf.forms),
        "forms": _collapse(nf.forms),
        "distractors": noun_distractors(lemma, pattern, nf.forms),
        "ru_forms": ru["ru_forms"],
        "ru_gender": ru["ru_gender"],
        "ru_animate": ru["ru_animate"],
        "ru_number": (ov.get("ru_number") or {}).get(row.lemma),
        "ru_na": row.lemma in (ov.get("ru_na") or []),
        "ru_problems": ru["problems"],        # for the report; main() removes it before writing JSON
    }


def build_adj(row, entry, ov):
    af = adj_forms(entry)
    pattern = adj_pattern(row.lemma_m, af.template)
    ru = adj_ru(ru_lemma(row.ru))
    _with_manual_ru(ru, row.lemma_m, ov)
    return {
        "id": "a_" + row.lemma_m,
        "lemma_m": row.lemma_m,
        "lemma_f": af.forms["f"]["sg"]["V"][0],
        "ru": row.ru,
        "pattern": pattern,
        "irregular": row.lemma_m in (ov.get("irregular") or []),
        "tags": list((ov.get("adjective_tags") or {}).get(row.lemma_m, [])),
        "stem_prefix": stem_prefix(af.forms),
        "forms": _collapse(af.forms),
        "distractors": adj_distractors(row.lemma_m, pattern, af.forms),
        "ru_forms": ru["ru_forms"],
        "ru_problems": ru["problems"],        # for the report; main() removes it before writing JSON
    }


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


def _report(synced, meta, table, missing, ambiguous, spelling, variants, hunspell_dict, built, no_tags,
            templates=(), nouns=(), ru_problems=(), numerals=(), pronouns=(), demonstratives=(), failed=(), stats=None):
    L = ["# Отчёт генератора", "", "Собрано: %s" % built, "", "## Списки слов", ""]
    if synced:
        L += ["Скопированы из `../wordlists/`:", ""]
        L += ["- `%s` (изменён %s)" % (n, d) for n, d in synced]
    else:
        L.append("Копия не обновлялась (источник `../wordlists/` недоступен).")
    L += ["", "## Источник форм (kaikki.org / Викисловарь)", "",
          "- URL: %s" % meta["source_url"], "- скачано: %s" % meta["downloaded"], "- sha256: `%s`" % meta["sha256"],
          "", "## Слова", "", "| лемма | часть речи | тип | число | слой 1 |", "|---|---|---|---|---|"]
    L += ["| %s | %s | %s | %s | %s |" % row for row in table]
    if stats:
        L += ["", "Из Викисловаря: сущ. %d, прил. %d; не найдено: %d; не удалось разобрать: %d." % stats]
    L += ["", "## Не найдено в Викисловаре", ""] + (["- %s (%s)" % m for m in missing] or ["(пусто)"])
    L += ["", "## Не удалось разобрать", ""] + (["- %s (%s): %s" % f for f in failed] or ["(пусто)"])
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
    L += ["", "## Прилагательные без тегов (не участвуют в сочетаниях)", ""]
    L += ["- %s" % w for w in no_tags] or ["нет"]
    L += ["", "## Варианты форм", ""]
    if variants:
        L += ["| слово | ячейка | варианты |", "|---|---|---|"] + ["| %s | %s | %s |" % v for v in variants]
    else:
        L.append("(пусто)")
    L += _russian_section(ru_problems)
    L += _templates_section(templates, nouns, pronouns, demonstratives)
    L += _numerals_section(numerals)
    L += _pronouns_section(pronouns)
    L += _demonstratives_section(demonstratives)
    return "\n".join(L) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="Build the trainer data files")
    p.add_argument("--only", help="file with one lemma per line (exactly one of --all / --only)")
    p.add_argument("--all", action="store_true", help="build every lemma of the word lists 01 and 02")
    p.add_argument("--hunspell-dict", default=None, help="dictionary path without .aff/.dic")
    p.add_argument("--wordlists-src", default="../wordlists")
    p.add_argument("--subset", default="data-src/kaikki-subset.jsonl")
    p.add_argument("--out", default="public/data")
    p.add_argument("--report", default="report.md")
    a = p.parse_args(argv)
    if a.all == (a.only is not None):
        p.error("exactly one of --all or --only FILE is required")

    wl_dir = Path("data-src/wordlists")
    # Copy the source word lists only when writing the published data; a trial build to another folder keeps them.
    synced = sync_wordlists(a.wordlists_src, wl_dir) if Path(a.out) == Path("public/data") else []
    nouns = parse_nouns(wl_dir / "01_nouns.md")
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
    ov_problems = check_ru_overrides(ov, nouns, adjs)
    if ov_problems:
        sys.exit("overrides problems:\n" + "\n".join("- " + p for p in ov_problems))
    with open(a.subset.replace(".jsonl", ".meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    subset = read_subset(a.subset)

    items = {"noun": [], "adj": []}
    table, missing, ambiguous, variants, checks, ru_problems, failed = [], [], [], [], [], [], []
    for pos, rows, build in (("noun", nouns, build_noun), ("adj", adjs, build_adj)):
        for row in rows:
            lemma = row[0]
            if lemma not in only:
                continue
            entry, amb = pick_entry(subset.get((lemma, pos), []))
            if entry is None:
                missing.append((lemma, pos))
                continue
            if amb:
                ambiguous.append((lemma, pos))
            try:
                rec = build(row, entry, ov)
                forms = noun_forms(entry) if pos == "noun" else adj_forms(entry)
            except Exception as e:          # one bad entry must not stop the whole build; it goes to the report
                failed.append((lemma, pos, "%s: %s" % (type(e).__name__, e)))
                continue
            ru_problems += [(lemma, ru_lemma(row.ru), p) for p in rec.pop("ru_problems")]
            items[pos].append(rec)
            kind = rec["pattern"] + (" (irregular)" if rec["irregular"] else "")
            number = rec["number"] if pos == "noun" else "both"
            table.append((lemma, pos, kind, number, "да"))
            for path, vs in _cells(forms.forms):
                cell = "/".join(path)
                if len(vs) > 1:
                    variants.append((lemma, cell, ", ".join(vs)))
                checks += [(lemma, cell, v) for v in vs]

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

    no_tags = [r["lemma_m"] for r in items["adj"] if not r["tags"]]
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

    built = datetime.date.today().isoformat()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    _write_json(out / "nouns.json", items["noun"], built)
    _write_json(out / "adjectives.json", items["adj"], built)
    _write_json(out / "templates.json", templates, built)
    _write_json(out / "numerals.json", [{k: v for k, v in n.items() if k != "source"} for n in numerals], built)
    _write_json(out / "pronouns.json", [{k: v for k, v in p.items() if k != "source"} for p in pronouns], built)
    _write_json(out / "demonstratives.json", [{k: v for k, v in d.items() if k != "source"} for d in demonstratives],
                built)
    report = _report(synced, meta, table, missing, ambiguous, spelling, variants, a.hunspell_dict, built, no_tags,
                     templates, items["noun"], ru_problems, numerals, pronouns, demonstratives, failed,
                     (len(items["noun"]), len(items["adj"]), len(missing), len(failed)))
    report = with_manual_notes(report, a.report)
    with open(a.report, "w", encoding="utf-8") as f:
        f.write(report)
    print("nouns: %d, adjectives: %d, templates: %d, numerals: %d, pronouns: %d, missing: %d, failed: %d, spelling flags: %d"
          % (len(items["noun"]), len(items["adj"]), len(templates), len(numerals), len(pronouns), len(missing),
             len(failed), len(spelling)))


if __name__ == "__main__":
    main()
