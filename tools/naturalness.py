"""The naturalness gate (stage 2a): a word enters a sentence, and an adjective stands with a noun, only when that
combination was reviewed and approved.

Decisions live in `data-src/naturalness.yaml` plus every `data-src/naturalness/*.yaml` / `*.yml` (one file per
review batch; the same template or adjective in two files, or a key repeated in one file, is an error):

    miega:                        # template id
      text: 1a2b3c4d              # text_key(template): decisions of a template whose text changed do not count
      a:                          # place
        ok: [mergaitė, {draugas: sg}]     # {lemma: sg|pl}: only in this number
        no: [stalas]
        doubt: [katė]             # a comment on the line explains the doubt (shown in the report)
    adjectives:
      a_geras: {ok: [namas], no: [gripas], doubt: []}     # adjective id; nouns by lemma, no number

`sem` (and an adjective's tags) only propose candidates; `ok` alone lets a pair through, never `no`, `doubt` or a
candidate nobody reviewed. Places with an explicit `nouns` list and pronoun places are not gated.

Hand-picked adjective pairs live in `data-src/picked/*.yaml` / `*.yml`, words by lemma (adjectives by lemma_m):

    nouns: {obelis: [senas, didelis]}        # new noun -> adjectives
    adjectives: {languotas: [skara]}         # new adjective -> nouns

A picked pair counts as `ok` (listed on either side); no pair of a key word is unreviewed (`[]`: looked, none fit).
"""
import hashlib
import re
from pathlib import Path

import yaml
from templates import candidates, eligible_nouns, slot_numbers

LISTS = ("ok", "no", "doubt")
NUMBERS = ("sg", "pl")
ADJECTIVES = "adjectives"
PICKED = ("nouns", "adjectives")
MIN_WORDS = 2           # a template whose gated place has fewer approved (regular) words is not published

__all__ = ["adj_candidates", "approved", "candidates", "doubt_notes", "doubts", "gate_adjectives", "gate_templates",
           "is_gated", "load_naturalness", "needed_nouns", "template_decisions", "text_key", "unreviewed",
           "validate_naturalness"]


def text_key(template):
    """8 hex digits of sha1 over the Lithuanian and Russian text: a changed sentence voids its decisions."""
    return hashlib.sha1(("%s\n%s" % (template["lt"], template["ru"])).encode("utf-8")).hexdigest()[:8]


def is_gated(slot):
    """A place filled from `sem` candidates: only these places take `approved`."""
    return "sem" in slot and "nouns" not in slot and "pronouns" not in slot


def adj_candidates(adj, nouns):
    """Nouns an adjective's tags propose (the JS adjectivesFor rule): 'any', or a tag among the noun's `sem`."""
    tags = adj.get("tags") or []
    return [n for n in nouns if "any" in tags or set(tags) & set(n["sem"])]


def _entry(item, with_number=True):
    """(lemma, number or None) of a list item `lemma` / `{lemma: sg|pl}`; None if malformed."""
    if isinstance(item, str) and item:
        return item, None
    if with_number and isinstance(item, dict) and len(item) == 1:
        (lemma, number), = item.items()
        if isinstance(lemma, str) and number in NUMBERS:
            return lemma, number
    return None


def _lemmas(decisions, name):
    return [e[0] for e in map(_entry, (decisions or {}).get(name) or []) if e]


def _reviewed(decisions):
    return {lemma for name in LISTS for lemma in _lemmas(decisions, name)}


def _raw(slot):
    return {k: v for k, v in slot.items() if k != "approved"}


def approved(slot, nouns, decisions):
    """[{"lemma", "numbers"}] for the slot's candidates in `ok` (in `nouns` order); numbers are the place's numbers
    for the word, narrowed by `{lemma: sg|pl}`. decisions: the place's {ok, no, doubt} or None."""
    ok = dict(e for e in map(_entry, (decisions or {}).get("ok") or []) if e)
    slot = _raw(slot)
    numeral = slot.get("numeral") is True
    out = []
    for n in candidates(slot, nouns):
        if n["lemma"] not in ok:
            continue
        numbers = [x for x in (list(NUMBERS) if numeral else slot_numbers(slot, n)) if ok[n["lemma"]] in (None, x)]
        if numbers:
            out.append({"lemma": n["lemma"], "numbers": numbers})
    return out


def unreviewed(slot, nouns, decisions):
    """Lemmas of the slot's candidates found in none of ok / no / doubt."""
    seen = _reviewed(decisions)
    return [n["lemma"] for n in candidates(_raw(slot), nouns) if n["lemma"] not in seen]


def template_decisions(data, template):
    """The template's decisions, or None when there are none or its text changed since the review."""
    rec = data["templates"].get(template["id"])
    return rec if isinstance(rec, dict) and str(rec.get("text")) == text_key(template) else None


def gate_templates(templates, nouns, data):
    """Give every gated place its `approved` list; drop a template with a gated place of fewer than MIN_WORDS
    approved regular words. Returns (kept templates, info) where info has
    no_words [(id, {place: approved count})], text_changed [id], unreviewed [(id, {place: [lemma]})]."""
    kept, info = [], {"no_words": [], "text_changed": [], "unreviewed": []}
    for t in templates:
        gated = {name: slot for name, slot in t["slots"].items() if is_gated(slot)}
        if not gated:
            kept.append(t)
            continue
        decisions = template_decisions(data, t)
        if decisions is None and t["id"] in data["templates"]:
            info["text_changed"].append(t["id"])
        todo = {}
        for name, slot in gated.items():
            place = (decisions or {}).get(name)
            slot["approved"] = approved(slot, nouns, place)
            left = unreviewed(slot, nouns, place)
            if left:
                todo[name] = left
        if todo:
            info["unreviewed"].append((t["id"], todo))
        counts = {name: len(eligible_nouns(slot, nouns)) for name, slot in gated.items()}
        if any(c < MIN_WORDS for c in counts.values()):
            info["no_words"].append((t["id"], counts))
            continue
        kept.append(t)
    return kept, info


def gate_adjectives(adjectives, nouns, data):
    """Set every adjective's `exclude`: its tag candidates neither in `ok` nor picked.
    Returns [(id, [unreviewed lemma])]."""
    picked = data.get("picked") or {}
    by_noun, by_adj = picked.get("nouns", {}), picked.get("adjectives", {})
    out = []
    for a in adjectives:
        decisions = data["adjectives"].get(a["id"])
        ok, seen = set(_lemmas(decisions, "ok")), _reviewed(decisions)
        ok |= set(by_adj.get(a["lemma_m"], [])) | {noun for noun, adjs in by_noun.items() if a["lemma_m"] in adjs}
        cands = [n["lemma"] for n in adj_candidates(a, nouns)]
        a["exclude"] = [lemma for lemma in cands if lemma not in ok]
        looked = a["lemma_m"] in by_adj
        out.append((a["id"], [lemma for lemma in cands
                              if not (looked or lemma in ok or lemma in seen or lemma in by_noun)]))
    return out


def needed_nouns(templates, gate, adj_todo):
    """Lemmas to publish: those a place of the published templates takes (`approved` or an explicit `nouns` list) and
    those with an unreviewed pair (tools/review_dump.py reads the built nouns). gate, adj_todo: what gate_templates
    and gate_adjectives returned."""
    slots = [slot for t in templates for slot in t["slots"].values()]
    todo = [left for _, places in gate["unreviewed"] for left in places.values()] + [left for _, left in adj_todo]
    return ({a["lemma"] for slot in slots for a in slot.get("approved", [])}
            | {lemma for slot in slots for lemma in slot.get("nouns", [])}
            | {lemma for left in todo for lemma in left})


def _lists_problems(where, decisions, cands, built, known_nouns, slot=None):
    """Problems of one place's (slot given) or one adjective's {ok, no, doubt}."""
    if not isinstance(decisions, dict):
        return ["%s: нужен словарь ok / no / doubt" % where]
    problems = ["%s: неизвестный список '%s' (только %s)" % (where, k, " / ".join(LISTS))
                for k in decisions if k not in LISTS]
    cand_lemmas = {n["lemma"] for n in cands}
    seen = {}
    for name in LISTS:
        items = decisions.get(name) or []
        if not isinstance(items, list):
            problems.append("%s: %s — не список" % (where, name))
            continue
        for item in items:
            entry = _entry(item, with_number=slot is not None)
            if entry is None:
                problems.append("%s: непонятная запись %r в %s (нужно слово%s)"
                                % (where, item, name, " или {слово: sg|pl}" if slot is not None else ""))
                continue
            lemma, number = entry
            if lemma in seen:
                problems.append("%s: '%s' в двух списках или дважды (%s и %s)" % (where, lemma, seen[lemma], name))
                continue
            seen[lemma] = name
            if lemma not in built:
                if known_nouns is None or lemma not in known_nouns:
                    problems.append("%s: неизвестное слово '%s'" % (where, lemma))
                continue                    # a word-list word this build did not make (slice build, deferred)
            if lemma not in cand_lemmas:
                problems.append("%s: '%s' не кандидат (устаревшая запись: sem, exclude или число)" % (where, lemma))
            elif number is not None and slot.get("numeral") is True:
                problems.append("%s: '%s': у места с числительным число не ограничивают" % (where, lemma))
            elif number is not None and number not in slot_numbers(_raw(slot), built[lemma]):
                problems.append("%s: '%s': число %s месту не подходит" % (where, lemma, number))
    return problems


def _picked_problems(data, nouns, adjectives, known_nouns, known_adjs):
    """Problems of the picked pairs: an unknown word, a pair the tags do not propose, a pair in `no` / `doubt`."""
    picked = data.get("picked") or {}
    adjs = {a["lemma_m"]: a for a in adjectives}
    # section -> (built items by lemma, known lemmas this build did not make); known_adjs are ids, "a_" + list lemma,
    # and a built adjective goes by its lemma_m only (a_ištekėjusi: ištekėjęs)
    made = {a["id"] for a in adjectives}
    words = {"nouns": (nouns, known_nouns or set()),
             "adjectives": (adjs, {key[len("a_"):] for key in set(known_adjs or ()) - made})}
    problems = []
    for section, other in (PICKED, PICKED[::-1]):
        for key, values in picked.get(section, {}).items():
            where = "naturalness: picked, %s, %s" % (section, key)
            for name, lemma in [(section, key)] + [(other, v) for v in values]:
                built, known = words[name]
                if lemma not in built and lemma not in known:
                    problems.append("%s: неизвестное слово '%s'" % (where, lemma))
            for value in values:
                noun_lemma, adj_lemma = (key, value) if section == "nouns" else (value, key)
                noun, adj = nouns.get(noun_lemma), adjs.get(adj_lemma)
                if noun is None or adj is None:     # unknown (reported above) or not made by this build
                    continue
                pair = "пара '%s' + '%s'" % (adj_lemma, noun_lemma)
                if not adj_candidates(adj, [noun]):
                    problems.append("%s: %s не кандидат по тегам" % (where, pair))
                decisions = data["adjectives"].get(adj["id"])
                problems += ["%s: %s уже стоит в %s" % (where, pair, name) for name in ("no", "doubt")
                             if isinstance(decisions, dict) and noun_lemma in _lemmas(decisions, name)]
    return problems


def validate_naturalness(data, templates, nouns, adjectives, known_nouns=None, known_adjs=None):
    """Problems: unknown template / place / adjective / word, a place that is not gated, a malformed entry, a lemma in
    two lists, a lemma that is no longer a candidate (stale). known_nouns / known_adjs: lemmas / adjective ids of the
    word lists; a decision about a known word this build did not make is skipped."""
    problems = []
    by_id = {t["id"]: t for t in templates}
    built = {n["lemma"]: n for n in nouns}
    for tid, rec in data["templates"].items():
        where = "naturalness: %s" % tid
        t = by_id.get(tid)
        if t is None:
            problems.append("%s: неизвестный шаблон" % where)
            continue
        if not isinstance(rec, dict):
            problems.append("%s: нужен словарь {text, места}" % where)
            continue
        if not rec.get("text"):
            problems.append("%s: нет text (ключ текста шаблона)" % where)
        for name, decisions in rec.items():
            if name == "text":
                continue
            slot = t["slots"].get(name)
            if slot is None:
                problems.append("%s: нет места '%s'" % (where, name))
            elif not is_gated(slot):
                problems.append("%s, место %s: место со списком nouns или местоимением не проверяется" % (where, name))
            else:
                problems += _lists_problems("%s, место %s" % (where, name), decisions,
                                            candidates(slot, nouns), built, known_nouns, slot)
    adjs = {a["id"]: a for a in adjectives}
    for key, decisions in data["adjectives"].items():
        where = "naturalness: adjectives, %s" % key
        adj = adjs.get(key)
        if adj is None:
            if known_adjs is None or key not in known_adjs:
                problems.append("%s: неизвестное прилагательное (ключ — id, например a_geras)" % where)
            continue
        problems += _lists_problems(where, decisions, adj_candidates(adj, nouns), built, known_nouns)
    return problems + _picked_problems(data, built, adjectives, known_nouns, known_adjs)


class _Loader(yaml.SafeLoader):
    """YAML without implicit booleans: `no:` is the list name, not false (YAML 1.1 reads no / on / yes as bool);
    a key repeated in one mapping is an error, not "the last one wins"."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, "повтор ключа '%s'" % key, key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep)


_Loader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def _yaml(text):
    return yaml.load(text, Loader=_Loader)


_COMMENT = re.compile(r"(?:^|\s)#\s?(.*)$")
_KEY = re.compile(r"^([^\s:#'\"{\[-][^:]*?|'[^']*'|\"[^\"]*\"):(?:\s+(.*))?$")


def _split_comment(line):
    m = _COMMENT.search(line)
    return (line[:m.start()], m.group(1).strip()) if m else (line, "")


def _doubt_lemmas(value):
    items = value if isinstance(value, list) else [value]
    return [e[0] for e in map(_entry, items) if e]


def doubt_notes(text):
    """{(template id or 'adjectives', place or adjective id, lemma): comment} for the `doubt` items of a naturalness
    file: the comment on the item's line (it covers every item of a flow list), else the comment line just above."""
    notes, stack, pending = {}, [], ""

    def record(lemmas, note):
        if note and len(stack) == 3 and stack[2][1] == "doubt":
            for lemma in lemmas:
                notes[(stack[0][1], stack[1][1], lemma)] = note

    for line in text.splitlines():
        content, comment = _split_comment(line)
        if not content.strip():
            if comment:
                pending = comment
            continue
        indent = len(content) - len(content.lstrip(" "))
        body = content.strip()
        if body.startswith("- "):
            try:
                value = _yaml(body[2:])
            except yaml.YAMLError:
                value = None
            record(_doubt_lemmas(value), comment or pending)
            pending = ""
            continue
        m = _KEY.match(body)
        if not m:
            pending = ""
            continue
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, m.group(1).strip("'\"")))
        rest = (m.group(2) or "").strip()
        if rest:
            try:
                value = _yaml(rest)
            except yaml.YAMLError:
                value = None
            if stack[-1][1] == "doubt":
                record(_doubt_lemmas(value), comment or pending)
            elif isinstance(value, dict) and "doubt" in value:      # a: {ok: [...], doubt: [...]}  # note
                stack.append((indent + 1, "doubt"))
                record(_doubt_lemmas(value["doubt"]), comment or pending)
                stack.pop()
        pending = ""
    return notes


def _yaml_files(folder):
    if folder is None or not Path(folder).is_dir():
        return []
    return sorted(f for f in Path(folder).iterdir() if f.suffix in (".yaml", ".yml"))


def _read(f):
    """(text, mapping) of one YAML file."""
    text = f.read_text(encoding="utf-8")
    try:
        raw = _yaml(text) or {}
    except yaml.YAMLError as e:
        raise ValueError("%s: %s" % (f, e))
    if not isinstance(raw, dict):
        raise ValueError("%s: файл должен быть словарём (ключ: значение)" % f)
    return text, raw


def _load_picked(folder):
    picked, seen = {name: {} for name in PICKED}, {}
    for f in _yaml_files(folder):
        for section, rec in _read(f)[1].items():
            if section not in PICKED:
                raise ValueError("%s: неизвестный раздел '%s' (только %s)" % (f, section, " / ".join(PICKED)))
            if not isinstance(rec, dict):
                raise ValueError("%s: %s — нужен словарь {слово: [слова]}" % (f, section))
            for key, values in rec.items():
                if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                    raise ValueError("%s: %s, %s — нужен список слов" % (f, section, key))
                if (section, key) in seen:
                    raise ValueError("naturalness: picked, %s в двух файлах: %s и %s"
                                     % (key, seen[section, key], f.name))
                seen[section, key] = f.name
                picked[section][key] = values
    return picked


def load_naturalness(path, dir_path=None, picked_dir=None):
    """Decisions of `path` plus every *.yaml / *.yml in dir_path (missing files are fine). Returns
    {"templates": {id: rec}, "adjectives": {id: rec}, "notes": {(id, place, lemma): comment}, "files": {id: file},
    "picked": {"nouns": {lemma: [lemma_m]}, "adjectives": {lemma_m: [lemma]}} (from picked_dir)}.
    Raises ValueError when a template, an adjective or a picked word is in two files, a key repeats inside one file,
    or a file is not of its shape."""
    files = [Path(path)] if Path(path).is_file() else []
    files += _yaml_files(dir_path)
    data = {"templates": {}, "adjectives": {}, "notes": {}, "files": {}, "picked": _load_picked(picked_dir)}
    for f in files:
        text, raw = _read(f)
        for key, rec in raw.items():
            if key == ADJECTIVES:
                if not isinstance(rec, dict):
                    raise ValueError("%s: adjectives — нужен словарь {id прилагательного: решения}" % f)
                for adj, decisions in rec.items():
                    _put(data, "adjectives", "adjectives:" + str(adj), adj, decisions, f)
            else:
                _put(data, "templates", key, key, rec, f)
        data["notes"].update(doubt_notes(text))
    return data


def _put(data, section, file_key, key, rec, f):
    if file_key in data["files"]:
        raise ValueError("naturalness: %s в двух файлах: %s и %s" % (key, data["files"][file_key], f.name))
    data["files"][file_key] = f.name
    data[section][key] = rec


def doubts(data):
    """[(where, lemma, note)] for every `doubt` item, templates first."""
    out = []
    for tid, rec in data["templates"].items():
        for name, decisions in (rec or {}).items() if isinstance(rec, dict) else ():
            if name != "text" and isinstance(decisions, dict):
                out += [("%s, место %s" % (tid, name), lemma, data["notes"].get((tid, name, lemma), ""))
                        for lemma in _lemmas(decisions, "doubt")]
    for adj, decisions in data["adjectives"].items():
        if isinstance(decisions, dict):
            out += [(adj, lemma, data["notes"].get((ADJECTIVES, adj, lemma), ""))
                    for lemma in _lemmas(decisions, "doubt")]
    return out
