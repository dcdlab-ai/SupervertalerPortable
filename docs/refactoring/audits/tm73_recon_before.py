"""
BATCH TM7.3 recon («до»-воспроизведение по задачам 2–5; задача 1
(невидимые отметки) воспроизводится в tm73_tests на платформе «windows»
пиксельным замером, offscreen не видит отрисовку — урок TM3).

Real paths, isolated profile:
  R2  Project -> 'Project Translation Memories...' with NO project: the
      menu action is ENABLED (TM7.2 made it disabled-until-project) but
      clicking it does NOTHING (no modal, no dialog) — Dmitry's symptom.
  R4  TM List rename: double-click edit writes ONLY the widget text
      (no itemChanged handler); Export/Edit/Delete look the TM up by the
      cell TEXT (next(t ... if t['name'] == cell-text)) so after any
      refresh the edited name does not match the DB ('Could not find
      selected TM' / silent no-op). Also: the edited name never reaches
      translation_memories.name, so it cannot survive a restart.
  R5  New Project language defaults: after the first project creation the
      global pair holds CODES ('en'), the next New Project dialog does
      setCurrentText(code) on a NAME combo -> silently no-ops -> combo
      stays on its first item ('Afrikaans'/'Afrikaans') -> 'Invalid
      Languages' (source == target).

Run (from the repo, background):
  QT_QPA_PLATFORM=offscreen TM73_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm73_recon_before.py

Writes tm73_recon_verdict.json; os._exit(0) after the verdict.
"""

import os
import sys

STAGE = os.environ.get("TM73_STAGE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tm73-run"
)
STAGE = os.path.abspath(STAGE)
PROFILE = os.environ.get("TM73_PROFILE_DIR") or os.path.join(STAGE, "tm73-recon-profile")

for d in (STAGE, PROFILE, os.path.join(PROFILE, "home"), os.path.join(PROFILE, "temp")):
    os.makedirs(d, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = PROFILE
os.environ["USERPROFILE"] = os.path.join(PROFILE, "home")
os.environ["HOME"] = os.environ["USERPROFILE"]
os.environ["APPDATA"] = os.environ["USERPROFILE"]
os.environ["LOCALAPPDATA"] = os.environ["USERPROFILE"]
os.environ["TEMP"] = os.path.join(PROFILE, "temp")
os.environ["TMP"] = os.environ["TEMP"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

import faulthandler

faulthandler.dump_traceback_later(180, repeat=True)

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QDialog, QComboBox, QFileDialog, QLineEdit, QMessageBox,
    QTableWidget, QTextEdit,
)

# AFTER-code: a successful rename lookup reaches the real save dialog —
# stub it (empty path = export cancels after the lookup, which is the
# probed behaviour).
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))

app = QApplication.instance() or QApplication(sys.argv)

MSGBOX = []
QDIALOGS = []

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
QMessageBox.information = staticmethod(
    lambda *a, **k: (MSGBOX.append({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.warning = staticmethod(
    lambda *a, **k: (MSGBOX.append({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.critical = staticmethod(
    lambda *a, **k: (MSGBOX.append({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])


def _patched_exec(self):
    title = self.windowTitle() or ""
    QDIALOGS.append(title)
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM73 Recon")
        combos = self.findChildren(QComboBox)
        # The two language combos hold the canonical names list (first item
        # 'Afrikaans'); pick them explicitly instead of relying on
        # findChildren order.
        lang_combos = [c for c in combos
                       if c.count() > 10 and c.itemText(0) == "Afrikaans"]
        if lang_combos:
            defaults = (lang_combos[0].currentText(), lang_combos[1].currentText())
            recon_state["combo_defaults"] = defaults
            i_en = lang_combos[0].findText("English")
            i_ru = lang_combos[1].findText("Russian")
            if i_en >= 0:
                lang_combos[0].setCurrentIndex(i_en)
            if i_ru >= 0:
                lang_combos[1].setCurrentIndex(i_ru)
        texts = self.findChildren(QTextEdit)
        if texts:
            texts[0].setPlainText("Recon sentence one for TM73. Recon sentence two for TM73.")
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        return QDialog.DialogCode.Rejected        # = No TM (create-mode Cancel)
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

LOG = []
import Supervertaler as SV

win = SV.SupervertalerQt()
_orig_log = win.log


def _capture(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _capture
mgr = win.tm_metadata_mgr

recon_state = {"combo_defaults": None}
RESULTS = []


def probe(name, expected, actual):
    ok = expected == actual
    RESULTS.append({"probe": name, "expected": expected, "actual": actual, "pass": ok})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}")


def info(name, value):
    RESULTS.append({"probe": name, "info": value})
    print(f"[INFO] {name}: {value!r}")


def find_menu_action(text_part):
    menubar = win.menuBar()
    proj_action = next((a for a in menubar.actions()
                        if a.text().replace("&", "") == "Project"), None)
    if proj_action is None:
        return None
    for a in proj_action.menu().actions():
        if text_part in a.text():
            return a
    return None


def find_tm_table():
    idx = next(i for i in range(win.main_tabs.count()) if "TMs" in win.main_tabs.tabText(i))
    page = win.main_tabs.widget(idx)
    tables = [t for t in page.findChildren(QTableWidget)
              if t.columnCount() == 8 and t.horizontalHeaderItem(0)
              and t.horizontalHeaderItem(0).text() == "TM Name"]
    return tables[0] if tables else None


# ── seed a TM ────────────────────────────────────────────────────────────
IDS = mgr.create_tm(name="Recon TM", tm_id="recon_tm", source_lang="en",
                    target_lang="ru")
info("seeded db id", IDS)

# ── R2: menu item without a project ─────────────────────────────────────
win.current_project = None
win.update_window_title()
action = find_menu_action("Translation Memories")
probe("R2 action found in the Project menu", True, action is not None)
if action:
    info("R2 action enabled without a project", action.isEnabled())
    # BEFORE (TM7.2): the item is disabled (isEnabled False) — Dmitry's
    # report "looks available but is not clickable" matches: on Windows it
    # does not gray out at paint time, yet ignores clicks. No modal shown.
    probe("R2 BEFORE: action DISABLED without a project (not clickable)",
          False, action.isEnabled())
    MSGBOX.clear()
    action.trigger()
    app.processEvents()
    info("R2 message boxes after trigger", list(MSGBOX))
    probe("R2 BEFORE: clicking with no project shows NO 'No Project' modal",
          False, bool(MSGBOX))

# ── R4: rename flow ─────────────────────────────────────────────────────
win._switch_main_tab("TMs")
app.processEvents()
table = find_tm_table()
probe("R4 TM List table found", True, table is not None)
if table and table.rowCount() == 0:
    # The TM List rebuild is deferred to the tab's real show event; the
    # offscreen window never paints, so force the refresh callback the
    # tab itself uses (same wiring the buttons call).
    cb = getattr(win, 'tm_tab_refresh_callback', None)
    if cb:
        cb()
    for _ in range(20):
        app.processEvents()
        QTest.qWait(100)
        if table.rowCount() > 0:
            break
if table and table.rowCount() > 0:
    # select row 0 and simulate the edit the double-click produces
    table.setCurrentCell(0, 0)
    item = table.item(0, 0)
    old_name = item.text()
    item.setText("Renamed In Widget")     # what the default editor leaves
    app.processEvents()
    # export handler lookup (the BEFORE code path): by cell text
    from unittest.mock import patch
    MSGBOX.clear()
    with patch.object(QMessageBox, "warning",
                      staticmethod(lambda *a, **k: (
                          MSGBOX.append({"title": a[1], "text": a[2]}),
                          QMessageBox.StandardButton.Ok)[-1])):
        win._export_tm_to_tmx(mgr, table)
    info("R4 export msgboxes after widget-rename", list(MSGBOX))
    probe("R4 BEFORE: Export TM after rename -> 'Could not find selected TM'",
          True, any(m["title"] == "Error" and "Could not find selected TM" in m["text"]
                    for m in MSGBOX))
    # db name unchanged (rename never persisted)
    row = mgr.get_tm(IDS)
    probe("R4 BEFORE: DB name still the OLD name (edit not persisted)",
          "Recon TM", row["name"])
    # the widget still shows the edited name (symptom a: survives until refresh)
    probe("R4 BEFORE: widget text still the edited name (not rolled back)",
          "Renamed In Widget", table.item(0, 0).text())

# ── R5: second New Project defaults ─────────────────────────────────────
# Project 1: create with English -> Russian (the stub picks the pair).
win.new_project()
app.processEvents()
P1 = win.current_project.id if win.current_project else None
info("R5 project 1 id", P1)
info("R5 global pair after project 1",
     (win.source_language, win.target_language))
probe("R5 BEFORE: global pair now holds CODES after project 1",
      ("en", "ru"), (win.source_language, win.target_language))
# Project 2: record what the dialog shows BEFORE the stub picks languages.
recon_state["combo_defaults"] = None
win.new_project()
defaults = recon_state.get("combo_defaults")
info("R5 combo defaults on the SECOND New Project", defaults)
probe("R5 BEFORE: second dialog defaults are the FIRST list items "
      "(Afrikaans/Afrikaans), not the global pair",
      ("Afrikaans", "Afrikaans"), defaults)
win.current_project = None
win.update_window_title()

# ── verdict ─────────────────────────────────────────────────────────────
import json
out_path = os.path.join(STAGE, "tm73_recon_verdict.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=1)
fails = sum(1 for r in RESULTS if r.get("pass") is False)
total = sum(1 for r in RESULTS if "pass" in r)
print(f"=== tm73_recon_before: {total} probes, {fails} FAIL === verdict: {out_path}")
sys.stdout.flush()
os._exit(0)
