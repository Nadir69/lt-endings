"""Forms by declension pattern for words without a Wiktionary table (stage 2a, design 5.2).

The ending tables are those of appendices A and B (`patterns.NOUN_ENDINGS`, `patterns.ADJ_ENDINGS`) without the
vocative (Š is not built for these words in 2a). A word whose rule is not certain gets `notes` and is deferred.
"""
import re
from collections import namedtuple

from kaikki import CASES7
from patterns import ADJ_ENDINGS, NOUN_ENDINGS

RuleResult = namedtuple("RuleResult", "forms pattern gender number notes")

CASES6 = [c for c in CASES7 if c != "Š"]

_SOFTEN = {"t": "č", "d": "dž"}
_HARDEN = (("dž", "d"), ("č", "t"))
# Vowels after "i" that make t/d soft (tėčio, žvakių, plačiam). Not "e": "ie" is a diphthong (platiems, tiesiems).
_SOFTENING_VOWELS = set("aąęėoouųū")

# Adjectives whose -is masculine plural is V -i, N -iems (appendix B note; spec 2.3).
_ADJ_IS_SHORT_PL = ("esnis", "didelis")

_PROPER = {"Name", "Surn", "Patr", "Geox", "Orgn", "Trad", "Abbr"}
_FEMININE_MARK = re.compile(r"\((?:[^)]*[\s,])?(?:ж|жен)\.?\s*\)")      # «(ж.)», «(организации, ж.)»


def _harden(stem):
    """Underlying stem of a soft lemma: svečias -> svet, dukterėčia -> dukterėt (č/dž come back by `_attach`)."""
    for soft, hard in _HARDEN:
        if stem.endswith(soft):
            return stem[:-len(soft)] + hard
    return stem


def _attach(stem, ending, soft):
    """Stem + ending: a soft stem puts "i" before an ending that has none (kelio, but kelyje, tušti), then
    t/d + i + vowel -> č/dž + i + vowel."""
    if soft and not ending.startswith(("i", "y")):
        ending = "i" + ending
    if stem[-1:] in _SOFTEN and ending[:1] == "i" and ending[1:2] in _SOFTENING_VOWELS:
        stem = stem[:-1] + _SOFTEN[stem[-1]]
    return stem + ending


def _block(stem, endings, soft, lemma=None, overrides=None):
    """{case: [form]} for the six cases; `lemma` is kept as written in V."""
    out = {}
    for case in CASES6:
        ending = (overrides or {}).get(case, endings[case])
        out[case] = [_attach(stem, ending, soft)]
    if lemma is not None:
        out["V"] = [lemma]
    return out


# ---------------------------------------------------------------- nouns

# (lemma ending, pattern, number, soft, gender); checked from the longest ending to the shortest
_NOUN_SHAPES = [
    ("iai", "n_as", "pl", True, "m"),
    ("ios", "n_a", "pl", True, "f"),
    ("ius", "n_ius", "sg", False, "m"),
    ("ias", "n_as", "sg", True, "m"),
    ("ai", "n_as", "pl", False, "m"),
    ("os", "n_a", "pl", False, "f"),
    ("ės", "n_e", "pl", False, "f"),
    ("ūs", "n_us", "pl", False, "m"),
    ("us", "n_us", "sg", False, "m"),
    ("as", "n_as", "sg", False, "m"),
    ("ys", "n_is", "sg", False, "m"),
    ("is", "n_is", "sg", False, "m"),
    ("ia", "n_a", "sg", True, "f"),
    ("a", "n_a", "sg", False, "f"),
    ("ė", "n_e", "sg", False, "f"),
]

# Pronominal (definite) forms are substantivized adjectives (miegamasis), not nouns of these types.
_NOUN_UNSUPPORTED = ("asis", "ysis", "oji")


def _ru_masculine_animate(ru):
    """True if the Russian gloss names a male person or animal, or is a common-gender word («коллега»): the most
    likely nominative noun parse of its first word is animate and masculine. «(ж.)» in the gloss settles it."""
    from russian import _best, _morph, ru_lemma
    if _FEMININE_MARK.search(ru):
        return False
    words = ru_lemma(ru).split()
    if not words:
        return False
    parses = [p for p in _morph().parse(words[0])
              if "NOUN" in p.tag and "nomn" in p.tag and not (_PROPER & p.tag.grammemes)]
    best = _best([p for p in parses if p.normal_form == p.word] or parses)
    return best is not None and best.tag.animacy == "anim" and bool({"masc", "ms-f"} & best.tag.grammemes)


def rule_noun(lemma, ru, overrides):
    """Forms of a noun by the ending of its lemma; None if the type is not supported by rules."""
    overrides = overrides or {}
    if " " in lemma or lemma.endswith(_NOUN_UNSUPPORTED):
        return None
    plural_only = lemma in (overrides.get("plural_only") or [])
    if plural_only and lemma.endswith("ys"):
        shape = ("ys", "n_is3", "pl", False, "f")
    else:
        shape = next((s for s in _NOUN_SHAPES if lemma.endswith(s[0])), None)
    if shape is None:
        return None
    end, pattern, number, soft, gender = shape
    stem = lemma[:-len(end)]
    if soft:
        stem = _harden(stem)
    if not stem:
        return None
    notes = []
    table = NOUN_ENDINGS[pattern]
    if number == "sg":
        sg_over, pl_table = None, table["pl"]
        if pattern == "n_as":
            sg_over = {"Vt": "yje" if soft else "uje" if stem.endswith("j") else "e"}
        if pattern == "n_us" and stem.endswith("j"):
            pl_table = NOUN_ENDINGS["n_as"]["pl"]          # muziejus, tramvajus: pl. muziejai, muziejams
        forms = {"sg": _block(stem, table["sg"], soft, lemma, sg_over),
                 "pl": _block(stem, pl_table, soft)}
        num = "both"
    else:
        forms = {"pl": _block(stem, table["pl"], soft, lemma)}
        num = "pl_only"
    if pattern == "n_is3":
        notes.append("-ys (ж. р., только мн. ч.): Kilm. мн. ч. бывает -ių и -ų (durų, grindų) — правило не уверено")
    if gender == "f" and _ru_masculine_animate(ru):
        notes.append("род неясен: окончание ж. р., а русский перевод «%s» — одушевлённое слово м. р." % ru)
    return RuleResult(forms, pattern, gender, num, notes)


# ---------------------------------------------------------------- adjectives

# (masculine ending, feminine ending, pattern, soft)
_ADJ_SHAPES = [
    ("ias", "ia", "a_as", True),
    ("as", "a", "a_as", False),
    ("us", "i", "a_us", False),
    ("is", "ė", "a_is", False),
]

# Participles and pronominal forms decline by their own tables (miręs, ištekėjusi, baigiamasis).
_ADJ_UNSUPPORTED = ("ęs", "usi", "ąs", "asis", "ysis", "usis", "oji", "ioji")


def feminine_lemma(lemma_m, f_suffix):
    """Feminine lemma from the word-list entry (`geras, -a` -> gera, `tuščias, -ia` -> tuščia); None if the
    suffix does not fit any supported shape."""
    suffix = f_suffix.lstrip("-")
    for m_end, f_end, _, _ in _ADJ_SHAPES:
        if lemma_m.endswith(m_end) and suffix == f_end:
            return lemma_m[:-len(m_end)] + f_end
    return None


def rule_adj(lemma_m, lemma_f, overrides):
    """Forms of an adjective by its masculine and feminine lemmas; None if the type is not supported."""
    if not lemma_m or not lemma_f or lemma_m.endswith(_ADJ_UNSUPPORTED) or lemma_f.endswith(_ADJ_UNSUPPORTED):
        return None
    shape = next((s for s in _ADJ_SHAPES if lemma_m.endswith(s[0]) and lemma_f.endswith(s[1])
                  and lemma_m[:-len(s[0])] == lemma_f[:-len(s[1])]), None)
    if shape is None:
        return None
    m_end, f_end, pattern, soft = shape
    stem = lemma_m[:-len(m_end)]
    if soft:
        stem = _harden(stem)
    if not stem:
        return None
    table = ADJ_ENDINGS[pattern]
    pl_over = None
    if pattern == "a_is" and lemma_m.endswith(_ADJ_IS_SHORT_PL):
        pl_over = {"V": "i", "N": "iems"}
    forms = {
        "m": {"sg": _block(stem, table["m"]["sg"], soft, lemma_m), "pl": _block(stem, table["m"]["pl"], soft, None,
                                                                               pl_over)},
        "f": {"sg": _block(stem, table["f"]["sg"], soft, lemma_f), "pl": _block(stem, table["f"]["pl"], soft)},
    }
    return RuleResult(forms, pattern, None, "both", [])


def derive_ne(lemma, base_lemma, base_forms):
    """Forms of a ne- word from the Wiktionary forms of its base (nepatogus <- patogus), without Š."""
    if lemma != "ne" + base_lemma:
        raise ValueError("%r is not ne + %r" % (lemma, base_lemma))

    def walk(d):
        return {k: (["ne" + v for v in val] if isinstance(val, list) else walk(val))
                for k, val in d.items() if k != "Š"}
    return walk(base_forms)


# ---------------------------------------------------------------- ispell-lt

def _strings(forms):
    out = []
    for value in forms.values():
        out += value if isinstance(value, list) else _strings(value)
    return out


def rival_forms(lemma, result):
    """Forms of the other type a lemma of this shape may have. A masculine -is noun (brolis) and a feminine one of
    the third declension (naktis) look the same; if ispell-lt accepts the third-declension K sg (-ies), the type is
    unclear."""
    if result.pattern == "n_is" and lemma.endswith("is"):
        return [lemma[:-2] + "ies"]
    return []


def spelling_notes(results, dict_base):
    """{key: [notes]} for rule results {key: (lemma, RuleResult)}: forms ispell-lt rejects and rival forms it
    accepts. One Hunspell run for all words. Keys without problems are absent."""
    from spelling import check_spelling
    words = set()
    for lemma, result in results.values():
        words.update(_strings(result.forms))
        words.update(rival_forms(lemma, result))
    bad = check_spelling(sorted(words), dict_base)
    notes = {}
    for key, (lemma, result) in results.items():
        out = []
        rejected = sorted({f for f in _strings(result.forms) if f in bad})
        if rejected:
            out.append("ispell-lt отклонил: %s" % ", ".join(rejected))
        accepted = [f for f in rival_forms(lemma, result) if f not in bad]
        if accepted:
            out.append("тип неясен: ispell-lt принимает и форму III склонения (ж. р.?) %s" % ", ".join(accepted))
        if out:
            notes[key] = out
    return notes
