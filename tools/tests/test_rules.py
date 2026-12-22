"""Forms by pattern (stage 2a task 2): exact tables, None for unsupported types, notes, and the accuracy of the rules
against every Wiktionary table of a supported type."""
from collections import defaultdict
from pathlib import Path

import shutil

import pytest
from kaikki import adj_forms, noun_forms, pick_entry, read_subset
from patterns import adj_pattern, noun_pattern
from rules import CASES6, derive_ne, feminine_lemma, rival_forms, rule_adj, rule_noun, spelling_notes
from wordlists import parse_nouns

ROOT = Path(__file__).parents[2]
DATA = read_subset(ROOT / "data-src" / "kaikki-subset.jsonl")
DICT = str(ROOT / ".cache" / "hunspell" / "myspell-lt-1.3.2" / "lt_LT")
HAVE_HUNSPELL = shutil.which("hunspell") is not None and Path(DICT + ".dic").exists()
RU = {r.lemma: r.ru for r in parse_nouns(ROOT / "data-src" / "wordlists" / "01_nouns.md")}


def table(sg=None, pl=None):
    out = {}
    if sg:
        out["sg"] = {c: [f] for c, f in zip(CASES6, sg.split())}
    if pl:
        out["pl"] = {c: [f] for c, f in zip(CASES6, pl.split())}
    return out


def adj_table(m_sg, m_pl, f_sg, f_pl):
    return {"m": table(m_sg, m_pl), "f": table(f_sg, f_pl)}


@pytest.mark.parametrize("lemma,ru,pattern,gender,number,expected", [
    ("kaimynė", "соседка", "n_e", "f", "both",
     table("kaimynė kaimynės kaimynei kaimynę kaimyne kaimynėje",
           "kaimynės kaimynių kaimynėms kaimynes kaimynėmis kaimynėse")),
    ("tėtis", "папа", "n_is", "m", "both",
     table("tėtis tėčio tėčiui tėtį tėčiu tėtyje", "tėčiai tėčių tėčiams tėčius tėčiais tėčiuose")),
    ("kepsnys", "жаркое", "n_is", "m", "both",
     table("kepsnys kepsnio kepsniui kepsnį kepsniu kepsnyje",
           "kepsniai kepsnių kepsniams kepsnius kepsniais kepsniuose")),
    ("kelias", "дорога", "n_as", "m", "both",
     table("kelias kelio keliui kelią keliu kelyje", "keliai kelių keliams kelius keliais keliuose")),
    ("vaistai", "лекарства", "n_as", "m", "pl_only",
     table(pl="vaistai vaistų vaistams vaistus vaistais vaistuose")),
    ("salotos", "салат", "n_a", "f", "pl_only",
     table(pl="salotos salotų salotoms salotas salotomis salotose")),
    ("glaudės", "плавки", "n_e", "f", "pl_only",
     table(pl="glaudės glaudžių glaudėms glaudes glaudėmis glaudėse")),
    ("pietūs", "обед", "n_us", "m", "pl_only",
     table(pl="pietūs pietų pietums pietus pietumis pietuose")),
    ("dukterėčia", "племянница", "n_a", "f", "both",
     table("dukterėčia dukterėčios dukterėčiai dukterėčią dukterėčia dukterėčioje",
           "dukterėčios dukterėčių dukterėčioms dukterėčias dukterėčiomis dukterėčiose")),
    ("dėstytojas", "преподаватель", "n_as", "m", "both",
     table("dėstytojas dėstytojo dėstytojui dėstytoją dėstytoju dėstytojuje",
           "dėstytojai dėstytojų dėstytojams dėstytojus dėstytojais dėstytojuose")),
    ("akiniai", "очки", "n_as", "m", "pl_only",
     table(pl="akiniai akinių akiniams akinius akiniais akiniuose")),
    ("muziejus", "музей", "n_us", "m", "both",
     table("muziejus muziejaus muziejui muziejų muziejumi muziejuje",
           "muziejai muziejų muziejams muziejus muziejais muziejuose")),
])
def test_noun_tables(lemma, ru, pattern, gender, number, expected):
    r = rule_noun(lemma, ru, {})
    assert (r.pattern, r.gender, r.number, r.notes) == (pattern, gender, number, [])
    assert r.forms == expected


def test_no_vocative():
    assert "Š" not in rule_noun("kelias", "дорога", {}).forms["sg"]
    assert "Š" not in rule_adj("platus", "plati", {}).forms["m"]["pl"]


def test_plural_only_ys_is_feminine_third_declension():
    assert rule_noun("kosulys", "кашель", {"plural_only": ["sultys"]}).pattern == "n_is"
    r = rule_noun("sultys", "сок", {"plural_only": ["sultys"]})
    assert (r.pattern, r.gender, r.number) == ("n_is3", "f", "pl_only")
    assert r.forms["pl"]["K"] == ["sulčių"] and r.forms["pl"]["Vt"] == ["sultyse"]
    assert r.notes                       # K pl -ių / -ų is not certain (durų, grindų)


def test_platus():
    r = rule_adj("platus", "plati", {})
    assert (r.pattern, r.notes) == ("a_us", [])
    assert r.forms == adj_table("platus plataus plačiam platų plačiu plačiame",
                                "platūs plačių platiems plačius plačiais plačiuose",
                                "plati plačios plačiai plačią plačia plačioje",
                                "plačios plačių plačioms plačias plačiomis plačiose")


def test_nepatogus_by_rule_and_from_base():
    expected = adj_table("nepatogus nepatogaus nepatogiam nepatogų nepatogiu nepatogiame",
                         "nepatogūs nepatogių nepatogiems nepatogius nepatogiais nepatogiuose",
                         "nepatogi nepatogios nepatogiai nepatogią nepatogia nepatogioje",
                         "nepatogios nepatogių nepatogioms nepatogias nepatogiomis nepatogiose")
    assert rule_adj("nepatogus", "nepatogi", {}).forms == expected
    base = adj_forms(pick_entry(DATA[("patogus", "adj")])[0]).forms
    assert derive_ne("nepatogus", "patogus", base) == expected
    with pytest.raises(ValueError):
        derive_ne("nepatogus", "gražus", base)


def test_soft_adjectives_harden_before_i():
    r = rule_adj("tuščias", "tuščia", {})
    assert r.forms["m"]["sg"]["K"] == ["tuščio"] and r.forms["m"]["sg"]["Vt"] == ["tuščiame"]
    assert r.forms["m"]["pl"]["V"] == ["tušti"] and r.forms["m"]["pl"]["N"] == ["tuštiems"]
    assert r.forms["f"]["pl"]["K"] == ["tuščių"]


def test_comparative_plural():
    r = rule_adj("jaunesnis", "jaunesnė", {})
    assert r.pattern == "a_is"
    assert r.forms["m"]["pl"]["V"] == ["jaunesni"] and r.forms["m"]["pl"]["N"] == ["jaunesniems"]
    assert rule_adj("vasarinis", "vasarinė", {}).forms["m"]["pl"]["V"] == ["vasariniai"]


def test_feminine_lemma():
    assert feminine_lemma("geras", "-a") == "gera"
    assert feminine_lemma("tuščias", "-ia") == "tuščia"
    assert feminine_lemma("platus", "-i") == "plati"
    assert feminine_lemma("medinis", "-ė") == "medinė"
    assert feminine_lemma("kitoks", "-ia") is None
    assert feminine_lemma("miręs", "") is None


@pytest.mark.parametrize("lemma", ["mėnuo", "šuo", "meniu", "taksi", "metro", "miegamasis"])
def test_unsupported_nouns(lemma):
    assert rule_noun(lemma, "x", {}) is None


@pytest.mark.parametrize("lemma_m,lemma_f", [("miręs", "mirusi"), ("vedęs", "vedusi"), ("baigiamasis", "baigiamoji"),
                                             ("kitoks", "kitokia"), ("geras", "graži")])
def test_unsupported_adjectives(lemma_m, lemma_f):
    assert rule_adj(lemma_m, lemma_f, {}) is None


@pytest.mark.parametrize("lemma,ru", [("kolegė", "коллега"), ("tėtė", "папа (разг.)"), ("žmonės", "люди"),
                                      ("giminės", "родственники")])
def test_feminine_ending_with_male_russian_is_noted(lemma, ru):
    assert rule_noun(lemma, ru, {}).notes


@pytest.mark.parametrize("lemma,ru", [("kolegė", "коллега (ж.)"), ("narė", "член (организации, ж.)"),
                                      ("galva", "голова"), ("kaimynė", "соседка"),
                                      ("mašina", "машина"), ("pamoka", "урок")])
def test_feminine_ending_with_other_russian_is_not_noted(lemma, ru):
    assert rule_noun(lemma, ru, {}).notes == []


# --------------------------------------------------------------- accuracy against Wiktionary

# Cells where the Wiktionary table itself is wrong: ispell-lt rejects its form and accepts the rule's one
# (checked 2026-12-18 with myspell-lt 1.3.2). These words do not count for the rule's accuracy.
WIKTIONARY_ERRORS = {
    ("šlapias", "adj"): "m pl V/N šlapii, šlapiiems (ispell-lt: šlapi, šlapiems)",
    ("šviežias", "adj"): "m pl V/N šviežii, šviežiiems (ispell-lt: švieži, šviežiems)",
    ("darbuotojas", "noun"): "sg Vt darbuotoje (ispell-lt: darbuotojuje)",
    ("kirpėjas", "noun"): "sg Vt kirpėje (ispell-lt: kirpėjuje)",
    ("vedėjas", "noun"): "sg Vt vedėje (ispell-lt: vedėjuje)",
    ("minutė", "noun"): "sg Į / pl G mintte, minttes (typo; ispell-lt: minute, minutes)",
    ("pamotė", "noun"): "gender m (pamotė «мачеха» is feminine)",
    ("vyresnis", "adj"): "every cell is «—»",
}
MIN_ACCURACY = 0.97
RULE_TYPES = {"n_as", "n_is", "n_ius", "n_us", "n_a", "n_e", "n_is3", "a_as", "a_is", "a_us"}


def _wiktionary_words():
    """(key, Wiktionary forms, pattern, gender or None) of every word with a supported table of a rule type."""
    out = []
    for key in sorted(DATA):
        word, pos = key
        entry = pick_entry(DATA[key])[0]
        if entry is None:
            continue
        try:
            if pos == "noun":
                nf = noun_forms(entry)
                out.append((key, nf.forms, noun_pattern(nf.forms), nf.gender))
            else:
                af = adj_forms(entry)
                out.append((key, af.forms, adj_pattern(word, af.template), None))
        except ValueError:
            continue
    return [w for w in out if w[2] in RULE_TYPES]


WIKTIONARY = _wiktionary_words()
PLURAL_ONLY = [f["pl"]["V"][0] for (_, pos), f, _, _ in WIKTIONARY if pos == "noun" and "sg" not in f]


def _rule_for(key, forms):
    word, pos = key
    if pos == "noun":
        lemma = forms["sg"]["V"][0] if "sg" in forms else forms["pl"]["V"][0]
        return rule_noun(lemma, RU.get(word, ""), {"plural_only": PLURAL_ONLY})
    return rule_adj(word, forms["f"]["sg"]["V"][0], {})


def _mismatches(forms, gender, r):
    """Cells whose rule form is not among the Wiktionary variants (only the numbers Wiktionary has: sg-only words
    get a plural from the rule that cannot be compared), and a gender mismatch."""
    if r is None:
        return ["rule: None"]
    bad = []

    def walk(wk, rk, path):
        for k, v in wk.items():
            if k == "Š":
                continue
            if isinstance(v, list):
                got = (rk.get(k) or [None])[0]
                if got not in v:
                    bad.append("%s %s≠%s" % ("/".join(path + (k,)), got, "/".join(v)))
            else:
                walk(v, rk.get(k, {}), path + (k,))
    walk(forms, r.forms, ())
    if gender is not None and r.gender != gender:
        bad.append("gender %s≠%s" % (r.gender, gender))
    return bad


def _accuracy(spelling):
    """Per type: (words, matching words, mismatch lines) over the Wiktionary words the pipeline would publish.
    Without `spelling` (no Hunspell), -is nouns are left out: their type (brolis vs naktis) is decided by ispell-lt."""
    results = {}
    for key, forms, pattern, gender in WIKTIONARY:
        if key not in WIKTIONARY_ERRORS:
            r = _rule_for(key, forms)
            lemma = forms["sg"]["V"][0] if key[1] == "noun" and "sg" in forms else (
                forms["pl"]["V"][0] if key[1] == "noun" else key[0])
            results[key] = (lemma, r, forms, pattern, gender)
    extra = {}
    if spelling:
        extra = spelling_notes({k: (v[0], v[1]) for k, v in results.items() if v[1] is not None}, DICT)
    total, good, report = defaultdict(int), defaultdict(int), []
    for key, (lemma, r, forms, pattern, gender) in sorted(results.items()):
        if r is not None and (r.notes or extra.get(key)):
            continue                      # the pipeline is not sure: such a word is deferred, never shown
        if not spelling and r is not None and rival_forms(lemma, r):
            continue
        kind = pattern + ("/pl" if key[1] == "noun" and "sg" not in forms else "")
        total[kind] += 1
        bad = _mismatches(forms, gender, r)
        if bad:
            report.append("%s %s: %s" % (kind, key[0], "; ".join(bad)))
        else:
            good[kind] += 1
    return total, good, report


def _check_accuracy(spelling):
    total, good, report = _accuracy(spelling)
    low = ["%s %d/%d" % (k, good[k], total[k]) for k in sorted(total) if good[k] < MIN_ACCURACY * total[k]]
    assert not low, "accuracy below %.0f%%: %s\n%s" % (MIN_ACCURACY * 100, ", ".join(low), "\n".join(report))
    assert sum(total.values()) > 550


def test_rules_match_wiktionary_without_spelling():
    _check_accuracy(spelling=False)


@pytest.mark.skipif(not HAVE_HUNSPELL, reason="hunspell or dictionary not installed")
def test_rules_match_wiktionary():
    """The whole pipeline (rule + ispell-lt notes) against every Wiktionary table of a rule type."""
    _check_accuracy(spelling=True)


def test_wiktionary_errors_are_still_errors():
    """The exclusion list must not hide a word the rule now matches (or that left the subset)."""
    found = {k: (f, g) for k, f, _, g in WIKTIONARY}
    for key in WIKTIONARY_ERRORS:
        if key == ("vyresnis", "adj"):
            continue
        forms, gender = found[key]
        assert _mismatches(forms, gender, _rule_for(key, forms)), key


def test_gender_by_ending_is_noted_when_wiktionary_says_masculine():
    """A Wiktionary noun of the rule's own type whose gender differs from the ending's (kolega, dėdė: masculine in
    -a/-ė) gets a note from the rule, so it would be deferred. (A type mismatch, naktis vs brolis, is caught by
    ispell-lt: see test_rules_match_wiktionary.)"""
    checked = 0
    for (word, pos), forms, pattern, gender in WIKTIONARY:
        if pos != "noun" or (word, pos) in WIKTIONARY_ERRORS:
            continue
        r = _rule_for((word, pos), forms)
        if r is not None and r.pattern == pattern and r.gender != gender:
            checked += 1
            assert r.notes, word
    assert checked >= 2                   # kolega, dėdė
