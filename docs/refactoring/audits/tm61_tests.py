# -*- coding: utf-8 -*-
r"""
BATCH TM6.1 suite — гейт «после»: курсор read-only редактора Browse All по
месту клика + мигание + подсветка найденного внутри редактора.

Секции:
  S1 курсор по месту клика (задача 1.1): двойной клик в начало/середину/
     конец/на вторую строку переноса — позиция совпадает с эталоном
     cursorForPosition ±1; F2 — курсор в начале (прежнее поведение);
     выделение от места клика работает.
  S2 мигающий курсор (задача 1.2): cursorWidth=0 (нативный статичный
     карет спрятан — recon), штрих рисуется/не рисуется по состоянию
     (пиксели), мигает за полупериод cursorFlashTime (пиксели двух
     моментов), таймер на системном интервале.
  S3 подсветка найденного внутри редактора (задача 1.3): жёлтые пиксели
     в редакторе при совпадениях; 0 пикселей для несовпадающего текста;
     Whole words и «Search in» учитываются (та же функция делегата —
     замер counts); выделение пользователя видно поверх подсветки.
  S4 контраст (задача 1.3, обе темы): текст #1A1A1A на #FFD54F >= 4.5:1
     по пикселям; выделение читаемо.
  S5 регресс TM6: Delete/Backspace в редакторе не удаляют и не открывают
     окно (при активной подсветке), Esc закрывает, потеря фокуса
     закрывает, Refresh/Filter/Clear/«TM:»/сортировка закрывают (1.4),
     setModelData ничего не пишет, подсветка ячейки не изменена (1.5),
     одиночный клик + Ctrl+C = вся ячейка.

Запуск (из репозитория E:\Dev\SupervertalerPortable), платформа
«windows» с реальными шрифтами, диалог за пределами экрана:
  TM61_STAGE_DIR=<stage> E:\Dev\python-embed\python.exe -u ^
    docs/refactoring/audits/tm61_tests.py > <stage>\out\tests.log 2>&1

Код выхода: 0 = все PASS, 1 = есть FAIL.
"""

import os
import sys

STAGE_ROOT = os.path.dirname(os.path.abspath(__file__))
STAGE = os.environ.get(
    "TM61_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\batch-tm61\run-001")
PROFILE = os.path.join(STAGE, "tm61-suite-profile")
EVIDENCE_DIR = os.path.join(STAGE, "out", "tm61-evidence")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

import shutil
if os.path.isdir(PROFILE):
    shutil.rmtree(PROFILE)
os.makedirs(PROFILE, exist_ok=True)
os.makedirs(os.path.join(PROFILE, "home"), exist_ok=True)
os.makedirs(os.path.join(PROFILE, "temp"), exist_ok=True)
os.makedirs(os.path.join(PROFILE, "workbench", "settings"), exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = PROFILE
_home = os.path.join(PROFILE, "home")
os.environ["USERPROFILE"] = _home
os.environ["HOME"] = _home
os.environ["APPDATA"] = _home
os.environ["LOCALAPPDATA"] = _home
os.environ["TEMP"] = os.path.join(PROFILE, "temp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ.pop("QT_QPA_PLATFORM", None)

import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from pathlib import Path

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QImage, QTextCursor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QMessageBox, QPlainTextEdit)

from modules.database_manager import DatabaseManager
from modules.tm_manager_qt import TMManagerDialog, _BrowserCellDelegate
from modules.theme_manager import ThemeManager

RESULTS = {"passed": 0, "failed": 0, "failures": []}


def check(name, ok, detail=""):
    if ok:
        RESULTS["passed"] += 1
        print(f"[PASS] {name}" + (f" | {detail}" if detail else ""))
    else:
        RESULTS["failed"] += 1
        RESULTS["failures"].append(name)
        print(f"[FAIL] {name}" + (f" | {detail}" if detail else ""))


def long_text(lines, chars_per_line=110):
    words = ["translation", "infantry", "division", "orders", "move"]
    unit, n = [], 0
    while n < chars_per_line:
        w = words[len(unit) % len(words)]
        unit.append(w)
        n += len(w) + 1
    return (" ".join(unit) + " ") * lines


def pump(app, times=5):
    for _ in range(times):
        app.processEvents()


def real_dclick(table, pos):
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


def visible_editors(table):
    return [e for e in table.viewport().findChildren(QPlainTextEdit)
            if e.isVisible()]


def open_editor(table, cell_item):
    rect = table.visualItemRect(cell_item)
    real_dclick(table, rect.center())
    pump(app, 10)
    eds = visible_editors(table)
    return eds[0] if eds else None


def close_editor(ed):
    if ed is not None:
        QTest.keyClick(ed, Qt.Key.Key_Escape)
        pump(app, 10)


def count_color(img, color, tol=25):
    t = QColor(color)
    n = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - t.red()) <= tol
                    and abs(c.green() - t.green()) <= tol
                    and abs(c.blue() - t.blue()) <= tol):
                n += 1
    return n


def img_diff(a, b):
    if a.size() != b.size():
        return -1
    n = 0
    for y in range(a.height()):
        for x in range(a.width()):
            if a.pixelColor(x, y) != b.pixelColor(x, y):
                n += 1
    return n


def grab_widget(widget):
    return widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


def wcag_lum(color):
    def _chan(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return (0.2126 * _chan(color.red())
            + 0.7152 * _chan(color.green())
            + 0.0722 * _chan(color.blue()))


def wcag_contrast(c1, c2):
    l1, l2 = sorted((wcag_lum(c1), wcag_lum(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


DB_SEQ = [0]


def make_db():
    DB_SEQ[0] += 1
    db_path = os.path.join(PROFILE, f"tm61_suite_s{DB_SEQ[0]}.db")
    for suffix in ("", "-wal", "-shm"):
        p = db_path + suffix
        if os.path.exists(p):
            os.remove(p)
    db = DatabaseManager(db_path=db_path, log_callback=lambda m: None)
    db.connect()
    db.cursor.execute(
        "INSERT INTO translation_memories (name, tm_id, source_lang, target_lang) "
        "VALUES ('TM6.1 suite TM', 'tma', 'en', 'ru')")
    db.connection.commit()
    return db


def add(db, source, target, tm_id="tma"):
    db.add_translation_unit(source=source, target=target,
                            source_lang="en", target_lang="ru", tm_id=tm_id)


def show_dialog_offscreen(dlg, size=(1200, 700)):
    dlg.resize(*size)
    dlg.move(-3000, -3000)
    dlg.show()
    QTest.qWait(200)
    pump(app, 10)
    QTest.qWait(300)


app = QApplication.instance() or QApplication(sys.argv)
QUESTION_CALLS = []


def _question_stub(*a, **k):
    title = k.get('title') or (a[1] if len(a) >= 2 else '')
    text = k.get('text') or (a[2] if len(a) >= 3 else '')
    QUESTION_CALLS.append({'title': str(title), 'text': str(text)})
    return QMessageBox.StandardButton.No


QMessageBox.question = staticmethod(_question_stub)
QMessageBox.information = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

theme = ThemeManager(user_data_path=Path(PROFILE))
theme.apply_theme(app)
pump(app, 10)

FLASH = app.cursorFlashTime()
print(f"[tm61] cursorFlashTime={FLASH} ms")


# ---------------------------------------------------------------------------
# S1: курсор по месту клика (задача 1.1)
# ---------------------------------------------------------------------------

def s1_cursor_at_click():
    print("--- S1 курсор по месту клика ---")
    db = make_db()
    text = long_text(6)
    add(db, text, "перевод длинного блока")
    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    show_dialog_offscreen(dlg)

    item = table.item(0, 1)
    rect = table.visualItemRect(item)

    def open_at(viewport_pos):
        real_dclick(table, viewport_pos)
        pump(app, 10)
        eds = visible_editors(table)
        return eds[0] if eds else None

    # Середина текста.
    mid = rect.center()
    ed = open_at(mid)
    check("S1 редактор открылся двойным кликом", ed is not None)
    if ed is None:
        dlg.hide()
        return
    local = mid - rect.topLeft()
    expected = ed.cursorForPosition(local).position()
    pos = ed.textCursor().position()
    check("S1 середина: позиция == cursorForPosition ±1",
          abs(pos - expected) <= 1 and 0 < pos < len(text),
          f"pos={pos} expected={expected} len={len(text)}")

    # Середина второй строки переноса: клик в правую часть ячейки на
    # середине высоты (перенос — высота строки ~17px, две-три строки).
    second_line_pos = QPoint(rect.left() + int(rect.width() * 0.7),
                             rect.top() + max(20, rect.height() // 4))
    ed2 = open_at(second_line_pos)
    if ed2 is not None:
        local2 = second_line_pos - rect.topLeft()
        exp2 = ed2.cursorForPosition(local2).position()
        pos2 = ed2.textCursor().position()
        check("S1 вторая строка переноса: позиция == эталон ±1",
              abs(pos2 - exp2) <= 1 and pos2 != pos,
              f"pos={pos2} expected={exp2} (первая={pos})")
    else:
        check("S1 вторая строка переноса: позиция == эталон ±1", False,
              "no editor")
    close_editor(ed2)

    # Близко к началу.
    near_start = QPoint(rect.left() + 20, rect.top() + 8)
    ed3 = open_at(near_start)
    if ed3 is not None:
        local3 = near_start - rect.topLeft()
        exp3 = ed3.cursorForPosition(local3).position()
        pos3 = ed3.textCursor().position()
        check("S1 начало: позиция ≈ 0..5",
              pos3 <= 5 and abs(pos3 - exp3) <= 1, f"pos={pos3} exp={exp3}")
    else:
        check("S1 начало: позиция ≈ 0..5", False, "no editor")
    close_editor(ed3)

    # Близко к концу текста (нижний правый угол ячейки).
    near_end = QPoint(rect.right() - 12, rect.bottom() - 6)
    ed4 = open_at(near_end)
    if ed4 is not None:
        local4 = near_end - rect.topLeft()
        exp4 = ed4.cursorForPosition(local4).position()
        pos4 = ed4.textCursor().position()
        check("S1 конец: позиция близка к len(text)",
              abs(pos4 - exp4) <= 1 and pos4 >= len(text) - 12,
              f"pos={pos4} exp={exp4} len={len(text)}")
    else:
        check("S1 конец: позиция близка к len(text)", False, "no editor")
    close_editor(ed4)

    # F2: курсор в начале (прежнее поведение).
    real_click(table, rect.center())
    pump(app)
    QTest.keyClick(table, Qt.Key.Key_F2)
    pump(app, 10)
    eds = visible_editors(table)
    ed5 = eds[0] if eds else None
    check("S1 F2 открывает редактор с курсором в начале",
          ed5 is not None and ed5.textCursor().position() == 0,
          f"pos={ed5.textCursor().position() if ed5 else 'no editor'}")
    if ed5 is not None:
        # Выделение ОТ места курсора по-прежнему работает (задача 1.1).
        for _ in range(7):
            QTest.keyClick(ed5, Qt.Key.Key_Right,
                           Qt.KeyboardModifier.ShiftModifier)
        pump(app)
        frag = ed5.textCursor().selectedText()
        QApplication.clipboard().clear()
        QTest.keyClick(ed5, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        pump(app)
        check("S1 выделение с позиции курсора + Ctrl+C = фрагмент",
              len(frag) == 7 and QApplication.clipboard().text() == frag,
              f"frag={frag!r}")
        close_editor(ed5)

    dlg.hide()
    try:
        db.connection.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# S2: мигающий курсор (задача 1.2)
# ---------------------------------------------------------------------------

def s2_blinking_caret():
    print("--- S2 мигающий курсор ---")
    db = make_db()
    add(db, long_text(3), "перевод")
    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    show_dialog_offscreen(dlg)

    item = table.item(0, 1)
    ed = open_editor(table, item)
    check("S2 редактор открыт", ed is not None)
    if ed is None:
        dlg.hide()
        return
    check("S2 редактор в фокусе", ed.hasFocus())
    check("S2 нативный карет спрятан (cursorWidth=0)",
          ed.cursorWidth() == 0, f"width={ed.cursorWidth()}")
    check("S2 таймер на системном полупериоде",
          ed._caret_timer.isActive()
          and ed._caret_timer.interval() == max(60, FLASH // 2),
          f"interval={ed._caret_timer.interval()} flash={FLASH}")

    r = ed.cursorRect()
    # Принудительные состояния (детерминированный пиксельный тест).
    ed._caret_timer.stop()
    ed._caret_on = False
    ed.viewport().update()
    pump(app, 5)
    img_off = grab_widget(ed)
    ed._caret_on = True
    ed.viewport().update()
    pump(app, 5)
    img_on = grab_widget(ed)
    diff = img_diff(img_off, img_on)
    check("S2 штрих появляется/исчезает по состоянию (пиксели)",
          diff >= 8, f"diff={diff}")
    col_check = "S2 колонка курсора: on — штрих на всю высоту"
    # Позиция штриха ищется по факту (координата r снимается до
    # пересчёта layout и может уехать на 1 px).
    diff_xs = [x for x in range(img_off.width())
               if any(img_off.pixelColor(x, y) != img_on.pixelColor(x, y)
                      for y in range(img_off.height()))]
    on_dark = 0
    for x in diff_xs:
        on_dark += sum(1 for y in range(img_on.height())
                       if img_on.pixelColor(x, y).lightness() < 120)
    check(col_check, 0 < len(diff_xs) <= 3 and on_dark >= 12,
          f"bar_cols={diff_xs} on_dark={on_dark} diff={diff}")

    # Мигание с системным интервалом: два момента, полупериод между ними.
    ed._caret_timer.start()
    QTest.qWait(80)
    img_a = grab_widget(ed)
    QTest.qWait(max(120, FLASH // 2))
    pump(app)
    img_b = grab_widget(ed)
    d2 = img_diff(img_a, img_b)
    check("S2 пиксели меняются за полупериод (мигает)", d2 >= 8, f"diff={d2}")

    # Мигание не двигает курсор и не ломает выделение.
    pos = ed.textCursor().position()
    QTest.qWait(max(120, FLASH))
    check("S2 мигание не двигает курсор",
          ed.textCursor().position() == pos, f"pos={pos}")

    close_editor(ed)
    dlg.hide()
    try:
        db.connection.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# S3: подсветка найденного внутри редактора (задача 1.3)
# ---------------------------------------------------------------------------

def s3_highlight_in_editor():
    print("--- S3 подсветка в редакторе ---")
    db = make_db()
    text = long_text(6)
    add(db, text, "перевод блока перевода")
    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    show_dialog_offscreen(dlg)

    item = table.item(0, 1)
    cell_text = item.text()

    # Совпадения есть.
    dlg.browser_filter.setText("translation")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    ed = open_editor(table, table.item(0, 1))
    check("S3 редактор открыт при активном фильтре", ed is not None)
    if ed is None:
        dlg.hide()
        return
    img = grab_widget(ed)
    n_hl = count_color(img, "#FFD54F", 25)
    check("S3 жёлтые пиксели подсветки ВНУТРИ редактора", n_hl > 0,
          f"px={n_hl}")
    ranges = ed._highlight_source.highlight_ranges(cell_text)
    check("S3 диапазоны из ОБЩЕЙ функции делегата (единственный код)",
          len(ranges) > 0
          and len(ed.extraSelections()) == len(ranges),
          f"ranges={len(ranges)} selections={len(ed.extraSelections())}")

    # Выделение пользователя поверх подсветки (различимо).
    first = ranges[0]
    cur = ed.textCursor()
    cur.setPosition(first[0])
    cur.setPosition(first[1], QTextCursor.MoveMode.KeepAnchor)
    ed.setTextCursor(cur)
    pump(app)
    img = grab_widget(ed)
    sel_color = ed.palette().color(ed.palette().ColorGroup.Active,
                                   ed.palette().ColorRole.Highlight)
    n_sel = count_color(img, sel_color.name(), 25)
    check("S3 выделение пользователя видно поверх подсветки",
          n_sel > 0, f"sel={sel_color.name()} px={n_sel}")
    close_editor(ed)

    # Несовпадающее слово: 0 пикселей.
    dlg.browser_filter.setText("zzzzqqq")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    check("S3 несовпадающий фильтр: строк не показано",
          table.rowCount() == 0, f"rows={table.rowCount()}")
    dlg.browser_clear_btn.click()
    pump(app, 10)

    # Whole words: текст содержит и целое слово «order», и слово «orders»
    # (подстрока). Whole words off — подсвечены оба; on — только целое
    # «order» (строка остаётся в таблице, редактор открывается).
    db.add_translation_unit(source="orders and order here", target="заказы",
                            source_lang="en", target_lang="ru", tm_id="tma")
    dlg.refresh_browser()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    dlg.browser_filter.setText("order")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    ww_row = -1
    for r_i in range(table.rowCount()):
        it = table.item(r_i, 1)
        if it is not None and it.text() == "orders and order here":
            ww_row = r_i
            break
    check("S3 WW-строка найдена в таблице", ww_row >= 0,
          f"row={ww_row} rows={table.rowCount()}")
    if ww_row >= 0:
        ed = open_editor(table, table.item(ww_row, 1))
        if ed is not None:
            img = grab_widget(ed)
            n_sub = count_color(img, "#FFD54F", 25)
            check("S3 подстрока «order» подсвечена в «orders» (WW off)",
                  n_sub > 0, f"px={n_sub}")
            check("S3 WW off: 2 диапазона (orders + order)",
                  len(ed.extraSelections()) == 2,
                  f"sel={len(ed.extraSelections())}")
            close_editor(ed)
            dlg.browser_whole_words.setChecked(True)
            pump(app, 10)
            QTest.qWait(200)
            pump(app, 5)
            # После WW-пересборки в таблице осталась одна строка — ищем
            # её заново по тексту (индексы строк не стабильны).
            ww_row2 = -1
            for r_i in range(table.rowCount()):
                it = table.item(r_i, 1)
                if it is not None and it.text() == "orders and order here":
                    ww_row2 = r_i
                    break
            ed = (open_editor(table, table.item(ww_row2, 1))
                  if ww_row2 >= 0 else None)
            if ed is not None:
                img = grab_widget(ed)
                check("S3 WW on: только целое «order» (1 диапазон)",
                      len(ed.extraSelections()) == 1,
                      f"sel={len(ed.extraSelections())}")
                close_editor(ed)
            else:
                check("S3 WW on: только целое «order» (1 диапазон)", False,
                      "no editor")
            dlg.browser_whole_words.setChecked(False)
            pump(app, 5)
        else:
            check("S3 подстрока «order» подсвечена в «orders» (WW off)",
                  False, "no editor")
    dlg.browser_clear_btn.click()
    pump(app, 10)

    # Search in: Source only — редактор Target без подсветки.
    dlg.browser_filter.setText("translation")
    dlg.browser_search_in.setCurrentIndex(1)  # Source only
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    # Source-редактор: подсветка есть.
    ed = open_editor(table, table.item(0, 1))
    if ed is not None:
        img = grab_widget(ed)
        check("S3 Search in=Source: в Source-редакторе подсветка есть",
              count_color(img, "#FFD54F", 25) > 0)
        close_editor(ed)
    # Target-редактор: подсветки нет.
    ed = open_editor(table, table.item(0, 2))
    if ed is not None:
        img = grab_widget(ed)
        check("S3 Search in=Source: в Target-редакторе подсветки нет",
              count_color(img, "#FFD54F", 25) == 0)
        close_editor(ed)
    dlg.browser_search_in.setCurrentIndex(0)
    dlg.browser_clear_btn.click()
    pump(app, 10)

    dlg.hide()
    try:
        db.connection.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# S4: контраст (задача 1.3), светлой и тёмной темы
# ---------------------------------------------------------------------------

def s4_contrast(tag):
    print(f"--- S4 контраст ({tag}) ---")
    db = make_db()
    add(db, long_text(4), "перевод")
    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    show_dialog_offscreen(dlg)

    dlg.browser_filter.setText("translation")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    ed = open_editor(table, table.item(0, 1))
    check(f"S4[{tag}] редактор открыт с подсветкой", ed is not None)
    if ed is None:
        dlg.hide()
        return
    img = grab_widget(ed)
    # Подсветка: фон #FFD54F, текст — тёмные глифы в жёлтых диапазонах.
    # Меряем инк внутри bbox жёлтых пикселей.
    ys, xs = [], []
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - 255) <= 25 and abs(c.green() - 213) <= 25
                    and abs(c.blue() - 79) <= 25):
                ys.append(y)
                xs.append(x)
    check(f"S4[{tag}] жёлтая зона присутствует", len(ys) > 20,
          f"px={len(ys)}")
    if ys:
        y0, y1 = min(ys), max(ys)
        x0, x1 = min(xs), max(xs)
        dists = {}
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                c = img.pixelColor(x, y)
                d = (abs(c.red() - 255) + abs(c.green() - 213)
                     + abs(c.blue() - 79))
                if d > 70:
                    dists.setdefault(d, []).append(c)
        if dists:
            core = dists[max(dists)]
            ink = QColor(sum(c.red() for c in core) // len(core),
                         sum(c.green() for c in core) // len(core),
                         sum(c.blue() for c in core) // len(core))
            c_hl = wcag_contrast(ink, QColor("#FFD54F"))
        else:
            ink, c_hl = None, 0
        check(f"S4[{tag}] текст на подсветке >= 4.5:1 "
              f"(ink={ink.name() if ink else '?'}, c={c_hl:.2f})",
              c_hl >= 4.5, f"{c_hl:.2f}")

    # Обычный текст редактора (вне жёлтой зоны) — фон и текст темы.
    bg_counts = {}
    for y in range(img.height()):
        for x in range(img.width()):
            name = img.pixelColor(x, y).name()
            bg_counts[name] = bg_counts.get(name, 0) + 1
    bg = QColor(max(bg_counts, key=bg_counts.get))
    dists2 = {}
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            d = (abs(c.red() - bg.red()) + abs(c.green() - bg.green())
                 + abs(c.blue() - bg.blue()))
            if d > 70:
                dists2.setdefault(d, []).append(c)
    if dists2:
        core = dists2[max(dists2)]
        ink2 = QColor(sum(c.red() for c in core) // len(core),
                      sum(c.green() for c in core) // len(core),
                      sum(c.blue() for c in core) // len(core))
        c_norm = wcag_contrast(ink2, bg)
    else:
        ink2, c_norm = None, 0
    check(f"S4[{tag}] текст на фоне редактора >= 4.5:1 "
          f"(bg={bg.name()}, ink={ink2.name() if ink2 else '?'}, "
          f"c={c_norm:.2f})", c_norm >= 4.5, f"{c_norm:.2f}")
    close_editor(ed)
    dlg.hide()
    try:
        db.connection.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# S5: регресс TM6 (в новом состоянии: фильтр + подсветка в редакторе)
# ---------------------------------------------------------------------------

def s5_regressions():
    print("--- S5 регресс TM6 ---")
    db = make_db()
    text = long_text(4)
    add(db, text, "перевод")
    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    show_dialog_offscreen(dlg)

    log_lines = []
    dlg.log = lambda m: log_lines.append(str(m))

    dlg.browser_filter.setText("translation")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)

    entry_id = table.item(0, 0).data(Qt.ItemDataRole.UserRole)
    ed = open_editor(table, table.item(0, 1))
    check("S5 редактор открыт (фильтр активен)", ed is not None)
    if ed is None:
        dlg.hide()
        return

    # Delete/Backspace в редакторе с активной подсветкой — не удаляют.
    QUESTION_CALLS.clear()
    count_before = 1  # одна запись в этом сценарии
    for key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
        QTest.keyClick(ed, key)
        pump(app, 5)
    pump(app, 10)
    check("S5 Delete/Backspace в редакторе: окно подтверждения НЕ открыто",
          len(QUESTION_CALLS) == 0, str(QUESTION_CALLS)[:100])
    check("S5 записи не удаляются", table.rowCount() == count_before,
          f"rows={table.rowCount()}")

    # setModelData no-op.
    cell_before = table.item(0, 1).text()
    QTest.keyClick(ed, Qt.Key.Key_Escape)
    pump(app, 10)
    check("S5 Esc закрыл редактор", len(visible_editors(table)) == 0)
    check("S5 текст ячейки не изменился",
          table.item(0, 1).text() == cell_before)
    check("S5 лог чист (нет updated/deleted)",
          not any(('updated' in m or 'deleted' in m) for m in log_lines),
          str(log_lines[-3:]))

    # Закрытие при смене фильтра (задача 1.4): Filter с новым текстом.
    ed = open_editor(table, table.item(0, 1))
    check("S5 редактор открыт перед сменой фильтра", ed is not None)
    dlg.browser_filter.setText("infantry")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    check("S5 смена фильтра закрывает редактор (задача 1.4)",
          len(visible_editors(table)) == 0)

    # Clear.
    ed = open_editor(table, table.item(0, 1))
    dlg.browser_clear_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    check("S5 Clear закрывает редактор", len(visible_editors(table)) == 0)

    # Refresh.
    ed = open_editor(table, table.item(0, 1))
    dlg.refresh_browser()
    pump(app, 10)
    check("S5 Refresh закрывает редактор", len(visible_editors(table)) == 0)

    # Смена «TM:».
    ed = open_editor(table, table.item(0, 1))
    if dlg.browser_tm_combo.count() > 1:
        dlg.browser_tm_combo.setCurrentIndex(1)
        pump(app, 10)
        check("S5 смена «TM:» закрывает редактор",
              len(visible_editors(table)) == 0)
        dlg.browser_tm_combo.setCurrentIndex(0)
        pump(app, 10)
    else:
        check("S5 смена «TM:» закрывает редактор", False,
              f"items={dlg.browser_tm_combo.count()}")

    # Сортировка кликом по заголовку.
    ed = open_editor(table, table.item(0, 1))
    header = table.horizontalHeader()
    sec_x = header.sectionViewportPosition(2) + header.sectionSize(2) // 2
    QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier,
                     QPoint(sec_x, header.height() // 2))
    pump(app, 10)
    check("S5 сортировка закрывает редактор",
          len(visible_editors(table)) == 0)

    # Потеря фокуса.
    ed = open_editor(table, table.item(0, 1))
    dlg.setFocus()
    pump(app, 10)
    check("S5 потеря фокуса закрывает редактор",
          len(visible_editors(table)) == 0)

    # Подсветка ячейки не изменена (1.5): пиксели до/после редактора.
    dlg.browser_filter.setText("translation")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    vp_before = grab_widget(table.viewport())
    hl_before = count_color(vp_before, "#FFD54F", 25)
    ed = open_editor(table, table.item(0, 1))
    close_editor(ed)
    vp_after = grab_widget(table.viewport())
    hl_after = count_color(vp_after, "#FFD54F", 25)
    check("S5 подсветка ячейки не изменена редактором (1.5)",
          hl_before > 0 and abs(hl_before - hl_after)
          <= max(6, hl_before // 20),
          {'before': hl_before, 'after': hl_after})

    # Одиночный клик + Ctrl+C = вся ячейка (вне редактора).
    real_click(table, table.visualItemRect(table.item(0, 1)).center())
    pump(app)
    QApplication.clipboard().clear()
    QTest.keyClick(table, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    pump(app)
    check("S5 одиночный клик + Ctrl+C = вся ячейка",
          len(visible_editors(table)) == 0
          and QApplication.clipboard().text()
          == table.item(table.currentRow(), 1).text())

    dlg.hide()
    try:
        db.connection.close()
    except Exception:
        pass


def main():
    os.makedirs(EVIDENCE_DIR, exist_ok=True)

    s1_cursor_at_click()
    s2_blinking_caret()
    s3_highlight_in_editor()
    s4_contrast("light")
    theme.set_theme("Dark")
    theme.apply_theme(app)
    pump(app, 15)
    s4_contrast("dark")
    theme.set_theme("Light")
    theme.apply_theme(app)
    pump(app, 15)
    s5_regressions()

    # Статика: цвета подсветки — единый источник, CSS не изменён.
    check("S6 цвета подсветки — единый источник (#FFD54F/#1A1A1A)",
          _BrowserCellDelegate.HIGHLIGHT_BG == "#FFD54F"
          and _BrowserCellDelegate.HIGHLIGHT_FG == "#1A1A1A"
          and _BrowserCellDelegate.HIGHLIGHT_CSS
          == "background-color: #FFD54F; color: #1A1A1A;",
          _BrowserCellDelegate.HIGHLIGHT_CSS)

    faulthandler.cancel_dump_traceback_later()
    total = RESULTS["passed"] + RESULTS["failed"]
    print(f"\nTOTAL: {total} checks, passed={RESULTS['passed']}, "
          f"failed={RESULTS['failed']}")
    if RESULTS["failures"]:
        print("FAILED:", "; ".join(RESULTS["failures"]))
    # os._exit вместо sys.exit: Qt-teardown может сегфолтить после вердикта
    os._exit(0 if RESULTS["failed"] == 0 else 1)


if __name__ == "__main__":
    main()
