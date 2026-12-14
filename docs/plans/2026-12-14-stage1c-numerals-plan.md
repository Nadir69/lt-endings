# Этап 1c: числительные с существительными — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** новый вид задания «Числительное + сущ.»: в предложении выбираются (или вписываются) числительное и
существительное после него.

**Architecture:** формы числительных — вручную в `data-src/numerals.yaml`, сверены с Викисловарём; генератор
проверяет их и пишет `public/data/numerals.json`. Отдельные шаблоны с местом `numeral: true`. В приложении
правила числительного — чистые функции в новом `public/js/numerals.js`; `fill.js`/`tasks.js` строят задание
из них, остальное (списки, проверка, продолжение порции, таблица форм) — существующий механизм.

**Tech Stack:** vanilla JS ES-модули (Node 24 `node --test`), Python 3.11 генератор (pytest, PyYAML).

**Spec:** `docs/plans/2026-12-14-stage1c-numerals-design.md`

## Global Constraints

- Без npm-зависимостей и сборки; Python-зависимости — только закреплённые в `requirements-dev.txt`.
- Каждый файл `public/` — в `PRECACHE` `public/sw.js` (тест `tests/sw.test.js`).
- Числительные: 1–19, 20, 30 … 90, 100, 1000 и составные 21–99 (кроме круглых).
- Правила: 1, 21 … 91 → сущ. ед. ч. в падеже предложения; последняя цифра 2–9 (кроме 12–19) → мн. ч. в падеже
  предложения; 10–20, десятки, 100, 1000 → Kilmininkas мн. ч.; числительное — в роде сущ. и падеже предложения.
- В составном склоняется только последнее слово; десяток в составном печатается текстом (*dvidešimt*).
- Отдельные 10, 20 … 90: в V и G — *dešimt/dvidešimt*, в K N Į Vt — по образцу *dešimtis*.
- Подсказка: `22 + knyga`, при «Показывать падеж» — `· <падеж предложения>`; число (ед./мн.) не показывается.
- Пустой список: числительное — Vardininkas в роде сущ., сущ. — Vardininkas ед. ч.; «—», если это верный ответ.
- Списки — целые слова; у сущ. обязательно форма неверно применённого правила, если она не совпадает с верной.
- Русский перевод: число цифрами, `(22 книгами)`; форма сущ. — по правилам §5 спека.
- Только исчисляемые сущ. с обоими числами (`countable !== false`, `number: "both"`); без прилагательных.
- Фильтр числа на эти задания не действует; фильтр падежей — по падежу предложения.
- Тексты: флажок «Числительное + сущ.»; столбцы таблицы числительного «Vyr.» / «Mot.».
- Коммиты — от настроенного в репозитории автора, сообщение заканчивается строкой
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; без push.
- Экран 360 px, касание ≥ 48 px, тёмная тема.

## Review Focus

1. Подсказка задания с числительным не выдаёт число сущ. (нет «ед. ч.»/«мн. ч.») — тест в Task 4.
2. 10+ в предложении на Kilmininkas: неверный вариант «по ошибочному правилу» совпадает с верным — список всё
   равно 3–5 форм, ровно одна верная — сплошной тест в Task 4.
3. 11–19 — правило 10+, не «1»/«2–9»; по-русски 11–14 → род. мн. — тесты в Task 3.
4. Порция этапа 1b (без `num`) продолжается; порция с `num: 7.5` или `num: 0` отбрасывается — тест в Task 5.
5. Включено только «Числительное + сущ.» и падежи без шаблонов с числительным → сообщение о пустой выборке,
   без зависания — тест в Task 4.

---

### Task 1: Формы числительных в данных

**Files:**
- Create: `data-src/numerals.yaml`, `tools/numerals.py`, `tools/tests/test_numerals.py`
- Modify: `tools/build_data.py`, `public/sw.js`
- Generated: `public/data/numerals.json`, `report.md`

**Interfaces:**
- Produces: `public/data/numerals.json` — `{version: 1, built, items: [...]}`, элемент:
  `{id: "num_<value>", value, lemma, forms: {m: {V,K,N,G,Į,Vt}, f: {…}}, stem_prefix: {m, f}}`; клетка — строка
  или список вариантов (первый — основной). Значения: 1–19, 20, 30, …, 90, 100, 1000 (29 записей).
- Produces (Python): `load_numerals(path) -> list[dict]`, `numeral_prefix(forms: dict) -> str`,
  `validate_numerals(items) -> list[str]` в `tools/numerals.py`.

- [ ] **Step 1: Тесты** `tools/tests/test_numerals.py`:
  - `test_prefix_never_leaves_empty_ending`: `numeral_prefix` для форм *keturi* м. р. → `"ketur"`; для *du* м. р.
    → `"d"`; для *dvi* ж. р. → `"dv"`.
  - `test_validate_reports_missing_value_and_case`: набор без 1000 → проблема с «1000»; запись без `Vt` у `f` →
    проблема с id и падежом; пустая клетка → проблема.
  - `test_real_file_is_valid`: `validate_numerals(load_numerals("data-src/numerals.yaml")) == []`; у 22 нет записи
    (составные собираются в приложении); `forms.m.V` у 2 — `"du"`, `forms.f.V` — `"dvi"`; у 3 `forms.m.Vt`
    содержит `"trijuose"`, `forms.f.Vt` — `"trijose"`; у 20 `forms.m.G == "dvidešimt"`, `forms.m.K == "dvidešimties"`.
- [ ] **Step 2:** `.venv/bin/python -m pytest -q tools/tests/test_numerals.py` → FAIL (нет модуля).
- [ ] **Step 3: `data-src/numerals.yaml`** — 29 записей `{value, lemma, source, forms: {m, f}}` (для слов без рода
  `f` можно не писать — загрузчик копирует `m`). **Каждую** форму сверить с таблицей склонения
  en.wiktionary.org (при расхождении — LINKSNIAI в `~/Downloads/lit`, файл не копировать в репозиторий);
  `source` — URL страницы. Параллельные формы, которые даёт источник (например краткое *trim*), — списком.
  Отдельные 10, 20 … 90: V и G — несклоняемая форма; K N Į Vt — по образцу *dešimtis*; если источник
  допускает в косвенном падеже и несклоняемую — вторым вариантом.
- [ ] **Step 4: `tools/numerals.py`** — загрузка, `numeral_prefix` (общее начало всех форм рода, укороченное,
  пока хоть одна форма равна ему), `validate_numerals` (все 29 значений, 6 падежей × 2 рода, непустые клетки).
- [ ] **Step 5: `tools/build_data.py`:** загрузить, проверить (проблемы → `sys.exit`, как у шаблонов), добавить
  `stem_prefix`, записать `public/data/numerals.json`; все формы — в проверку ispell-lt вместе с формами слов;
  в отчёт — раздел «Числительные»: таблица значение × род × падеж и ссылки-источники.
- [ ] **Step 6:** `public/sw.js` — `data/numerals.json` в `PRECACHE`.
- [ ] **Step 7:** собрать данные командой из README; `pytest -q` → всё зелёное; `npm test` → PASS.
- [ ] **Step 8: Commit** — `feat(data): Lithuanian numerals 1–19, tens, 100, 1000`.

---

### Task 2: Шаблоны предложений с числительным

**Files:**
- Modify: `tools/templates.py`, `tools/build_data.py`, `data-src/templates.yaml`, `tools/tests/test_templates.py`,
  `public/js/fill.js`, `tests/fill.test.js`
- Generated: `public/data/templates.json`, `report.md`

**Interfaces:**
- Produces: место шаблона `{case, sem, numeral: true, rule, exclude?, max?}` — без `number`; `max` — наибольшее
  число для этого предложения (добавлено по проверке задачи 2); в шаблоне с таким местом
  ровно одно место.
- Produces (Python): `eligible_nouns(slot, nouns)` для `numeral: true` берёт только `countable` не `False` и
  `number == "both"`.

- [ ] **Step 1: Тесты** `tools/tests/test_templates.py`:
  - `test_numeral_slot_has_no_number`: место `numeral: true` с `number: any` → проблема; без `number` → нет.
  - `test_numeral_template_has_one_slot`: шаблон с `numeral`-местом и вторым местом → проблема.
  - `test_numeral_slot_takes_only_countable_both`: *durys* (`pl_only`) и неисчисляемое не проходят.
  - `test_real_numeral_templates`: в реальном файле для каждого из V K N G Į Vt есть ≥ 2 шаблона с
    `numeral: true`, у каждого ≥ 2 подходящих слова, проблем нет.
- [ ] **Step 2:** запустить → FAIL.
- [ ] **Step 3:** `validate_templates` и `eligible_nouns` — по Interfaces; `sample_fills`/отчёт для шаблонов с
  числительным — только список подходящих слов и пометка «примеры — `node tools/numeral_samples.mjs`».
- [ ] **Step 4: Шаблоны** в `data-src/templates.yaml`: 2–4 на падеж, id с префиксом `sk_` (`num_` занят
  записями числительных). Каждый должен звучать
  естественно с любым числом 1–1000 (*Kambaryje yra {a}.*, *Liko be {a}.*, *Daviau dovanas {a}.*, *Nupirkau {a}.*,
  *Atėjau su {a}.*, *Buvau {a}.* — примеры из спека, их можно заменить). `ru` — обычный токен `{a:<падеж>}`;
  русский глагол не согласуется с местом (без `{…|…:a}`). Неподвижные слова проходят ispell-lt (проверка уже есть).
- [ ] **Step 5: `public/js/fill.js`** — виды «noun»/«combo» пропускают шаблоны с местом `numeral: true` (иначе
  `slotNumbers` без `number` пустил бы их в обычные задания); тест `noun and combo never use numeral templates` в
  `tests/fill.test.js` (на реальных данных, 200 сидов).
- [ ] **Step 6:** собрать данные; `pytest -q` → PASS; `npm test` → PASS.
- [ ] **Step 7: Commit** — `feat(data): sentence templates with a numeral place`.

---

### Task 3: Правила числительного (`numerals.js`)

**Files:**
- Create: `public/js/numerals.js`, `tests/numerals.test.js`
- Modify: `public/sw.js` (PRECACHE)

**Interfaces:**
- Produces:
  - `VALUES: number[]` — все допустимые числа (1–99, 100, 1000);
  - `ruleOf(value) -> "one" | "few" | "many"`;
  - `numeralParts(value) -> { fixed: number | null, word: number }` — `fixed` — значение десятка, который
    печатается текстом (22 → `{fixed: 20, word: 2}`; 20 → `{fixed: null, word: 20}`; 7 → `{fixed: null, word: 7}`);
  - `nounTarget(value, caseId) -> { number: "sg" | "pl", caseId }`;
  - `ruNounCell(value, caseRu, animate) -> { number: "sg" | "pl", caseRu }` — ключи `ru_forms`
    (`им род дат вин тв пр мест`);
  - `pickValue(rng, max = 1000) -> number` — только числа ≤ `max` (из места шаблона, поле `max`); среди
    доступных при `max` правил — поровну, внутри «one»/«few» простое/составное поровну, внутри «many»
    равномерно из 10–20, 30 … 90, 100, 1000;
  - `ruleText(value) -> string`.

- [ ] **Step 1: Тесты** `tests/numerals.test.js`:
  - `ruleOf`: 1, 21, 91 → `"one"`; 2, 9, 22, 99 → `"few"`; 10, 11, 15, 19, 20, 30, 100, 1000 → `"many"`.
  - `numeralParts`: 22 → `{fixed: 20, word: 2}`; 91 → `{fixed: 90, word: 1}`; 30 → `{fixed: null, word: 30}`;
    13 → `{fixed: null, word: 13}`; 1000 → `{fixed: null, word: 1000}`.
  - `nounTarget`: `(1,"Į")` → `{sg, Į}`; `(22,"Į")` → `{pl, Į}`; `(30,"Į")` → `{pl, K}`; `(11,"V")` → `{pl, K}`.
  - `ruNounCell`, неодуш.: `(1,"им")` → `{sg, им}`; `(22,"им")` → `{sg, род}`; `(12,"вин")` → `{pl, род}`;
    `(5,"вин")` → `{pl, род}`; `(1000,"тв")` → `{pl, род}`; `(22,"тв")` → `{pl, тв}`; `(21,"дат")` → `{sg, дат}`.
  - `ruNounCell`, одуш. вин.: `(1,"вин",true)` → `{sg, вин}`; `(11,"вин",true)` → `{pl, род}`;
    `(2,"вин",true)` → `{pl, род}`; `(22,"вин",true)` → `{sg, род}`; `(5,"вин",true)` → `{pl, род}`.
  - `pickValue` на 3000 сидов `mulberry32`: доля каждого правила 0.28–0.39; в «few» составных 0.4–0.6; все
    значения из `VALUES`; `pickValue(rng, 9)` — только 1–9, правила «one»/«few» поровну, «many» нет.
  - `ruleText`: 1 → `"1 → ед. ч., тот же падеж"`; 21 → `"21: последнее слово — 1 → ед. ч., тот же падеж"`;
    2 → `"2 → мн. ч., тот же падеж"`; 22 → `"22: последнее слово — 2 → мн. ч., тот же падеж"`;
    30 → `"30: 10–20, десятки, 100, 1000 → Kilmininkas мн. ч."`.
- [ ] **Step 2:** `node --test tests/numerals.test.js` → FAIL.
- [ ] **Step 3:** реализовать по Interfaces; `numerals.js` в `PRECACHE`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Commit** — `feat(app): numeral agreement rules`.

---

### Task 4: Задание с числительным (`fill.js`, `tasks.js`)

**Files:**
- Modify: `public/js/fill.js`, `public/js/tasks.js`, `tests/fill.test.js`, `tests/tasks.test.js`
- Create: `tools/numeral_samples.mjs`

**Interfaces:**
- Consumes: Task 1 `numerals.json`; Task 2 места `numeral: true`; Task 3 `numerals.js`.
- Produces:
  - `index(raw)` принимает `raw.numerals`; `data.numerals`, `data.numeralByValue: Map<number, record>`;
    записи в `byId`;
  - число задания — `pickValue(rng, slot.max ?? 1000)`;
  - вид задания `"numeral"`; spec: `{key, templateId, kind: "numeral", blanks: ["a"], fills: {a: {nounId, num}}}`;
    ключ включает `#<num>`;
  - `resolve(spec, data)` для `num`: части в порядке предложения — числительное (если не только текстом), потом
    сущ.; часть числительного: `wordId` записи числительного, `prefix = stem_prefix[gender]`,
    `accepted` из `forms[gender][case]`, `vForm = forms[gender].V`; у сущ. — клетка из `nounTarget`,
    `vForm = forms.sg.V`; `tokens`: десяток составного — текст перед списком; `hints[i] = {base: "22 + knyga",
    number: null, caseName}`; `rules`: правило места и `ruleText(num)`; перевод `(<num> <форма ruNounCell>)`;
    `resolve` бросает ошибку, если `num` не из `VALUES` или сущ. не годится для места;
  - `formOptions`/`placeholderWords`/`checkAnswer`/`responseWords` работают без изменения сигнатур.

- [ ] **Step 1: Тесты** `tests/tasks.test.js` (слова — из среза: *knyga* f, *brolis* m, шаблон из Task 2 на Į):
  - `numeral: 22 + knyga in Įnagininkas` — `tokens` содержит `"dvidešimt "` перед местом; `parts` —
    `[dviem, knygomis]` (`primary`); `hints[0]` = `{base: "22 + knyga", number: null, caseName: "Įnagininkas"}`;
    `placeholderWords` → `["dvi", "knyga"]`; в `rules` есть `ruleText(22)`; `ru` содержит `"(22 книгами)"`.
  - `numeral: 30 needs Kilmininkas plural; misapplied form offered` — Į: сущ. `primary == "knygų"`; в списке сущ.
    есть `"knygomis"`.
  - `numeral: standalone 20 declines in oblique cases` — Į: часть числительного с `primary` из `forms.f.Į` у 20.
  - `numeral: gender of the numeral follows the noun` — 2 + *brolis* → `placeholderWords[0] == "du"`,
    2 + *knyga* → `"dvi"`.
  - `numeral: resolve rejects bad num` — `num: 0`, `7.5`, `101` → бросает.
  - Сплошной тест: каждый шаблон с числительным × подходящие сущ. × `[1, 2, 5, 11, 20, 21, 22, 30, 100, 1000]` ×
    3 сида: у каждой части 3–5 вариантов, ровно один принимается, пустых нет; у сущ. есть вариант «ошибочного
    правила», если он не равен верному.
- [ ] **Step 2: Тесты** `tests/fill.test.js`:
  - `numeral kind uses only numeral templates and ignores the number filter` — `kinds: ["numeral"], number: "sg"`
    → в порции есть задания, все `kind === "numeral"`, у всех `fills.a.num`.
  - `numeral kind with cases lacking numeral templates gives an empty batch` — пустой массив, без зависания.
- [ ] **Step 3:** запустить → FAIL.
- [ ] **Step 4:** реализовать. Неверные варианты числительного (порядок приоритета): тот же падеж другого рода,
  другие падежи того же рода; сущ.: сначала форма ошибочного правила («one» → мн. ч. падежа предложения; «few»
  → ед. ч.; «many» → мн. ч. и ед. ч. падежа предложения), потом другие падежи того же числа, тот же падеж
  другого числа.
- [ ] **Step 5: `tools/numeral_samples.mjs`** — `node tools/numeral_samples.mjs` печатает для каждого шаблона с
  числительным строки «lt — ru» для 1, 2, 5, 11, 21, 22, 30, 100, 1000 со случайным подходящим сущ. (основные
  формы, предложение заполнено).
- [ ] **Step 6:** `npm test` → PASS; `pytest -q` → PASS.
- [ ] **Step 7: Commit** — `feat(app): numeral + noun tasks`.

---

### Task 5: Экран и настройки

**Files:**
- Modify: `public/index.html`, `public/js/app.js`, `public/js/storage.js`, `public/js/paradigm.js`,
  `public/style.css` (если нужно), `tests/storage.test.js`, `tests/paradigm.test.js`

**Interfaces:**
- Consumes: Task 4 `resolve`, `index`.
- Produces: `paradigmTables` — у каждой таблицы `labels` (`{sg: "Vns.", pl: "Dgs."}` или `{m: "Vyr.", f: "Mot."}`);
  для задания с числительным — две таблицы на место: числительное (строки V и падеж предложения, столбцы
  m/f; для слов без рода — один столбец `m` с пустой подписью) и сущ.
  (строки V и **требуемый** падеж, столбцы sg/pl); таблица — только для неверного слова.

- [ ] **Step 1: Тесты:**
  - `tests/paradigm.test.js`: `numeral: tables for wrong numeral and noun` — 22 + knyga, Į, обе части неверны →
    таблица числительного (`labels.m == "Vyr."`, строки V, Į) и сущ. (строки V, K для 30; V, Į для 22); верная
    часть — без таблицы; у прежних тестов `labels.sg == "Vns."`.
  - `tests/storage.test.js`: `kinds` с `"numeral"` сохраняется; `loadSession` принимает порцию этапа 1b (без
    `num`) и порцию с `num: 22`; с `num: 7.5` и `num: 0` — `null`, запись удалена.
- [ ] **Step 2:** запустить → FAIL.
- [ ] **Step 3:** `storage.js` — `KINDS` с `"numeral"` (по умолчанию `kinds` прежние); `index.html` — третий
  флажок «Числительное + сущ.»; `app.js` — загрузка `data/numerals.json` в `index`, подсказка без числа при
  `number: null`, подписи столбцов из `labels`, правило числительного в разборе (из `rules`).
- [ ] **Step 4:** `npm test` → PASS; `pytest -q` → PASS.
- [ ] **Step 5: Браузер** (headless Chrome по CDP, свежий профиль, 360 px, SW обойти): только «Числительное +
  сущ.» → задание вида `Atėjau su dvidešimt [dvi ▾] [knyga ▾].` (серым), подсказка `22 + knyga` без «ед./мн. ч.»;
  неверный выбор → красные списки, верные формы, две таблицы, правило числительного; «Ввод окончания» —
  основы *dv*/*knyg*; перезагрузка посреди порции → «Продолжить порцию»; тёмная тема — читаемо.
- [ ] **Step 6: Commit** — `feat(app): numeral tasks on screen and in settings`.

---

### Task 6: Контрольная точка и публикация

Исполняет контроллер.

- [ ] **Step 1:** `node tools/numeral_samples.mjs` → показать пользователю; правки шаблонов — по его замечаниям
  (повтор Task 2, шаги 4–6).
- [ ] **Step 2:** с разрешения пользователя — публикация по шагам Task 5 плана этапа 1b
  (`docs/plans/2026-12-12-stage1b-plan.md`): аккаунт Nadir69, push, `gh run watch`, проверка сайта, `gh` обратно.
