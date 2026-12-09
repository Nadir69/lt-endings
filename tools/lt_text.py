import unicodedata

_ACCENTS = {"̀", "́", "̃"}  # grave, acute, tilde
_DOT_ABOVE = "̇"


def strip_accents(s):
    """Remove stress marks; keep real letters (ė, ų, ū).

    U+0307 is dropped only after i/I (the dot of a stressed i), never after e.
    """
    out = []
    base = ""
    for ch in unicodedata.normalize("NFD", s):
        if ch in _ACCENTS:
            continue
        if ch == _DOT_ABOVE and base in ("i", "I"):
            continue
        if not unicodedata.combining(ch):
            base = ch
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def split_variants(s):
    """Split a cell on newlines, strip accents, drop empties and duplicates, keep order."""
    result = []
    for part in s.split("\n"):
        part = strip_accents(part).strip()
        if part and part not in result:
            result.append(part)
    return result
