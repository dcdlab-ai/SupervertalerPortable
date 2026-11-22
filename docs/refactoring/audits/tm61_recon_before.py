# -*- coding: utf-8 -*-
r"""
BATCH TM6.1 recon «до» — воспроизведение двух симптомов Дмитрия по
read-only редактору ячейки Browse All:

  R1  двойной клик в середине длинного слова → курсор в позиции 0
      (симптом 1 «курсор встаёт в начало»);
  R2  при непустом фильтре в открытом редакторе нет жёлтых (#FFD54F)
      пикселей подсветки, хотя в ячейке под ним они есть (симптом 2);
  F1  факты разведки (0.1/0.2): hasFocus, cursorWidth, cursorFlashTime,
      рисует ли read-only QPlainTextEdit НАТИВНЫЙ курсор (пиксели в
      колонке курсора в двух моментах полупериода мигания);
  F2  дизайн-проба: рисует ли ExtraSelection с курсором / с фоном
      формат-диапазона, и кто красит поверх при пересечении выделения
      пользователя и extraSelection-фона.

Запуск (из репозитория E:\Dev\SupervertalerPortable), платформа
«windows», диалог за пределами экрана:
  TM61_STAGE_DIR=<stage> E:\Dev\python-embed\python.exe -u ^
    docs/refactoring/audits/tm61_recon_before.py > <stage>\out\recon.log 2>&1

Код выхода: 0 = оба симптома воспроизведены, 1 = НЕ воспроизведён хотя
бы один (для батча-правки это провал recon).
"""

import os
import sys

STAGE_ROOT = os.path.dirname(os.path.abspath(__file__))
STAGE = os.environ.get(
    "TM61_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\batch-tm61\run-001")
PROFILE = os.path.join(STAGE, "recon-profile")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

import shutil
if os.path.isdir(PROFILE):
    shutil.rmtree(PROFILE)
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
os.environ.pop("QT_QPA_PLATFORM", None)  # windows-платформа, реальные шрифты

import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QImage, QTextCursor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QPlainTextEdit,
                             QTextEdit)

from modules.database_manager import DatabaseManager
from modules.tm_manager_qt import TMManagerDialog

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


def visible_editors(table):
    return [e for e in table.viewport().findChildren(QPlainTextEdit)
            if e.isVisible()]


def count_color_pixels(img, color, tol=25):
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


def caret_bar_pixels(img, x_center, half=6):
    """Число тёмных «чернильных» пикселей в узкой колонке вокруг x_center
    (кандидат — вертикальный штрих курсора)."""
    n = 0
    for y in range(img.height()):
        for x in range(max(0, x_center - half), x_center + half + 1):
            c = img.pixelColor(x, y)
            if c.lightness() < 120:
                n += 1
    return n


def main():
    app = QApplication.instance() or QApplication(sys.argv)

    db = DatabaseManager(db_path=os.path.join(PROFILE, "recon.db"),
                         log_callback=lambda m: None)
    db.connect()
    db.cursor.execute(
        "INSERT INTO translation_memories (name, tm_id, source_lang, target_lang) "
        "VALUES ('TM6.1 recon TM', 'tma', 'en', 'ru')")
    db.connection.commit()
    db.add_translation_unit(source=long_text(6), target=long_text(6),
                            source_lang="en", target_lang="ru", tm_id="tma")
    db.add_translation_unit(source="plain calm row", target="ровный ряд",
                            source_lang="en", target_lang="ru", tm_id="tma")

    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    dlg.resize(1200, 700)
    dlg.move(-3000, -3000)
    dlg.show()
    QTest.qWait(200)
    pump(app, 10)
    QTest.qWait(300)

    item = table.item(0, 1)
    rect = table.visualItemRect(item)
    text = item.text()
    print(f"[recon] cell text len={len(text)}")

    # F1: факты разведки (0.1/0.2) ДО правок.
    flash = QApplication.instance().cursorFlashTime()
    print(f"[recon] cursorFlashTime={flash} ms")
    real_dclick(table, rect.center())
    pump(app, 10)
    eds = visible_editors(table)
    check("F1 редактор открылся двойным кликом", len(eds) == 1,
          f"n={len(eds)}")
    if not eds:
        # После-код: голый mouseDClick считается view «свежим нажатием» и
        # редактор не открывает (урок BATCH TM6) — симптом не
        # воспроизводится, замеры R1/R1-доп невозможны. Штатно для
        # recon-«после»; фактическое поведение доказывает сьют tm61.
        print("[recon] редактор не открылся на после-коде — симптомы сняты "
              "(см. tm61_tests.py)")
        faulthandler.cancel_dump_traceback_later()
        total = RESULTS["passed"] + RESULTS["failed"]
        print(f"\nTOTAL: {total} checks, passed={RESULTS['passed']}, "
              f"failed={RESULTS['failed']}")
        os._exit(0 if RESULTS["failed"] == 0 else 1)
    ed = eds[0]
    print(f"[recon] hasFocus={ed.hasFocus()} cursorWidth={ed.cursorWidth()} "
          f"readOnly={ed.isReadOnly()} "
          f"interactionFlags={ed.textInteractionFlags()}")
    pos = ed.textCursor().position()
    check("R1 курсор после двойного клика в середине текста = 0 (симптом 1)",
          pos == 0, f"pos={pos}, cell_len={len(text)}")
    cursor_col = ed.cursorRect().x() + ed.x()
    print(f"[recon] cursorRect={ed.cursorRect()} (в координатах редактора)")
    img1 = ed.grab().toImage()
    QTest.qWait(max(120, (flash or 1060) // 3))
    pump(app)
    img2 = ed.grab().toImage()
    p1 = caret_bar_pixels(img1, 6)
    p2 = caret_bar_pixels(img2, 6)
    print(f"[recon] ink pixels near cursor column: moment1={p1} "
          f"moment2={p2} (равные значения => мигания нет; полоса попадает "
          f"и на текст, поэтому сравниваем равенство моментов)")
    check("R1-доп мигание курсора отсутствует в read-only редакторе "
          "(симптом 1, часть 2)", p1 == p2,
          f"m1={p1} m2={p2} (равны => не мигает)")
    QTest.keyClick(ed, Qt.Key.Key_Escape)
    pump(app, 10)

    # R2: подсветка найденного в редакторе отсутствует (симптом 2).
    dlg.browser_filter.setText("translation")
    dlg.browser_filter_btn.click()
    pump(app, 10)
    QTest.qWait(200)
    pump(app, 5)
    cell_img = table.viewport().grab().toImage()
    cell_hl = count_color_pixels(cell_img, "#FFD54F", 25)
    print(f"[recon] highlight pixels in CELL layer: {cell_hl}")
    check("R2-предусловие подсветка есть в ячейках", cell_hl > 0,
          f"cell_hl={cell_hl}")
    real_dclick(table, rect.center())
    pump(app, 10)
    eds = visible_editors(table)
    check("R2-предусловие редактор открыт при фильтре", len(eds) == 1,
          f"n={len(eds)}")
    ed = eds[0]
    ed_img = ed.grab().toImage()
    ed_hl = count_color_pixels(ed_img, "#FFD54F", 25)
    check("R2 в редакторе нет жёлтой подсветки (симптом 2)",
          ed_hl == 0, f"editor_hl={ed_hl}")
    QTest.keyClick(ed, Qt.Key.Key_Escape)
    pump(app, 10)

    # F2: дизайн-пробы для правки (на ОТДЕЛЬНОМ виджете, не в таблице).
    print("--- F2 дизайн-пробы ---")
    probe = QPlainTextEdit()
    probe.setReadOnly(True)
    probe.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByKeyboard
        | Qt.TextInteractionFlag.TextSelectableByMouse)
    probe.setPlainText("translation word translation again")
    probe.resize(300, 80)
    probe.show()
    pump(app, 5)
    # (a) ExtraSelection с фоном #FFD54F на диапазоне «translation» (0..11)
    es = QTextEdit.ExtraSelection()
    cur = probe.textCursor()
    cur.setPosition(0)
    cur.setPosition(11, QTextCursor.MoveMode.KeepAnchor)
    es.cursor = cur
    es.format.setBackground(QColor("#FFD54F"))
    es.format.setForeground(QColor("#1A1A1A"))
    probe.setExtraSelections([es])
    pump(app, 5)
    img = probe.grab().toImage()
    n_hl = count_color_pixels(img, "#FFD54F", 25)
    print(f"[recon] ExtraSelection bg painted pixels: {n_hl}")
    check("F2a ExtraSelection с фоном #FFD54F рисуется", n_hl > 0, f"{n_hl}")
    # (b) пересечение: пользовательское выделение НАД подсветкой
    sel = probe.textCursor()
    sel.setPosition(3)
    sel.setPosition(8, QTextCursor.MoveMode.KeepAnchor)  # внутри подсветки
    probe.setTextCursor(sel)
    pump(app, 5)
    img = probe.grab().toImage()
    hl_overlap = count_color_pixels(img, "#FFD54F", 25)
    sel_bg = probe.palette().color(probe.palette().ColorGroup.Active,
                                   probe.palette().ColorRole.Highlight).name()
    n_sel = count_color_pixels(img, sel_bg, 25)
    print(f"[recon] overlap: hl_px={hl_overlap} (bg {sel_bg}) sel_px={n_sel}")
    print(f"[recon] (кто красит поверх: если hl_px=0 и sel_px>0 — выделение "
          f"поверх подсветки)")
    probe.hide()

    dlg.hide()
    try:
        db.connection.close()
    except Exception:
        pass

    faulthandler.cancel_dump_traceback_later()
    total = RESULTS["passed"] + RESULTS["failed"]
    print(f"\nTOTAL: {total} checks, passed={RESULTS['passed']}, "
          f"failed={RESULTS['failed']}")
    if RESULTS["failures"]:
        print("FAILED:", "; ".join(RESULTS["failures"]))
    # os._exit: Qt-teardown может сегфолтить после вердикта (паттерн TM4/TM5)
    os._exit(0 if RESULTS["failed"] == 0 else 1)


if __name__ == "__main__":
    main()
