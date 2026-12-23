import json
import shutil
from pathlib import Path

import pytest
import yaml
from build_data import (WORDLIST_FILES, build_adj, build_noun, build_rule_noun, check_class_overrides,
                        check_duplicates, check_ru_overrides, main, rule_candidate, sync_wordlists)
from kaikki import noun_forms, pick_entry, read_subset
from naturalness import gate_adjectives, load_naturalness
from rules import CASES6
from wordlists import AdjRow, NounRow, parse_adjectives, parse_countries, parse_nouns

ROOT = Path(__file__).parents[2]
FIXTURE = read_subset(Path(__file__).parent / "fixtures" / "kaikki-sample.jsonl")
OV = yaml.safe_load((ROOT / "data-src" / "overrides.yaml").read_text(encoding="utf-8"))
COUNTRY_ROWS = parse_countries(ROOT / "data-src" / "wordlists" / "15_countries.md",
                               (ROOT / "data-src" / "countries.txt").read_text(encoding="utf-8").split())


def entry(word, pos):
    return pick_entry(FIXTURE[(word, pos)])[0]


ENTRY_NAKTIS, ENTRY_DUKTE, ENTRY_DEDE = (entry(w, "noun") for w in ("naktis", "duktė", "dėdė"))
ENTRY_DURYS, ENTRY_SVEIKATA = entry("durys", "noun"), entry("sveikata", "noun")
ENTRY_GERAS, ENTRY_PAVARGES = entry("geras", "adj"), entry("pavargęs", "adj")


def test_build_noun_naktis():
    n = build_noun(NounRow("naktis", "ночь", "time"), ENTRY_NAKTIS, OV)
    assert n["id"] == "n_naktis" and n["pattern"] == "n_is3" and n["gender"] == "f"
    assert n["forms"]["sg"]["N"] == "nakčiai"
    assert n["forms"]["pl"]["K"] == ["naktų", "nakčių"]
    assert n["stem_prefix"] == "nak" and n["sem"] == ["time"] and n["irregular"] is False
    assert n["countable"] is True
    assert n["number"] == "both" and n["topic"] == "time" and n["ru"] == "ночь"
    assert set(n["distractors"]) == {"sg", "pl"}


def test_build_noun_russian_fields():
    n = build_noun(NounRow("naktis", "ночь", "time"), ENTRY_NAKTIS, OV)
    assert n["ru_forms"]["sg"]["тв"] == "ночью" and n["ru_forms"]["pl"]["род"] == "ночей"
    assert n["ru_gender"] == "f" and n["ru_animate"] is False
    assert n["ru_number"] is None and n["ru_na"] is False and n["ru_problems"] == []
    d = build_noun(NounRow("durys", "дверь", "home"), ENTRY_DURYS, OV)
    assert d["ru_number"] == "sg" and d["ru_forms"]["sg"]["вин"] == "дверь"
    k = build_noun(NounRow("duktė", "дочь (книжн.)", "family"), ENTRY_DUKTE, OV)
    assert k["ru_forms"]["sg"]["род"] == "дочери" and k["ru_animate"] is True


def test_build_noun_russian_overrides():
    ov = {"ru_forms": {"naktis": {"sg": {"мест": "ночи!"}}}, "ru_na": ["naktis"], "ru_number": {"naktis": "pl"}}
    n = build_noun(NounRow("naktis", "ночь", "time"), ENTRY_NAKTIS, ov)
    assert n["ru_forms"]["sg"]["мест"] == "ночи!" and n["ru_forms"]["sg"]["пр"] == "ночи"
    assert n["ru_na"] is True and n["ru_number"] == "pl"
    assert any("overrides" in p and "sg.мест" in p for p in n["ru_problems"])


def test_loc2_note_skipped_when_overridden():
    ov = {"ru_forms": {"naktis": {"sg": {"мест": "лесу"}}}}
    n = build_noun(NounRow("naktis", "ночь", "time"), ENTRY_NAKTIS, ov)
    assert not any("второй предложный" in p for p in n["ru_problems"])
    m = build_noun(NounRow("naktis", "лес", "time"), ENTRY_NAKTIS, {})
    assert any("второй предложный" in p for p in m["ru_problems"])


def test_ru_overrides_checked():
    nouns, adjs = [NounRow("naktis", "ночь", "time")], [AdjRow("geras", "-a", "хороший")]
    good = {"ru_forms": {"naktis": {"sg": {"мест": "x"}}, "geras": {"f": {"вин_од": "y"}}},
            "ru_na": ["naktis"], "ru_number": {"naktis": "sg"}}
    assert check_ru_overrides(good, nouns, adjs) == []
    bad = {"ru_forms": {"stalas": {"sg": {"им": "x"}}, "naktis": {"sg": {"вин_од": "x"}, "du": {"им": "x"}},
                        "geras": {"sg": {"им": "y"}}},
           "ru_na": ["lova"], "ru_number": {"naktis": "dual", "durys": "sg"}}
    text = " ".join(check_ru_overrides(bad, nouns, adjs))
    for word in ("stalas", "вин_од", "du", "geras", "lova", "dual", "durys"):
        assert word in text


def test_ru_gender_and_animate_overrides():
    nouns = [NounRow("naktis", "ночь", "time")]
    assert check_ru_overrides({"ru_gender": {"naktis": "m"}, "ru_animate": {"naktis": True}}, nouns, []) == []
    text = " ".join(check_ru_overrides({"ru_gender": {"naktis": "x", "lova": "f"},
                                        "ru_animate": {"naktis": "yes", "stalas": True}}, nouns, []))
    for word in ("род x", "lova", "true или false", "stalas"):
        assert word in text
    n = build_noun(NounRow("naktis", "ночь", "time"), ENTRY_NAKTIS, {"ru_gender": {"naktis": "m"},
                                                                     "ru_animate": {"naktis": True}})
    assert n["ru_gender"] == "m" and n["ru_animate"] is True
    assert any("ru_gender" in p for p in n["ru_problems"]) and any("ru_animate" in p for p in n["ru_problems"])


def test_class_overrides_checked():
    nouns, adjs = [NounRow("naktis", "ночь", "time")], [AdjRow("geras", "-a", "хороший")]
    good = {"sem": {"naktis": ["time", "man"]}, "adjective_tags": {"geras": ["any", "woman"]},
            "countable": {"naktis": False}}
    assert check_class_overrides(good, nouns, adjs) == []
    bad = {"sem": {"naktis": ["night"], "lova": []}, "adjective_tags": {"geras": "person", "blogas": ["any"]},
           "countable": {"naktis": True, "stalas": False}}
    text = " ".join(check_class_overrides(bad, nouns, adjs))
    for word in ("night", "lova", "нужен список", "blogas", "только false", "stalas"):
        assert word in text
    assert "any" in " ".join(check_class_overrides({"sem": {"naktis": ["any"]}}, nouns, adjs))


def test_overrides_file_is_valid():
    """The real overrides: known classes and lemmas (the build stops on these problems)."""
    wl = ROOT / "data-src" / "wordlists"
    nouns, adjs = parse_nouns(wl / "01_nouns.md") + COUNTRY_ROWS, parse_adjectives(wl / "02_adjectives.md")
    assert check_class_overrides(OV, nouns, adjs) == [] and check_ru_overrides(OV, nouns, adjs) == []


def test_plural_only_override_checked():
    nouns = [NounRow("durys", "дверь", "home"), NounRow("naktis", "ночь", "time")]
    assert check_ru_overrides({"plural_only": ["durys"]}, nouns, []) == []
    text = " ".join(check_ru_overrides({"plural_only": ["sultys", "naktis"]}, nouns, []))
    assert "sultys" in text and "naktis" in text


def test_build_adj_russian_forms():
    a = build_adj(AdjRow("pavargęs", "-usi", "уставший"), ENTRY_PAVARGES, OV)
    assert a["ru_forms"]["pl"]["вин_од"] == "уставших" and a["ru_forms"]["m"]["им"] == "уставший"
    assert a["ru_problems"] == []


def test_build_noun_flags():
    assert build_noun(NounRow("duktė", "дочь", "family"), ENTRY_DUKTE, OV)["irregular"] is True
    assert build_noun(NounRow("duktė", "дочь", "family"), ENTRY_DUKTE, OV)["sem"] == ["person", "kin", "woman"]
    assert build_noun(NounRow("dėdė", "дядя", "family"), ENTRY_DEDE, OV)["gender"] == "m"


def test_build_noun_plural_only():
    n = build_noun(NounRow("durys", "дверь", "home"), ENTRY_DURYS, OV)
    assert "sg" not in n["forms"] and n["number"] == "pl_only"
    assert "sg" not in n["distractors"]


def test_sem_default_by_topic():
    ov = {"sem": {}}
    assert build_noun(NounRow("naktis", "ночь", "animals"), ENTRY_NAKTIS, ov)["sem"] == ["animal"]
    assert build_noun(NounRow("naktis", "ночь", "family"), ENTRY_NAKTIS, ov)["sem"] == ["person"]
    assert build_noun(NounRow("naktis", "ночь", "clothes"), ENTRY_NAKTIS, ov)["sem"] == ["clothing"]
    assert build_noun(NounRow("naktis", "ночь", "home"), ENTRY_NAKTIS, ov)["sem"] == []
    assert build_noun(NounRow("naktis", "ночь", "home"), ENTRY_NAKTIS, {})["sem"] == []


def country_records():
    out = {}
    for row in COUNTRY_ROWS:
        if row.topic == "countries":
            source, result, reasons = rule_candidate("noun", row, OV, {})
            assert source == "rule" and reasons == []
            out[row.lemma] = build_rule_noun(row, result, OV)
    return out


def test_country_forms():
    """Singular only; the forms by rule equal the Wiktionary tables (Lietuva has none there)."""
    records = country_records()
    assert set(records) == {"Lietuva", "Vokietija", "Prancūzija", "Ispanija", "Ukraina", "Japonija"}
    for n in records.values():
        assert n["number"] == "sg_only" and n["countable"] is False and n["sem"] == ["country"]
        assert set(n["forms"]) == {"sg"} and set(n["distractors"]) == {"sg"}
    assert records["Lietuva"]["forms"]["sg"] == {"V": "Lietuva", "K": "Lietuvos", "N": "Lietuvai", "G": "Lietuvą",
                                                 "Į": "Lietuva", "Vt": "Lietuvoje"}
    tables = read_subset(Path(__file__).parent / "fixtures" / "kaikki-countries.jsonl")
    assert {word for word, _ in tables} == set(records) - {"Lietuva"}
    for (word, _), entries in tables.items():
        wikt = noun_forms(pick_entry(entries)[0])
        assert wikt.number == "sg_only"
        assert {c: [records[word]["forms"]["sg"][c]] for c in CASES6} == {c: wikt.forms["sg"][c] for c in CASES6}


def test_countries_never_take_adjectives():
    """An adjective whose tags reach the countries (any, country) must have all of them in `exclude`."""
    countries = country_records()
    nat = load_naturalness(ROOT / "data-src" / "naturalness.yaml", ROOT / "data-src" / "naturalness",
                           ROOT / "data-src" / "picked")
    adjs = [{"id": "a_" + lemma, "lemma_m": lemma, "tags": tags} for lemma, tags in OV["adjective_tags"].items()]
    adjs += [{"id": "a_" + x, "lemma_m": x, "tags": [x[5:]]} for x in ("test_any", "test_country")]
    gate_adjectives(adjs, list(countries.values()), nat)
    reached = [a for a in adjs if {"any", "country"} & set(a["tags"])]
    assert len(reached) >= 2 and all(set(a["exclude"]) == set(countries) for a in reached)


def test_ispane_is_animate():
    subset = read_subset(ROOT / "data-src" / "kaikki-subset.jsonl")
    row = next(r for r in COUNTRY_ROWS if r.lemma == "ispanė")
    n = build_noun(row, pick_entry(subset[("ispanė", "noun")])[0], OV)
    assert n["ru_animate"] is True and n["ru_forms"]["pl"]["вин"] == "испанок"


def test_countable_from_kaikki_and_override():
    row = NounRow("sveikata", "здоровье", "body")
    assert build_noun(row, ENTRY_SVEIKATA, {})["countable"] is False
    nak = NounRow("naktis", "ночь", "time")
    assert build_noun(nak, ENTRY_NAKTIS, {"countable": {}})["countable"] is True
    assert build_noun(nak, ENTRY_NAKTIS, {"countable": {"naktis": False}})["countable"] is False


def test_build_adj_geras():
    a = build_adj(AdjRow("geras", "-a", "хороший"), ENTRY_GERAS, OV)
    assert a["id"] == "a_geras" and a["lemma_m"] == "geras"
    assert a["lemma_f"] == "gera" and a["pattern"] == "a_as"
    assert a["tags"] == OV["adjective_tags"]["geras"] and "person" in a["tags"] and "any" not in a["tags"]
    assert a["forms"]["f"]["sg"]["G"] == "gerą"
    assert a["irregular"] is False and a["stem_prefix"] == "ger"
    assert set(a["distractors"]) == {"m", "f"}


def test_build_adj_participle():
    a = build_adj(AdjRow("pavargęs", "-usi", "уставший"), ENTRY_PAVARGES, OV)
    assert a["pattern"] == "a_part" and a["tags"] == ["person", "animal"]
    assert a["forms"]["m"]["sg"]["K"] == "pavargusio"


def test_sync_wordlists(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    dst.mkdir()
    for name in WORDLIST_FILES + ("03_verbs.md",):
        (src / name).write_text("new " + name, encoding="utf-8")
    (dst / "01_nouns.md").write_text("old", encoding="utf-8")
    synced = sync_wordlists(src, dst)
    assert [n for n, _ in synced] == list(WORDLIST_FILES)
    assert (dst / "01_nouns.md").read_text(encoding="utf-8") == "new 01_nouns.md"
    assert not (dst / "03_verbs.md").exists()


def test_sync_wordlists_missing_source(tmp_path):
    assert sync_wordlists(tmp_path / "nope", tmp_path) == []


def test_duplicate_lemma_is_error():
    with pytest.raises(ValueError, match="naktis"):
        check_duplicates([NounRow("naktis", "a", "time"), NounRow("naktis", "b", "time")])


def test_adj_without_tags_fails_closed():
    a = build_adj(AdjRow("geras", "-a", "хороший"), ENTRY_GERAS, {"adjective_tags": {"didelis": ["any"]}})
    assert a["tags"] == []
    assert build_adj(AdjRow("geras", "-a", "хороший"), ENTRY_GERAS, {})["tags"] == []


def test_adjective_numbers_checked_and_written():
    """overrides.adjective_numbers: an adjective that stands with one number of the noun only (vienintelis: sg);
    the record carries `numbers` (both by default)."""
    nouns, adjs = [NounRow("naktis", "ночь", "time")], [AdjRow("geras", "-a", "хороший")]
    assert check_class_overrides({"adjective_numbers": {"geras": "sg"}}, nouns, adjs) == []
    assert check_class_overrides({"adjective_numbers": {"geras": "pl"}}, nouns, adjs) == []
    text = " ".join(check_class_overrides({"adjective_numbers": {"blogas": "sg", "geras": "both"}}, nouns, adjs))
    assert "adjective_numbers: blogas" in text and "adjective_numbers: geras" in text
    assert "adjective_numbers: naktis" in " ".join(
        check_class_overrides({"adjective_numbers": {"naktis": "sg"}}, nouns, adjs))
    row = AdjRow("geras", "-a", "хороший")
    assert build_adj(row, ENTRY_GERAS, {"adjective_numbers": {"geras": "sg"}})["numbers"] == ["sg"]
    assert build_adj(row, ENTRY_GERAS, {"adjective_numbers": {"didelis": "sg"}})["numbers"] == ["sg", "pl"]
    assert build_adj(row, ENTRY_GERAS, {})["numbers"] == ["sg", "pl"]


def test_singular_only_adjectives_in_overrides_and_published_data():
    """Ordinals, «последний», «единственный», superlatives of kin: their pairs were reviewed in the singular."""
    sg_only = {"pirmas", "antras", "paskutinis", "vienintelis", "jauniausias", "vyriausias"}
    assert sg_only <= {k for k, v in (OV.get("adjective_numbers") or {}).items() if v == "sg"}
    published = json.loads((ROOT / "public/data/adjectives.json").read_text(encoding="utf-8"))["items"]
    numbers = {a["lemma_m"]: a["numbers"] for a in published}
    assert all(numbers[lemma] == ["sg"] for lemma in sg_only)
    assert numbers["geras"] == ["sg", "pl"]
    assert all(numbers[k] == [v] for k, v in OV["adjective_numbers"].items())


def run_main(monkeypatch, *args):
    monkeypatch.chdir(ROOT)
    main(list(args))


def test_all_and_only_are_exclusive(monkeypatch, tmp_path):
    with pytest.raises(SystemExit):
        run_main(monkeypatch, "--out", str(tmp_path / "o"), "--report", str(tmp_path / "r.md"))
    with pytest.raises(SystemExit):
        run_main(monkeypatch, "--all", "--only", "data-src/stage1-words.txt", "--out", str(tmp_path / "o"),
                 "--report", str(tmp_path / "r.md"))


def test_trial_build_keeps_wordlists_copy(monkeypatch, tmp_path):
    wl = ROOT / "data-src" / "wordlists"
    before = {p.name: p.read_bytes() for p in wl.iterdir()}
    run_main(monkeypatch, "--only", "data-src/stage1-words.txt", "--out", str(tmp_path / "o"),
             "--report", str(tmp_path / "r.md"))
    assert {p.name: p.read_bytes() for p in wl.iterdir()} == before
    assert "Копия не обновлялась" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_json_is_compact(monkeypatch, tmp_path):
    run_main(monkeypatch, "--only", "data-src/stage1-words.txt", "--out", str(tmp_path / "o"),
             "--report", str(tmp_path / "r.md"))
    text = (tmp_path / "o" / "nouns.json").read_text(encoding="utf-8")
    assert "\n " not in text and '": ' not in text and text.endswith("}\n")


def test_unparsable_word_goes_to_report(monkeypatch, tmp_path, capsys):
    subset = tmp_path / "subset.jsonl"
    lines = []
    for line in (ROOT / "data-src" / "kaikki-subset.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if (d["word"], d["pos"]) == ("didelis", "adj"):
            d["inflection_templates"][0]["name"] = "lt-decl-dalyvis"      # wrong table layout: cells come out empty
        lines.append(json.dumps(d, ensure_ascii=False))
    subset.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (tmp_path / "subset.meta.json").write_text((ROOT / "data-src" / "kaikki-subset.meta.json").read_text())
    run_main(monkeypatch, "--only", "data-src/stage1-words.txt", "--subset", str(subset),
             "--out", str(tmp_path / "o"), "--report", str(tmp_path / "r.md"))
    report = (tmp_path / "r.md").read_text(encoding="utf-8")
    section = report.split("## Не удалось разобрать")[1].split("##")[0]
    assert "didelis" in section and "Error" in section
    ids = [n["id"] for n in json.loads((tmp_path / "o" / "adjectives.json").read_text(encoding="utf-8"))["items"]]
    assert "a_didelis" not in ids and "a_geras" in ids
    assert "failed: 1" in capsys.readouterr().out


DICT = ".cache/hunspell/myspell-lt-1.3.2/lt_LT"
HAVE_HUNSPELL = shutil.which("hunspell") is not None and (ROOT / (DICT + ".dic")).exists()
# kaimynė, nepatogus: no Wiktionary table, by rule / from the base patogus; giminės: -ės with the Russian
# «родственники» (gender unclear) and meniu (indeclinable): deferred. (tėtė and šuo, deferred in Task 2, now have
# manual tables.) Vokietija, Lietuva: countries, by rule; two words, the least a sentence place needs.
EXTRA = ["kaimynė", "nepatogus", "giminės", "meniu", "Vokietija", "Lietuva"]


def build_with_rules(monkeypatch, tmp_path, *extra_args):
    words = tmp_path / "words.txt"
    words.write_text((ROOT / "data-src" / "stage1-words.txt").read_text(encoding="utf-8") + "\n".join(EXTRA) + "\n",
                     encoding="utf-8")
    run_main(monkeypatch, "--only", str(words), "--out", str(tmp_path / "o"), "--report", str(tmp_path / "r.md"),
             *extra_args)
    items = {name: {i.get("lemma") or i.get("lemma_m"): i for i in json.loads(
        (tmp_path / "o" / name).read_text(encoding="utf-8"))["items"]} for name in ("nouns.json", "adjectives.json")}
    return items, (tmp_path / "r.md").read_text(encoding="utf-8")


def section(report, title):
    return report.split("## " + title + "\n")[1].split("\n## ")[0]


@pytest.mark.skipif(not HAVE_HUNSPELL, reason="hunspell or dictionary not installed")
def test_rule_words_and_deferred(monkeypatch, tmp_path):
    items, report = build_with_rules(monkeypatch, tmp_path, "--hunspell-dict", DICT)
    nouns, adjs = items["nouns.json"], items["adjectives.json"]
    k = nouns["kaimynė"]
    assert k["source"] == "rule" and k["pattern"] == "n_e" and k["gender"] == "f" and k["number"] == "both"
    assert k["forms"]["pl"]["K"] == "kaimynių" and "Š" not in k["forms"]["sg"]
    assert k["sem"] == ["person", "woman"] and k["stem_prefix"] == "kaimyn" and k["distractors"]["sg"]["K"]
    assert nouns["naktis"]["source"] == "wiktionary" and adjs["geras"]["source"] == "wiktionary"
    n = adjs["nepatogus"]
    assert n["source"] == "derived" and n["pattern"] == "a_us" and n["forms"]["m"]["sg"]["N"] == "nepatogiam"
    assert n["lemma_f"] == "nepatogi" and "Š" not in n["forms"]["f"]["sg"]

    v = nouns["Vokietija"]
    assert v["source"] == "rule" and v["number"] == "sg_only" and v["ru_forms"]["sg"]["вин"] == "Германию"
    assert "| Vokietija | noun | n_a | sg_only | по образцу |" in section(report, "Слова")

    # deferred words: only in «Отложены», nowhere else
    for word in ("giminės", "meniu"):
        assert word not in nouns
    deferred = section(report, "Отложены")
    assert "giminės" in deferred and "родственники" in deferred and "giminių" in deferred   # reason, proposed table
    assert "meniu" in deferred
    templates_json = (tmp_path / "o" / "templates.json").read_text(encoding="utf-8")
    examples = section(report, "Шаблоны")
    words_table = section(report, "Слова")
    for form in ("giminės", "giminių", "giminėms", "gimines", "giminėmis", "giminėse", "meniu"):
        assert form not in templates_json and form not in examples and form not in words_table

    by_rule = section(report, "Слова по образцу")
    assert "n_e" in by_rule and "kaimynė" in by_rule and "nepatogus" in by_rule
    assert "| kaimynė | noun | n_e | both | по образцу |" in words_table
    assert "| naktis | noun | n_is3 | both | Викисловарь |" in words_table


def test_rule_words_need_ispell(monkeypatch, tmp_path):
    """Without --hunspell-dict no form by rule is confirmed: every such word is deferred."""
    items, report = build_with_rules(monkeypatch, tmp_path)
    assert "kaimynė" not in items["nouns.json"] and "nepatogus" not in items["adjectives.json"]
    deferred = section(report, "Отложены")
    assert "kaimynė" in deferred and "ispell-lt" in deferred
