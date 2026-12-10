# Тренажёр окончаний — этап 1 (вертикальный срез): план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** рабочая PWA на 39 словах (34 сущ. + 5 прил.) и 21 шаблоне предложений по адресу
`https://nadir69.github.io/lt-endings/`: задания-предложения с 1–2 пропусками, оба формата ответа, итог порции;
формы из Викисловаря собраны скриптом и проверены ispell-lt, примеры предложений просмотрены пользователем.

> **Редакция 2026-12-10.** Задачи 2–12 переписаны под задания-предложения (проект, коммит 1c394f7: п. 3.1 `sem`,
> `countable`, п. 3.3, FR-1–FR-4, FR-6, 6.2, приложение C). Задача 1 выполнена и не менялась.

**Architecture:** репозиторий — папка `~/Downloads/lit/lt-endings/`. Генератор на Python (`tools/`) копирует списки
слов из `~/Downloads/lit/wordlists/` в `data-src/wordlists/`, читает их и выборку выгрузки kaikki, пишет
`public/data/{nouns,adjectives,templates}.json` и `report.md`. Приложение — статические файлы `public/` на обычном JavaScript
(ES-модули, без сборки) собирает предложение из шаблона на лету; чистая логика (проверка ответа, подбор слов в
шаблон, задания, сессия, настройки) отделена от DOM и тестируется
`node --test`. GitHub Actions выкладывает `public/` на Pages.

**Tech Stack:** Python 3.11 (`/opt/homebrew/bin/python3.11`), pytest, PyYAML; Hunspell + словарь ispell-lt 1.3.2;
Node 24 (`node --test`, без npm-зависимостей); GitHub Pages через Actions.

**Spec:** `docs/plans/2026-12-09-declension-trainer-design.md` (утверждён 2026-12-09, дополнение 2026-12-10). Исполнитель читает его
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
- Задание — предложение из шаблона (п. 3.3, FR-2): не больше двух пропущенных слов; у каждого пропуска — исходная
  форма и число; название падежа скрыто, пока не включено «Показывать падеж»; перевод — по кнопке «Перевод» или
  сразу при флажке «Показывать перевод сразу» (оба флажка по умолчанию выключены).
- Части речи в настройках: «Существительные» и «Прил. + сущ.» (прилагательное отдельно не тренируется).
- Анти-цель: бессмысленное предложение («esu šaukšte») хуже отсутствия задания; неизменяемые слова шаблонов
  проходят ispell-lt; неисчисляемые (`countable: false`) в местах шаблонов — только ед. ч.
- Интерфейс на русском, термины падежей на литовском; один столбец, тач-цели ≥ 48 px, тёмная тема по системе.
- Пути в приложении, манифесте и service worker — только относительные (сайт живёт в `/lt-endings/`).
- Русский перевод под заданием — согласованный по падежу, числу и роду (п. 3.4); всё сомнительное — в отчёт.
- Атрибуция: строка «Формы слов: Викисловарь (en.wiktionary.org) через kaikki.org, CC BY-SA 4.0» в README и
  в подвале приложения — репозиторий публичный уже с этапа 1.

## Review Focus

1. **Ввод с Android-клавиатуры:** автозаглавная буква («Nakčiai»), пробел после автодополнения, `ė` как `e`+U+0307
   → ответ засчитывается верным (тест в Task 6).
2. **Кнопка диакритики** не уводит фокус и вставляет букву в позицию курсора, а не в конец (тест `insertAt` в Task 6,
   ручная проверка в Task 13).
3. **Совпадающие формы при одном и двух пропусках** (naktis: G мн. = V ед.; geras: G ед. м. = ж. `gerą`) не дают
   второго «верного» варианта; варианты не повторяются (тест в Task 7).
4. **Фильтры без подходящих шаблонов** (например, только Vt + только мн. ч.: все шаблоны Vt требуют ед. ч.) →
   понятное сообщение, без падения и без бесконечного цикла подбора (тест в Task 7, сообщение в Task 9).
5. **Устаревшая версия после выкладки:** service worker не должен навсегда отдавать старые файлы; офлайн при этом
   работает (стратегия «сначала сеть» и ручная проверка в Task 11).

---

## Файлы

```
lt-endings/
  .gitignore  README.md  pytest.ini  requirements-dev.txt  package.json
  .github/workflows/pages.yml         # Task 12
  report.md                           # Task 4–5: отчёт генератора (коммитится)
  docs/plans/                         # проект и этот план
  data-src/wordlists/                 # Task 1 (копия), Task 4 (автообновление)
  data-src/stage1-words.txt           # Task 2: 39 лемм среза
  data-src/overrides.yaml             # Task 4
  data-src/templates.yaml             # Task 5: 21 шаблон среза
  data-src/kaikki-subset.jsonl, kaikki-subset.meta.json   # Task 2
  tools/lt_text.py                    # Task 1: снятие ударений, варианты
  tools/wordlists.py                  # Task 1: разбор md-списков
  tools/kaikki.py                     # Task 2: выборка и извлечение форм
  tools/patterns.py                   # Task 3: тип склонения, окончания, дистракторы, stem_prefix
  tools/spelling.py                   # Task 4: обёртка hunspell
  tools/build_data.py                 # Task 4–5: копия списков, сборка JSON, отчёт
  tools/templates.py                  # Task 5: загрузка, проверка шаблонов, примеры предложений
  tools/russian.py                    # Task 10: русские формы (pymorphy3) и сборка русского перевода
  tools/tests/test_*.py, tools/tests/fixtures/kaikki-sample.jsonl
  public/index.html style.css manifest.json sw.js icons/icon-192.png icons/icon-512.png
  public/js/rng.js answer.js fill.js tasks.js session.js storage.js app.js
  public/data/nouns.json adjectives.json templates.json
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
  - `noun_forms(entry) -> NounForms(forms: dict, number: str, gender: str, template: str, countable: bool)`;
    `countable = False` только для `lt-decl-noun-unc` без `pl` (неисчисляемое ед. ч.), иначе `True`;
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

- [ ] **Step 1: Получить выгрузку (в `.cache/`, не в git)** — если контроллер указал локальную копию выгрузки,
  скопировать её (`cp <путь> .cache/kaikki-lt.jsonl`) вместо скачивания; иначе:

```bash
cd ~/Downloads/lit/lt-endings && mkdir -p .cache/hunspell
curl -sSL -o .cache/kaikki-lt.jsonl https://kaikki.org/dictionary/Lithuanian/kaikki.org-dictionary-Lithuanian.jsonl
wc -l .cache/kaikki-lt.jsonl        # ≈ 30 тыс. строк, ≈ 84 МБ
```

- [ ] **Step 2: Собрать фикстуру** — строки статей `naktis`, `durys`, `dėdė`, `duktė`, `sveikata`, `geras`,
  `didelis`, `pavargęs` и **обе** статьи `sūnus` (одна без шаблона) из `.cache/kaikki-lt.jsonl` в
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

def test_countable():
    assert noun_forms(entry("naktis", "noun")).countable is True
    assert noun_forms(entry("durys", "noun")).countable is True
    s = noun_forms(entry("sveikata", "noun"))
    assert s.countable is False and s.number == "sg_only"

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
  сущ. `draugas kelias brolis medis vaisius sūnus akmuo mama kolega mergaitė dėdė katė naktis dantis duktė durys
  virtuvė stalas lova knyga dovana pamoka koncertas namas mokykla parduotuvė gėlė parkas miškas langas galva autobusas
  traukinys diena` (34) и прил. `geras gražus medinis didelis pavargęs` (5); вторая группа сущ. нужна шаблонам
  Task 5 (п. 6.2: срез расширен, чтобы у каждого места было ≥ 2 слов). Запустить CLI `tools/kaikki.py` (см. Interfaces; `url` по умолчанию —
  `https://kaikki.org/dictionary/Lithuanian/kaikki.org-dictionary-Lithuanian.jsonl`).
  Expected: у каждой из 39 лемм `pick_entry` находит статью (проверено при планировании: у всех есть таблица).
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
    ("naktis","n_is3"),("dantis","n_is3"),("durys","n_is3"),
    ("traukinys","n_is"),("lova","n_a"),("parduotuvė","n_e"),("koncertas","n_as")])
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

def test_distractors_never_correct():   # все 39 слов среза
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
    `gender`, `pattern`, `number`, `countable`, `irregular`, `topic`, `sem`, `stem_prefix`, `forms`, `distractors`. Запись прил.:
    `id` (`a_<lemma_m>`), `lemma_m`, `lemma_f` (основная форма ж. ед. V), `ru`, `pattern`, `irregular`, `tags`,
    `stem_prefix`, `forms`, `distractors`. Ячейка с одним вариантом — строка, с несколькими — массив.

`overrides.yaml` (этап 1). Классы `sem` и теги прилагательных — из набора п. 3.1 (`CLASSES`, Task 5); теги
прилагательных сверяются с `sem` существительных, не с разделами (п. 3.1):

```yaml
irregular: [žmogus, šuo, mėnuo, sesuo, duktė, moteris, miegamasis, kitoks]
countable: {}            # лемма: false — для неисчисляемых, если Викисловарь даёт им мн. ч.
sem:                     # заменяет классы по разделу; для среза задано явно у всех 34 сущ.
  draugas: [person]
  brolis: [person]
  sūnus: [person]
  mama: [person]
  kolega: [person]
  mergaitė: [person]
  dėdė: [person]
  duktė: [person]
  katė: [animal]
  kelias: [place]
  parkas: [place]
  miškas: [place]
  namas: [building]
  mokykla: [building]
  parduotuvė: [building]
  virtuvė: [room]
  stalas: [furniture]
  lova: [furniture]
  durys: [opening]
  langas: [opening]
  medis: [plant]
  gėlė: [plant]
  vaisius: [food]
  akmuo: [object]
  knyga: [object]
  dovana: [object]
  pamoka: [event]
  koncertas: [event]
  naktis: [time]
  diena: [time]
  dantis: [body]
  galva: [body]
  autobusas: [transport]
  traukinys: [transport]
adjective_tags:
  geras: [any]
  didelis: [any]
  gražus: [any]
  medinis: [furniture, building, opening, object]
  pavargęs: [person, animal]
```

Классы `sem` по разделу (для слов без явной записи, п. 3.1): `people`, `family`, `professions` → `person`;
`animals` → `animal`; `city` → `place`; `transport` → `transport`; `food` → `food`; `clothes` → `clothing`;
`body` → `body`; `time` → `time`; остальные → `[]`. `countable` = значение из Task 2, `overrides.countable` его
заменяет.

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
    assert n["stem_prefix"] == "nak" and n["sem"] == ["time"] and n["irregular"] is False
    assert n["countable"] is True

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
Expected: `public/data/nouns.json` — 34 записи, `adjectives.json` — 5; раздел «Не найдено» пуст.

- [ ] **Step 7: Контрольная сверка (вручную, п. 2.3 и п. 8).** Сравнить в JSON: naktis (nakčiai, nakties, naktų/nakčių),
  didelis м. мн. (dideli, dideliems), pavargęs (pavargusio, pavargę, pavargusiems, ж. pavargusiai), dėdė `gender: m`,
  durys без `sg`, akmuo (akmens, akmeniui). Каждую строку раздела «Не прошли ispell-lt» просмотреть и записать
  вывод прямо в отчёт («ложное срабатывание» / «ошибка»). Ошибка в форме → стоп, сообщить пользователю.
- [ ] **Step 8: Commit** — `git add -A && git commit -m "feat(data): build stage-1 data with spelling report"`.
  README: дописать команды сборки.

---

### Task 5: Шаблоны предложений: проверка, примеры, `templates.json`

**Files:**
- Create: `data-src/templates.yaml`, `tools/templates.py`
- Modify: `tools/build_data.py` (шаг шаблонов + раздел отчёта), `report.md` (вывод)
- Create (вывод): `public/data/templates.json`
- Test: `tools/tests/test_templates.py`

**Interfaces:**
- Consumes: записи сущ. из Task 4 (`sem`, `number`, `countable`, `irregular`, `forms`), `check_spelling` (Task 4).
- Produces (`tools/templates.py`):
  - `CASES6 = ("V","K","N","G","Į","Vt")` (Š — этап 2); `CLASSES` — 19 классов п. 3.1 (`person`, `animal`, `place`,
    `building`, `room`, `container`, `furniture`, `opening`, `plant`, `food`, `drink`, `clothing`, `body`,
    `transport`, `object`, `document`, `time`, `event`, `topic`); `NUMBER_RULES = ("any","sg","pl","daug")`.
  - `load_templates(path) -> list[dict]` — порядок слотов = порядок `{x}` в `lt`.
  - `slot_numbers(slot: dict, noun: dict) -> list[str]` — **правило допуска числа** (то же в JS, Task 7):
    доступные числа слова (`both` → `["sg","pl"]`, `sg_only` → `["sg"]`, `pl_only` → `["pl"]`), у
    `countable: false` — только `"sg"`; затем по `slot.number`: `sg` → ∩ `["sg"]`, `pl` → ∩ `["pl"]`, `daug` →
    `["pl"]` ∩ доступные у исчисляемых, `["sg"]` у неисчисляемых, `any` → доступные.
  - `eligible_nouns(slot: dict, nouns: list[dict]) -> list[dict]` — `sem` пересекается с `slot.sem`, лемма не в
    `slot.exclude`, `irregular` ложно, `slot_numbers` не пуст.
  - `validate_templates(templates, nouns) -> list[str]` — список проблем (пустой = всё хорошо): неизвестные
    `case`/класс/`number`; набор `{x}` в `lt` ≠ набору в `ru` ≠ ключам `slots`; пустой `rule`; больше 2 мест;
    у места < 2 подходящих слов; повтор `id`.
  - `fixed_words(template) -> list[str]` — слова `lt` без мест (для ispell-lt).
  - `sample_sentences(template, nouns, rng: random.Random, n: int = 3) -> list[str]` — все места заполнены
    разными подходящими словами, случайное допустимое число, основная форма; первая буква предложения заглавная.
  - `templates.json`: `{"version": 1, "built": …, "items": [шаблоны как в YAML]}`.

`data-src/templates.yaml` — **ровно этот текст** (неизменяемые слова и правила — решение проектировщика; формы
проверены по смыслу при планировании, орфография — шагом ispell-lt):

```yaml
- {id: miega, lt: "{a} miega.", ru: "{a} спит.",
   slots: {a: {case: V, sem: [person, animal], number: any, rule: "кто? → Vardininkas"}}}
- {id: daug, lt: "Ten daug {a}.", ru: "Там много {a}.",
   slots: {a: {case: K, sem: [person, animal, plant, object, food], number: daug, rule: "daug + Kilmininkas — много чего?"}}}
- {id: padejau_ant, lt: "Padėjau {a} ant {b}.", ru: "Я положил {a} на {b}.",
   slots: {a: {case: G, sem: [object], number: any, exclude: [akmuo], rule: "padėti ką? → Galininkas"},
           b: {case: K, sem: [furniture], number: sg, rule: "ant + Kilmininkas — на чём?"}}}
- {id: po_k, lt: "Po {a} einu namo.", ru: "После {a} иду домой.",
   slots: {a: {case: K, sem: [event], number: any, rule: "po + Kilmininkas — после чего?"}}}
- {id: uz_k, lt: "Sodas yra už {a}.", ru: "Сад находится за {a}.",
   slots: {a: {case: K, sem: [building], number: sg, rule: "už + Kilmininkas — за чем? (позади)"}}}
- {id: tarp, lt: "Namas yra tarp {a}.", ru: "Дом стоит между {a}.",
   slots: {a: {case: K, sem: [plant], number: pl, rule: "tarp + Kilmininkas — между чем?"}}}
- {id: is, lt: "Grįžau iš {a}.", ru: "Я вернулся из {a}.",
   slots: {a: {case: K, sem: [building, room], number: sg, exclude: [namas], rule: "iš + Kilmininkas — откуда?"}}}
- {id: padekojau, lt: "Padėkojau {a}.", ru: "Я поблагодарил {a}.",
   slots: {a: {case: N, sem: [person], number: any, rule: "padėkoti kam? → Naudininkas"}}}
- {id: ruosiuosi, lt: "Ruošiuosi {a}.", ru: "Я готовлюсь к {a}.",
   slots: {a: {case: N, sem: [event], number: sg, rule: "ruoštis kam? → Naudininkas"}}}
- {id: pas, lt: "Einu pas {a}.", ru: "Иду к {a}.",
   slots: {a: {case: G, sem: [person], number: any, rule: "pas + Galininkas — к кому?"}}}
- {id: i, lt: "Einu į {a}.", ru: "Иду в {a}.",
   slots: {a: {case: G, sem: [building, room, event], number: sg, rule: "į + Galininkas — куда?"}}}
- {id: po_g, lt: "Vaikščiojome po {a}.", ru: "Мы гуляли по {a}.",
   slots: {a: {case: G, sem: [place], number: sg, exclude: [kelias], rule: "po + Galininkas — по чему? (по разным местам)"}}}
- {id: uz_g, lt: "Ačiū už {a}.", ru: "Спасибо за {a}.",
   slots: {a: {case: G, sem: [object], number: any, exclude: [akmuo], rule: "už + Galininkas — за что?"}}}
- {id: pro, lt: "Žiūriu pro {a}.", ru: "Смотрю через {a}.",
   slots: {a: {case: G, sem: [opening], number: any, rule: "pro + Galininkas — через что?"}}}
- {id: per, lt: "Per {a} lijo.", ru: "За {a} прошёл дождь.",
   slots: {a: {case: G, sem: [time], number: sg, rule: "per + Galininkas — за какое время?"}}}
- {id: skauda, lt: "Man skauda {a}.", ru: "У меня болит {a}.",
   slots: {a: {case: G, sem: [body], number: any, rule: "skaudėti ką? → Galininkas"}}}
- {id: miega_po, lt: "{a} miega po {b}.", ru: "{a} спит под {b}.",
   slots: {a: {case: V, sem: [person, animal], number: sg, rule: "кто? → Vardininkas"},
           b: {case: Į, sem: [furniture, plant], number: sg, exclude: [gėlė, lova], rule: "po + Įnagininkas — под чем?"}}}
- {id: einu_su, lt: "Einu į {a} su {b}.", ru: "Иду в {a} с {b}.",
   slots: {a: {case: G, sem: [building, place], number: sg, exclude: [kelias], rule: "į + Galininkas — куда?"},
           b: {case: Į, sem: [person, animal], number: any, rule: "su + Įnagininkas — с кем?"}}}
- {id: vaziuoju, lt: "Važiuoju {a}.", ru: "Еду на {a}.",
   slots: {a: {case: Į, sem: [transport], number: sg, rule: "važiuoti kuo? → Įnagininkas"}}}
- {id: esu, lt: "Esu {a}.", ru: "Я в {a}.",
   slots: {a: {case: Vt, sem: [building, room], number: sg, exclude: [namas], rule: "kur? → Vietininkas"}}}
- {id: zaidzia, lt: "Vaikai žaidžia {a}.", ru: "Дети играют в {a}.",
   slots: {a: {case: Vt, sem: [place], number: sg, exclude: [kelias], rule: "kur? → Vietininkas"}}}
```

- [ ] **Step 1: Написать падающие тесты** (сущ. — из собранного `public/data/nouns.json`, шаблоны — из YAML)

```python
def test_all_templates_valid():
    assert validate_templates(TEMPLATES, NOUNS) == []

def test_validation_catches_problems():
    bad = {"id": "x", "lt": "Ant {a}.", "ru": "На {b}.",
           "slots": {"a": {"case": "Š", "sem": ["chair"], "number": "few", "rule": ""}}}
    problems = " ".join(validate_templates([bad], NOUNS))
    for word in ("case", "sem", "number", "rule", "{b}"):
        assert word in problems

def test_slot_numbers():
    slot = {"number": "any"}
    assert slot_numbers(slot, noun("durys")) == ["pl"]
    assert slot_numbers({"number": "sg"}, noun("durys")) == []
    assert slot_numbers({"number": "daug"}, noun("knyga")) == ["pl"]
    assert slot_numbers({"number": "daug"}, {**noun("knyga"), "countable": False}) == ["sg"]
    assert slot_numbers({"number": "pl"}, {**noun("knyga"), "countable": False}) == []

def test_eligible_respects_exclude_and_irregular():
    po_g = template("po_g")["slots"]["a"]
    assert "kelias" not in lemmas(eligible_nouns(po_g, NOUNS))
    pas = template("pas")["slots"]["a"]
    assert "duktė" not in lemmas(eligible_nouns(pas, NOUNS))      # irregular

def test_samples_use_distinct_words_and_correct_case():
    rng = random.Random(1)
    for s in sample_sentences(template("padejau_ant"), NOUNS, rng, n=5):
        assert s.startswith("Padėjau ") and " ant " in s and s.endswith(".")
    for s in sample_sentences(template("miega"), NOUNS, rng, n=5):
        assert s[0].isupper()

def test_fixed_words():
    assert fixed_words(template("einu_su")) == ["Einu", "į", "su"]
```

- [ ] **Step 2:** `.venv/bin/python -m pytest tools/tests/test_templates.py -q` → FAIL.
- [ ] **Step 3: Реализовать `tools/templates.py`; в `build_data.py`** после сборки сущ.: загрузить шаблоны →
  `validate_templates` (проблемы → ошибка сборки с их списком) → ispell-lt по `fixed_words` всех шаблонов (непрошедшее
  слово → ошибка сборки: это неизменяемый текст) → записать `templates.json` → раздел отчёта «Шаблоны»: на каждый
  шаблон `lt`, число подходящих слов по местам и 3 примера `sample_sentences` с `random.Random(<номер шаблона>)`.
- [ ] **Step 4:** `.venv/bin/python -m pytest -q` → PASS; пересобрать данные командой Task 4 Step 6.
  Expected: `templates.json` — 21 шаблон; в отчёте до 63 примеров (повторы не выводятся); ошибок нет.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat(data): sentence templates with validation and samples"`.
- [ ] **Step 6: Контрольная точка пользователя (п. 6.2).** Исполнитель останавливается и сообщает контроллеру:
  пользователь просматривает раздел «Шаблоны» в `report.md`. Каждое бессмысленное предложение исправляется правкой
  `sem`, `exclude` или текста шаблона, пересборкой и новым коммитом до перехода к Task 6.

---

### Task 6: Проверка ответа (JS)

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

### Task 7: Подбор слов в шаблон, задания и варианты ответа (JS)

**Files:**
- Create: `public/js/rng.js`, `public/js/fill.js`, `public/js/tasks.js`
- Test: `tests/fill.test.js`, `tests/tasks.test.js` (данные — настоящие `public/data/*.json`, читаются через `fs`)

**Interfaces:**
- Consumes: `normalize`, `asList`, `isAccepted` (Task 6); JSON из Tasks 4–5; правило допуска числа (Task 5,
  `slot_numbers`) — JS повторяет его один в один.
- Produces:
  - `rng.js`: `mulberry32(seed: number): () => number`; `shuffle(arr, rng)`; `pick(arr, rng)`; `sample(arr, n, rng)`.
  - `fill.js`:
    - `CASES = ["V","K","N","G","Į","Vt"]`; `CASE_NAMES = {V:"Vardininkas", K:"Kilmininkas", N:"Naudininkas",
      G:"Galininkas", Į:"Įnagininkas", Vt:"Vietininkas"}`.
    - `Settings = {kinds: ("noun"|"combo")[], cases: string[], number: "sg"|"pl"|"both", answerMode:
      "choice"|"ending", size: 10|15|20, irregular: boolean, showCase: boolean, showTranslation: boolean}`.
    - `index(raw: {nouns, adjectives, templates}): Data` — `Data = {nouns, adjectives, templates, byId: Map}`
      (в тестах `D = index({nouns: …items, adjectives: …items, templates: …items})`).
    - `slotNumbers(slot, noun): ("sg"|"pl")[]` — как `slot_numbers` (Task 5).
    - `eligible(slot, data, settings): noun[]` — как `eligible_nouns`, но `irregular` слова допускаются при
      `settings.irregular`.
    - `adjectivesFor(noun, data, settings): adj[]` — `tags` содержит `"any"` или пересекается с `noun.sem`;
      `irregular` — по флажку.
    - `makeTask(template, kind, data, settings, rng): Spec | null`,
      `Spec = {key, templateId, kind, blanks: string[], fills: {[slot]: {nounId, number, adjId?}}}`.
    - `makeBatch(data, settings, size, rng): Spec[]` — до `size` заданий с разными `key`; `[]`, если ничего нельзя.
  - `tasks.js`:
    - `resolve(spec, data): Task`, `Task = {spec, tokens: (string | {blank: number})[], hints: {base, number,
      caseName}[], ru: string, parts: {slot, wordId, prefix, accepted: string[], primary}[], rules: string[],
      acceptedFull: string[], primaryFull: string}`.
    - `makeChoices(task, data, rng): string[]`; `checkAnswer(task, response): {correct, partsCorrect: boolean[]}`;
      `response = {mode: "choice", value} | {mode: "ending", values: string[]}` (`values` — по одному на `parts`).

Правила подбора (`makeTask`, решение проектировщика в рамках FR-2):
- **kind `noun`:** кандидаты пропусков — каждое место по одному и (если мест два) оба сразу; годится набор, где у
  каждого пропущенного места `case ∈ settings.cases` и есть подходящее слово с числом из `slotNumbers` ∩ фильтр
  числа (`both` → оба); набор выбирается случайно.
- **kind `combo`:** пропуск — одно место; у выбранного слова должно быть хоть одно прил. из `adjectivesFor`;
  остальные места — заполненные.
- Заполненные места: случайное подходящее слово, случайное число из `slotNumbers` (фильтр числа не действует).
- Слова в разных местах различны. Если подобрать не удалось — `null`.
- `makeBatch`: на каждое задание вид — случайный из `settings.kinds`, шаблон — случайный; повтор `key` или `null` —
  новая попытка; не больше `20 × size` попыток всего.
- `resolve`: `tokens` — текст шаблона, где заполненные места заменены основной формой, а пропущенные — `{blank: i}`
  (`i` — номер в `hints`). `hints[i].base` — лемма сущ. (у сочетания — `"<прил. в роде сущ.> <лемма>"`, например
  «geras dėdė»; у `pl_only` — V мн. прил. в роде сущ.: «medinės durys»); `number` — `"sg"`/`"pl"`; `caseName` — из `CASE_NAMES`. `parts` — по слову на пропуск в порядке
  предложения (прил. перед сущ.); `prefix` — `stem_prefix` слова. `rules` — `rule` каждого пропущенного места.
  `ru` — `template.ru`, где `{x}` → `(<русское слово>)`: первое значение `noun.ru` до `;` или `,` (у сочетания —
  `(<прил.ru> <сущ.ru>)`), для заполненных мест тоже. `primaryFull` / `acceptedFull` — слова одного места через
  пробел, разные места через `" … "`.
- `makeChoices`: неверные варианты собираются по словам (группы приоритета, как в FR-3: `distractors` ячейки;
  прил. другого рода; другие падежи того же числа; тот же падеж другого числа). При одном пропущенном слове — как
  раньше; при двух — хотя бы один вариант, где неверно ровно одно слово, и хотя бы один, где неверны оба. Всего
  3–4 варианта, ровно один верный (`isAccepted` против `acceptedFull`), без повторов после `normalize`.
- `checkAnswer` в режиме выбора делит строку по `" … "` и пробелам на слова в порядке `parts`.

- [ ] **Step 1: Написать падающие тесты**

```js
const DEF = { kinds: ["noun", "combo"], cases: ["V","K","N","G","Į","Vt"], number: "both",
              answerMode: "choice", size: 10, irregular: false, showCase: false, showTranslation: false };
const T = id => D.templates.find(t => t.id === id);

test("slotNumbers mirrors python rule", () => {
  assert.deepEqual(slotNumbers({ number: "any" }, N("durys")), ["pl"]);
  assert.deepEqual(slotNumbers({ number: "daug" }, { ...N("knyga"), countable: false }), ["sg"]);
});
test("tasks respect case and number filters", () => {
  const s = { ...DEF, cases: ["K"], number: "pl" };
  for (const spec of makeBatch(D, s, 20, mulberry32(3)))
    for (const slot of spec.blanks) {
      assert.equal(T(spec.templateId).slots[slot].case, "K");
      assert.equal(spec.fills[slot].number, "pl");
    }
});
test("no template fits → empty batch, terminates", () => {
  assert.deepEqual(makeBatch(D, { ...DEF, cases: ["Vt"], number: "pl" }, 10, mulberry32(1)), []);
});
test("irregular hidden by default everywhere", () => {
  for (const spec of makeBatch(D, DEF, 20, mulberry32(5)))
    for (const f of Object.values(spec.fills)) assert.notEqual(f.nounId, "n_duktė");
});
test("distinct words in one sentence", () => {
  for (let seed = 1; seed <= 30; seed++) {
    const spec = makeTask(T("einu_su"), "noun", D, DEF, mulberry32(seed));
    if (spec) assert.notEqual(spec.fills.a.nounId, spec.fills.b.nounId);
  }
});
test("combo gender comes from noun", () => {
  const t = resolve({ key: "k", templateId: "miega", kind: "combo", blanks: ["a"],
                      fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  assert.equal(t.hints[0].base, "geras dėdė");
  assert.equal(t.primaryFull, "geras dėdė");
});
test("two blanks: tokens, hints, primaryFull", () => {
  const t = resolve({ key: "k", templateId: "padejau_ant", kind: "noun", blanks: ["a", "b"],
                      fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } }, D);
  assert.deepEqual(t.tokens, ["Padėjau ", { blank: 0 }, " ant ", { blank: 1 }, "."]);
  assert.equal(t.primaryFull, "knygą … stalo");
  assert.equal(t.ru, "Я положил (книга) на (стол).");
  assert.deepEqual(t.rules, ["padėti ką? → Galininkas", "ant + Kilmininkas — на чём?"]);
});
test("choices: one correct, unique, syncretism safe", () => {
  const specs = [
    { templateId: "tarp", kind: "noun", blanks: ["a"], fills: { a: { nounId: "n_medis", number: "pl" } } },
    { templateId: "miega", kind: "combo", blanks: ["a"], fills: { a: { nounId: "n_mama", number: "sg", adjId: "a_geras" } } },
    { templateId: "padejau_ant", kind: "noun", blanks: ["a","b"],
      fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } },
  ];
  for (const sp of specs) for (let seed = 1; seed <= 40; seed++) {
    const t = resolve({ key: "k", ...sp }, D), ch = makeChoices(t, D, mulberry32(seed));
    assert.equal(ch.filter(c => isAccepted(c, t.acceptedFull)).length, 1);
    assert.equal(new Set(ch.map(normalize)).size, ch.length);
    assert.ok(ch.length >= 3);
  }
});
test("two-blank choices include a one-wrong-word option", () => {
  const t = resolve({ key: "k", templateId: "padejau_ant", kind: "noun", blanks: ["a","b"],
    fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } }, D);
  const ch = makeChoices(t, D, mulberry32(7));
  assert.ok(ch.some(c => c.startsWith("knygą … ") && c !== "knygą … stalo"
                      || c.endsWith(" … stalo") && c !== "knygą … stalo"));
});
test("checkAnswer per part", () => {
  const t = resolve({ key: "k", templateId: "padejau_ant", kind: "noun", blanks: ["a","b"],
    fills: { a: { nounId: "n_knyga", number: "sg" }, b: { nounId: "n_stalas", number: "sg" } } }, D);
  assert.deepEqual(checkAnswer(t, { mode: "ending", values: ["gą", "lo"] }), { correct: true, partsCorrect: [true, true] });
  assert.deepEqual(checkAnswer(t, { mode: "choice", value: "knygą … stalą" }), { correct: false, partsCorrect: [true, false] });
});
```

(`N(lemma)` — запись сущ. из `D` по лемме; префиксы `knyg`/`sta` берутся из данных — если `stem_prefix` окажется
другим, тест подставляет окончания от фактического префикса.)

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3: Реализовать `rng.js`, `fill.js`, `tasks.js`.**
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat(app): template filling, tasks, choices, answer check"`.

---

### Task 8: Сессия порции и настройки (JS)

**Files:**
- Create: `public/js/session.js`, `public/js/storage.js`
- Test: `tests/session.test.js`, `tests/storage.test.js`

**Interfaces:**
- Consumes: `Task`, `checkAnswer`, `Spec` (Task 7).
- Produces:
  - `session.js`: `createSession(tasks: Task[]): Session`; `answerCurrent(session, response) -> Result | null`,
    `Result = {correct, partsCorrect, given: string}` (повторный ответ на то же задание → `null`, ничего не меняет;
    `given` — выбранная строка в режиме выбора, `prefix + ввод` частей через пробел в режиме окончаний); `next(session): boolean` (false — порция кончилась);
    `summary(session): {score: number, total: number, mistakes: {sentence: string, given: string, expected: string}[]}`
    (`sentence` — `tokens` с `___` на месте пропусков; `given`/`expected` — слова пропусков через `" … "`);
    `mistakeSpecs(session): Spec[]`.
  - `storage.js`: `DEFAULT_SETTINGS` (как `DEF` в Task 7); `loadSettings(store = localStorage): Settings` —
    битый JSON или недопустимые значения (неизвестный падеж, `size` вне 10/15/20, пустой `kinds`) заменяются
    значениями по умолчанию по-полево (в том числе старые `kinds: ["adj"]` → по умолчанию, не-boolean флажки); `saveSettings(settings, store = localStorage)`; ключ `"lt-endings:settings"`.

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
  // TG = resolve(шаблон "pas", combo: mama + geras, G ед.) — части "gerą" (prefix "ger"), "mamą"
  const s = createSession([TG]);
  answerCurrent(s, { mode: "ending", values: ["a", TG.parts[1].primary.slice(TG.parts[1].prefix.length)] });
  assert.deepEqual(summary(s).mistakes,
    [{ sentence: "Einu pas ___ ___.", given: "gera mamą", expected: "gerą mamą" }]);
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

### Task 9: Интерфейс (настройки → задание → итог)

**Files:**
- Create: `public/index.html`, `public/style.css`, `public/js/app.js`

**Interfaces:**
- Consumes: всё из Tasks 6–8; данные `data/nouns.json`, `data/adjectives.json`, `data/templates.json` (`fetch`,
  относительные пути).

Экраны (одна страница, секции переключаются):
- **Настройки** «Тренажёр окончаний»: «Что тренируем» — флажки «Существительные» / «Прил. + сущ.»; «Падежи» —
  6 флажков + «все»; «Число» — ед. / мн. / оба; «Ответ» — Выбор / Ввод окончания; «Заданий» — 10/15/20; флажки
  «Исключения и нерегулярные», «Показывать падеж», «Показывать перевод сразу»; кнопка «Начать» (сохраняет
  настройки; при первом запуске вызывает `navigator.storage.persist()`). Пустой `makeBatch` → текст «Под эти
  настройки нет заданий — расширьте падежи, число или части речи.» вместо старта.
- **Задание:**
  ```
   3 / 10
   Padėjau ___¹ ant ___² .
   ¹ knyga · ед. ч.          ² stalas · ед. ч.        ← с «Показывать падеж»: «stalas · Kilmininkas · ед. ч.»
   [Перевод]                                           ← по нажатию / сразу: «Я положил (книга) на (стол).»
  ```
  Предложение из `tokens`, первая видимая буква заглавная; пропуск — `___` с номером (номер только при двух
  пропусках). Выбор — кнопки вариантов во всю ширину. Ввод — по строке на каждое слово из `parts`: номер пропуска,
  `prefix` + поле (`autocapitalize="off" autocomplete="off" autocorrect="off" spellcheck="false" lang="lt"`); панель
  `ą č ę ė į š ų ū ž` (обработчик на `pointerdown` с `preventDefault`, вставка через `insertAt` в последнее
  активное поле); кнопка «Проверить» (и Enter).
- **Обратная связь:** «Верно» (зелёный) / «Неверно» (красный); при ошибке — предложение с правильными словами,
  окончания в `<mark>` (`splitEnding` по `prefix`), под ним `rules` неверных пропусков; кнопка «Дальше». Кнопки
  ответа после ответа неактивны.
- **Итог:** `8 / 10`; ошибки «предложение с ___ — ваш ответ → правильный»; «Повторить ошибки» (скрыта, если ошибок
  нет), «Новая порция», «Настройки».
- Подвал на всех экранах: строка атрибуции (Global Constraints).

- [ ] **Step 1: Сверстать и подключить** (`<script type="module" src="js/app.js">`), без новой логики — только
  вызовы функций Tasks 6–8.
- [ ] **Step 2: Проверка в браузере ПК.** `cd public && ../.venv/bin/python -m http.server 8000`, открыть
  `http://localhost:8000/` в Chrome с эмуляцией телефона (DevTools → Device toolbar, 360×800).
  Expected: порция «Существительные» в режиме выбора (встречаются задания с двумя пропусками); порция
  «Прил. + сущ.» в режиме ввода (два поля); «Перевод» показывает перевод, флажки «Показывать падеж» / «перевод
  сразу» работают; ошибка показывает подсвеченные окончания и правило места; «Повторить ошибки» даёт порцию только из ошибок; настройки переживают перезагрузку; тёмная тема при
  тёмной системной; если снять все падежи или все части речи, «Начать» показывает сообщение о пустой выборке
  (на данных среза другие комбинации фильтров пустыми не бывают; случай пустого пула покрыт тестом Task 7).
  В консоли нет ошибок.
- [ ] **Step 3:** `npm test` → PASS (логика не сломана).
- [ ] **Step 4: Commit** — `git commit -m "feat(app): settings, task and summary screens"`.

---

### Task 10: Русский перевод с согласованием

**Files:**
- Create: `tools/russian.py`, `tools/tests/test_russian.py`
- Modify: `requirements-dev.txt` (+ `pymorphy3`), `README.md` (команда установки), `data-src/overrides.yaml`,
  `data-src/templates.yaml` (только поле `ru`), `tools/templates.py`, `tools/build_data.py`, `public/js/tasks.js`,
  `tests/tasks.test.js`, `tools/tests/test_templates.py`
- Пересобрать: `public/data/*.json`, `report.md`

**Interfaces:**
- Consumes: записи сущ./прил. (Task 4), шаблоны (Task 5), `resolve` (Task 7: `Task.ru`).
- Produces (`tools/russian.py`):
  - `RU_CASES = ("им","род","дат","вин","тв","пр","мест")` — `мест`: второй предложный (pymorphy3 `loc2`:
    «в лесу»), если у слова его нет — обычный `пр` («в парке»).
  - `ru_lemma(ru: str) -> str` — первое значение: убрать `(…)`, взять часть до первой `,` или `;`, `strip`.
  - `noun_ru(word: str) -> dict` → `{"ru_forms": {"sg": {case: str}, "pl": {…}}, "ru_gender": "m"|"f"|"n",
    "ru_animate": bool, "problems": [str]}` по всем `RU_CASES`. Разбор: среди разборов pymorphy3 с `NOUN` и
    `nomn` и `normal_form == word` — с наибольшим `score`; другие такие разборы с иным родом/одушевлённостью →
    строка в `problems` («неоднозначно, выбран …»); нет такого разбора → `problems` «не разобрано», все формы =
    `word`; нет мн. ч. (Sgtm) → `pl` = `sg` + запись в `problems`. Общий род (`ms-f`, «коллега») → `m`.
  - `adj_ru(word: str) -> dict` → `{"ru_forms": {"m"|"f"|"n"|"pl": {"им","род","дат","вин_од","вин_неод","тв",
    "пр"}}, "problems": [str]}`; разбор `ADJF` или `PRTF` («уставший»); у `f`/`n` `вин_од == вин_неод` по форме
    pymorphy3. Для места с падежом `мест` прилагательное берёт `пр`.
  - `render_ru(template: dict, fills: dict) -> str` — `fills = {slot: {"noun": noun_record, "number": "sg"|"pl",
    "adj": adj_record | None}}`; правила ниже. Это же правило повторяет JS (`tasks.js`) один в один.
- Новые поля JSON. Сущ.: `ru_forms`, `ru_gender`, `ru_animate`, `ru_number` (`"sg"|"pl"|null` из
  `overrides.ru_number`), `ru_na` (bool, лемма в `overrides.ru_na`). Прил.: `ru_forms`. Поле `ru` остаётся
  (исходный перевод из списка).
- `tools/templates.py`: `validate_templates` дополнительно проверяет `ru` (ниже); `sample_fills(template, nouns,
  rng, n=3) -> list[dict]` (формат `fills` без `adj`), `sample_sentences` строится на нём (поведение прежнее).

**Синтаксис `ru` шаблона и сборка (`render_ru` / JS):**
- `{a:вин}` → `(` + форма слова места `a` в этом падеже и числе + `)`. Число в переводе = `noun.ru_number` или,
  если `null`, число места. Сочетание: `(<прил.> <сущ.>)` — прил. в форме по русскому роду сущ. (мн. ч. → `pl`),
  в винительном — `вин_од`, если `noun.ru_animate`, иначе `вин_неод`; падеж `мест` у прил. → `пр`.
- `{спит|спят:a}` → первый вариант, если русское число места `a` — ед., иначе второй.
- `{в|на@a}` → второй вариант, если `noun.ru_na`, иначе первый (предлог зависит от слова: «на кухню», «на
  концерт», «из|с»).
- Первая буква предложения — заглавная, в том числе внутри скобки: «(Кошки) спят.».
- Проверка в `validate_templates`: у каждого места ровно одно `{x:падеж}` в `ru` с падежом из `RU_CASES`;
  `{…|…:x}` и `{…|…@x}` ссылаются на существующие места и имеют ровно два варианта; иначе — проблема с токеном
  `ru` в тексте.

**`ru` шаблонов** (заменить поле `ru` в `data-src/templates.yaml`, остальное не трогать):

| id | ru |
|---|---|
| miega | `{a:им} {спит\|спят:a}.` |
| daug | `Там много {a:род}.` |
| padejau_ant | `Я положил {a:вин} на {b:вин}.` |
| po_k | `После {a:род} иду домой.` |
| uz_k | `Сад находится за {a:тв}.` |
| tarp | `Дом стоит между {a:тв}.` |
| is | `Я вернулся {из\|с@a} {a:род}.` |
| padekojau | `Я поблагодарил {a:вин}.` |
| ruosiuosi | `Я готовлюсь к {a:дат}.` |
| pas | `Иду к {a:дат}.` |
| i | `Иду {в\|на@a} {a:вин}.` |
| po_g | `Мы гуляли по {a:дат}.` |
| uz_g | `Спасибо за {a:вин}.` |
| pro | `Смотрю через {a:вин}.` |
| per | `В течение {a:род} шёл дождь.` |
| skauda | `У меня {болит\|болят:a} {a:им}.` |
| miega_po | `{a:им} {спит\|спят:a} под {b:тв}.` |
| einu_su | `Иду {в\|на@a} {a:вин} с {b:тв}.` |
| vaziuoju | `Еду на {a:пр}.` |
| esu | `Я {в\|на@a} {a:мест}.` |
| zaidzia | `Дети играют {в\|на@a} {a:мест}.` |

(В YAML `|` внутри строки в кавычках — обычный символ; в таблице он экранирован только для Markdown.)

`overrides.yaml` — добавить:

```yaml
ru_number: {durys: sg}          # литовские pluralia tantum со значением ед. ч.
ru_na: [virtuvė, koncertas, pamoka]   # «на кухню / на концерт / на урок», «с кухни»
ru_forms: {}                    # ручная замена форм: лемма → частичный ru_forms, поверх pymorphy3
```

- [ ] **Step 0: Зависимость.** Добавить `pymorphy3` в `requirements-dev.txt`, команду в README. Проверить
  `.venv/bin/python -c "import pymorphy3"`. Не установлен → статус BLOCKED: устанавливает пользователь командой
  `.venv/bin/pip install --isolated --index-url https://pypi.org/simple/ -r requirements-dev.txt`.
- [ ] **Step 1: Падающие тесты (Python)**

```python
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

def test_adj_ru_forms():
    f = adj_ru("красивый")["ru_forms"]
    assert f["f"]["вин_неод"] == "красивую" and f["m"]["вин_од"] == "красивого"
    assert f["m"]["вин_неод"] == "красивый" and f["pl"]["тв"] == "красивыми"
    assert adj_ru("уставший")["ru_forms"]["f"]["им"] == "уставшая"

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

def test_validate_ru_syntax():
    bad = {**T("miega"), "ru": "{a:вн} {спит|спят:b}."}
    problems = " ".join(validate_templates([bad], NOUNS))
    assert "ru" in problems and "вн" in problems and ":b" in problems
```

(`T(id)` — шаблон из YAML; `fill(lemma, number, adj=None)` — `{"noun": запись, "number": …, "adj": запись или
None}` из `public/data/*.json` после пересборки.)

- [ ] **Step 2:** `.venv/bin/python -m pytest tools/tests/test_russian.py -q` → FAIL.
- [ ] **Step 3: Реализовать** `tools/russian.py`; в `build_data.py` — поля `ru_*` в записях (`ru_lemma(row.ru)`
  → `noun_ru`/`adj_ru`, поверх — `overrides.ru_forms`), раздел отчёта «Русские формы» (все `problems` по
  словам или «нет»), у каждого примера шаблона строка перевода `render_ru` (формат: `- Padėjau knygą ant
  stalo. — Я положил (книгу) на (стол).`); в `templates.py` — проверка `ru` и `sample_fills`; `templates.yaml` и
  `overrides.yaml` — как выше.
- [ ] **Step 4:** `.venv/bin/python -m pytest -q` → PASS; пересобрать данные (команда Task 4 Step 6 с
  `--hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT`). Expected: ошибок нет; раздел «Русские формы»
  прочитан, каждая строка разобрана в отчёте ниже маркера ручных пометок («верно» / «исправлено в overrides»).
- [ ] **Step 5: JS.** Падающие тесты в `tests/tasks.test.js`, затем `resolve` строит `Task.ru` по тем же
  правилам (формы из JSON, без морфологии в приложении):

```js
test("ru: agreement and number", () => {
  const ru = (templateId, fills, kind = "noun") =>
    resolve({ key: "k", templateId, kind, blanks: Object.keys(fills), fills }, D).ru;
  assert.equal(ru("po_g", { a: { nounId: "n_miškas", number: "sg" } }), "Мы гуляли по (лесу).");
  assert.equal(ru("miega", { a: { nounId: "n_katė", number: "pl" } }), "(Кошки) спят.");
  assert.equal(ru("i", { a: { nounId: "n_koncertas", number: "sg" } }), "Иду на (концерт).");
  assert.equal(ru("pro", { a: { nounId: "n_durys", number: "pl" } }), "Смотрю через (дверь).");
  const spec = { key: "k", templateId: "padejau_ant", kind: "combo", blanks: ["a"],
    fills: { a: { nounId: "n_knyga", number: "sg", adjId: "a_gražus" }, b: { nounId: "n_lova", number: "sg" } } };
  assert.equal(resolve(spec, D).ru, "Я положил (красивую книгу) на (кровать).");
});
```

  Старый тест «(хороший + дядя) спит.» заменить на «(Хороший дядя) спит.».
- [ ] **Step 6:** `npm test` → PASS; `.venv/bin/python -m pytest -q` → PASS.
- [ ] **Step 7: Commit** — `git add -A && git commit -m "feat: Russian translation with case/number/gender agreement"`.
- [ ] **Step 8: Контрольная точка пользователя.** Исполнитель останавливается; контроллер показывает
  пользователю переводы примеров из `report.md` и раздел «Русские формы». Правки — через `ru` шаблона или
  `overrides.yaml`, пересборка, новый коммит.

---

### Task 11: PWA — манифест, service worker, иконки

**Files:**
- Create: `public/manifest.json`, `public/sw.js`, `public/icons/icon-192.png`, `icon-512.png`
- Modify: `public/index.html` (ссылка на манифест, `theme-color`, регистрация `sw.js`)

Требования: манифест — `name` «Тренажёр окончаний», `short_name` «Galūnės», `start_url: "./"`, `scope: "./"`,
`display: "standalone"`, иконки 192 и 512 PNG (`purpose: "any maskable"`). Service worker — стратегия
**«сначала сеть, при неудаче — кэш»** для всех запросов своего origin, с предзагрузкой при `install` всех файлов
`public/` (список в `sw.js`); новая версия видна при следующей загрузке онлайн без ручного повышения версии.
Иконки — исполнитель рисует сам (п. 6.3), например, скриптом на Python без зависимостей.

- [ ] **Step 1: Реализовать.**
- [ ] **Step 2: Проверка в Chrome ПК** (`http.server` как в Task 9): DevTools → Application → Manifest без ошибок,
  «Installable»; Service Workers — активен; Network → Offline + перезагрузка → приложение и данные загружаются,
  порция проходится. Снять Offline, изменить текст в `index.html`, перезагрузить → видна новая версия.
- [ ] **Step 3: Commit** — `git commit -m "feat(app): PWA manifest, service worker, icons"`.

---

### Task 12: Публикация на GitHub Pages

**Files:**
- Create: `.github/workflows/pages.yml`

`pages.yml`: на `push` в `main` и `workflow_dispatch`; job `test` — `actions/setup-node` (24) +
`npm test` в корне репозитория; job `deploy` (needs `test`) — `actions/configure-pages`, `actions/upload-pages-artifact`
с `path: public`, `actions/deploy-pages`; `permissions: pages: write, id-token: write, contents: read`;
`environment: github-pages`.

- [ ] **Step 1: Убедиться, что активен личный аккаунт:** `gh auth status` → активный `Nadir69`. Иначе
  `gh auth switch --user Nadir69`. `git log --format='%ae' | sort -u` → только noreply-адрес Nadir69.
- [ ] **Step 0: Контрольные точки Task 5 и Task 10 пройдены:** в ledger есть записи, что пользователь одобрил
  примеры предложений и их переводы из `report.md`. Нет записи — стоп.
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
`https://nadir69.github.io/lt-endings/data/nouns.json` и `…/data/templates.json`
Expected: три раза `200`. Открыть адрес в Chrome ПК: порция проходится; Lighthouse/Manifest — «Installable».
- [ ] **Step 5: README и push.** Дописать в `README.md` раздел «Публикация»: перед `git push` —
  `gh auth switch --user Nadir69`, после — `gh auth switch --user <аккаунт>`. Затем
  `git commit -am "docs: publishing notes" && git push`.
- [ ] **Step 6: Вернуть аккаунт:** `gh auth switch --user <аккаунт>`; `gh auth status` → активный аккаунт.

---

### Task 13: Проверка на телефоне (R4 + R5) и правки документа

Действия пользователя по списку; исполнитель готовит список, собирает ответы и вносит их в проектный документ.

- [ ] **Step 1: Передать пользователю чек-лист** (Android, Chrome):
  1. Открыть `https://nadir69.github.io/lt-endings/`, «Добавить на главный экран» / «Установить» — запускается как
     приложение без адресной строки.
  2. Режим полёта → открыть с главного экрана → порция проходится.
  3. Режим ввода: литовская раскладка (если есть) и панель диакритики; кнопка панели не закрывает клавиатуру и
     вставляет букву у курсора; автозаглавная буква не ломает проверку.
  4. Пройти 3–5 порций разных настроек («Существительные», «Прил. + сущ.»; выбор и ввод; с «Показывать падеж» и
     без; кнопка «Перевод»). Сколько длится порция из 10? Попадались ли странные предложения — какие?
  5. Что неудобно, что хочется поменять (размеры, порядок, тексты).
- [ ] **Step 2: Внести результаты** в `docs/plans/2026-12-09-declension-trainer-design.md`: в п. 7 отметить R4/R5
  выполненными с датой и итогом; ограничения PWA и правки UX — новым подразделом п. 7.2; правки требований — в
  соответствующие FR. Если PWA не подходит — записать решение о варианте B и остановиться.
- [ ] **Step 3: Commit + push** (под Nadir69, затем вернуть аккаунт):
  `git commit -am "docs: stage 1 phone check results" && git push`.

---

## Черновик: раздел «Справка» (не выполнять)

> Статус: черновик пользователя (2026-12-10), не задача. Не исполнять и не включать в этап 1, пока пользователь не
> попросит. Уточняет FR-7 (таблица окончаний); до утверждения нужны проектный документ и задача.

**Что решено пользователем:**
- Раздел называется «Справка».
- Для каждого падежа — строки в формате `Vns. <падеж>.` (ед. ч.), затем `Dgs. <падеж>.` (мн. ч.); падежи по
  порядку V, K, N, G, Į, Vt, Š (K — Kilmininkas, родительный; G — Galininkas, винительный).
- В строке у каждого окончания — слово-образец его типа склонения (вариант 2 из трёх показанных):

```
V — Vardininkas (kas?)
Vns. V.  vyras → -as · brolis → -is · mokinys → -ys · vaisius → -ius · sūnus → -us
         akmuo → -uo · mama → -a · mergaitė → -ė · naktis → -is · duktė → -ė
Dgs. V.  vyras → -ai · brolis → -iai · … · duktė → -erys

K — Kilmininkas (ko?)
Vns. K.  vyras → -o · …
```

**Предложения проектировщика (пользователь не утверждал):**
- Открывается кнопкой «Справка» на экране настроек и ссылкой из задания после ответа — сразу на нужном падеже.
- Две части: «Существительные» (9 типов, приложение A проектного документа) и «Прилагательные» (образцы по родам:
  geras / gera, medinis / medinė, gražus / graži, pavargęs / pavargusi; приложение B).
- Окончания — из таблиц LINKSNIAI в проектном документе; под таблицей короткие исключения из п. 2.3 (например,
  didelis → Dgs. V. dideli).
- Работает офлайн, как всё приложение.

**Открыто:** когда делать (до или после публикации — пользователь отложил решение).
