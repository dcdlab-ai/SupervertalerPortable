"""BATCH U2.2 recon (BEFORE) — SuperLookup From/To direction filter.

Reproduces Dmitry's observation on the real UI path:
  * a Cyrillic query with From=English / To=Russian finds nothing in the TMs;
  * a Latin query with From=Russian / To=English finds nothing in the TMs;
  * the same queries DO find results when the direction matches the row.

Seeds two TMs (en->ru and ru->en) and two termbases (en->ru and ru->en) in an
isolated profile, boots the real app, opens the real SuperLookup top tab and
runs the real perform_lookup() worker path.

Run (repo cwd, from the audits dir):
  QT_QPA_PLATFORM=windows python -u u22_recon_superlookup.py
Output: stdout log only (the «до» evidence for the report).
"""
import os
import shutil
import sys
import time

STAGE = os.path.join(
    r"E:\Dev\Work_temp\SupervertalerPortable", "u22", "recon-superlookup-before")
ISO = os.path.join(STAGE, "iso")
REPO = r"E:\Dev\SupervertalerPortable"

if os.path.exists(STAGE):
    shutil.rmtree(STAGE)
for d in (STAGE, ISO, os.path.join(ISO, "home"), os.path.join(ISO, "tmp")):
    os.makedirs(d, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = ISO
os.environ["USERPROFILE"] = os.path.join(ISO, "home")
os.environ["HOME"] = os.environ["USERPROFILE"]
os.environ["APPDATA"] = os.environ["USERPROFILE"]
os.environ["LOCALAPPDATA"] = os.environ["USERPROFILE"]
os.environ["TEMP"] = os.path.join(ISO, "tmp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

sys.path.insert(0, REPO)

import faulthandler
faulthandler.dump_traceback_later(240, repeat=True, file=sys.stderr)

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

# Modal safety: never let a dialog block the offscreen/windowed run.
QDialog.exec = lambda self: QDialog.DialogCode.Rejected
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

import Supervertaler as SV

app = QApplication.instance() or QApplication(sys.argv)
print("[recon] booting app (1-2 min)...", flush=True)
win = SV.SupervertalerQt()
print("[recon] booted", flush=True)
for _ in range(40):
    app.processEvents()

# ── seed TMs ────────────────────────────────────────────────────────────
mgr = win.tm_metadata_mgr
db = win.db_manager
mgr.create_tm(name="EN-RU TM", tm_id="en_ru", source_lang="en",
              target_lang="ru", auto_unique_id=False)
mgr.create_tm(name="RU-EN TM", tm_id="ru_en", source_lang="ru",
              target_lang="en", auto_unique_id=False)
db.add_translation_unit(source="The quick brown fox.", target="Быстрая коричневая лиса.",
                        source_lang="en", target_lang="ru", tm_id="en_ru")
db.add_translation_unit(source="Быстрая коричневая лиса.", target="The quick brown fox.",
                        source_lang="ru", target_lang="en", tm_id="ru_en")

# ── seed termbases ──────────────────────────────────────────────────────
tbm = win.termbase_mgr
tb_enru = tbm.create_termbase("TB EN-RU", source_lang="en", target_lang="ru")
tbm.add_term(tb_enru, "cat", "кошка", source_lang="en", target_lang="ru")
tb_ruen = tbm.create_termbase("TB RU-EN", source_lang="ru", target_lang="en")
tbm.add_term(tb_ruen, "кошка", "cat", source_lang="ru", target_lang="en")

win.source_language = "English"
win.target_language = "Russian"

# ── open the real SuperLookup tab ──────────────────────────────────────
print("[recon] switching to SuperLookup:", win._switch_main_tab("SuperLookup"), flush=True)
deadline = time.time() + 30
tab = None
while time.time() < deadline:
    app.processEvents()
    tab = getattr(win, "_superlookup_top_widget", None)
    if tab is not None and getattr(tab, "_languages_populated", False):
        break
    time.sleep(0.05)
print("[recon] tab built:", tab is not None, flush=True)
if tab is None:
    print("FATAL: no SuperLookup tab", flush=True)
    os._exit(1)

tab.populate_language_dropdowns()
for _ in range(10):
    app.processEvents()


def set_dir(src, tgt):
    for combo, name in ((tab.lang_from_combo, src), (tab.lang_to_combo, tgt)):
        idx = combo.findText(name)
        if idx < 0:
            raise SystemExit(f"language {name!r} not in combo")
        combo.setCurrentIndex(idx)
    for _ in range(5):
        app.processEvents()


def wait_search(timeout=25.0):
    deadline = time.time() + timeout
    time.sleep(0.1)
    while time.time() < deadline:
        app.processEvents()
        if getattr(tab, "_active_search_worker", None) is None:
            break
        time.sleep(0.02)
    for _ in range(10):
        app.processEvents()


def run(query):
    tab.source_text.setCurrentText(query)
    tab.perform_lookup()
    wait_search()
    tms = tab.tm_results_table.rowCount()
    tbs = tab.termbase_results_table.rowCount()
    names = []
    for r in range(tms):
        item = tab.tm_results_table.item(r, 2)
        if item is not None:
            names.append(item.text())
    return tms, tbs, names


CASES = [
    ("TM en->ru Cyrillic 'лиса'", "English", "Russian", "лиса"),
    ("TM en->ru Latin 'quick'", "English", "Russian", "quick"),
    ("TM ru->en Latin 'quick'", "Russian", "English", "quick"),
    ("TM ru->en Cyrillic 'лиса'", "Russian", "English", "лиса"),
    ("TB en->ru Cyrillic 'кошка'", "English", "Russian", "кошка"),
    ("TB en->ru Latin 'cat'", "English", "Russian", "cat"),
    ("TB ru->en Latin 'cat'", "Russian", "English", "cat"),
    ("TB ru->en Cyrillic 'кошка'", "Russian", "English", "кошка"),
]
print("\n=== SuperLookup BEFORE (current code) ===", flush=True)
for label, src, tgt, q in CASES:
    set_dir(src, tgt)
    tms, tbs, names = run(q)
    print(f"{label}: TM rows={tms} names={names} termbase rows={tbs}", flush=True)

print("\n=== recon done ===", flush=True)
os._exit(0)
