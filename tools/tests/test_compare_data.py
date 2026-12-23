import copy
import json
import subprocess
import sys
from pathlib import Path

from compare_data import compare

ROOT = Path(__file__).parents[2]

OLD = {
    "nouns": [
        {"id": "n_mama", "lemma": "mama", "sem": ["person"], "forms": {"sg": {"V": "mama", "K": "mamos"}},
         "ru_forms": {"sg": {"им": "мама"}}},
        {"id": "n_namas", "lemma": "namas", "sem": ["building"], "forms": {"sg": {"V": "namas", "Vt": ["name", "namie"]}},
         "ru_forms": {"sg": {"им": "дом"}}},
    ],
    "adjectives": [{"id": "a_geras", "lemma_m": "geras", "tags": ["person", "building"], "numbers": ["sg", "pl"],
                    "exclude": [], "forms": {"m": {"sg": {"V": "geras"}}}}],
    "templates": [{"id": "miega", "slots": {"a": {"approved": [{"lemma": "mama", "numbers": ["sg", "pl"]},
                                                              {"lemma": "namas", "numbers": ["sg"]}]},
                                            "b": {"nouns": ["mama", "namas"]}}}],
}


def test_same_data_and_additions_are_silent():
    assert compare(OLD, copy.deepcopy(OLD)) == []
    new = copy.deepcopy(OLD)
    new["nouns"].append({"id": "n_tėtis", "lemma": "tėtis", "sem": ["person"], "forms": {"sg": {"V": "tėtis"}}})
    new["nouns"][0]["forms"]["pl"] = {"V": "mamos"}
    new["adjectives"].append(dict(OLD["adjectives"][0], id="a_naujas", exclude=["mama"]))
    new["adjectives"][0]["exclude"] = ["tėtis"]                   # a new noun may be excluded
    new["templates"].append({"id": "pas", "slots": {}})
    new["templates"][0]["slots"]["a"]["approved"].append({"lemma": "tėtis", "numbers": ["sg"]})
    assert compare(OLD, new) == []


def test_changed_and_removed_forms():
    new = copy.deepcopy(OLD)
    new["nouns"][0]["forms"]["sg"]["K"] = "mamas"
    new["nouns"][1]["forms"]["sg"]["Vt"] = "name"                 # a variant is gone
    del new["nouns"][1]["ru_forms"]["sg"]["им"]
    new["adjectives"][0]["forms"]["m"]["sg"]["V"] = "gerasis"
    lines = compare(OLD, new)
    assert len(lines) == 4
    for line, parts in zip(lines, [("mama", "n_mama", "forms.sg.K"), ("namas", "n_namas", "forms.sg.Vt"),
                                   ("namas", "n_namas", "ru_forms.sg.им"), ("geras", "a_geras", "forms.m.sg.V")]):
        assert all(p in line for p in parts), line


def test_losses():
    new = copy.deepcopy(OLD)
    del new["nouns"][1]
    new["nouns"][0]["sem"] = []
    new["adjectives"][0].update(tags=["person"], numbers=["sg"], exclude=["mama"])
    slots = new["templates"][0]["slots"]
    slots["a"]["approved"] = [{"lemma": "mama", "numbers": ["sg"]}]
    slots["b"]["nouns"] = ["mama"]
    lines = compare(OLD, new)
    assert len(lines) == 8, lines
    text = "\n".join(lines)
    for part in ("namas (n_namas): слово исчезло", "mama (n_mama): sem: пропало person",
                 "geras (a_geras): tags: пропало building", "geras (a_geras): numbers: пропало pl",
                 "geras (a_geras): в exclude добавилось: mama", "miega, место a: mama: numbers: пропало pl",
                 "miega, место a: пропала пара с namas", "miega, место b: пропала пара с namas"):
        assert part in text, part
    new = dict(copy.deepcopy(OLD), adjectives=[], templates=[])
    assert compare(OLD, new) == ["geras (a_geras): слово исчезло", "шаблон miega исчез"]


def test_cli(tmp_path):
    for side, data in (("old", OLD), ("new", dict(OLD, templates=[]))):
        (tmp_path / side).mkdir()
        for name, items in data.items():
            (tmp_path / side / ("%s.json" % name)).write_text(json.dumps({"items": items}), encoding="utf-8")

    def run(a, b):
        return subprocess.run([sys.executable, str(ROOT / "tools/compare_data.py"), str(tmp_path / a),
                               str(tmp_path / b)], capture_output=True, text=True)
    same, lost = run("old", "old"), run("old", "new")
    assert (same.returncode, same.stdout) == (0, "")
    assert (lost.returncode, lost.stdout) == (1, "шаблон miega исчез\n")


def test_fields_that_decide_use():
    """countable / irregular / number / gender of a word, number / case of a place: any change is listed."""
    for field, value in (("countable", False), ("irregular", True), ("number", "sg_only"), ("gender", "m")):
        new = copy.deepcopy(OLD)
        new["nouns"][0][field] = value
        lines = compare(OLD, new)
        assert len(lines) == 1 and "mama (n_mama): %s:" % field in lines[0], (field, lines)
    for field in ("number", "case"):
        new = copy.deepcopy(OLD)
        new["templates"][0]["slots"]["b"][field] = "sg"
        lines = compare(OLD, new)
        assert len(lines) == 1 and "miega, место b: %s:" % field in lines[0], (field, lines)
    new = copy.deepcopy(OLD)
    new["nouns"][0].update(countable=True, irregular=False)          # the defaults written out
    assert compare(OLD, new) == []


def test_absent_optional_fields():
    bare = copy.deepcopy(OLD)
    del bare["adjectives"][0]["numbers"]                             # absent: both numbers
    assert compare(bare, OLD) == [] and compare(OLD, bare) == []
    new = copy.deepcopy(OLD)
    new["adjectives"][0]["numbers"] = ["sg"]
    assert compare(bare, new) == ["geras (a_geras): numbers: пропало pl"]
    for approved in ([], [{"lemma": "mama", "numbers": ["sg"]}, {"lemma": "namas", "numbers": ["sg"]}]):
        new = copy.deepcopy(OLD)
        new["templates"][0]["slots"]["b"]["approved"] = approved     # limits a place that had no limit
        assert compare(OLD, new) == ["miega, место b: появился список approved"]
