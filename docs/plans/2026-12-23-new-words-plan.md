# Новые слова в тренажёре — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** новые существительные, прилагательные и несколько стран из `../wordlists` появляются в заданиях тренажёра с
верными формами и только в естественных сочетаниях.

**Architecture:** две публикации. Первая: существительные и страны проходят прежние «ворота естественности» по
предложениям. Вторая: пары с прилагательными не перебираются, а подбираются и хранятся отдельно (`data-src/picked/`);
сборщик добавляет их к `ok`.

**Tech Stack:** Python 3.11 (`.venv`), PyYAML, pymorphy3, hunspell; PWA на чистом JS, `node --test`.

**Spec:** `docs/plans/2026-12-23-new-words-design.md` (механизм естественности — `2026-12-18-stage2-design.md`, п. 4)

## Global Constraints

- В данные попадают только подтверждённые формы: Викисловарь, или по образцу + ispell-lt без замечаний, или вручную
  со ссылкой на второй источник. Неподтверждённое слово остаётся в «Отложены».
- В задание попадает только пара из `ok` или `picked`.
- Формы старых слов и их одобренные пары не меняются (проверка — `tools/compare_data.py`).
- Новых предложений, кроме «Važiuoju į {a}.», нет. Городов и остальных стран нет. Новых зависимостей нет.
- *meniu, metro, taksi, giminės* остаются отложенными.
- **Push в `main` публикует сайт.** Никаких push до «да» пользователя в задачах 7 и 10; push делает контроллер.
- Имя рабочего аккаунта в отслеживаемые файлы не писать. Автор коммитов — как в `git log -1`; последняя строка
  сообщения — `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- `BUILD DIR` ниже означает (≈ 2 с, рабочие файлы не меняет):
  `.venv/bin/python tools/build_data.py --all --hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT --out DIR --report DIR/report.md`
- `TESTS` ниже означает `.venv/bin/python -m pytest -q` (≈ 15 с) и `npm test` (≈ 30 с), запущенные одновременно.
  Исходно: 235 и 171.
- Независимые порции (задачи 6 и 9) идут параллельно, у каждой — свой файл решений и своя временная папка.

## Review Focus

1. Подобранная пара противоречит прежнему `no` / `doubt` → сборка падает с названием пары, а не молча
   одобряет (задача 8).
2. Пользователь переименовал или удалил слово в `15_countries.md` → понятная ошибка с этим словом (задача 3).
3. Страна в таблице ошибки показывает мн. ч. или строчную «германию» → `sg_only` и прописная буква (задача 3).
4. После пересборки у старого слова пропала одобренная пара или изменилась форма → `compare_data.py` её
   называет (задача 2).
5. Прилагательное с тегом `any` встаёт рядом со страной («gera Vokietija») → страна в `exclude`
   каждого такого прилагательного (задача 3).

---

### Task 1: Зафиксировать начатую работу

**Files:** только уже изменённые файлы рабочей копии (`git status`).

- [ ] **Step 1:** `TESTS` → PASS (235 / 171). `git diff --stat` — ровно 10 файлов из п. 2 проекта; если есть другие,
  остановиться и спросить.
- [ ] **Step 2: commit** `data: alergiškas needs its own sentences` — `data-src/naturalness/a7.yaml`,
  `public/data/adjectives.json`, `public/sw.js`, `report.md`, `tools/tests/test_naturalness.py`.
- [ ] **Step 3: commit** `data: sync the A2 word lists` — остальные пять файлов `data-src/`.
- [ ] **Step 4:** `git switch -c new-words`; сохранить исходные данные для сравнения:
  `mkdir -p .superpowers/new-words && cp -R public/data .superpowers/new-words/base-data` (папка локальная, не в git).

### Task 2: Инструменты проверки

**Files:**
- Create: `tools/compare_data.py`, `tools/tests/test_compare_data.py`
- Modify: `tools/review_dump.py`, `tools/tests/test_naturalness.py`

**Interfaces:**
- Produces:
  - `compare(old: dict, new: dict) -> list[str]`, где словари — `{"nouns": [...], "adjectives": [...], "templates": [...]}`;
    CLI `tools/compare_data.py OLD_DIR NEW_DIR` печатает строки и завершается с кодом 1, если они есть;
  - `review_dump.py --lemmas FILE` (лемма на строку; работает с `--approved` и без): в шаблонах — только слова
    из файла, в `adjectives.md` — пары, где сущ. **или** `lemma_m` прилагательного в файле.

- [ ] **Step 1: тесты.** `test_compare_data.py`, на данных из двух слов и одного шаблона:
  - одинаковые данные → `[]`; новое слово и новая одобренная пара → `[]`;
  - изменённая форма старого слова → строка с леммой и ячейкой;
  - слово исчезло; пара исчезла из `approved` или сузились `numbers`; `exclude` прилагательного пополнился
    **старым** сущ.; шаблон исчез → по строке на каждое, с леммой и id.
  `test_naturalness.py`: `test_review_dump_lemmas` — с файлом из одной леммы `mergaitė` в `miega.md` есть только она,
  в `adjectives.md` нет пар без неё.
- [ ] **Step 2:** `pytest -q tools/tests/test_compare_data.py tools/tests/test_naturalness.py` → FAIL.
- [ ] **Step 3:** реализовать. **Step 4:** `TESTS` → PASS; `BUILD T`, затем
  `compare_data.py .superpowers/new-words/base-data T` → пусто.
- [ ] **Step 5: commit** `tools: data comparison, review dump by lemma`.

### Task 3: Страны и жители

**Files:**
- Create: `data-src/countries.txt`, `tools/tests/fixtures/kaikki-countries.jsonl`
- Modify: `tools/wordlists.py`, `tools/build_data.py`, `tools/russian.py`, `tools/templates.py` (`CLASSES`),
  `data-src/templates.yaml`, `data-src/overrides.yaml`, `data-src/naturalness/t5.yaml`, `data-src/kaikki-subset.jsonl`
- Test: `tools/tests/test_wordlists.py`, `test_build.py`, `test_russian.py`, `tests/paradigm.test.js`

**Interfaces:**
- Produces:
  - `parse_countries(path, picked: list[str]) -> list[NounRow]` — порядок файла; раздел «Страны» → topic `countries`,
    «Жители» → `people`; леммы нет в этих разделах → `ValueError` с ней;
  - `15_countries.md` входит в `WORDLIST_FILES`; `main()` добавляет эти строки к `nouns` до `check_duplicates`;
  - `TOPIC_SEM["countries"] = ["country"]`; класс `country` в `CLASSES`;
  - `rule_candidate` для topic `countries` отдаёт результат только с `sg` и `number="sg_only"`;
  - `noun_ru`: слово перевода с прописной буквы сохраняет её во всех формах.

`data-src/countries.txt`: Lietuva, Vokietija, Prancūzija, Ispanija, Ukraina, Japonija, vokietis, vokietė, prancūzas,
prancūzė, ispanas, ispanė, ukrainietis, ukrainietė.

Шаблоны: в `is` и `esu` добавить `country` к `sem`; новый —
```yaml
- {id: vaziuoju_i, lt: "Važiuoju į {a}.", ru: "Еду {в|на@a} {a:вин}.",
   slots: {a: {case: G, sem: [country], number: sg, rule: "į (Ką?) + Galininkas — куда?"}}}
```

- [ ] **Step 1: тесты.**
  - `test_parse_countries`: из настоящего файла — 14 строк, `Lietuva` → `countries`, `vokietė` → `people`; города нет;
    `picked=["Atlantida"]` → `ValueError` с `Atlantida`.
  - `test_country_forms`: у всех шести `number == "sg_only"`, ключа `pl` в `forms` нет; Lietuva:
    `K Lietuvos, N Lietuvai, G Lietuvą, Į Lietuva, Vt Lietuvoje`; остальные пять совпадают с `noun_forms` записей
    фикстуры (копия строк `pos: name` из `.cache/kaikki-lt.jsonl`), без Š.
  - `test_ru_keeps_capital`: `noun_ru("Германия")["ru_forms"]["sg"]` — `род Германии, вин Германию, мест Германии`;
    `noun_ru("ночь")` не изменился.
  - `test_ispane_is_animate`: `ispanė` → `ru_animate is True`, вин. мн. «испанок».
  - `test_countries_never_take_adjectives`: у каждого прилагательного с тегом `any` или `country` все шесть стран в `exclude`.
  - `paradigm.test.js`: у записи с `sg_only` в таблице нет столбца мн. ч. (если такой тест уже есть — добавить в него страну).
- [ ] **Step 2:** эти тесты → FAIL. **Step 3:** реализовать; `ru_animate: {ispanė: true}`.
- [ ] **Step 4:** обновить выборку Викисловаря: `tools/kaikki.py --full .cache/kaikki-lt.jsonl --only <леммы 01 + 02 + жители>
  --out data-src/kaikki-subset.jsonl`; `git diff --stat` — строки только добавлены.
- [ ] **Step 5:** решения для стран в `t5.yaml`: все шесть — `ok` в `vaziuoju_i`, `is`, `esu`.
- [ ] **Step 6:** `TESTS` → PASS; `BUILD T`: примеры `vaziuoju_i` в отчёте вида «Važiuoju į Vokietiją. — Еду в (Германию).»;
  `compare_data.py` → пусто. Если прописная буква изменила перевод старого слова — это не форма, но перечислить
  такие слова в отчёте задачи.
- [ ] **Step 7: commit** `countries and residents: a short picked list, "Važiuoju į …"`.

### Task 4: Отложенные слова

**Files:** Modify `data-src/manual_forms.yaml`, `data-src/overrides.yaml`; Test `tools/tests/test_manual_forms.py`

- [ ] **Step 1:** найти второй источник с **полной** парадигмой для каждого: alergologas, alergologė, dermatologė,
  žvejys, kirpčiukai, kivis, manai, kečupas, pakelis, obelis, ežiuolė, rogutės, jaunasis, jaunoji, dantistė, pačiūžos,
  kumpas, apsvaigęs. Источники — как в 2a: ВДУ (kalbu.vdu.lt), ekalba.lt, Викисловарь на других языках. *žvejys* и
  *obelis* есть в выгрузке, но их таблица не разобрана — брать её за первый источник.
- [ ] **Step 2:** подтверждённые — записью в `manual_forms.yaml` (`source` — ссылка; `irregular: true` для *jaunasis,
  jaunoji, apsvaigęs*, а также для слов, чьи окончания не из приложений A/B). Источники расходятся или парадигма
  неполная — слово остаётся отложенным.
- [ ] **Step 3: тест** `test_new_manual_words`: для каждой добавленной леммы — K ед. и K мн. из источника (например,
  *žvejys*: `žvejo`, `žvejų`).
- [ ] **Step 4:** `TESTS` → PASS; `BUILD T`: «Отложены» = 22 − число добавленных. Причины по оставшимся — в отчёт задачи.
- [ ] **Step 5: commit** `data: confirmed forms for deferred words`.

### Task 5: Разметка новых существительных

**Files:** Modify `data-src/overrides.yaml` (`sem`, `countable`, `ru_na`, `ru_number`, `ru_forms`, `ru_gender`, `ru_animate`)

- [ ] **Step 1:** явный `sem` каждому новому сущ. и жителю. Правила 2a: класс ставится, только если слово
  естественно хотя бы в одном предложении этого класса, иначе `[]`; `transport` — только средства передвижения;
  `body` — только части тела; `place` — без учреждений; `object` — то, что берут в руки. Людям — `person` плюс
  `man` / `woman`, как у прежних. Знаки зодиака, меры, отвлечённые слова, как правило, `[]`.
- [ ] **Step 2:** `countable: false` веществам и собирательным (*miltai* — нет, оно только мн. ч.); «на» — в `ru_na`;
  проверить раздел «Русские формы» отчёта по каждому новому слову и исправить неверное.
- [ ] **Step 3:** `BUILD T`: в разделе «Существительные без явного sem» нет новых слов; `compare_data.py` → пусто;
  `TESTS` → PASS. В отчёт задачи: число слов по классам, список слов с `[]`, спорные решения.
- [ ] **Step 4: commit** `data: classes and Russian fixes for the new nouns`.

### Task 6: Проверка существительных в предложениях

**Files:** Modify `data-src/naturalness/t1.yaml` … `t5.yaml`

- [ ] **Step 1:** `BUILD T`; `review_dump.py --data T --out .superpowers/new-words/review`.
- [ ] **Step 2:** пять исполнителей параллельно, по файлу `t1…t5` (шаблон принадлежит файлу, где он уже есть). Критерий и
  формат — `.superpowers/sdd/2026-12-18-stage2a-plan/task-6-batch-brief.md` (пути отчётов и временных папок — свои).
  Каждый кандидат — ровно в одном списке; прежние решения не трогать.
- [ ] **Step 3:** рецензент на порцию: все новые `ok` и 20 % `no`; спорит только по существу. Правки — исполнителю.
- [ ] **Step 4:** `BUILD T`: «Шаблон × место: 0». Список новых лемм —
  `.superpowers/new-words/new-lemmas.txt` (есть в T, нет в `base-data`).
- [ ] **Step 5: независимая проверка:** `review_dump.py --approved --lemmas …/new-lemmas.txt --data T --out …/indep`. Свежий
  агент получает только эту выгрузку и критерий («обычный литовец мог бы так сказать; русский перевод верен»),
  без доступа к `data-src/naturalness*`. Согласны с замечанием → `no`; спорно → `doubt` с обеими позициями.
- [ ] **Step 6:** `BUILD T`, `compare_data.py` → пусто, `TESTS` → PASS. **Commit** `data: naturalness decisions for the new nouns`.

### Task 7: Публикация 1

- [ ] **Step 1:** сборка в `public/data` (та же команда без `--out` и `--report`); `sw.js` — `lt-endings-v6` (на сайте v5);
  `compare_data.py .superpowers/new-words/base-data public/data` → пусто; `TESTS` → PASS. **Commit** `data: build with the new nouns`.
- [ ] **Step 2: браузер** (headless Chrome по CDP, 380 и 320 px): по 10 заданий на тренировку — новые слова встречаются;
  «Važiuoju į…» принимает верный ответ; таблица ошибки у страны — только ед. ч.; консоль без ошибок.
- [ ] **Step 3: рецензия всей ветки** свежим агентом; замечания исправить.
- [ ] **Step 4: пользователю:** по 3 примера на предложение из новых слов (из `indep`), слова не в заданиях с причинами
  (отложены / нет подходящего предложения), число `doubt`. Вопрос: публикуем?
- [ ] **Step 5:** только после «да»: merge `new-words` в `main`, push способом из README («Публикация»), вернуть `gh` на
  прежний аккаунт; дождаться зелёного Pages и проверить, что сайт отдаёт v6.

### Task 8: Подобранные пары (код)

**Files:**
- Create: `data-src/picked/` (файлы — в задаче 9)
- Modify: `tools/naturalness.py`, `tools/build_data.py`, `tools/review_dump.py`; Test: `tools/tests/test_naturalness.py`

**Interfaces:**
- Produces: файлы `data-src/picked/*.yaml`:
  ```yaml
  nouns:                       # новое сущ. → lemma_m прилагательных
    obelis: [senas, didelis, gražus]
  adjectives:                  # новое прил. → леммы сущ.
    languotas: [kaklaraištis, skara]
  ```
  - `load_naturalness(path, dir_path=None, picked_dir=None)` → к результату ключ
    `"picked": {"nouns": {lemma: [lemma_m]}, "adjectives": {lemma_m: [lemma]}}` (пустые словари, если папки нет);
    слово-ключ в двух файлах → `ValueError`;
  - `gate_adjectives` (сигнатура прежняя): пара из `picked` считается `ok`; пара, где сущ. или прил. — ключ
    `picked`, не считается непроверенной. Пустой список допустим: «смотрели, пар нет»;
  - `validate_naturalness`: ошибки — неизвестное слово; пара не кандидат по тегам; пара стоит в `no` или `doubt`;
  - `build_data.py` и `review_dump.py` читают `data-src/picked` (папка `picked` рядом с файлом `--naturalness`).

- [ ] **Step 1: тесты** (на срезе, `NOUNS`):
  - `test_picked_pair_is_approved`: `picked.nouns = {mergaitė: [geras]}` → `mergaitė` нет в `exclude` у `a_geras`, есть у
    `a_didelis`, и её нет в непроверенных ни у кого; прочие сущ. остаются непроверенными;
  - `test_picked_adjective`: ключ-прилагательное → у него 0 непроверенных, в `exclude` все, кроме списка;
  - `test_picked_contradicts_decision`: пара в `no` → проблема, в тексте обе леммы; то же для `doubt`;
  - `test_picked_unknown_or_not_candidate`; `test_picked_key_in_two_files`;
  - `test_review_dump_approved_has_picked_pairs`.
- [ ] **Step 2:** → FAIL. **Step 3:** реализовать. **Step 4:** `TESTS` → PASS; `BUILD T` → `compare_data.py` с `public/data` пусто.
- [ ] **Step 5: commit** `generator: hand-picked adjective pairs`. Работа — в ветке `new-adjectives` от `main`.

### Task 9: Подбор прилагательных

**Files:** Create `data-src/picked/n1.yaml` … `n4.yaml`, `a1.yaml`, `a2.yaml`; Modify `data-src/overrides.yaml` (`adjective_tags`,
`adjective_numbers`, `ru_forms`)

- [ ] **Step 1 (один исполнитель):** `adjective_tags` новым прил. — классы, где есть естественные пары; без пар — без тегов.
  Проверить русские формы новых прил. (*liesas*, *sūdytas*, *riestas*: перевод из нескольких слов). Теги прежних
  прилагательных не менять.
- [ ] **Step 2 (шесть исполнителей параллельно):** `n1…n4` — новые сущ., которые есть хотя бы в одном `approved`, поровну:
  5–10 прежних прил. на слово; `a1`, `a2` — новые прил.: 5–15 сущ. из **всего** словаря. Правила:
  - берём то, что говорят обычно; сомнение — не берём, `doubt` не пополняем;
  - пара должна подходить всем предложениям, где есть это сущ. (*alergiškas draugas* — нет: «Einu į parką su…»);
  - естественно только в одном числе — не берём; русский перевод пары неверен — не берём;
  - пара уже в `no` / `doubt` или не кандидат по тегам — не берём.
  Меньше пяти и пустой список — нормально; ключ в файле обязателен для каждого слова порции.
  Страны, слова с пустым `sem` и новые сущ. вне предложений — в `n4` с пустым списком.
- [ ] **Step 3:** рецензент на порцию читает все пары. **Step 4:** `BUILD T`: непроверенных 0 и 0 (шаблоны и прилагательные);
  размер `adjectives.json` — в отчёт (было ≈ 0,6 МБ).
- [ ] **Step 5: независимая проверка**, как в задаче 6: `new-lemmas.txt` + новые `lemma_m`; здесь несогласие любой силы —
  пара убирается.
- [ ] **Step 6:** `compare_data.py public/data T` → пусто; `TESTS` → PASS. **Commit** `data: picked adjective pairs for the new words`.

### Task 10: Публикация 2

- [ ] **Step 1:** сборка в `public/data`, `sw.js` — `lt-endings-v7`, `compare_data.py` против данных публикации 1 → пусто, `TESTS` → PASS.
- [ ] **Step 2:** браузер, как в задаче 7: задания «прил. + сущ.» с новыми словами; первая загрузка на Fast 3G ≤ 5 с — иначе
  стоп и вопрос пользователю. **Step 3:** рецензия всей ветки.
- [ ] **Step 4: документы:** статус «реализовано» и итоговые числа — в проекте; `README.md`, «Списки слов»:
  `15_countries.md`, `countries.txt`, `picked/`. **Commit** `docs: new words done`.
- [ ] **Step 5: пользователю:** 30 случайных предложений «прил. + сущ.» с новыми словами и новые слова без пар. Вопрос: публикуем?
- [ ] **Step 6:** только после «да» — merge и push, как в задаче 7; сайт отдаёт v7.
