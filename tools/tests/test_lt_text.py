from lt_text import split_variants, strip_accents


def test_strip_accents_keeps_letters():
    assert strip_accents("nakti̇̀s") == "naktis"
    assert strip_accents("dė̃dė") == "dėdė"          # ė = e + U+0307 не теряет точку
    assert strip_accents("dukter̃s") == "dukters"
    assert strip_accents("gerų̃") == "gerų"
    assert strip_accents("pavar̃gusį") == "pavargusį"
    assert strip_accents("sū́nūs") == "sūnūs"


def test_split_variants():
    assert split_variants("naktų̃\nnakčių̃") == ["naktų", "nakčių"]
    assert split_variants("dùkteria\ndukterimi̇̀") == ["dukteria", "dukterimi"]
    assert split_variants("geri̇̀") == ["geri"]
