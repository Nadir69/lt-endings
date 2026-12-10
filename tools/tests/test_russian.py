import json
from pathlib import Path

from russian import RU_CASES, adj_ru, noun_ru, render_ru, ru_lemma
from templates import load_templates, validate_templates

ROOT = Path(__file__).parents[2]


def _items(name):
    return json.loads((ROOT / "public/data" / name).read_text(encoding="utf-8"))["items"]


NOUNS = _items("nouns.json")
ADJS = _items("adjectives.json")
TEMPLATES = load_templates(ROOT / "data-src/templates.yaml")


def T(tid):
    return next(t for t in TEMPLATES if t["id"] == tid)


def fill(lemma, number, adj=None):
    return {"noun": next(n for n in NOUNS if n["lemma"] == lemma), "number": number,
            "adj": next(a for a in ADJS if a["lemma_m"] == adj) if adj else None}


def test_ru_lemma():
    assert ru_lemma("дочь (книжн.)") == "дочь"
    assert ru_lemma("дорога, путь") == "дорога"
    assert ru_lemma("уставший") == "уставший"


def test_noun_ru_forms():
    les = noun_ru("лес")
    assert les["ru_forms"]["sg"]["дат"] == "лесу" and les["ru_forms"]["sg"]["мест"] == "лесу"
    assert les["ru_forms"]["sg"]["пр"] == "лесе" and les["ru_gender"] == "m" and les["ru_animate"] is False
    assert noun_ru("парк")["ru_forms"]["sg"]["мест"] == "парке"
    drug = noun_ru("друг")
    assert drug["ru_forms"]["sg"]["вин"] == "друга" and drug["ru_forms"]["pl"]["род"] == "друзей"
    assert drug["ru_animate"] is True
    assert noun_ru("кровать")["ru_gender"] == "f"
    assert noun_ru("коллега")["ru_gender"] == "m"


def test_noun_ru_all_cells_and_problems():
    les = noun_ru("лес")
    assert set(les["ru_forms"]) == {"sg", "pl"}
    assert all(set(les["ru_forms"][n]) == set(RU_CASES) for n in ("sg", "pl"))
    assert les["problems"] == ["второй предложный: sg «лесу» (пр «лесе») — проверить"]
    assert noun_ru("парк")["problems"] == []
    unknown = noun_ru("быстро")                    # no NOUN parse
    assert any("не разобрано" in p for p in unknown["problems"])
    assert set(unknown["ru_forms"]["pl"].values()) == {"быстро"}
    assert any("нет в словаре" in p for p in noun_ru("бзякий")["problems"])  # predicted parse only
    milk = noun_ru("молоко")                       # Sgtm: no plural
    assert milk["ru_forms"]["pl"] == milk["ru_forms"]["sg"]
    assert any("мн. ч." in p for p in milk["problems"])
    assert any("неоднозначно, выбран" in p for p in noun_ru("голова")["problems"])


def test_adj_ru_forms():
    f = adj_ru("красивый")["ru_forms"]
    assert f["f"]["вин_неод"] == "красивую" and f["m"]["вин_од"] == "красивого"
    assert f["m"]["вин_неод"] == "красивый" and f["pl"]["тв"] == "красивыми"
    assert adj_ru("уставший")["ru_forms"]["f"]["им"] == "уставшая"


def test_adj_ru_cells():
    r = adj_ru("большой")
    assert set(r["ru_forms"]) == {"m", "f", "n", "pl"}
    assert set(r["ru_forms"]["n"]) == {"им", "род", "дат", "вин_од", "вин_неод", "тв", "пр"}
    assert r["ru_forms"]["n"]["пр"] == "большом" and r["ru_forms"]["pl"]["вин_од"] == "больших"
    assert r["problems"] == []
    assert any("не разобрано" in p for p in adj_ru("быстро")["problems"])


def test_render_ru_examples():   # записи из собранных JSON
    assert render_ru(T("po_g"), {"a": fill("miškas", "sg")}) == "Мы гуляли по (лесу)."
    assert render_ru(T("zaidzia"), {"a": fill("parkas", "sg")}) == "Дети играют в (парке)."
    assert render_ru(T("i"), {"a": fill("koncertas", "sg")}) == "Иду на (концерт)."
    assert render_ru(T("miega"), {"a": fill("katė", "pl")}) == "(Кошки) спят."
    assert render_ru(T("pro"), {"a": fill("durys", "pl")}) == "Смотрю через (дверь)."
    assert render_ru(T("skauda"), {"a": fill("dantis", "pl")}) == "У меня болят (зубы)."
    assert render_ru(T("padejau_ant"), {"a": fill("knyga", "sg", adj="gražus"), "b": fill("lova", "sg")}) \
        == "Я положил (красивую книгу) на (кровать)."
    assert render_ru(T("padekojau"), {"a": fill("draugas", "pl", adj="geras")}) == "Я поблагодарил (хороших друзей)."


def test_render_ru_place_case_and_preposition():
    assert render_ru(T("zaidzia"), {"a": fill("miškas", "sg", adj="didelis")}) == "Дети играют в (большом лесу)."
    assert render_ru(T("esu"), {"a": fill("virtuvė", "sg", adj="didelis")}) == "Я на (большой кухне)."
    assert render_ru(T("is"), {"a": fill("virtuvė", "sg")}) == "Я вернулся с (кухни)."
    assert render_ru(T("miega"), {"a": fill("dėdė", "sg", adj="geras")}) == "(Хороший дядя) спит."


def test_validate_ru_syntax():
    bad = {**T("miega"), "ru": "{a:вн} {спит|спят:b}."}
    problems = " ".join(validate_templates([bad], NOUNS))
    assert "ru" in problems and "вн" in problems and ":b" in problems


def test_validate_ru_slot_count_and_variants():
    def problems(ru):
        return " ".join(validate_templates([{**T("miega"), "ru": ru}], NOUNS))
    assert problems("{a:им} {спит|спят:a}.") == ""
    assert "{a:им}" in problems("{a:им} и {a:род} {спит|спят:a}.")
    assert "{спит:a}" in problems("{a:им} {спит:a}.")
    assert "{в|на|из@a}" in problems("{a:им} {в|на|из@a}.")
    assert "{в|на@c}" in problems("{a:им} {в|на@c}.")
    assert "ru" in problems("Кто-то спит.")
