from collections import namedtuple

TOPICS = {
    "Люди": "people",
    "Семья": "family",
    "Профессии и занятия": "professions",
    "Тело и здоровье": "body",
    "Еда и напитки": "food",
    "Одежда, обувь, аксессуары": "clothes",
    "Дом и быт": "home",
    "Город и места": "city",
    "Транспорт и поездки": "transport",
    "Учёба": "study",
    "Работа и документы": "work",
    "Покупки, деньги, услуги": "shopping",
    "Время": "time",
    "Природа и погода": "nature",
    "Животные": "animals",
    "Досуг, спорт, искусство": "leisure",
    "Праздники": "holidays",
    "Государство": "state",
    "Разное": "misc",
}

COUNTRY_TOPICS = {"Страны": "countries", "Жители": "people"}      # 15_countries.md; its cities are not used

NounRow = namedtuple("NounRow", "lemma ru topic")
AdjRow = namedtuple("AdjRow", "lemma_m f_suffix ru")


def _entries(path):
    """Yield (current `##` heading or None, line) for lines inside ``` blocks."""
    heading = None
    in_block = False
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if line.startswith("```"):
                in_block = not in_block
            elif in_block:
                if line.strip():
                    yield heading, line
            elif line.startswith("## "):
                heading = line[3:].strip()


def _split_row(line):
    left, sep, ru = line.partition("\t")
    if not sep:
        raise ValueError("no TAB in word-list line: %r" % line)
    return left.strip(), ru.strip()


def parse_nouns(path):
    rows = []
    for heading, line in _entries(path):
        if heading not in TOPICS:
            raise ValueError("unknown topic heading: %r" % heading)
        lemma, ru = _split_row(line)
        rows.append(NounRow(lemma, ru, TOPICS[heading]))
    return rows


def parse_countries(path, picked):
    """Rows of the picked countries and residents, in the file's order; a picked lemma not there is an error."""
    rows = []
    for heading, line in _entries(path):
        lemma, ru = _split_row(line)
        if heading in COUNTRY_TOPICS and lemma in picked:
            rows.append(NounRow(lemma, ru, COUNTRY_TOPICS[heading]))
    missing = set(picked) - {r.lemma for r in rows}
    if missing:
        raise ValueError("picked words not among the countries and residents of %s: %s"
                         % (path, ", ".join(sorted(missing))))
    return rows


def parse_adjectives(path):
    rows = []
    for _, line in _entries(path):
        left, ru = _split_row(line)
        # Gender-specific entries (vedęs, ištekėjusi) have no ", -suffix": f_suffix is "".
        lemma_m, sep, f_suffix = (p.strip() for p in left.partition(","))
        if sep and not f_suffix.startswith("-"):
            raise ValueError("bad adjective form: %r" % line)
        rows.append(AdjRow(lemma_m, f_suffix, ru))
    return rows
