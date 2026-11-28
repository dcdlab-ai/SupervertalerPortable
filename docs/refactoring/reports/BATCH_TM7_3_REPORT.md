# BATCH TM7.3 — Отчёт

**Дата:** 2026-11-28. База: TM7.2 (`ffc03a70`, локально, не запушен — Дмитрий пушит TM7.2+TM7.3 вместе).
**Статус:** выполнено, ждёт вердикта координатора. Пуша нет.

## 1. Замечания Дмитрия → что сделано

| # | Замечание | Фикс |
|---|---|---|
| 1 | Отметки радио/галок диалога не видны под темой | Радио → `CheckmarkRadioButton`, Read-галки → `CheckmarkCheckBox` (project_tm_dialog.py) — тот же вид, что колонки Read/Write вкладки TMs |
| 2 | Пункт меню не кликается без проекта, но не серый | Всегда enabled; без проекта — то же модальное окно, что «Project Info» («No Project» / «Please open or create a project first.»); enable-синхронизация из `update_window_title` удалена |
| 3 | «Resources → TM» в логе; скобка неверна | 6 пользовательских текстов с «Resources →» исправлены на реальные пути; скобка «(A new project starts with every TM off.)» убрана (после TM7.2 неверна) |
| 4 | Переименование TM: не персистится, ломает Export/Edit/Delete | itemChanged-валидация + запись в БД через `update_tm`; выбор TM в 4 обработчиках по db id из UserRole; Dmitry: «ПЕРЕИМЕНОВАНИЕ ОСТАВИТЬ» |
| 5 | Второй New Project = Afrikaans/Afrikaans → «Invalid Languages» | Гипотеза координатора подтверждена замером (recon R5); дефолты через `_select_lang_in_combo` (base_code-сопоставление) + фолбэк на settings.json + запрет одинаковой пары |
| 6 | — | Пометка «HISTORICAL BEFORE» в шапке tm71_recon_realpath.py |

## 2. Разведка и «до»-замеры (tm73_recon_before.py, worktree HEAD=TM7.2)

Один скрипт, два дерева:
- **«До» (TM7.2-дерево): 9/9** — воспроизведены все симптомы:
  - R2: пункт меню disabled (`isEnabled=False` — «выглядит доступным, не кликается» = Windows не отрисовывает серость), клик без модалки;
  - R4: правка имени живёт только в виджете (БД = старое имя), Export → «Could not find selected TM»;
  - R5: после первого проекта глобальная пара = коды `('en','ru')`, второй диалог показывает **`('Afrikaans','Afrikaans')`** — гипотеза координатора подтверждена (setCurrentText(код) по name-комбобоксу молча no-op → первый элемент списка).
- **«После» (новый код): 9 probes, 5 FAIL = ровно 5 исправленных пунктов** (enabled+модалка; клик показывает «No Project»; Export находит TM; БД = «Renamed In Widget»; дефолты = «English/Russian»).

R4-детали «до»: `itemChanged` НЕ был подключён; EditTriggers по умолчанию позволяли редактирование; Export/Edit/Delete/контекст-меню искали TM по тексту ячейки (`t['name'] == tm_name`, 4 места); «TM Maintenance» имени не использует (общий диалог — не ломался, что подтвердил Дмитрий).

## 3. Реализация

**Задача 1 (project_tm_dialog.py, 223→231):** импорт `CheckmarkCheckBox, CheckmarkRadioButton`; три радио и Read-галки таблицы переведены; поведение (клики, stacking) не менялось.

**Задача 2 (Supervertaler.py):** `_show_project_tm_dialog(create_mode=False)` без проекта показывает `QMessageBox.information(self, "No Project", "Please open or create a project first.")` — те же строки, что у Project Info (оба места без `self.tr` — стиль Project Info сохранён, отмечено в §8); lambda-подключение меню без изменений; enable-синк в `update_window_title` удалён (−4 строки).

**Задача 3 (Supervertaler.py, 6 текстов):**
- :51856 лог «No TM is switched on…» → «…Tick 'Read' for the TM you want on the TMs tab (Read column), or use Project → Project Translation Memories...»; скобка убрана (после TM7.2 все пути создания дают явный выбор — проверено tm72 recon R1–R4);
- :40933/:40941 Match Panel HTML «Go to Resources → TM» → «Go to the TMs tab (Read column)…» / «…TMs tab…»;
- :39681/:39689 «Send Segments to TM» QMessageBox → «on the TMs tab» / «on the TMs tab (Write column)»;
- :14580/:15149/:15498/:54699 терmbase-тексты → «on the Termbases tab» / «Termbases tab → tick the Read and Write boxes» / «…(Write column)».
- Не тронуты: докстринги (2), статистика «Resources: <имя TM>» (не путь меню, а подпись), легаси-докстринг Superlookup.

**Задача 4 (Supervertaler.py):**
- name_item получает `setData(UserRole, tm['id'])` при заполнении (:11135);
- новый статик `_tm_from_row()` — выбор по db id из UserRole;
- 4 обработчика переведены: `_export_tm_to_tmx`, `_delete_tm`, `_show_tm_editor_dialog`, `_show_tm_context_menu`;
- `itemChanged`-хендлер `on_tm_name_changed`: пустое → откат + лог «⚠️ TM rename cancelled: the name cannot be empty (kept '…')»; дубликат (case-insensitive) → откат + «…is already used by another TM»; успех → `update_tm(name=…)` + лог «✅ TM renamed: 'old' → 'new' (tm_id: …)»; slug и Read/Write не трогаются; никаких модалок;
- `_tm_restore_name` восстанавливает текст под `tm_table.blockSignals` (QTableWidgetItem не имеет blockSignals — поймано сьютом run-4, продукт-фикс).

**Задача 5 (Supervertaler.py new_project):** `setCurrentText(self.source_language)` → `_select_lang_in_combo(combo, value)` (существующий хелпер :109, base_code-сопоставление name-or-code; используется docx/multifile-диалогами — дублей не создано). Значение: `self.source_language` (код после синхронизации) с фолбэком на `ui.language_settings` из settings.json при пустом/нераспознанном; пост-проверка «оба комбобокса = один язык» → сдвиг target на «Russian»/index 1. Смысл синхронизации «глобальная пара = пара проекта» не менялся.

## 4. Тесты

**`tm73_tests.py` (новый, 42 checks) — run-5: 42/42.** Платформа «windows», окно за экраном:
- T1 light+dark (по 8): пиксельный замер зелёной отметки (#4CAF50) у выбранного радио; переезд отметки после реального клика; ✓-пиксели у включённой Read-галки, их отсутствие у выключенной; клик по индикатору тикает;
- T2 (5): действие enabled без проекта; клик = модалка «No Project» с тем же текстом, что у Project Info; с проектом — модалки нет;
- T3 (3): лог «No TM is switched on» через реальный `_search_mt_and_llm_matches`; содержит «TMs tab» и «Project Translation Memories»; без «Resources»;
- T4 (14): переименование персистится в БД; лог; slug не менялся; имя переживает refresh (строка ищется заново по UserRole); Export после переименования без «Could not find»; Edit/Maintain открывает именно её (tm_id+имя, TMEditorDialog запатчен); пустое и дубликат — откат с логом; модалок нет;
- T5 (4): глобальная пара в кодах → дефолты English/Russian; нет «Invalid Languages»; кодовые de/fr → German/French.

**tm73_recon_before.py (новый, 9 probes):** см. §2 — 9/9 «до» + 5 переворотов «после».

**Правки прежних сьютов (инвариант задачи 2, прецедент TM2):** tm72_recon R5 и tm72_tests C6 «disabled без проекта» → «(TM7.3) enabled без проекта» — после переписывания **tm72 recon 39/39, tm72 tests 35/35**.

## 5. Полная батарея

| Проверка | Стало | Было (TM7.2) | Причина |
|---|---|---|---|
| py_compile CANONICAL | 117/0 | 117/0 | — |
| pyflakes | **516/100** | 516/100 | мой warning :11450 (мёртвый tm_name) убран; предсуществующий f-string :11498 в мёртвой ветке Set-as-Project (8.18) не тронут |
| AST startup-chain | 879/0 | 879/0 | новые вызовы компенсируются удалённым именным поиском |
| importsmoke | 17/17 | 17/17 | — |
| tm73 tests | **42/42** | новый | — |
| tm73 recon | **9/9 до + 5 переворотов после** | новый | — |
| tm72 recon | **39/39** (R5 переписан) | 39/39 | инвариант задачи 2 |
| tm72 tests | **35/35** (C6 переписан) | 35/35 | инвариант задачи 2 |
| tm4 | 34/34 | 34/34 | — |
| tm5 | 23/23 | 23/23 | — |
| tm6 | 65/65 | 65/65 | — |
| tm61 | 50/50 | 50/50 | — |
| tm3 | 45/45 | 45/45 | — |
| tm31 | 28/28 | 28/28 | — |
| tm71 tests | 17/17 | 17/17 | — |
| tm70 main AFTER | 38/38 | 38/38 | — |
| tm70 foreign | 7/7 (первый FAIL — мой прогон без .svproj-копии, известный) | 7/7 | — |
| regress | 5a12501f / 44828d90 / c413d563 == эталон | эталон | — |
| e2e | verdict OK, aggregate **982e72a247f0a6ac == эталон** | эталон | первое чтение поймало файл в момент записи (гонка, известный эффект TM7.2) |
| smoke | 40 items, SMOKE OK (10.3s) | 40 OK | — |

## 6. Найдено, но не исправлено

| # | Находка | Статус |
|---|---|---|
| 1 | Два хелпера нормализации языка: `_select_lang_in_combo` (монолит, :109) и `_canonical_lang_name` (quicktrans.py, :113) решают одну задачу разными путями; TM6-хелпер `_global_default_lang_codes` — третий. Все три живые; объединение — кандидат в чистку 8.18. | записано |
| 2 | `_canonical_lang_name` (quicktrans) существует с TM6, но монолитные setCurrentText-места его не использовали — теперь не используется и не нужен в new_project (закрыто `_select_lang_in_combo`); прочие setCurrentText-места (Settings :19244 — name-комбобокс, сохраняет currentText — корректно). | проверено |
| 3 | Имя TM как ключ: оставшиеся места — Browse All «TM:» и Match Panel «TM Target» показывают имя (отображение, не ключ — правило выбора внутреннее); «TM Maintenance» имени не использует. Греп `t['name'] ==` — 0 hits. | проверено |
| 4 | Строки Project Info «No Project»/«Please open…» без self.tr — мой модал повторил стиль (промпт 2.1 допускает; отмечено). | записано |
| 5 | «A new project starts with every TM off» removed: неверно после TM7.2 только в части New Project (наследование устранено диалогом); для «внешних» сценариев (открытие старого .svproj без снапшота) остаётся верным, но в тексте сообщения путь уже указан явно. | записано |
| 6 | tm73 recon R4 в AFTER-прогоне дошёл до реального QFileDialog (Export находит TM) — потребовался стаб; на «до»-дереве не доходил (падал раньше). | наблюдалось |

## 7. Ручные тесты для Дмитрия (D:\Supervertaler_clean)

**Копировать:** `Supervertaler.py`, `modules/project_tm_dialog.py` (других продуктовых изменений нет; `modules/tm_manager_qt.py` НЕ менялся в TM7.3).

**T-TM7.3a — видимые отметки диалога.** Цель: отметки режимов и Read видны в обеих темах. Шаги: Project → New Project (Paste Text, любой текст) → в диалоге TM: у выбранного режима зелёная отметка; кликни другой режим — отметка переедет; «Use existing TMs» → у включённых Read зелёная ✓, у выключенных пустая рамка; клики работают. View → тёмная тема → повторить. Ожидаемое: отметки видны всегда. Провал: пустые индикаторы, как раньше.

**T-TM7.3b — пункт меню без проекта.** Цель: без проекта — понятная модалка. Шаги: Project → Close Project → Project → «📁 Project Translation Memories…». Ожидаемое: окно «No Project» / «Please open or create a project first.» — как у «📋 Project Info…». Провал: ничего не происходит (как раньше).

**T-TM7.3c — текст при отсутствии активных TM.** Цель: путь в подсказке существует. Шаги: создай проект с режимом «No TM» → выбери сегмент с исходником → открой Match Panel/вызови подбор (выбор сегмента). Ожидаемое: в логе «No TM is switched on…» с «TMs tab (Read column)» и «Project → Project Translation Memories...»; слов «Resources» нет. Провал: «Resources» в тексте.

**T-TM7.3d — переименование TM персистентно.** Цель: переименование живёт вечно и ничего не ломает. Шаги: 💾 TMs → TM List → двойной клик по имени тестовой TM → новое имя → Enter → проверь: (1) имя в списке новое; (2) закрыть/открыть программу — новое; (3) сменить проект — новое; (4) создать новый проект (любой режим TM-диалога) — новое; (5) Export TM на ней — файл создаётся, записи те же; (6) Edit/Maintain TM — открывает её; (7) TM Maintenance — открывается; (8) Delete TM — удаляет именно её (на тестовой TM). Сверяй ТЕКСТ записей. Провал: имя откатилось, «Could not find selected TM», удалилась не та TM.

**T-TM7.3e — валидация имени.** Цель: пустое/дубликат откатываются тихо. Шаги: переименуй TM в пустое (Enter сразу) и в имя другой TM. Ожидаемое: имя вернулось прежним, в логе по строке на каждый случай, никаких окон. Провал: пустое имя сохранилось или окно с ошибкой.

**T-TM7.3f — новое имя везде.** Цель: имя из БД во всех отображениях. Шаги: после T-TM7.3d открой Browse All («TM:»-список) и Match Panel (TM Target). Ожидаемое: везде новое имя. Провал: старое имя.

**T-TM7.3g — языки второго New Project.** Цель: дефолты всегда правильные. Шаги: Project → New Project дважды подряд (Paste Text, 2–3 предложения) — оба раза в диалоге English → Russian и создание проходит без «Invalid Languages»; затем Open Project любого → New Project — снова правильные. Провал: Afrikaans/Afrikaans или «Invalid Languages».

**T-TM7.3h (по желанию) — DOCX/multifile диалог TM.** Шаги: Import → Document (DOCX) и Import → Folder (multifile) → после создания проекта появляется диалог «Translation Memories for this project». (Не проверялось ранее; в сборке есть Okapi.)

## 8. Хэши и numstat

Supervertaler.py: 55 646 → **55 750** строк; CRLF до `910b4405` → **ea4768b7**; блоб LF до `8fd9678c` → **ac3d3f08**.
modules/project_tm_dialog.py: 223 → **231** (LF `31f612db`; blob `f91c35b5`).
modules/tm_manager_qt.py: 2405, `6f91b94d` — НЕ менялся в TM7.3.

(numstat коммитов — финальный блок PROJECT_STATUS-коммита.)
