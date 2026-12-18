# Местоимения, подэтап C (kas, niekas, koks, kuris, kiekvienas) — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** новая тренировка «Вопросительные и отрицательные»: в своих предложениях — форма *kas/niekas* (одно
слово) или *koks/kuris/kiekvienas* вместе с существительным.

**Architecture:** *kas, niekas* — новые записи в `data-src/pronouns.yaml` (механика подэтапа A); *koks, kuris,
kiekvienas* — новые записи в `data-src/demonstratives.yaml` (форма записи прилагательного, механика B). Шаблоны C
помечены `question: true` и берутся только новым видом `question`; виды `pronoun` и `demonstrative` их не берут.
Место «+ сущ.» получает необязательный список `demonstratives` (по умолчанию — *tas, šis, šitas*). Русский перевод
у *kas/niekas* — готовым текстом через новый токен `{a="кем"}`.

**Tech Stack:** ванильный JS (ES-модули, `node --test`), Python 3.11 генератор (pytest, PyYAML, pymorphy).

**Spec:** `docs/plans/2026-12-18-pronouns-stageC-design.md` (механика — `2026-12-18-pronouns-design.md`, подэтапы A и
B: `2026-12-18-pronouns-stageA-plan.md`, `2026-12-18-pronouns-stageB-plan.md`)

## Global Constraints

- Флажок «Вопросительные и отрицательные» (`value="question"`) после «Указательные + сущ.», по умолчанию снят.
  Флажки «Местоимения» и «Указательные + сущ.» и их предложения не меняются; задания B — по-прежнему только
  *tas, šis, šitas*.
- *kas, niekas*: падежи K, N, G, Į, Vt (V запрещён); фильтр «Число» пропускает всегда; ввод — целое слово.
  *kas* K — только *ko* (без *kieno*); *niekas* K — только *nieko* (без *niekieno*).
- *koks, kuris, kiekvienas* + сущ.: все шесть падежей; основа «Ввода окончания» `kok` / `kur` / `kiekvien`;
  *kiekvienas* — только в предложениях с `number: sg`.
- Варианты: *niekuo / nieku* (Į), *kurioms / kuriom* (N ж. мн.), *kuriomis / kuriom* (Į ж. мн.),
  *kiekviename / kiekvienam* (Vt м. ед.) — все засчитываются, первой — полная. *kiekviename* нет в Викисловаре:
  задокументированное исключение (источник — урок elon.io «kiekvienas, visas, kitas, pats»).
- Русский: *koks* → «какой», *kuris* → «который», *kiekvienas* → «каждый» (согласуются, как прилагательные);
  у *kas/niekas* перевод — готовым текстом в шаблоне.
- Старые виды заданий, сохранённые настройки и порции не меняются. Без новых зависимостей.
- Команды: `npm test` (сейчас 141); `.venv/bin/python -m pytest -q` (сейчас 149); сборка:
  `.venv/bin/python tools/build_data.py --only data-src/stage1-words.txt --hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT`.
- Коммиты — автор из `git log -1`, строка `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; имя рабочего
  аккаунта в отслеживаемые файлы не писать; push — только контроллер после итоговой проверки (согласие есть).

## Review Focus

1. Утечка между тренировками: задание «Местоимения» с *kas* или «Указательные + сущ.» с *koks*; задание
   «Вопросительные» из предложения A/B (тест в задаче 3 по 300 заданиям каждого вида).
2. Пропуск в начале вопроса (*Ko lauki?*, *Kokią knygą pirksi?*): рамка первой, после ответа — заглавная, вопросительный
   знак на месте (тест `resolve` в задаче 4 + браузер в задаче 5).
3. Совпадающие написания (*kokia* = V и Į ж. ед.; *kurios* = K ж. ед. и V ж. мн.; *kiekvieną* = G м. и ж.): в списке
   нет повторов и неверного варианта, равного засчитываемому (тест в задаче 4 по всем шаблонам C).
4. Фильтр «мн.»: *kas/niekas* проходят, предложения *kiekvienas* (только ед.) — нет; порция собирается (задача 3).
5. Русский готовым текстом: нет «(кем)» вместо «(Кем)» в начале — заглавная после скобки (тест в задаче 2/4).

---

### Task 1: Формы пяти местоимений

**Files:**
- Modify: `data-src/pronouns.yaml`, `tools/pronouns.py`, `tools/tests/test_pronouns.py`,
  `data-src/demonstratives.yaml`, `tools/demonstratives.py`, `tools/tests/test_demonstratives.py`
- Generated: `public/data/pronouns.json`, `public/data/demonstratives.json`, `report.md`

**Interfaces:**
- Produces:
  - записи *kas*, *niekas* в `pronouns.yaml`: `person: null, number: null, gender: null`, `forms` со всеми шестью
    падежами, **без** `ru_forms`/`ru_forms_n`; id `pron_kas`, `pron_niekas`; `validate_pronouns` принимает их
    (набор лемм `LEMMAS` дополнен; для *kas/niekas* `ru_forms` запрещены, у остальных — как раньше);
  - записи *koks* (ж. *kokia*, «какой»), *kuris* (*kuri*, «который»), *kiekvienas* (*kiekviena*, «каждый») в
    `demonstratives.yaml`, id `dem_koks`, `dem_kuris`, `dem_kiekvienas`; `validate_demonstratives` принимает шесть
    лемм; `kaikki_demonstrative_forms` ищет и в `pos == "adj"` (*koks* — под `adj`).
- Формы (из выгрузки, проверено 2026-12-18), порядок V K N G Į Vt:
  - kas: kas, ko, kam, ką, kuo, kame; niekas: niekas, nieko, niekam, nieką, [niekuo, nieku], niekame
  - koks м. ед.: koks, kokio, kokiam, kokį, kokiu, kokiame; м. мн.: kokie, kokių, kokiems, kokius, kokiais, kokiuose
  - kokia ж. ед.: kokia, kokios, kokiai, kokią, kokia, kokioje; ж. мн.: kokios, kokių, kokioms, kokias, kokiomis, kokiose
  - kuris м. ед.: kuris, kurio, kuriam, kurį, kuriuo, kuriame; м. мн.: kurie, kurių, kuriems, kuriuos, kuriais, kuriuose
  - kuri ж. ед.: kuri, kurios, kuriai, kurią, kuria, kurioje; ж. мн.: kurios, kurių, [kurioms, kuriom], kurias,
    [kuriomis, kuriom], kuriose
  - kiekvienas м. ед.: kiekvienas, kiekvieno, kiekvienam, kiekvieną, kiekvienu, [kiekviename, kiekvienam];
    м. мн.: kiekvieni, kiekvienų, kiekvieniems, kiekvienus, kiekvienais, kiekvienuose
  - kiekviena ж. ед.: kiekviena, kiekvienos, kiekvienai, kiekvieną, kiekviena, kiekvienoje; ж. мн.: kiekvienos,
    kiekvienų, kiekvienoms, kiekvienas, kiekvienomis, kiekvienose

- [ ] **Step 1: тесты.** `test_pronouns.py`: `test_real_file_valid` — лемм ровно 11; `test_question_pronouns` —
  `kas.forms["K"] == "ko"`, `niekas.forms["Į"] == ["niekuo", "nieku"]`, нет `ru_forms` у обоих, `person/number/
  gender` — `None`; проверка ловит `ru_forms` у *kas*; `test_matches_wiktionary` для *kas/niekas* сравнивает клетки
  `singular` и отбрасывает *kieno*, *niekieno*. `test_demonstratives.py`: лемм ровно 6; `stem_prefix` `kok`, `kur`,
  `kiekvien`; `kiekvienas.forms["m"]["sg"]["Vt"] == ["kiekviename", "kiekvienam"]`; сверка с Викисловарём — с
  исключением `EXTRA = {("kiekvienas", "m", "sg", "Vt"): ["kiekviename"]}` (комментарий с источником): ожидаемое
  множество = выгрузка ∪ EXTRA, порядок — EXTRA первым.
- [ ] **Step 2:** `pytest -q tools/tests/test_pronouns.py tools/tests/test_demonstratives.py` → FAIL.
- [ ] **Step 3:** данные и проверки по Interfaces; `source` — ссылки en.wiktionary.org (у *kiekvienas* ещё ссылка
  elon.io).
- [ ] **Step 4:** тесты → PASS; собрать данные; `pytest -q` и `npm test` → PASS; в отчёте новые строки в разделах
  «Местоимения» и «Указательные местоимения», ни одной новой формы в «Не прошли ispell-lt» (если ispell отклоняет
  *nieku* или *kuriom* — это допустимые варианты, перечислить в отчёте исполнения, не удалять).
- [ ] **Step 5: commit** `pronouns: forms of kas, niekas, koks, kuris, kiekvienas`.

### Task 2: Шаблоны C, токен готового перевода, список местоимений у места

**Files:**
- Modify: `tools/templates.py`, `tools/russian.py`, `tools/build_data.py`, `data-src/templates.yaml`,
  `tools/tests/test_templates.py`, `tools/tests/test_russian.py`, `public/js/fill.js`, `tests/fill.test.js`
- Generated: `public/data/templates.json`, `report.md`

**Interfaces:**
- Consumes: записи задачи 1.
- Produces:
  - поле шаблона `question: true` — шаблон тренировки C; у такого шаблона ровно одно место: либо
    `{case, pronouns: [kas] | [niekas], rule}` (одна лемма), либо `{case, nouns, number, demonstrative: true,
    demonstratives: [koks, kuris] | [kiekvienas], rule}`;
  - обычные (не `question`) шаблоны не могут использовать *kas, niekas, koks, kuris, kiekvienas*;
  - место «+ сущ.» с необязательным `demonstratives: [lemma, …]` (известные леммы задачи 1, без повторов); без
    списка — `DEFAULT_DEMONSTRATIVES = ("tas", "šis", "šitas")` (Python) / `["tas", "šis", "šitas"]` (JS,
    экспорт из `fill.js`);
  - русский токен готового текста `{a="кем"}` → `(кем)`; разрешён только у места с *kas/niekas*, и у такого места
    обязателен (у них нет `ru_forms`); Python: `parse_ru_token` → `("literal", name, text)`; JS — то же в `renderRu`;
  - JS: `export const isQuestion = (t) => t.question === true`; виды `pronoun` и `demonstrative` не берут шаблоны с
    `isQuestion` (и в `makeBatch`, и в `makeTask`); `makeDemonstrativeTask` берёт местоимение из списка места
    (`slot.demonstratives ?? DEFAULT_DEMONSTRATIVES`).

- [ ] **Step 1: тесты.** `test_templates.py`: `len(TEMPLATES) == 104`, всё валидно; `test_question_validation` — по
  ошибке на: *kas* в шаблоне без `question`; *koks* в месте шаблона B; `question` с двумя леммами в `pronouns`;
  `{a:дат}` у места с *kas*; `{a="кем"}` у места с *jis*; неизвестная лемма в `demonstratives`;
  `test_default_demonstratives` — `sample_fills` у `dm_*` даёт только *tas/šis/šitas*, у `q_kiekvienam` — только
  *kiekvienas*; `test_question_samples` — у каждого шаблона C примеры есть, `render_ru` без `{`.
  `test_russian.py`: `render_ru(q_kalbejai, kas) == "С (кем) ты говорил?"`; `render_ru(q_lauki, kas) ==
  "(Кого) ты ждёшь?"`; `render_ru(q_kuriam, {draugas, sg, kuris}) == "(Которому другу) ты позвонил?"`.
  `tests/fill.test.js`: `pronoun and demonstrative kinds never use question templates` (по 300 заданий);
  `demonstrative kind still picks only tas/šis/šitas`.
- [ ] **Step 2:** тесты → FAIL.
- [ ] **Step 3:** реализовать по Interfaces; `_templates_section` печатает для шаблонов C все примеры (как для A и B).
- [ ] **Step 4:** `data-src/templates.yaml` — 29 шаблонов в конце, блок с шапкой-комментарием; у всех `question: true`.
  Предложения не менять без пользователя; если ispell-lt отклоняет слово — BLOCKED со словом.

  *kas / niekas* (место `a`, `pronouns: [<лемма>]`):

  | id | lt | ru | case | лемма | rule |
  |---|---|---|---|---|---|
  | q_lauki | {a} lauki? | {a="кого"} ты ждёшь? | K | kas | laukti ko? → Kilmininkas |
  | q_be | Be {a} negali gyventi? | Без {a="чего"} ты не можешь жить? | K | kas | be + Kilmininkas — без чего? |
  | q_nemaciau | {a} nemačiau. | Я {a="ничего"} не видел. | K | niekas | nematyti ko? → Kilmininkas |
  | q_nelaukiu | {a} nelaukiu. | Я {a="никого"} не жду. | K | niekas | nelaukti ko? → Kilmininkas |
  | q_paskambinai | {a} paskambinai? | {a="кому"} ты позвонил? | N | kas | paskambinti kam? → Naudininkas |
  | q_ruosiesi | {a} ruošiesi? | К {a="чему"} ты готовишься? | N | kas | ruoštis kam? → Naudininkas |
  | q_nesakiau | {a} nesakiau. | Я {a="никому"} не сказал. | N | niekas | sakyti kam? → Naudininkas |
  | q_matai | {a} matai? | {a="что"} ты видишь? | G | kas | matyti ką? → Galininkas |
  | q_galvoji | Apie {a} galvoji? | О {a="чём"} ты думаешь? | G | kas | apie + Galininkas — о чём? |
  | q_pas | Pas {a} eini? | К {a="кому"} ты идёшь? | G | kas | pas + Galininkas — к кому? |
  | q_negalvoju | Apie {a} negalvoju. | Я {a="ни о чём"} не думаю. | G | niekas | apie + Galininkas — о чём? |
  | q_kalbejai | Su {a} kalbėjai? | С {a="кем"} ты говорил? | Į | kas | su + Įnagininkas — с кем? |
  | q_vaziuoji | {a} važiuoji? | На {a="чём"} ты едешь? | Į | kas | važiuoti kuo? → Įnagininkas |
  | q_nekalbejau | Su {a} nekalbėjau. | Я {a="ни с кем"} не говорил. | Į | niekas | su + Įnagininkas — с кем? |
  | q_nesidomiu | {a} nesidomiu. | Я {a="ничем"} не интересуюсь. | Į | niekas | domėtis kuo? → Įnagininkas |
  | q_kame | {a} problema? | В {a="чём"} проблема? | Vt | kas | kame? → Vietininkas |

  *koks / kuris / kiekvienas* + сущ. (место `a`, `demonstrative: true`):

  | id | lt | ru | case | number | demonstratives | nouns | rule |
  |---|---|---|---|---|---|---|---|
  | q_patinka | {a} tau patinka? | {a:им} тебе {нравится\|нравятся:a}? | V | any | koks kuris | knyga gėlė parkas koncertas dovana | patikti: kas? → Vardininkas |
  | q_gauna | {a} gauna dovaną. | {a:им} {получает\|получают:a} подарок. | V | sg | kiekvienas | mergaitė draugas kolega | kas? → Vardininkas |
  | q_ieskai | {a} ieškai? | {a:вин} ты ищешь? | K | any | koks kuris | knyga dovana lova | ieškoti ko? → Kilmininkas |
  | q_is | Iš {a} grįžai? | {из\|с@a} {a:род} ты вернулся? | K | sg | koks kuris | parduotuvė mokykla parkas miškas | iš + Kilmininkas — откуда? |
  | q_kuriam | {a} paskambinai? | {a:дат} ты позвонил? | N | any | koks kuris | draugas kolega mergaitė | paskambinti kam? → Naudininkas |
  | q_kiekvienam | Nupirkau dovaną {a}. | Я купил подарок {a:дат}. | N | sg | kiekvienas | draugas kolega mergaitė | nupirkti kam? → Naudininkas |
  | q_pirksi | {a} pirksi? | {a:вин} ты купишь? | G | any | koks kuris | knyga dovana gėlė lova stalas | pirkti ką? → Galininkas |
  | q_i | Į {a} eini? | {в\|на@a} {a:вин} ты идёшь? | G | sg | koks kuris | parduotuvė mokykla parkas koncertas | į + Galininkas — куда? |
  | q_diena | {a} einu į parką. | {a:вин} я хожу в парк. | G | sg | kiekvienas | diena | kada? → Galininkas (kiekvieną dieną) |
  | q_su | Su {a} kalbėjai? | С {a:тв} ты говорил? | Į | any | koks kuris | draugas kolega mergaitė | su + Įnagininkas — с кем? |
  | q_kokiu | {a} važiuosi? | На {a:пр} ты поедешь? | Į | sg | koks kuris | autobusas traukinys | važiuoti kuo? → Įnagininkas |
  | q_gyveni | {a} gyveni? | В {a:мест} ты живёшь? | Vt | sg | koks kuris | namas | kur? → Vietininkas |
  | q_mokaisi | {a} mokaisi? | В {a:мест} ты учишься? | Vt | sg | koks kuris | mokykla | kur? → Vietininkas |

  (`|` в токенах — без обратной косой черты; она только для таблицы Markdown. У места с одним словом в `nouns`
  проверка «не меньше 2 слов» не действует — так уже для списков `nouns`.)
- [ ] **Step 5:** собрать данные; `pytest -q` → PASS; `npm test` → PASS.
- [ ] **Step 6: commit** `templates: question and negative pronoun sentences, literal Russian token`.
- [ ] **Step 7: контрольная точка пользователя** (делает контроллер): примеры шаблонов `q_*` из отчёта; правки —
  отдельным коммитом `templates: question sentences after user review`.

### Task 3: Вид заданий `question`

**Files:**
- Modify: `public/js/fill.js`, `public/js/storage.js`
- Test: `tests/fill.test.js`, `tests/storage.test.js`

**Interfaces:**
- Consumes: задачи 1–2.
- Produces: вид `"question"` в `makeTask`/`makeBatch`: только шаблоны с `isQuestion` и падежом места в
  `settings.cases`; у места с `pronouns` — задание как у вида `pronoun` (`fills: {a: {pronounId}}`), у места
  «+ сущ.» — как у `demonstrative` (`fills: {a: {nounId, number, demId}}`); `kind: "question"` в спецификации;
  `specKey` различает задания по `pronounId` или `nounId/number/demId` (ветку выбирать по полям заполнения, не по
  виду). `storage.js`: `KINDS` включает `"question"`, `DEFAULT_SETTINGS.kinds` не меняется.

- [ ] **Step 1: тесты** `tests/fill.test.js`: `question kind uses only question templates, both task shapes occur`
  (300 заданий: все `isQuestion`, есть и `pronounId`, и `demId`); `question kind: kas/niekas pass any number,
  kiekvienas only in sg templates` (`number: "pl"` — нет `dem_kiekvienas`, есть `pron_kas`/`pron_niekas`, порция из 10
  собирается); `question kind with only Vardininkas gives only q_patinka and q_gauna`; `pronoun lemma and
  demonstrative come from the place's lists`. `tests/storage.test.js`: `kinds: ["question"]` сохраняется; сохранённая
  порция вида `question` восстанавливается.
- [ ] **Step 2:** `npm test` → FAIL. **Step 3:** реализовать (переиспользовать `makePronounTask` и
  `makeDemonstrativeTask`, передав вид). **Step 4:** `npm test` → PASS.
- [ ] **Step 5: commit** `fill: question task kind`.

### Task 4: Задание, перевод, список, таблица

**Files:**
- Modify: `public/js/tasks.js` (`paradigm.js`, `app.js` — только если тесты покажут нужду)
- Test: `tests/tasks.test.js`, `tests/paradigm.test.js`

**Interfaces:**
- Consumes: задача 3; токен `{a="…"}` (задача 2) уже понимает `renderRu`.
- Produces: задания C показываются ветками A и B без новых веток, кроме того, что тесты потребуют.

- [ ] **Step 1: тесты.** `tests/tasks.test.js`:
  - `kas task: parts, placeholder, translation` — `q_kalbejai` + *kas*: `accepted == ["kuo"]`, `prefix == ""`,
    `placeholderWords == ["kas"]`, `ru == "С (кем) ты говорил?"`;
  - `sentence-initial question blank` — `q_lauki`: `tokens[0]` — `{blank: 0}`, `primaryFull == "ko"`,
    `ru == "(Кого) ты ждёшь?"`;
  - `niekas variants` — `q_nekalbejau`: `accepted == ["niekuo", "nieku"]`, в списке `niekuo`, нет `nieku`, нет `niekas`;
  - `koks + noun` — `q_pirksi` + *knyga* sg + *koks*: части `["kokią"]`, `["knygą"]`, `prefix == "kok"`,
    `hints[0].base == "kokia knyga"`, `ru == "(Какую книгу) ты купишь?"`;
  - `every question template x allowed word x number: 3-5 options, exactly one accepted` (5 seed на сочетание).
  - `tests/paradigm.test.js`: `kas table: six cases, one column` (`q_matai`, неверный ответ: 6 строк, `G` выделена);
    `kiekvienas table shows kiekviename first` (`q_kiekvienam` + *draugas*, обе части неверны: в таблице м. р.
    строки V и N; для проверки Vt — прямой вызов с формами записи: `forms.m.sg.Vt[0] == "kiekviename"`).
- [ ] **Step 2:** `npm test` → FAIL (или PASS у регрессионных — отметить в отчёте). **Step 3:** реализовать нужное.
  **Step 4:** `npm test` → PASS.
- [ ] **Step 5: commit** `tasks: question and negative pronoun tasks`.

### Task 5: Флажок, проверка в браузере, документы

**Files:**
- Modify: `public/index.html`, `docs/plans/2026-12-18-pronouns-stageC-design.md`,
  `docs/plans/2026-12-18-pronouns-design.md`, `docs/plans/2026-12-09-declension-trainer-design.md`

- [ ] **Step 1:** `index.html`: `<label class="opt"><input type="checkbox" name="kinds" value="question"> Вопросительные и отрицательные</label>`
  после «Указательные + сущ.». Загрузка данных не меняется (те же файлы).
- [ ] **Step 2:** `npm test`, `pytest -q` → PASS.
- [ ] **Step 3: проверка в браузере** (headless Chrome по CDP, 380 px тёмная и светлая, 320 px): только новый флажок,
  все падежи, «оба» — 10 заданий подряд: оба вида заданий встречаются; *Ko lauki?* — рамка первой, после ответа
  «Ko lauki?» с заглавной; русский «(Кого) ты ждёшь?»; неверный ответ на *kas* — таблица из 6 строк; *koks* + сущ.
  — две рамки и таблица; «Ввод окончания»: *kas* — целое слово, *koks* — основа `kok`, *nieku* засчитан; «мн.» —
  нет *kiekvienas*; продолжение порции после перезагрузки; «Местоимения» и «Указательные + сущ.» — без *kas* и
  *koks*.
- [ ] **Step 4:** документы: статус C «реализовано (дата)» в проекте C, в общем проекте местоимений и в §6.2
  основного документа («Местоимения»: A, B, C реализованы); правки предложений после контрольной точки — в проект C.
- [ ] **Step 5: commit** `app: question pronouns checkbox`.
