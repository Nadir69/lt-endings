import random
import re
from pathlib import Path

from build_data import MANUAL_MARKER, with_manual_notes
from demonstratives import load_demonstratives
from pronouns import load_pronouns
from russian import adj_ru, render_ru
from templates import (DEFAULT_DEMONSTRATIVES, eligible_nouns, fixed_words, has_demonstrative, has_numeral, has_pronoun, load_templates,
                       lt_sentence, sample_fills, sample_sentences, slot_numbers, validate_templates)

import json

ROOT = Path(__file__).parents[2]
NOUNS = json.loads((ROOT / "public/data/nouns.json").read_text(encoding="utf-8"))["items"]
TEMPLATES = load_templates(ROOT / "data-src/templates.yaml")
PRONOUNS = load_pronouns(ROOT / "data-src/pronouns.yaml")
PRON = {p["lemma"]: p for p in PRONOUNS}
DEMS = load_demonstratives(ROOT / "data-src/demonstratives.yaml")
for _d in DEMS:
    _d["ru_forms"] = adj_ru(_d["ru"])["ru_forms"]
DEM = {d["lemma_m"]: d for d in DEMS}
RU_PREPOSITIONS = {"к", "с", "без", "о", "в", "у", "для", "от", "до", "за", "про"}


def noun(lemma):
    return next(n for n in NOUNS if n["lemma"] == lemma)


def template(tid):
    return next(t for t in TEMPLATES if t["id"] == tid)


def lemmas(nouns):
    return {n["lemma"] for n in nouns}


def test_all_templates_valid():
    assert len(TEMPLATES) == 118
    assert validate_templates(TEMPLATES, NOUNS, PRONOUNS, DEMS) == []


def _pron_template(**slot):
    base = {"case": "G", "pronouns": ["tu", "jis"], "rule": "r"}
    return {"id": "p", "lt": "Einu pas {a}.", "ru": "Иду к {a:дат+н}.", "slots": {"a": {**base, **slot}}}


def test_pronoun_slot_validation():
    def problems(t):
        return " ".join(validate_templates([t], NOUNS, PRONOUNS))
    assert problems(_pron_template()) == ""
    assert "case" in problems(_pron_template(case="V"))
    assert "mano" in problems(_pron_template(pronouns=["tu", "mano"]))
    assert "pronouns" in problems(_pron_template(pronouns=[]))
    two = _pron_template()
    two = {**two, "lt": "Einu pas {a} su {b}.", "ru": "Иду к {a:дат+н} с {b:тв}.",
           "slots": {**two["slots"], "b": {"case": "Į", "sem": ["person"], "number": "any", "rule": "r"}}}
    assert "одно место" in problems(two)
    assert "{a:им}" in problems({**_pron_template(), "ru": "Иду к {a:им}."})
    noun_n = {**template("pas"), "ru": "Иду к {a:дат+н}."}
    assert "+н" in problems(noun_n)


def test_every_pronoun_template_translates():
    checked = 0
    for t in (t for t in TEMPLATES if has_pronoun(t) and not t.get("question")):
        (name, slot), = t["slots"].items()
        token = next(m for m in re.finditer(r"\{([^{}]*)\}", t["ru"]) if m.group(1).startswith(name + ":"))
        before = t["ru"][:token.start()].split()
        arg = token.group(1).split(":", 1)[1]
        after_prep = bool(before) and before[-1].lower() in RU_PREPOSITIONS
        if after_prep:
            assert arg == "пр" or arg.endswith("+н"), t["id"]
        for lemma in slot["pronouns"]:
            text = render_ru(t, {name: {"pronoun": PRON[lemma]}})
            assert "{" not in text, (t["id"], lemma)
            assert "о (мне)" not in text and "в (мне)" not in text, (t["id"], lemma)
            if after_prep and PRON[lemma]["person"] == 3:
                word = re.search(r"\((\w+)\)", text).group(1)
                assert word.startswith("н"), (t["id"], lemma, text)
            checked += 1
    assert checked > 60
    assert render_ru(template("pr_pas"), {"a": {"pronoun": PRON["jis"]}}) == "Иду к (нему)."


def test_pronoun_samples_cover_every_allowed_pronoun():
    t = template("pr_pas")
    fills = sample_fills(t, NOUNS, random.Random(1), pronouns=PRONOUNS)
    assert [f["a"]["pronoun"]["lemma"] for f in fills] == t["slots"]["a"]["pronouns"]
    assert sample_sentences(t, NOUNS, random.Random(1), pronouns=PRONOUNS)[0] == "Einu pas tave."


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


def test_class_without_words_in_the_build_is_not_a_template_problem():
    """A slice build, or one without ispell-lt, has no countries: the gate leaves the sentence out. One word of the
    class is still too few."""
    t, others = template("vaziuoju_i"), [n for n in NOUNS if "country" not in n["sem"]]
    assert validate_templates([t], others) == []
    country = {**noun("knyga"), "lemma": "Lietuva", "sem": ["country"]}
    assert any("подходящих слов 1" in p for p in validate_templates([t], others + [country]))


def test_slot_numbers():
    slot = {"number": "any"}
    assert slot_numbers(slot, noun("pusryčiai")) == ["pl"]
    assert slot_numbers({"number": "sg"}, noun("pusryčiai")) == []
    assert slot_numbers({"number": "daug"}, noun("knyga")) == ["pl"]
    assert slot_numbers({"number": "daug"}, {**noun("knyga"), "countable": False}) == ["sg"]
    assert slot_numbers({"number": "pl"}, {**noun("knyga"), "countable": False}) == []


def test_eligible_respects_exclude_and_irregular():
    po_g = template("po_g")["slots"]["a"]
    assert "parkas" in lemmas(eligible_nouns(po_g, NOUNS))
    assert "parkas" not in lemmas(eligible_nouns({**po_g, "exclude": ["parkas"]}, NOUNS))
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


def numeral_template(**slot):
    base = {"case": "V", "numeral": True, "sem": ["object"], "rule": "r"}
    return {"id": "z", "lt": "Yra {a}.", "ru": "Есть {a:им}.", "slots": {"a": {**base, **slot}}}


def test_numeral_slot_has_no_number():
    assert any("number" in p for p in validate_templates([numeral_template(number="any")], NOUNS))
    assert validate_templates([numeral_template()], NOUNS) == []


def test_numeral_template_has_one_slot():
    t = numeral_template()
    t["lt"], t["ru"] = "Yra {a} ir {b}.", "Есть {a:им} и {b:им}."
    t["slots"]["b"] = {"case": "V", "sem": ["object"], "number": "sg", "rule": "r"}
    assert any("одно место" in p for p in validate_templates([t], NOUNS))


def test_numeral_slot_takes_only_countable_both():
    slot = {"numeral": True, "sem": ["object", "building"]}
    assert lemmas(eligible_nouns(slot, NOUNS)) >= {"knyga", "namas"}
    assert eligible_nouns({"numeral": True, "sem": ["building"]}, [{**noun("namas"), "number": "pl_only"}]) == []
    assert eligible_nouns({"numeral": True, "sem": ["building"]}, [{**noun("namas"), "countable": False}]) == []
    assert "pusryčiai" not in lemmas(eligible_nouns({"numeral": True, "sem": noun("pusryčiai")["sem"]}, NOUNS))


def test_real_numeral_templates():
    numeral = [t for t in TEMPLATES if has_numeral(t)]
    for case in ("V", "K", "N", "G", "Į", "Vt"):
        mine = [t for t in numeral if t["slots"]["a"]["case"] == case]
        assert len(mine) >= 2, case
        assert all(len(eligible_nouns(t["slots"]["a"], NOUNS)) >= 2 for t in mine)
    assert all(t["id"].startswith("sk_") and len(t["slots"]) == 1 for t in numeral)
    assert validate_templates(TEMPLATES, NOUNS, PRONOUNS, DEMS) == []


def test_numeral_max_is_validated():
    for bad in (0, "x", 1001, 2.5, True):
        assert any("max" in p for p in validate_templates([numeral_template(max=bad)], NOUNS)), bad
    assert validate_templates([numeral_template(max=30)], NOUNS) == []


def _dem_template(**slot):
    base = {"case": "G", "nouns": ["knyga", "dovana"], "number": "any", "demonstrative": True, "rule": "r"}
    return {"id": "d", "lt": "Matai {a}.", "ru": "Ты видишь {a:вин}.", "slots": {"a": {**base, **slot}}}


def _without(key):
    t = _dem_template()
    del t["slots"]["a"][key]
    return t


def test_demonstrative_slot_validation():
    def problems(t):
        return " ".join(validate_templates([t], NOUNS, PRONOUNS))
    assert problems(_dem_template()) == ""
    assert "nouns" in problems(_dem_template(nouns=[]))
    assert "stalai" in problems(_dem_template(nouns=["knyga", "stalai"]))
    assert "повтор" in problems(_dem_template(nouns=["knyga", "dovana", "knyga"]))
    assert "pusryčiai" in problems(_dem_template(nouns=["knyga", "pusryčiai"], number="sg"))
    assert "sem" in problems(_dem_template(sem=["object"]))
    assert "numeral" in problems(_dem_template(numeral=True))
    assert "exclude" in problems(_dem_template(exclude=["knyga"]))
    assert "daug" in problems(_dem_template(number="daug"))
    two = _dem_template()
    two["lt"], two["ru"] = "Matai {a} ir {b}.", "Ты видишь {a:вин} и {b:вин}."
    two["slots"]["b"] = {"case": "G", "sem": ["object"], "number": "any", "rule": "r"}
    assert "одно место" in problems(two)


def test_nouns_list_in_plain_slot():
    slot = {"case": "G", "nouns": ["knyga", "dovana"], "number": "any", "rule": "r"}
    t = {"id": "n", "lt": "Matai {a}.", "ru": "Ты видишь {a:вин}.", "slots": {"a": slot}}
    assert validate_templates([t], NOUNS, PRONOUNS) == []
    assert lemmas(eligible_nouns(slot, NOUNS)) == {"knyga", "dovana"}
    both = {**slot, "sem": ["object"]}
    t["slots"]["a"] = both
    assert any("sem" in p and "nouns" in p for p in validate_templates([t], NOUNS, PRONOUNS))


def test_demonstrative_places_use_only_the_default_list():
    assert DEFAULT_DEMONSTRATIVES == ("tas", "šis", "šitas")
    assert "koks" in {d["lemma_m"] for d in DEMS}
    used = set()
    for t in TEMPLATES:
        if has_demonstrative(t) and not t.get("question"):
            for seed in range(20):
                for f in sample_fills(t, NOUNS, random.Random(seed), demonstratives=DEMS):
                    used.add(f[next(iter(f))]["adj"]["lemma_m"])
    assert used == {"tas", "šis", "šitas"}


def test_every_demonstrative_template_samples():
    dem_templates = [t for t in TEMPLATES if has_demonstrative(t) and not t.get("question")]
    assert len(dem_templates) == 19
    for t in dem_templates:
        (name, slot), = t["slots"].items()
        fills = sample_fills(t, NOUNS, random.Random(1), demonstratives=DEMS)
        assert [f[name]["noun"]["lemma"] for f in fills] == slot["nouns"], t["id"]
        for f in fills:
            fill = f[name]
            assert fill["adj"] in DEMS and fill["number"] in slot_numbers(slot, fill["noun"]), t["id"]
            g = fill["noun"]["gender"]
            dem_form = fill["adj"]["forms"][g][fill["number"]][slot["case"]]
            noun_form = fill["noun"]["forms"][fill["number"]][slot["case"]]
            dem_form, noun_form = (c[0] if isinstance(c, list) else c for c in (dem_form, noun_form))
            assert "%s %s" % (dem_form, noun_form) in lt_sentence(t, f).lower(), t["id"]
            assert "{" not in render_ru(t, f), t["id"]


def test_demonstrative_helpers():
    assert has_demonstrative(template("dm_laukiu")) and not has_demonstrative(template("pr_pas"))
    assert not has_pronoun(template("dm_laukiu")) and not has_numeral(template("dm_laukiu"))
    f = sample_fills(template("dm_laukiu"), NOUNS, random.Random(1), demonstratives=DEMS)[0]
    assert f["a"]["noun"]["lemma"] == "autobusas"


def _q_pron(**slot):
    base = {"case": "K", "pronouns": ["kas"], "rule": "r"}
    return {"id": "q", "lt": "{a} lauki?", "ru": '{a="кого"} ты ждёшь?', "question": True,
            "slots": {"a": {**base, **slot}}}


def _q_dem(**slot):
    base = {"case": "G", "nouns": ["knyga", "dovana"], "number": "any", "demonstrative": True,
            "demonstratives": ["koks", "kuris"], "rule": "r"}
    return {"id": "q", "lt": "{a} pirksi?", "ru": "{a:вин} ты купишь?", "question": True,
            "slots": {"a": {**base, **slot}}}


def test_question_validation():
    def problems(t):
        return " ".join(validate_templates([t], NOUNS, PRONOUNS, DEMS))
    assert problems(_q_pron()) == ""
    assert problems(_q_dem()) == ""
    no_flag = {k: v for k, v in _q_pron().items() if k != "question"}
    assert "kas" in problems(no_flag)
    assert "koks" in problems(_dem_template(demonstratives=["tas", "koks"]))
    assert problems(_dem_template(demonstratives=["tas", "šis"])) == ""
    assert "pronouns" in problems(_q_pron(pronouns=["kas", "niekas"]))
    assert "{a:дат}" in problems({**_q_pron(case="N"), "ru": "{a:дат} ты позвонил?"})
    assert "кем" in problems({**_pron_template(), "ru": 'Иду к {a="кем"}.'})
    assert "{a:дат}" in problems({**_q_pron(case="N", pronouns=["viskas"]), "ru": "{a:дат} всё."})
    assert "kažkas" in problems({k: v for k, v in _q_pron(pronouns=["kažkas"]).items() if k != "question"})
    assert "mano" in problems(_q_dem(demonstratives=["koks", "mano"]))
    assert "повтор" in problems(_q_dem(demonstratives=["koks", "koks"]))
    assert "kiekvienas" in problems(_q_dem(demonstratives=["kiekvienas"], number="any"))
    assert problems(_q_dem(demonstratives=["kiekvienas"], number="sg")) == ""
    assert "question" in problems({**_q_dem(), "question": "yes"})
    assert "demonstratives" in problems(_q_dem(demonstratives=[]))
    assert "demonstratives" in problems(_q_dem(demonstratives=["koks", "kiekvienas"]))
    assert "question" in problems({**_dem_template(), "question": True})


def test_literal_ru_of_kazkas_and_viskas():
    pron = {p["lemma"]: p for p in PRONOUNS}
    for tid, lemma, ru in (("q_kalbu", "kažkas", "Я говорю с (кем-то)."), ("q_visko", "viskas", "(Всякое) бывает."),
                           ("q_viskame", "viskas", "Ты (во всём) видишь проблему.")):
        assert render_ru(template(tid), {"a": {"pronoun": pron[lemma]}}) == ru


def test_default_demonstratives():
    for t in TEMPLATES:
        if has_demonstrative(t) and not t.get("question"):
            fills = sample_fills(t, NOUNS, random.Random(3), demonstratives=DEMS)
            assert fills and {f["a"]["adj"]["lemma_m"] for f in fills} <= set(DEFAULT_DEMONSTRATIVES), t["id"]
    fills = sample_fills(template("q_kiekvienam"), NOUNS, random.Random(3), demonstratives=DEMS)
    assert fills and {f["a"]["adj"]["lemma_m"] for f in fills} == {"kiekvienas"}


def test_question_samples():
    questions = [t for t in TEMPLATES if t.get("question")]
    assert len(questions) == 42
    for t in questions:
        fills = sample_fills(t, NOUNS, random.Random(1), pronouns=PRONOUNS, demonstratives=DEMS)
        assert fills, t["id"]
        for f in fills:
            assert "{" not in render_ru(t, f), t["id"]
            assert "{" not in lt_sentence(t, f), t["id"]
