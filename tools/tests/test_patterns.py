from pathlib import Path

import pytest
from kaikki import adj_forms, noun_forms, pick_entry, read_subset
from patterns import adj_distractors, adj_pattern, noun_distractors, noun_pattern, stem_prefix
from rules import feminine_lemma, rule_adj, rule_noun
from wordlists import parse_adjectives, parse_nouns

SUBSET = Path(__file__).parents[2] / "data-src" / "kaikki-subset.jsonl"
DATA = read_subset(SUBSET)
STAGE1 = set((SUBSET.parent / "stage1-words.txt").read_text(encoding="utf-8").split())
SLICE = sorted(k for k in DATA if k[0] in STAGE1)


def forms_of(key):
    word, pos = key
    entry = pick_entry(DATA[key])[0]
    return noun_forms(entry) if pos == "noun" else adj_forms(entry)


def noun(word):
    return noun_forms(pick_entry(DATA[(word, "noun")])[0]).forms


def adj(word):
    return adj_forms(pick_entry(DATA[(word, "adj")])[0]).forms


def distractors_of(key):
    word, pos = key
    f = forms_of(key)
    if pos == "noun":
        lemma = f.forms["sg"]["V"][0] if "sg" in f.forms else word
        return noun_distractors(lemma, noun_pattern(f.forms), f.forms)
    return adj_distractors(word, adj_pattern(word, f.template), f.forms)


def iter_cells(d):
    """Yield every cell (list of strings) of a forms-shaped dict, nouns or adjectives."""
    for value in d.values():
        if isinstance(value, list):
            yield value
        else:
            for cell in iter_cells(value):
                yield cell


def all_strings(d):
    return {s for cell in iter_cells(d) for s in cell}


NAKTIS, MAMA, AKMUO, DUKTE = noun("naktis"), noun("mama"), noun("akmuo"), noun("duktė")
GERAS, GRAZUS = adj("geras"), adj("gražus")


@pytest.mark.parametrize("word,expected", [
    ("draugas", "n_as"), ("kelias", "n_as"), ("brolis", "n_is"), ("medis", "n_is"), ("vaisius", "n_ius"),
    ("sūnus", "n_us"), ("akmuo", "n_uo"), ("duktė", "n_er"), ("mama", "n_a"), ("kolega", "n_a"),
    ("mergaitė", "n_e"), ("dėdė", "n_e"), ("katė", "n_e"), ("virtuvė", "n_e"),
    ("naktis", "n_is3"), ("dantis", "n_is3"), ("durys", "n_is3"),
    ("traukinys", "n_is"), ("lova", "n_a"), ("parduotuvė", "n_e"), ("koncertas", "n_as")])
def test_noun_pattern(word, expected):
    assert noun_pattern(noun(word)) == expected


def test_noun_pattern_unknown_raises():
    with pytest.raises(ValueError):
        noun_pattern({"sg": {"V": ["xyz"], "K": ["xyzq"]}})


def test_adj_pattern():
    assert adj_pattern("geras", "lt-decl-adj") == "a_as"
    assert adj_pattern("gražus", "lt-decl-adj") == "a_us"
    assert adj_pattern("medinis", "lt-decl-adj-2") == "a_is"
    assert adj_pattern("didelis", "lt-decl-adj-2") == "a_is"
    assert adj_pattern("pavargęs", "lt-decl-dalyvis") == "a_part"


def test_distractors_examples():
    assert "naktio" in noun_distractors("naktis", "n_is3", NAKTIS)["sg"]["K"]
    assert "mamės" in noun_distractors("mama", "n_a", MAMA)["sg"]["K"]
    assert "gražo" in adj_distractors("gražus", "a_us", GRAZUS)["m"]["sg"]["K"]


def test_distractors_shape_follows_forms():
    d = noun_distractors("naktis", "n_is3", NAKTIS)
    assert set(d) == set(NAKTIS)
    assert set(d["sg"]) == set(NAKTIS["sg"])
    g = adj_distractors("geras", "a_as", GERAS)
    assert set(g) == {"m", "f"} and set(g["f"]["pl"]) == set(GERAS["f"]["pl"])


def _built_wiktionary(key):
    """Forms, distractors of a Wiktionary word as the generator builds it; None if the build would not take it."""
    if pick_entry(DATA[key])[0] is None:
        return None
    try:
        forms = forms_of(key).forms
        if any(not cell for cell in iter_cells(forms)) or "—" in all_strings(forms):
            return None
        return forms, distractors_of(key)
    except (ValueError, IndexError, TypeError):
        return None


def _rule_words():
    """Words of lists 01/02 without a Wiktionary table whose forms the rules give without notes (ispell-lt, which the
    build also runs, can only defer more of them)."""
    wl = Path(__file__).parents[2] / "data-src" / "wordlists"
    out = {}
    for row in parse_nouns(wl / "01_nouns.md"):
        if pick_entry(DATA.get((row.lemma, "noun"), []))[0] is None:
            r = rule_noun(row.lemma, row.ru, {"plural_only": ["sultys"]})
            if r is not None and not r.notes:
                out[(row.lemma, "noun")] = (r.forms, noun_distractors(row.lemma, r.pattern, r.forms))
    for row in parse_adjectives(wl / "02_adjectives.md"):
        lemma_f = feminine_lemma(row.lemma_m, row.f_suffix)
        if pick_entry(DATA.get((row.lemma_m, "adj"), []))[0] is None and lemma_f:
            r = rule_adj(row.lemma_m, lemma_f, {})
            if r is not None and not r.notes:
                out[(row.lemma_m, "adj")] = (r.forms, adj_distractors(row.lemma_m, r.pattern, r.forms))
    return out


BUILT = {k: v for k, v in ((k, _built_wiktionary(k)) for k in sorted(DATA)) if v is not None}
BUILT.update(_rule_words())


def test_built_words_cover_the_dictionary():
    assert len(BUILT) > 900


def test_distractors_never_correct():
    for key, (forms, distractors) in BUILT.items():
        correct = all_strings(forms)
        for cell in iter_cells(distractors):
            assert len(cell) <= 2 and len(set(cell)) == len(cell), key
            assert not (set(cell) & correct), key


def test_distractors_drop_double_i():
    d = noun_distractors("kelias", "n_as", noun("kelias"))
    assert all("ii" not in s for cell in iter_cells(d) for s in cell)


def test_pl_only_distractors():
    durys = noun("durys")
    d = noun_distractors("durys", "n_is3", durys)
    assert "sg" not in d and d["pl"]["K"] == ["durių"]


def test_stem_prefix():
    assert stem_prefix(NAKTIS) == "nak"
    assert stem_prefix(AKMUO) == "akm"
    assert stem_prefix(DUKTE) == "dukt"   # brief said "duk", but every form starts with "dukt"
    assert stem_prefix(GERAS) == "ger"


# Empty cells are legal for "never correct", so pin coverage separately, over every built word (Wiktionary and by
# rule). Worst words: gražus-type a_us (22/28 cells non-empty) and the n_is3 nouns (13/14); 75% is the largest round
# threshold that holds.
MIN_NON_EMPTY_SHARE = 0.75


def test_distractor_coverage():
    weak = []
    for key, (forms, distractors) in sorted(BUILT.items()):
        cells = list(iter_cells(distractors))
        non_empty = sum(1 for cell in cells if cell)
        if non_empty < MIN_NON_EMPTY_SHARE * len(cells):
            weak.append("%s %d/%d" % (key[0], non_empty, len(cells)))
    assert not weak, "few distractors: " + ", ".join(weak)


def test_plural_only_soft_distractors():
    d = noun_distractors("akiniai", "n_as", noun("akiniai"))
    assert all(d["pl"][c] for c in d["pl"])
    assert "akinų" in d["pl"]["K"]


def test_third_declension_distractors():
    d = noun_distractors("akis", "n_is3", noun("akis"))
    assert sum(1 for c in iter_cells(d) if c) >= 13
    assert "akė" in d["sg"]["V"] and "akę" in d["sg"]["G"]


def test_soft_stem_distractors_drop_softening():
    d = noun_distractors("kelias", "n_as", noun("kelias"))
    assert "kelo" in d["sg"]["K"] and "kelui" in d["sg"]["N"]


def test_noun_pattern_plural_only_us():
    forms = {"pl": {"V": ["pietūs"], "N": ["pietums"]}}
    assert noun_pattern(forms) == "n_us"
    cells = {"pl": {c: ["x"] for c in "V K N G Į Vt Š".split()}}
    d = noun_distractors("pietūs", "n_us", cells)
    assert "sg" not in d and d["pl"]["N"]
