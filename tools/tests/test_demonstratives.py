import copy
from pathlib import Path

import pytest

from demonstratives import kaikki_demonstrative_forms, load_demonstratives, validate_demonstratives
from lt_text import strip_accents

ROOT = Path(__file__).parents[2]
REAL = load_demonstratives(ROOT / "data-src" / "demonstratives.yaml")
DUMP = ROOT / ".cache" / "kaikki-lt.jsonl"


def by_lemma(items):
    return {i["lemma_m"]: i for i in items}


def test_real_file_valid():
    assert validate_demonstratives(REAL) == []
    assert set(by_lemma(REAL)) == {"tas", "šis", "šitas"}
    assert [i["id"] for i in REAL] == ["dem_tas", "dem_šis", "dem_šitas"]
    assert all(i["demonstrative"] is True for i in REAL)


def test_variants_full_form_first():
    d = by_lemma(REAL)
    assert d["šitas"]["forms"]["m"]["sg"]["Vt"] == ["šitame", "šitam"]
    assert d["šitas"]["forms"]["f"]["sg"]["Vt"] == ["šitoje", "šitoj"]
    assert d["tas"]["forms"]["m"]["sg"]["Vt"] == "tame"


def test_every_form_starts_with_stem_prefix():
    for lemma, prefix in (("tas", "t"), ("šis", "š"), ("šitas", "šit")):
        item = by_lemma(REAL)[lemma]
        assert item["stem_prefix"] == prefix
        for g in item["forms"].values():
            for n in g.values():
                for cell in n.values():
                    assert all(f.startswith(prefix) for f in _as_list(cell))


def test_validation_catches_problems():
    items = copy.deepcopy(REAL)
    del by_lemma(items)["tas"]["forms"]["f"]["pl"]["K"]
    assert any("dem_tas" in p and "K" in p for p in validate_demonstratives(items))
    items = copy.deepcopy(REAL)
    by_lemma(items)["šis"]["forms"]["m"]["sg"]["N"] = ""
    assert any("dem_šis" in p and "N" in p for p in validate_demonstratives(items))
    items = copy.deepcopy(REAL)
    by_lemma(items)["šitas"]["stem_prefix"] = "x"
    assert any("dem_šitas" in p and "stem_prefix" in p for p in validate_demonstratives(items))
    items = copy.deepcopy(REAL)
    items.append(dict(copy.deepcopy(items[0]), lemma_m="anas", id="dem_anas"))
    assert any("anas" in p for p in validate_demonstratives(items))


def _as_list(cell):
    return cell if isinstance(cell, list) else [cell]


def test_matches_wiktionary():
    if not DUMP.exists():
        pytest.skip("no kaikki dump in .cache/")
    for item in REAL:
        source = kaikki_demonstrative_forms(DUMP, item["lemma_m"])
        for g in ("m", "f"):
            for n in ("sg", "pl"):
                mine = {c: _as_list(cell) for c, cell in item["forms"][g][n].items()}
                theirs = {c: forms for (sg, sn, c), forms in source.items() if (sg, sn) == (g, n)}
                assert mine == theirs, (item["lemma_m"], g, n)
                assert all(f == strip_accents(f) for forms in mine.values() for f in forms)
