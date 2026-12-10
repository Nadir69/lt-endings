"""Spelling check of generated forms with Hunspell + ispell-lt (spec 3.2)."""
import shutil
import subprocess


def check_spelling(words, dict_base):
    """Return the words Hunspell rejects. `dict_base` is the dictionary path without .aff/.dic."""
    if shutil.which("hunspell") is None:
        raise RuntimeError("hunspell not found; install it with: brew install hunspell")
    if not words:
        return set()
    result = subprocess.run(
        ["hunspell", "-d", dict_base, "-l", "-i", "UTF-8"],
        input="".join(w + "\n" for w in words),
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}
