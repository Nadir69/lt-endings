import random
from pathlib import Path

from build_data import MANUAL_MARKER, with_manual_notes
from templates import (eligible_nouns, fixed_words, load_templates, sample_fills, sample_sentences, slot_numbers,
                       validate_templates)

import json

ROOT = Path(__file__).parents[2]
NOUNS = json.loads((ROOT / "public/data/nouns.json").read_text(encoding="utf-8"))["items"]
TEMPLATES = load_templates(ROOT / "data-src/templates.yaml")


def noun(lemma):
    return next(n for n in NOUNS if n["lemma"] == lemma)


def template(tid):
    return next(t for t in TEMPLATES if t["id"] == tid)


def lemmas(nouns):
    return {n["lemma"] for n in nouns}


def test_all_templates_valid():
    assert len(TEMPLATES) == 21
    assert validate_templates(TEMPLATES, NOUNS) == []


def test_validation_catches_problems():
    bad = {"id": "x", "lt": "Ant {a}.", "ru": "На {b}.",
           "slots": {"a": {"case": "Š", "sem": ["chair"], "number": "few", "rule": ""}}}
    problems = " ".join(validate_templates([bad], NOUNS))
    for word in ("case", "sem", "number", "rule", "{b}"):
        assert word in problems


def test_validation_catches_duplicate_id_and_empty_slot():
    t = template("miega")
    rare = {"id": "y", "lt": "{a} miega.", "ru": "{a:им} спит.",
            "slots": {"a": {"case": "V", "sem": ["opening"], "number": "sg", "rule": "r"}}}
    problems = validate_templates([t, t, rare], NOUNS)
    assert any("повтор" in p for p in problems)
    assert any("y" in p and "слов" in p for p in problems)


def test_slot_numbers():
    slot = {"number": "any"}
    assert slot_numbers(slot, noun("durys")) == ["pl"]
    assert slot_numbers({"number": "sg"}, noun("durys")) == []
    assert slot_numbers({"number": "daug"}, noun("knyga")) == ["pl"]
    assert slot_numbers({"number": "daug"}, {**noun("knyga"), "countable": False}) == ["sg"]
    assert slot_numbers({"number": "pl"}, {**noun("knyga"), "countable": False}) == []


def test_eligible_respects_exclude_and_irregular():
    po_g = template("po_g")["slots"]["a"]
    assert "kelias" not in lemmas(eligible_nouns(po_g, NOUNS))
    pas = template("pas")["slots"]["a"]
    assert "duktė" not in lemmas(eligible_nouns(pas, NOUNS))      # irregular


def test_samples_use_distinct_words_and_correct_case():
    rng = random.Random(1)
    for s in sample_sentences(template("padejau_ant"), NOUNS, rng, n=5):
        assert s.startswith("Padėjau ") and " ant " in s and s.endswith(".")
    for s in sample_sentences(template("miega"), NOUNS, rng, n=5):
        assert s[0].isupper()


def test_samples_fill_all_slots_with_distinct_words():
    for s in sample_sentences(template("miega_po"), NOUNS, random.Random(2), n=5):
        assert "{" not in s


def test_sample_fills_match_sample_sentences():
    t = template("einu_su")
    fills = sample_fills(t, NOUNS, random.Random(3))
    assert len(fills) == 3
    for f in fills:
        assert set(f) == {"a", "b"} and f["a"]["noun"]["lemma"] != f["b"]["noun"]["lemma"]
        assert all(x["number"] in slot_numbers(t["slots"][k], x["noun"]) for k, x in f.items())

    def form(x, case):
        cell = x["noun"]["forms"][x["number"]][case]
        return cell[0] if isinstance(cell, list) else cell
    expected = ["Einu į %s su %s." % (form(f["a"], "G"), form(f["b"], "Į")) for f in fills]
    assert sample_sentences(t, NOUNS, random.Random(3)) == expected


def test_fixed_words():
    assert fixed_words(template("einu_su")) == ["Einu", "į", "su"]


def test_manual_notes_survive_rebuild(tmp_path):
    report = tmp_path / "report.md"
    manual = MANUAL_MARKER + "\n\n## Мои пометки\n\n- важное\n"
    report.write_text("old generated\n" + manual, encoding="utf-8")
    for _ in range(2):
        report.write_text(with_manual_notes("new generated\n", report), encoding="utf-8")
    text = report.read_text(encoding="utf-8")
    assert text == "new generated\n" + manual


def test_manual_marker_added_when_missing(tmp_path):
    assert with_manual_notes("gen\n", tmp_path / "none.md") == "gen\n" + MANUAL_MARKER + "\n"
