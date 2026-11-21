# -*- coding: utf-8 -*-
r"""
BATCH TM6 recon «до» — Часть Б (языковая пара по умолчанию): воспроизведение
симптома «диалоги «Create New TM» и «Create New Termbase» открываются с
ПУСТЫМИ полями Source/Target, не зависящими от глобальных настроек».

Путь: настройки ui.language_settings = English → Russian проставлены ДО
запуска; реальное окно; реальные кнопки:
  R-B1  «+ Create New TM» (вкладка 💾 TMs → подвкладка 📋 TM List) —
        поля Source/Target Language ПУСТЫЕ (симптом);
  R-B2  «+ Create New» (вкладка 🏷️ Termbases) — поля ПУСТЫЕ (симптом);
  R-B3  предусловие: win.source_language / win.target_language реально
        равны English / Russian (настройки прочитаны).

Запуск (из репозитория E:\Dev\SupervertalerPortable), offscreen:
  TM6_STAGE_DIR=<stage> E:\Dev\python-embed\python.exe -u ^
    docs/refactoring/audits/tm6_recon_lang_before.py > <stage>\out\recon_b.log 2>&1

Код выхода: 0 = симптом воспроизведён, 1 = НЕ воспроизведён.
"""

import json
import os
import pathlib
import sys

STAGE = pathlib.Path(os.environ.get(
    "TM6_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\batch-tm6\run-001"))
ISO = STAGE / "recon-b-profile"
OUT = STAGE / "out"
OUT.mkdir(parents=True, exist_ok=True)

import shutil
if ISO.exists():
    shutil.rmtree(ISO)
os.makedirs(OUT / "recon-b-evidence", exist_ok=True)

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
for d in ('Desktop', 'Documents', 'Downloads', 'tmp'):
    (ISO / d).mkdir(parents=True, exist_ok=True)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

import faulthandler
faulthandler.dump_traceback_later(180, repeat=True, file=sys.stderr)

# Предусловие: глобальная пара English → Russian уже сохранена в
# settings.json до запуска (как если бы пользователь настроил её в Settings).
# SUPERVERTALER_DATA_ROOT резолвит данные в <env>/Supervertaler (portable_paths) —
# настройки приложения живут в ISO/Supervertaler/workbench/settings/.
settings_dir = ISO / 'Supervertaler' / 'workbench' / 'settings'
settings_dir.mkdir(parents=True, exist_ok=True)
(settings_dir / 'settings.json').write_text(json.dumps({
    'ui': {'language_settings': {'source_language': 'English',
                                 'target_language': 'Russian'}}
}, ensure_ascii=False, indent=1), encoding='utf-8')

PASSED = 0
FAILED = 0
FACTS = {}


def check(name, cond, detail=None):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', name, flush=True)
    else:
        FAILED += 1
        print('FAIL', name, '->', repr(detail), flush=True)


from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox,
                             QLineEdit, QPushButton)  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)

# Рекон: диалог только ЗАХВАТЫВАЕТСЯ и закрывается (Rejected) — ничего
# не создаётся.
CAPTURED = []


def _capture_exec(dialog_self, *a, **k):
    CAPTURED.append(dialog_self)
    return QDialog.DialogCode.Rejected


QDialog.exec = _capture_exec

import Supervertaler as SV  # noqa: E402

print('[tm6-recon-b] building window (1-2 min)...', flush=True)
win = SV.SupervertalerQt()
for _ in range(60):
    app.processEvents()
print('[tm6-recon-b] window built', flush=True)


def find_button(text):
    for btn in win.findChildren(QPushButton):
        if btn.text() == text:
            return btn
    return None


def line_edits(dlg):
    return dlg.findChildren(QLineEdit)


def open_create_tm_dialog():
    CAPTURED.clear()
    btn = find_button("+ Create New TM")
    check("R-B1 предусловие: кнопка «+ Create New TM» найдена",
          btn is not None, 'btn is None' if btn is None else '')
    if btn is None:
        return None
    btn.click()
    for _ in range(30):
        app.processEvents()
    return CAPTURED[0] if CAPTURED else None


def open_create_termbase_dialog():
    CAPTURED.clear()
    btn = find_button("+ Create New")
    check("R-B2 предусловие: кнопка «+ Create New» найдена",
          btn is not None, 'btn is None' if btn is None else '')
    if btn is None:
        return None
    btn.click()
    for _ in range(30):
        app.processEvents()
    return CAPTURED[0] if CAPTURED else None


# R-B3: настройки реально загружены окном.
check("R-B3 настройки загружены: English → Russian",
      getattr(win, 'source_language', '') == 'English'
      and getattr(win, 'target_language', '') == 'Russian',
      {'src': getattr(win, 'source_language', None),
       'tgt': getattr(win, 'target_language', None)})

# R-B1: диалог создания TM — поля Source/Target ПУСТЫЕ (симптом).
dlg = open_create_tm_dialog()
check("R-B1 «+ Create New TM» открывает диалог", dlg is not None)
if dlg is not None:
    fields = line_edits(dlg)
    check("R-B1 в диалоге 4 QLineEdit (name, tm_id, src, tgt)",
          len(fields) == 4, f'found={len(fields)}')
    if len(fields) >= 4:
        src, tgt = fields[2].text(), fields[3].text()
        FACTS['create_tm'] = {'src': src, 'tgt': tgt}
        check("R-B1 Source/Target ПУСТЫЕ, хотя настройки en → ru (симптом)",
              src == '' and tgt == '', {'src': src, 'tgt': tgt})

# R-B2: диалог создания термбазы — поля Source/Target ПУСТЫЕ (симптом).
dlg = open_create_termbase_dialog()
check("R-B2 «+ Create New» открывает диалог термбазы", dlg is not None)
if dlg is not None:
    fields = line_edits(dlg)
    check("R-B2 в диалоге 3 QLineEdit (name, src, tgt)",
          len(fields) == 3, f'found={len(fields)}')
    if len(fields) >= 3:
        src, tgt = fields[1].text(), fields[2].text()
        FACTS['create_termbase'] = {'src': src, 'tgt': tgt}
        check("R-B2 Source/Target ПУСТЫЕ, хотя настройки en → ru (симптом)",
              src == '' and tgt == '', {'src': src, 'tgt': tgt})

(OUT / 'recon-b-evidence' / 'tm6_recon_lang_before.json').write_text(
    json.dumps({'passed': PASSED, 'failed': FAILED, 'facts': FACTS},
               ensure_ascii=False, indent=1), encoding='utf-8')
print(f"\n=== tm6_recon_lang_before: PASS {PASSED}, FAIL {FAILED} ===",
      flush=True)
# os._exit вместо sys.exit: Qt-teardown может сегфолтить после вердикта
os._exit(0 if FAILED == 0 else 1)
