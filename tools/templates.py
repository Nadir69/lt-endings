"""Sentence templates: loading, validation and sample sentences (spec 3.3)."""
import re

import yaml

CASES6 = ("V", "K", "N", "G", "Į", "Vt")
CLASSES = ("person", "animal", "place", "building", "room", "container", "furniture", "opening", "plant", "food",
           "drink", "clothing", "body", "transport", "object", "document", "time", "event", "topic")
NUMBER_RULES = ("any", "sg", "pl", "daug")
MAX_SLOTS = 2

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


def slot_numbers(slot, noun):
    """Numbers (sg/pl) the noun may take in the slot. The same rule lives in the JS app."""
    available = list(_AVAILABLE[noun["number"]])
    countable = noun.get("countable") is not False
    if not countable:
        available = [n for n in available if n == "sg"]
    rule = slot["number"]
    if rule == "sg":
        return [n for n in available if n == "sg"]
    if rule == "pl":
        return [n for n in available if n == "pl"]
    if rule == "daug":
        return [n for n in available if n == ("pl" if countable else "sg")]
    return available


def eligible_nouns(slot, nouns):
    return [n for n in nouns
            if set(n["sem"]) & set(slot["sem"])
            and n["lemma"] not in slot.get("exclude", [])
            and not n["irregular"]
            and slot_numbers(slot, n)]


def _fmt(names):
    return ", ".join("{%s}" % n for n in sorted(names)) or "нет"


def validate_templates(templates, nouns):
    problems = []
    seen = set()
    for t in templates:
        tid = t.get("id")
        if tid in seen:
            problems.append("%s: повтор id" % tid)
        seen.add(tid)
        lt_set = set(_PLACEHOLDER.findall(t["lt"]))
        ru_set = set(_PLACEHOLDER.findall(t["ru"]))
        slot_set = set(t["slots"])
        if lt_set != ru_set or lt_set != slot_set:
            problems.append("%s: места не совпадают: в lt %s, в ru %s, в slots %s"
                            % (tid, _fmt(lt_set), _fmt(ru_set), _fmt(slot_set)))
        if len(slot_set) > MAX_SLOTS:
            problems.append("%s: больше %d мест" % (tid, MAX_SLOTS))
        for name, slot in t["slots"].items():
            where = "%s, слот %s" % (tid, name)
            ok = True
            if slot.get("case") not in CASES6:
                problems.append("%s: неизвестный case '%s'" % (where, slot.get("case")))
            if not slot.get("sem"):
                problems.append("%s: пустой sem" % where)
                ok = False
            for cls in slot.get("sem") or []:
                if cls not in CLASSES:
                    problems.append("%s: неизвестный класс sem '%s'" % (where, cls))
                    ok = False
            if slot.get("number") not in NUMBER_RULES:
                problems.append("%s: неизвестный number '%s'" % (where, slot.get("number")))
                ok = False
            if not str(slot.get("rule", "")).strip():
                problems.append("%s: пустой rule" % where)
            if ok:
                found = len(eligible_nouns(slot, nouns))
                if found < 2:
                    problems.append("%s: подходящих слов %d, нужно не меньше 2" % (where, found))
    return problems


def fixed_words(template):
    text = _PLACEHOLDER.sub(" ", template["lt"])
    return [w for w in (w.strip(".,!?;:") for w in text.split()) if w]


def _primary(cell):
    return cell[0] if isinstance(cell, list) else cell


def sample_sentences(template, nouns, rng, n=3):
    """Up to n distinct sentences; each slot gets a different eligible noun in its primary form."""
    pools = {name: eligible_nouns(slot, nouns) for name, slot in template["slots"].items()}
    result, seen = [], set()
    for _ in range(50 * n):
        if len(result) == n:
            break
        chosen, used = {}, []
        for name, slot in template["slots"].items():
            options = [w for w in pools[name] if w["lemma"] not in used]
            if not options:
                break
            word = rng.choice(options)
            used.append(word["lemma"])
            number = rng.choice(slot_numbers(slot, word))
            chosen[name] = _primary(word["forms"][number][slot["case"]])
        else:
            sentence = _PLACEHOLDER.sub(lambda m: chosen[m.group(1)], template["lt"])
            sentence = sentence[0].upper() + sentence[1:]
            if sentence not in seen:
                seen.add(sentence)
                result.append(sentence)
    return result
