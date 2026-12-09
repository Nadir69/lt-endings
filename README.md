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
копия нужных файлов в `data-src/wordlists/` (`01_nouns.md`, `02_adjectives.md`, `14_sekmes_a1_phrases.md`);
сборка данных обновляет её автоматически. Править списки — только в `../wordlists/`.

Команды сборки данных будут дописаны по ходу работы.

## Источники

Формы слов: Викисловарь (en.wiktionary.org) через kaikki.org, CC BY-SA 4.0
