# -*- coding: utf-8 -*-
r"""
BATCH TM6 suite — гейт «после».

Часть А (Browse All): двойной клик / F2 открывают ТОЛЬКО-ЧТЕНИЕ редактор
(_ROCellEditor через _BrowserCellDelegate.createEditor), фрагмент текста
выделяется и копируется, запись невозможна (setModelData no-op), Delete/
Backspace в редакторе не удаляют записи TM, закрытие на Esc/потере фокуса/
Refresh/Filter/Clear/«TM:»/Search in/Whole words/сортировке/подвкладке/
скрытии окна; контраст текста и выделения ≥ 4.5:1 в светлой и тёмной темах
по пикселям реально отрисованного окна; подсветка найденного в ячейке не
изменена; регресс: одиночный клик + Ctrl+C = вся ячейка, Delete по строке =
окно подтверждения с ID.
Путь РЕАЛЬНЫЙ монолита: главное окно → вкладка 💾 TMs → подвкладка
📖 Browse All (win._tm_browse_manager.browser_table).

Часть Б (языковая пара по умолчанию): реальные кнопки «+ Create New TM» и
«+ Create New» (термбазы) открывают диалоги с парой из ГЛОБАЛЬНЫХ настроек
(en → ru предсозданы в settings.json до запуска); создание TM/термбазы
пишет базовые коды (en/ru) в метаданные; неизвестное/пустое значение не
падает и оставляет поле пустым; путь «📥 Import TMX» не тронут (AST).

Запуск (из репозитория E:\Dev\SupervertalerPortable), платформа «windows»
с реальными шрифтами, окно за пределами экрана:
  TM6_STAGE_DIR=<stage> E:\Dev\python-embed\python.exe -u ^
    docs/refactoring/audits/tm6_tests.py > <stage>\out\tests.log 2>&1

Код выхода: 0 = все PASS, 1 = есть FAIL.
"""

import json
import os
import pathlib
import sys

STAGE = pathlib.Path(os.environ.get(
    "TM6_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\batch-tm6\run-001"))
ISO = STAGE / "iso-suite"
OUT = STAGE / "out"
OUT.mkdir(parents=True, exist_ok=True)

import shutil
if ISO.exists():
    shutil.rmtree(ISO)
os.makedirs(OUT / "tm6-evidence", exist_ok=True)

os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
for d in ('Desktop', 'Documents', 'Downloads', 'tmp'):
    (ISO / d).mkdir(parents=True, exist_ok=True)

# Предусловие Части Б: глобальная пара English → Russian сохранена ДО
# запуска (как если бы пользователь настроил её в Settings).
# SUPERVERTALER_DATA_ROOT резолвит данные в <env>/Supervertaler.
settings_dir = ISO / 'Supervertaler' / 'workbench' / 'settings'
settings_dir.mkdir(parents=True, exist_ok=True)
(settings_dir / 'settings.json').write_text(json.dumps({
    'ui': {'language_settings': {'source_language': 'English',
                                 'target_language': 'Russian'}}
}, ensure_ascii=False, indent=1), encoding='utf-8')

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
# Платформа с РЕАЛЬНЫМИ шрифтами (требование Части А: пиксельные проверки
# контраста и реальные события мыши); окно двигается за пределы экрана.
os.environ.pop('QT_QPA_PLATFORM', None)

import faulthandler
faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)

PASSED = 0
FAILED = 0
FAILNAMES = []
FACTS = {}


def check(name, cond, detail=None):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', name, flush=True)
    else:
        FAILED += 1
        FAILNAMES.append(name)
        print('FAIL', name, '->', repr(detail), flush=True)


def pump(app, times=10):
    for _ in range(times):
        app.processEvents()


from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox, QLineEdit,
                             QPlainTextEdit, QPushButton, QTabWidget,
                             QTableWidget, QComboBox, QAbstractItemView)

QMessageBox.information = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

# Реальные окна подтверждения перехватываются: текст запоминается,
# кнопка задаётся переменной (No = отмена удаления, Yes = подтвердить).
QUESTION_CALLS = []
QUESTION_ANSWER = {'value': QMessageBox.StandardButton.No}


def _question_stub(*a, **k):
    title = k.get('title') or (a[1] if len(a) >= 2 else '')
    text = k.get('text') or (a[2] if len(a) >= 3 else '')
    QUESTION_CALLS.append({'title': str(title), 'text': str(text)})
    return QUESTION_ANSWER['value']


QMessageBox.question = staticmethod(_question_stub)

# QDialog.exec перехватывается ТОЛЬКО точечно (контекстные стабы ниже);
# по умолчанию любой неожидаемый диалог закрывается как Rejected.
QDialog.exec = staticmethod(lambda *a, **k: QDialog.DialogCode.Rejected)

# QApplication ДОЛЖЕН существовать до импорта монолита (модульный импорт
# строит виджеты).
app = QApplication.instance() or QApplication(sys.argv)

import Supervertaler as SV  # noqa: E402

print('[tm6] building window (1-2 min)...', flush=True)
win = SV.SupervertalerQt()
for _ in range(60):
    pump(app)
print('[tm6] window built', flush=True)
# Окно реально показано (события мыши), но за пределами экрана.
win.resize(1500, 950)
win.move(-3000, -3000)
win.show()
QTest.qWait(300)
pump(app, 10)

DB_PATH = str(ISO / 'Supervertaler' / 'resources' / 'supervertaler.db')


# ---------------------------------------------------------------------------
# Помощники Части А
# ---------------------------------------------------------------------------

def long_text(lines, chars_per_line=110):
    words = ["translation", "infantry", "division", "orders", "move"]
    unit, n = [], 0
    while n < chars_per_line:
        w = words[len(unit) % len(words)]
        unit.append(w)
        n += len(w) + 1
    return (" ".join(unit) + " ") * lines


def visible_editors(table):
    return [e for e in table.viewport().findChildren(QPlainTextEdit)
            if e.isVisible()]


def real_dclick(table, pos):
    """Real double-click: Press, Release, DblClick, Release — the view
    starts editing only when pressedIndex == index, which needs the first
    press (recon: bare mouseDClick is a fresh press for the view)."""
    QTest.mousePress(table.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, pos)
    QTest.mouseRelease(table.viewport(), Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier, pos)
    QTest.mouseDClick(table.viewport(), Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier, pos)
    QTest.mouseRelease(table.viewport(), Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier, pos)


def real_click(table, pos):
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, pos)


def goto_browse_all():
    """Реальный путь монолита: вкладка 💾 TMs → подвкладка 📖 Browse All."""
    win._switch_main_tab("TMs")
    pump(app)
    current = win.main_tabs.currentWidget()
    for tw in current.findChildren(QTabWidget):
        for i in range(tw.count()):
            if "Browse All" in tw.tabText(i):
                tw.setCurrentIndex(i)
                pump(app)
                QTest.qWait(300)
                pump(app, 10)
                return win._tm_browse_manager
    return None


def db_count():
    cur = win.db_manager.cursor
    cur.execute("SELECT COUNT(*) FROM translation_units")
    return int(cur.fetchone()[0])


def db_text(entry_id):
    cur = win.db_manager.cursor
    cur.execute("SELECT source_text, target_text FROM translation_units "
                "WHERE id=?", (entry_id,))
    row = cur.fetchone()
    return tuple(row) if row else None


def find_button_in(widget, text):
    for btn in widget.findChildren(QPushButton):
        if btn.text() == text:
            return btn
    return None


def click_refresh(mgr):
    btn = find_button_in(mgr.browser_tab, "🔄 Refresh")
    if btn is not None:
        btn.click()
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    return btn is not None


# --- пиксельные метрики (общие с tm31) -------------------------------------

def _chan(v):
    v = v / 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def wcag_luminance(color):
    return (0.2126 * _chan(color.red())
            + 0.7152 * _chan(color.green())
            + 0.0722 * _chan(color.blue()))


def wcag_contrast(c1, c2):
    l1, l2 = sorted((wcag_luminance(c1), wcag_luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def ink_metrics(img, tol=70):
    """(bg, text) по всему изображению: доминирующий цвет = фон,
    «ядро чернил» = самые далёкие от фона пиксели."""
    counts = {}
    for y in range(img.height()):
        for x in range(img.width()):
            name = img.pixelColor(x, y).name()
            counts[name] = counts.get(name, 0) + 1
    bg = QColor(max(counts, key=counts.get))
    dists = {}
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            d = (abs(c.red() - bg.red()) + abs(c.green() - bg.green())
                 + abs(c.blue() - bg.blue()))
            if d > tol:
                dists.setdefault(d, []).append(c)
    if not dists:
        return bg, None
    core = dists[max(dists)]
    text = QColor(sum(c.red() for c in core) // len(core),
                  sum(c.green() for c in core) // len(core),
                  sum(c.blue() for c in core) // len(core))
    return bg, text


def grab_widget(widget):
    return widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


def count_highlight_pixels(img, color="#ffd54f", tol=10):
    target = QColor(color)
    n = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - target.red()) <= tol
                    and abs(c.green() - target.green()) <= tol
                    and abs(c.blue() - target.blue()) <= tol):
                n += 1
    return n


# ---------------------------------------------------------------------------
# Часть А: реальный путь TMs → Browse All
# ---------------------------------------------------------------------------

mgr = goto_browse_all()
check("A0 предусловие: Browse All открыт по реальному пути "
      "(win._tm_browse_manager)", mgr is not None
      and mgr.browser_table.isVisible(), 'mgr=None' if mgr is None else '')
table = mgr.browser_table if mgr else None

# Seed записей в БД приложения (реальная база изолированного профиля).
if table is not None:
    cur = win.db_manager.cursor
    cur.execute(
        "INSERT INTO translation_memories (name, tm_id, source_lang, target_lang) "
        "VALUES ('TM6 suite TM', 'tm6a', 'en', 'ru')")
    win.db_manager.connection.commit()
    win.db_manager.add_translation_unit(source=long_text(6), target=long_text(6),
                                        source_lang='en', target_lang='ru',
                                        tm_id='tm6a')
    win.db_manager.add_translation_unit(source="short pair",
                                        target="короткая пара",
                                        source_lang='en', target_lang='ru',
                                        tm_id='tm6a')
    win.db_manager.add_translation_unit(source="to delete pair",
                                        target="удаляемая пара",
                                        source_lang='en', target_lang='ru',
                                        tm_id='tm6a')
    mgr.refresh_browser()
    QTest.qWait(200)
    pump(app, 10)

LONG_ROW = 0 if table is not None and table.rowCount() > 0 else -1


def long_cell_rect():
    item = table.item(LONG_ROW, 1)
    return table.visualItemRect(item)


def short_row():
    for r in range(table.rowCount()):
        it = table.item(r, 1)
        if it is not None and it.text() == "short pair":
            return r
    return -1


def open_editor_on_long_cell():
    real_dclick(table, long_cell_rect().center())
    pump(app, 10)
    eds = visible_editors(table)
    return eds[0] if eds else None


if table is not None:
    log_lines = []
    mgr.log = lambda m: log_lines.append(str(m))

    # --- A2/A3: открытие редактора ------------------------------------------
    ed = open_editor_on_long_cell()
    check("A1 двойной клик открывает read-only редактор",
          ed is not None and ed.isReadOnly(), 'no editor' if ed is None else '')
    if ed is not None:
        cell_item = table.item(LONG_ROW, 1)
        check("A1 текст редактора == текст ячейки",
              ed.toPlainText() == cell_item.text(),
              {'ed': len(ed.toPlainText()), 'cell': len(cell_item.text())})
        check("A1 геометрия редактора == ячейка (высота строки)",
              ed.geometry() == long_cell_rect(),
              {'ed': str(ed.geometry()), 'cell': str(long_cell_rect())})
        check("A1 перенос по словам включён",
              ed.lineWrapMode() == QPlainTextEdit.LineWrapMode.WidgetWidth, '')
    else:
        check("A1 текст редактора == текст ячейки", False, 'no editor')
        check("A1 геометрия редактора == ячейка (высота строки)", False, 'no editor')
        check("A1 перенос по словам включён", False, 'no editor')

    # F2
    real_click(table, long_cell_rect().center())
    pump(app)
    QTest.keyClick(table, Qt.Key.Key_F2)
    pump(app, 10)
    eds = visible_editors(table)
    check("A3 F2 открывает read-only редактор",
          len(eds) == 1 and eds[0].isReadOnly(), f'n={len(eds)}')
    if eds:
        QTest.keyClick(eds[0], Qt.Key.Key_Escape)
        pump(app, 10)

    # --- A4/A5: выделение фрагмента и копирование ---------------------------
    ed = open_editor_on_long_cell()
    check("A4 предусловие: редактор открыт для выделения", ed is not None)
    if ed is not None:
        # Реальные клавиши: Shift+Right × 7 → выделение первых 7 символов.
        for _ in range(7):
            QTest.keyClick(ed, Qt.Key.Key_Right,
                           Qt.KeyboardModifier.ShiftModifier)
        pump(app)
        frag = ed.textCursor().selectedText()
        check("A4 фрагмент выделен (selectedText непуст)", len(frag) > 0,
              f'sel={frag[:20]!r}')
        QApplication.clipboard().clear()
        QTest.keyClick(ed, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        pump(app)
        clip = QApplication.clipboard().text()
        check("A4 Ctrl+C помещает в буфер ВЫДЕЛЕННЫЙ фрагмент",
              clip == frag, {'clip': clip[:30], 'sel': frag[:30]})

        # Без выделения: как обычный Ctrl+C (вся ячейка).
        cur = ed.textCursor()
        cur.clearSelection()
        ed.setTextCursor(cur)
        pump(app)
        QApplication.clipboard().clear()
        QTest.keyClick(ed, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        pump(app)
        check("A5 Ctrl+C без выделения = весь текст ячейки",
              QApplication.clipboard().text() == table.item(LONG_ROW, 1).text())

        # --- A6: setModelData — no-op (Esc) ---------------------------------
        cell_before = table.item(LONG_ROW, 1).text()
        db_before = db_text(table.item(LONG_ROW, 0).data(Qt.ItemDataRole.UserRole))
        log_before = len(log_lines)
        QTest.keyClick(ed, Qt.Key.Key_Escape)
        pump(app, 10)
        check("A6 Esc закрыл редактор", len(visible_editors(table)) == 0)
        check("A6 текст ячейки не изменился",
              table.item(LONG_ROW, 1).text() == cell_before)
        check("A6 запись в БД не изменилась",
              db_text(table.item(LONG_ROW, 0).data(Qt.ItemDataRole.UserRole))
              == db_before)
        check("A6 лог чист (нет updated/deleted при работе редактора)",
              not any(('updated' in m or 'deleted' in m)
                      for m in log_lines[log_before:]),
              str(log_lines[log_before:]))
    else:
        check("A4 фрагмент выделен (selectedText непуст)", False, 'no editor')
        check("A4 Ctrl+C помещает в буфер ВЫДЕЛЕННЫЙ фрагмент", False, 'no editor')
        check("A5 Ctrl+C без выделения = весь текст ячейки", False, 'no editor')
        check("A6 Esc закрыл редактор", False, 'no editor')
        check("A6 текст ячейки не изменился", False, 'no editor')
        check("A6 запись в БД не изменилась", False, 'no editor')
        check("A6 лог чист (нет updated/deleted при работе редактора)", False,
              'no editor')

    # --- A7: Delete/Backspace в редакторе ------------------------------------
    entry_id_long = table.item(LONG_ROW, 0).data(Qt.ItemDataRole.UserRole)
    ed = open_editor_on_long_cell()
    check("A7 предусловие: редактор открыт", ed is not None)
    if ed is not None:
        ed_text_before = ed.toPlainText()
        QUESTION_CALLS.clear()
        count_before = db_count()
        for key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            QTest.keyClick(ed, key)
            pump(app, 5)
        pump(app, 10)
        check("A7 Delete/Backspace в редакторе НЕ открывают окно подтверждения",
              len(QUESTION_CALLS) == 0, str(QUESTION_CALLS)[:120])
        check("A7 записи TM не удаляются (счётчик БД прежний)",
              db_count() == count_before,
              {'before': count_before, 'after': db_count()})
        check("A7 редактор остался открыт, текст цел",
              len(visible_editors(table)) == 1
              and ed.toPlainText() == ed_text_before)
        QTest.keyClick(ed, Qt.Key.Key_Escape)
        pump(app, 10)

    # --- A8: регресс — Delete по выделенной строке (окно с ID) --------------
    QUESTION_CALLS.clear()
    count_before = db_count()
    real_click(table, long_cell_rect().center())
    pump(app)
    check("A8 предусловие: строка выделена кликом, редактора нет",
          len(visible_editors(table)) == 0 and bool(table.selectedIndexes()))
    QTest.keyClick(table, Qt.Key.Key_Delete)
    pump(app, 10)
    check("A8 Delete по строке открывает окно подтверждения (регресс TM2)",
          len(QUESTION_CALLS) == 1
          and 'Confirm Deletion' in QUESTION_CALLS[0]['title']
          and str(entry_id_long) in QUESTION_CALLS[0]['text'],
          str(QUESTION_CALLS)[:150])
    QUESTION_ANSWER['value'] = QMessageBox.StandardButton.No
    check("A8 отмена в окне — запись осталась (счётчик БД прежний)",
          db_count() == count_before)
    # Подтверждённое удаление — реальный путь (расходуемая третья запись;
    # короткая остаётся для контрастных проверок A20).
    disp_r = -1
    for r in range(table.rowCount()):
        it = table.item(r, 1)
        if it is not None and it.text() == "to delete pair":
            disp_r = r
            break
    if disp_r >= 0:
        QUESTION_CALLS.clear()
        QUESTION_ANSWER['value'] = QMessageBox.StandardButton.Yes
        real_click(table, table.visualItemRect(table.item(disp_r, 1)).center())
        pump(app)
        QTest.keyClick(table, Qt.Key.Key_Delete)
        pump(app, 10)
        check("A8 подтверждённое Delete удаляет запись и логирует",
              db_count() == count_before - 1
              and any('deleted' in m for m in log_lines),
              {'count': db_count(), 'log': log_lines[-3:]})
        QUESTION_ANSWER['value'] = QMessageBox.StandardButton.No
    mgr.refresh_browser()
    pump(app, 10)

    # --- A9: одиночный клик + Ctrl+C = вся ячейка (как раньше) --------------
    real_click(table, long_cell_rect().center())
    pump(app)
    QApplication.clipboard().clear()
    QTest.keyClick(table, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    pump(app)
    check("A9 одиночный клик + Ctrl+C на таблице = весь текст ячейки "
          "(без редактора)", len(visible_editors(table)) == 0
          and QApplication.clipboard().text()
          == table.item(table.currentRow(), 1).text())

    # --- A10/A11: Esc и потеря фокуса ----------------------------------------
    ed = open_editor_on_long_cell()
    if ed is not None:
        QTest.keyClick(ed, Qt.Key.Key_Escape)
        pump(app, 10)
        check("A10 Esc закрывает редактор", len(visible_editors(table)) == 0)
    ed = open_editor_on_long_cell()
    if ed is not None:
        rect2 = table.visualItemRect(table.item(
            1 if LONG_ROW != 1 else 0, 2))
        real_click(table, rect2.center())
        pump(app, 10)
        check("A11 клик по другой ячейке закрывает редактор (потеря фокуса)",
              len(visible_editors(table)) == 0)
    ed = open_editor_on_long_cell()
    if ed is not None:
        win.setFocus()
        pump(app, 10)
        check("A11 перевод фокуса закрывает редактор",
              len(visible_editors(table)) == 0)

    # --- A12: Refresh (реальная кнопка) --------------------------------------
    ed = open_editor_on_long_cell()
    check("A12 предусловие: редактор открыт перед Refresh", ed is not None)
    ok_btn = click_refresh(mgr)
    check("A12 реальная кнопка Refresh найдена и нажата", ok_btn)
    check("A12 Refresh закрывает редактор", len(visible_editors(table)) == 0)
    check("A12 таблица на месте после Refresh", table.rowCount() >= 1)

    # --- A13: Filter / Clear -------------------------------------------------
    mgr.browser_filter.setText("translation")
    ed = open_editor_on_long_cell()
    mgr.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    check("A13 кнопка Filter закрывает редактор",
          len(visible_editors(table)) == 0)
    mgr.browser_clear_btn.click()
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    ed = open_editor_on_long_cell()
    mgr.browser_filter.setText("translation")
    mgr.browser_filter_btn.click()
    pump(app, 10)
    mgr.browser_clear_btn.click()
    pump(app, 10)
    check("A13 Clear закрывает редактор", len(visible_editors(table)) == 0)

    # --- A14: смена «TM:» ----------------------------------------------------
    ed = open_editor_on_long_cell()
    if mgr.browser_tm_combo.count() > 1:
        mgr.browser_tm_combo.setCurrentIndex(1)
        pump(app, 10)
        QTest.qWait(150)
        pump(app, 5)
        check("A14 смена «TM:» закрывает редактор",
              len(visible_editors(table)) == 0)
        mgr.browser_tm_combo.setCurrentIndex(0)
        pump(app, 10)
    else:
        check("A14 смена «TM:» закрывает редактор", False,
              f'combo items={mgr.browser_tm_combo.count()}')

    # --- A15: «Search in» / Whole words --------------------------------------
    mgr.browser_filter.setText("translation")
    mgr.browser_filter_btn.click()
    pump(app, 10)
    ed = open_editor_on_long_cell()
    mgr.browser_search_in.setCurrentIndex(1)
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    check("A15 смена «Search in» закрывает редактор",
          len(visible_editors(table)) == 0)
    ed = open_editor_on_long_cell()
    mgr.browser_whole_words.setChecked(True)
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    check("A15 переключение Whole words закрывает редактор",
          len(visible_editors(table)) == 0)
    mgr.browser_clear_btn.click()
    pump(app, 10)

    # --- A16: сортировка кликом по заголовку ---------------------------------
    ed = open_editor_on_long_cell()
    header = table.horizontalHeader()
    sec_x = header.sectionViewportPosition(2) + header.sectionSize(2) // 2
    QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier,
                     QPoint(sec_x, header.height() // 2))
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    check("A16 сортировка кликом по заголовку закрывает редактор",
          len(visible_editors(table)) == 0)
    check("A16 сортировка применилась (индикатор сменился)",
          header.sortIndicatorSection() == 2, '')

    # --- A17: переключение подвкладки ----------------------------------------
    ed = open_editor_on_long_cell()
    nested = None
    for tw in win.main_tabs.currentWidget().findChildren(QTabWidget):
        for i in range(tw.count()):
            if "Browse All" in tw.tabText(i):
                nested = tw
                nested.setCurrentIndex(0)
                pump(app, 10)
                nested.setCurrentIndex(i)
                pump(app, 10)
                QTest.qWait(150)
                pump(app, 5)
                break
        if nested is not None:
            break
    check("A17 переключение подвкладки закрывает редактор",
          nested is not None and len(visible_editors(table)) == 0)

    # --- A18: скрытие окна (путь закрытия) -----------------------------------
    ed = open_editor_on_long_cell()
    win.hide()
    pump(app, 10)
    hidden_closed = len(visible_editors(table)) == 0
    win.show()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    check("A18 скрытие окна закрывает редактор (путь закрытия, без записи)",
          hidden_closed and db_count() >= 1)

    # --- A19: подсветка найденного в ячейке не изменена ----------------------
    mgr.browser_filter.setText("translation")
    mgr.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    img_before = grab_widget(table.viewport())
    hl_before = count_highlight_pixels(img_before)
    ed = open_editor_on_long_cell()
    # Клик по ДРУГОЙ колонке той же строки (row 0 всегда есть; строка 1
    # может не существовать при активном фильтре).
    real_click(table, table.visualItemRect(table.item(LONG_ROW, 3)).center())
    pump(app, 10)
    img_after = grab_widget(table.viewport())
    hl_after = count_highlight_pixels(img_after)
    check("A19 подсветка найденного (#FFD54F) в ячейке до == после "
          "редактора", hl_before > 0 and hl_after > 0
          and abs(hl_before - hl_after) <= max(6, hl_before // 20),
          {'before': hl_before, 'after': hl_after})
    mgr.browser_clear_btn.click()
    pump(app, 10)


# --- A20: контраст редактора, светлая тема ----------------------------------

def contrast_block(tag):
    if table is None or table.rowCount() == 0:
        check(f"A20[{tag}] контраст редактора измерим", False, 'no table')
        return
    mgr.refresh_browser()
    QTest.qWait(200)
    pump(app, 10)
    ed = open_editor_on_long_cell()
    if ed is None:
        check(f"A20[{tag}] контраст редактора измерим", False, 'no editor')
        return
    img = grab_widget(ed)
    bg, text = ink_metrics(img)
    c_normal = wcag_contrast(text, bg) if text is not None else 0
    check(f"A20[{tag}] текст на фоне редактора >= 4.5:1 "
          f"(bg={bg.name()}, text={text.name() if text else '?'}, "
          f"c={c_normal:.2f})", c_normal >= 4.5, f'{c_normal:.2f}')

    # Выделение: Ctrl+A в редакторе на КОРОТКОЙ ячейке. Замер — по пикселям
    # ВЫДЕЛЕННОЙ зоны: цвет выделения = palette.Highlight (совпадает с
    # реально отрисованным, см. probe_selcolor), инк = глифы внутри bbox
    # выделенных пикселей.
    short_r = short_row()
    ed.close()
    pump(app, 5)
    real_dclick(table, table.visualItemRect(table.item(short_r, 1)).center())
    pump(app, 10)
    eds = visible_editors(table)
    if not eds:
        check(f"A20[{tag}] выделение измеримо", False, 'no editor')
        return
    sed = eds[0]
    QTest.keyClick(sed, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    pump(app)
    cur = sed.textCursor()
    img = grab_widget(sed)
    pal = sed.palette()
    sel_bg = pal.color(pal.ColorGroup.Active, pal.ColorRole.Highlight)
    # 1) выделение реально отрисовано в окне (пиксели цвета Highlight).
    sel_px, sel_rows, sel_cols = [], [], []
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - sel_bg.red()) <= 30
                    and abs(c.green() - sel_bg.green()) <= 30
                    and abs(c.blue() - sel_bg.blue()) <= 30):
                sel_px.append((x, y))
                sel_rows.append(y)
                sel_cols.append(x)
    check(f"A20[{tag}] выделение отрисовано пикселями цвета Highlight "
          f"({sel_bg.name()}, {len(sel_px)} px)",
          cur.hasSelection() and len(sel_px) > 20,
          f'sel={len(cur.selectedText())} px={len(sel_px)}')
    # 2) инк внутри bbox выделения (глифы на выделении).
    if sel_px:
        y0, y1 = min(sel_rows), max(sel_rows)
        x0, x1 = min(sel_cols), max(sel_cols)
        dists = {}
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                c = img.pixelColor(x, y)
                d = (abs(c.red() - sel_bg.red())
                     + abs(c.green() - sel_bg.green())
                     + abs(c.blue() - sel_bg.blue()))
                if d > 70:
                    dists.setdefault(d, []).append(c)
        if dists:
            core = dists[max(dists)]
            sel_text = QColor(sum(c.red() for c in core) // len(core),
                              sum(c.green() for c in core) // len(core),
                              sum(c.blue() for c in core) // len(core))
            c_sel = wcag_contrast(sel_text, sel_bg)
        else:
            sel_text, c_sel = None, 0
    else:
        sel_text, c_sel = None, 0
    check(f"A20[{tag}] текст на ВЫДЕЛЕНИИ >= 4.5:1 "
          f"(bg={sel_bg.name()}, text={sel_text.name() if sel_text else '?'}, "
          f"c={c_sel:.2f})", c_sel >= 4.5, f'{c_sel:.2f}')
    check(f"A20[{tag}] выделение отличается от подсветки #FFD54F",
          sel_bg.name().lower() != "#ffd54f", sel_bg.name())
    QTest.keyClick(sed, Qt.Key.Key_Escape)
    pump(app, 10)
    check(f"A20[{tag}] редактор закрыт после проверок",
          len(visible_editors(table)) == 0)


theme = win.theme_manager
contrast_block("light")
theme.set_theme("Dark")
theme.apply_theme(app)
pump(app, 15)
contrast_block("dark")
# Возврат к светлой теме для остального сьюта.
theme.set_theme("Light")
theme.apply_theme(app)
pump(app, 15)

# Восстановление читаемого состояния таблицы.
if mgr is not None:
    mgr.refresh_browser()
    pump(app, 10)


# ---------------------------------------------------------------------------
# Часть Б: языковая пара по умолчанию из глобальных настроек
# ---------------------------------------------------------------------------

CAPTURED = []
EXEC_MODE = {'accept': False, 'values': []}


def _exec_capture_stub(dialog_self, *a, **k):
    CAPTURED.append(dialog_self)
    if EXEC_MODE['accept']:
        # Заполнение по ПОЗИЦИЯМ полей только что захваченного диалога
        # (ссылки на поля предыдущего диалога невалидны — диалог новый).
        flds = dialog_self.findChildren(QLineEdit)
        for i, val in enumerate(EXEC_MODE['values']):
            flds[i].setText(val)
        return QDialog.DialogCode.Accepted
    return QDialog.DialogCode.Rejected


QDialog.exec = _exec_capture_stub


def find_button(text):
    for btn in win.findChildren(QPushButton):
        if btn.text() == text:
            return btn
    return None


def open_create_tm_dialog():
    CAPTURED.clear()
    btn = find_button("+ Create New TM")
    if btn is None:
        return None, None
    btn.click()
    pump(app, 30)
    dlg = CAPTURED[0] if CAPTURED else None
    fields = dlg.findChildren(QLineEdit) if dlg is not None else []
    return dlg, fields


def open_create_tb_dialog():
    CAPTURED.clear()
    btn = find_button("+ Create New")
    if btn is None:
        return None, None
    btn.click()
    pump(app, 30)
    dlg = CAPTURED[0] if CAPTURED else None
    fields = dlg.findChildren(QLineEdit) if dlg is not None else []
    return dlg, fields


check("B0 предусловие: настройки загружены English → Russian",
      getattr(win, 'source_language', '') == 'English'
      and getattr(win, 'target_language', '') == 'Russian',
      {'src': getattr(win, 'source_language', None),
       'tgt': getattr(win, 'target_language', None)})

# B1/B2: диалог TM с парой en → ru.
dlg, fields = open_create_tm_dialog()
check("B1 «+ Create New TM» открывает диалог (реальная кнопка)",
      dlg is not None and len(fields) == 4,
      f'fields={len(fields) if dlg else "no dialog"}')
if dlg is not None and len(fields) == 4:
    check("B1 Source предзаполнен из настроек (= en)",
          fields[2].text() == 'en', fields[2].text())
    check("B1 Target предзаполнен из настроек (= ru)",
          fields[3].text() == 'ru', fields[3].text())

# B2: реальное создание TM с парой en → ru в метаданных.
tm_name = "tm6 suite TM created"
EXEC_MODE['accept'] = True
EXEC_MODE['values'] = [tm_name, 'tm6_suite_created']
CAPTURED.clear()
btn = find_button("+ Create New TM")
btn.click()
pump(app, 30)
EXEC_MODE['accept'] = False
EXEC_MODE['values'] = []
row = win.db_manager.cursor.execute(
    "SELECT source_lang, target_lang FROM translation_memories "
    "WHERE tm_id='tm6_suite_created'").fetchone()
check("B2 созданная TM имеет метаданные en → ru",
      row is not None and tuple(row) == ('en', 'ru'),
      tuple(row) if row else 'missing')

# Languages-колонка списка TM.
langs_ok = False
langs_val = None
current = win.main_tabs.currentWidget()
for t in current.findChildren(QTableWidget):
    hi = t.horizontalHeaderItem(1)
    if hi is not None and hi.text() == 'Languages':
        for r in range(t.rowCount()):
            name_item = t.item(r, 0)
            if name_item is not None and name_item.text() == tm_name:
                langs_val = t.item(r, 1).text() if t.item(r, 1) else None
                langs_ok = langs_val == 'en → ru'
                break
        break
check("B2 в списке TM «Languages» = en → ru", langs_ok, langs_val)

# B3: смена настроек на German → French → диалог с de → fr.
win.source_language = 'German'
win.target_language = 'French'
win.save_language_settings('German', 'French')
dlg, fields = open_create_tm_dialog()
check("B3 настройки de → fr: диалог TM открывается с de/fr",
      dlg is not None and len(fields) == 4
      and fields[2].text() == 'de' and fields[3].text() == 'fr',
      {'src': fields[2].text() if dlg else None,
       'tgt': fields[3].text() if dlg else None})

# B4: неизвестное значение — поле пустое, без падений.
win.source_language = 'Klingon'
win.target_language = 'Russian'
dlg, fields = open_create_tm_dialog()
check("B4 неизвестное значение → Source пуст, Target = ru, без падений",
      dlg is not None and len(fields) == 4
      and fields[2].text() == '' and fields[3].text() == 'ru',
      {'src': fields[2].text() if dlg else None,
       'tgt': fields[3].text() if dlg else None})

# B5: пустые настройки — поля пустые, без падений.
win.source_language = ''
win.target_language = ''
dlg, fields = open_create_tm_dialog()
check("B5 пустые настройки → поля пустые, без падений",
      dlg is not None and len(fields) == 4
      and fields[2].text() == '' and fields[3].text() == '',
      {'src': fields[2].text() if dlg else None,
       'tgt': fields[3].text() if dlg else None})

# Возврат настроек en → ru для термбазы.
win.source_language = 'English'
win.target_language = 'Russian'
win.save_language_settings('English', 'Russian')

# B6: термбаза — реальная кнопка «+ Create New», пара en → ru.
dlg, fields = open_create_tb_dialog()
check("B6 «+ Create New» (термбаза) открывает диалог с en/ru",
      dlg is not None and len(fields) == 3
      and fields[1].text() == 'en' and fields[2].text() == 'ru',
      {'fields': len(fields) if dlg else 'no dialog',
       'src': fields[1].text() if dlg and len(fields) >= 2 else None,
       'tgt': fields[2].text() if dlg and len(fields) >= 3 else None})

# B6: реальное создание термбазы → метаданные en/ru.
# ВАЖНО: _show_create_termbase_dialog НЕ проверяет exec() — создание
# выполняет кнопка «Create» ВНУТРИ диалога (create_termbase-замыкание),
# поэтому после захвата диалога жмём его настоящую кнопку.
tb_name = "tm6 suite TB created"
EXEC_MODE['accept'] = True
EXEC_MODE['values'] = [tb_name]
CAPTURED.clear()
btn = find_button("+ Create New")
btn.click()
pump(app, 30)
EXEC_MODE['accept'] = False
EXEC_MODE['values'] = []
tb_dlg = CAPTURED[0] if CAPTURED else None
tb_created = False
if tb_dlg is not None:
    tb_create_btn = None
    for b in tb_dlg.findChildren(QPushButton):
        if b.text() == 'Create':
            tb_create_btn = b
            break
    if tb_create_btn is not None:
        tb_create_btn.click()
        pump(app, 30)
        tb_created = True
check("B6 настоящая кнопка «Create» в диалоге термбазы нажата",
      tb_created, 'no Create button' if tb_dlg is None else '')
row = win.db_manager.cursor.execute(
    "SELECT source_lang, target_lang FROM termbases WHERE name=?",
    (tb_name,)).fetchone()
check("B6 созданная термбаза имеет метаданные en → ru",
      row is not None and tuple(row) == ('en', 'ru'),
      tuple(row) if row else 'missing')

# B7: путь «Import TMX» не тронут (AST) — и диалог создания TM из TMX
# не ссылается на новый хелпер.
import ast as _ast  # noqa: E402
src = open(os.path.join(REPO, 'Supervertaler.py'), encoding='utf-8').read()
tree = _ast.parse(src)
fn_bodies = {}
for node in _ast.walk(tree):
    if isinstance(node, _ast.FunctionDef) and node.name in (
            '_import_tmx_as_tm', '_preselect_tmx_pair',
            '_show_create_tm_dialog', '_show_create_termbase_dialog',
            '_global_default_lang_codes'):
        fn_bodies[node.name] = _ast.dump(node)
check("B7 «Import TMX» (_import_tmx_as_tm) не использует хелпер глобальной "
      "пары", '_global_default_lang_codes'
      not in fn_bodies.get('_import_tmx_as_tm', ''), '')
check("B7 _preselect_tmx_pair (пара из тегов TMX) существует",
      '_preselect_tmx_pair' in fn_bodies, '')
check("B7 оба диалога создания используют хелпер (TM и термбаза)",
      '_global_default_lang_codes' in fn_bodies.get('_show_create_tm_dialog', '')
      and '_global_default_lang_codes' in fn_bodies.get(
          '_show_create_termbase_dialog', ''), '')

FACTS['question_calls'] = QUESTION_CALLS
(OUT / 'tm6-evidence' / 'tm6_suite_result.json').write_text(
    json.dumps({'passed': PASSED, 'failed': FAILED, 'failures': FAILNAMES,
                'facts': FACTS}, ensure_ascii=False, indent=1),
    encoding='utf-8')

print(f"\n=== tm6_tests: PASS {PASSED}, FAIL {FAILED} ===", flush=True)
if FAILNAMES:
    print("FAILED:", "; ".join(FAILNAMES), flush=True)
app.processEvents()
# os._exit вместо sys.exit: Qt-teardown может сегфолтить после вердикта
os._exit(1 if FAILED else 0)
