"""Subset of the kaikki.org Lithuanian Wiktionary dump and extraction of declension forms."""
import argparse
import datetime
import hashlib
import json
from collections import namedtuple
from pathlib import Path

from lt_text import split_variants

CASES7 = ["V", "K", "N", "G", "Į", "Vt", "Š"]
DEFAULT_URL = "https://kaikki.org/dictionary/Lithuanian/kaikki.org-dictionary-Lithuanian.jsonl"
POS = {"noun", "adj"}

NounForms = namedtuple("NounForms", "forms number gender template countable")
AdjForms = namedtuple("AdjForms", "forms template")

NOUN_TEMPLATES = {"lt-decl-noun", "lt-decl-noun-unc"}
ADJ_TEMPLATES = {"lt-decl-adj", "lt-decl-adj-2", "lt-decl-dalyvis"}
SUPPORTED = NOUN_TEMPLATES | ADJ_TEMPLATES

# first argument position of each case block, and block size, per adjective template
_ADJ_LAYOUT = {
    "lt-decl-adj": (4, 4),
    "lt-decl-adj-2": (4, 4),
    "lt-decl-dalyvis": (8, 4),   # 8-cell blocks, only the first 4 (non-pronominal) are used
}
_ADJ_CELLS = [("m", "sg"), ("m", "pl"), ("f", "sg"), ("f", "pl")]


def extract_subset(full_path, lemmas, out_path, meta_path, url):
    """Write noun/adj entries for the given lemmas; return their count."""
    full_path = Path(full_path)
    count = 0
    with open(full_path, encoding="utf-8") as src, open(out_path, "w", encoding="utf-8") as out:
        for line in src:
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get("pos") in POS and d.get("word") in lemmas:
                out.write(line.rstrip("\n") + "\n")
                count += 1
    sha = hashlib.sha256(full_path.read_bytes()).hexdigest()
    downloaded = datetime.date.fromtimestamp(full_path.stat().st_mtime).isoformat()
    meta = {"source_url": url, "downloaded": downloaded, "sha256": sha}
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return count


def read_subset(path):
    result = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                result.setdefault((d["word"], d["pos"]), []).append(d)
    return result


def _template(entry):
    templates = entry.get("inflection_templates") or []
    return templates[0] if templates else None


def pick_entry(entries):
    """First entry with a supported declension template; flag if several have one."""
    good = [e for e in entries if (_template(e) or {}).get("name") in SUPPORTED]
    return (good[0] if good else None), len(good) > 1


def _cell(args, pos):
    return split_variants(args.get(str(pos), ""))


def _noun_gender(entry):
    """(gender, plural-only flag) from the `lt-noun` head template, else from the `g` argument of the plain `head`
    template (m, f, m-p ...); entries with neither (ledai) get it from the plural V ending of the table."""
    heads = entry.get("head_templates") or []
    arg = next((t["args"]["1"] for t in heads if t["name"] == "lt-noun" and t["args"].get("1")), None)
    if arg is None:
        arg = next((t["args"]["g"] for t in heads if t["name"] == "head" and t["args"].get("g")), None)
    if arg is not None:
        gender, _, suffix = arg.partition("-")
        return gender, suffix == "p"
    args = _template(entry)["args"]
    for word in split_variants(args.get("1", "")):
        for end, gender in (("ai", "m"), ("ūs", "m"), ("os", "f"), ("ės", "f")):
            if word.endswith(end):
                return gender, False
    raise ValueError("cannot determine gender: no lt-noun template or head `g`")


def noun_forms(entry):
    tpl = _template(entry)
    name, args = tpl["name"], tpl["args"]
    gender, plural_only = _noun_gender(entry)
    if name == "lt-decl-noun":
        sg = {c: _cell(args, 1 + 2 * i) for i, c in enumerate(CASES7)}
        pl = {c: _cell(args, 2 + 2 * i) for i, c in enumerate(CASES7)}
        if plural_only:
            forms, number = {"pl": pl}, "pl_only"
        else:
            forms, number = {"sg": sg, "pl": pl}, "both"
        countable = True
    elif name == "lt-decl-noun-unc":
        block = {c: _cell(args, 1 + i) for i, c in enumerate(CASES7)}
        if args.get("pl") == "1":
            forms, number, countable = {"pl": block}, "pl_only", True
        else:
            forms, number, countable = {"sg": block}, "sg_only", False
    else:
        raise ValueError("unsupported noun template: %s" % name)
    return NounForms(forms, number, gender, name, countable)


def adj_forms(entry):
    tpl = _template(entry)
    name, args = tpl["name"], tpl["args"]
    if name not in _ADJ_LAYOUT:
        raise ValueError("unsupported adjective template: %s" % name)
    block, _ = _ADJ_LAYOUT[name]
    forms = {"m": {"sg": {}, "pl": {}}, "f": {"sg": {}, "pl": {}}}
    for i, case in enumerate(CASES7):
        for j, (gender, number) in enumerate(_ADJ_CELLS):
            forms[gender][number][case] = _cell(args, i * block + j + 1)
    return AdjForms(forms, name)


def main():
    p = argparse.ArgumentParser(description="Extract the stage-1 subset from the kaikki dump")
    p.add_argument("--full", required=True)
    p.add_argument("--only", required=True, help="file with one lemma per line")
    p.add_argument("--out", default="data-src/kaikki-subset.jsonl")
    p.add_argument("--meta", default="data-src/kaikki-subset.meta.json")
    p.add_argument("--url", default=DEFAULT_URL)
    a = p.parse_args()
    lemmas = {w.strip() for w in open(a.only, encoding="utf-8") if w.strip()}
    n = extract_subset(a.full, lemmas, a.out, a.meta, a.url)
    print("%d entries for %d lemmas -> %s" % (n, len(lemmas), a.out))


if __name__ == "__main__":
    main()
