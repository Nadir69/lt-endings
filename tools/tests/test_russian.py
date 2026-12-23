import json
import subprocess
import sys
from pathlib import Path

from russian import (RU_CASES, adj_ru, euphony, loc2_notes, noun_ru, parse_ru_token, render_ru, ru_lemma, ru_noun_cell,
                     ru_paucal)
from demonstratives import load_demonstratives
from pronouns import load_pronouns
from templates import load_templates, validate_templates

ROOT = Path(__file__).parents[2]


def _items(name):
    return json.loads((ROOT / "public/data" / name).read_text(encoding="utf-8"))["items"]


NOUNS = _items("nouns.json")
ADJS = _items("adjectives.json")
TEMPLATES = load_templates(ROOT / "data-src/templates.yaml")
PRON = {p["lemma"]: p for p in load_pronouns(ROOT / "data-src/pronouns.yaml")}
DEM = {d["lemma_m"]: {**d, "ru_forms": adj_ru(d["ru"])["ru_forms"]}
       for d in load_demonstratives(ROOT / "data-src/demonstratives.yaml")}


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


def test_ru_keeps_capital():
    sg = noun_ru("Германия")["ru_forms"]["sg"]
    assert (sg["им"], sg["род"], sg["вин"], sg["мест"]) == ("Германия", "Германии", "Германию", "Германии")
    night = noun_ru("ночь")["ru_forms"]
    assert night["sg"]["тв"] == "ночью" and night["pl"]["род"] == "ночей"
    assert noun_ru("Иванов день")["ru_forms"]["sg"]["род"] == "Иванова дня"      # word by word


def test_noun_ru_all_cells_and_problems():
    les = noun_ru("лес")
    assert set(les["ru_forms"]) == {"sg", "pl"}
    assert all(set(les["ru_forms"][n]) == set(RU_CASES) for n in ("sg", "pl"))
    assert les["problems"] == []
    assert loc2_notes(les["ru_forms"]) == ["второй предложный: sg «лесу» (пр «лесе») — проверить"]
    assert loc2_notes(les["ru_forms"], skip={("sg", "мест")}) == []     # covered by overrides.ru_forms
    assert noun_ru("парк")["problems"] == []
    unknown = noun_ru("быстро")                    # no NOUN parse
    assert any("не разобрано" in p for p in unknown["problems"])
    assert set(unknown["ru_forms"]["pl"].values()) == {"быстро"}
    assert any("нет в словаре" in p for p in noun_ru("бзякий")["problems"])  # predicted parse only
    milk = noun_ru("молоко")                       # Sgtm: no plural
    assert milk["ru_forms"]["pl"] == milk["ru_forms"]["sg"]
    assert any("мн. ч." in p for p in milk["problems"])
    assert any("неоднозначно, выбран" in p for p in noun_ru("голова")["problems"])


def test_multiword_gloss_is_always_reported():
    bread = noun_ru("черный хлеб")
    assert bread["ru_forms"]["sg"]["тв"] == "чёрным хлебом"          # ё-insensitive match: «черный» agrees
    assert bread["ru_forms"]["sg"]["вин"] == "чёрный хлеб" and bread["ru_animate"] is False   # head: «хлеб»
    assert any("черный хлеб" in p and "многословный" in p and "чёрных хлебов" in p for p in bread["problems"])
    desk = noun_ru("рабочий стол")
    assert desk["problems"] and all("рабочий стол" in p for p in desk["problems"])
    assert any("главн" in p and "рабочий" in p and "стол" in p for p in desk["problems"])
    assert desk["ru_forms"]["sg"]["вин"] == "рабочий стол" and desk["ru_forms"]["pl"]["род"] == "рабочих столов"
    water = noun_ru("бутылка воды")                    # «воды» kept as is, but it has a nominative parse
    assert water["ru_forms"]["sg"]["тв"] == "бутылкой воды"
    assert any("«воды»" in p and "бутылка воды" in p for p in water["problems"])


def test_importing_templates_does_not_load_pymorphy3():
    code = "import sys, templates; print('pymorphy3' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT / "tools"), capture_output=True, text=True)
    assert out.stdout.strip() == "False", out.stderr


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
    assert render_ru(T("po_k"), {"a": fill("pusryčiai", "pl")}) == "После (завтрака) иду домой."
    assert render_ru(T("skauda"), {"a": fill("dantis", "pl")}) == "У меня болят (зубы)."
    assert render_ru(T("padejau_ant"), {"a": fill("knyga", "sg", adj="gražus"), "b": fill("lova", "sg")}) \
        == "Я положил (красивую книгу) на (кровать)."
    assert render_ru(T("padekojau"), {"a": fill("draugas", "pl", adj="geras")}) == "Я поблагодарил (хороших друзей)."


def test_render_ru_place_case_and_preposition():
    assert render_ru(T("zaidzia"), {"a": fill("miškas", "sg", adj="didelis")}) == "Дети играют в (большом лесу)."
    assert render_ru(T("esu"), {"a": fill("virtuvė", "sg", adj="didelis")}) == "Я на (большой кухне)."
    assert render_ru(T("is"), {"a": fill("virtuvė", "sg")}) == "Я вернулся с (кухни)."
    assert render_ru(T("miega"), {"a": fill("dėdė", "sg", adj="geras")}) == "(Хороший дядя) спит."


def num(lemma, value):
    return {"noun": next(n for n in NOUNS if n["lemma"] == lemma), "num": value}


def test_ru_noun_cell():   # the same examples as tests/numerals.test.js (ruNounCell)
    assert ru_noun_cell(1, "им") == ("sg", "им")
    assert ru_noun_cell(22, "им") == ("sg", "род")
    assert ru_noun_cell(12, "вин") == ("pl", "род")
    assert ru_noun_cell(5, "вин") == ("pl", "род")
    assert ru_noun_cell(1000, "тв") == ("pl", "род")
    assert ru_noun_cell(22, "тв") == ("pl", "тв")
    assert ru_noun_cell(21, "дат") == ("sg", "дат")
    assert ru_noun_cell(1, "вин", True) == ("sg", "вин")
    assert ru_noun_cell(11, "вин", True) == ("pl", "род")
    assert ru_noun_cell(2, "вин", True) == ("pl", "род")
    assert ru_noun_cell(22, "вин", True) == ("sg", "род")
    assert ru_noun_cell(5, "вин", True) == ("pl", "род")


# After 2-4 in the nominative / inanimate accusative (and 22-24... in the animate accusative) the noun stands in the
# genitive singular, an adjective in the genitive plural: (genitive sg phrase, genitive pl phrase) → the phrase.
# The same table as tests/tasks.test.js.
RU_PAUCAL = [
    ("чайной ложки", "чайных ложек", "чайных ложки"),
    ("крашеного пасхального яйца", "крашеных пасхальных яиц", "крашеных пасхальных яйца"),
    ("шариковой ручки", "шариковых ручек", "шариковых ручки"),
    ("пирожного", "пирожных", "пирожных"),
    ("столовой", "столовых", "столовых"),
    ("книжного магазина", "книжных магазинов", "книжных магазина"),
    ("маленького котёнка", "маленьких котят", "маленьких котёнка"),
    ("синей ручки", "синих ручек", "синих ручки"),
    ("стола", "столов", "стола"),
    ("кофе", "кофе", "кофе"),
    ("бутылки воды", "бутылок воды", "бутылки воды"),
    ("чашки горячего чая", "чашек горячего чая", "чашки горячего чая"),
    ("Иванова дня", "ивановых дней", "Иванова дня"),
    ("дня рождения", "дней рождения", "дня рождения"),
    ("часов", "часов", "часов"),
    ("сладкого перца", "сладких", "сладкого перца"),          # words do not align: the singular as is
]


def test_ru_paucal_table():
    assert [ru_paucal(sg, pl) for sg, pl, _ in RU_PAUCAL] == [want for *_, want in RU_PAUCAL]


def test_every_noun_phrase_aligns_for_the_numeral_rule():
    """ru_paucal / ruPaucal match the genitive sg and pl phrases word by word; a noun whose phrases differ in word
    count would silently keep a genitive sg adjective after 2-4 («4 сладкого перца»)."""
    bad = ["%s %s: «%s» / «%s»" % (n["lemma"], case, n["ru_forms"]["sg"][case], n["ru_forms"]["pl"][case])
           for n in NOUNS for case in RU_CASES
           if len(n["ru_forms"]["sg"][case].split(" ")) != len(n["ru_forms"]["pl"][case].split(" "))]
    assert bad == []


def test_render_ru_numeral():
    assert render_ru(T("sk_mieste"), {"a": num("valgykla", 1)}) == "В городе есть (1 столовая)."
    assert render_ru(T("sk_mieste"), {"a": num("valgykla", 2)}) == "В городе есть (2 столовых)."
    assert render_ru(T("sk_mieste"), {"a": num("knygynas", 3)}) == "В городе есть (3 книжных магазина)."
    assert render_ru(T("sk_mieste"), {"a": num("knygynas", 5)}) == "В городе есть (5 книжных магазинов)."
    assert render_ru(T("sk_mieste_nera"), {"a": num("knygynas", 2)}) == "В городе нет (2 книжных магазинов)."
    assert render_ru(T("sk_nupirkau"), {"a": num("paprika", 2)}) == "Я купил (2 болгарских перца)."
    assert render_ru(T("sk_nupirkau"), {"a": num("paprika", 1)}) == "Я купил (1 болгарский перец)."
    assert render_ru(T("sk_laukiu"), {"a": num("pusbrolis", 2)}) == "Я жду (2 двоюродных братьев)."
    assert render_ru(T("sk_atejau"), {"a": num("pusbrolis", 3)}) == "Я пришёл с (3 двоюродными братьями)."
    assert render_ru(T("sk_buvau"), {"a": num("valgykla", 2)}).endswith(" (2 столовых).")
    kitten = {"ru_forms": {"sg": {"вин": "маленького котёнка", "род": "маленького котёнка"},
                           "pl": {"род": "маленьких котят"}}, "ru_animate": True}
    see = {"ru": "Вижу {a:вин}."}
    assert render_ru(see, {"a": {"noun": kitten, "num": 21}}) == "Вижу (21 маленького котёнка)."
    assert render_ru(see, {"a": {"noun": kitten, "num": 22}}) == "Вижу (22 маленьких котёнка)."
    assert render_ru(see, {"a": {"noun": kitten, "num": 2}}) == "Вижу (2 маленьких котят)."
    assert render_ru({"ru": "{a:им} {спит|спят:a}."}, {"a": {"noun": kitten, "num": 2}}).endswith(" спят.")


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
    assert "{|:a}" in problems("{a:им} {|:a}.")
    assert "{спит|:a}" in problems("{a:им} {спит|:a}.")
    assert "ru" in problems("Кто-то спит.")


def test_render_ru_pronoun():
    assert render_ru(T("pr_be"), {"a": {"pronoun": PRON["jis"]}}) == "Без (него) не могу."
    assert render_ru(T("pr_laukiu"), {"a": {"pronoun": PRON["tu"]}}) == "Жду (тебя)."
    assert render_ru(T("pr_be"), {"a": {"pronoun": PRON["tu"]}}) == "Без (тебя) не могу."
    assert render_ru(T("pr_ypatingo"), {"a": {"pronoun": PRON["jos"]}}) == "В (них) есть что-то особенное."


def test_render_ru_demonstrative():
    def dem(lemma, noun, number="sg"):
        f = fill(noun, number)
        f["adj"] = DEM[lemma]
        return {"a": f}
    assert render_ru(T("dm_laukiu"), dem("tas", "draugas")) == "Я жду (того друга)."
    assert render_ru(T("dm_buvai"), dem("šis", "miškas")) == "Ты был в (этом лесу)?"


def test_render_ru_literal_token():
    assert render_ru(T("q_kalbejai"), {"a": {"pronoun": PRON["kas"]}}) == "С (кем) ты говорил?"
    assert render_ru(T("q_lauki"), {"a": {"pronoun": PRON["kas"]}}) == "(Кого) ты ждёшь?"
    f = fill("draugas", "sg")
    f["adj"] = DEM["kuris"]
    assert render_ru(T("q_kuriam"), {"a": f}) == "(Которому другу) ты позвонил?"
    assert parse_ru_token('a="кем"') == ("literal", "a", "кем")


# Preposition euphony (project 6.3, moved into 2a): с/к/в → со/ко/во, о → об/обо before the filled word only.
EUPHONY = [
    ("Иду с (студентом).", "Иду со (студентом)."),
    ("Гуляю с (старым другом).", "Гуляю со (старым другом)."),
    ("Иду к (второму).", "Иду ко (второму)."),
    ("Готовлюсь к (дню рождения).", "Готовлюсь ко (дню рождения)."),
    ("Пришёл в (вторник).", "Пришёл во (вторник)."),
    ("Я в (Франции).", "Я во (Франции)."),
    ("Он с (мной).", "Он со (мной)."),
    ("Иди к (мне).", "Иди ко (мне)."),
    ("Это в (мне).", "Это во (мне)."),
    ("Я с (всем).", "Я со (всем)."),
    ("Иду к (всем).", "Иду ко (всем)."),
    ("Дело в (всём).", "Дело во (всём)."),
    ("Думаю о (огурце).", "Думаю об (огурце)."),
    ("Говорю о (мне).", "Говорю обо (мне)."),
    ("Говорю о (всём).", "Говорю обо (всём)."),
    ("Думаю о (всех).", "Думаю обо (всех)."),
    ("Думаю о (истории).", "Думаю об (истории)."),
    ("Иду в (двор).", "Иду во (двор)."),
    ("Дети играют в (дворе).", "Дети играют во (дворе)."),
    ("Я вернулся с (станции).", "Я вернулся со (станции)."),
    ("Я вернулся с (стадиона).", "Я вернулся со (стадиона)."),
    ("Иду с (зверем).", "Иду со (зверем)."),
    ("С (старым другом) гуляю.", "Со (старым другом) гуляю."),
    ("В (Франции) тепло.", "Во (Франции) тепло."),
    ("О (аптеке) знаю.", "Об (аптеке) знаю."),
    ("Иду с (другом).", "Иду с (другом)."),
    ("Иду к (другу).", "Иду к (другу)."),
    ("Иду в (парк).", "Иду в (парк)."),
    ("Думаю о (доме).", "Думаю о (доме)."),
    ("Думаю о (5 огурцах).", "Думаю о (5 огурцах)."),
    ("Иду с (2 студентами).", "Иду с (2 студентами)."),
    ("Иду к (кровати).", "Иду к (кровати)."),
    ("Поздравил с (днём рождения).", "Поздравил с (днём рождения)."),
    ("Я в (Вильнюсе).", "Я в (Вильнюсе)."),
    ("Иду с (сыном).", "Иду с (сыном)."),
    ("Я в (вагоне).", "Я в (вагоне)."),
    ("Живу в (стране).", "Живу в (стране)."),
    ("Иду с (стариком) и с (мамой).", "Иду со (стариком) и с (мамой)."),
    ("Иду с (братом) с (сестрой) и с (студентом).", "Иду с (братом) с (сестрой) и со (студентом)."),
    ("Вас (студентом) звали.", "Вас (студентом) звали."),
    ("Иду к (дням) рождения.", "Иду к (дням) рождения."),
    ("Это в (дне).", "Это в (дне)."),
    ("Это в (днях).", "Это в (днях)."),
    ("Иду к (дворцу).", "Иду к (дворцу)."),
    ("Иду с (дворцом).", "Иду с (дворцом)."),
    ("Иду в (сон).", "Иду в (сон)."),
    ("Иду к (двору).", "Иду ко (двору)."),
    ("Иду к (снам).", "Иду ко (снам)."),
    ("Иду к (всему).", "Иду ко (всему)."),
    ("Иду к (всей) группе.", "Иду ко (всей) группе."),
    ("Иду к (второй).", "Иду ко (второй)."),
    ("Это в (снах).", "Это во (снах)."),
    ("Это в (сны).", "Это во (сны)."),
    ("Я в (дворах).", "Я во (дворах)."),
    ("Я в (всей) группе.", "Я во (всей) группе."),
    ("Я в (всех).", "Я во (всех)."),
    ("Я в (втором).", "Я во (втором)."),
    ("Иду к (вторым ученикам).", "Иду ко (вторым ученикам)."),
    ("Иду с (вторыми детьми).", "Иду со (вторыми детьми)."),
    ("Иду с (вторым гостем).", "Иду со (вторым гостем)."),
    ("Иду с (второй подругой).", "Иду со (второй подругой)."),
    ("Иду с (второго урока).", "Иду со (второго урока)."),
    ("Иду с (вторых уроков).", "Иду со (вторых уроков)."),
    ("Я в (вторых классах).", "Я во (вторых классах)."),
    ("Смотрю в (вторые окна).", "Смотрю во (вторые окна)."),
    ("Иду с (сном).", "Иду со (сном)."),
    ("Иду с (двором).", "Иду со (двором)."),
    ("Иду с (всеми).", "Иду со (всеми)."),
    ("Иду с (всего).", "Иду со (всего)."),
    ("Иду с (всей) группой.", "Иду со (всей) группой."),
    ("Иду с (всех).", "Иду со (всех)."),
    ("Лежу в (сне).", "Лежу во (сне)."),
    ("Иду к (сну).", "Иду ко (сну)."),
    ("Иду к (дню).", "Иду ко (дню)."),
    ("Я в (дворе).", "Я во (дворе)."),
    ("Я в (дворце).", "Я во (дворце)."),
    ("Иду к (снегу).", "Иду к (снегу)."),
    ("Лежу в (снегу).", "Лежу в (снегу)."),
    ("Это было в (дни) праздника.", "Это было в (дни) праздника."),
    ("Иду к (дворникам).", "Иду к (дворникам)."),
    ("Иду в (с).", "Иду в (с)."),
    ("Иду с (щенком).", "Иду со (щенком)."),
    ("Иду с (щенками).", "Иду со (щенками)."),
    ("Иду с (львом).", "Иду со (львом)."),
    ("Иду с (львами).", "Иду со (львами)."),
    ("С (щедрым другом) гуляю.", "Со (щедрым другом) гуляю."),
    ("Иду с (лисой).", "Иду с (лисой)."),
    ("Иду с (человеком).", "Иду с (человеком)."),
    ("Иду к (щенку).", "Иду к (щенку)."),
    ("Это в (щенке).", "Это в (щенке)."),
]


def test_euphony_table():
    assert [euphony(src) for src, _ in EUPHONY] == [want for _, want in EUPHONY]


def test_render_ru_applies_euphony():
    assert render_ru(T("is"), {"a": fill("stotis", "sg")}) == "Я вернулся со (станции)."
    assert render_ru(T("einu_su"), {"a": fill("parkas", "sg"), "b": fill("studentas", "sg")}) \
        == "Иду в (парк) со (студентом)."
