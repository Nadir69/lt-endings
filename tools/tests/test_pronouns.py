import copy
from pathlib import Path

import pytest

from lt_text import strip_accents
from pronouns import kaikki_pronoun_forms, load_pronouns, validate_pronouns

ROOT = Path(__file__).parents[2]
REAL = load_pronouns(ROOT / "data-src" / "pronouns.yaml")
DUMP = ROOT / ".cache" / "kaikki-lt.jsonl"


def by_lemma(items):
    return {i["lemma"]: i for i in items}


def test_real_file_valid():
    assert validate_pronouns(REAL) == []
    assert set(by_lemma(REAL)) == {"aš", "tu", "jis", "ji", "mes", "jūs", "jie", "jos", "savęs", "kas", "niekas",
                                  "kažkas", "viskas"}
    assert len(REAL) == 13
    assert by_lemma(REAL)["jūs"]["id"] == "pron_jūs"


def test_variants_full_form_first():
    p = by_lemma(REAL)
    assert p["aš"]["forms"]["Į"] == ["manimi", "manim"]
    assert p["aš"]["forms"]["Vt"] == ["manyje", "many"]
    assert p["savęs"]["forms"]["Į"] == ["savimi", "savim"]
    assert "V" not in p["savęs"]["forms"]
    assert "им" not in p["savęs"]["ru_forms"]


def test_question_pronouns():
    p = by_lemma(REAL)
    assert p["kas"]["id"] == "pron_kas" and p["niekas"]["id"] == "pron_niekas"
    assert p["kas"]["forms"]["K"] == "ko"
    assert p["niekas"]["forms"]["K"] == "nieko"
    assert p["niekas"]["forms"]["Į"] == ["niekuo", "nieku"]
    assert p["kažkas"]["forms"] == {"V": "kažkas", "K": "kažko", "N": "kažkam", "G": "kažką", "Į": "kažkuo",
                                    "Vt": "kažkame"}
    assert p["viskas"]["forms"]["Vt"] == "viskame"
    for lemma in ("kas", "niekas", "kažkas", "viskas"):
        assert "ru_forms" not in p[lemma] and "ru_forms_n" not in p[lemma]
        assert (p[lemma]["person"], p[lemma]["number"], p[lemma]["gender"]) == (None, None, None)
        assert list(p[lemma]["forms"]) == ["V", "K", "N", "G", "Į", "Vt"]


def test_validation_rejects_ru_forms_of_kas():
    items = copy.deepcopy(REAL)
    by_lemma(items)["kas"]["ru_forms"] = {"им": "кто"}
    assert any("pron_kas" in p and "ru_forms" in p for p in validate_pronouns(items))


def test_validation_catches_problems():
    items = copy.deepcopy(REAL)
    del by_lemma(items)["tu"]["forms"]["K"]
    assert any("pron_tu" in p and "K" in p for p in validate_pronouns(items))
    items = copy.deepcopy(REAL)
    by_lemma(items)["savęs"]["forms"]["V"] = "savęs"
    assert any("pron_savęs" in p and "V" in p for p in validate_pronouns(items))
    items = copy.deepcopy(REAL)
    by_lemma(items)["mes"]["number"] = "du"
    assert any("pron_mes" in p and "number" in p for p in validate_pronouns(items))


QUESTION = ("kas", "niekas", "kažkas", "viskas")
DROPPED = ("kieno", "niekieno", "kažkieno")     # the old genitives are not taught


def _as_list(cell):
    return cell if isinstance(cell, list) else [cell]


def test_matches_wiktionary():
    if not DUMP.exists():
        pytest.skip("no kaikki dump in .cache/")
    for item in REAL:
        source = kaikki_pronoun_forms(DUMP, item["lemma"])
        number = item["number"] or ("sg" if item["lemma"] in QUESTION else None)
        mine = {case: _as_list(cell) for case, cell in item["forms"].items()}
        theirs = {case: [f for f in forms if f not in DROPPED] for (n, case), forms in source.items() if n == number}
        assert mine == theirs, item["lemma"]
        assert all(f == strip_accents(f) for forms in mine.values() for f in forms)
