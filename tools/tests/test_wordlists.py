import re
from pathlib import Path

from wordlists import parse_adjectives, parse_nouns

WORDLISTS = Path(__file__).resolve().parents[2] / "data-src" / "wordlists"


def header_count(path):
    """Number in parentheses on the file's first line, e.g. '# Существительные (854)'."""
    with open(path, encoding="utf-8") as f:
        return int(re.search(r"\((\d+)\)", f.readline()).group(1))


def test_parse_nouns():
    rows = parse_nouns(WORDLISTS / "01_nouns.md")
    assert len(rows) == header_count(WORDLISTS / "01_nouns.md")
    by = {r.lemma: r for r in rows}
    assert by["naktis"].topic == "time" and by["naktis"].ru == "ночь"
    assert by["katė"].topic == "animals"
    assert by["kolega"].topic == "professions"


def test_parse_adjectives():
    rows = parse_adjectives(WORDLISTS / "02_adjectives.md")
    assert len(rows) == header_count(WORDLISTS / "02_adjectives.md")
    by = {r.lemma_m: r for r in rows}
    assert by["geras"].f_suffix == "-a"
    assert by["pavargęs"].f_suffix == "-usi"
    assert by["gražus"].ru == "красивый"
