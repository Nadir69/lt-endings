# Тренажёр окончаний — этап 1 (вертикальный срез): план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** рабочая PWA на 22 словах (17 сущ. + 5 прил.) по адресу `https://nadir69.github.io/lt-endings/`: явный режим,
оба формата ответа, итог порции; данные из Викисловаря собраны скриптом и проверены ispell-lt.

**Architecture:** репозиторий — папка `~/Downloads/lit/lt-endings/`. Генератор на Python (`tools/`) копирует списки
слов из `~/Downloads/lit/wordlists/` в `data-src/wordlists/`, читает их и выборку выгрузки kaikki, пишет
`public/data/{nouns,adjectives}.json` и `report.md`. Приложение — статические файлы `public/` на обычном JavaScript
(ES-модули, без сборки); чистая логика (проверка ответа, задания, сессия, настройки) отделена от DOM и тестируется
`node --test`. GitHub Actions выкладывает `public/` на Pages.

**Tech Stack:** Python 3.11 (`/opt/homebrew/bin/python3.11`), pytest, PyYAML; Hunspell + словарь ispell-lt 1.3.2;
Node 24 (`node --test`, без npm-зависимостей); GitHub Pages через Actions.

**Spec:** `docs/plans/2026-12-09-declension-trainer-design.md` (утверждён 2026-12-09). Исполнитель читает его
целиком; ссылки «п. N» ниже — на него.

## Global Constraints

- Корень репозитория — `~/Downloads/lit/lt-endings/` (только тренажёр, обычный `.gitignore`). Все пути ниже — от него.
- Списки слов: источник правды — `~/Downloads/lit/wordlists/` (`../wordlists/` от корня, вне репозитория); копия
  `01_nouns.md`, `02_adjectives.md`, `14_sekmes_a1_phrases.md` в `data-src/wordlists/` коммитится и обновляется сборкой
  (Task 4). Код и тесты читают только копию.
- Репозиторий `Nadir69/lt-endings`, публичный. Автор коммитов — личный noreply-адрес Nadir69, **никогда** рабочий
  (почта и аккаунт). `gh` по умолчанию вошёл в аккаунт — после публикации вернуть его.
- Python: `/opt/homebrew/bin/python3.11` в `.venv` (`python3` из pyenv на машине не запускается; 3.15
  слишком новый для колёс PyYAML).
- Строки данных — без ударений (п. 3.2: NFD, удалить U+0300, U+0301, U+0303; U+0307 — только после `i`; NFC).
- Формат JSON — п. 3.1: `forms` и `distractors` — строка или массив строк (первая — основная).
- Падежи этапа 1: `V K N G Į Vt` (Š — этап 2). Флажок «исключения и нерегулярные» по умолчанию выключен;
  `irregular: true` только у žmogus, šuo, mėnuo, sesuo, duktė, moteris, miegamasis, kitoks.
- Проверка ответа строгая: диакритика обязательна; игнорируются регистр и пробелы по краям (FR-3).
- Интерфейс на русском, термины падежей на литовском; один столбец, тач-цели ≥ 48 px, тёмная тема по системе.
- Пути в приложении, манифесте и service worker — только относительные (сайт живёт в `/lt-endings/`).
- Атрибуция: строка «Формы слов: Викисловарь (en.wiktionary.org) через kaikki.org, CC BY-SA 4.0» в README и
  в подвале приложения — репозиторий публичный уже с этапа 1.

## Review Focus

1. **Ввод с Android-клавиатуры:** автозаглавная буква («Nakčiai»), пробел после автодополнения, `ė` как `e`+U+0307
   → ответ засчитывается верным (тест в Task 5).
2. **Кнопка диакритики** не уводит фокус и вставляет букву в позицию курсора, а не в конец (тест `insertAt` в Task 5,
   ручная проверка в Task 11).
3. **Совпадающие формы** (naktis: G мн. = V ед. = `naktis`; geras: G ед. м. = G ед. ж. = `gerą`) не появляются среди
   неверных вариантов, варианты не повторяются (тест в Task 6).
4. **Пустая выборка** (например, только «мн. ч.» + слова только ед. ч., или всё отфильтровано флажком) → понятное
   сообщение, без падения (тест в Task 6, сообщение в Task 8).
5. **Устаревшая версия после выкладки:** service worker не должен навсегда отдавать старые файлы; офлайн при этом
   работает (стратегия «сначала сеть» и ручная проверка в Task 9).

---

## Файлы

```
lt-endings/
  .gitignore  README.md  pytest.ini  requirements-dev.txt  package.json
  .github/workflows/pages.yml         # Task 10
  report.md                           # Task 4: отчёт генератора (коммитится)
  docs/plans/                         # проект и этот план
  data-src/wordlists/                 # Task 1 (копия), Task 4 (автообновление)
  data-src/stage1-words.txt           # Task 2: 22 леммы среза
  data-src/overrides.yaml             # Task 4
  data-src/kaikki-subset.jsonl, kaikki-subset.meta.json   # Task 2
  tools/lt_text.py                    # Task 1: снятие ударений, варианты
  tools/wordlists.py                  # Task 1: разбор md-списков
  tools/kaikki.py                     # Task 2: выборка и извлечение форм
  tools/patterns.py                   # Task 3: тип склонения, окончания, дистракторы, stem_prefix
  tools/spelling.py                   # Task 4: обёртка hunspell
  tools/build_data.py                 # Task 4: копия списков, сборка JSON, отчёт
  tools/tests/test_*.py, tools/tests/fixtures/kaikki-sample.jsonl
  public/index.html style.css manifest.json sw.js icons/icon-192.png icons/icon-512.png
  public/js/rng.js answer.js tasks.js session.js storage.js app.js
  public/data/nouns.json adjectives.json
  tests/*.test.js                     # node --test
  .cache/ (в git не попадает): kaikki-lt.jsonl, hunspell/
```

---

### Task 1: Репозиторий, окружение Python, разбор списков слов

> **Выполнено 2026-12-09.** После выполнения проект перенесён из `lit/` (белый список) в отдельную папку
> `lit/lt-endings/` (решение пользователя); текст задачи ниже оставлен как был, актуальная структура — раздел «Файлы».
> Тесты читают `data-src/wordlists/`; venv перенесён, поэтому pytest запускается как `.venv/bin/python -m pytest`.

**Files:**
- Create: `lit/.gitignore`, `trainer/.gitignore`, `README.md`, `trainer/pytest.ini`, `trainer/requirements-dev.txt`
- Create: `tools/lt_text.py`, `tools/wordlists.py`
- Test: `tools/tests/test_lt_text.py`, `tools/tests/test_wordlists.py`

**Interfaces:**
- Produces: `strip_accents(s: str) -> str`; `split_variants(s: str) -> list[str]` (делит по `\n`, снимает ударения,
  убирает пустые и дубли, порядок сохраняется); `TOPICS: dict[str, str]` (заголовок раздела → id);
  `parse_nouns(path) -> list[NounRow]`, `NounRow(lemma: str, ru: str, topic: str)`;
  `parse_adjectives(path) -> list[AdjRow]`, `AdjRow(lemma_m: str, f_suffix: str, ru: str)`.

- [ ] **Step 1: Получить личную идентичность git (действие пользователя).** Попросить пользователя выполнить
  `! gh auth login --hostname github.com --git-protocol https --web` и войти как **Nadir69**, затем
  `! gh auth switch --user Nadir69`. Проверка: `gh api user --jq '.login + " " + (.id|tostring)'` печатает `Nadir69 <id>`.
  Запомнить `<id>`.

- [ ] **Step 2: Создать репозиторий с белым списком**

```bash
cd ~/Downloads/lit && git init -b main
git config user.name "Nadir69"
git config user.email "<id>+Nadir69@users.noreply.github.com"
```

`lit/.gitignore`:

```
/*
!/.gitignore
!/.github/
!/trainer/
!/docs/
/docs/*
!/docs/plans/
!/wordlists/
/wordlists/*
!/wordlists/01_nouns.md
!/wordlists/02_adjectives.md
!/wordlists/14_sekmes_a1_phrases.md
.DS_Store
```

`trainer/.gitignore`: `.venv/`, `.cache/`, `__pycache__/`, `.pytest_cache/`.
`README.md`: назначение, команды сборки данных и тестов (дописываются по ходу задач), строка атрибуции
из Global Constraints.

- [ ] **Step 3: Проверить белый список**

Run: `git add -A --dry-run`
Expected: ровно `.gitignore`, два файла `docs/plans/*.md`, три файла `wordlists/`, `trainer/.gitignore`,
`README.md`. Ни одного PDF, zip, `exam/`, `школы.txt`.

- [ ] **Step 4: Окружение Python**

```bash
cd ~/Downloads/lit/trainer
/opt/homebrew/bin/python3.11 -m venv .venv
printf 'pytest\nPyYAML\n' > requirements-dev.txt && .venv/bin/pip install -r requirements-dev.txt
printf '[pytest]\npythonpath = tools\ntestpaths = tools/tests\n' > pytest.ini
```

- [ ] **Step 5: Написать падающие тесты**

```python
# test_lt_text.py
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

# test_wordlists.py  (читают настоящие ../wordlists/*.md)
def test_parse_nouns():
    rows = parse_nouns(WORDLISTS / "01_nouns.md")
    assert len(rows) == header_count(WORDLISTS / "01_nouns.md")   # «# Существительные (N)»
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
```

`TOPICS`: «Люди» → `people`, «Семья» → `family`, «Профессии и занятия» → `professions`, «Тело и здоровье» → `body`,
«Еда и напитки» → `food`, «Одежда, обувь, аксессуары» → `clothes`, «Дом и быт» → `home`, «Город и места» → `city`,
«Транспорт и поездки» → `transport`, «Учёба» → `study`, «Работа и документы» → `work`,
«Покупки, деньги, услуги» → `shopping`, «Время» → `time`, «Природа и погода» → `nature`, «Животные» → `animals`,
«Досуг, спорт, искусство» → `leisure`, «Праздники» → `holidays`, «Государство» → `state`, «Разное» → `misc`. Неизвестный заголовок — ошибка.
`header_count(path) -> int` — хелпер теста: число в скобках из первой строки файла. Списки пополняются, поэтому
количество слов в тестах не зашивается.

- [ ] **Step 6:** `.venv/bin/python -m pytest -q` → FAIL (модулей нет).
- [ ] **Step 7: Реализовать `lt_text.py` и `wordlists.py`.** Строки словаря — только внутри блоков ```` ``` ````,
  формат `слово<TAB>перевод`; у прилагательных `м.р., -окончание<TAB>перевод`. U+0307 удаляется, если ближайший
  предшествующий базовый (не комбинируемый) символ — `i`/`I`.
- [ ] **Step 8:** `.venv/bin/python -m pytest -q` → PASS.
- [ ] **Step 9: Commit** — `git add -A && git commit -m "chore: repo whitelist, python env, wordlist parsing"`.
  Проверить `git log -1 --format='%an <%ae>'` → `Nadir69 <…@users.noreply.github.com>`.

---

### Task 2: Выгрузка kaikki и извлечение форм

**Files:**
- Create: `tools/kaikki.py`, `tools/tests/fixtures/kaikki-sample.jsonl`
- Create (данные): `data-src/kaikki-subset.jsonl`, `data-src/kaikki-subset.meta.json`
- Test: `tools/tests/test_kaikki.py`

**Interfaces:**
- Consumes: `strip_accents`, `split_variants` (Task 1).
- Produces:
  - `extract_subset(full_path, lemmas: set[str], out_path, meta_path, url: str) -> int` — пишет статьи с
    `pos in {"noun","adj"}` и `word in lemmas`; meta: `{"source_url", "downloaded" (дата файла), "sha256"}`.
    CLI (единственный способ обновить выборку): `.venv/bin/python tools/kaikki.py --full .cache/kaikki-lt.jsonl
    --only data-src/stage1-words.txt` → `data-src/kaikki-subset.jsonl` + `.meta.json`.
  - `read_subset(path) -> dict[tuple[str, str], list[dict]]` — ключ `(word, pos)`.
  - `pick_entry(entries: list[dict]) -> tuple[dict | None, bool]` — первая статья с поддерживаемым шаблоном
    склонения; флаг `ambiguous`, если таких статей больше одной.
  - `noun_forms(entry) -> NounForms(forms: dict, number: str, gender: str, template: str)`;
    `forms = {"sg": {case: [variants]}, "pl": {...}}` — числа нет в словаре, если его нет у слова.
  - `adj_forms(entry) -> AdjForms(forms: dict, template: str)`; `forms = {"m": {"sg": …, "pl": …}, "f": …}`.
  - `CASES7 = ["V", "K", "N", "G", "Į", "Vt", "Š"]`.

Формы берутся **из аргументов `inflection_templates[0].args` по позиции**, а не из `forms[].tags`: у прилагательных
формы сравнительной степени в `forms` помечены без тега `comparative` (gerèsnis = «masculine nominative singular»).
Значение аргумента может содержать варианты через `\n` → `split_variants`.

| Шаблон | Позиции |
|---|---|
| `lt-decl-noun` | 1 V ед., 2 V мн., 3 K ед., 4 K мн., 5 N ед., 6 N мн., 7 G ед., 8 G мн., 9 Į ед., 10 Į мн., 11 Vt ед., 12 Vt мн., 13 Š ед., 14 Š мн. |
| `lt-decl-noun-unc` | 1–7 = V K N G Į Vt Š одного числа: мн., если `args["pl"] == "1"`, иначе ед. |
| `lt-decl-adj`, `lt-decl-adj-2` | по падежу блок из 4: [м. ед., м. мн., ж. ед., ж. мн.]; V 1–4, K 5–8, N 9–12, G 13–16, Į 17–20, Vt 21–24, Š 25–28 |
| `lt-decl-dalyvis` | по падежу блок из 8, берутся первые 4 (неместоименные) [м. ед., м. мн., ж. ед., ж. мн.]: V 1–4, K 9–12, N 17–20, G 25–28, Į 33–36, Vt 41–44, Š 49–52 |

Род и число сущ.: `head_templates` с `name == "lt-noun"`, `args["1"]` ∈ `m`, `f`, `m-p`, `f-p` (суффикс `-p` →
`pl_only`). `lt-decl-noun-unc` без `pl` → `sg_only`. Иначе `both`. Другие шаблоны (`lt-decl-žmogus` и т. п.) в
этапе 1 не поддерживаются: `pick_entry` их пропускает.

- [ ] **Step 1: Скачать выгрузку и словарь hunspell (в `.cache/`, не в git)**

```bash
cd ~/Downloads/lit/lt-endings && mkdir -p .cache/hunspell
curl -sSL -o .cache/kaikki-lt.jsonl https://kaikki.org/dictionary/Lithuanian/kaikki.org-dictionary-Lithuanian.jsonl
wc -l .cache/kaikki-lt.jsonl        # ≈ 30 тыс. строк, ≈ 84 МБ
```

- [ ] **Step 2: Собрать фикстуру** — строки статей `naktis`, `durys`, `dėdė`, `duktė`, `geras`, `didelis`,
  `pavargęs` и **обе** статьи `sūnus` (одна без шаблона) из `.cache/kaikki-lt.jsonl` в
  `tools/tests/fixtures/kaikki-sample.jsonl` (однострочный `grep`/python; поле `senses` можно оставить).

- [ ] **Step 3: Написать падающие тесты**

```python
def test_noun_naktis():
    nf = noun_forms(entry("naktis", "noun"))
    assert nf.gender == "f" and nf.number == "both"
    assert nf.forms["sg"]["K"] == ["nakties"]
    assert nf.forms["sg"]["N"] == ["nakčiai"]
    assert nf.forms["pl"]["K"] == ["naktų", "nakčių"]
    assert nf.forms["pl"]["G"] == ["naktis"]

def test_noun_durys_plural_only():
    nf = noun_forms(entry("durys", "noun"))
    assert nf.number == "pl_only" and "sg" not in nf.forms
    assert nf.forms["pl"]["K"] == ["durų"]

def test_noun_dede_masculine():
    assert noun_forms(entry("dėdė", "noun")).gender == "m"

def test_noun_dukte_variants():
    assert noun_forms(entry("duktė", "noun")).forms["sg"]["Į"] == ["dukteria", "dukterimi"]

def test_adj_geras_positive_only():
    f = adj_forms(entry("geras", "adj")).forms
    assert f["m"]["sg"]["V"] == ["geras"]          # не gerèsnis
    assert f["m"]["pl"]["V"] == ["geri"]
    assert f["f"]["sg"]["G"] == ["gerą"]
    assert f["m"]["sg"]["Vt"] == ["gerame"]

def test_adj_didelis_and_participle():
    d = adj_forms(entry("didelis", "adj")).forms
    assert d["m"]["pl"]["V"] == ["dideli"] and d["m"]["pl"]["N"] == ["dideliems"]
    p = adj_forms(entry("pavargęs", "adj")).forms
    assert p["m"]["sg"]["K"] == ["pavargusio"]
    assert p["f"]["sg"]["N"] == ["pavargusiai"]
    assert p["m"]["pl"]["N"] == ["pavargusiems"]

def test_pick_entry_skips_entries_without_table():
    e, ambiguous = pick_entry(read_subset(FIXTURE)[("sūnus", "noun")])
    assert e is not None and not ambiguous
    assert noun_forms(e).forms["sg"]["K"] == ["sūnaus"]
```

(`entry(word, pos)` — хелпер теста: `pick_entry(read_subset(FIXTURE)[(word, pos)])[0]`.)

- [ ] **Step 4:** `.venv/bin/python -m pytest tools/tests/test_kaikki.py -q` → FAIL.
- [ ] **Step 5: Реализовать `kaikki.py`.**
- [ ] **Step 6:** `.venv/bin/python -m pytest -q` → PASS.
- [ ] **Step 7: Выборка для среза.** Создать `data-src/stage1-words.txt` (по одной лемме в строке):
  `draugas kelias brolis medis vaisius sūnus akmuo mama kolega mergaitė dėdė katė naktis dantis duktė durys virtuvė`
  `geras gražus medinis didelis pavargęs`. Запустить CLI `tools/kaikki.py` (см. Interfaces; `url` по умолчанию —
  `https://kaikki.org/dictionary/Lithuanian/kaikki.org-dictionary-Lithuanian.jsonl`).
  Expected: `data-src/kaikki-subset.jsonl` содержит ≥ 22 строк, у каждой из 22 лемм `pick_entry` находит статью.
- [ ] **Step 8: Commit** — `git add -A && git commit -m "feat(data): kaikki subset and form extraction"`.

---

### Task 3: Типы склонения, дистракторы, `stem_prefix`

**Files:**
- Create: `tools/patterns.py`
- Test: `tools/tests/test_patterns.py`

**Interfaces:**
- Consumes: `NounForms.forms`, `AdjForms.forms`, `CASES7` (Task 2).
- Produces:
  - `noun_pattern(forms: dict) -> str` (`n_as n_is n_ius n_us n_uo n_a n_e n_is3 n_er`)
  - `adj_pattern(lemma_m: str, template: str) -> str` (`a_as a_is a_us a_part`)
  - `NOUN_ENDINGS`, `ADJ_ENDINGS` — таблицы приложений A и B (первая альтернатива ячейки), `NEIGHBOURS` — п. 3.1
  - `noun_distractors(lemma: str, pattern: str, forms: dict) -> dict` — форма как у `forms`, ≤ 2 на ячейку
  - `adj_distractors(lemma_m: str, pattern: str, forms: dict) -> dict` — по родам
  - `stem_prefix(forms: dict) -> str` — общий префикс всех строк всех ячеек и вариантов (у прил. — обоих родов)

Определение типа сущ. (по основным формам V и K ед.; для `pl_only` — по V и N мн.):

| V ед. | K ед. | Тип |
|---|---|---|
| -as | -o / -io | `n_as` |
| -is, -ys | -io | `n_is` |
| -ius | -iaus | `n_ius` |
| -us | -aus | `n_us` |
| -uo | -ens | `n_uo` |
| -uo, -ė, -is | -ers | `n_er` |
| -a | -os | `n_a` |
| -ė | -ės | `n_e` |
| -is | -ies | `n_is3` |
| `pl_only`: V мн. -ys и N мн. -ims → `n_is3`; -ės → `n_e`; -os → `n_a`; -ai/-iai → `n_as` | | |

Непокрытое сочетание — `ValueError` с леммой (в этапе 2 его поймает отчёт).
Тип прил.: шаблон `lt-decl-dalyvis` → `a_part`; иначе по окончанию `lemma_m`: `-us` → `a_us`, `-is` → `a_is`, иначе `a_as`.

Генерация дистрактора (алгоритм): основа = лемма без окончания V своего типа (для `pl_only` — V мн.; у `-ias`/`-ia`
буква `i` остаётся в основе: `kelias` → `keli`); к основе добавляется окончание соседнего типа той же ячейки;
если основа кончается на `i`, а окончание начинается с `i`, одна `i` отбрасывается. Результат отбрасывается, если
совпадает с **любой** правильной формой слова (все ячейки, все варианты) или с уже выбранным дистрактором.

- [ ] **Step 1: Написать падающие тесты** (формы — из фикстуры Task 2 через `noun_forms`/`adj_forms`; для слов
  вне фикстуры — из `data-src/kaikki-subset.jsonl`)

```python
@pytest.mark.parametrize("word,expected", [
    ("draugas","n_as"),("kelias","n_as"),("brolis","n_is"),("medis","n_is"),("vaisius","n_ius"),
    ("sūnus","n_us"),("akmuo","n_uo"),("duktė","n_er"),("mama","n_a"),("kolega","n_a"),
    ("mergaitė","n_e"),("dėdė","n_e"),("katė","n_e"),("virtuvė","n_e"),
    ("naktis","n_is3"),("dantis","n_is3"),("durys","n_is3")])
def test_noun_pattern(word, expected): ...

def test_adj_pattern():
    assert adj_pattern("geras","lt-decl-adj") == "a_as"
    assert adj_pattern("gražus","lt-decl-adj") == "a_us"
    assert adj_pattern("medinis","lt-decl-adj-2") == "a_is"
    assert adj_pattern("didelis","lt-decl-adj-2") == "a_is"
    assert adj_pattern("pavargęs","lt-decl-dalyvis") == "a_part"

def test_distractors_examples():
    assert "naktio" in noun_distractors("naktis","n_is3",NAKTIS)["sg"]["K"]
    assert "mamės" in noun_distractors("mama","n_a",MAMA)["sg"]["K"]
    assert "gražo" in adj_distractors("gražus","a_us",GRAZUS)["m"]["sg"]["K"]

def test_distractors_never_correct():   # все 22 слова среза
    for word in SLICE:
        correct = all_strings(forms_of(word))
        for cell in iter_cells(distractors_of(word)):
            assert len(cell) <= 2 and not (set(cell) & correct)

def test_stem_prefix():
    assert stem_prefix(NAKTIS) == "nak"
    assert stem_prefix(AKMUO) == "akm"
    assert stem_prefix(DUKTE) == "duk"
    assert stem_prefix(GERAS) == "ger"
```

- [ ] **Step 2:** `.venv/bin/python -m pytest tools/tests/test_patterns.py -q` → FAIL.
- [ ] **Step 3: Реализовать `patterns.py`** (таблицы переписать из приложений A и B; ячейки `-en-iui` → `eniui`;
  у прил. Š = V).
- [ ] **Step 4:** `.venv/bin/python -m pytest -q` → PASS.
- [ ] **Step 5: Commit** — `git commit -am "feat(data): declension patterns, distractors, stem prefix"` (с `git add` новых файлов).

---

### Task 4: Сборка данных, проверка ispell-lt, отчёт

**Files:**
- Create: `tools/spelling.py`, `tools/build_data.py`, `data-src/overrides.yaml`
- Create (вывод): `public/data/nouns.json`, `public/data/adjectives.json`, `report.md`
- Test: `tools/tests/test_spelling.py`, `tools/tests/test_build.py`

**Interfaces:**
- Consumes: всё из Tasks 1–3.
- Produces:
  - `check_spelling(words: list[str], dict_base: str) -> set[str]` — непрошедшие слова
    (`hunspell -d <dict_base> -l -i UTF-8`, слова на stdin); нет `hunspell` → `RuntimeError` с подсказкой
    `brew install hunspell`.
  - `build_noun(row: NounRow, entry: dict, ov: dict) -> dict`, `build_adj(row: AdjRow, entry: dict, ov: dict) -> dict` —
    записи в формате п. 3.1.
  - `WORDLIST_FILES = ("01_nouns.md", "02_adjectives.md", "14_sekmes_a1_phrases.md")`;
    `sync_wordlists(src_dir: Path, dst_dir: Path) -> list[tuple[str, str]]` — копирует только эти три файла
    (перезаписывая), возвращает `(имя, дата изменения источника ISO)`; если `src_dir` не существует — ничего не
    копирует и возвращает `[]` (сборка идёт по уже закоммиченной копии, отчёт пишет «копия не обновлялась»).
  - CLI: `.venv/bin/python tools/build_data.py --only data-src/stage1-words.txt [--hunspell-dict .cache/hunspell/lt_LT]
    [--wordlists-src ../wordlists]` (по умолчанию `../wordlists`)
    (читает только `data-src/kaikki-subset.jsonl`; без `--hunspell-dict` проверка пропускается и это пишется в отчёт).
  - JSON-файлы: `{"version": 1, "built": "<ISO-дата>", "items": [...]}`. Запись сущ.: `id` (`n_<lemma>`), `lemma`, `ru`,
    `gender`, `pattern`, `number`, `irregular`, `topic`, `sem`, `stem_prefix`, `forms`, `distractors`. Запись прил.:
    `id` (`a_<lemma_m>`), `lemma_m`, `lemma_f` (основная форма ж. ед. V), `ru`, `pattern`, `irregular`, `tags`,
    `stem_prefix`, `forms`, `distractors`. Ячейка с одним вариантом — строка, с несколькими — массив.

`overrides.yaml` (этап 1):

```yaml
irregular: [žmogus, šuo, mėnuo, sesuo, duktė, moteris, miegamasis, kitoks]
sem:                     # заменяет автоматические метки слова
  virtuvė: [place]
  kelias: [place]
adjective_tags:
  geras: [any]
  didelis: [any]
  gražus: [any]
  medinis: [home, nature]
  pavargęs: [people, family, professions]
```

Метки `sem` по умолчанию (п. 3.1): `people`, `family`, `professions` → `person`; `animals` → `animal`;
`city` → `place`; `transport` → `transport`; остальные темы → `[]`.

- [ ] **Step 1: Словарь hunspell**

```bash
brew install hunspell
cd ~/Downloads/lit/lt-endings/.cache/hunspell
curl -sSLO https://github.com/ispell-lt/ispell-lt/releases/download/rel-1.3.2/myspell-lt-1.3.2.zip && unzip -o myspell-lt-1.3.2.zip
ls   # найти пару .aff/.dic; при другом имени, чем lt_LT, передавать его в --hunspell-dict
printf 'naktis\nnakčiai\nnaktio\n' | hunspell -d ./lt_LT -l -i UTF-8
```

Expected: печатается только `naktio`.

- [ ] **Step 2: Написать падающие тесты**

```python
def test_check_spelling_uses_runner(monkeypatch): ...   # подмена subprocess: возвращает "naktio\n" → {"naktio"}

@pytest.mark.skipif(shutil.which("hunspell") is None, reason="hunspell not installed")
def test_check_spelling_real():
    assert check_spelling(["naktis","nakčiai","naktio"], DICT) == {"naktio"}

def test_build_noun_naktis():
    n = build_noun(NounRow("naktis","ночь","time"), ENTRY_NAKTIS, OV)
    assert n["id"] == "n_naktis" and n["pattern"] == "n_is3" and n["gender"] == "f"
    assert n["forms"]["sg"]["N"] == "nakčiai"
    assert n["forms"]["pl"]["K"] == ["naktų", "nakčių"]
    assert n["stem_prefix"] == "nak" and n["sem"] == [] and n["irregular"] is False

def test_build_noun_flags():
    assert build_noun(NounRow("duktė","дочь","family"), ENTRY_DUKTE, OV)["irregular"] is True
    assert build_noun(NounRow("duktė","дочь","family"), ENTRY_DUKTE, OV)["sem"] == ["person"]
    assert build_noun(NounRow("dėdė","дядя","family"), ENTRY_DEDE, OV)["gender"] == "m"

def test_build_adj_geras():
    a = build_adj(AdjRow("geras","-a","хороший"), ENTRY_GERAS, OV)
    assert a["lemma_f"] == "gera" and a["tags"] == ["any"] and a["pattern"] == "a_as"
    assert a["forms"]["f"]["sg"]["G"] == "gerą"
```

```python
def test_sync_wordlists(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"; src.mkdir(); dst.mkdir()
    for name in WORDLIST_FILES + ("03_verbs.md",):
        (src / name).write_text("new " + name, encoding="utf-8")
    (dst / "01_nouns.md").write_text("old", encoding="utf-8")
    synced = sync_wordlists(src, dst)
    assert [n for n, _ in synced] == list(WORDLIST_FILES)
    assert (dst / "01_nouns.md").read_text(encoding="utf-8") == "new 01_nouns.md"
    assert not (dst / "03_verbs.md").exists()

def test_sync_wordlists_missing_source(tmp_path):
    assert sync_wordlists(tmp_path / "nope", tmp_path) == []
```

- [ ] **Step 3:** `.venv/bin/python -m pytest -q` → FAIL.
- [ ] **Step 4: Реализовать `spelling.py` и `build_data.py`.** Порядок в `main`: `sync_wordlists(--wordlists-src,
  data-src/wordlists)` → разобрать списки из `data-src/wordlists/` → оставить леммы из
  `--only` → прочитать выборку → `pick_entry` → `build_*` → hunspell по всем правильным формам
  (дистракторы не проверяются) → записать JSON (`ensure_ascii=False`, отступ 1) и `report.md`.
  Отчёт: списки слов (откуда скопированы и даты изменения, или «копия не обновлялась»); источник kaikki (URL, дата,
  sha256 из meta); **дубли лемм в списках — ошибка сборки** (иначе совпадут `id`); таблица слов «лемма · часть речи · тип · число · слой 1»;
  «Не найдено в Викисловаре»; «Неоднозначные статьи» (`ambiguous`); «Не прошли ispell-lt» (слово · ячейка · форма —
  только отметка, п. 3.2); «Варианты форм» (слово · ячейка · варианты). Лемма из `--only` без статьи — в отчёт,
  код выхода 0; лемма из `--only`, которой нет в списках, — ошибка.
- [ ] **Step 5:** `.venv/bin/python -m pytest -q` → PASS.
- [ ] **Step 6: Собрать данные среза**

Run: `.venv/bin/python tools/build_data.py --only data-src/stage1-words.txt --hunspell-dict .cache/hunspell/lt_LT`
Expected: `public/data/nouns.json` — 17 записей, `adjectives.json` — 5; раздел «Не найдено» пуст.

- [ ] **Step 7: Контрольная сверка (вручную, п. 2.3 и п. 8).** Сравнить в JSON: naktis (nakčiai, nakties, naktų/nakčių),
  didelis м. мн. (dideli, dideliems), pavargęs (pavargusio, pavargę, pavargusiems, ж. pavargusiai), dėdė `gender: m`,
  durys без `sg`, akmuo (akmens, akmeniui). Каждую строку раздела «Не прошли ispell-lt» просмотреть и записать
  вывод прямо в отчёт («ложное срабатывание» / «ошибка»). Ошибка в форме → стоп, сообщить пользователю.
- [ ] **Step 8: Commit** — `git add -A && git commit -m "feat(data): build stage-1 data with spelling report"`.
  README: дописать команды сборки.

---

### Task 5: Проверка ответа (JS)

**Files:**
- Create: `package.json`, `public/js/answer.js`
- Test: `tests/answer.test.js`

**Interfaces:**
- Produces (`answer.js`):
  - `normalize(s: string): string` — NFC, обрезка пробелов, `toLocaleLowerCase("lt")`.
  - `asList(v: string | string[]): string[]`.
  - `isAccepted(input: string, accepted: string[]): boolean` — сравнение после `normalize` обеих сторон.
  - `splitEnding(form: string, prefix: string): {stem: string, ending: string}` — для подсветки окончания.
  - `insertAt(value: string, start: number, end: number, ch: string): {value: string, caret: number}` — вставка
    буквы диакритики на место выделения.

`package.json`: `{"name": "lt-endings", "private": true, "type": "module", "scripts": {"test": "node --test tests/"}}`.

- [ ] **Step 1: Написать падающие тесты**

```js
test("strict diacritics", () => {
  assert.equal(isAccepted("gera", ["gerą"]), false);
  assert.equal(isAccepted("gerą", ["gerą"]), true);
});
test("android input quirks", () => {
  assert.equal(isAccepted("Nakčiai ", ["nakčiai"]), true);
  assert.equal(isAccepted("  NAKČIAI", ["nakčiai"]), true);
  assert.equal(isAccepted("dėdė", ["dėdė"]), true);   // e + U+0307 = ė
});
test("variants", () => {
  assert.equal(isAccepted("nakčių", asList(["naktų", "nakčių"])), true);
  assert.deepEqual(asList("naktų"), ["naktų"]);
});
test("splitEnding", () => {
  assert.deepEqual(splitEnding("nakčiai", "nak"), { stem: "nak", ending: "čiai" });
});
test("insertAt replaces selection and moves caret", () => {
  assert.deepEqual(insertAt("nak", 3, 3, "č"), { value: "nakč", caret: 4 });
  assert.deepEqual(insertAt("naXis", 2, 3, "č"), { value: "načis", caret: 3 });
});
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3: Реализовать `answer.js`.**
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat(app): answer normalization and checking"`.

---

### Task 6: Задания и варианты ответа (JS)

**Files:**
- Create: `public/js/rng.js`, `public/js/tasks.js`
- Test: `tests/tasks.test.js` (данные — настоящие `public/data/*.json`, читаются через `fs`)

**Interfaces:**
- Consumes: `normalize`, `asList`, `isAccepted` (Task 5); JSON из Task 4.
- Produces:
  - `rng.js`: `mulberry32(seed: number): () => number`; `shuffle(arr, rng)`; `sample(arr, n, rng)` (без повторов).
  - `tasks.js`:
    - `CASES = ["V","K","N","G","Į","Vt"]`; `CASE_LABELS = {V:"Vardininkas (kas?)", K:"Kilmininkas (ko?)",
      N:"Naudininkas (kam?)", G:"Galininkas (ką?)", Į:"Įnagininkas (kuo?)", Vt:"Vietininkas (kur?)"}`.
    - `Settings = {kinds: ("noun"|"adj"|"combo")[], cases: string[], number: "sg"|"pl"|"both",
      answerMode: "choice"|"ending", size: 10|15|20, irregular: boolean}`.
    - `index(raw: {nouns: object[], adjectives: object[]}): Data`, `Data = {nouns, adjectives, byId: Map<string, object>}`
      (массивы сохраняются; в тестах `D = index({nouns: nounsJson.items, adjectives: adjsJson.items})`).
    - `pairs(data): {adjId, nounId}[]` — `adj.tags` содержит `"any"` или `noun.topic`.
    - `buildPool(data, settings): Spec[]`, `Spec = {key, kind, case, number, gender?, nounId?, adjId?}`;
      `key = [kind, adjId ?? "", nounId ?? "", case, number, gender ?? ""].join("|")`. Число берётся только из
      доступных у слова; у прил. — оба рода; у сочетания род = род сущ.; `irregular` слова (любая часть пары)
      исключаются, если флажок выключен.
    - `makeBatch(pool: Spec[], size: number, rng): Spec[]` — `sample(pool, min(size, pool.length))`.
    - `resolve(spec, data): Task`, `Task = {spec, label: string, base: string, ru: string,
      parts: {prefix: string, accepted: string[], primary: string}[], acceptedFull: string[], primaryFull: string}`.
      `label` = `CASE_LABELS[case] + " · ед. ч."/" · мн. ч."` (+ `" · м. р."/" · ж. р."` у прил.); `base` — форма V
      в числе леммы (ед., если есть): сущ. `lemma`; прил. — лемма нужного рода; сочетание — `"geras dėdė"`
      (прил. в роде сущ.). `ru` — сущ./прил. `ru`, у сочетания `"<прил.> + <сущ.>"`. Части: сочетание — [прил., сущ.];
      `acceptedFull` — все сочетания вариантов через пробел.
    - `makeChoices(task, data, rng): string[]` — `primaryFull` + до 3 неверных, перемешаны.
    - `checkAnswer(task, response): {correct: boolean, partsCorrect: boolean[]}`;
      `response = {mode: "choice", value: string} | {mode: "ending", values: string[]}` (окончания без префикса).
      В режиме выбора у сочетания части сравниваются по словам.

Источники неверных вариантов (`makeChoices`), группы в порядке приоритета: (1) `distractors` ячейки;
(2) другой род той же ячейки (прил. и сочетание — ловушка согласования dėdė); (3) другие падежи того же числа;
(4) тот же падеж другого числа. У сочетания: (1) верное прил. + дистрактор сущ. и дистрактор прил. + верное сущ.;
(2) прил. другого рода + верное сущ.; (3)–(4) обе части в другом падеже/числе. Каждая группа перемешивается; берётся
по одному из групп по кругу, пока не наберётся 3; дубли (после `normalize`) и всё, что `isAccepted` для задания,
отбрасываются. Если неверных набралось меньше 2 — всё равно возвращать то, что есть (минимум 2 варианта).

- [ ] **Step 1: Написать падающие тесты**

```js
const rng = () => mulberry32(42);
test("pool respects number availability", () => {
  const s = { ...DEF, kinds: ["noun"], number: "sg" };
  assert.ok(buildPool(D, s).every(t => t.nounId !== "n_durys"));
});
test("empty pool is not an error", () => {
  const onlyDurys = { nouns: D.nouns.filter(n => n.id === "n_durys"), adjectives: [] };
  const pool = buildPool(index(onlyDurys), { ...DEF, kinds: ["noun"], number: "sg" });
  assert.deepEqual(pool, []);
  assert.deepEqual(makeBatch(pool, 10, rng()), []);
});
test("irregular hidden by default", () => {
  assert.ok(buildPool(D, DEF).every(t => t.nounId !== "n_duktė"));
  assert.ok(buildPool(D, { ...DEF, irregular: true }).some(t => t.nounId === "n_duktė"));
});
test("combo takes gender from noun", () => {
  const t = resolve({ kind: "combo", adjId: "a_geras", nounId: "n_dėdė", case: "G", number: "sg", gender: "m" }, D);
  assert.equal(t.base, "geras dėdė");
  assert.equal(t.primaryFull, "gerą dėdę");
});
test("choices never contain another correct answer (syncretism)", () => {
  for (const spec of [
    { kind: "noun", nounId: "n_naktis", case: "G", number: "pl" },            // naktis = V ед.
    { kind: "adj", adjId: "a_geras", case: "G", number: "sg", gender: "f" },  // gerą = м. р.
  ]) for (let seed = 1; seed <= 50; seed++) {
    const t = resolve(spec, D), ch = makeChoices(t, D, mulberry32(seed));
    assert.equal(ch.filter(c => isAccepted(c, t.acceptedFull)).length, 1);
    assert.equal(new Set(ch.map(normalize)).size, ch.length);
    assert.ok(ch.length >= 3);
  }
});
test("dėdė combo offers feminine adjective as a trap", () => {
  const t = resolve({ kind: "combo", adjId: "a_geras", nounId: "n_dėdė", case: "V", number: "sg", gender: "m" }, D);
  const seen = new Set();
  for (let s = 1; s <= 30; s++) makeChoices(t, D, mulberry32(s)).forEach(c => seen.add(c));
  assert.ok(seen.has("gera dėdė"));
});
test("checkAnswer ending mode per part", () => {
  const t = resolve({ kind: "combo", adjId: "a_geras", nounId: "n_naktis", case: "N", number: "sg", gender: "f" }, D);
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["ai", "čiai"] }), { correct: true, partsCorrect: [true, true] });
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["am", "čiai"] }), { correct: false, partsCorrect: [false, true] });
});
```

(`DEF` — настройки по умолчанию из Task 7 или локальная копия: `kinds ["noun","adj","combo"]`, все 6 падежей,
`both`, `choice`, 10, `irregular: false`.)

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3: Реализовать `rng.js`, `tasks.js`.**
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(app): task pool, batches, choices, answer check"` (с `git add`).

---

### Task 7: Сессия порции и настройки (JS)

**Files:**
- Create: `public/js/session.js`, `public/js/storage.js`
- Test: `tests/session.test.js`, `tests/storage.test.js`

**Interfaces:**
- Consumes: `Task`, `checkAnswer`, `Spec` (Task 6).
- Produces:
  - `session.js`: `createSession(tasks: Task[]): Session`; `answerCurrent(session, response) -> Result | null`,
    `Result = {correct, partsCorrect, given: string}` (повторный ответ на то же задание → `null`, ничего не меняет;
    `given` — выбранная строка в режиме выбора, `prefix + ввод` частей через пробел в режиме окончаний); `next(session): boolean` (false — порция кончилась);
    `summary(session): {score: number, total: number, mistakes: {label, base, given: string, expected: string}[]}`;
    `mistakeSpecs(session): Spec[]`.
  - `storage.js`: `DEFAULT_SETTINGS` (как `DEF` в Task 6); `loadSettings(store = localStorage): Settings` —
    битый JSON или недопустимые значения (неизвестный падеж, `size` вне 10/15/20, пустой `kinds`) заменяются
    значениями по умолчанию по-полево; `saveSettings(settings, store = localStorage)`; ключ `"lt-endings:settings"`.

- [ ] **Step 1: Написать падающие тесты**

```js
test("double answer is ignored", () => {
  const s = createSession([T1, T2]);
  assert.ok(answerCurrent(s, WRONG));
  assert.equal(answerCurrent(s, RIGHT), null);
  next(s); answerCurrent(s, RIGHT2);
  assert.deepEqual(summary(s).score, 1);
  assert.deepEqual(mistakeSpecs(s), [T1.spec]);
});
test("summary lists given and expected", () => {
  // TG = resolve(geras, G ед. ж. р.) из Task 6: prefix "ger", primaryFull "gerą"
  const s = createSession([TG]);
  answerCurrent(s, { mode: "ending", values: ["a"] });
  assert.deepEqual(summary(s).mistakes, [{ label: TG.label, base: TG.base, given: "gera", expected: "gerą" }]);
});
test("settings fall back per field", () => {
  const store = fakeStore({ "lt-endings:settings": JSON.stringify({ cases: ["K", "Š"], size: 7, kinds: [] }) });
  const s = loadSettings(store);
  assert.deepEqual(s.cases, ["K"]);
  assert.equal(s.size, 10);
  assert.deepEqual(s.kinds, DEFAULT_SETTINGS.kinds);
});
test("broken json gives defaults", () => {
  assert.deepEqual(loadSettings(fakeStore({ "lt-endings:settings": "{" })), DEFAULT_SETTINGS);
});
```

- [ ] **Step 2:** `npm test` → FAIL. **Step 3:** реализовать. **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(app): batch session and settings storage"`.

---

### Task 8: Интерфейс (настройки → задание → итог)

**Files:**
- Create: `public/index.html`, `public/style.css`, `public/js/app.js`

**Interfaces:**
- Consumes: всё из Tasks 5–7; данные `data/nouns.json`, `data/adjectives.json` (`fetch`, относительные пути).

Экраны (одна страница, секции переключаются):
- **Настройки** «Тренажёр окончаний»: «Что тренируем» — флажки Существительные / Прилагательные / Сочетания;
  «Падежи» — 6 флажков + «все»; «Число» — ед. / мн. / оба; «Ответ» — Выбор / Ввод окончания; «Заданий» — 10/15/20;
  флажок «Исключения и нерегулярные»; кнопка «Начать» (сохраняет настройки; при первом запуске вызывает
  `navigator.storage.persist()`). Пустая выборка → текст «Под эти настройки нет заданий — расширьте падежи,
  число или части речи.» вместо старта.
- **Задание:** счётчик `3 / 10`; строка `task.label`; крупно `task.base`; мелко `task.ru`.
  Выбор — кнопки вариантов во всю ширину. Ввод — для каждой части `prefix` + поле (`autocapitalize="off"
  autocomplete="off" autocorrect="off" spellcheck="false" lang="lt"`), панель `ą č ę ė į š ų ū ž`
  (обработчик на `pointerdown` с `preventDefault`, вставка через `insertAt` в последнее активное поле), кнопка
  «Проверить» (и Enter).
- **Обратная связь:** «Верно» (зелёный) / «Неверно» (красный); при ошибке — `primaryFull` с окончаниями в `<mark>`
  (`splitEnding` по `prefix` каждой части); кнопка «Дальше». Кнопки ответа после ответа неактивны.
- **Итог:** `8 / 10`; список ошибок «base · label — ваш ответ → правильный»; «Повторить ошибки» (скрыта, если ошибок
  нет), «Новая порция», «Настройки».
- Подвал на всех экранах: строка атрибуции (Global Constraints).

- [ ] **Step 1: Сверстать и подключить** (`<script type="module" src="js/app.js">`), без новой логики — только
  вызовы функций Tasks 5–7.
- [ ] **Step 2: Проверка в браузере ПК.** `cd public && ../.venv/bin/python -m http.server 8000`, открыть
  `http://localhost:8000/` в Chrome с эмуляцией телефона (DevTools → Device toolbar, 360×800).
  Expected: порция сущ. в режиме выбора; порция сочетаний в режиме ввода (два поля); ошибка показывает подсвеченное
  окончание; «Повторить ошибки» даёт порцию только из ошибок; настройки переживают перезагрузку; тёмная тема при
  тёмной системной; если снять все падежи или все части речи, «Начать» показывает сообщение о пустой выборке
  (на данных среза другие комбинации фильтров пустыми не бывают; случай пустого пула покрыт тестом Task 6).
  В консоли нет ошибок.
- [ ] **Step 3:** `npm test` → PASS (логика не сломана).
- [ ] **Step 4: Commit** — `git commit -m "feat(app): settings, task and summary screens"`.

---

### Task 9: PWA — манифест, service worker, иконки

**Files:**
- Create: `public/manifest.json`, `public/sw.js`, `public/icons/icon-192.png`, `icon-512.png`
- Modify: `public/index.html` (ссылка на манифест, `theme-color`, регистрация `sw.js`)

Требования: манифест — `name` «Тренажёр окончаний», `short_name` «Galūnės», `start_url: "./"`, `scope: "./"`,
`display: "standalone"`, иконки 192 и 512 PNG (`purpose: "any maskable"`). Service worker — стратегия
**«сначала сеть, при неудаче — кэш»** для всех запросов своего origin, с предзагрузкой при `install` всех файлов
`public/` (список в `sw.js`); новая версия видна при следующей загрузке онлайн без ручного повышения версии.
Иконки — исполнитель рисует сам (п. 6.3), например, скриптом на Python без зависимостей.

- [ ] **Step 1: Реализовать.**
- [ ] **Step 2: Проверка в Chrome ПК** (`http.server` как в Task 8): DevTools → Application → Manifest без ошибок,
  «Installable»; Service Workers — активен; Network → Offline + перезагрузка → приложение и данные загружаются,
  порция проходится. Снять Offline, изменить текст в `index.html`, перезагрузить → видна новая версия.
- [ ] **Step 3: Commit** — `git commit -m "feat(app): PWA manifest, service worker, icons"`.

---

### Task 10: Публикация на GitHub Pages

**Files:**
- Create: `.github/workflows/pages.yml`

`pages.yml`: на `push` в `main` и `workflow_dispatch`; job `test` — `actions/setup-node` (24) +
`npm test` в корне репозитория; job `deploy` (needs `test`) — `actions/configure-pages`, `actions/upload-pages-artifact`
с `path: public`, `actions/deploy-pages`; `permissions: pages: write, id-token: write, contents: read`;
`environment: github-pages`.

- [ ] **Step 1: Убедиться, что активен личный аккаунт:** `gh auth status` → активный `Nadir69`. Иначе
  `gh auth switch --user Nadir69`. `git log --format='%ae' | sort -u` → только noreply-адрес Nadir69.
- [ ] **Step 2: Финальная проверка состава:** `git ls-files` — нет `.venv/`, `.cache/`, `.superpowers/`, `__pycache__/`.
- [ ] **Step 3: Создать репозиторий и выложить**

```bash
cd ~/Downloads/lit/lt-endings
gh repo create Nadir69/lt-endings --public --source . --remote origin --push \
  --description "Тренажёр окончаний литовских существительных и прилагательных"
gh api -X POST repos/Nadir69/lt-endings/pages -f build_type=workflow
gh workflow run pages.yml && gh run watch --exit-status
```

- [ ] **Step 4: Проверить сайт**

Run: `curl -s -o /dev/null -w '%{http_code}\n' https://nadir69.github.io/lt-endings/` и то же для
`https://nadir69.github.io/lt-endings/data/nouns.json`
Expected: `200` и `200`. Открыть адрес в Chrome ПК: порция проходится; Lighthouse/Manifest — «Installable».
- [ ] **Step 5: README и push.** Дописать в `README.md` раздел «Публикация»: перед `git push` —
  `gh auth switch --user Nadir69`, после — `gh auth switch --user <аккаунт>`. Затем
  `git commit -am "docs: publishing notes" && git push`.
- [ ] **Step 6: Вернуть аккаунт:** `gh auth switch --user <аккаунт>`; `gh auth status` → активный аккаунт.

---

### Task 11: Проверка на телефоне (R4 + R5) и правки документа

Действия пользователя по списку; исполнитель готовит список, собирает ответы и вносит их в проектный документ.

- [ ] **Step 1: Передать пользователю чек-лист** (Android, Chrome):
  1. Открыть `https://nadir69.github.io/lt-endings/`, «Добавить на главный экран» / «Установить» — запускается как
     приложение без адресной строки.
  2. Режим полёта → открыть с главного экрана → порция проходится.
  3. Режим ввода: литовская раскладка (если есть) и панель диакритики; кнопка панели не закрывает клавиатуру и
     вставляет букву у курсора; автозаглавная буква не ломает проверку.
  4. Пройти 3–5 порций разных настроек (сущ., прил., сочетания; выбор и ввод). Сколько длится порция из 10?
  5. Что неудобно, что хочется поменять (размеры, порядок, тексты).
- [ ] **Step 2: Внести результаты** в `docs/plans/2026-12-09-declension-trainer-design.md`: в п. 7 отметить R4/R5
  выполненными с датой и итогом; ограничения PWA и правки UX — новым подразделом п. 7.2; правки требований — в
  соответствующие FR. Если PWA не подходит — записать решение о варианте B и остановиться.
- [ ] **Step 3: Commit + push** (под Nadir69, затем вернуть аккаунт):
  `git commit -am "docs: stage 1 phone check results" && git push`.
