# Местоимения, подэтап A (личные и savęs) — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** новый вид задания «Местоимения»: в предложении выбирается (или вводится целиком) форма личного
местоимения или *savęs* в падеже K, N, G, Į или Vt.

**Architecture:** формы — вручную в `data-src/pronouns.yaml` (как числительные), сверка с выгрузкой Викисловаря
тестом; генератор пишет `public/data/pronouns.json`. В `templates.yaml` — новый вид места `{case, pronouns, rule}`;
такие шаблоны берёт только вид `pronoun` (как шаблоны с числительным — только вид `numeral`). В приложении —
ветка «местоимение» в `fill.js` (отбор), `tasks.js` (задание, список, перевод), `paradigm.js` (таблица), `app.js`
(разбор, загрузка, флажок).

**Tech Stack:** ванильный JS (ES-модули, `node --test`), Python 3.11 генератор (pytest, PyYAML).

**Spec:** `docs/plans/2026-12-18-pronouns-design.md`

## Global Constraints

- Падежи заданий с местоимениями — K, N, G, Į, Vt; **V запрещён** (проверка генератора).
- Фильтр «Число»: `sg` → *aš, tu, jis, ji*; `pl` → *mes, jūs, jie, jos*; *savęs* — при любом значении.
- Двойственное число не берётся; притяжательные не трогаются.
- Варианты (*manimi / manim*, *tavimi / tavim*, *savimi / savim*, *manyje / many*, *tavyje / tavy*, *savyje / savy*)
  — все в `accepted`, первым — полная форма.
- Рамка до выбора — Vardininkas; у *savęs* — *savęs*. Vardininkas в неверные варианты не берётся.
- «Ввод окончания» для местоимения — ввод целой формы (`prefix: ""`).
- Таблица при ошибке — все падежи местоимения одним столбцом, строка падежа задания выделена.
- Флажок «Местоимения» (`value="pronoun"`) после «Числительное + сущ.», по умолчанию снят.
- Без новых зависимостей. Каждый новый файл в `public/` — в `PRECACHE` (`public/sw.js`, проверяет `tests/sw.test.js`).
- Команды: `npm test` (сейчас 107 проходят); `.venv/bin/python -m pytest -q` (сейчас 131); сборка данных:
  `.venv/bin/python tools/build_data.py --only data-src/stage1-words.txt --hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT`.
- Коммиты — автор из `git log -1` этого репозитория, строка `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  Имя рабочего аккаунта в отслеживаемые файлы не писать.

## Review Focus

1. Предложение начинается с местоимения (*Tavyje yra kažkas ypatingo.*): рамка первой, после ответа слово с
   заглавной (тест `resolve` в задаче 4 + проверка в браузере, задача 5).
2. Фильтр «мн.» и шаблон только с *savęs*: задания всё равно есть (тест в задаче 3).
3. Только Vardininkas + только «Местоимения» → пустая порция и прежнее сообщение (тест в задаче 3).
4. Вариант формы: ввод *manim* засчитан; в списке выбора *manim* никогда не стоит неверным рядом с *manimi*
   (тест в задаче 4).
5. Русский перевод: нет «о мне», «в мне», «с мне», «к ему» — предлог с формой без *н-* (тест в задаче 2 по всем
   шаблонам × всем допустимым местоимениям).

---

### Task 1: Формы местоимений и их сверка

**Files:**
- Create: `data-src/pronouns.yaml`, `tools/pronouns.py`, `tools/tests/test_pronouns.py`
- Modify: `tools/build_data.py`, `public/sw.js`
- Generated: `public/data/pronouns.json`, `report.md`

**Interfaces:**
- Produces: `load_pronouns(path) -> list[dict]` (добавляет `id = "pron_" + lemma`), `validate_pronouns(items) -> list[str]`,
  `kaikki_pronoun_forms(dump_path, lemma) -> {(number|None, case): [forms]}` в `tools/pronouns.py`.
- Запись (и в JSON): `{id, lemma, person: 1|2|3|null, number: "sg"|"pl"|null, gender: "m"|"f"|null,
  forms: {V?, K, N, G, Į, Vt}, ru_forms: {им?, род, дат, вин, тв, пр}, ru_forms_n?: {род, дат, вин, тв, пр}}`.
  Ячейка формы — строка или список вариантов. У *savęs* нет `V` и `им`; `ru_forms_n` — только у 3-го лица
  (форма после предлога). В JSON поле `source` не пишется.

- [ ] **Step 1: тесты** `tools/tests/test_pronouns.py`:
  - `test_real_file_valid`: `validate_pronouns(load_pronouns(ROOT/"data-src/pronouns.yaml")) == []`, лемм ровно
    `{aš, tu, jis, ji, mes, jūs, jie, jos, savęs}`;
  - `test_variants_full_form_first`: `aš.forms["Į"] == ["manimi", "manim"]`, `aš.forms["Vt"] == ["manyje", "many"]`,
    `savęs.forms["Į"] == ["savimi", "savim"]`; `"V" not in savęs.forms`;
  - `test_validation_catches_problems`: копия с удалённым `K` у *tu*, с `V` у *savęs*, с `number: "du"` — по
    сообщению на каждую;
  - `test_matches_wiktionary` (`pytest.skip`, если нет `.cache/kaikki-lt.jsonl`): для каждой записи множество форм
    каждого падежа (без ударений, `lt_text.strip_accents`) равно множеству из выгрузки: личные — запись `pos == "pron"`
    этой леммы, теги падежа + `singular`/`plural` по `number` записи (двойственное без тега числа отбрасывается);
    *savęs* — теги падежа без числа, форма `-` отбрасывается. Порядок вариантов — как в выгрузке.
- [ ] **Step 2:** `.venv/bin/python -m pytest -q tools/tests/test_pronouns.py` → FAIL (нет модуля).
- [ ] **Step 3:** `data-src/pronouns.yaml` (шапка-комментарий, `source:` со ссылкой en.wiktionary.org на каждое слово).
  Формы (из выгрузки, проверено 2026-12-18), порядок V K N G Į Vt:
  - aš: aš, manęs, man, mane, [manimi, manim], [manyje, many]; mes: mes, mūsų, mums, mus, mumis, mumyse
  - tu: tu, tavęs, tau, tave, [tavimi, tavim], [tavyje, tavy]; jūs: jūs, jūsų, jums, jus, jumis, jumyse
  - jis: jis, jo, jam, jį, juo, jame; jie: jie, jų, jiems, juos, jais, juose
  - ji: ji, jos, jai, ją, ja, joje; jos: jos, jų, joms, jas, jomis, jose
  - savęs: —, savęs, sau, save, [savimi, savim], [savyje, savy]

  Русские формы — таблица п. 1 проекта: в `ru_forms` форма без предлога, в `ru_forms_n` — после предлога
  (*него, нему, него, ним, нём*; *неё, ней, неё, ней, ней*; *них, ним, них, ними, них*); `пр` в `ru_forms` у 3-го
  лица — тоже с *н-* (*нём, ней, них*). `tools/pronouns.py` — по образцу `tools/numerals.py`.
- [ ] **Step 4:** `pytest -q tools/tests/test_pronouns.py` → PASS (сверка с выгрузкой не пропущена — выгрузка есть).
- [ ] **Step 5:** `tools/build_data.py`: загрузить, проверить (проблемы → `sys.exit`, как у числительных), писать
  `public/data/pronouns.json` через `_write_json`; формы — в орфографическую проверку (`checks`, ячейка
  `pron/<case>`); раздел отчёта «Местоимения» — таблица `лемма | V | K | N | G | Į | Vt` (варианты через « / »,
  у *savęs* V = «—») и источники. `public/sw.js`: `"data/pronouns.json"` после `"data/numerals.json"`.
- [ ] **Step 6:** собрать данные; `pytest -q` → PASS; `npm test` → PASS; в `report.md` раздел «Местоимения», ни одной
  формы местоимения в «Не прошли ispell-lt».
- [ ] **Step 7: commit** `pronouns: forms of personal pronouns and savęs, checked against Wiktionary`.

### Task 2: Шаблоны с местоимениями

**Files:**
- Modify: `tools/templates.py`, `tools/russian.py`, `tools/build_data.py`, `data-src/templates.yaml`,
  `tools/tests/test_templates.py`, `tools/tests/test_russian.py`, `public/js/fill.js`, `tests/fill.test.js`
- Generated: `public/data/templates.json`, `report.md`

**Interfaces:**
- Consumes: записи задачи 1.
- Produces:
  - место шаблона `{case: K|N|G|Į|Vt, pronouns: [lemma, …], rule}` — без `sem`, `number`, `exclude`; в шаблоне с
    местоимением ровно одно место;
  - `has_pronoun(template) -> bool` (есть место с ключом `pronouns`);
  - `validate_templates(templates, nouns, pronouns=())`;
  - русский токен места с местоимением: `{a:<падеж>}` или `{a:<падеж>+н}`, падеж из `род дат вин тв пр`;
    `+н` берёт `ru_forms_n[падеж]`, если он есть, иначе `ru_forms[падеж]`; у места с существительным `+н` — ошибка;
  - заполнение места местоимением в Python: `{"pronoun": rec}`; `render_ru` и `lt_sentence` его понимают.

- [ ] **Step 1: тесты.** `test_templates.py`:
  - `test_all_templates_valid`: `len(TEMPLATES) == 56`, `validate_templates(TEMPLATES, NOUNS, PRONOUNS) == []`;
  - `test_pronoun_slot_validation`: по ошибке на: `case: V`; неизвестная лемма `mano`; пустой `pronouns`; второе
    место в шаблоне с местоимением; `{a:им}`; `+н` у места с существительным;
  - `test_every_pronoun_template_translates`: для каждого шаблона с местоимением и каждой допустимой леммы
    `render_ru` без `{`; если слово перед токеном места в `ru` — русский предлог (`к с без о в у для от до за про`),
    то токен — `пр` или с `+н`; у 3-го лица слово в скобках после предлога начинается с «н»; нет `"о (мне)"` и
    `"в (мне)"`. `"Иду к (нему)."` получается для `pr_pas` + *jis*.
  - `tests/fill.test.js`: `noun, combo and numeral kinds never use pronoun templates` — по 200 заданий каждого вида
    на данных с шаблонами задачи 2, ни у одного `hasPronoun(T(spec.templateId))`.
  - `test_russian.py`: `render_ru(pr_be, {"a": {"pronoun": jis}}) == "Без (него) не могу."`,
    `render_ru(pr_laukiu, {"a": {"pronoun": tu}}) == "Жду (тебя)."`.
- [ ] **Step 2:** `pytest -q tools/tests/test_templates.py tools/tests/test_russian.py` → FAIL.
- [ ] **Step 3:** `tools/templates.py`, `tools/russian.py` — по Interfaces. `sample_fills` для шаблона с местоимением
  возвращает по одному заполнению на каждую допустимую лемму (в порядке списка); `_templates_section` для такого
  шаблона не зовёт `eligible_nouns` (у места нет `sem`), пишет «Местоимения: <список>» и печатает все примеры
  (контрольная точка проекта, п. 2). `public/js/fill.js`: `export const hasPronoun = (template) =>
  Object.values(template.slots).some((s) => Array.isArray(s.pronouns))`; в `makeBatch` шаблоны с `hasPronoun` не
  попадают в `plain` и в `withNumeral`.
- [ ] **Step 4:** `data-src/templates.yaml` — 15 шаблонов в конце файла (исполнитель может заменить предложение
  равноценным, сохранив падеж и правило, и пишет об этом в отчёте исполнения):

  | id | lt | ru | case | pronouns | rule |
  |---|---|---|---|---|---|
  | pr_laukiu | Laukiu {a}. | Жду {a:род}. | K | tu jis ji jūs jie jos | laukti ko? → Kilmininkas |
  | pr_be | Be {a} negaliu. | Без {a:род+н} не могу. | K | tu jis ji jūs jie jos | be + Kilmininkas — без кого? |
  | pr_nemato | Jis nemato {a} veidrodyje. | Он не видит {a:вин} в зеркале. | K | savęs | nematyti ko? → Kilmininkas |
  | pr_paskambinau | Paskambinau {a}. | Я позвонил {a:дат}. | N | tu jis ji jūs jie jos | paskambinti kam? → Naudininkas |
  | pr_padekojau | Padėkojau {a}. | Я поблагодарил {a:вин}. | N | tu jis ji jūs jie jos | padėkoti kam? → Naudininkas |
  | pr_nupirko | Jis nupirko {a} dovaną. | Он купил {a:дат} подарок. | N | aš tu jis ji mes jūs jie jos savęs | nupirkti kam? → Naudininkas |
  | pr_pas | Einu pas {a}. | Иду к {a:дат+н}. | G | tu jis ji jūs jie jos | pas + Galininkas — к кому? |
  | pr_apie | Galvoju apie {a}. | Думаю о {a:пр}. | G | tu jis ji jūs jie jos | apie + Galininkas — о ком? |
  | pr_pasakoja | Ji pasakoja apie {a}. | Она рассказывает о {a:пр}. | G | tu jis ji mes jūs jie jos savęs | apie + Galininkas — о ком? |
  | pr_myli | Jis myli {a}. | Он любит {a:вин}. | G | aš tu ji mes jūs jie jos savęs | mylėti ką? → Galininkas |
  | pr_su | Kalbu su {a}. | Говорю с {a:тв+н}. | Į | tu jis ji jūs jie jos | su + Įnagininkas — с кем? |
  | pr_pasitikiu | Pasitikiu {a}. | Доверяю {a:дат}. | Į | tu jis ji jūs jie jos | pasitikėti kuo? → Įnagininkas |
  | pr_didziuojasi | Jis didžiuojasi {a}. | Он гордится {a:тв}. | Į | aš tu ji mes jūs jie jos savęs | didžiuotis kuo? → Įnagininkas |
  | pr_ypatingo | {a} yra kažkas ypatingo. | В {a:пр} есть что-то особенное. | Vt | tu jis ji jūs jie jos | kur? → Vietininkas |
  | pr_savyje | Ji viską laiko {a}. | Она всё держит в {a:пр}. | Vt | savęs | laikyti kur? → Vietininkas |

  *aš* не стоит после русских «о», «в» (там «обо мне», «во мне»). Подлежащее 1-го лица — без *aš, mes*.
- [ ] **Step 5:** собрать данные (с `--hunspell-dict`: фиксированные слова шаблонов проходят ispell-lt);
  `pytest -q` → PASS; `npm test` → PASS (в том числе новый тест `fill.test.js`).
- [ ] **Step 6: commit** `templates: pronoun places, 15 pronoun sentences, Russian н-forms`.

### Task 3: Отбор заданий вида «Местоимения»

**Files:**
- Modify: `public/js/fill.js`, `public/js/storage.js`
- Test: `tests/fill.test.js`, `tests/storage.test.js`

**Interfaces:**
- Consumes: `pronouns.json` (задача 1), места `{case, pronouns, rule}` (задача 2).
- Produces:
  - `index(raw)` принимает `raw.pronouns` (может отсутствовать → `[]`), возвращает ещё `pronouns` и
    `pronounByLemma: Map<lemma, rec>`; записи — в `byId`;
  - `hasPronoun(template) -> boolean` — уже есть (задача 2);
  - `pronounFitsNumber(pron, number: "sg"|"pl"|"both") -> boolean` (`pron.number === null` → `true`);
  - вид `"pronoun"` в `makeTask`/`makeBatch`; спецификация `{key, templateId, kind: "pronoun", blanks: [name],
    fills: {[name]: {pronounId}}}`; ключ — `${templateId}|pronoun|${name}|${name}=${pronounId}`;
  - `storage.js`: `KINDS` включает `"pronoun"`; `DEFAULT_SETTINGS.kinds` не меняется.

- [ ] **Step 1: тесты** `tests/fill.test.js` (данные — с `pronouns: load("pronouns")`):
  - `pronoun kind uses only pronoun templates` — 200 заданий `pronoun`, все с `hasPronoun`;
  - `pronoun kind respects the number filter; savęs passes any` — `number: "pl"`: все `pronounId` из
    `{mes, jūs, jie, jos, savęs}`, и среди шаблонов встречается `pr_nemato`;
  - `pronoun lemma comes from the place's list` — у каждого задания лемма ∈ `slot.pronouns`;
  - `pronoun kind with only Vardininkas gives an empty batch` — `cases: ["V"]`, `kinds: ["pronoun"]` → `[]`;
  - `index without pronouns still works` — `index({nouns, adjectives, templates})` не падает, `pronouns` пуст.
  - `tests/storage.test.js`: `loadSettings` сохраняет `kinds: ["pronoun"]`; неизвестный вид по-прежнему отбрасывается.
- [ ] **Step 2:** `npm test` → новые тесты FAIL.
- [ ] **Step 3:** реализовать по Interfaces. В `makeBatch` шаблоны вида `pronoun` — с `hasPronoun` и падежом места в
  `settings.cases`; `makeTask(template, "pronoun", …)` берёт случайную лемму из `slot.pronouns`, прошедшую
  `pronounFitsNumber`, иначе `null`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: commit** `fill: pronoun task kind with number and case filters`.

### Task 4: Задание, список, перевод, таблица, разбор

**Files:**
- Modify: `public/js/tasks.js`, `public/js/paradigm.js`, `public/js/app.js` (только `feedbackLines`)
- Test: `tests/tasks.test.js`, `tests/paradigm.test.js`, `tests/app.test.js`

**Interfaces:**
- Consumes: задача 3.
- Produces (из `resolve` для места с местоимением):
  - часть: `{slot, wordId: pron.id, prefix: "", accepted, primary, vForm, pronoun: true}`, `vForm` — первая форма
    `forms.V`, у *savęs* — `forms.K`;
  - подсказка: `{base: pron.lemma, number: null, caseName}`;
  - `nounGenders[i] = null`; `feedbackLines` для `null` строку рода не пишет;
  - `ru` — токен `{a:<падеж>}` / `{a:<падеж>+н}` по правилу задачи 2 (`ru_forms_n` при `+н`, если есть), в скобках;
  - `paradigmTables` для места с местоимением: `{blank, title: lemma, columns: ["all"], labels: {all: ""}, rows}` —
    строки по `CASES`, которые есть в `forms`, ячейка `[{forms: asList(cell).map((f) => ({stem: "", ending: f}))}]`,
    `isTaskCase` у падежа задания.

- [ ] **Step 1: тесты.** `tests/tasks.test.js`:
  - `pronoun task: parts, hint, placeholder, translation` — `pr_pas` + *jis*: `parts[0].accepted == ["jį"]`,
    `prefix == ""`, `vForm == "jis"`, `hints[0].base == "jis"`, `ru == "Иду к (нему)."`;
  - `savęs placeholder is savęs` — `pr_nemato`: `placeholderWords(task) == ["savęs"]`;
  - `pronoun options: K/G pair and other gender are always there, no V, no variant of the answer` — для `pr_pas` + *jis*
    на 50 seed: в списке `jį`, `jo`, `ją`; нет `jis`; 5 вариантов. `pr_didziuojasi` + *aš* на 50 seed: в списке
    `manimi`, нет `manim`, нет `aš`;
  - `pronoun ending mode takes the whole word and every variant` — `checkAnswer(task, {mode: "ending", values: ["manim"]})`
    верно для `pr_didziuojasi` + *aš*; `["manimi"]` — тоже;
  - `sentence-initial pronoun blank` — `pr_ypatingo` + *tu*: `tokens[0]` — объект `{blank: 0}`, `primaryFull == "tavyje"`.
  - `tests/paradigm.test.js`: `pronoun table: all cases, one column, task case marked` — `pr_pas` + *aš*, ответ
    неверный: 6 строк, у строки `G` `isTaskCase`, ячейка `Į` — `manimi` и `manim`; для *savęs* — 5 строк без `V`.
  - `tests/app.test.js`: `feedbackLines: pronoun place has a rule line and no gender line` — верный ответ на `pr_pas`
    → ровно `["pas + Galininkas — к кому?"]`.
- [ ] **Step 2:** `npm test` → новые тесты FAIL.
- [ ] **Step 3:** `tasks.js`: ветка местоимения в `slotWords`/`resolve`/`renderRu`; `pronounWrongWords(part, caseId, pron,
  data, rng)` — группы по порядку: [парная форма K↔G, если падеж K или G], [тот же падеж другого рода — запись с тем
  же `person === 3` и `number`, другим `gender`], [остальные падежи кроме V и падежа задания, перемешаны]; как
  сейчас — без повторов и без форм из `accepted` (`normalize`). Первые две группы не перемешиваются между собой
  после третьей, чтобы `slice(0, 4)` их не отрезал. `paradigm.js` и `feedbackLines` — по Interfaces.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: commit** `tasks: pronoun parts, options, translation, forms table and feedback`.

### Task 5: Экран: флажок, загрузка, ввод целой формы; проверка в браузере

**Files:**
- Modify: `public/index.html`, `public/js/app.js`, `docs/plans/2026-12-18-pronouns-design.md`,
  `docs/plans/2026-12-09-declension-trainer-design.md`

- [ ] **Step 1:** `index.html`: `<label class="opt"><input type="checkbox" name="kinds" value="pronoun"> Местоимения</label>`
  после «Числительное + сущ.». `app.js`: загрузка `load("pronouns")` в `Promise.all` и передача в `index`; в
  `buildEndingRows` у части с `pronoun` — `aria-label` `Форма: <лемма>` (без «Окончание»); остальное не меняется.
- [ ] **Step 2:** `npm test` → PASS; `pytest -q` → PASS.
- [ ] **Step 3: проверка в браузере** (headless Chrome по CDP, как в этапе 1e; 380 px тёмная и светлая, 320 px):
  только «Местоимения», все падежи, «оба»: 10 заданий подряд — рамка показывает лемму, список с 5 формами, верный
  ответ → правило без таблицы, неверный → таблица из 5–6 строк с выделенной строкой; `pr_ypatingo` — после ответа
  предложение с заглавной; «Ввод окончания»: поле без основы, `manim` засчитан; «мн.» — только *mes, jūs, jie, jos,
  savęs*; продолжение порции после перезагрузки; старые виды — без изменений.
- [ ] **Step 4:** документы: в проекте статус «утверждено 2026-12-18; подэтап A реализован»; в основном документе
  запись этапа — «подэтап A реализован (дата)»; замены предложений (если были) — в проект, п. 2.
- [ ] **Step 5: commit** `app: pronouns checkbox, data loading, whole-form input label`.
