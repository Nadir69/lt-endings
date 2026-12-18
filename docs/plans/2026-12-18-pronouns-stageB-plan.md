# Местоимения, подэтап B (указательные + существительное) — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** новая тренировка «Указательные + сущ.»: в своём предложении заполняются указательное местоимение
(*tas/ta, šis/ši, šitas/šita*) и существительное, согласованные в роде, числе и падеже.

**Architecture:** формы — вручную в `data-src/demonstratives.yaml`, сверка с выгрузкой Викисловаря тестом;
генератор пишет `public/data/demonstratives.json` **в форме записи прилагательного** (`lemma_m`, `lemma_f`,
`stem_prefix`, `forms[g][n][case]`, `ru_forms`), поэтому задание, список, перевод и таблица работают веткой
«прил. + сущ.» (`fill.demId` вместо `fill.adjId`). В `templates.yaml` — место `{case, nouns: [...], number,
demonstrative: true, rule}`; такие шаблоны берёт только вид `demonstrative`.

**Tech Stack:** ванильный JS (ES-модули, `node --test`), Python 3.11 генератор (pytest, PyYAML, pymorphy для русского).

**Spec:** `docs/plans/2026-12-18-pronouns-stageB-design.md` (общий проект — `docs/plans/2026-12-18-pronouns-design.md`)

## Global Constraints

- Лемм ровно три: *tas* (ж. *ta*), *šis* (ж. *ši*), *šitas* (ж. *šita*); русские — «тот», «этот», «этот».
- Падежи — все шесть, **включая V**. Местоимение в задании — случайное из трёх.
- Варианты *šitame / šitam* (Vt м. ед.) и *šitoje / šitoj* (Vt ж. ед.) — оба в `accepted`, первым — полная форма.
- «Ввод окончания»: основа `t` / `š` / `šit` (*t|ą*, *š|ią*, *šit|ą*).
- Слова места — явный список `nouns`; каждое слово списка обязано подходить месту (проверка генератора).
- Флажок «Указательные + сущ.» (`value="demonstrative"`) после «Местоимения», по умолчанию снят.
- Старые виды заданий и сохранённые порции не меняются.
- Без новых зависимостей. Новый файл в `public/` — в `PRECACHE` (`public/sw.js`; проверяет `tests/sw.test.js`).
- Команды: `npm test` (сейчас 126 проходят); `.venv/bin/python -m pytest -q` (сейчас 139); сборка:
  `.venv/bin/python tools/build_data.py --only data-src/stage1-words.txt --hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT`.
- Коммиты — автор из `git log -1` этого репозитория, строка `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  Имя рабочего аккаунта в отслеживаемые файлы не писать. **Push — только после согласия пользователя** (задача 5).

## Review Focus

1. Совпадающие написания в разных клетках (*ta* = V и Į ж. ед.; *tos* = K ж. ед. и V ж. мн.; *šitam* = N м. ед. и
   вариант Vt): в списке выбора нет повторов и нет неверного варианта, равного засчитываемому (тест в задаче 4 по всем
   шаблонам × словам × местоимениям × числам).
2. Предложение начинается с пропуска (*Toje parduotuvėje dirba mano mama.*): рамка первой, после ответа — заглавная
   (тест `resolve` в задаче 4 + браузер в задаче 5).
3. Фильтр «мн.» при шаблонах только с ед. ч.: такие шаблоны дают `null`, порция из остальных всё равно собирается
   (тест в задаче 3).
4. Русский род, одушевлённость и второй предложный: «Я жду (того друга)» (вин. одуш.), «Ты был в (этом лесу)?»
   (`мест` у существительного, `пр` у местоимения) (тесты в задачах 2 и 4).
5. Сохранённая порция со ссылкой на неизвестное местоимение (`demId` нет в данных) отбрасывается, а не роняет экран
   (тест в задаче 3).

---

### Task 1: Формы указательных местоимений и их сверка

**Files:**
- Create: `data-src/demonstratives.yaml`, `tools/demonstratives.py`, `tools/tests/test_demonstratives.py`
- Modify: `tools/build_data.py`, `public/sw.js`
- Generated: `public/data/demonstratives.json`, `report.md`

**Interfaces:**
- Produces (`tools/demonstratives.py`):
  - `load_demonstratives(path) -> list[dict]` — добавляет `id = "dem_" + lemma_m` и `demonstrative = True`;
  - `validate_demonstratives(items) -> list[str]`;
  - `kaikki_demonstrative_forms(dump_path, lemma) -> {(gender, number, case): [forms]}` — запись выгрузки с
    `word == lemma` и `pos` из `pron`/`det`, у которой больше всего форм (у *tas*, *šis* таблица под `pron`, у
    *šitas* — под `det`); клетки с тегами рода, числа и падежа; ударения сняты (`lt_text.strip_accents`), порядок
    сохранён, повторы убраны.
- Запись в JSON: `{id, lemma_m, lemma_f, ru, demonstrative: true, stem_prefix, forms: {m|f: {sg|pl: {V,K,N,G,Į,Vt}}},
  ru_forms: {m|f|n|pl: {им, род, дат, вин_од, вин_неод, тв, пр}}}`; `ru_forms` = `russian.adj_ru(ru)["ru_forms"]`;
  поле `source` в JSON не пишется. Ячейка формы — строка или список вариантов.

- [ ] **Step 1: тесты** `tools/tests/test_demonstratives.py`:
  - `test_real_file_valid`: `validate_demonstratives(load_demonstratives(ROOT/"data-src/demonstratives.yaml")) == []`;
    `lemma_m` ровно `{tas, šis, šitas}`, id `dem_tas`, `dem_šis`, `dem_šitas`;
  - `test_variants_full_form_first`: у *šitas* `forms["m"]["sg"]["Vt"] == ["šitame", "šitam"]`,
    `forms["f"]["sg"]["Vt"] == ["šitoje", "šitoj"]`; у *tas* `forms["m"]["sg"]["Vt"] == "tame"`;
  - `test_every_form_starts_with_stem_prefix`: `t`, `š`, `šit`;
  - `test_validation_catches_problems`: копии с удалённым `f.pl.K`, с пустой ячейкой, с `stem_prefix: "x"`, с
    лишней леммой — по сообщению на каждую;
  - `test_matches_wiktionary` (`pytest.skip`, если нет `.cache/kaikki-lt.jsonl`): для каждой записи, рода, числа и
    падежа множество форм равно множеству из `kaikki_demonstrative_forms`, порядок вариантов — как в выгрузке.
- [ ] **Step 2:** `.venv/bin/python -m pytest -q tools/tests/test_demonstratives.py` → FAIL (нет модуля).
- [ ] **Step 3:** `data-src/demonstratives.yaml` (шапка-комментарий как в `pronouns.yaml`; `source` — ссылки
  en.wiktionary.org). Формы (из выгрузки, проверено 2026-12-18), порядок V K N G Į Vt:
  - tas м. ед.: tas, to, tam, tą, tuo, tame; м. мн.: tie, tų, tiems, tuos, tais, tuose
  - ta ж. ед.: ta, tos, tai, tą, ta, toje; ж. мн.: tos, tų, toms, tas, tomis, tose
  - šis м. ед.: šis, šio, šiam, šį, šiuo, šiame; м. мн.: šie, šių, šiems, šiuos, šiais, šiuose
  - ši ж. ед.: ši, šios, šiai, šią, šia, šioje; ж. мн.: šios, šių, šioms, šias, šiomis, šiose
  - šitas м. ед.: šitas, šito, šitam, šitą, šituo, [šitame, šitam]; м. мн.: šitie, šitų, šitiems, šituos, šitais, šituose
  - šita ж. ед.: šita, šitos, šitai, šitą, šita, [šitoje, šitoj]; ж. мн.: šitos, šitų, šitoms, šitas, šitomis, šitose

  Поля записи в YAML: `lemma_m, lemma_f, ru, stem_prefix, source, forms`. `tools/demonstratives.py` — по образцу
  `tools/pronouns.py`.
- [ ] **Step 4:** `pytest -q tools/tests/test_demonstratives.py` → PASS (сверка не пропущена).
- [ ] **Step 5:** `tools/build_data.py`: загрузить, проверить (проблемы → `sys.exit`), добавить `ru_forms` через
  `adj_ru` (его `problems` — в список русских проблем отчёта, как у прилагательных), формы — в орфографическую
  проверку (`checks`, ячейка `dem/<g>/<n>/<case>`), писать `public/data/demonstratives.json` через `_write_json`;
  раздел отчёта «Указательные местоимения» — таблица `лемма | род | число | V | K | N | G | Į | Vt` (варианты через
  « / ») и источники. `public/sw.js`: `"data/demonstratives.json"` перед `"data/nouns.json"` (по алфавиту).
- [ ] **Step 6:** собрать данные; `pytest -q` → PASS; `npm test` → PASS; в `report.md` новый раздел, ни одной формы
  указательного местоимения в «Не прошли ispell-lt», нет русских проблем у «тот»/«этот».
- [ ] **Step 7: commit** `demonstratives: forms of tas, šis, šitas, checked against Wiktionary`.

### Task 2: Шаблоны с указательным местоимением

**Files:**
- Modify: `tools/templates.py`, `tools/russian.py` (только если `_phrase` потребует), `tools/build_data.py`,
  `data-src/templates.yaml`, `tools/tests/test_templates.py`, `tools/tests/test_russian.py`, `public/js/fill.js`,
  `tests/fill.test.js`
- Generated: `public/data/templates.json`, `report.md`

**Interfaces:**
- Consumes: записи задачи 1.
- Produces:
  - место шаблона `{case, nouns: [lemma, …], number: any|sg|pl, demonstrative: true, rule}`; в шаблоне с
    указательным — ровно одно место; `sem`, `exclude`, `numeral`, `pronouns` у такого места запрещены;
  - список `nouns` разрешён и в обычном месте (вместо `sem`; ровно одно из двух) — понадобится в этапе 2;
  - Python: `has_demonstrative(template) -> bool`; `eligible_nouns(slot, nouns)` при `nouns` отбирает по списку
    (остальные условия те же); заполнение места — `{"noun": rec, "number": n, "adj": dem_rec}`, `lt_sentence` и
    `render_ru` его понимают (местоимение перед существительным); `sample_fills(template, nouns, rng, n=3,
    pronouns=(), demonstratives=())` для шаблона с указательным — по одному заполнению на каждое подходящее слово
    списка, в порядке списка (n не используется), местоимение и число — случайные из допустимых;
  - JS `fill.js`: `fitsPlace` при `slot.nouns` проверяет `slot.nouns.includes(noun.lemma)` вместо `sem`;
    `export const hasDemonstrative = (t) => Object.values(t.slots).some((s) => s.demonstrative === true)`;
    шаблоны с `hasDemonstrative` не попадают в виды `noun`, `combo`, `numeral`, `pronoun`.

- [ ] **Step 1: тесты.** `test_templates.py`:
  - `test_all_templates_valid`: `len(TEMPLATES) == 75`, `validate_templates(TEMPLATES, NOUNS, PRONOUNS) == []`;
  - `test_demonstrative_slot_validation`: по ошибке на: пустой `nouns`; неизвестное слово `stalai`; повтор в `nouns`;
    слово, не подходящее по числу (*durys* при `number: sg`); `sem` вместе с `nouns`; второе место в шаблоне с
    указательным; `number: daug`;
  - `test_nouns_list_in_plain_slot`: обычное место с `nouns: [knyga, dovana]` без `sem` проходит проверку,
    `eligible_nouns` даёт ровно эти два слова;
  - `test_every_demonstrative_template_samples`: для каждого шаблона с указательным `sample_fills` даёт по примеру
    на каждое слово списка; `lt_sentence` содержит форму местоимения и существительного подряд; `render_ru` без `{`.
  - `test_russian.py`: `render_ru(dm_laukiu, {"a": {"noun": draugas, "number": "sg", "adj": DEM["tas"]}}) ==
    "Я жду (того друга)."`; `render_ru(dm_buvai, {"a": {"noun": miškas, "number": "sg", "adj": DEM["šis"]}}) ==
    "Ты был в (этом лесу)?"` (DEM — записи задачи 1 с `ru_forms` от `adj_ru`).
  - `tests/fill.test.js`: `other kinds never use demonstrative templates` — по 200 заданий видов `noun`, `combo`,
    `numeral`, `pronoun`, ни у одного `hasDemonstrative(T(spec.templateId))`; `fitsPlace: nouns list replaces sem`.
- [ ] **Step 2:** `pytest -q tools/tests/test_templates.py tools/tests/test_russian.py` → FAIL; `npm test` → новые FAIL.
- [ ] **Step 3:** реализовать по Interfaces. `_templates_section` (и `_report`) получают `demonstratives`; для шаблона
  с указательным пишут «Указательные + сущ. Слова: <список>. Число: <number>. Правило: <rule>» и все примеры
  «литовский — русский» (контрольная точка пользователя).
- [ ] **Step 4:** `data-src/templates.yaml` — 19 шаблонов в конце файла, после блока подэтапа A, с комментарием-шапкой
  (исполнитель не меняет предложения без пользователя; если ispell-lt отклоняет слово — сообщить):

  | id | lt | ru | case | number | nouns | rule |
  |---|---|---|---|---|---|---|
  | dm_patinka | Man patinka {a}. | Мне {нравится\|нравятся:a} {a:им}. | V | any | knyga dovana gėlė parkas namas miškas koncertas katė | patikti: kas? → Vardininkas |
  | dm_kainuoja | Kiek kainuoja {a}? | Сколько {стоит\|стоят:a} {a:им}? | V | sg | knyga dovana gėlė lova stalas namas | kainuoti: kas? → Vardininkas |
  | dm_gyvena | {a} gyvena šalia mūsų. | {a:им} {живёт\|живут:a} рядом с нами. | V | any | mergaitė draugas kolega katė | kas? → Vardininkas |
  | dm_neturiu | Neturiu {a}. | У меня нет {a:род}. | K | any | knyga dovana | neturėti ko? → Kilmininkas |
  | dm_laukiu | Laukiu {a}. | Я жду {a:вин}. | K | sg | autobusas traukinys koncertas draugas kolega | laukti ko? → Kilmininkas |
  | dm_is | Grįžau iš {a}. | Я вернулся {из\|с@a} {a:род}. | K | sg | parduotuvė mokykla parkas miškas | iš + Kilmininkas — откуда? |
  | dm_paskambink | Paskambink {a}. | Позвони {a:дат}. | N | any | draugas kolega mergaitė | paskambinti kam? → Naudininkas |
  | dm_padekok | Padėkok {a}. | Поблагодари {a:вин}. | N | any | draugas kolega mergaitė | padėkoti kam? → Naudininkas |
  | dm_ruosiuosi | Ruošiuosi {a}. | Я готовлюсь к {a:дат}. | N | sg | pamoka koncertas | ruoštis kam? → Naudininkas |
  | dm_matai | Ar matai {a}? | Ты видишь {a:вин}? | G | any | medis namas katė gėlė mokykla autobusas | matyti ką? → Galininkas |
  | dm_nupirkau | Vakar nupirkau {a}. | Вчера я купил {a:вин}. | G | any | knyga dovana gėlė lova stalas | nupirkti ką? → Galininkas |
  | dm_pazisti | Ar pažįsti {a}? | Ты знаешь {a:вин}? | G | any | mergaitė draugas kolega | pažinti ką? → Galininkas |
  | dm_einu | Einu į {a}. | Иду {в\|на@a} {a:вин}. | G | sg | parduotuvė mokykla parkas koncertas pamoka | į + Galininkas — куда? |
  | dm_vaziuosiu | Važiuosiu {a}. | Я поеду на {a:пр}. | Į | sg | autobusas traukinys | važiuoti kuo? → Įnagininkas |
  | dm_kalbejau | Kalbėjau su {a}. | Я говорил с {a:тв}. | Į | any | draugas kolega mergaitė | su + Įnagininkas — с кем? |
  | dm_po | Kas yra po {a}? | Что под {a:тв}? | Į | sg | stalas lova medis | po + Įnagininkas — под чем? |
  | dm_dirba | {a} dirba mano mama. | {в\|на@a} {a:мест} работает моя мама. | Vt | sg | parduotuvė mokykla | kur? → Vietininkas |
  | dm_buvai | Ar buvai {a}? | Ты был {в\|на@a} {a:мест}? | Vt | sg | parkas miškas namas | kur? → Vietininkas |
  | dm_zmoniu | {a} visada daug žmonių. | {в\|на@a} {a:мест} всегда много людей. | Vt | sg | parkas parduotuvė mokykla | kur? → Vietininkas |

  (В YAML `|` внутри русских токенов — без обратной косой черты; она здесь только для таблицы Markdown.)
- [ ] **Step 5:** собрать данные; `pytest -q` → PASS; `npm test` → PASS.
- [ ] **Step 6: commit** `templates: demonstrative places with explicit word lists, 19 sentences`.
- [ ] **Step 7: контрольная точка пользователя.** Показать пользователю раздел «Шаблоны» отчёта для `dm_*` (все
  примеры «литовский — русский»). Правки предложений, списков слов и числа — в `templates.yaml`, пересборка,
  отдельный коммит `templates: demonstrative sentences after user review`. Дальше — только после ответа пользователя.

### Task 3: Отбор заданий вида «Указательные + сущ.»

**Files:**
- Modify: `public/js/fill.js`, `public/js/storage.js`
- Test: `tests/fill.test.js`, `tests/storage.test.js`

**Interfaces:**
- Consumes: `demonstratives.json` (задача 1), места задачи 2.
- Produces:
  - `index(raw)` принимает `raw.demonstratives` (может отсутствовать → `[]`), возвращает ещё `demonstratives`;
    записи — в `byId`;
  - вид `"demonstrative"` в `makeTask`/`makeBatch`; спецификация `{key, templateId, kind: "demonstrative",
    blanks: [name], fills: {[name]: {nounId, number, demId}}}`; ключ — через `specKey`, `demId` дописывается к
    слоту так же, как `adjId` (`a=n_knyga/sg/dem_tas`);
  - `storage.js`: `KINDS` включает `"demonstrative"`; `specResolves` отбрасывает `fill.demId`, если запись не
    `demonstrative === true`.

- [ ] **Step 1: тесты** `tests/fill.test.js` (данные — с `demonstratives: load("demonstratives")`):
  - `demonstrative kind uses only demonstrative templates` — 200 заданий, все с `hasDemonstrative`, у каждого
    `demId` ∈ {`dem_tas`, `dem_šis`, `dem_šitas`}, лемма существительного ∈ `slot.nouns`;
  - `all three demonstratives and both numbers occur` — на 300 заданиях встречаются все три `demId`, `sg` и `pl`;
  - `demonstrative kind respects number and case filters` — `number: "pl"`: все `number == "pl"` и шаблоны только с
    `number: any`; порция из 10 собирается; `cases: ["Vt"]` — только `dm_dirba`, `dm_buvai`, `dm_zmoniu`;
  - `index without demonstratives still works`.
  - `tests/storage.test.js`: `loadSettings` сохраняет `kinds: ["demonstrative"]`; сохранённая порция с
    `demId: "dem_nėra"` отбрасывается; с `demId: "dem_tas"` — восстанавливается.
- [ ] **Step 2:** `npm test` → новые FAIL.
- [ ] **Step 3:** реализовать по Interfaces: `makeDemonstrativeTask(template, data, settings, rng)` — одно место;
  падеж в `settings.cases`; существительное из `eligible` с непустыми допустимыми числами (как `blankNumbers` в
  `makeTask`); число — случайное из них; местоимение — `pick(data.demonstratives, rng)`. `makeBatch`: свой список
  шаблонов `withDemonstrative` (с `hasDemonstrative` и падежом места в `settings.cases`); `plain` исключает
  `hasDemonstrative`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: commit** `fill: demonstrative task kind with number and case filters`.

### Task 4: Задание, список, перевод, таблица, разбор

**Files:**
- Modify: `public/js/tasks.js` (`paradigm.js`, `app.js` — только если тесты покажут нужду)
- Test: `tests/tasks.test.js`, `tests/paradigm.test.js`, `tests/app.test.js`

**Interfaces:**
- Consumes: задача 3.
- Produces: в `tasks.js` у места модификатор — `fill.adjId ?? fill.demId` (в `slotWords`, `ruPhrase`, `wrongWords`);
  остальное — как у «прил. + сущ.»: две части (местоимение, существительное), `prefix` местоимения =
  `stem_prefix`, подсказка `ta knyga` (V местоимения в роде существительного + лемма), `nounGenders` заполнен,
  таблица при ошибке — та же, что у сочетания (V и падеж задания, ед. и мн., местоимение в роде существительного).

- [ ] **Step 1: тесты.** `tests/tasks.test.js`:
  - `demonstrative task: parts, hint, placeholder, translation` — `dm_nupirkau` + *knyga* sg + *tas*: части
    `accepted` `["tą"]` и `["knygą"]`, `parts[0].prefix == "t"`, `hints[0].base == "ta knyga"`,
    `placeholderWords == ["ta", "knyga"]`, `ru == "Вчера я купил (ту книгу)."`;
  - `demonstrative ru: animate accusative and place case` — `dm_laukiu` + *draugas* + *tas* → `"Я жду (того друга)."`;
    `dm_buvai` + *miškas* + *šis* → `"Ты был в (этом лесу)?"`;
  - `demonstrative variants: šitam accepted in Vietininkas` — `dm_buvai` + *parkas* + *šitas*: `accepted` первой
    части `["šitame", "šitam"]`; `checkAnswer` в режиме `ending` с `["am"]` верен;
  - `sentence-initial demonstrative blank` — `dm_dirba` + *mokykla* + *tas*: `tokens[0]` — `{blank: 0}`,
    `primaryFull == "toje mokykloje"`;
  - `every demonstrative template x noun x demonstrative x number: 3-5 options, exactly one accepted` — по образцу
    существующего теста для местоимений, 5 seed на сочетание, у обеих частей.
  - `tests/paradigm.test.js`: `demonstrative table: pronoun in the noun's gender` — `dm_matai` + *katė* sg + *šis*,
    обе части неверны: одна таблица, заголовок `ši katė`, строки V и G, в клетке `sg` строки G — `š|ią` и `kat|ę`.
  - `tests/app.test.js`: `feedbackLines: demonstrative place has a rule line and a gender line` — верный ответ на
    `dm_matai` + *katė* → `["matyti ką? → Galininkas", "katė — ж. р."]`.
- [ ] **Step 2:** `npm test` → новые FAIL.
- [ ] **Step 3:** реализовать по Interfaces.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5: commit** `tasks: demonstrative + noun parts, options, translation and forms table`.

### Task 5: Экран, проверка в браузере, документы, публикация

**Files:**
- Modify: `public/index.html`, `public/js/app.js`, `README.md` (если перечисляет тренировки),
  `docs/plans/2026-12-18-pronouns-stageB-design.md`, `docs/plans/2026-12-18-pronouns-design.md`,
  `docs/plans/2026-12-09-declension-trainer-design.md`

- [ ] **Step 1:** `index.html`: `<label class="opt"><input type="checkbox" name="kinds" value="demonstrative"> Указательные + сущ.</label>`
  после «Местоимения». `app.js`: `load("demonstratives")` в `Promise.all`, передача в `index`.
- [ ] **Step 2:** `npm test` → PASS; `pytest -q` → PASS.
- [ ] **Step 3: проверка в браузере** (headless Chrome по CDP, как в подэтапе A; 380 px тёмная и светлая, 320 px):
  только «Указательные + сущ.», все падежи, «оба»: 10 заданий подряд — две рамки (*ta*, *knyga*), списки по 3–5
  форм, верный ответ → правило и род без таблицы, неверный → таблица с выделенной строкой; `dm_dirba` — после ответа
  предложение с заглавной; «Ввод окончания»: основа `t`/`š`/`šit` видна, `am` у *šitam* засчитан; «мн.» — только
  шаблоны с `number: any`; продолжение порции после перезагрузки; старые виды без изменений.
- [ ] **Step 4:** документы: в проекте B статус «реализовано (дата)»; в общем проекте местоимений и в основном
  документе (§6.2, запись этапа «Местоимения») — «подэтап B реализован (дата)»; правки предложений после контрольной
  точки — в проект B, раздел «Черновик предложений».
- [ ] **Step 5: commit** `app: demonstratives checkbox and data loading`.
- [ ] **Step 6: публикация — только с согласия пользователя.** Спросить. После «да»: `gh auth switch --user Nadir69`,
  `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push`, дождаться зелёного Pages,
  `gh auth switch` обратно на рабочий аккаунт.
