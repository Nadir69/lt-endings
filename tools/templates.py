"""Sentence templates: loading, validation and sample sentences (spec 3.3)."""
import re

import yaml
from russian import RU_CASES, RU_TOKEN, parse_ru_token

CASES6 = ("V", "K", "N", "G", "Į", "Vt")
# man / woman / kin: an adult male / female person, a relative or friend, besides `person`; no sentence uses them,
# only adjective tags (vedęs «женатый» → man, ištekėjusi «замужняя» → woman, vyresnis «старший» → kin), so that
# pairs natural with a small part of the people only (*vedusi mama*, *vyresnis gydytojas*) are not even candidates.
CLASSES = ("person", "man", "woman", "kin", "animal", "place", "building", "room", "container", "furniture", "opening",
           "plant", "food", "drink", "clothing", "body", "transport", "object", "document", "time", "event", "topic",
           "country")
NUMBER_RULES = ("any", "sg", "pl", "daug")
PRONOUN_CASES = ("K", "N", "G", "Į", "Vt")
PRONOUN_RU_CASES = ("род", "дат", "вин", "тв", "пр")
LITERAL_PRONOUNS = ("kas", "niekas", "kažkas", "viskas")        # no ru_forms: the translation is a ready text {a="кем"}
QUESTION_DEMONSTRATIVES = ("koks", "kuris", "kiekvienas")
MAX_SLOTS = 2
DEFAULT_DEMONSTRATIVES = ("tas", "šis", "šitas")   # words of a "+ noun" place unless it lists its own

_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_AVAILABLE = {"both": ["sg", "pl"], "sg_only": ["sg"], "pl_only": ["pl"]}


def load_templates(path):
    """Templates from YAML; slots are ordered as the {x} placeholders appear in `lt`."""
    with open(str(path), encoding="utf-8") as f:
        templates = yaml.safe_load(f)
    for t in templates:
        order = [k for k in _PLACEHOLDER.findall(t["lt"]) if k in t["slots"]]
        order += [k for k in t["slots"] if k not in order]
        t["slots"] = {k: t["slots"][k] for k in order}
    return templates


def _approved_entry(slot, noun):
    return next((a for a in slot["approved"] if a["lemma"] == noun["lemma"]), None)


def slot_numbers(slot, noun):
    """Numbers (sg/pl) the noun may take in the slot; a place with `approved` also keeps only the word's approved
    numbers. The same rule lives in the JS app."""
    available = list(_AVAILABLE[noun["number"]])
    countable = noun.get("countable") is not False
    if not countable:
        available = [n for n in available if n == "sg"]
    if "approved" in slot:
        entry = _approved_entry(slot, noun)
        available = [n for n in available if entry and n in entry["numbers"]]
    rule = slot["number"]
    if rule == "sg":
        return [n for n in available if n == "sg"]
    if rule == "pl":
        return [n for n in available if n == "pl"]
    if rule == "daug":
        return [n for n in available if n == ("pl" if countable else "sg")]
    return available


def _fits_number(slot, noun):
    """A numeral slot takes countable nouns with both numbers (the numeral sets the number)."""
    if slot.get("numeral") is True:
        return noun["number"] == "both" and noun.get("countable") is not False
    return bool(slot_numbers(slot, noun))


def candidates(slot, nouns):
    """Nouns the slot's `sem` (or explicit `nouns` list) and number rule allow, irregular ones included; the
    `approved` list is ignored. Only reviewed candidates reach a task (tools/naturalness.py)."""
    slot = {k: v for k, v in slot.items() if k != "approved"}
    listed = slot.get("nouns")
    return [n for n in nouns
            if (n["lemma"] in listed if listed is not None else set(n["sem"]) & set(slot["sem"]))
            and n["lemma"] not in slot.get("exclude", [])
            and _fits_number(slot, n)]


def eligible_nouns(slot, nouns):
    """Regular nouns for a slot: from its `approved` list if it has one (the JS fitsPlace rule), else the
    candidates by `sem` / `nouns`."""
    if "approved" in slot:
        return [n for n in nouns
                if _approved_entry(slot, n) and n["lemma"] not in slot.get("exclude", [])
                and not n["irregular"] and _fits_number(slot, n)]
    return [n for n in candidates(slot, nouns) if not n["irregular"]]


def has_numeral(template):
    return any(slot.get("numeral") is True for slot in template["slots"].values())


def has_pronoun(template):
    """A place filled with a personal pronoun or savęs: {case, pronouns: [lemma, …], rule}."""
    return any("pronouns" in slot for slot in template["slots"].values())


def has_demonstrative(template):
    """A place filled with a demonstrative + a noun from a list: {case, nouns, number, demonstrative: true, rule}."""
    return any(slot.get("demonstrative") is True for slot in template["slots"].values())


def is_question(template):
    return template.get("question") is True


def slot_demonstratives(slot):
    """Words of a "+ noun" place: its own list, else the default three."""
    return tuple(slot.get("demonstratives", DEFAULT_DEMONSTRATIVES))


def _fmt(names):
    return ", ".join("{%s}" % n for n in sorted(names)) or "нет"


def _ru_problems(t):
    """Problems of the `ru` syntax: one {x:падеж} per slot with a known case, two-way {…|…:x} / {…|…@x}."""
    problems, uses = [], {}
    for m in RU_TOKEN.finditer(t["ru"]):
        token, parsed = m.group(0), parse_ru_token(m.group(1))
        if parsed is None:
            problems.append("%s: ru: непонятный токен %s" % (t["id"], token))
            continue
        kind, name, arg = parsed
        pronoun = "pronouns" in (t["slots"].get(name) or {})
        literal_place = pronoun and set(t["slots"][name]["pronouns"] or ()) & set(LITERAL_PRONOUNS)
        if kind == "literal":
            uses.setdefault(name, []).append(token)
            if not literal_place:
                problems.append("%s: ru: готовый текст %s разрешён только у места с %s"
                                % (t["id"], token, " / ".join(LITERAL_PRONOUNS)))
            if not arg.strip():
                problems.append("%s: ru: пустой готовый текст в %s" % (t["id"], token))
        elif kind == "slot" and literal_place:
            uses.setdefault(name, []).append(token)
            problems.append("%s: ru: у места с %s перевод только готовым текстом {%s=\"…\"}, а не %s"
                            % (t["id"], " / ".join(LITERAL_PRONOUNS), name, token))
        elif kind == "slot" and pronoun:
            uses.setdefault(name, []).append(token)
            case, plus, mark = arg.partition("+")
            if case not in PRONOUN_RU_CASES or (plus and mark != "н"):
                problems.append("%s: ru: в %s у места с местоимением нужен падеж %s, можно с +н"
                                % (t["id"], token, " ".join(PRONOUN_RU_CASES)))
        elif kind == "slot":
            uses.setdefault(name, []).append(token)
            if arg not in RU_CASES:
                problems.append("%s: ru: неизвестный падеж в %s (нужен один из: %s)"
                                % (t["id"], token, " ".join(RU_CASES)))
        else:
            if pronoun:
                problems.append("%s: ru: %s — выбор варианта у места с местоимением не поддерживается"
                                % (t["id"], token))
            if name not in t["slots"]:
                problems.append("%s: ru: %s ссылается на несуществующее место %s" % (t["id"], token, name))
            if len(arg) != 2:
                problems.append("%s: ru: в %s нужно ровно два варианта" % (t["id"], token))
            if any(not v.strip() for v in arg):
                problems.append("%s: ru: в %s пустой вариант" % (t["id"], token))
    for name, slot in t["slots"].items():
        if set(slot.get("pronouns") or ()) & set(LITERAL_PRONOUNS) and name not in uses:
            problems.append("%s: ru: у места %s с %s нужен готовый текст {%s=\"…\"}"
                            % (t["id"], name, " / ".join(LITERAL_PRONOUNS), name))
    for name, tokens in uses.items():
        if len(tokens) > 1:
            problems.append("%s: ru: место %s встречается %d раза: %s"
                            % (t["id"], name, len(tokens), ", ".join(tokens)))
    return problems, set(uses)


def _pronoun_slot_problems(where, slot, slot_count, known):
    problems = []
    if slot.get("case") not in PRONOUN_CASES:
        problems.append("%s: case у места с местоимением — один из %s, а не '%s'"
                        % (where, " ".join(PRONOUN_CASES), slot.get("case")))
    lemmas = slot.get("pronouns")
    if not isinstance(lemmas, list) or not lemmas:
        problems.append("%s: пустой pronouns" % where)
    else:
        for lemma in lemmas:
            if lemma not in known:
                problems.append("%s: неизвестное местоимение '%s'" % (where, lemma))
        if len(set(lemmas)) != len(lemmas):
            problems.append("%s: повтор в pronouns" % where)
    for key in ("sem", "number", "exclude", "numeral"):
        if key in slot:
            problems.append("%s: у места с местоимением не бывает %s" % (where, key))
    if slot_count > 1:
        problems.append("%s: в шаблоне с местоимением должно быть ровно одно место" % where)
    if not str(slot.get("rule", "")).strip():
        problems.append("%s: пустой rule" % where)
    return problems


def _nouns_list_problems(where, slot, nouns):
    """Problems of an explicit `nouns` list: known words, no repeats, every word fits the place."""
    lemmas = slot["nouns"]
    if not isinstance(lemmas, list) or not lemmas:
        return ["%s: пустой nouns" % where]
    by_lemma = {n["lemma"]: n for n in nouns}
    problems = []
    for lemma in lemmas:
        if lemma not in by_lemma:
            problems.append("%s: неизвестное слово '%s' в nouns" % (where, lemma))
        elif by_lemma[lemma]["irregular"]:
            problems.append("%s: слово '%s' в nouns нерегулярное" % (where, lemma))
        elif not slot_numbers(slot, by_lemma[lemma]):
            problems.append("%s: слово '%s' не подходит месту по числу" % (where, lemma))
    if len(set(lemmas)) != len(lemmas):
        problems.append("%s: повтор в nouns" % where)
    return problems


def _demonstratives_list_problems(where, slot, known):
    """Problems of the optional `demonstratives` list of a "+ noun" place (known=None: lemmas are not checked)."""
    if "demonstratives" not in slot:
        return []
    lemmas = slot["demonstratives"]
    if not isinstance(lemmas, list) or not lemmas:
        return ["%s: пустой demonstratives" % where]
    problems = ["%s: неизвестное слово '%s' в demonstratives" % (where, lemma)
                for lemma in lemmas if known is not None and lemma not in known]
    if len(set(lemmas)) != len(lemmas):
        problems.append("%s: повтор в demonstratives" % where)
    if "kiekvienas" in lemmas and slot.get("number") != "sg":
        problems.append("%s: kiekvienas — только в предложениях с number: sg" % where)
    return problems


def _demonstrative_slot_problems(where, slot, slot_count, nouns, known=None):
    problems = _demonstratives_list_problems(where, slot, known)
    if slot.get("case") not in CASES6:
        problems.append("%s: неизвестный case '%s'" % (where, slot.get("case")))
    if slot.get("number") not in ("any", "sg", "pl"):
        problems.append("%s: у места с указательным number — any, sg или pl, а не '%s' (daug не бывает)"
                        % (where, slot.get("number")))
    for key in ("sem", "exclude", "numeral"):
        if key in slot:
            problems.append("%s: у места с указательным не бывает %s" % (where, key))
    if slot_count > 1:
        problems.append("%s: в шаблоне с указательным должно быть ровно одно место" % where)
    if "nouns" not in slot:
        problems.append("%s: нет nouns" % where)
    elif slot.get("number") in ("any", "sg", "pl"):
        problems += _nouns_list_problems(where, slot, nouns)
    if not str(slot.get("rule", "")).strip():
        problems.append("%s: пустой rule" % where)
    return problems


def _question_problems(t, tid):
    """The question flag: a template of the "question" kind has exactly one place with kas / niekas
    (one lemma) or with koks, kuris, kiekvienas + a noun; other templates never use these words."""
    flag = t.get("question")
    if flag is not None and flag is not True:
        return ["%s: question — только true" % tid]
    slots = list(t["slots"].values())
    used = set()
    for slot in slots:
        used |= set(slot.get("pronouns") or ()) & set(LITERAL_PRONOUNS)
        if slot.get("demonstrative") is True:
            used |= set(slot.get("demonstratives") or ()) & set(QUESTION_DEMONSTRATIVES)
    if flag is not True:
        return ["%s: слова %s только в шаблонах с question: true" % (tid, ", ".join(sorted(used)))] if used else []
    problems = []
    if len(slots) != 1:
        return ["%s: у question-шаблона ровно одно место" % tid]
    slot = slots[0]
    if "pronouns" in slot:
        lemmas = slot["pronouns"]
        if not (isinstance(lemmas, list) and len(lemmas) == 1 and lemmas[0] in LITERAL_PRONOUNS):
            problems.append("%s: у question-шаблона в pronouns одна лемма из %s" % (tid, " / ".join(LITERAL_PRONOUNS)))
    elif slot.get("demonstrative") is True:
        lemmas = slot.get("demonstratives")
        if not (isinstance(lemmas, list) and lemmas and
                (set(lemmas) <= {"koks", "kuris"} or lemmas == ["kiekvienas"])):
            problems.append("%s: у question-шаблона demonstratives — koks / kuris или один kiekvienas" % tid)
    else:
        problems.append("%s: question-шаблон без местоимения и без указательного + сущ." % tid)
    return problems


def validate_templates(templates, nouns, pronouns=(), demonstratives=None):
    """demonstratives: records of demonstratives.yaml (known lemmas for `demonstratives` lists); None skips that check."""
    problems = []
    known_pronouns = {p["lemma"] for p in pronouns}
    known_dems = None if demonstratives is None else {d["lemma_m"] for d in demonstratives}
    seen = set()
    for t in templates:
        tid = t.get("id")
        if tid in seen:
            problems.append("%s: повтор id" % tid)
        seen.add(tid)
        lt_set = set(_PLACEHOLDER.findall(t["lt"]))
        ru_problems, ru_set = _ru_problems(t)
        problems += ru_problems
        slot_set = set(t["slots"])
        problems += _question_problems(t, tid)
        if lt_set != ru_set or lt_set != slot_set:
            problems.append("%s: места не совпадают: в lt %s, в ru %s, в slots %s"
                            % (tid, _fmt(lt_set), _fmt(ru_set), _fmt(slot_set)))
        if len(slot_set) > MAX_SLOTS:
            problems.append("%s: больше %d мест" % (tid, MAX_SLOTS))
        for name, slot in t["slots"].items():
            where = "%s, слот %s" % (tid, name)
            if "pronouns" in slot:
                problems += _pronoun_slot_problems(where, slot, len(slot_set), known_pronouns)
                continue
            if slot.get("demonstrative") is True:
                problems += _demonstrative_slot_problems(where, slot, len(slot_set), nouns, known_dems)
                continue
            ok = True
            if slot.get("case") not in CASES6:
                problems.append("%s: неизвестный case '%s'" % (where, slot.get("case")))
            if "nouns" in slot and "sem" in slot:
                problems.append("%s: sem и nouns вместе не бывают: нужно ровно одно из двух" % where)
                ok = False
            elif "nouns" in slot:
                problems += _nouns_list_problems(where, slot, nouns)
                ok = False          # the list is checked word by word; no "at least 2" count
            elif not slot.get("sem"):
                problems.append("%s: пустой sem" % where)
                ok = False
            for cls in slot.get("sem") or []:
                if cls not in CLASSES:
                    problems.append("%s: неизвестный класс sem '%s'" % (where, cls))
                    ok = False
            if slot.get("numeral") is True:
                cap = slot.get("max")
                if "max" in slot and (type(cap) is not int or not 1 <= cap <= 1000):
                    problems.append("%s: max должен быть целым от 1 до 1000" % where)
                if "number" in slot:
                    problems.append("%s: у места с числительным не должно быть number" % where)
                if len(slot_set) > 1:
                    problems.append("%s: в шаблоне с числительным должно быть ровно одно место" % where)
            elif slot.get("number") not in NUMBER_RULES:
                problems.append("%s: неизвестный number '%s'" % (where, slot.get("number")))
                ok = False
            if not str(slot.get("rule", "")).strip():
                problems.append("%s: пустой rule" % where)
            if ok:
                found = len(eligible_nouns(slot, nouns))
                # no word of the build has the class (countries in a slice): the naturalness gate drops the template
                if found < 2 and any(set(slot["sem"]) & set(n["sem"]) for n in nouns):
                    problems.append("%s: подходящих слов %d, нужно не меньше 2" % (where, found))
    return problems


def fixed_words(template):
    text = _PLACEHOLDER.sub(" ", template["lt"])
    return [w for w in (w.strip(".,!?;:") for w in text.split()) if w]


def _primary(cell):
    return cell[0] if isinstance(cell, list) else cell


def _fill_form(fill, case):
    if "pronoun" in fill:
        return _primary(fill["pronoun"]["forms"][case])
    form = _primary(fill["noun"]["forms"][fill["number"]][case])
    if fill.get("adj"):         # a demonstrative stands before the noun, in the noun's gender
        form = "%s %s" % (_primary(fill["adj"]["forms"][fill["noun"]["gender"]][fill["number"]][case]), form)
    return form


def lt_sentence(template, fills):
    """Lithuanian sentence with every slot in the primary form of its case; first letter capitalized.

    A slot fill is {"noun": rec, "number": n[, "adj": demonstrative rec]} or {"pronoun": rec}.
    """
    words = {name: _fill_form(f, template["slots"][name]["case"]) for name, f in fills.items()}
    sentence = _PLACEHOLDER.sub(lambda m: words[m.group(1)], template["lt"])
    return sentence[0].upper() + sentence[1:]


def sample_fills(template, nouns, rng, n=3, pronouns=(), demonstratives=()):
    """Up to n fillings {slot: {"noun": rec, "number": n}} giving distinct sentences; slots get different nouns.

    A pronoun template gets one filling {slot: {"pronoun": rec}} per allowed pronoun, in list order (n ignored).
    A demonstrative template gets one filling {slot: {"noun", "number", "adj"}} per listed word, in list order
    (n ignored); the demonstrative (from the place's list, default tas, šis, šitas) and the number are random.
    """
    if has_demonstrative(template):
        (name, slot), = template["slots"].items()
        by_lemma = {w["lemma"]: w for w in eligible_nouns(slot, nouns)}
        words = [d for d in demonstratives if d["lemma_m"] in slot_demonstratives(slot)]
        return [{name: {"noun": by_lemma[lemma], "number": rng.choice(slot_numbers(slot, by_lemma[lemma])),
                        "adj": rng.choice(words)}}
                for lemma in slot["nouns"] if lemma in by_lemma]
    if has_pronoun(template):
        by_lemma = {p["lemma"]: p for p in pronouns}
        (name, slot), = template["slots"].items()
        return [{name: {"pronoun": by_lemma[lemma]}} for lemma in slot["pronouns"] if lemma in by_lemma]
    if has_numeral(template):
        return []       # numeral sentences take their number from the numeral: see node tools/numeral_samples.mjs
    pools = {name: eligible_nouns(slot, nouns) for name, slot in template["slots"].items()}
    result, seen = [], set()
    for _ in range(50 * n):
        if len(result) == n:
            break
        fills, used = {}, []
        for name, slot in template["slots"].items():
            options = [w for w in pools[name] if w["lemma"] not in used]
            if not options:
                break
            word = rng.choice(options)
            used.append(word["lemma"])
            fills[name] = {"noun": word, "number": rng.choice(slot_numbers(slot, word))}
        else:
            sentence = lt_sentence(template, fills)
            if sentence not in seen:
                seen.add(sentence)
                result.append(fills)
    return result


def sample_sentences(template, nouns, rng, n=3, pronouns=(), demonstratives=()):
    """Up to n distinct sentences; each slot gets a different eligible noun in its primary form."""
    return [lt_sentence(template, f) for f in sample_fills(template, nouns, rng, n, pronouns, demonstratives)]
