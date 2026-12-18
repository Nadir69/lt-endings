from pathlib import Path

import pytest
from kaikki import adj_forms, noun_forms, pick_entry, read_subset
from patterns import adj_distractors, adj_pattern, noun_distractors, noun_pattern, stem_prefix

SUBSET = Path(__file__).parents[2] / "data-src" / "kaikki-subset.jsonl"
DATA = read_subset(SUBSET)
# The subset holds the whole dictionary since stage 2a; these tests stay on the stage-1 slice (rule precision over
# all words is checked in stage 2a task 2).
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


def test_distractors_never_correct():
    for key in SLICE:
        correct = all_strings(forms_of(key).forms)
        for cell in iter_cells(distractors_of(key)):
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


# Empty cells are legal for "never correct", so pin coverage separately. Worst words today: gražus (22/28 cells
# non-empty), naktis, dantis (11/14), both about 79%; 75% is the largest round threshold that holds.
MIN_NON_EMPTY_SHARE = 0.75


@pytest.mark.parametrize("key", SLICE)
def test_distractor_coverage(key):
    cells = list(iter_cells(distractors_of(key)))
    non_empty = sum(1 for cell in cells if cell)
    assert non_empty >= MIN_NON_EMPTY_SHARE * len(cells), key


def test_soft_stem_distractors_drop_softening():
    d = noun_distractors("kelias", "n_as", noun("kelias"))
    assert "kelo" in d["sg"]["K"] and "kelui" in d["sg"]["N"]


def test_noun_pattern_plural_only_us():
    forms = {"pl": {"V": ["pietūs"], "N": ["pietums"]}}
    assert noun_pattern(forms) == "n_us"
    cells = {"pl": {c: ["x"] for c in "V K N G Į Vt Š".split()}}
    d = noun_distractors("pietūs", "n_us", cells)
    assert "sg" not in d and d["pl"]["N"]
