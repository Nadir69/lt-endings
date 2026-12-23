"""Russian translation agreeing in case, number, gender and animacy (spec 3.4).

The generator inflects the Russian glosses with pymorphy3; the app only assembles the stored forms
(public/js/tasks.js repeats `render_ru` rule for rule).
"""
import functools
import re

RU_CASES = ("им", "род", "дат", "вин", "тв", "пр", "мест")
ADJ_CELLS = ("им", "род", "дат", "вин_од", "вин_неод", "тв", "пр")

_CASE = {"им": "nomn", "род": "gent", "дат": "datv", "вин": "accs", "тв": "ablt", "пр": "loct", "мест": "loc2"}
_NUMBER = {"sg": "sing", "pl": "plur"}
_GENDER = {"masc": "m", "femn": "f", "neut": "n", "ms-f": "m"}
_ADJ_KEYS = {"m": {"masc", "sing"}, "f": {"femn", "sing"}, "n": {"neut", "sing"}, "pl": {"plur"}}


RU_TOKEN = re.compile(r"\{([^{}]*)\}")
_RU_SLOT = re.compile(r"([A-Za-z0-9_]+):([^|:@]+)")
_RU_LITERAL = re.compile(r'([A-Za-z0-9_]+)="([^"]*)"')
_RU_CHOICE = re.compile(r"([^|:@]*(?:\|[^|:@]*)+)([:@])([A-Za-z0-9_]+)")


@functools.lru_cache(maxsize=None)
def _morph():
    """The analyzer, created on first use: importing this module (and templates.py) does not load pymorphy3."""
    import pymorphy3
    return pymorphy3.MorphAnalyzer()


def _norm(word):
    return word.lower().replace("ё", "е")


def ru_lemma(ru):
    """First meaning: notes in brackets dropped, synonyms after `,` / `;` dropped."""
    return re.split(r"[,;]", re.sub(r"\([^)]*\)", "", ru))[0].strip()


def _best(parses):
    return max(parses, key=lambda p: p.score) if parses else None


def _noun_parses(word):
    return [p for p in _morph().parse(word)
            if "NOUN" in p.tag and "nomn" in p.tag and _norm(p.normal_form) == _norm(word)]


def _adj_parse(word, grammemes):
    return _best([p for p in _morph().parse(word)
                  if ({"ADJF", "PRTF"} & p.tag.grammemes) and grammemes <= p.tag.grammemes
                  and _norm(p.word) == _norm(word)])


def _gender(tag):
    """m/f/n; common gender (ms-f, «коллега») counts as m. None if the parse has no gender."""
    return next((_GENDER[g] for g in _GENDER if g in tag.grammemes), None)


def _describe(p):
    return "%s %s" % (_gender(p.tag) or "?", "од." if p.tag.animacy == "anim" else "неод.")


def _inflect(parse, grammemes):
    """Lowercase form, None if pymorphy3 has none. The second locative falls back to the ordinary one."""
    form = parse.inflect(grammemes)
    if form is None and "loc2" in grammemes:
        form = parse.inflect((grammemes - {"loc2"}) | {"loct"})
    return form.word.lower() if form else None


def _unknown(word, parses, problems):
    if parses and not any(p.is_known for p in parses):
        problems.append("«%s» нет в словаре pymorphy3, формы угаданы" % word)


def noun_ru(word):
    """Russian noun forms {sg|pl: {case: form}} plus gender and animacy of the chosen parse.

    A gloss of several words is inflected word by word: the first noun is the head (gender, animacy),
    adjectives and participles in the nominative follow it, other words stay as written. Such a gloss is always
    reported with all its forms, since the word-by-word rule is often wrong («рабочий стол»).
    """
    problems = []
    words = word.split()
    nouns = [_noun_parses(w) for w in words]
    adjs = [_adj_parse(w, {"nomn"}) for w in words]
    heads = [i for i, ps in enumerate(nouns) if ps]
    # head: the first word that can only be a noun («хлеб» in «черный хлеб»), else the first noun
    head_i = next((i for i in heads if adjs[i] is None), heads[0] if heads else None)
    if len(heads) > 1:
        problems.append("главным может быть любое из слов %s; выбрано «%s»"
                        % (", ".join(words[i] for i in heads), words[head_i]))
    parsed = []                     # per word: pymorphy3 parse to inflect, or None to keep the word as is
    head = None
    for i, w in enumerate(words):
        if i == head_i:
            p = head = _best(nouns[i])
            _unknown(w, nouns[i], problems)
            others = {_describe(q) for q in nouns[i] if _describe(q) != _describe(p)}
            if others:
                problems.append("неоднозначно, выбран %s (%s); есть ещё: %s"
                                % (_describe(p), p.tag, ", ".join(sorted(others))))
        else:
            p = adjs[i] or _best(nouns[i])
            if p is None and len(words) > 1:
                parses = _morph().parse(w)
                nominative = [q for q in parses if ({"NOUN", "ADJF", "PRTF"} & q.tag.grammemes) and "nomn" in q.tag]
                if nominative:
                    problems.append("«%s» оставлено как есть, хотя есть разбор в им. п. (%s)"
                                    % (w, nominative[0].tag))
                elif not any(q.is_known for q in parses):
                    problems.append("«%s» не разобрано, оставлено как есть" % w)
        parsed.append(p)
    if head is None:
        problems.append("не разобрано, все формы = «%s»" % word)
        return {"ru_forms": {n: {c: word for c in RU_CASES} for n in _NUMBER},
                "ru_gender": "m", "ru_animate": False, "problems": _in_gloss(word, problems)}

    gender = _gender(head.tag)
    if gender is None:
        problems.append("род не определён (%s), взят м. р." % head.tag)
        gender = "m"
    animate = head.tag.animacy == "anim"
    numbers = ("sg",) if "Sgtm" in head.tag else ("sg", "pl")
    forms = {}
    for number in numbers:
        forms[number] = {}
        for case in RU_CASES:
            grams = {_NUMBER[number], _CASE[case]}
            out = []
            for w, p in zip(words, parsed):
                form = None
                if p is not None:
                    # an adjective's accusative masc. sg. / pl. follows the head's animacy
                    agree = case == "вин" and "NOUN" not in p.tag and (number == "pl" or "masc" in p.tag)
                    extra = {"anim" if animate else "inan"} if agree else set()
                    form = _inflect(p, grams | extra)
                    if form is None:
                        problems.append("нет формы %s.%s у «%s», оставлено «%s»" % (number, case, w, w))
                    elif w[0].isupper():
                        form = form[0].upper() + form[1:]
                out.append(form or w)
            forms[number][case] = " ".join(out)
    if "pl" not in forms:
        forms["pl"] = dict(forms["sg"])
        problems.append("нет мн. ч. (Sgtm), мн. ч. = ед. ч.")
    if len(words) > 1:
        problems.append("многословный перевод — проверить: " + "; ".join(
            "%s: %s" % (label, ", ".join("%s %s" % (c, forms[n][c]) for c in RU_CASES))
            for n, label in (("sg", "ед."), ("pl", "мн."))))
    return {"ru_forms": forms, "ru_gender": gender, "ru_animate": animate, "problems": _in_gloss(word, problems)}


def _in_gloss(word, problems):
    """Problems of a several-word gloss name the gloss."""
    return ["«%s»: %s" % (word, p) for p in problems] if len(word.split()) > 1 else problems


def loc2_notes(forms, skip=()):
    """Second locative unlike the ordinary one: «в лесу» is right, «в дому», «на столу» are not.

    `skip` holds (number, "мест") cells set by hand in overrides.ru_forms.
    """
    return ["второй предложный: %s «%s» (пр «%s») — проверить" % (n, forms[n]["мест"], forms[n]["пр"])
            for n in ("sg", "pl") if (n, "мест") not in skip and forms[n]["мест"] != forms[n]["пр"]]


def adj_ru(word):
    """Russian adjective (or participle) forms {m|f|n|pl: {им, род, дат, вин_од, вин_неод, тв, пр}}."""
    problems = []
    p = _adj_parse(word, {"masc", "sing", "nomn"})
    if p is None:
        problems.append("не разобрано, все формы = «%s»" % word)
        return {"ru_forms": {k: {c: word for c in ADJ_CELLS} for k in _ADJ_KEYS}, "problems": problems}
    _unknown(word, [p], problems)
    forms = {}
    for key, base in _ADJ_KEYS.items():
        cells = {}
        for cell in ADJ_CELLS:
            grams = set(base)
            if cell.startswith("вин"):
                grams.add("accs")
                if key in ("m", "pl"):
                    grams.add("anim" if cell == "вин_од" else "inan")
            else:
                grams.add(_CASE[cell])
            form = _inflect(p, grams)
            if form is None:
                problems.append("нет формы %s.%s, оставлено «%s»" % (key, cell, word))
            cells[cell] = form or word
        forms[key] = cells
    return {"ru_forms": forms, "problems": problems}


def parse_ru_token(body):
    """`a:вин` → ("slot", "a", "вин"); `спит|спят:a` → (":", "a", [...]); `в|на@a` → ("@", "a", [...]);
    `a="кем"` → ("literal", "a", "кем"): ready Russian text for a place without ru_forms (kas, niekas)."""
    m = _RU_SLOT.fullmatch(body)
    if m:
        return "slot", m.group(1), m.group(2)
    m = _RU_LITERAL.fullmatch(body)
    if m:
        return "literal", m.group(1), m.group(2)
    m = _RU_CHOICE.fullmatch(body)
    if m:
        return m.group(2), m.group(3), m.group(1).split("|")
    return None


def ru_number(fill):
    """sg / pl of the Russian words; None for a numeral place (the `{спит|спят:a}` choice then takes the plural)."""
    return fill["noun"].get("ru_number") or fill.get("number")


def ru_noun_cell(value, case, animate=False):
    """(number, case) of the Russian noun after the numeral `value` in the place's case (numerals.js ruNounCell)."""
    if value == 1000:
        return "pl", "род"
    last, teen = value % 10, 11 <= value % 100 <= 14
    one = last == 1 and value % 100 != 11
    two_to_four = 2 <= last <= 4 and not teen
    if case == "им" or (case == "вин" and not animate):
        return ("sg", case) if one else ("sg", "род") if two_to_four else ("pl", "род")
    if case == "вин":
        return ("sg", case) if one else ("sg", "род") if two_to_four and value > 4 else ("pl", "род")
    return ("sg" if one else "pl"), case


_ADJ_GEN_SG = re.compile(r"(ого|его|ой|ей)$")
_ADJ_GEN_PL = re.compile(r"(ых|их)$")


def ru_paucal(sg, pl):
    """The phrase after 2-4 where the noun takes the genitive singular: an adjective (also a noun declined like one,
    «пирожное») takes the genitive plural — «2 чайных ложки», «2 пирожных». sg / pl: the genitive singular / plural
    of the whole phrase; a word whose two forms end like an adjective's takes the plural one."""
    sg_words, pl_words = sg.split(" "), pl.split(" ")
    if len(sg_words) != len(pl_words):         # never in the data: tests check every built noun
        return sg
    return " ".join(p if _ADJ_GEN_SG.search(s) and _ADJ_GEN_PL.search(p) else s for s, p in zip(sg_words, pl_words))


def _numeral_phrase(noun, value, case):
    """«(2 чайных ложки)»: digits and the noun in the form the Russian numeral requires."""
    number, cell = ru_noun_cell(value, case, noun["ru_animate"])
    forms = noun["ru_forms"]
    if (number, cell) == ("sg", "род") and case != "род":
        return "(%d %s)" % (value, ru_paucal(forms["sg"]["род"], forms["pl"]["род"]))
    return "(%d %s)" % (value, forms[number][cell])


def _pronoun_phrase(rec, arg):
    """`дат` → ru_forms; `дат+н` → ru_forms_n (3rd person after a preposition), else ru_forms."""
    if "ru_forms" not in rec:
        raise ValueError("у местоимения %s нет ru_forms: перевод — готовым текстом {a=\"…\"}" % rec["lemma"])
    case, plus, _ = arg.partition("+")
    forms = rec.get("ru_forms_n") if plus and rec.get("ru_forms_n") else rec["ru_forms"]
    return "(%s)" % forms[case]


def _phrase(fill, case):
    if "pronoun" in fill:
        return _pronoun_phrase(fill["pronoun"], case)
    if "num" in fill:
        return _numeral_phrase(fill["noun"], fill["num"], case)
    noun, adj, number = fill["noun"], fill.get("adj"), ru_number(fill)
    words = [noun["ru_forms"][number][case]]
    if adj:
        cell = "пр" if case == "мест" else case
        if cell == "вин":
            cell = "вин_од" if noun["ru_animate"] else "вин_неод"
        words.insert(0, adj["ru_forms"]["pl" if number == "pl" else noun["ru_gender"]][cell])
    return "(%s)" % " ".join(words)


def render_ru(template, fills):
    """Template `ru` with every slot filled: fills = {slot: {"noun": rec, "number": "sg"|"pl", "adj": rec|None}},
    {slot: {"noun": rec, "num": value}} (a numeral place) or {slot: {"pronoun": rec}} (token `{a:дат}` /
    `{a:дат+н}`)."""
    def token(m):
        parsed = parse_ru_token(m.group(1))
        if parsed is None:                  # validate_templates rejects it; left as written, as in the app
            return m.group(0)
        kind, name, arg = parsed
        fill = fills[name]
        if kind == "literal":
            return "(%s)" % arg
        if kind == "slot":
            return _phrase(fill, arg)
        if kind == ":":
            return arg[0] if ru_number(fill) == "sg" else arg[1]
        return arg[1] if fill["noun"].get("ru_na") else arg[0]

    text = euphony(RU_TOKEN.sub(token, template["ru"]))
    return re.sub(r"[^\W\d_]", lambda m: m.group().upper(), text, count=1)


# Preposition euphony (Розенталь; project 6.3, moved into 2a): only a one-letter preposition right before a filled
# word «(…)», its capital kept. с/в → со/во before the same group of letters + consonant (с, з, ш, ж / в, ф); с, к, в →
# со, ко, во before the whole words of _EUPHONY_WORDS only (the case matters: «ко дню», but «к дням», «в дне»,
# «к дворцу», «с дворцом», «в сон»); о → об before а, о, у, э, и, обо before мне, всём, всех, всё. к before к/г +
# consonant stays («к кровати»). с → со also before щ and льв- («со щенком», «со львом»).
_CONSONANTS = "бвгджзйклмнпрстфхцчшщ"
_EUPHONY_GROUP = {"с": "сзшж", "в": "вф", "к": ""}
_EUPHONY_WORDS = {
    "к": set("дню сну снам двору мне всему всем всей второму второй вторым".split()),
    "в": set("сне снах сны дворе дворах двор двора дворы дворце дворцах "
             "мне всём всей всех всё вторник второй втором второе вторую вторые вторых".split()),
    "с": set("сном снами двором дворами мной всем всеми всей всего всех второй второго вторым вторыми вторых".split()),
}
_EUPHONY = re.compile(r"(?<![\w-])([сСкКвВоО]) \(([^\W\d_][\w-]*)")


def _euphonic(prep, word):
    p, w = prep.lower(), word.lower()
    if p == "о":
        if w in ("мне", "всём", "всех", "всё"):
            return "обо"
        return "об" if w[0] in "аоуэи" else "о"
    if len(w) > 1 and w[0] in _EUPHONY_GROUP[p] and w[1] in _CONSONANTS:
        return p + "о"
    if w in _EUPHONY_WORDS[p] or p == "с" and w.startswith(("щ", "льв")):
        return p + "о"
    return p


def euphony(text):
    """«с (студентом)» → «со (студентом)», «о (огурце)» → «об (огурце)»; the rest of the text as is."""
    def fix(m):
        prep = _euphonic(m.group(1), m.group(2))
        if m.group(1).isupper():
            prep = prep[0].upper() + prep[1:]
        return "%s (%s" % (prep, m.group(2))
    return _EUPHONY.sub(fix, text)
