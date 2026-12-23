import copy
import json
import shutil
from pathlib import Path

import pytest
import yaml
from build_data import main
from manual_forms import load_manual_forms, manual_distractors, validate_manual_forms
from wordlists import parse_adjectives, parse_nouns

ROOT = Path(__file__).parents[2]
MANUAL = ROOT / "data-src" / "manual_forms.yaml"
WL = ROOT / "data-src" / "wordlists"
NOUNS = {r.lemma for r in parse_nouns(WL / "01_nouns.md")}
ADJS = {r.lemma_m for r in parse_adjectives(WL / "02_adjectives.md")}

NOUN = {
    "lemma": "šuo", "gender": "m", "number": "both", "pattern": "n_uo", "irregular": True,
    "forms": {"sg": {"V": "šuo", "K": "šuns", "N": "šuniui", "G": "šunį", "Į": "šunimi", "Vt": "šunyje"},
              "pl": {"V": "šunys", "K": "šunų", "N": "šunims", "G": "šunis", "Į": "šunimis", "Vt": "šunyse"}},
    "source": ["https://en.wiktionary.org/wiki/%C5%A1uo", "https://kalbu.vdu.lt/mokymosi-priemones/kirciuoklis/"],
}
ADJ = {
    "lemma_m": "kitoks", "lemma_f": "kitokia", "pattern": "a_as", "irregular": True,
    "forms": {g: {n: {c: "x" + g + n + c for c in ("V", "K", "N", "G", "Į", "Vt")} for n in ("sg", "pl")}
              for g in ("m", "f")},
    "source": ["https://lt.wiktionary.org/wiki/kitoks", "https://kalbu.vdu.lt/mokymosi-priemones/kirciuoklis/"],
}
ADJ["forms"]["m"]["sg"]["V"], ADJ["forms"]["f"]["sg"]["V"] = "kitoks", "kitokia"


def problems(items, wiktionary=frozenset()):
    return validate_manual_forms(items, NOUNS, ADJS, wiktionary)


def test_good_records_pass():
    assert problems([NOUN, ADJ]) == []


def test_empty_cell_is_caught():
    bad = copy.deepcopy(NOUN)
    bad["forms"]["pl"]["Vt"] = ""
    assert any("pl.Vt" in p for p in problems([bad]))
    bad = copy.deepcopy(NOUN)
    del bad["forms"]["sg"]["Į"]
    assert any("sg.Į" in p for p in problems([bad]))
    bad = copy.deepcopy(ADJ)
    bad["forms"]["f"]["pl"]["K"] = []
    assert any("f.pl.K" in p for p in problems([bad]))


def test_source_is_required():
    for source in (None, [], ["not a link"]):
        bad = copy.deepcopy(NOUN)
        bad["source"] = source
        assert any("source" in p for p in problems([bad])), source


def test_rules_table_needs_a_link():
    ok = dict(NOUN, source=["tools/rules.py", "https://kalbu.vdu.lt/mokymosi-priemones/kirciuoklis/"])
    assert problems([ok]) == []
    bad = dict(NOUN, source=["tools/rules.py"])
    assert any("source" in p for p in problems([bad]))


def test_second_source_is_required():
    bad = copy.deepcopy(NOUN)
    bad["source"] = bad["source"][:1]
    assert any("source" in p for p in problems([bad]))


def test_unknown_lemma_is_caught():
    bad = copy.deepcopy(NOUN)
    bad["lemma"] = "šunelis"
    assert any("šunelis" in p for p in problems([bad]))
    bad = copy.deepcopy(ADJ)
    bad["lemma_m"] = "kitokis"
    assert any("kitokis" in p for p in problems([bad]))


def test_unknown_pattern_gender_number_vocative():
    for key, value in (("pattern", "n_xx"), ("gender", "n"), ("number", "dual")):
        bad = copy.deepcopy(NOUN)
        bad[key] = value
        assert any(key in p for p in problems([bad])), key
    bad = copy.deepcopy(NOUN)
    bad["forms"]["sg"]["Š"] = "šunie"
    assert any("Š" in p for p in problems([bad]))
    bad = copy.deepcopy(NOUN)
    bad["number"] = "pl_only"
    assert any("sg" in p for p in problems([bad]))


def test_lemma_must_match_forms():
    bad = copy.deepcopy(NOUN)
    bad["forms"]["sg"]["V"] = "šunis"
    assert any("V" in p for p in problems([bad]))
    bad = copy.deepcopy(ADJ)
    bad["lemma_f"] = "kitoka"
    assert any("lemma_f" in p for p in problems([bad]))


def test_wiktionary_table_needs_replaces_note():
    assert any("Викисловар" in p for p in problems([NOUN], wiktionary={("šuo", "noun")}))
    ok = dict(NOUN, replaces_wiktionary="K мн. ч. — опечатка")
    assert problems([ok], wiktionary={("šuo", "noun")}) == []


def test_duplicates_are_caught():
    assert any("повтор" in p for p in problems([NOUN, NOUN]))


def test_real_file_is_valid():
    items = load_manual_forms(MANUAL)
    assert problems(items, wiktionary=set()) == []


def by_lemma():
    return {i.get("lemma") or i.get("list_lemma") or i.get("lemma_m"): i for i in load_manual_forms(MANUAL)}


def test_irregular_tables():
    items = by_lemma()
    assert items["žmogus"]["forms"]["pl"]["K"] == "žmonių"
    assert items["šuo"]["forms"]["sg"]["K"] == "šuns"
    for lemma in ("žmogus", "žmonės", "šuo", "mėnuo", "miegamasis", "miręs", "vedęs", "ištekėjusi", "kitoks"):
        assert items[lemma]["irregular"] is True, lemma
    assert items["žmonės"]["number"] == "pl_only" and "sg" not in items["žmonės"]["forms"]


# K sg and K pl as the source gives them (the VDU analyser's «vns. kilm.» / «dgs. kilm.»; for žvejys, obelis, pačiūžos,
# jaunasis and jaunoji also the en.wiktionary tables).
NEW_NOUNS_K = {
    "alergologas": ("alergologo", "alergologų"), "dermatologė": ("dermatologės", "dermatologių"),
    "žvejys": ("žvejo", "žvejų"), "kivis": ("kivio", "kivių"), "kečupas": ("kečupo", "kečupų"),
    "pakelis": ("pakelio", "pakelių"), "obelis": (["obelies", "obels"], "obelų"), "ežiuolė": ("ežiuolės", "ežiuolių"),
    "jaunasis": ("jaunojo", "jaunųjų"), "jaunoji": ("jaunosios", "jaunųjų"),
    "kirpčiukai": (None, "kirpčiukų"), "manai": (None, "manų"), "rogutės": (None, "rogučių"),
    "pačiūžos": (None, "pačiūžų"),
}
NEW_ADJS_K = {      # K sg m, sg f, pl (one form for both genders)
    "kumpas": ("kumpo", "kumpos", "kumpų"), "apsvaigęs": ("apsvaigusio", "apsvaigusios", "apsvaigusių"),
}


def test_new_manual_words():
    items = by_lemma()
    for lemma, (sg, pl) in NEW_NOUNS_K.items():
        forms = items[lemma]["forms"]
        assert (forms["sg"]["K"] if "sg" in forms else None, forms["pl"]["K"]) == (sg, pl), lemma
    for lemma, (m, f, pl) in NEW_ADJS_K.items():
        forms = items[lemma]["forms"]
        assert (forms["m"]["sg"]["K"], forms["f"]["sg"]["K"]) == (m, f), lemma
        assert forms["m"]["pl"]["K"] == forms["f"]["pl"]["K"] == pl, lemma
    irregular = {w for w in list(NEW_NOUNS_K) + list(NEW_ADJS_K) if items[w]["irregular"]}
    assert irregular == {"jaunasis", "jaunoji", "apsvaigęs"}


def test_manual_distractors_never_correct():
    for item in load_manual_forms(MANUAL):
        d = manual_distractors(item)
        correct = set()

        def walk(x, out):
            for v in x.values():
                if isinstance(v, dict):
                    walk(v, out)
                else:
                    out.update([v] if isinstance(v, str) else v)
        walk(item["forms"], correct)
        cells = []

        def cells_of(x):
            for v in x.values():
                if isinstance(v, dict):
                    cells_of(v)
                else:
                    cells.append(v)
        cells_of(d)
        assert cells, item.get("lemma") or item.get("lemma_m")
        for cell in cells:
            assert isinstance(cell, list) and len(cell) <= 2 and not (set(cell) & correct)


def test_oks_pronoun_gets_distractors():
    d = manual_distractors(by_lemma()["kitoks"])
    cells = [c for g in d.values() for n in g.values() for c in n.values()]
    assert sum(1 for c in cells if c) >= 0.75 * len(cells)
    assert "kitoko" in d["m"]["sg"]["K"]          # the dropped softening, cf. kelo for kelio


def test_real_forms_are_not_distractors():
    items = by_lemma()
    k = manual_distractors(items["kitoks"])
    assert "kitoki" not in k["m"]["pl"]["V"]                  # VDU: įv., vyr. g., dgs. vard.
    assert "šaknių" not in manual_distractors(items["šaknis"])["pl"]["K"]   # VDU: dkt., mot. g., dgs. kilm.
    assert not {"mikrochirurgas", "mikrochirurgų"} & {w for n in manual_distractors(items["mikrochirurgė"]).values()
                                                     for c in n.values() for w in c}
    for item in items.values():
        assert isinstance(item.get("not_distractors", []), list)


def test_uo_distractors_are_learner_errors():
    items = by_lemma()
    s, m = manual_distractors(items["šuo"]), manual_distractors(items["mėnuo"])
    words = {w for d in (s, m) for n in d.values() for c in n.values() for w in c}
    assert not {"šers", "šeriai", "šerį", "šeryje", "mėnė", "mėners"} & words
    assert "šuno" in s["sg"]["K"] and "mėneso" in m["sg"]["K"]


def test_pronominal_distractors_are_short_forms():
    d = manual_distractors(by_lemma()["miegamasis"])
    assert "miegamo" in d["sg"]["K"] and "miegamam" in d["sg"]["N"]
    f = manual_distractors(by_lemma()["jaunoji"])       # the feminine: jaunos, not «jauo»
    assert f["sg"]["K"] == ["jaunos"] and f["sg"]["Vt"] == ["jaunoje"] and f["pl"]["N"] == ["jaunoms"]


# ---------------------------------------------------------------- build

DICT = ".cache/hunspell/myspell-lt-1.3.2/lt_LT"
HAVE_HUNSPELL = shutil.which("hunspell") is not None and (ROOT / (DICT + ".dic")).exists()


def build(monkeypatch, tmp_path, extra, *args):
    monkeypatch.chdir(ROOT)
    words = tmp_path / "words.txt"
    words.write_text((ROOT / "data-src" / "stage1-words.txt").read_text(encoding="utf-8") + "\n".join(extra) + "\n",
                     encoding="utf-8")
    main(["--only", str(words), "--out", str(tmp_path / "o"), "--report", str(tmp_path / "r.md")] + list(args))
    items = {name: {i.get("lemma") or i.get("lemma_m"): i for i in json.loads(
        (tmp_path / "o" / name).read_text(encoding="utf-8"))["items"]} for name in ("nouns.json", "adjectives.json")}
    return items["nouns.json"], items["adjectives.json"], (tmp_path / "r.md").read_text(encoding="utf-8")


def section(report, title):
    return report.split("## " + title + "\n")[1].split("\n## ")[0]


def test_manual_words_are_built(monkeypatch, tmp_path):
    nouns, adjs, report = build(monkeypatch, tmp_path, ["šuo", "žmonės", "miegamasis", "kitoks", "ištekėjusi"])
    s = nouns["šuo"]
    assert s["source"] == "manual" and s["irregular"] is True and s["gender"] == "m" and s["number"] == "both"
    assert s["forms"]["sg"]["K"] == "šuns" and "Š" not in s["forms"]["sg"]
    assert s["id"] == "n_šuo" and s["stem_prefix"] == "šu" and s["sem"] == ["animal"]
    z = nouns["žmonės"]
    assert z["number"] == "pl_only" and z["gender"] == "m" and z["forms"]["pl"]["K"] == "žmonių"
    # without --hunspell-dict the distractors of manual words are not checked: none are offered (fail-closed)
    assert all(not c for c in nouns["miegamasis"]["distractors"]["sg"].values())
    k = adjs["kitoks"]
    assert k["source"] == "manual" and k["irregular"] is True and k["lemma_f"] == "kitokia"
    assert k["forms"]["m"]["pl"]["V"] == "kitokie"
    i = adjs["ištekėjęs"]           # lemma_m as in the forms; the id keeps the word-list lemma
    assert i["id"] == "a_ištekėjusi" and i["lemma_m"] == "ištekėjęs" and i["forms"]["m"]["sg"]["V"] == "ištekėjęs"
    assert i["lemma_f"] == "ištekėjusi" and i["forms"]["f"]["sg"]["V"] == "ištekėjusi"
    deferred = section(report, "Отложены")
    for word in ("šuo", "žmonės", "miegamasis", "kitoks", "ištekėjusi"):
        assert word not in deferred
    words = section(report, "Слова")
    assert "| šuo | noun | n_uo (irregular) | both | вручную |" in words
    manual = section(report, "Ручные формы")
    assert "šuo" in manual and "kalbu.vdu.lt" in manual


def corrupt_subset(tmp_path, word, number, case_pos, value):
    """Copy of the subset with one cell of a lt-decl-noun table replaced."""
    lines = []
    for line in (ROOT / "data-src" / "kaikki-subset.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if (d["word"], d["pos"]) == (word, "noun"):
            d["inflection_templates"][0]["args"][str(case_pos)] = value
        lines.append(json.dumps(d, ensure_ascii=False))
    subset = tmp_path / "subset.jsonl"
    subset.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (tmp_path / "subset.meta.json").write_text((ROOT / "data-src" / "kaikki-subset.meta.json").read_text())
    return subset


@pytest.mark.skipif(not HAVE_HUNSPELL, reason="hunspell or dictionary not installed")
def test_guard_holds_back_wiktionary_word_against_rule(monkeypatch, tmp_path):
    # brolis sg K (lt-decl-noun position 3): «brolllio» — ispell-lt rejects it, the rule form «brolio» is accepted
    subset = corrupt_subset(tmp_path, "brolis", "sg", 3, "brolllio")
    nouns, _, report = build(monkeypatch, tmp_path, [], "--subset", str(subset), "--hunspell-dict", DICT)
    assert "brolis" not in nouns and "draugas" in nouns
    # irregular words are not compared with the rule: duktė Į «dukteria» (ispell-lt rejects it, the rule gives «dukte»)
    assert nouns["duktė"]["source"] == "wiktionary" and nouns["duktė"]["forms"]["sg"]["Į"][0] == "dukteria"
    guard = section(report, "Викисловарь расходится с правилом")
    assert "brolis" in guard and "brolllio" in guard and "brolio" in guard
    assert "brolllio" not in section(report, "Слова") and "brolllio" not in section(report, "Шаблоны")


@pytest.mark.skipif(not HAVE_HUNSPELL, reason="hunspell or dictionary not installed")
def test_manual_record_replaces_wrong_wiktionary_word(monkeypatch, tmp_path):
    subset = corrupt_subset(tmp_path, "brolis", "sg", 3, "brolllio")
    manual = yaml.safe_load(MANUAL.read_text(encoding="utf-8"))
    manual.append({
        "lemma": "brolis", "gender": "m", "number": "both", "pattern": "n_is", "irregular": False,
        "replaces_wiktionary": "K ед. ч. «brolllio» — опечатка",
        "forms": {"sg": {"V": "brolis", "K": "brolio", "N": "broliui", "G": "brolį", "Į": "broliu", "Vt": "brolyje"},
                  "pl": {"V": "broliai", "K": "brolių", "N": "broliams", "G": "brolius", "Į": "broliais",
                         "Vt": "broliuose"}},
        "source": ["https://en.wiktionary.org/wiki/brolis", "https://kalbu.vdu.lt/mokymosi-priemones/kirciuoklis/"],
    })
    path = tmp_path / "manual.yaml"
    path.write_text(yaml.safe_dump(manual, allow_unicode=True), encoding="utf-8")
    nouns, _, report = build(monkeypatch, tmp_path, [], "--subset", str(subset), "--hunspell-dict", DICT,
                             "--manual", str(path))
    assert nouns["brolis"]["source"] == "manual" and nouns["brolis"]["forms"]["sg"]["K"] == "brolio"
    guard = section(report, "Викисловарь расходится с правилом")
    assert "brolis" in guard and "опечатка" in guard


@pytest.mark.skipif(not HAVE_HUNSPELL, reason="hunspell or dictionary not installed")
def test_distractors_ispell_accepts_are_dropped(monkeypatch, tmp_path):
    # pamotė (n_e): the neighbour pattern n_a gives «pamota», «pamotos» ... — ispell-lt accepts them (real words)
    pamote = next(i for i in load_manual_forms(MANUAL) if i.get("lemma") == "pamotė")
    assert "pamota" in manual_distractors(pamote)["sg"]["V"]
    path = tmp_path / "manual.yaml"
    path.write_text(yaml.safe_dump([pamote], allow_unicode=True), encoding="utf-8")
    nouns, _, report = build(monkeypatch, tmp_path, ["pamotė"], "--hunspell-dict", DICT, "--manual", str(path))
    p = nouns["pamotė"]
    offered = {w for n in p["distractors"].values() for c in n.values() for w in c}
    assert "pamota" not in offered and "pamotos" not in offered
    assert all(w not in ("pamotė", "pamotės") for w in offered)      # may be empty: the app falls back
    manual = section(report, "Ручные формы")
    assert "pamotė" in manual and "pamota" in manual


def test_manual_without_replaces_note_stops_build(monkeypatch, tmp_path):
    manual = [dict(NOUN, lemma="brolis", forms={
        "sg": {"V": "brolis", "K": "brolio", "N": "broliui", "G": "brolį", "Į": "broliu", "Vt": "brolyje"},
        "pl": {"V": "broliai", "K": "brolių", "N": "broliams", "G": "brolius", "Į": "broliais", "Vt": "broliuose"}})]
    path = tmp_path / "manual.yaml"
    path.write_text(yaml.safe_dump(manual, allow_unicode=True), encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        build(monkeypatch, tmp_path, [], "--manual", str(path))
    assert "brolis" in str(e.value)


def test_not_distractors_must_be_a_list_of_forms():
    assert problems([dict(NOUN, not_distractors=["šunių"])]) == []
    for bad in ("šunių", [""], [1]):
        assert any("not_distractors" in p for p in problems([dict(NOUN, not_distractors=bad)])), bad
