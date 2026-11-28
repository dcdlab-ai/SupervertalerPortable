"""
BATCH TM7.4 recon («до») — the match-panel TM signature shows the tm_id
SLUG instead of the TM name, and a rename does not refresh it.

Real paths (the real click-path handler _show_instant_tm_match, which
drives the Match Panel 'TM Target' metadata label; verified against
Supervertaler.py HEAD 799863c9 = the TM7.3-accepted build):
  R1  TM named 'muse-glimmer-30b_backup' (tm_id 'muse_glimmer_30b_backup',
      a hyphen-name as in Dmitry's T-TM7.3f), one entry; real instant
      lookup -> match_panel_tm_target_label shows 'Muse Glimmer 30B Backup'
      (title-cased slug), NOT 'muse-glimmer-30b_backup'.
  R2  after an in-place rename (real itemChanged flow) to
      'muse-glimmer-30b-v2' the label STILL shows the old slug-derived
      text — nothing invalidates the stale match data (no cache clearing
      existed on the old code at all).

Runs against a HEAD worktree (code BEFORE the fix):
  QT_QPA_PLATFORM=offscreen python -u tm74_recon_before.py <path-to-head-worktree>

Writes tm74_recon_verdict.json; os._exit(0) after the verdict.
"""

import json
import os
import sys

WT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TM74_HEAD_WT", "")
assert WT and os.path.isdir(WT), f"usage: python tm74_recon_before.py <head-worktree-dir>"

STAGE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(STAGE, "iso-recon")
import shutil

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

sys.path.insert(0, WT)

import faulthandler

faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QLineEdit, QMessageBox,
                             QTableWidget, QTextEdit)

app = QApplication.instance() or QApplication(sys.argv)

QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)


def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM74 Recon")
        combos = [c for c in self.findChildren(__import__(
            "PyQt6.QtWidgets", fromlist=["QComboBox"]).QComboBox)
            if c.count() > 10 and c.itemText(0) == "Afrikaans"]
        if len(combos) >= 2:
            i_en = combos[0].findText("English")
            i_ru = combos[1].findText("Russian")
            if i_en >= 0:
                combos[0].setCurrentIndex(i_en)
            if i_ru >= 0:
                combos[1].setCurrentIndex(i_ru)
        texts = self.findChildren(QTextEdit)
        if texts:
            texts[0].setPlainText("Recon sentence one for TM74.")
        return QDialog.DialogCode.Accepted
    if title == "Import Text / Markdown File":
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        return QDialog.DialogCode.Rejected
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

import Supervertaler as SV

print("[tm74-recon] building window (1-2 min)...", flush=True)
win = SV.SupervertalerQt()
for _ in range(60):
    app.processEvents()
print("[tm74-recon] window built", flush=True)

RESULTS = []
FACTS = {}


def check(name, cond, detail=None):
    RESULTS.append({"probe": name, "pass": bool(cond), "detail": repr(detail)})
    print(("PASS " if cond else "FAIL ") + name + " -> " + repr(detail), flush=True)


def info(name, value):
    FACTS[name] = value if not isinstance(value, str) or len(value) < 300 else value[:300]
    print(f"[INFO] {name}: {value!r}", flush=True)


# ── project + TM (hyphen name, like T-TM7.3f) ────────────────────────────
SRC = "Recon source sentence for the hyphen-name TM."
TGT = "Разведочное исходное предложение для ТМ с дефисным именем."

FIX_TXT = os.path.join(STAGE, "tm74_project_fixture.txt")
with open(FIX_TXT, "w", encoding="utf-8") as f:
    f.write(SRC + "\n")

_open_queue = []


def _stub_open(*a, **k):
    return (_open_queue.pop(0) if _open_queue else "", "")


QDialog_exec_saved = QDialog.exec
import PyQt6.QtWidgets as QW
QFileDialog = QW.QFileDialog
QFileDialog.getOpenFileName = staticmethod(_stub_open)
_open_queue.append(FIX_TXT)
win.import_simple_txt()
segs = list(win.current_project.segments)
info("segments", len(segs))
for _s in segs:
    _s.target = ""
    _s.status = "untranslated"
win._handle_target_text_debounced_by_id = lambda *a, **k: None

proj = win.current_project
if proj.id is None:
    proj.id = 1
proj.source_lang = "en"
proj.target_lang = "ru"
win.initialize_tm_database()
proj.tm_settings = {}

mgr = win.tm_metadata_mgr
DB_ID = mgr.create_tm(name="muse-glimmer-30b_backup", tm_id="muse_glimmer_30b_backup",
                      source_lang="en", target_lang="ru")
info("tm db id", DB_ID)
info("tm name row", mgr.get_tm(DB_ID)["name"])
info("tm tm_id row", mgr.get_tm(DB_ID)["tm_id"])

win.db_manager.add_translation_unit(
    source=SRC, target=TGT, source_lang="en", target_lang="ru",
    tm_id="muse_glimmer_30b_backup")
mgr.activate_tm(DB_ID, proj.id)
if not proj.tm_settings:
    proj.tm_settings = {}
proj.tm_settings["activated_tm_ids"] = mgr.get_active_tm_ids(proj.id)
info("activated tm ids", proj.tm_settings["activated_tm_ids"])

cur = win.db_manager.cursor
cur.execute("SELECT name, tm_id FROM translation_memories WHERE id = ?", (DB_ID,))
row = cur.fetchone()
info("db row", {"name": row["name"], "tm_id": row["tm_id"]})


def label_text():
    """The current Match Panel 'TM Target' metadata label text (what the
    user sees)."""
    lbl = getattr(win, "match_panel_tm_target_label", None)
    return lbl.text() if lbl is not None else None


def real_click_display(seg):
    """The real per-click display path: clear the dedup guard, run
    _show_instant_tm_match (the handler chain selectRow -> on_cell_selected
    ends here on the real click)."""
    win._instant_tm_guard = None
    ok = bool(win._show_instant_tm_match(seg))
    for _ in range(20):
        app.processEvents()
    return ok


seg = segs[0]

# ── R1: signature is the slug, not the name ──────────────────────────────
shown = real_click_display(seg)
info("R1 instant shown", shown)
check("R1 instant exact match shown", shown is True, shown)

txt = label_text()
info("R1 label text", txt)
check("R1 BEFORE: label does NOT contain the real name",
      txt is not None and "muse-glimmer-30b_backup" not in txt, txt)
check("R1 BEFORE: label shows the slug-derived text",
      txt is not None and "muse_glimmer_30b_backup" in txt, txt)

# fuzzy-worker metadata path (same empty tm_metadata root cause)
tm_ids = mgr.get_active_tm_ids(proj.id)
srch = win.tm_database.search_all(SRC, tm_ids=tm_ids, max_matches=5)
fuzzy_names = [m.get("tm_name") for m in srch]
info("R1b search_all tm_name values", fuzzy_names)
check("R1b BEFORE: db search_all tm_name is slug-derived (not the name)",
      bool(fuzzy_names) and all(
          ("muse_glimmer_30b_backup" in (n or "")) and ("muse-glimmer-30b_backup" != (n or ""))
          for n in fuzzy_names), fuzzy_names)

# ── R2: rename does not refresh the shown signature ─────────────────────
# Real rename flow: the TMs tab table itemChanged handler.
win._switch_main_tab("TMs")
app.processEvents()


def find_tm_table():
    tables = [t for t in win.findChildren(QTableWidget)
              if t.columnCount() == 8 and t.horizontalHeaderItem(0)
              and t.horizontalHeaderItem(0).text() == "TM Name"]
    return tables[0] if tables else None


table = find_tm_table()
check("R2 TM List table found", table is not None, table is not None)
cb = getattr(win, 'tm_tab_refresh_callback', None)
if cb:
    cb()
for _ in range(10):
    app.processEvents()
renamed = False
if table is not None:
    for r in range(table.rowCount()):
        it = table.item(r, 0)
        if it is not None and it.data(Qt.ItemDataRole.UserRole) == DB_ID:
            table.setCurrentCell(r, 0)
            app.processEvents()
            it.setText("muse-glimmer-30b-v2")
            for _ in range(20):
                app.processEvents()
            renamed = True
            break
check("R2 rename edit applied", renamed, renamed)

cur.execute("SELECT name FROM translation_memories WHERE id = ?", (DB_ID,))
new_db_name = cur.fetchone()["name"]
info("R2 db name after rename", new_db_name)
check("R2 rename persisted in DB", new_db_name == "muse-glimmer-30b-v2", new_db_name)

# Re-show the same match (same segment, same click path).
shown2 = real_click_display(seg)
info("R2 re-show instant", shown2)
txt2 = label_text()
info("R2 label text after rename", txt2)
check("R2 BEFORE: label still does NOT contain the NEW name",
      txt2 is not None and "muse-glimmer-30b-v2" not in txt2, txt2)

FACTS["R1_label"] = txt
FACTS["R2_label_after_rename"] = txt2

verdict = {
    "batch": "TM7.4",
    "phase": "recon-before",
    "code": "HEAD worktree 799863c9 (TM7.3 accepted, before TM7.4 fix)",
    "passed": sum(1 for r in RESULTS if r["pass"]),
    "failed": sum(1 for r in RESULTS if not r["pass"]),
    "expected_failures_before": [
        "R1 BEFORE: label does NOT contain the real name",
        "R1 BEFORE: label shows the slug-derived text",
        "R1b BEFORE: db search_all tm_name is slug-derived (not the name)",
        "R2 BEFORE: label still does NOT contain the NEW name",
    ],
    "results": RESULTS,
    "facts": FACTS,
}
out = os.path.join(STAGE, "tm74_recon_verdict.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(verdict, f, ensure_ascii=False, indent=1)
print("VERDICT:", json.dumps({k: verdict[k] for k in ("passed", "failed")}), flush=True)
print("WROTE", out, flush=True)

# orphaned-sidecar hygiene (AGENTS: os._exit after the verdict)
os._exit(0)
