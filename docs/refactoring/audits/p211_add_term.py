"""BATCH U2.0 probe 2.11 — "+ Add Term" on the Termbases tab (upstream 1.10.376).
Runs on the current repo (after-fix); the before-behaviour was reproduced
statically: the button INSERTed a row with empty source/target immediately
and left those empty rows in the termbase.

Scenarios (real widgets of the Termbases tab):
 T1 termbase with 2 terms -> click "+ Add Term" -> table row added,
    DB count UNCHANGED (no empty term);
 T2 nothing typed -> pending row removed (via its 🗑) -> DB still 2 rows,
    no empty terms in DB;
 T3 "+ Add Term", fill ONLY source -> no DB write (empty-terms guard);
 T4 fill target too -> INSERT with both values, DB has the 3rd term,
    row gets its id;
 T5 DB contains ZERO rows with empty source or target.
"""
import json
import os
import shutil
import sys

STAGE = os.path.dirname(os.path.abspath(__file__))
REPO = r"E:\Dev\SupervertalerPortable"
PROFILE = os.path.join(STAGE, "iso-p211")

if os.path.exists(PROFILE):
    shutil.rmtree(PROFILE)
for d in (PROFILE, os.path.join(PROFILE, "home"), os.path.join(PROFILE, "temp")):
    os.makedirs(d, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = PROFILE
os.environ["USERPROFILE"] = os.path.join(PROFILE, "home")
os.environ["HOME"] = os.environ["USERPROFILE"]
os.environ["APPDATA"] = os.environ["USERPROFILE"]
os.environ["LOCALAPPDATA"] = os.environ["USERPROFILE"]
os.environ["TEMP"] = os.path.join(PROFILE, "temp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

sys.path.insert(0, REPO)

import faulthandler
faulthandler.dump_traceback_later(300, repeat=True, file=sys.stderr)

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox, QPushButton,
                             QTableWidget)

PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

def modal_stub(dialog):
    print(f"  [modal] {type(dialog).__name__} '{dialog.windowTitle()}'", flush=True)
    return QDialog.DialogCode.Rejected

QDialog.exec = modal_stub
QMessageBox.exec = modal_stub
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

app = QApplication.instance() or QApplication(sys.argv)

import Supervertaler as SV
print("booting app (seed phase)...", flush=True)
win = SV.SupervertalerQt()
print("booted 1", flush=True)
for _ in range(30):
    app.processEvents()

# ── seed a termbase via the app's own manager, then restart so the
#    Termbases tab lists it from boot ────────────────────────────────
tb_id = win.termbase_mgr.create_termbase("ProbeTB", "en", "nl")
win.termbase_mgr.add_term(tb_id, "apple", "appel")
win.termbase_mgr.add_term(tb_id, "pear", "peer")
win.db_manager.connection.commit()

def db_terms():
    cur = win.db_manager.connection.cursor()
    cur.execute("SELECT source_term, target_term FROM termbase_terms WHERE termbase_id = CAST(? AS TEXT)",
                (str(tb_id),))
    return [tuple(r) for r in cur.fetchall()]

print("seeded terms:", db_terms(), flush=True)
win.close()
for _ in range(20):
    app.processEvents()

print("booting app (scenario phase)...", flush=True)
win = SV.SupervertalerQt()
print("booted 2", flush=True)
for _ in range(30):
    app.processEvents()

def db_empty_count():
    cur = win.db_manager.connection.cursor()
    cur.execute("""SELECT COUNT(*) FROM termbase_terms
                   WHERE TRIM(COALESCE(source_term,'')) = ''
                      OR TRIM(COALESCE(target_term,'')) = ''""")
    return cur.fetchone()[0]

# the tab was built at boot with the seeded list — open it
win._switch_main_tab("Termbases")
for _ in range(20):
    app.processEvents()

# find the terms table (9 columns) and the "+ Add Term" button on the page
terms_table = None
for tw in win.findChildren(QTableWidget):
    if tw.columnCount() == 9 and tw is not getattr(win, 'termbase_table', None):
        terms_table = tw
        break
add_btn = None
for b in win.findChildren(QPushButton):
    if b.text() == "+ Add Term":
        add_btn = b
        break
check("T0 terms table found", terms_table is not None)
check("T0 + Add Term button found", add_btn is not None)
if terms_table is None or add_btn is None:
    json.dump({"pass": PASS, "fail": FAIL}, open(os.path.join(STAGE, "p211_verdict.json"), "w"))
    os._exit(1)

# select our termbase in the termbase list (fires on_termbase_selected)
tb_table = win.termbase_table
check("T0 termbase list has our termbase", tb_table is not None and tb_table.rowCount() >= 1,
      str(tb_table.rowCount() if tb_table else None))
if tb_table is not None:
    tb_table.selectRow(0)
    for _ in range(10):
        app.processEvents()
check("T0 Add Term enabled after selection", add_btn.isEnabled())

before_rows = terms_table.rowCount()
before_db = sorted(db_terms())
print("terms table rows:", before_rows, "db:", before_db, flush=True)

# ── T1: click "+ Add Term" -> row appears, DB unchanged ─────────────
add_btn.click()
for _ in range(10):
    app.processEvents()
check("T1 table row added", terms_table.rowCount() == before_rows + 1,
      f"{before_rows} -> {terms_table.rowCount()}")
check("T1 DB unchanged (no empty term)", sorted(db_terms()) == before_db, str(db_terms()))

# ── T2: nothing typed -> remove pending row, DB untouched ───────────
pending_row = terms_table.rowCount() - 1
del_btn = terms_table.cellWidget(pending_row, 8)
check("T2 pending row has remove button", del_btn is not None)
if del_btn is not None:
    del_btn.click()
    for _ in range(10):
        app.processEvents()
check("T2 pending row removed", terms_table.rowCount() == before_rows,
      str(terms_table.rowCount()))
check("T2 DB still 2 terms, no empty", sorted(db_terms()) == before_db, str(db_terms()))

# ── T3: only source filled -> no DB write ───────────────────────────
add_btn.click()
for _ in range(10):
    app.processEvents()
row = terms_table.rowCount() - 1
terms_table.item(row, 0).setText("cherry")  # fires cellChanged
for _ in range(10):
    app.processEvents()
check("T3 source-only: no DB write", sorted(db_terms()) == before_db, str(db_terms()))

# ── T4: fill target -> INSERT ───────────────────────────────────────
terms_table.item(row, 1).setText("kers")
for _ in range(10):
    app.processEvents()
after_db = sorted(db_terms())
check("T4 both filled -> term inserted", ("cherry", "kers") in after_db, str(after_db))
src_item = terms_table.item(row, 0)
check("T4 row got its DB id", src_item.data(Qt.ItemDataRole.UserRole) is not None,
      str(src_item.data(Qt.ItemDataRole.UserRole)))

# ── T5: no empty terms in DB at all ─────────────────────────────────
check("T5 zero empty terms in DB", db_empty_count() == 0, str(db_empty_count()))

verdict = {"pass": PASS, "fail": FAIL}
with open(os.path.join(STAGE, "p211_verdict.json"), "w", encoding="utf-8") as f:
    json.dump(verdict, f, indent=1)
print(f"\n== p211: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
os._exit(0)
