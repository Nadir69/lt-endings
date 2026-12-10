from pathlib import Path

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
