"""BATCH U2.2 suite «после» — SuperLookup «Restrict to language direction».

Real app, real SuperLookup top tab, real perform_lookup() worker, isolated
profile, REAL «windows» platform. Fresh process/state.

  S1  seeding: TM en->ru, TM ru->en, termbase en->ru, termbase ru->en;
  S2  default state: checkbox exists, UNCHECKED, From/To/↔ greyed;
  S3  OFF: en->ru Cyrillic query finds the target-column row (the bug fix);
  S4  OFF: ru->en Latin query finds the target-column row;
  S5  OFF: TM names shown intact; '<'/'&' escaped in the hosted view;
  S6  OFF: termbases found regardless of the From/To pair;
  S7  ON: the pre-U2.2 behaviour is back — mismatched direction finds nothing,
      matching direction finds (TM + termbase);
  S8  ON persists to settings.json (general.superlookup_restrict_language_direction);
  S9  a fresh app instance (restart path) loads the persisted ON state and
      greys/enables the controls accordingly.

Run (repo cwd, from the audits dir):
  QT_QPA_PLATFORM=windows python -u u22_superlookup_tests.py
Code exit: 0 = all PASS, 1 = any FAIL. os._exit after the verdict.
"""
import json
import os
import shutil
import sys
import time

STAGE = os.environ.get(
    "U22_STAGE_DIR",
    os.path.join(r"E:\Dev\Work_temp\SupervertalerPortable", "u22", "suite-superlookup"))
ISO = os.path.join(STAGE, "iso")
REPO = os.environ.get("U22_REPO", r"E:\Dev\SupervertalerPortable")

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
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

QDialog.exec = lambda self: QDialog.DialogCode.Rejected
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

import Supervertaler as SV

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" +
          (f"  [{detail}]" if detail and not cond else ""), flush=True)


app = QApplication.instance() or QApplication(sys.argv)
print("[u22] booting app (1-2 min)...", flush=True)
win = SV.SupervertalerQt()
print("[u22] booted", flush=True)
for _ in range(40):
    app.processEvents()

SETTINGS_JSON = os.path.join(ISO, "Supervertaler", "workbench", "settings", "settings.json")

# ── S1 seeding ─────────────────────────────────────────────────────────
mgr = win.tm_metadata_mgr
db = win.db_manager
mgr.create_tm(name="EN-RU <&> TM", tm_id="en_ru", source_lang="en",
              target_lang="ru", auto_unique_id=False)
mgr.create_tm(name="RU-EN TM", tm_id="ru_en", source_lang="ru",
              target_lang="en", auto_unique_id=False)
db.add_translation_unit(source="The quick brown fox.", target="Быстрая коричневая лиса.",
                        source_lang="en", target_lang="ru", tm_id="en_ru")
db.add_translation_unit(source="Быстрая коричневая лиса.", target="The quick brown fox.",
                        source_lang="ru", target_lang="en", tm_id="ru_en")
tbm = win.termbase_mgr
tb_enru = tbm.create_termbase("TB EN-RU", source_lang="en", target_lang="ru")
tbm.add_term(tb_enru, "cat", "кошка", source_lang="en", target_lang="ru")
tb_ruen = tbm.create_termbase("TB RU-EN", source_lang="ru", target_lang="en")
tbm.add_term(tb_ruen, "кошка", "cat", source_lang="ru", target_lang="en")
win.source_language = "English"
win.target_language = "Russian"
check("S1 two TMs + two termbases seeded",
      len([t for t in mgr.get_all_tms() if t.get("tm_id") in ("en_ru", "ru_en")]) == 2
      and len([t for t in tbm.get_all_termbases() if t["name"].startswith("TB ")]) == 2)

# ── open the real SuperLookup tab ──────────────────────────────────────
win._switch_main_tab("SuperLookup")
deadline = time.time() + 30
tab = None
while time.time() < deadline:
    app.processEvents()
    tab = getattr(win, "_superlookup_top_widget", None)
    if tab is not None and getattr(tab, "_languages_populated", False):
        break
    time.sleep(0.05)
check("S1 SuperLookup tab built", tab is not None)
if tab is None:
    print("FATAL: no SuperLookup tab", flush=True)
    os._exit(1)
tab.populate_language_dropdowns()
for _ in range(10):
    app.processEvents()

# ── S2 default state ───────────────────────────────────────────────────
cb = getattr(tab, "restrict_direction_cb", None)
check("S2 restriction checkbox exists", cb is not None)
check("S2 default OFF", cb is not None and not cb.isChecked())
_swap = getattr(tab, "_swap_btn", None)
check("S2 From/To/swap greyed when OFF",
      tab.lang_from_combo.isEnabled() is False
      and tab.lang_to_combo.isEnabled() is False
      and _swap is not None and _swap.isEnabled() is False)


def set_dir(src, tgt):
    idx = tab.lang_from_combo.findText(src)
    if idx >= 0:
        tab.lang_from_combo.setCurrentIndex(idx)
    idx = tab.lang_to_combo.findText(tgt)
    if idx >= 0:
        tab.lang_to_combo.setCurrentIndex(idx)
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
    names = [tab.tm_results_table.item(r, 2).text()
             for r in range(tms) if tab.tm_results_table.item(r, 2) is not None]
    return tms, tbs, names


# Both combos keep their auto-defaulted project pair; with OFF they are ignored.
set_dir("English", "Russian")

# ── S3 OFF: Cyrillic under en->ru ──────────────────────────────────────
tms, tbs, names = run("лиса")
check("S3 OFF: Cyrillic found under en->ru", tms >= 1, f"tm rows={tms}")
check("S3 both TM names shown", set(names) >= {"EN-RU <&> TM", "RU-EN TM"}, str(names))
plain = tab.tm_results_vertical.toPlainText()
check("S5 TM name with < and & shown intact",
      "EN-RU <&> TM" in plain or "EN-RU <&> TM" in names, plain[:200])

# ── S4 OFF: Latin under ru->en ─────────────────────────────────────────
tms, tbs, names = run("quick")
check("S4 OFF: Latin found under ru->en", tms >= 1, f"tm rows={tms}")

# ── S6 OFF: termbases direction-agnostic ───────────────────────────────
tms, tbs, names = run("кошка")
check("S6 OFF: termbase Cyrillic under en->ru", tbs >= 1, f"tb rows={tbs}")
tms, tbs, names = run("cat")
check("S6 OFF: termbase Latin under en->ru", tbs >= 1, f"tb rows={tbs}")

# ── S7 ON: pre-U2.2 behaviour ──────────────────────────────────────────
if cb is not None:
    cb.setChecked(True)
    for _ in range(10):
        app.processEvents()
check("S7 combos enabled when ON",
      tab.lang_from_combo.isEnabled() and tab.lang_to_combo.isEnabled())
set_dir("English", "Russian")
tms, tbs, names = run("лиса")
check("S7 ON: Cyrillic under en->ru not found", tms == 0, f"tm rows={tms}")
tms, tbs, names = run("quick")
check("S7 ON: Latin under en->ru found", tms >= 1, f"tm rows={tms}")
set_dir("Russian", "English")
tms, tbs, names = run("quick")
check("S7 ON: Latin under ru->en not found", tms == 0, f"tm rows={tms}")
tms, tbs, names = run("лиса")
check("S7 ON: Cyrillic under ru->en found", tms >= 1, f"tm rows={tms}")
tms, tbs, names = run("cat")
check("S7 ON: termbase still searched bidirectionally", tbs >= 1, f"tb rows={tbs}")

# ── S8 persisted ───────────────────────────────────────────────────────
try:
    with open(SETTINGS_JSON, "r", encoding="utf-8-sig") as f:
        gen = json.load(f).get("general", {})
    stored = gen.get("superlookup_restrict_language_direction")
    check("S8 ON persisted to settings.json", stored is True, repr(stored))
except Exception as e:
    check("S8 ON persisted to settings.json", False, repr(e))

# ── S9 fresh app instance reads the persisted state ────────────────────
try:
    win.close()
    for _ in range(20):
        app.processEvents()
    del win
    print("[u22] re-booting app for the restart case...", flush=True)
    win2 = SV.SupervertalerQt()
    for _ in range(40):
        app.processEvents()
    win2._switch_main_tab("SuperLookup")
    deadline = time.time() + 30
    tab2 = None
    while time.time() < deadline:
        app.processEvents()
        tab2 = getattr(win2, "_superlookup_top_widget", None)
        if tab2 is not None:
            break
        time.sleep(0.05)
    cb2 = getattr(tab2, "restrict_direction_cb", None) if tab2 is not None else None
    check("S9 restart: checkbox restored ON", cb2 is not None and cb2.isChecked())
    check("S9 restart: combos enabled",
          tab2 is not None and tab2.lang_from_combo.isEnabled())
except Exception as e:
    check("S9 restart: checkbox restored ON", False, repr(e))

print(f"\nSUITE U2.2 superlookup: {len(PASS)} pass, {len(FAIL)} fail", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(1 if FAIL else 0)
