import copy
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml
from build_data import main as build_main
from naturalness import (LISTS, _entry, adj_candidates, approved, candidates, doubt_notes, gate_adjectives,
                         gate_templates, is_gated, load_naturalness, template_decisions, text_key,
                         validate_naturalness)
from templates import load_templates, sample_fills

ROOT = Path(__file__).parents[2]


def _slice_build():
    """Nouns and adjectives of the slice (data-src/stage1-words.txt), built into a temporary folder: the seeded
    decisions describe the slice, while public/data holds the whole dictionary. No decisions here: every word is
    unreviewed, so none is left out."""
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="lt-endings-slice-") as tmp:
        out = Path(tmp)
        os.chdir(ROOT)
        try:
            build_main(["--only", "data-src/stage1-words.txt", "--out", str(out), "--report", str(out / "report.md"),
                        "--naturalness", str(out / "none.yaml")])
        finally:
            os.chdir(cwd)
        return [json.loads((out / name).read_text(encoding="utf-8"))["items"]
                for name in ("nouns.json", "adjectives.json")]


NOUNS, ADJS = _slice_build()
TEMPLATES = load_templates(ROOT / "data-src/templates.yaml")
HAVE_NODE = shutil.which("node") is not None


def template(tid):
    return copy.deepcopy(next(t for t in TEMPLATES if t["id"] == tid))


def lemmas(entries):
    return [e["lemma"] for e in entries]


def data_for(*templates, adjectives=None, **slots):
    """Naturalness data: {template_id: {"text": key, slot: lists}} for the given templates."""
    data = {"templates": {}, "adjectives": adjectives or {}, "notes": {}}
    for t in templates:
        data["templates"][t["id"]] = {"text": text_key(t), **slots}
    return data


def test_text_key_is_8_hex_of_lt_and_ru():
    t = template("miega")
    key = text_key(t)
    assert len(key) == 8 and all(c in "0123456789abcdef" for c in key)
    assert text_key({**t, "ru": t["ru"] + "!"}) != key and text_key({**t, "lt": t["lt"] + "!"}) != key


def test_candidates_include_irregular_nouns():
    slot = template("padekojau")["slots"]["a"]          # person, any
    assert "duktė" in lemmas(candidates(slot, NOUNS))
    assert "kelias" not in lemmas(candidates(template("po_g")["slots"]["a"], NOUNS))      # exclude still applies


def test_approved_takes_only_ok():
    slot = template("padekojau")["slots"]["a"]
    decisions = {"ok": ["mergaitė", "draugas", "duktė"], "no": ["mama"], "doubt": ["kolega"]}
    got = approved(slot, NOUNS, decisions)
    assert sorted(lemmas(got)) == ["draugas", "duktė", "mergaitė"]       # irregular duktė approved too
    assert all(e["numbers"] == ["sg", "pl"] for e in got)
    assert approved(slot, NOUNS, None) == []


def test_number_restriction():
    slot = template("padekojau")["slots"]["a"]
    got = approved(slot, NOUNS, {"ok": [{"draugas": "sg"}, "mama"]})
    assert {e["lemma"]: e["numbers"] for e in got} == {"draugas": ["sg"], "mama": ["sg", "pl"]}


def test_gate_sets_approved_and_drops_templates_without_words():
    miega, daug, pas = template("miega"), template("daug"), template("pas")
    dm = template("dm_patinka")                                      # a nouns-list place: never gated
    data = data_for(miega, a={"ok": ["mergaitė", {"draugas": "sg"}, "duktė"], "no": ["mama"], "doubt": ["katė"]})
    data["templates"]["pas"] = {"text": text_key(pas), "a": {"ok": ["mama"]}}      # one word: not enough
    kept, info = gate_templates([miega, daug, pas, dm], NOUNS, data)
    assert [t["id"] for t in kept] == ["miega", "dm_patinka"]
    slot = kept[0]["slots"]["a"]
    assert {e["lemma"]: e["numbers"] for e in slot["approved"]} == {
        "mergaitė": ["sg", "pl"], "draugas": ["sg"], "duktė": ["sg", "pl"]}
    assert "approved" not in kept[1]["slots"]["a"]
    assert [tid for tid, _ in info["no_words"]] == ["daug", "pas"]
    unreviewed = dict(info["unreviewed"])
    assert "mama" not in unreviewed["miega"]["a"] and "katė" not in unreviewed["miega"]["a"]
    assert "sūnus" in unreviewed["miega"]["a"] and "dm_patinka" not in unreviewed


def test_samples_come_from_approved_words_only():
    miega = template("miega")
    kept, _ = gate_templates([miega], NOUNS, data_for(miega, a={"ok": ["mergaitė", "draugas"]}))
    for f in sample_fills(kept[0], NOUNS, random.Random(1), n=5):
        assert f["a"]["noun"]["lemma"] in ("mergaitė", "draugas")


def test_changed_text_voids_decisions():
    miega = template("miega")
    data = data_for(miega, a={"ok": ["mergaitė", "draugas"]})
    changed = {**miega, "lt": "{a} dar miega."}
    kept, info = gate_templates([copy.deepcopy(changed)], NOUNS, data)
    assert kept == [] and info["text_changed"] == ["miega"]
    assert "mergaitė" in dict(info["unreviewed"])["miega"]["a"]


def test_validation():
    miega = template("miega")
    data = data_for(miega, a={"ok": ["mergaitė", "knyga", "draugas"], "no": ["draugas"], "doubt": []})
    data["templates"]["nera"] = {"text": "00000000"}
    data["templates"]["pas"] = {"text": text_key(template("pas")), "z": {"ok": ["mama"]}}
    data["templates"]["dm_patinka"] = {"text": text_key(template("dm_patinka")), "a": {"ok": ["knyga"]}}
    data["adjectives"] = {"a_nera": {"ok": ["knyga"]}, "a_pavargęs": {"ok": ["knyga", "mama"], "no": ["mama"]}}
    problems = "\n".join(validate_naturalness(data, TEMPLATES, NOUNS, ADJS))
    assert "draugas" in problems and "двух" in problems                          # in two lists
    assert "knyga" in problems and "miega" in problems                           # not a candidate: stale
    assert "nera" in problems and "z" in problems and "a_nera" in problems
    assert "dm_patinka" in problems                                              # nouns-list place is not gated
    assert "a_pavargęs" in problems                                              # knyga stale, mama twice
    ok = data_for(miega, a={"ok": ["mergaitė"]})
    assert validate_naturalness(ok, TEMPLATES, NOUNS, ADJS) == []


def test_validation_of_entries_and_unbuilt_words():
    miega = template("miega")
    bad = data_for(miega, a={"ok": [{"draugas": "du"}, {"mama": "sg", "draugas": "pl"}, 5], "maybe": []})
    problems = "\n".join(validate_naturalness(bad, TEMPLATES, NOUNS, ADJS))
    assert "du" in problems and "maybe" in problems and "5" in problems
    num = template("sk_laukiu")
    assert validate_naturalness(data_for(num, a={"ok": [{"draugas": "sg"}]}), TEMPLATES, NOUNS, ADJS)
    durys = data_for(template("pro"), a={"ok": [{"durys": "sg"}]})                 # durys has no singular
    assert validate_naturalness(durys, TEMPLATES, NOUNS, ADJS)
    # a word of the word list that this build did not make (a slice build) is skipped; an unknown word is not
    unbuilt = data_for(miega, a={"ok": ["kaimynė"]})
    assert validate_naturalness(unbuilt, TEMPLATES, NOUNS, ADJS, known_nouns={"kaimynė", "mama"}) == []
    assert validate_naturalness(unbuilt, TEMPLATES, NOUNS, ADJS, known_nouns={"mama"})
    assert validate_naturalness({**unbuilt, "adjectives": {"a_naujas": {"ok": ["mama"]}}}, TEMPLATES, NOUNS, ADJS,
                                known_nouns={"kaimynė"}, known_adjs={"a_naujas"}) == []


def test_adjectives_exclude_everything_but_ok():
    adjs = copy.deepcopy(ADJS)
    data = {"templates": {}, "notes": {}, "adjectives": {
        "a_pavargęs": {"ok": ["mama", "katė"], "no": ["draugas"], "doubt": ["kolega"]}}}
    unreviewed = dict(gate_adjectives(adjs, NOUNS, data))
    pav = next(a for a in adjs if a["id"] == "a_pavargęs")
    cands = lemmas(adj_candidates(pav, NOUNS))
    assert set(cands) >= {"mama", "katė", "draugas", "kolega", "mergaitė"} and "knyga" not in cands
    assert set(pav["exclude"]) == set(cands) - {"mama", "katė"}
    assert "mergaitė" in unreviewed["a_pavargęs"] and "draugas" not in unreviewed["a_pavargęs"]
    geras = next(a for a in adjs if a["id"] == "a_geras")
    assert len(geras["exclude"]) == len(NOUNS) and len(unreviewed["a_geras"]) == len(NOUNS)


def picked(nouns=None, adjectives=None, decisions=None):
    return {"templates": {}, "adjectives": decisions or {}, "notes": {},
            "picked": {"nouns": nouns or {}, "adjectives": adjectives or {}}}


def test_picked_pair_is_approved():
    adjs = copy.deepcopy(ADJS)
    data = picked(nouns={"mergaitė": ["geras"], "mama": []})
    todo = dict(gate_adjectives(adjs, NOUNS, data))
    by_id = {a["id"]: a for a in adjs}
    assert "mergaitė" not in by_id["a_geras"]["exclude"] and "mergaitė" in by_id["a_didelis"]["exclude"]
    assert "mama" in by_id["a_geras"]["exclude"]                  # looked, no pairs
    assert not any("mergaitė" in left or "mama" in left for left in todo.values())
    assert "draugas" in todo["a_geras"]
    assert validate_naturalness(data, TEMPLATES, NOUNS, ADJS) == []


def test_picked_adjective():
    adjs = copy.deepcopy(ADJS)
    data = picked(adjectives={"geras": ["draugas"]}, nouns={"mama": ["geras"]})     # either side approves
    todo = dict(gate_adjectives(adjs, NOUNS, data))
    geras = next(a for a in adjs if a["id"] == "a_geras")
    assert todo["a_geras"] == []
    assert set(geras["exclude"]) == {n["lemma"] for n in NOUNS} - {"draugas", "mama"}
    both = picked(adjectives={"geras": ["mama"]}, nouns={"mama": ["geras"]})
    assert validate_naturalness(both, TEMPLATES, NOUNS, ADJS) == []


@pytest.mark.parametrize("name", ["no", "doubt"])
def test_picked_contradicts_decision(name):
    for data in (picked(nouns={"mergaitė": ["geras"]}, decisions={"a_geras": {name: ["mergaitė"]}}),
                 picked(adjectives={"geras": ["mergaitė"]}, decisions={"a_geras": {name: ["mergaitė"]}})):
        problems = validate_naturalness(data, TEMPLATES, NOUNS, ADJS)
        assert len(problems) == 1 and all(w in problems[0] for w in ("mergaitė", "geras", name))


def test_picked_unknown_or_not_candidate():
    data = picked(nouns={"nerazodzio": [], "mama": ["neraadj"]}, adjectives={"pavargęs": ["knyga", "nera2"]})
    problems = "\n".join(validate_naturalness(data, TEMPLATES, NOUNS, ADJS))
    for word in ("nerazodzio", "neraadj", "nera2", "knyga"):
        assert word in problems
    assert "pavargęs" in problems and "не кандидат" in problems
    # words of the word lists that this build did not make are skipped
    unbuilt = picked(nouns={"kaimynė": ["naujas"], "mama": ["naujas"]}, adjectives={"naujas": ["mama"]})
    assert validate_naturalness(unbuilt, TEMPLATES, NOUNS, ADJS, known_nouns={"kaimynė"},
                                known_adjs={"a_naujas"}) == []


def test_picked_list_lemma_of_a_built_adjective_is_unknown():
    """A built adjective is named by its lemma_m; its word-list lemma (the id) would silently match nothing."""
    adj = {"id": "a_ištekėjusi", "lemma_m": "ištekėjęs", "tags": ["any"]}
    problems = validate_naturalness(picked(adjectives={"ištekėjusi": []}), TEMPLATES, NOUNS, [adj],
                                    known_adjs={"a_ištekėjusi"})
    assert len(problems) == 1 and "неизвестное слово 'ištekėjusi'" in problems[0]


def test_picked_load(tmp_path):
    main, folder = tmp_path / "naturalness.yaml", tmp_path / "picked"
    assert load_naturalness(main, picked_dir=folder)["picked"] == {"nouns": {}, "adjectives": {}}
    folder.mkdir()
    (folder / "p1.yaml").write_text("nouns:\n  obelis: [senas]\n  mama: []\n", encoding="utf-8")
    (folder / "p2.yml").write_text("adjectives:\n  languotas: [skara]\n", encoding="utf-8")
    assert load_naturalness(main, picked_dir=folder)["picked"] == {
        "nouns": {"obelis": ["senas"], "mama": []}, "adjectives": {"languotas": ["skara"]}}
    (folder / "p3.yaml").write_text("- a\n", encoding="utf-8")
    with pytest.raises(ValueError) as e:
        load_naturalness(main, picked_dir=folder)
    assert "шаблон" not in str(e.value)
    for bad, match in (("- a\n", "p3"), ("noun:\n  a: []\n", "noun"), ("nouns: [a]\n", "nouns"),
                       ("nouns:\n  medis: senas\n", "medis"), ("nouns:\n  medis:\n", "medis"),
                       ("nouns:\n  medis: [{a: sg}]\n", "medis"), ("nouns:\n  medis: [\n", "p3")):
        (folder / "p3.yaml").write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError, match=match):
            load_naturalness(main, picked_dir=folder)


def test_picked_key_in_two_files(tmp_path):
    (tmp_path / "picked").mkdir()
    for name in ("p1.yaml", "p2.yaml"):
        (tmp_path / "picked" / name).write_text("nouns:\n  obelis: [senas]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="obelis"):
        load_naturalness(tmp_path / "naturalness.yaml", picked_dir=tmp_path / "picked")


@pytest.mark.skipif(not HAVE_NODE, reason="node not installed")
def test_review_dump_approved_has_picked_pairs(tmp_path):
    nat = tmp_path / "naturalness.yaml"
    nat.write_text("{}", encoding="utf-8")
    (tmp_path / "picked").mkdir()
    (tmp_path / "picked" / "p1.yaml").write_text("nouns:\n  mergaitė: [geras]\n", encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "tools/review_dump.py"), "--approved", "--out", str(tmp_path / "o"),
                    "--naturalness", str(nat), "--templates", "miega"], cwd=ROOT, check=True)
    assert "- gera mergaitė — " in (tmp_path / "o" / "adjectives.md").read_text(encoding="utf-8")


def test_load_merges_files_and_rejects_duplicates(tmp_path):
    main = tmp_path / "naturalness.yaml"
    main.write_text("miega:\n  text: abc\n  a:\n    ok: [mama]\n    no: [katė]\nadjectives:\n"
                    "  a_geras: {ok: [mama], no: [on]}\n", encoding="utf-8")
    (tmp_path / "naturalness").mkdir()
    (tmp_path / "naturalness" / "b1.yaml").write_text(
        "daug:\n  text: def\n  a:\n    doubt: [katė]   # katės — неисчисл.?\n"
        "adjectives:\n  a_didelis: {ok: [namas]}\n",
        encoding="utf-8")
    data = load_naturalness(main, tmp_path / "naturalness")
    assert set(data["templates"]) == {"miega", "daug"} and set(data["adjectives"]) == {"a_geras", "a_didelis"}
    assert data["notes"][("daug", "a", "katė")] == "katės — неисчисл.?"
    assert data["templates"]["miega"]["a"]["no"] == ["katė"]                  # `no` is a key, not false
    assert data["adjectives"]["a_geras"] == {"ok": ["mama"], "no": ["on"]}
    (tmp_path / "naturalness" / "b2.yaml").write_text("miega:\n  text: abc\n", encoding="utf-8")
    with pytest.raises(ValueError, match="miega"):
        load_naturalness(main, tmp_path / "naturalness")
    (tmp_path / "naturalness" / "b2.yaml").write_text("adjectives:\n  a_geras: {ok: []}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="a_geras"):
        load_naturalness(main, tmp_path / "naturalness")
    assert load_naturalness(tmp_path / "missing.yaml", tmp_path / "missing")["templates"] == {}


def test_doubt_notes_from_comments():
    text = "\n".join([
        "miega:",
        "  text: abc",
        "  a:",
        "    ok: [mama]  # не сомнение",
        "    doubt: [katė, šuo]   # о животных",
        "einu_su:",
        "  b:",
        "    doubt:",
        "      # кот с собакой?",
        "      - katė",
        "      - {draugas: pl}  # друзья — ок?",
        "      - kolega",
        "adjectives:",
        "  a_geras:",
        "    doubt: [gripas]  # хороший грипп",
    ])
    assert doubt_notes(text) == {
        ("miega", "a", "katė"): "о животных", ("miega", "a", "šuo"): "о животных",
        ("einu_su", "b", "katė"): "кот с собакой?", ("einu_su", "b", "draugas"): "друзья — ок?",
        ("adjectives", "a_geras", "gripas"): "хороший грипп"}


def _decided(decisions):
    """{lemma: list name} of one place's or one adjective's ok / no / doubt."""
    return {e[0]: name for name in LISTS for e in map(_entry, (decisions or {}).get(name) or []) if e}


def _yaml_block(text, key, sub, where):
    """Lines of `  sub:` (a place, or an adjective id) inside the top-level `key:` (a template, or `adjectives`).
    The marker check reads the YAML text, so it needs these lines written plainly (block style)."""
    lines = text.split("\n")

    def block(head, lo, hi, level):
        start = next((i for i in range(lo, hi) if lines[i] == head), None)
        if start is None:
            pytest.fail("%s: no line %r - the «засев» marker check needs `%s:` / `  %s:` lines in block style"
                        % (where, head, key, sub))
        end = start + 1
        while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) > level):
            end += 1
        return start, end
    top, top_end = block("%s:" % key, 0, len(lines), 0)
    start, end = block("  %s:" % sub, top, top_end, 2)
    return lines[start:end]


def test_real_naturalness_keeps_every_seed_pair_decided():
    """The stage-1 seed (frozen fixture): every seeded pair is still decided in the real files (ok, no or doubt),
    never silently dropped, and its template's text still matches. A review batch may move an unnatural seed out of
    ok (controller's ruling); then a comment with «засев» naming the word stands in the same block."""
    seed = yaml.safe_load((ROOT / "tools/tests/fixtures/naturalness_seed.yaml").read_text(encoding="utf-8"))
    data = load_naturalness(ROOT / "data-src/naturalness.yaml", ROOT / "data-src/naturalness")
    places = [("adjectives", aid, dec, data["adjectives"].get(aid), "adjectives:" + aid)
              for aid, dec in seed.pop("adjectives").items()]
    for tid, rec in seed.items():
        assert template_decisions(data, template(tid)) is not None, "%s: text changed or decisions gone" % tid
        places += [(tid, place, dec, data["templates"][tid].get(place), tid)
                   for place, dec in rec.items() if place != "text"]
    missing, unmarked, kept, moved = [], [], 0, 0
    for key, sub, seeded, real, file_key in places:
        now = _decided(real)
        text = (ROOT / "data-src/naturalness" / data["files"][file_key]).read_text(encoding="utf-8")
        block = _yaml_block(text, key, sub, data["files"][file_key])
        for lemma in _decided(seeded):
            where = "%s/%s %s" % (key, sub, lemma)
            if lemma not in now:
                missing.append(where)
            elif now[lemma] == "ok":
                kept += 1
            else:
                moved += 1
                word = re.compile(r"(?<![\wąčęėįšųūž])%s(?![\wąčęėįšųūž])" % re.escape(lemma))
                if not any("засев" in line and word.search(line) for line in block):
                    unmarked.append(where)
    assert missing == [], missing
    assert unmarked == [], unmarked
    assert kept + moved == sum(len(_decided(seeded)) for *_, seeded, _, _ in places)


@pytest.mark.skipif(not HAVE_NODE, reason="node not installed")
def test_review_dump(tmp_path):
    miega, sk = template("miega_po"), template("sk_laukiu")
    nat = tmp_path / "naturalness.yaml"
    nat.write_text(yaml.safe_dump({
        "miega_po": {"text": text_key(miega), "a": {"ok": ["mama", "draugas"], "no": ["dėdė"]},
                     "b": {"ok": ["stalas", "medis"]}},
        "sk_laukiu": {"text": text_key(sk), "a": {"ok": ["draugas", "kolega"]}},
        "adjectives": {"a_pavargęs": {"ok": ["mama"], "no": ["katė"]}},
    }, allow_unicode=True), encoding="utf-8")
    out = tmp_path / "dump"
    subprocess.run([sys.executable, str(ROOT / "tools/review_dump.py"), "--out", str(out), "--naturalness", str(nat),
                    "--templates", "miega_po,sk_laukiu,dm_patinka"], cwd=ROOT, check=True)
    files = sorted(p.name for p in out.iterdir())
    assert files == ["adjectives.md", "miega_po.md", "sk_laukiu.md"]
    text = (out / "miega_po.md").read_text(encoding="utf-8")
    assert "- mergaitė (sg): Mergaitė miega po stalu." in text or "- mergaitė (sg): Mergaitė miega po medžiu." in text
    assert "dėdė" not in text and "\n- mama" not in text                  # reviewed words are not listed
    assert "спит под" in text
    num = (out / "sk_laukiu.md").read_text(encoding="utf-8")
    assert "- mergaitė (1): Laukiu vienos mergaitės." in num
    assert "- mergaitė (9): Laukiu devynių mergaičių." in num          # the place's max
    assert "- mama" not in num and "- draugas" not in num    # mama is excluded by the template, draugas approved
    assert sum("- mergaitė (%d): " % n in num for n in range(2, 9)) == 1    # a random 2-8, below the max of 9
    adj = (out / "adjectives.md").read_text(encoding="utf-8")
    pav = adj.split("## pavargęs")[1].split("\n## ")[0]
    assert "- pavargęs draugas — уставший друг" in pav and "mama" not in pav and "pavargusi katė" not in pav
    assert "- geras draugas — хороший друг" in adj


@pytest.mark.skipif(not HAVE_NODE, reason="node not installed")
def test_review_dump_approved(tmp_path):
    """--approved: every approved combination of a published template (MIN_WORDS), as sentences, with no word
    about decisions or reasons."""
    miega_po, sk, miega = template("miega_po"), template("sk_laukiu"), template("miega")
    nat = tmp_path / "naturalness.yaml"
    nat.write_text(yaml.safe_dump({
        "miega_po": {"text": text_key(miega_po), "a": {"ok": ["mama", {"draugas": "sg"}], "no": ["dėdė"],
                                                      "doubt": ["kolega"]},
                     "b": {"ok": ["stalas", "medis"], "no": ["kėdė"]}},
        "sk_laukiu": {"text": text_key(sk), "a": {"ok": ["draugas", "kolega"], "no": ["mergaitė"]}},
        "miega": {"text": text_key(miega), "a": {"ok": ["mama"]}},        # one word: not published, not dumped
        "adjectives": {"a_pavargęs": {"ok": ["mama"], "no": ["katė"], "doubt": ["kolega"]},
                       "a_bjaurus": {"ok": ["šuo"]}},
    }, allow_unicode=True), encoding="utf-8")
    nat.with_suffix("").mkdir()
    out = tmp_path / "dump"
    subprocess.run([sys.executable, str(ROOT / "tools/review_dump.py"), "--approved", "--out", str(out),
                    "--naturalness", str(nat), "--templates", "miega_po,sk_laukiu,dm_patinka,miega"],
                   cwd=ROOT, check=True)
    assert sorted(p.name for p in out.iterdir()) == ["adjectives.md", "miega_po.md", "sk_laukiu.md"]
    text = (out / "miega_po.md").read_text(encoding="utf-8")
    assert ("- mama (sg): Mama miega po stalu. — (Мама) спит под (столом)." in text
            or "- mama (sg): Mama miega po medžiu. — (Мама) спит под (деревом)." in text)
    assert "- draugas (sg): Draugas miega po " in text
    assert "- stalas (sg): " in text and "- medis (sg): " in text
    for word in ("dėdė", "kolega", "kėdė", "kėde"):
        assert word not in text
    num = (out / "sk_laukiu.md").read_text(encoding="utf-8")
    assert "- draugas (1): Laukiu vieno draugo." in num and "- draugas (9): Laukiu devynių draugų." in num
    assert sum("- draugas (%d): " % n in num for n in range(2, 9)) == 1
    assert "mergaitė" not in num
    adj = (out / "adjectives.md").read_text(encoding="utf-8")
    assert "- pavargusi mama — уставшая мама" in adj
    assert "katė" not in adj and "kolega" not in adj and "## geras" not in adj
    assert "## bjaurus (противный)" in adj        # the gloss the app renders (overrides.ru_forms), not the list's
    for name in ("miega_po.md", "sk_laukiu.md", "adjectives.md"):
        body = (out / name).read_text(encoding="utf-8")
        for word in ("naturalness", "Решения", "ok:", " ok ", "doubt", "непровер", "Непровер", "сомн", "одобр", "Одобр"):
            assert word not in body, (name, word)


@pytest.mark.skipif(not HAVE_NODE, reason="node not installed")
def test_review_dump_lemmas(tmp_path):
    """--lemmas: only the listed words in the template files; in adjectives.md only pairs whose noun or adjective is
    listed. An unknown lemma is named, not fatal. Works with and without --approved."""
    miega = template("miega")
    nat = tmp_path / "naturalness.yaml"
    words = tmp_path / "words.txt"

    def dump(out, lemma_lines, *extra):
        words.write_text(lemma_lines, encoding="utf-8")
        res = subprocess.run([sys.executable, str(ROOT / "tools/review_dump.py"), "--out", str(tmp_path / out),
                              "--naturalness", str(nat), "--templates", "miega", "--lemmas", str(words), *extra],
                             cwd=ROOT, check=True, capture_output=True, text=True)
        texts = [(tmp_path / out / name).read_text(encoding="utf-8") for name in ("miega.md", "adjectives.md")]
        return [[line for line in text.split("\n") if line.startswith("- ")] for text in texts] + [res.stderr]

    nat.write_text("{}", encoding="utf-8")
    rows, pairs, err = dump("todo", "mergaitė\n\nnerazodzio\n")
    assert rows and all(r.startswith("- mergaitė (") for r in rows)
    assert pairs and all("mergait" in p for p in pairs) and "- gera mergaitė — хорошая девочка" in pairs
    assert "nerazodzio" in err and "mergaitė" not in err

    nat.write_text(yaml.safe_dump({
        "miega": {"text": text_key(miega), "a": {"ok": ["mergaitė", "draugas"]}},
        "adjectives": {"a_geras": {"ok": ["mergaitė", "draugas"]}, "a_pavargęs": {"ok": ["mama", "draugas"]}},
    }, allow_unicode=True), encoding="utf-8")
    rows, pairs, _ = dump("approved", "mergaitė\npavargęs\n", "--approved")
    assert rows and all(r.startswith("- mergaitė (") for r in rows)
    assert sorted(p.split(" — ")[0] for p in pairs) == [
        "- gera mergaitė", "- pavargusi mama", "- pavargęs draugas"]


def test_review_dump_adjective_pairs_respect_adjective_numbers():
    """An adjective with `numbers` (overrides.adjective_numbers) binds only nouns with both numbers: an sg-only
    adjective is shown in the singular, a plural-only noun keeps its plural (medinės durys: one door), a pl-only
    adjective is shown in the plural."""
    import review_dump
    medinis = dict(next(a for a in ADJS if a["lemma_m"] == "medinis"), tags=["opening", "object"])
    knyga = next(n for n in NOUNS if n["lemma"] == "knyga")
    nat = {"templates": {}, "adjectives": {medinis["id"]: {"ok": ["durys", "knyga", "akmuo"]}}}
    nobody = {"templates": {}, "adjectives": {}}
    sg_only = dict(medinis, numbers=["sg"])
    for text in (review_dump.approved_adjectives_file([sg_only], NOUNS, nat),
                 review_dump.adjectives_file([sg_only], NOUNS, nobody)):
        assert "- medinė knyga — " in text and "- medinės durys — " in text
    possible = len(adj_candidates(sg_only, NOUNS))
    assert "непроверенных %d / %d" % (possible, possible) in review_dump.adjectives_file([sg_only], NOUNS, nobody)
    pl_only = dict(medinis, numbers=["pl"])
    text = review_dump.approved_adjectives_file([pl_only], NOUNS, nat)
    assert "- medinės knygos — " in text and "- medinės durys — " in text
    assert review_dump.adjective_pair(pl_only, knyga).startswith("medinės knygos — ")
    assert review_dump.adjective_pair(medinis, knyga).startswith("medinė knyga — ")     # no `numbers`: both


def test_approved_specs_never_borrow_unapproved_words():
    """--approved fills the other place with approved words only: no approved word there, no sentence."""
    import review_dump
    t = template("miega_po")
    nat = {"templates": {"miega_po": {"text": text_key(t), "a": {"ok": ["mama", "draugas"]},
                                      "b": {"ok": [], "no": ["stalas", "lova", "medis"]}}}, "adjectives": {}}
    assert review_dump.template_specs(t, NOUNS, nat, random.Random(1), "approved") == []
    nat["templates"]["miega_po"]["b"] = {"ok": ["stalas"]}
    rows = review_dump.template_specs(t, NOUNS, nat, random.Random(1), "approved")
    stalas = next(n["id"] for n in NOUNS if n["lemma"] == "stalas")
    assert {spec["fills"]["b"]["nounId"] for name, _, _, spec in rows if name == "a"} == {stalas}


def build(monkeypatch, tmp_path, naturalness):
    from build_data import main
    monkeypatch.chdir(ROOT)
    main(["--only", "data-src/stage1-words.txt", "--out", str(tmp_path / "o"), "--report", str(tmp_path / "r.md"),
          "--naturalness", str(naturalness)])
    out = {name: json.loads((tmp_path / "o" / ("%s.json" % name)).read_text(encoding="utf-8"))["items"]
           for name in ("templates", "adjectives", "nouns")}
    return out, (tmp_path / "r.md").read_text(encoding="utf-8")


def section(report, title):
    return report.split("## " + title + "\n")[1].split("\n## ")[0]


def test_build_writes_the_gate(monkeypatch, tmp_path):
    nat = tmp_path / "nat" / "naturalness.yaml"
    nat.parent.mkdir()
    # the stage-1 slice seed as it was before Task 6 split it into batch files
    seed = (ROOT / "tools/tests/fixtures/naturalness_seed.yaml").read_text(encoding="utf-8")
    # drop the decisions of `pas`, void those of `miega` by a stale key, put one doubt with a note
    seed = seed.replace("pas:\n", "pas_old:\n").replace("miega:\n  text: '%s'" % text_key(template("miega")),
                                                        "miega:\n  text: 'deadbeef'")
    nat.write_text(seed.replace("pas_old:", "pas_gone:"), encoding="utf-8")
    with pytest.raises(SystemExit):                     # an unknown template id is a build error
        build(monkeypatch, tmp_path, nat)
    lines = seed.split("\n")
    i = lines.index("pas_old:")
    del lines[i:i + 4]
    nat.write_text("\n".join(lines), encoding="utf-8")
    (nat.parent / "naturalness").mkdir()
    (nat.parent / "naturalness" / "b1.yaml").write_text(
        "adjectives:\n  a_pavargęs:\n    ok: [mama, draugas]\n    doubt: [katė]  # кошка устала?\n", encoding="utf-8")
    with pytest.raises(SystemExit):                     # a_pavargęs is in the main file too
        build(monkeypatch, tmp_path, nat)
    nat.write_text("\n".join(lines).replace("  a_pavargęs:\n", "  a_pavargęs_old:\n"), encoding="utf-8")
    with pytest.raises(SystemExit):                     # unknown adjective id
        build(monkeypatch, tmp_path, nat)
    lines2 = "\n".join(lines).split("\n")
    j = lines2.index("  a_pavargęs:")
    del lines2[j:j + 2]
    nat.write_text("\n".join(lines2), encoding="utf-8")
    out, report = build(monkeypatch, tmp_path, nat)

    ids = [t["id"] for t in out["templates"]]
    assert "pas" not in ids and "miega" not in ids and "padekojau" in ids and "dm_patinka" in ids
    pad = next(t for t in out["templates"] if t["id"] == "padekojau")["slots"]["a"]
    assert {"lemma": "duktė", "numbers": ["sg", "pl"]} in pad["approved"]
    assert "approved" not in next(t for t in out["templates"] if t["id"] == "dm_patinka")["slots"]["a"]
    adjs = {a["id"]: a for a in out["adjectives"]}
    assert adjs["a_geras"]["exclude"] == []
    assert set(adjs["a_pavargęs"]["exclude"]) == {"mergaitė", "sūnus", "duktė", "brolis", "dėdė", "kolega", "katė"}

    no_words = section(report, "Шаблоны без слов")
    assert "pas" in no_words and "miega" in no_words and "padekojau" not in no_words
    assert "miega" in section(report, "Текст изменился")
    todo = section(report, "Непроверенные сочетания")
    assert "pas" in todo and "a_pavargęs: 6" in todo and "padekojau" not in todo
    assert "katė" in section(report, "Сомнительные") and "кошка устала?" in section(report, "Сомнительные")
    assert ". pas: Einu pas {a}." not in section(report, "Шаблоны")


def test_build_leaves_out_nouns_no_task_can_use(monkeypatch, tmp_path):
    """Every pair is decided `no`, but: miega takes mergaitė, draugas and the irregular duktė; geras + naktis and
    miega + sūnus are unreviewed; pas has one approved word (brolis), so it is not published."""
    data = {"adjectives": {a["id"]: {"no": lemmas(adj_candidates(a, NOUNS))} for a in ADJS}}
    for t in TEMPLATES:
        gated = {name: {"no": lemmas(candidates(slot, NOUNS))} for name, slot in t["slots"].items() if is_gated(slot)}
        if gated:
            data[t["id"]] = {"text": text_key(t), **gated}

    def move(decisions, words, to=None):
        decisions["no"] = [w for w in decisions["no"] if w not in words]
        if to:
            decisions[to] = words
    move(data["miega"]["a"], ["mergaitė", "draugas", "duktė"], "ok")
    move(data["miega"]["a"], ["sūnus"])
    move(data["pas"]["a"], ["brolis"], "ok")
    move(data["adjectives"]["a_geras"], ["mergaitė"], "ok")
    move(data["adjectives"]["a_geras"], ["naktis"])
    nat = tmp_path / "naturalness.yaml"
    nat.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    out, report = build(monkeypatch, tmp_path, nat)

    listed = {w for t in out["templates"] for slot in t["slots"].values() for w in slot.get("nouns", [])}
    built = set(lemmas(NOUNS))
    assert "knyga" in listed and not {"brolis", "naktis", "sūnus"} & listed
    kept = set(lemmas(out["nouns"]))
    assert kept == {"mergaitė", "draugas", "duktė", "sūnus", "naktis"} | (listed & built)
    assert "brolis" in built - kept
    geras = next(a for a in out["adjectives"] if a["id"] == "a_geras")
    assert set(geras["exclude"]) == kept - {"mergaitė"}
    left_out = section(report, "Существительные вне заданий")
    assert "Не попали в nouns.json: %d." % len(built - kept) in left_out
    assert set(left_out.strip().split("\n")[-1].split(", ")) == built - kept
    assert "| brolis | noun |" in section(report, "Слова")               # the other sections still see every noun


def test_duplicate_key_in_one_file_is_an_error(tmp_path):
    main = tmp_path / "naturalness.yaml"
    main.write_text("miega:\n  text: abc\nmiega:\n  text: def\n", encoding="utf-8")
    with pytest.raises(ValueError, match="miega"):
        load_naturalness(main)
    main.write_text("adjectives:\n  a_geras: {ok: [mama]}\n  a_geras: {ok: [katė]}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="a_geras"):
        load_naturalness(main)
    main.write_text("miega:\n  text: abc\n  a:\n    ok: [mama]\n    ok: [katė]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ok"):
        load_naturalness(main)


def test_yml_files_load_too(tmp_path):
    main = tmp_path / "naturalness.yaml"
    main.write_text("miega:\n  text: abc\n", encoding="utf-8")
    (tmp_path / "naturalness").mkdir()
    (tmp_path / "naturalness" / "b1.yml").write_text("daug:\n  text: def\n", encoding="utf-8")
    assert set(load_naturalness(main, tmp_path / "naturalness")["templates"]) == {"miega", "daug"}
    (tmp_path / "naturalness" / "b2.yaml").write_text("daug:\n  text: x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="daug"):
        load_naturalness(main, tmp_path / "naturalness")


def test_published_gated_places_carry_approved():
    published = json.loads((ROOT / "public/data/templates.json").read_text(encoding="utf-8"))["items"]
    gated = [(t["id"], name, slot) for t in published for name, slot in t["slots"].items()
             if "sem" in slot and "nouns" not in slot and "pronouns" not in slot]
    assert len(gated) >= 40
    for tid, name, slot in gated:
        assert isinstance(slot.get("approved"), list) and len(slot["approved"]) >= 2, (tid, name)
        assert all(set(e) == {"lemma", "numbers"} and e["numbers"] for e in slot["approved"]), (tid, name)
