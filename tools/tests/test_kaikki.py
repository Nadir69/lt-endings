from pathlib import Path

import pytest
from kaikki import adj_forms, noun_forms, pick_entry, read_subset

FIXTURE = Path(__file__).parent / "fixtures" / "kaikki-sample.jsonl"


def entry(word, pos):
    return pick_entry(read_subset(FIXTURE)[(word, pos)])[0]


def test_noun_naktis():
    nf = noun_forms(entry("naktis", "noun"))
    assert nf.gender == "f" and nf.number == "both"
    assert nf.forms["sg"]["K"] == ["nakties"]
    assert nf.forms["sg"]["N"] == ["nakčiai"]
    assert nf.forms["pl"]["K"] == ["naktų", "nakčių"]
    assert nf.forms["pl"]["G"] == ["naktis"]


def test_noun_durys_plural_only():
    nf = noun_forms(entry("durys", "noun"))
    assert nf.number == "pl_only" and "sg" not in nf.forms
    assert nf.forms["pl"]["K"] == ["durų"]


def test_countable():
    assert noun_forms(entry("naktis", "noun")).countable is True
    assert noun_forms(entry("durys", "noun")).countable is True
    s = noun_forms(entry("sveikata", "noun"))
    assert s.countable is False and s.number == "sg_only"


def test_noun_dede_masculine():
    assert noun_forms(entry("dėdė", "noun")).gender == "m"


def test_noun_dukte_variants():
    assert noun_forms(entry("duktė", "noun")).forms["sg"]["Į"] == ["dukteria", "dukterimi"]


def test_adj_geras_positive_only():
    f = adj_forms(entry("geras", "adj")).forms
    assert f["m"]["sg"]["V"] == ["geras"]          # не gerèsnis
    assert f["m"]["pl"]["V"] == ["geri"]
    assert f["f"]["sg"]["G"] == ["gerą"]
    assert f["m"]["sg"]["Vt"] == ["gerame"]


def test_adj_didelis_and_participle():
    d = adj_forms(entry("didelis", "adj")).forms
    assert d["m"]["pl"]["V"] == ["dideli"] and d["m"]["pl"]["N"] == ["dideliems"]
    p = adj_forms(entry("pavargęs", "adj")).forms
    assert p["m"]["sg"]["K"] == ["pavargusio"]
    assert p["f"]["sg"]["N"] == ["pavargusiai"]
    assert p["m"]["pl"]["N"] == ["pavargusiems"]


def test_pick_entry_skips_entries_without_table():
    e, ambiguous = pick_entry(read_subset(FIXTURE)[("sūnus", "noun")])
    assert e is not None and not ambiguous
    assert noun_forms(e).forms["sg"]["K"] == ["sūnaus"]


@pytest.mark.parametrize("word,gender,number", [("ledai", "m", "pl_only"), ("vilna", "f", "both"),
                                                ("metai", "m", "pl_only"), ("pietūs", "m", "pl_only")])
def test_noun_head_without_lt_noun_template(word, gender, number):
    nf = noun_forms(entry(word, "noun"))
    assert nf.gender == gender and nf.number == number


def test_noun_gender_from_head_arg():
    assert noun_forms(entry("vilna", "noun")).forms["sg"]["K"] == ["vilnos"]
    assert noun_forms(entry("ledai", "noun")).forms["pl"]["K"] == ["ledų"]


def test_noun_gender_unknown_raises():
    e = {"head_templates": [{"name": "head", "args": {"1": "lt", "2": "noun"}}],
         "inflection_templates": [{"name": "lt-decl-noun-unc",
                                   "args": {"1": "xys", "2": "x", "3": "x", "4": "x", "5": "x", "6": "x", "7": "x",
                                            "pl": "1"}}]}
    with pytest.raises(ValueError, match="gender"):
        noun_forms(e)
