import copy
from pathlib import Path

from numerals import load_numerals, numeral_prefix, validate_numerals

ROOT = Path(__file__).parents[2]
REAL = load_numerals(ROOT / "data-src" / "numerals.yaml")


def by_value(items):
    return {i["value"]: i for i in items}


def test_prefix_never_leaves_empty_ending():
    n = by_value(REAL)
    assert numeral_prefix(n[4]["forms"]["m"]) == "ketur"
    assert numeral_prefix(n[2]["forms"]["m"]) == "d"
    assert numeral_prefix(n[2]["forms"]["f"]) == "dv"


def test_validate_reports_missing_value_and_case():
    items = [i for i in copy.deepcopy(REAL) if i["value"] != 1000]
    assert any("1000" in p for p in validate_numerals(items))
    items = copy.deepcopy(REAL)
    del by_value(items)[3]["forms"]["f"]["Vt"]
    assert any("num_3" in p and "Vt" in p for p in validate_numerals(items))
    items = copy.deepcopy(REAL)
    by_value(items)[5]["forms"]["m"]["K"] = ""
    assert any("num_5" in p and "m.K" in p for p in validate_numerals(items))
    items = copy.deepcopy(REAL)
    by_value(items)[5]["forms"]["m"]["K"] = ["penkių", ""]
    assert any("num_5" in p and "m.K" in p for p in validate_numerals(items))


def test_real_file_is_valid():
    assert validate_numerals(REAL) == []
    n = by_value(REAL)
    assert len(REAL) == 29 and 22 not in n
    assert n[2]["forms"]["m"]["V"] == "du" and n[2]["forms"]["f"]["V"] == "dvi"
    assert "trijuose" in n[3]["forms"]["m"]["Vt"] and "trijose" in n[3]["forms"]["f"]["Vt"]
    assert n[20]["forms"]["m"]["G"] == "dvidešimt" and n[20]["forms"]["m"]["K"][0] == "dvidešimties"
    # no gender -> f is a copy of m
    assert n[11]["forms"]["f"] == n[11]["forms"]["m"] and n[100]["forms"]["f"]["Vt"] == "šimte"
