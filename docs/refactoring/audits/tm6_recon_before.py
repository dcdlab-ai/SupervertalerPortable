# -*- coding: utf-8 -*-
r"""
BATCH TM6 recon «до» — Часть А (Browse All): воспроизведение симптома
«часть текста в ячейке выделить нельзя».

После TM3.1 ячейки только для чтения (NoEditTriggers + флаги без
ItemIsEditable): двойной клик / F2 ничего не открывают, фрагмент внутри
ячейки выделить нельзя, Ctrl+C копирует ячейку целиком (единственный путь).
Recon ДО правки должен это зафиксировать:

  R1  двойной клик по ячейке Source — редактора НЕТ (нет QPlainTextEdit
      в дереве таблицы);
  R2  F2 по таблице — редактора НЕТ;
  R3  Ctrl+C на ячейке — в буфере ВЕСЬ текст ячейки (симптом «фрагмент
      не выделить»);
  R4  (после двойного клика) перетаскивание мыши по ячейке не создаёт
      никакого выделения текста (selectionModel остаётся строчным).

Запуск (из репозитория E:\Dev\SupervertalerPortable), платформа
«windows» с реальными шрифтами, диалог за пределами экрана:
  TM6_STAGE_DIR=<stage> E:\Dev\python-embed\python.exe -u ^
    docs/refactoring/audits/tm6_recon_before.py > <stage>\out\recon_a.log 2>&1

Код выхода: 0 = симптом воспроизведён (все проверки «до» совпали),
1 = симптом НЕ воспроизведён.
"""

import os
import sys

STAGE_ROOT = os.path.dirname(os.path.abspath(__file__))
STAGE = os.environ.get(
    "TM6_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\batch-tm6\run-001")
PROFILE = os.path.join(STAGE, "recon-a-profile")
EVIDENCE_DIR = os.path.join(STAGE, "out", "recon-a-evidence")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

# Одноразовый изолированный профиль.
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
# Платформа с реальными шрифтами (как tm31): диалог за пределами экрана.
os.environ.pop("QT_QPA_PLATFORM", None)

import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPlainTextEdit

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


def count_cell_editors(table):
    return len(table.viewport().findChildren(QPlainTextEdit))


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    os.makedirs(EVIDENCE_DIR, exist_ok=True)

    db_path = os.path.join(PROFILE, "recon_a.db")
    db = DatabaseManager(db_path=db_path, log_callback=lambda m: None)
    db.connect()
    db.cursor.execute(
        "INSERT INTO translation_memories (name, tm_id, source_lang, target_lang) "
        "VALUES ('TM6 recon TM', 'tma', 'en', 'nl')")
    db.connection.commit()
    db.add_translation_unit(source=long_text(6), target=long_text(6),
                            source_lang="en", target_lang="nl", tm_id="tma")
    db.add_translation_unit(source="short pair", target="короткая пара",
                            source_lang="en", target_lang="nl", tm_id="tma")

    dlg = TMManagerDialog(None, db, log_callback=lambda m: None)
    table = dlg.browser_table
    dlg.resize(1200, 700)
    dlg.move(-3000, -3000)
    dlg.show()
    QTest.qWait(200)
    pump(app, 10)
    QTest.qWait(300)  # дебаунс высот

    src_item = table.item(0, 1)
    cell_text = src_item.text()
    full_len = len(cell_text)

    # R1: двойной клик по ячейке Source — редактора НЕТ.
    rect = table.visualItemRect(src_item)
    QTest.mouseDClick(table.viewport(), Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier, rect.center())
    pump(app, 10)
    editors = count_cell_editors(table)
    check("R1 двойной клик НЕ открывает редактор (симптом)",
          editors == 0, f"editors={editors}")

    # R2: F2 по таблице — редактора НЕТ.
    table.setCurrentCell(0, 1)
    pump(app)
    QTest.keyClick(table, Qt.Key.Key_F2)
    pump(app, 10)
    editors = count_cell_editors(table)
    check("R2 F2 НЕ открывает редактор (симптом)",
          editors == 0, f"editors={editors}")

    # R3: Ctrl+C на ячейке — буфер получает ВЕСЬ текст ячейки.
    QApplication.clipboard().clear()
    pump(app)
    QTest.keyClick(table, Qt.Key.Key_C,
                   Qt.KeyboardModifier.ControlModifier)
    pump(app)
    clip = QApplication.clipboard().text()
    check("R3 Ctrl+C копирует ячейку ЦЕЛИКОМ (фрагмент не выделить — симптом)",
          clip == cell_text and len(clip) == full_len,
          f"clip_len={len(clip)} cell_len={full_len}")

    # R4: перетаскивание мыши по ячейке не создаёт выделения текста —
    # редактора нет, буфер не меняется: фрагмент выделить нечем (симптом).
    table.clearSelection()
    table.setCurrentCell(-1, -1)
    QApplication.clipboard().clear()
    pump(app)
    start = rect.center() - QPoint(30, 0)
    QTest.mousePress(table.viewport(), Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(table.viewport(), rect.center())
    QTest.mouseRelease(table.viewport(), Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier, rect.center())
    pump(app, 10)
    check("R4 drag по ячейке не даёт выделения текста (редактора нет, "
          "буфер пуст)", count_cell_editors(table) == 0
          and QApplication.clipboard().text() == "",
          f"editors={count_cell_editors(table)} "
          f"clip={QApplication.clipboard().text()[:40]!r}")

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
