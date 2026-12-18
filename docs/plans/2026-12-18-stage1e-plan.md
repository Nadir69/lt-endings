# Этап 1e — рамка-кнопка, разбор верного ответа, начальная форма: план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** в режиме «Выбор из списка» заменить `<select>` своей кнопкой со списком по размеру слова, показывать
разбор и при верном ответе, всегда ставить в нетронутую рамку начальную форму.

**Architecture:** чистая логика — в функциях без DOM (`tasks.js`, `app.js`, новый `picker.js`), тесты на них через
`node --test`; DOM-обвязка кнопки — в `picker.js` (`createPicker`), подключение — в `app.js`. Без новых зависимостей.

**Tech Stack:** ванильный JS (ES-модули), CSS, `node --test`; PWA на GitHub Pages.

**Spec:** `docs/plans/2026-12-18-stage1e-feedback-design.md`

## Global Constraints

- Рамка: шрифт 20 px, высота 40 px, справа значок ▾; нетронутая — приглушённый текст (класс `unset`).
- Строка списка: высота не меньше 44 px, шрифт 20 px; одновременно открыт один список; список не выходит за
  край экрана по горизонтали.
- Доступность: кнопка `aria-haspopup="listbox"`, `aria-expanded`; список `role="listbox"`, строки `role="option"`;
  Enter/Space/↓ открывают, стрелки двигают, Enter выбирает, Esc закрывает и возвращает фокус на кнопку.
- Таблицы форм — только при ошибке. Нетронутая рамка — всегда Vardininkas, «—» не используется.
- Режим «Ввод окончания» не меняется.
- Тесты: `npm test` (= `node --test tests/*.test.js`), сейчас 100 проходят.
- Каждый новый файл в `public/` вносится в `PRECACHE` в `public/sw.js` (проверяет `tests/sw.test.js`).
- Коммиты — с автором из `git log -1` этого репозитория, строка `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  Имя рабочего аккаунта в отслеживаемые файлы не писать.

## Review Focus

1. Длинное слово (*septyniasdešimčiai*) в рамке у правого края узкого экрана — рамка не шире строки, список
   сдвигается влево и виден целиком (тест `menuShift` в задаче 3; ручная проверка в задаче 4).
2. Открыт список одной рамки, нажата другая — первый закрывается, открывается второй (ручная проверка, задача 4).
3. После «Проверить» нажатие на рамку ничего не открывает (кнопка `disabled`; ручная проверка, задача 4).
4. Нетронутая рамка с начальной формой, которая и есть ответ, не считается выбранной: «Проверить» недоступна,
   пока слово не выбрано в списке (`value === ""`; ручная проверка, задача 4).
5. Верный ответ в задании с числительным — правило числительного показано один раз, таблиц нет (тест
   `feedbackLines` в задаче 2).

---

### Task 1: Начальная форма в рамке всегда

**Files:**
- Modify: `public/js/tasks.js` (`placeholderWords` и его комментарий)
- Test: `tests/tasks.test.js`

**Interfaces:**
- Produces: `placeholderWords(task) -> string[]` — `part.vForm` для каждой части, без исключений.

- [ ] **Step 1: Заменить тест** `"placeholderWords: a dash when the V form would be the answer"` на
  `"placeholderWords: the V form even when it is the answer"`: тот же `resolve(... "miega" ... n_dėdė ... a_geras)`,
  `assert.deepEqual(placeholderWords(t), ["geras", "dėdė"])`.
- [ ] **Step 2:** `npm test` — FAIL (получено `["—", "—"]`).
- [ ] **Step 3:** `placeholderWords` возвращает `task.parts.map((p) => p.vForm)`; комментарий — «всегда Vardininkas
  (решение пользователя 2026-12-18, заменяет «—» из 7.3.1)»; убрать неиспользуемый импорт `isAccepted`, если он
  больше нигде в файле не нужен.
- [ ] **Step 4:** `npm test` — все PASS.
- [ ] **Step 5: Commit** `fix(app): untouched picker always shows the Vardininkas`.

### Task 2: Разбор при верном ответе

**Files:**
- Modify: `public/js/app.js` (новая чистая функция `feedbackLines`, `showFeedback`)
- Test: `tests/app.test.js`

**Interfaces:**
- Produces: `export function feedbackLines(task, partsCorrect) -> string[]` — строки списка `#rules` по порядку:
  для каждого места (в порядке `slots`), если ответ целиком верный **или** в месте есть ошибка — `mark + rule`
  (если правило есть), затем `mark + genderText(task.nounGenders[bi])`; в конце `task.numeralRule`, если не `null`.
  `mark` — `"¹ "`/`"² "` при двух местах, иначе `""`.

- [ ] **Step 1: Тесты** в `tests/app.test.js` на объекте-задании, собранном вручную (без данных):
  ```js
  const two = { parts: [{ slot: "a" }, { slot: "b" }], rules: ["padėti ką? → Galininkas", "ant + Kilmininkas — на чём?"],
                nounGenders: [{ lemma: "knyga", gender: "f" }, { lemma: "stalas", gender: "m" }], numeralRule: null };
  ```
  - `"feedbackLines: right answer lists every place"` —
    `feedbackLines(two, [true, true])` → `["¹ padėti ką? → Galininkas", "¹ knyga — ж. р.", "² ant + Kilmininkas — на чём?", "² stalas — м. р."]`;
  - `"feedbackLines: wrong answer lists only places with a mistake"` — `feedbackLines(two, [true, false])` →
    `["² ant + Kilmininkas — на чём?", "² stalas — м. р."]`;
  - `"feedbackLines: numeral rule once, no marks for one place"` — задание
    `{ parts: [{ slot: "a", numeral: true }, { slot: "a" }], rules: ["yra + Vardininkas — что есть?"], nounGenders: [{ lemma: "mokykla", gender: "f" }], numeralRule: "71: последнее слово — 1 → ед. ч., тот же падеж" }`,
    `partsCorrect [true, true]` → `["yra + Vardininkas — что есть?", "mokykla — ж. р.", "71: последнее слово — 1 → ед. ч., тот же падеж"]`.
- [ ] **Step 2:** `npm test` — FAIL (`feedbackLines` не экспортирована).
- [ ] **Step 3:** реализовать `feedbackLines`; в `showFeedback` собирать предложение с выделенными окончаниями
  при любом ответе (вынести из ветки `!result.correct`), список `#rules` заполнять из `feedbackLines`, таблицы
  `paradigmTables` — только при `!result.correct`.
- [ ] **Step 4:** `npm test` — все PASS.
- [ ] **Step 5: Commit** `feat(app): show the sentence, rules and gender on a right answer too`.

### Task 3: Модуль кнопки со списком

**Files:**
- Create: `public/js/picker.js`
- Modify: `public/sw.js` (`"js/picker.js"` в `PRECACHE`, по алфавиту после `js/paradigm.js`)
- Test: `tests/picker.test.js`

**Interfaces:**
- Produces (чистые, тестируются):
  - `moveIndex(index: number, key: string, count: number) -> number` — `"ArrowDown"`: `min(index + 1, count - 1)`
    (из `-1` → `0`); `"ArrowUp"`: `max(index - 1, 0)`; `"Home"`: `0`; `"End"`: `count - 1`; иначе `index`.
  - `menuShift(left: number, width: number, viewport: number, margin = 8) -> number` — сдвиг списка по горизонтали
    в px: `dx = min(0, viewport - margin - (left + width))`; если `left + dx < margin`, то `dx = margin - left`.
- Produces (DOM, проверяется в браузере, задача 4):
  - `createPicker({ id, label, placeholder, options, onChange }) -> HTMLSpanElement` — `<span class="blank">` с
    `<button type="button" class="pick unset" id={id} lang="lt" aria-label={label} aria-haspopup="listbox"
    aria-expanded="false">`; текст кнопки — `placeholder`, `button.value = ""` до выбора. Выбор слова: текст и
    `value` = слово, снять `unset`, закрыть список, фокус на кнопку, вызвать `onChange()`.
  - `closePicker()` — закрыть открытый список, если он есть.
  - Список: `<ul class="menu" role="listbox">` внутри `.blank`, строки `<li role="option" tabindex="-1">` в порядке
    `options`, `aria-selected` у выбранного; при открытии — сдвиг `menuShift` по `getBoundingClientRect()` и
    `window.innerWidth`, `scrollIntoView({ block: "nearest" })`, фокус на выбранную строку или первую.
  - Закрытие: выбор, Esc (фокус на кнопку), Tab, `pointerdown` вне открытого `.blank`, `resize`. Открытие другой
    кнопки закрывает текущий список. `disabled`-кнопка не открывается.

- [ ] **Step 1: Тесты** `tests/picker.test.js`:
  - `"moveIndex: arrows clamp, Home/End jump, other keys keep"` — `moveIndex(-1,"ArrowDown",5)===0`,
    `moveIndex(4,"ArrowDown",5)===4`, `moveIndex(0,"ArrowUp",5)===0`, `moveIndex(2,"Home",5)===0`,
    `moveIndex(2,"End",5)===4`, `moveIndex(2,"a",5)===2`;
  - `"menuShift: stays when it fits, moves left at the right edge, never past the left margin"` —
    `menuShift(20,150,400)===0`, `menuShift(300,150,400)===-58`, `menuShift(100,500,400)===-92`.
- [ ] **Step 2:** `npm test` — FAIL (нет модуля).
- [ ] **Step 3:** написать `picker.js` (чистые функции + `createPicker`/`closePicker`; обработчики документа
  вешаются при первом вызове `createPicker`, чтобы импорт в node не трогал `document`); добавить путь в `PRECACHE`.
- [ ] **Step 4:** `npm test` — все PASS, включая `sw.test.js`.
- [ ] **Step 5: Commit** `feat(app): picker button with a pop-up list of word forms`.

### Task 4: Кнопка вместо `<select>` в приложении

**Files:**
- Modify: `public/js/app.js` (`formSelect` → `createPicker`, `submit`, `showTask`), `public/style.css`

**Interfaces:**
- Consumes: `createPicker`, `closePicker` из задачи 3; `placeholderWords` из задачи 1.

- [ ] **Step 1:** в `buildSentence` вместо `formSelect` — `createPicker({ id: \`ending-${i}\`, label, placeholder:
  placeholderWords(task)[i], options: options[i], onChange })`, где `label` — как сейчас у `<select>`, а `onChange`
  включает «Проверить», когда у всех `.pick` непустой `value`. В `showTask` фокус на первую `.pick`, `closePicker()`
  перед новым заданием. В `submit` вместо проверки `tagName === "SELECT"` — класс `pick`; `disabled`, классы
  `right`/`wrong`, `aria-invalid` и `.fix` — как сейчас.
- [ ] **Step 2:** CSS: правила `.blank select…` заменить на `.blank .pick…` (шрифт 20 px, `min-height: 40px`,
  `padding: 2px 8px`, `width: auto`, `max-width: 100%`, `margin: 2px 1px`, `display: inline-flex`, `::after` «▾»
  приглушённым 14 px; `unset`/`right`/`wrong`/`disabled` — как у `select`); `.blank { position: relative }`;
  `.menu` и `.menu li` — как в прототипе (`position: absolute`, под кнопкой, фон `--card`, рамка `--line`, тень,
  строки `min-height: 44px`, `white-space: nowrap`, подсветка фокуса/наведения цветом `--accent`).
- [ ] **Step 3:** `npm test` — все PASS.
- [ ] **Step 4: Проверка в браузере** (`/usr/bin/python3 -I -m http.server` из `public/`, ширина окна ~380 px,
  светлая и тёмная тема): пункты Review Focus 1–4; выбор мышью и клавиатурой (Tab → Enter → ↓ → Enter, Esc);
  верный и неверный ответ показывают разбор (задача 2); «Продолжить порцию» и режим ввода окончаний работают
  как раньше. Остановить сервер.
- [ ] **Step 5: Commit** `feat(app): picker buttons in place of selects`.

### Task 5: Документ и публикация

**Files:**
- Modify: `docs/plans/2026-12-18-stage1e-feedback-design.md` (статус «реализовано»),
  `docs/plans/2026-12-09-declension-trainer-design.md` (п. 7.3.1: пометка «заменено этапом 1e»)

- [ ] **Step 1:** обновить оба документа, коммит `docs: stage 1e done`.
- [ ] **Step 2:** спросить пользователя о публикации; после «да» — push по процедуре из памяти проекта
  (`gh auth switch --user Nadir69`, push через `gh auth git-credential`, затем вернуть рабочий аккаунт);
  дождаться зелёного workflow Pages.
- [ ] **Step 3:** пользователь проверяет на телефоне (Firefox, Android).
