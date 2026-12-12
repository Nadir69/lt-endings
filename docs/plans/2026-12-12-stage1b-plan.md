# Этап 1b: разбор ошибки, выпадающие списки, до трёх слов, продолжение порции — план

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** четыре правки приложения по итогам проверки пользователем: таблица форм при ошибке, выбор окончаний из
выпадающих списков, задания до трёх слов, продолжение начатой порции.

**Architecture:** меняется только приложение `public/` (генератор и JSON не трогаются). Логика — в чистых
модулях с тестами `node --test`; `app.js` только строит DOM и вызывает их. Новый модуль `public/js/paradigm.js`
(таблица форм); выбор окончаний — в `tasks.js`; три слова — в `fill.js`; сохранение порции — в `storage.js` и
`session.js`.

**Tech Stack:** обычный JavaScript (ES-модули) без зависимостей и сборки; Node 24 `node --test`; service worker
(`public/sw.js`).

**Spec:** `docs/plans/2026-12-12-stage1b-feedback-design.md` (утверждён 2026-12-12); основной документ —
`docs/plans/2026-12-09-declension-trainer-design.md`.

## Global Constraints

- Только `public/`, `tests/`, `README.md`; генератор (`tools/`), `data-src/`, `public/data/*.json` не меняются.
- Без зависимостей npm, без сборки; пути относительные (GitHub Pages, подпуть `/lt-endings/`); офлайн не ломается.
- Новый файл в `public/` — добавить в список `PRECACHE` в `public/sw.js` (тест `tests/sw.test.js` это проверяет).
- Android-first: тач-цели ≥ 48 px (CSS), тёмная тема по системной настройке — как в существующем `style.css`.
- Формы в таблице разбора и окончания в списках берутся из `forms` / `distractors` JSON как есть; приложение
  ничего не склоняет.
- Окончание = форма без `stem_prefix` (как `splitEnding` в `answer.js`).
- Режим ввода окончания (`answerMode: "ending"`) работает как сейчас.
- Тексты интерфейса — по-русски, названия падежей — по-литовски (`CASE_NAMES`).
- Тесты: `npm test` (JS), `.venv/bin/python -m pytest -q` (Python, должен остаться зелёным — 123).
- Коммиты от `Nadir69 <13099979+Nadir69@users.noreply.github.com>` (локальный git config уже настроен);
  сообщение заканчивается пустой строкой и `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; без push.
- Проверка в браузере — headless Chrome с одноразовым `--user-data-dir` во временной папке, никогда не профиль
  пользователя; сервер — `.venv/bin/python -m http.server <port> --directory public`.

## Review Focus

1. **Старые настройки** с `answerMode: "choice"` → открываются выпадающие списки, ничего не ломается (Task 2:
   тест `loadSettings` + браузерная проверка).
2. **Сохранённая порция ссылается на слово/шаблон, которого нет**, или JSON испорчен → порция удаляется, кнопки
   «Продолжить» нет, экран настроек работает (Task 4: тесты `loadSession`).
3. **Ответ дан, «Дальше» не нажато, страница обновлена**; и все ответы даны, а итог не показан → «Продолжить»
   открывает следующее задание / итог (Task 4: тест `resumeIndex`).
4. **Трёхсловное задание**: перевод и подсказки согласуют прилагательное в том месте, где оно стоит, второе
   место — без прилагательного (Task 3: тест с `ru` и `hints`).
5. **Слово, у которого неправильная форма не начинается с `stem_prefix`**, и формы с вариантами (`dukteria /
   dukterimi`) → список окончаний всё равно ≥ 3 пунктов, ровно одно верное (Task 2: тест по всем словам).

---

### Task 1: Таблица форм при неверном ответе

**Files:**
- Create: `public/js/paradigm.js`, `tests/paradigm.test.js`
- Modify: `public/js/app.js` (`showFeedback`), `public/index.html` (контейнер `#paradigms` в `#feedback` между
  `#correct-sentence` и `#rules`), `public/style.css`, `public/sw.js` (`PRECACHE` + `js/paradigm.js`)

**Interfaces:**
- Consumes: `Task` из `resolve` (`tasks.js`): `spec`, `parts[{slot, wordId, prefix}]`, `hints[{base}]`;
  `data.byId`; `CASE_NAMES` (`fill.js`); `splitEnding` (`answer.js`).
- Produces:
  - `paradigmTables(task, partsCorrect, data) -> Table[]`, одна таблица на каждое пустое место, где хотя бы одно
    слово неверно, в порядке мест.
  - `Table = { blank: number, title: string, columns: ("sg"|"pl")[], rows: Row[] }`
    - `blank` — индекс места (как `t.blank` в `task.tokens`); `title` — `task.hints[blank].base`;
    - `columns` — числа, для которых у существительного есть `forms[n]`, в порядке `["sg","pl"]`.
  - `Row = { caseId: string, caseName: string, isTaskCase: boolean, cells: { sg?: Cell, pl?: Cell } }`
    - строки: `V`, затем падеж места (из шаблона); если падеж места `V` — одна строка с `isTaskCase: true`.
  - `Cell = Word[]` — слова места по порядку (прилагательное, существительное);
    `Word = { forms: { stem: string, ending: string }[] }` — все варианты формы (`asList`), разделённые по
    `stem_prefix` слова. Прилагательное берётся в роде существительного: `adj.forms[noun.gender][n][case]`.

- [ ] **Step 1: Падающие тесты** — `tests/paradigm.test.js` (данные — как в `tests/tasks.test.js`: `load`,
  `index`, `resolve`):

```js
const text = (cell) => cell.map((w) => w.forms.map((f) => f.stem + f.ending).join(" / ")).join(" ");

test("one noun, G: rows V and G, both numbers, endings split", () => {
  const t = resolve({ key: "k", templateId: "uz_g", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_knyga", number: "sg" } } }, D);
  const [tb] = paradigmTables(t, [false], D);
  assert.equal(tb.blank, 0);
  assert.equal(tb.title, "knyga");
  assert.deepEqual(tb.columns, ["sg", "pl"]);
  assert.deepEqual(tb.rows.map((r) => [r.caseId, r.caseName, r.isTaskCase]),
    [["V", "Vardininkas", false], ["G", "Galininkas", true]]);
  assert.deepEqual(tb.rows[1].cells.sg, [{ forms: [{ stem: "knyg", ending: "ą" }] }]);
  assert.equal(text(tb.rows[1].cells.pl), "knygas");
  assert.equal(text(tb.rows[0].cells.pl), "knygos");
});

test("combo: adjective in the noun's gender, one table", () => {
  const t = resolve({ key: "k", templateId: "pas", kind: "combo", blanks: ["a"],
    fills: { a: { nounId: "n_dėdė", number: "pl", adjId: "a_geras" } } }, D);
  const tbs = paradigmTables(t, [true, false], D);
  assert.equal(tbs.length, 1);
  assert.equal(tbs[0].title, "geras dėdė");
  assert.equal(text(tbs[0].rows[1].cells.sg), "gerą dėdę");
  assert.equal(text(tbs[0].rows[1].cells.pl), "gerus dėdes");
});

test("pluralia tantum: one column; V task case: one row", () => {
  const t = resolve({ key: "k", templateId: "pro", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_durys", number: "pl" } } }, D);
  assert.deepEqual(paradigmTables(t, [false], D)[0].columns, ["pl"]);
  const m = resolve({ key: "k", templateId: "miega", kind: "noun", blanks: ["a"],
    fills: { a: { nounId: "n_mama", number: "sg" } } }, D);
  assert.deepEqual(paradigmTables(m, [false], D)[0].rows.map((r) => [r.caseId, r.isTaskCase]), [["V", true]]);
});

test("variants shown; only blanks with a wrong word; correct answer → no tables", () => {
  const t = resolve({ key: "k", templateId: "einu_su", kind: "noun", blanks: ["a", "b"],
    fills: { a: { nounId: "n_parkas", number: "sg" }, b: { nounId: "n_duktė", number: "sg" } } }, D);
  const tbs = paradigmTables(t, [true, false], D);
  assert.deepEqual(tbs.map((x) => x.blank), [1]);
  assert.equal(text(tbs[0].rows[1].cells.sg), "dukteria / dukterimi");
  assert.deepEqual(paradigmTables(t, [true, true], D), []);
});
```

- [ ] **Step 2:** `npm test` → FAIL (`paradigm.js` не найден).
- [ ] **Step 3: Реализовать** `paradigmTables` в `public/js/paradigm.js` (чистая функция, без DOM). Место
  слова — по `part.slot`; падеж места — `template.slots[slot].case`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Вывод в `showFeedback`** (`app.js`): при неверном ответе — по таблице на элемент `<table>` в
  `#paradigms`:
  - подпись — `title`, с надстрочным номером места (¹ ²), если мест больше одного;
  - заголовки колонок `Vns.` / `Dgs.`; в строке — `caseId caseName`;
  - строка `isTaskCase` — класс `task-case` (подсветка);
  - окончание в `<mark>`, как в `#correct-sentence`; варианты через « / », слова через пробел.
  - При верном ответе `#paradigms` пуст.
- [ ] **Step 6:** `npm test` → PASS; `.venv/bin/python -m pytest -q` → 123 passed.
- [ ] **Step 7: Браузер (headless, одноразовый профиль):**
  - Начать порцию в режиме «Ввод окончания», ввести заведомо неверное окончание (`xx`), «Проверить».
  - Ожидается: в `#paradigms` одна таблица, 2 строки (или 1 для V), подсвечена строка падежа задания.
  - Затем верный ответ — `#paradigms` пуст.
  - Остановить Chrome и сервер, удалить профиль.
- [ ] **Step 8: Commit** — `feat(app): forms table for a wrong answer`.

---

### Task 2: Выпадающие списки окончаний вместо кнопок

**Files:**
- Modify: `public/js/tasks.js` (новая `endingOptions`; удалить `makeChoices`, `choiceWords`, ветку `choice` в
  `checkAnswer`), `public/js/session.js` (`givenOf` — без ветки `choice`), `public/js/app.js`, `public/index.html`,
  `public/style.css`, `tests/tasks.test.js`, `tests/session.test.js`

**Interfaces:**
- Consumes: `wrongWords(task, part, data, rng)` (`tasks.js`, внутренняя: ошибочные формы по приоритету FR-3);
  `checkAnswer(task, { mode: "ending", values })`; `paradigmTables` (Task 1, вывод разбора не меняется).
- Produces:
  - `endingOptions(task, data, rng) -> string[][]` — по массиву окончаний на каждую `part`:
    - окончание `part.primary` (без `part.prefix`) и до 4 неправильных: первые 4 окончания из
      `wrongWords(...)`, у которых форма начинается с `part.prefix`;
    - без повторов (сравнение через `normalize`), отсортированы `a.localeCompare(b, "lt")`.
  - Ответ из списков отправляется как `{ mode: "ending", values: [окончание на каждую part] }` — тот же путь
    проверки, что у ввода.
  - Ветка ответа `mode: "choice"` удаляется из `checkAnswer` и `givenOf`.
  - Значение настройки `answerMode: "choice"` остаётся и означает «выбор из списка».

- [ ] **Step 1: Падающие тесты** в `tests/tasks.test.js`: заменить тесты `choices: …`, `two-blank choices…`,
  `two-part choices…`, `syncretic forms and variants are never offered as wrong`, `every noun × number × case:
  ≥3 options, exactly one accepted` на:

```js
test("endingOptions: per part, sorted, correct ending included once", () => {
  const t = resolve(KNYGA_STALAS, D);
  const opts = endingOptions(t, D, mulberry32(1));
  assert.equal(opts.length, 2);
  for (const [i, list] of opts.entries()) {
    assert.deepEqual(list, [...list].sort((a, b) => a.localeCompare(b, "lt")));
    assert.equal(new Set(list.map(normalize)).size, list.length);
    assert.equal(list.filter((e) => isAccepted(t.parts[i].prefix + e, t.parts[i].accepted)).length, 1);
  }
  assert.ok(opts[0].includes("ą") && opts[1].includes("o"));
});

test("endingOptions: combo has two lists (adjective, noun)", () => {
  const t = resolve({ key: "k", templateId: "pas", kind: "combo", blanks: ["a"],
    fills: { a: { nounId: "n_dėdė", number: "sg", adjId: "a_geras" } } }, D);
  const opts = endingOptions(t, D, mulberry32(2));
  assert.equal(opts.length, 2);
  assert.ok(opts[0].includes("ą") && opts[1].includes("ę"));
});

test("every noun × number × case and every seed: 3–5 options, exactly one accepted", () => {
  // для каждого шаблона, каждого подходящего слова и числа, seeds 1..5: resolve → endingOptions;
  // каждый список: 3 ≤ length ≤ 5 и ровно одно окончание, для которого isAccepted(prefix + e, accepted)
});
```

  Тест `checkAnswer per part` — без варианта `mode: "choice"`; `checkAnswer: combo parts and wrong word count` —
  убрать часть про число слов в `choice`. В `tests/session.test.js` тест `mistakes for two blanks use ellipsis;
  sentence start capitalized; choice given` переписать на `mode: "ending"` (ожидаемый `given` — та же строка
  через « … »).
- [ ] **Step 2:** `npm test` → FAIL (`endingOptions` не экспортирован).
- [ ] **Step 3: Реализовать** `endingOptions`; удалить `makeChoices`, `choiceWords`, ветку `choice`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Интерфейс** (`app.js`, `index.html`, `style.css`):
  - **Предложение.** В режиме `choice` `buildSentence` вставляет на место каждого слова пустого места
    `stem_prefix` и `<select>`:
    - первый пункт `<option value="">—</option>`, затем окончания из `endingOptions`;
    - `aria-label` = `Окончание ¹: knyg` (номер — только при двух местах);
    - высота ≥ 48 px.
  - **Форма.** Показывается `#ending-form` со скрытыми `#ending-rows` и `#lt-keys`. «Проверить» неактивна, пока
    в каком-либо списке выбрано «—». Отправка — `submit({ mode: "ending", values })` из значений списков.
  - **После проверки:** списки `disabled`; верный — класс `right`, неверный — `wrong` и рядом `<small
    class="fix">` с правильным окончанием (`part.primary` без `prefix`).
  - **Удалить:** `#choices` из `index.html`, его стили, `state.choices`, импорт `makeChoices`.
  - **Подпись настройки** «Выбор» → «Выбор из списка».
- [ ] **Step 6:** `npm test` → PASS; pytest → 123 passed.
- [ ] **Step 7: Браузер:**
  - В `localStorage["lt-endings:settings"]` записать `{"answerMode":"choice"}`, перезагрузить, «Начать».
  - Ожидается:
    - в `#sentence` есть `select` (по одному на слово пустого места);
    - «Проверить» неактивна до выбора всех;
    - выбор неверного окончания → `wrong`, `.fix`, таблица разбора из Task 1;
    - выбор верного → `right`, «Верно».
  - Режим «Ввод окончания» работает как раньше.
- [ ] **Step 8: Commit** — `feat(app): choose endings from dropdown lists`.

---

### Task 3: До трёх слов в «Прил. + сущ.»

**Files:**
- Modify: `public/js/fill.js` (`makeTask`), `tests/fill.test.js`, `tests/tasks.test.js`

**Interfaces:**
- Consumes: `eligible`, `adjectivesFor`, `slotNumbers`, `pick` (как сейчас); `resolve` (не меняется: прилагательное
  читается из `fills[slot].adjId` любого места).
- Produces: `makeTask(template, kind, data, settings, rng)` с прежней сигнатурой. Для `kind === "combo"` и
  шаблона с двумя местами наборы пустых мест: `[a]`, `[b]`, `[a, b]`.
  - **Набор `[a, b]`** допустим, если у каждого места есть подходящие существительные (`blankPool` без
    требования прилагательного) и хотя бы у одного — существительные с прилагательным.
  - **Место для прилагательного** — `pick` среди мест, где такие существительные есть. Только у него `adjId`;
    у другого места — одно существительное.
  - **Набор из одного места:** как сейчас, у места есть `adjId`.
  - **`kind === "noun"`:** без изменений.

- [ ] **Step 1: Падающие тесты** — `tests/fill.test.js`:

```js
test("combo: up to three words, exactly one adjective", () => {
  const settings = { ...SETTINGS, kinds: ["combo"] };  // SETTINGS — как в существующих тестах файла
  const tpl = D.byId.get("padejau_ant");
  let three = 0;
  for (let seed = 1; seed <= 200; seed++) {
    const spec = makeTask(tpl, "combo", D, settings, mulberry32(seed));
    if (!spec) continue;
    const withAdj = spec.blanks.filter((n) => spec.fills[n].adjId);
    assert.equal(withAdj.length, 1);
    assert.ok(Object.keys(spec.fills).every((n) => spec.blanks.includes(n) || !spec.fills[n].adjId));
    if (spec.blanks.length === 2) three += 1;
  }
  assert.ok(three > 0);
});

test("noun kind never gets an adjective", () => {
  // seeds 1..200, все шаблоны: makeTask(..., "noun", ...) → ни у одного fills[n] нет adjId
});
```

  `tests/tasks.test.js`:

```js
test("three words: parts, hints and ru agree per slot", () => {
  const t = resolve({ key: "k", templateId: "padejau_ant", kind: "combo", blanks: ["a", "b"],
    fills: { a: { nounId: "n_knyga", number: "sg", adjId: "a_gražus" }, b: { nounId: "n_stalas", number: "sg" } } }, D);
  assert.equal(t.parts.length, 3);
  assert.deepEqual(t.hints.map((h) => h.base), ["graži knyga", "stalas"]);
  assert.equal(t.primaryFull, "gražią knygą … stalo");
  assert.equal(t.ru, "Я положил (красивую книгу) на (стол).");
});
```

  Существующий тест `combo: blank noun has a fitting adjective` — проверять прилагательное только у места с
  `adjId`.
- [ ] **Step 2:** `npm test` → FAIL (`three > 0` не выполняется).
- [ ] **Step 3: Реализовать** в `makeTask`.
- [ ] **Step 4:** `npm test` → PASS; pytest → 123 passed.
- [ ] **Step 5: Браузер:** только «Прил. + сущ.», «Задания: 20», режим «Выбор из списка»; пройти порции, пока не
  встретится задание с тремя списками. Ожидается: три списка, подсказки ¹ ², перевод согласован. Если за
  5 порций не встретилось, достаточно проверить в CDP прямой вызов `resolve` + отрисовку через
  `startSession` с таким `spec`.
- [ ] **Step 6: Commit** — `feat(app): combo tasks with up to three words`.

---

### Task 4: Продолжение начатой порции

**Files:**
- Modify: `public/js/storage.js`, `public/js/session.js`, `public/js/app.js`, `public/index.html`,
  `tests/storage.test.js`, `tests/session.test.js`

**Interfaces:**
- Consumes: `resolve(spec, data)`; `createSession(tasks)`; `answerCurrent`, `next`, `summary`.
- Produces:
  - `storage.js`:
    - `SESSION_KEY = "lt-endings:session"`
    - `saveSession(session, store?)` — пишет `{ version: 1, specs: session.tasks.map(t => t.spec),
      index: session.index, answers: session.answers }`; ошибки хранилища глотает.
    - `loadSession(data, store?) -> { specs, index, answers } | null`. `null` (и запись удаляется), если:
      - JSON не читается или `version !== 1`;
      - `specs` — не непустой массив;
      - `answers` — не массив той же длины из `null` или `{ correct: boolean, partsCorrect: boolean[],
        given: string }`;
      - `resolve(spec, data)` бросает исключение для любого `spec`, или `templateId` / `nounId` / `adjId` нет в
        `data.byId`.
    - `clearSession(store?)`.
  - `session.js`:
    - `resumeIndex(answers) -> number` — индекс первого `null`; если ответов `null` нет — `answers.length`
      (порция пройдена, итог).
    - `restoreSession(tasks, answers) -> session` — `{ tasks, index: min(resumeIndex, tasks.length - 1),
      answers }`.

- [ ] **Step 1: Падающие тесты.** `tests/storage.test.js`. Хранилище — заглушка в памяти
  существующая `fakeStore(init)` из этого файла, дополненная `removeItem` (в тексте ниже — `memStore`); данные `D` — как в
  `tests/tasks.test.js`; `createSession`, `answerCurrent` — из `session.js`. Задания:

```js
const KNYGA_SPEC = { key: "k1", templateId: "uz_g", kind: "noun", blanks: ["a"],
  fills: { a: { nounId: "n_knyga", number: "sg" } } };
const KNYGA_SPEC2 = { key: "k2", templateId: "uz_g", kind: "noun", blanks: ["a"],
  fills: { a: { nounId: "n_knyga", number: "pl" } } };
```

```js
test("session round trip and validation", () => {
  const store = memStore();
  const tasks = [resolve(KNYGA_SPEC, D), resolve(KNYGA_SPEC2, D)];  // два валидных spec из данных
  const s = createSession(tasks);
  answerCurrent(s, { mode: "ending", values: ["ą"] });
  saveSession(s, store);
  const back = loadSession(D, store);
  assert.deepEqual(back.specs, tasks.map((t) => t.spec));
  assert.equal(back.answers[0].correct, true);
  assert.equal(back.answers[1], null);
});

test("unknown word, broken json, wrong version → null and removed", () => {
  for (const raw of [
    JSON.stringify({ version: 1, specs: [{ ...KNYGA_SPEC, fills: { a: { nounId: "n_nera", number: "sg" } } }],
                     index: 0, answers: [null] }),
    "{oops",
    JSON.stringify({ version: 2, specs: [KNYGA_SPEC], index: 0, answers: [null] }),
  ]) {
    const store = memStore({ [SESSION_KEY]: raw });
    assert.equal(loadSession(D, store), null);
    assert.equal(store.getItem(SESSION_KEY), null);
  }
});

test("throwing storage: save and load do not throw", () => {
  // store, у которого getItem/setItem/removeItem бросают → saveSession не бросает, loadSession → null
});
```

  `tests/session.test.js`:

```js
test("resumeIndex: first unanswered, or length when all answered", () => {
  assert.equal(resumeIndex([{ correct: true }, null, null]), 1);
  assert.equal(resumeIndex([{ correct: true }, { correct: false }]), 2);
});
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3: Реализовать** функции в `storage.js` и `session.js`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: Интерфейс** (`app.js`, `index.html`):
  - **Кнопка.** В форме настроек, после «Начать», — `<button type="button" id="resume-btn" hidden>`.
  - **При загрузке данных:** `loadSession(state.data)`; если есть, текст кнопки — `Продолжить порцию (N / M)`,
    где `N = min(resumeIndex + 1, M)`, кнопка видна.
  - **По нажатию:** `restoreSession(specs.map(resolve), answers)`. Если `resumeIndex === M` — итог, иначе
    задание `index`.
  - **Сохранение `saveSession`:** в `startSession` (новая порция, «Повторить ошибки», «Новая порция»), после
    `answerCurrent` в `submit`, после `next` по «Дальше».
  - **Удаление `clearSession`:** в `showSummary`. Кнопка «Продолжить» прячется при `startSession` и
    `showSummary`.
- [ ] **Step 6:** `npm test` → PASS; pytest → 123 passed.
- [ ] **Step 7: Браузер:**
  - Начать порцию, ответить на 3 задания, перезагрузить → кнопка «Продолжить порцию (4 / 10)», по нажатию
    задание 4 / 10.
  - Ответить на 4-е, не нажимая «Дальше», перезагрузить → «Продолжить порцию (5 / 10)».
  - Дойти до итога, перезагрузить → кнопки нет.
  - Записать в `lt-endings:session` строку `{oops` → кнопки нет, «Начать» работает.
- [ ] **Step 8: Commit** — `feat(app): resume an unfinished batch after reload`.

---

### Task 5: Публикация

Исполняет контроллер, не исполнитель: нужны переключение аккаунта и разрешение пользователя.

- [ ] **Step 0:** пользователь разрешил публикацию; активный аккаунт `gh` — `Nadir69`;
  `git log --format='%ae' | sort -u` → только noreply-адрес Nadir69.
- [ ] **Step 1:** `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push` (если история
  переписана и пользователь разрешил — `--force-with-lease`); `gh run watch` → success.
- [ ] **Step 2:** проверить сайт, как в Task 12 этапа 1:
  - `curl` → 200 для `/`, `data/*.json`, `js/paradigm.js`;
  - headless-проверка: порция в режиме «Выбор из списка» проходится офлайн.
- [ ] **Step 3:** вернуть `gh` на прежний аккаунт; `gh auth status`.

---

### Task 6: Список целых форм (вариант Б)

Добавлена 2026-12-12: пользователь попробовал список окончаний (вариант А) и выбрал список целых форм. Спек —
§2 проектного документа (переписан под вариант Б). После задачи — публикация по шагам Task 5 с новым
разрешением пользователя.

**Files:**
- Modify: `public/js/tasks.js`, `public/js/session.js`, `public/js/app.js`
- Test: `tests/tasks.test.js`, `tests/session.test.js`

**Interfaces:**
- Produces: `formOptions(task, data, rng) -> string[][]` — заменяет `endingOptions` (удалить). Для каждой части:
  `primary` + до 4 форм из `wrongWords` (без фильтра по `stem_prefix`), без повторов (`normalize`), сортировка
  `localeCompare(…, "lt")`.
- Produces: ответ списком — `{ mode: "word", values: [<целая форма>, …] }`; ответ вводом не меняется —
  `{ mode: "ending", values: [<окончание>, …] }`.
- Produces: `responseWords(task, response) -> string[]` в `tasks.js` — целые слова ответа (`"word"` — значение как
  есть, `"ending"` — `prefix + значение`; обрезка пробелов как сейчас). Им пользуются `checkAnswer` и `givenOf`
  в `session.js`.

- [ ] **Step 1: Тесты (tasks.test.js)** — переименовать и переписать тесты `endingOptions` на `formOptions`:
  - `formOptions: per part, sorted, correct form included once` — у `knyga` G sg в списке есть `knygą` ровно
    один раз, список отсортирован, нет пустых строк, все формы начинаются с `knyg`.
  - `formOptions: combo has two lists (adjective, noun)` — как прежний тест про сочетание, но с целыми формами.
  - Сплошной тест по данным: каждое существительное × число × падеж × сиды — 3–5 форм, ровно одна из них
    проходит `isAccepted(…, part.accepted)`, ни одной пустой.
  - `checkAnswer: word mode` — `{ mode: "word", values: ["knygą", "stalo"] }` → верно; второй вариант
    `accepted` (например `dukterimi` для `duktė` Į sg) → верно; `"knyga"` → неверно.
- [ ] **Step 2: Тест (session.test.js)** — `given` для `mode: "word"` — выбранные формы как есть (с « … » между
  местами, как сейчас).
- [ ] **Step 3:** запустить → FAIL (нет `formOptions`/`"word"`).
- [ ] **Step 4: Реализация** — `tasks.js`, `session.js` по Interfaces; `app.js`:
  - в режиме списка слово пустого места — только `<select>` (основа не печатается), `id="ending-${i}"`
    сохраняется, `aria-label` — `Слово` + надстрочный номер места при двух местах;
  - пункты — формы как есть (пункт «∅» больше не нужен), первый пункт «—»;
  - отправка: `mode: "word"` в режиме списка, `mode: "ending"` в режиме ввода;
  - у неверного `.fix` — скрытое «правильно: » + `part.primary` целиком;
  - комментарий у функции списка обновить; режим ввода не трогать.
- [ ] **Step 5:** `npm test` → PASS; pytest → 123 passed.
- [ ] **Step 6: Браузер** (headless Chrome по CDP, ширина 360): в режиме «Выбор из списка» — в предложении нет
  напечатанной основы перед списком; в списке целые формы; неверный выбор → красный, рядом правильная форма
  целиком, таблица форм ниже; итог показывает выбранные формы; режим «Ввод окончания» как раньше.
- [ ] **Step 7: Commit** — `feat(app): dropdown offers whole word forms (variant B)`.
