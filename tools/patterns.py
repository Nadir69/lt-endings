"""Declension patterns, distractors and stem prefix (spec 3.1, appendices A and B)."""
import os

from kaikki import CASES7


def _table(sg, pl):
    return {"sg": dict(zip(CASES7, sg.split())), "pl": dict(zip(CASES7, pl.split()))}


# Appendix A: first alternative of each cell, order V K N G Į Vt Š.
# Soft stems keep "i" in the base (kelias -> keli), so "(i)X" is stored as the hard ending X.
NOUN_ENDINGS = {
    "n_as": _table("as o ui ą u yje y", "ai ų ams us ais uose ai"),
    "n_is": _table("is io iui į iu yje i", "iai ių iams ius iais iuose iai"),
    "n_ius": _table("ius iaus iui ių iumi iuje iau", "iai ių iams ius iais iuose iai"),
    "n_us": _table("us aus ui ų umi uje au", "ūs ų ums us umis uose ūs"),
    "n_uo": _table("uo ens eniui enį eniu enyje enie", "enys enų enims enis enimis enyse enys"),
    "n_a": _table("a os ai ą a oje a", "os ų oms as omis ose os"),
    "n_e": _table("ė ės ei ę e ėje e", "ės ių ėms es ėmis ėse ės"),
    "n_is3": _table("is ies iai į imi yje ie", "ys ių ims is imis yse ys"),
    "n_er": _table("ė ers eriai erį eria eryje erie", "erys erų erims eris erimis eryse erys"),
}

# Appendix B: gender columns; the appendix has no vocative, so Š = V.


def _adj(sg, pl):
    return {
        "sg": dict(zip(CASES7, (sg + " " + sg.split()[0]).split())),
        "pl": dict(zip(CASES7, (pl + " " + pl.split()[0]).split())),
    }


ADJ_ENDINGS = {
    "a_as": {"m": _adj("as o am ą u ame", "i ų iems us ais uose"),
             "f": _adj("a os ai ą a oje", "os ų oms as omis ose")},
    "a_is": {"m": _adj("is io iam į iu iame", "iai ių iams ius iais iuose"),
             "f": _adj("ė ės ei ę e ėje", "ės ių ėms es ėmis ėse")},
    "a_us": {"m": _adj("us aus iam ų iu iame", "ūs ių iems ius iais iuose"),
             "f": _adj("i ios iai ią ia ioje", "ios ių ioms ias iomis iose")},
}

NEIGHBOURS = {
    "n_is": ["n_is3", "n_as"], "n_is3": ["n_is", "n_e"], "n_as": ["n_is"],
    "n_a": ["n_e"], "n_e": ["n_a"],
    "n_us": ["n_ius"], "n_ius": ["n_us"],
    "n_uo": ["n_er"], "n_er": ["n_uo"],
    "a_as": ["a_us", "a_is"], "a_us": ["a_as"], "a_is": ["a_as"], "a_part": ["a_as"],
}

MAX_DISTRACTORS = 2

# V endings to strip when taking the base of a lemma (extra alternatives of a cell).
_NOUN_V_STRIP = {"n_is": ("is", "ys"), "n_er": ("ė", "uo", "is")}
# Plural-only -iai keeps the "i" in the base (akini-), so the hard endings without it give "akinų" (cf. kelias).
_NOUN_PL_V_STRIP = {"n_as": ("ai",), "n_is": ("iai",)}


def noun_pattern(forms):
    """Pattern of a noun from V/K sg (V/N pl for plural-only words)."""
    if "sg" not in forms:
        v, n = forms["pl"]["V"][0], forms["pl"]["N"][0]
        if v.endswith("ys") and n.endswith("ims"):
            return "n_is3"
        if v.endswith("ūs") and n.endswith("ums"):
            return "n_us"
        for end, pattern in (("ės", "n_e"), ("os", "n_a"), ("ai", "n_as")):
            if v.endswith(end):
                return pattern
        raise ValueError("no declension pattern for plural-only %r/%r" % (v, n))
    v, k = forms["sg"]["V"][0], forms["sg"]["K"][0]
    if k.endswith("ers"):
        return "n_er"
    if v.endswith("uo") and k.endswith("ens"):
        return "n_uo"
    if v.endswith("ius") and k.endswith("iaus"):
        return "n_ius"
    if v.endswith("us") and k.endswith("aus"):
        return "n_us"
    if v.endswith("as") and k.endswith("o"):
        return "n_as"
    if v.endswith(("is", "ys")) and k.endswith("io"):
        return "n_is"
    if v.endswith("is") and k.endswith("ies"):
        return "n_is3"
    if v.endswith("a") and k.endswith("os"):
        return "n_a"
    if v.endswith("ė") and k.endswith("ės"):
        return "n_e"
    raise ValueError("no declension pattern for %r (K %r)" % (v, k))


def adj_pattern(lemma_m, template):
    if template == "lt-decl-dalyvis":
        return "a_part"
    if lemma_m.endswith("us"):
        return "a_us"
    if lemma_m.endswith("is"):
        return "a_is"
    return "a_as"


def _strip(word, endings, lemma):
    for end in sorted(endings, key=len, reverse=True):
        if word.endswith(end):
            return word[:-len(end)]
    raise ValueError("%r does not end with %s" % (lemma, "/".join(endings)))


def _join(base, ending):
    if base.endswith("i") and ending.startswith("i"):
        ending = ending[1:]
    return base + ending


def _numbers_distractors(base, patterns, endings_of, forms, correct, own=None):
    """`own`: pattern of the word itself; for a soft stem (base ends in "i") its hard endings on the base without
    that "i" serve as the last candidate source (the learner error "kelo" for "kelio")."""
    out = {}
    sources = [(base, p) for p in patterns]
    if own and base.endswith("i"):
        sources.append((base[:-1], own))
    for number, cells in forms.items():
        out[number] = {}
        for case in cells:
            chosen = []
            for src_base, pattern in sources:
                cand = _join(src_base, endings_of(pattern)[number][case])
                if cand not in correct and cand not in chosen:
                    chosen.append(cand)
                if len(chosen) == MAX_DISTRACTORS:
                    break
            out[number][case] = chosen
    return out


def _all_strings(forms):
    out = set()
    for value in forms.values():
        if isinstance(value, list):
            out.update(value)
        else:
            out |= _all_strings(value)
    return out


def noun_distractors(lemma, pattern, forms):
    """Wrong forms by neighbouring declension types, shaped like `forms`, <= 2 per cell.
    A cell without any surviving candidate gets an empty list."""
    number = "sg" if "sg" in forms else "pl"
    table = NOUN_ENDINGS[pattern]
    own_v = table[number]["V"]
    strip = (_NOUN_V_STRIP if number == "sg" else _NOUN_PL_V_STRIP).get(pattern, (own_v,))
    base = _strip(lemma, set(strip) | {own_v}, lemma)
    return _numbers_distractors(base, NEIGHBOURS[pattern], lambda p: NOUN_ENDINGS[p], forms, _all_strings(forms),
                                 own=pattern)


def adj_distractors(lemma_m, pattern, forms):
    """Like noun_distractors, per gender ({"m": {...}, "f": {...}})."""
    if pattern == "a_part":
        k = forms["m"]["sg"]["K"][0]
        if not k.endswith("io"):
            raise ValueError("participle %r: unexpected K %r" % (lemma_m, k))
        base = k[:-2]
    else:
        base = _strip(lemma_m, (ADJ_ENDINGS[pattern]["m"]["sg"]["V"],), lemma_m)
    correct = _all_strings(forms)
    return {
        gender: _numbers_distractors(base, NEIGHBOURS[pattern], lambda p, g=gender: ADJ_ENDINGS[p][g],
                                     forms[gender], correct,
                                     own=None if pattern == "a_part" else pattern)
        for gender in forms
    }


def stem_prefix(forms):
    """Longest common prefix of all strings of all cells and variants (both genders for adjectives)."""
    return os.path.commonprefix(sorted(_all_strings(forms)))
