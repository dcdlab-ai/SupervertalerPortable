# BATCH TM7.4 — Отчёт

**Дата:** 2026-11-28. База: TM7.3 (`799863c9`, локально; HEAD == origin/main — TM7.2+TM7.3 запушены Дмитрием перед батчем).
**Статус:** выполнено, ждёт вердикта координатора. Пуша нет.

## 1. Основание → что сделано

Ручной T-TM7.3f: после переименования TM новое имя видно в Browse All («TM:»), но в Match
Panel, блок «TM Target», показан ИДЕНТИФИКАТОР из БД (`muse_glimmer_30b_backup` вместо
имени `muse-glimmer-30b_backup`). Отчёт TM7.3 §6 п.3 ошибочно называл это «отображением
имени». Баг старый (не регресс), но с переименованием стал заметен. Правило Дмитрия:
баг в зоне — чиним сразу, отдельным коммитом, с тестом «до/после» на реальных путях.

**Корень (разведка 0.1):** подпись метки «TM Target» строится из поля `tm_name` словаря
совпадения. Все источники совпадений берут имя из `tm_database.tm_metadata`
(`TMDatabase.__init__`, translation_memory.py:132) — а этот словарь **никогда не
заполняется** (остался `= {}` с легаси-времён; все TM теперь в `translation_memories`
через `TMMetadataManager`). Поэтому везде срабатывал fallback: `tm_meta.get(tm_id, {})
.get('name', tm_id)` → slug. В db-слое (`database_manager.search_all` :2169/:2189) тот же
симптом вторым способом: `tm_id.replace('_', ' ').title()`.

## 2. Разведка (задача 0) — таблица всех мест показа TM

| Место | Что показывает «до» | Источник | Решение |
|---|---|---|---|
| Match Panel «TM Target» метка (instant exact, `_show_instant_tm_match` :51857) | slug | `tm_metadata` (пуст) → fallback slug | хелпер `_tm_display_name` |
| Match Panel «TM Target» (prefetch, `_fetch_all_matches_for_segment` :28171) | slug | `tm_metadata` (пуст) | хелпер |
| Match Panel «TM Target» (рендер `_update_match_panel_tm_display` :34062) | slug из dict | поле `tm_name` совпадения | резолв на показе (защита от старых кэшей) |
| Match Panel (fuzzy воркер → `_on_tm_search_results` :52109) | slug | `tm_metadata` воркера (пуст) | резолв при построении metadata |
| F5 force refresh (`force_refresh_matches` :43319) | slug | `tm_metadata` (пуст) | хелпер |
| Контекст-меню Match Panel «Edit/Delete TM Entry (имя)» (:34188) | slug | `tm_name`/fallback | резолв |
| FuzzyFixer (`fuzzy_fix_current_segment`, {{TM_NAME}} в промпт :49660/:49670) | slug | `tm_name` совпадения | резолв |
| Batch pre-translate (`segment._batch_tm_match` :50973) | slug | db `search_all` → `tm_id.title()` | резолв при построении |
| Легаси `_perform_delayed_lookup` (:40385) | slug+« (Reverse)» | `tm_id.title()` | хелпер |
| SuperLookup вкладка TMs — колонка «TM Name» (:53981) | slug или «Unknown» | concordance-строки не содержат tm_name вовсе | `engine.set_tm_names` + резолв на показе |
| SuperLookup вертикальный вид «#N - TM: имя» (:54029) | slug/Unknown | тот же | тот же |
| Суперлукап-движок (`modules/superlookup.py` search_tm :175) | «Unknown» (tm_name отсутствует в строках) | concordance | `set_tm_names`/`_resolve_tm_name` (новые) |
| Browse All «TM:»-комбо (tm_manager_qt :1812) | **имя** (translation_memories.name) | прямой запрос — уже верно | не тронут |
| TM List (вкладка TMs), заголовки TM Editor, диалоги создания/удаления/экспорта, статистика («Resources: имя») | **имя** | `get_all_tms()`/`get_tm()` | не тронуты |
| Лог «💾 Saved segment to N TM(s)» (:28336) | только счётчик, имён нет | — | не тронут (промт 1.3: вне задачи) |
| TranslationResultsPanel «📝 имя» (:1676) | slug (metadata из путей выше) | metadata | лечится источниками выше |
| Find & Replace in TMs (tm_replace) | имён TM не показывает | — | вне задачи |

**Кэш (задача 0.3):** `translation_matches_cache` (по segment id) и `_instant_tm_guard`
хранят готовые словари/TranslationMatch со slug-именем; `on_tm_name_changed` (TM7.3) не
инвалидировал ничего → после rename подпись оставалась старой до перезапуска.
Воспроизведено в recon R2.

## 3. Реализация (задача 1)

**Хелпер (один, без копий):** `SupervertalerQt._tm_display_name(tm_id, default=None)`
(:18883–18910) — карта `tm_id → name` из `tm_metadata_mgr.get_all_tms()` с кэшем на классе
(`_tm_display_name_cache`) и множеством известных промахов (`_tm_display_name_missing`,
чтобы удалённая TM стоила один refresh, а не один на рендер). Fallback: `default`, затем
slug. Инвалидация — `_invalidate_tm_display_names()`.
**Сброс кэша совпадений:** `invalidate_translation_cache(smart_invalidation=False)` —
полная очистка, как в C1/C2/TM5-E, + сброс `_instant_tm_guard` (внутри метода).

Точки invalidate: `on_tm_name_changed` (rename — задача 1.2), «+ Create New TM» (там уже
была полная инвалидация совпадений от TM7.0 — добавлен сброс кэша имён), Delete TM (сброс
кэша имён; совпадения удалённой TM перестают приходить сами), `SuperlookupTab.
set_tm_database` и `perform_lookup` (обновление карты имён движка — главный поток,
воркер DB-курсор не трогает).

**Что НЕ менялось (по промту):** правило выбора показанной TM (usage_count DESC,
modified_date DESC; self-touch +1), схема БД, ядро записи TM4, импорт TM5, Browse All,
TM Editor; slug остаётся ключом поиска/логики — меняется только отображаемая строка.

## 4. Тесты «до/после» (реальные пути)

**`tm74_recon_before.py` («до», HEAD-worktree 799863c9, offscreen): 8/8** — все
ожидаемые симптомы подтверждены:
- R1: метка = `<span …>muse_glimmer_30b_backup</span> (…100%…)` — slug, НЕ имя
  `muse-glimmer-30b_backup` (реальный путь клика `_show_instant_tm_match`);
- R1b: db `search_all` возвращает `tm_name='muse_glimmer_30b_backup'` (slug);
- R2: rename по реальному itemChanged-флоу персистится в БД («muse-glimmer-30b-v2»),
  но метка после повторного показа того же сегмента — по-прежнему старый slug.

**`tm74_tests.py` («после», платформа «windows», окно за экраном, изолированный
профиль): 30/30.**
- T1 (5): реальный instant-путь: метка показывает `muse-glimmer-30b_backup` дословно
  (дефисы на месте); slug и title-cased slug отсутствуют; `100%`-суффикс жив;
- T2 (4): имя с кириллицей, пробелами и не-латиницей (`Память переводов クライアント
  2024`) показано целиком; поля контекст-меню (`_get_match_panel_tm_fields`) резолвят имя;
- T3 (7): rename реальным itemChanged → БД обновилась; кэш совпадений ПОЛНОСТЬЮ очищен
  (замер сразу после rename, до клика) и кэш имён сброшен; повторный показ того же
  сегмента — новое имя `muse-glimmer-30b-v2` без перезапуска, старого имени нет;
- T4 (3): fallback — совпадение с неизвестным tm_id (`ghost_tm_slug`) показывает slug
  (не пустоту); dict без tm_id сохраняет своё tm_name;
- T5 (4): одна запись в двух TM — метка называет ровно ту TM, которая отдала совпадение;
  fuzzy-воркер с пустым tm_metadata возвращает slug, монолитный резолв превращает его в имя;
- T6 (5): SuperLookup реальным `perform_lookup` — строки таблицы и вертикальный вид
  показывают имена, slug'ов нет; рендер чинит несвежий slug прямо в metadata.

Сьюты и скрипты: `docs/refactoring/audits/tm74_recon_before.py`,
`docs/refactoring/audits/tm74_tests.py` (+ вердикты JSON рядом).

**Проверено только статически (отдельным списком, по промту):**
- перевод имён в SuperLookup-движке (`set_tm_names`/`_resolve_tm_name`) на «до»-дереве
  не замерялся отдельным recon (движок без карты давал «Unknown» — видно из кода
  concordance-строк, tm_name в них отсутствует; «после» покрыто T6 реальным поиском);
- пути «Saved segment to N TM(s)» (имён не содержит), Find & Replace in TMs, статистика,
  TM List/TM Editor заголовки — подтверждены только грепом/чтением (показывают имя или
  не показывают ничего; изменений не требуют).

## 5. Полная батарея

| Проверка | Стало | Было (TM7.3) | Причина |
|---|---|---|---|
| py_compile CANONICAL | 117/0 | 117/0 | — |
| pyflakes | **516/100** | 516/100 | — (новых warnings нет) |
| AST startup-chain | 879/0 | 879/0 | — |
| importsmoke | 17/17 | 17/17 | — |
| tm74 tests | **30/30** | новый | — |
| tm74 recon | **8/8 «до»** | новый | — |
| tm73 tests | 42/42 | 42/42 | — |
| tm72 tests | 35/35 | 35/35 | — |
| tm71 tests | 17/17 | 17/17 | — |
| tm70 lifecycle main AFTER | 38/38 | 38/38 | — |
| tm4 | 34/34 | 34/34 | — |
| tm5 | 23/23 | 23/23 | — |
| tm6 | 65/65 | 65/65 | — |
| tm61 | 50/50 | 50/50 | — |
| tm3 | 45/45 | 45/45 | — |
| tm31 | 28/28 | 28/28 | — |
| c1/c2/c3/c11 | 33/75/86/15 | те же | — |
| i1/i2/tbl1/tbl12/charact | 94/39/109/70/24 | те же | — |
| t2 (3 сьюта), tm1, tm1_1, tm2 | зелёные | те же | — |
| regress | 5a12501f / 44828d90 / c413d563 == эталон | эталон | первый прогон батареи упал по отсутствию `stage-regress/inputs/` (батарейный скрипт их не сидирует — урок «sed-copied battery loses fixtures»); после копирования фикстур из tm3-стадии — эталон |
| e2e | verdict OK, aggregate **982e72a247f0a6ac == эталон** | эталон | — |
| smoke | 40 items, SMOKE OK (10.1s) | 40 OK | — |

## 6. Найдено, но не исправлено

| # | Находка | Статус |
|---|---|---|
| 1 | `tm_database.tm_metadata` — мёртвое поле с TM7-времён: объявляется `= {}`, нигде не заполняется, но из него читают 5+ мест (монолит, воркеры, translation_memory.py). Теперь монолит его не читает; в `modules/translation_memory.py` (search_all_batch, get_exact_match и др.) — осталось: все вызовы идут с пустым словарём и падают в fallback-slug. Чистка — кандидат в 8.18 (удалить поле и слагаемые-чтения). | записано |
| 2 | `database_manager.search_all` (:2169/:2189) и легаси-ветка монолита строят подпись `tm_id.replace('_',' ').title()` прямо в db-слое. Не чинено в db-слое (слой не имеет доступа к метаданным имён; монолитный резолв на показе/построении покрывает пользователя). Если db-метод когда-нибудь вызовут напрямую для UI без резолва — slug вернётся. | записано |
| 3 | `get_exact_matches_batch`/`search_fuzzy_matches_batch` (db) вообще не возвращают tm_name — batch-путь монолита дополняет резолвом. Не баг после TM7.4, но асимметрия слоёв. | записано |
| 4 | Reverse-легаси ветка `_perform_delayed_lookup` суффиксирует « (Reverse)» поверх резолвнутого имени; ветка сама помечена в коде как функционально избыточная (дублирует bidirectional-поиск db) — снос в 8.18. | записано |
| 5 | TM7.3 §6 п.3 формулировка «Browse All и Match Panel показывают имя» была неверна для Match Panel — исправлено этим батчем; сама таблица §6 TM7.3 не редактируется задним числом. | отмечено |

## 7. Ручные тесты для Дмитрия (D:\Supervertaler_clean)

**Копировать:** `Supervertaler.py`, `modules/superlookup.py` (других продуктовых изменений нет).

**T-TM7.4a — имя TM с дефисами в Match Panel.** Цель: блок «TM Target» показывает имя
базы точно как в списке. Шаги: (1) 💾 TMs → TM List → убедись, что есть TM с дефисами в
имени (например `muse-glimmer-30b_backup`); если нет — создай или переименуй существующую;
(2) включи её Read-галку; (3) открой проект, где исходник какого-то сегмента совпадает с
записью этой TM (кликни такой сегмент); (4) посмотри Match Panel → блок «✅ TM Target».
Ожидаемое: под текстом перевода подпись вида `muse-glimmer-30b_backup (100%)` — с теми же
дефисами/подчёркиваниями, как имя в TM List. Провал: подпись `muse glimmer 30B Backup`
(красиво-обработанный slug) или подчёркнутый вариант `muse_glimmer_30b_backup`.

**T-TM7.4b — переименование обновляет Match Panel сразу.** Цель: новое имя без
перезапуска. Шаги: (1) после T-TM7.4a: 💾 TMs → TM List → двойной клик по имени той же
TM → новое имя (например `muse-glimmer-30b-v2`) → Enter; (2) вернись в сетку и кликни тот
же сегмент. Ожидаемое: в «TM Target» новое имя сразу. Провал: старое имя до закрытия
программы.

**T-TM7.4c — имя в SuperLookup.** Цель: вкладка TMs в SuperLookup показывает имена.
Шаги: Tools → SuperLookup (Ctrl+K) → вкладка TMs → в поиск введи текст, который точно
есть в записи TM → Enter. Ожидаемое: в колонке «TM Name» (и в вертикальном списке —
строка «#1 - TM: …») имя TM как в TM List, не вариант с подчёркиваниями и не «Unknown».
Провал: slug/«Unknown».

## 8. Хэши и numstat

| Файл | Строк до | Строк стало | git-блоб до (LF) | git-блоб стало (LF) | sha256 до (LF-байты) | sha256 стало (LF-байты) |
|---|---|---|---|---|---|---|
| Supervertaler.py | 55 750 | **55 883** | `ac3d3f08` | `b78483a4` | `ea4768b7…54bf8` | `c3c18972…31f429` |
| modules/superlookup.py | 256 | **278** | `a9978cfd` | `5c831adb` | `dc8c7056…bb0098` | `9145c1d3…c3591e` |

Замечание о конвенции (уточнено в этом батче): в отчётах TM7.2/TM7.3 и в промте «блоб LF» —
это git short-hash (`git ls-tree`, например `ac3d3f08`), а «CRLF рабочей копии» — sha256
LF-байтов файла (например `ea4768b7`); на базе TM7.3 рабочая копия уже была LF (0 CR),
так что «до»-значения совпадали. Здесь обе формы даны явно для обоих файлов.

Файлы не менялись: `modules/tm_manager_qt.py` (2405, `6f91b94d`), `modules/database_manager.py`,
`modules/translation_memory.py`, `modules/workers/tm_search.py` (slug-читающие места db-слоя
сознательно оставлены — §6 п.2/3).

(numstat коммитов: `0b050226` Supervertaler.py +144/−11, modules/superlookup.py +23/−1;
`e91c2e42` audits +879; `194ca205` docs +183.)
