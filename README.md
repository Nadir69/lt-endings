# Тренажёр окончаний литовских существительных и прилагательных

Генератор данных на Python (`tools/`) и статическое PWA (`public/`).

## Окружение и тесты

```bash
/opt/homebrew/bin/python3.11 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

## Списки слов

Источник правды — `../wordlists/` (папка `~/Downloads/lit/wordlists`, вне репозитория). В репозитории лежит
копия нужных файлов в `data-src/wordlists/` (`01_nouns.md`, `02_adjectives.md`, `14_sekmes_a1_phrases.md`,
`15_countries.md` — из него берутся только слова из `data-src/countries.txt`); сборка данных обновляет её
автоматически. Править списки — только в `../wordlists/`.

## Сборка данных

Словарь Hunspell (ispell-lt 1.3.2) кладётся в `.cache/hunspell/`: zip с
https://github.com/ispell-lt/ispell-lt/releases/download/rel-1.3.2/myspell-lt-1.3.2.zip, распаковать там же.
Нужен установленный `hunspell` (`brew install hunspell`).

```bash
.venv/bin/python tools/build_data.py --all \
    --hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT [--wordlists-src ../wordlists]
```

Результат: `public/data/nouns.json`, `public/data/adjectives.json`, `report.md`. Без `--hunspell-dict`
проверка орфографии пропускается (это пишется в отчёт). Ручные правки данных: `data-src/overrides.yaml`.
Существительные, которых нет ни в одном задании, в `nouns.json` не попадают: их список — в отчёте.

Какие сочетания попадают в задания: `data-src/naturalness/` — решения ok / no / doubt по предложениям и
прилагательным; `data-src/picked/` — подобранные вручную пары «прилагательное + существительное» для новых слов
(пустой список — слово просмотрено, пар нет).

При добавлении слов или предложений:

- существительные из `data-src/picked/` считаются проверенными с любым прилагательным, поэтому новому прилагательному
  нужен свой ключ в `picked/`, а пары — из всех его кандидатов по тегам: в отчёте видны не все;
- `tools/review_dump.py` запускать с `--data DIR` свежей сборки `--all`: в `public/data` нет слов вне заданий.

Пробная сборка части слов — только в свою папку, иначе она заменит данные сайта:

```bash
.venv/bin/python tools/build_data.py --only data-src/stage1-words.txt \
    --hunspell-dict .cache/hunspell/myspell-lt-1.3.2/lt_LT --out DIR --report DIR/report.md
```

## Источники

Формы слов: Викисловарь (en.wiktionary.org) через kaikki.org, CC BY-SA 4.0

## Публикация

Приложение: https://nadir69.github.io/lt-endings/ — собирается из `public/` workflow `.github/workflows/pages.yml`
при каждом push в `main` (сначала `npm test`, затем деплой на GitHub Pages).

Публикуется только под личным аккаунтом:

```bash
gh auth switch --user Nadir69
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push
gh auth switch --user <аккаунт>   # вернуть аккаунт по умолчанию
```

Перед push: `git log --format='%ae' | sort -u` — только noreply-адрес Nadir69.
