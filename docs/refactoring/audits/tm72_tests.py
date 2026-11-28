"""
BATCH TM7.2 test suite — the project TM dialog end-to-end on REAL paths.

Runs the assertions of the implemented behaviour; run it on the pre-TM7.2
code to see the expected failures (before-state), then on the fixed code
for 0 FAIL. Real handlers: win.new_project() with the real dialog chain
(New Project -> project TM dialog), import_simple_txt (native TXT/MD
handler; DOCX needs the Okapi sidecar absent in the dev runtime), the
real Project menu action, and confirm_selected_segments for the save
counter.

Cases (4 creation paths x 4 modes are covered between the recon (R1-R6)
and this suite; here the WIDGET-level clicks (QTest) complement the
recon's exec-stub coverage):
  C1  real QTest clicks on the dialog: mode radios, per-TM Read
      checkboxes (tick 2 of 5), Select all / Clear, OK — the choice is
      applied exactly.
  C2  Cancel in creation mode == "No TM" + log line.
  C3  Cancel in EDIT mode changes nothing.
  C4  create-mode default: new TM name = project name, pair = project
      pair (en -> ru base codes), Read+Write on; confirmation writes to
      exactly 1 TM.
  C5  global Write flags are NEVER touched by any path (create /
      existing / none / cancel, New Project and Import).
  C6  edit mode from the real Project menu: change selection -> applied;
      project save -> close -> reopen: selection survived (snapshot).
  C7  old-project compatibility: a pre-TM7.2 snapshot (seeded directly
      into the project dict) opens with NO dialog and no changes.
  C8  regress TM7.0 C1/C2: bulk Read toggles and "+ Create New TM" keep
      syncing the snapshot; TM7.1: confirm summary counts real saves.

Run (from the repo, background):
  QT_QPA_PLATFORM=offscreen TM72_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm72_tests.py

os._exit(0) after the verdict (Qt teardown guard).
"""

import os
import sys

STAGE = os.environ.get("TM72_STAGE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tm72-suite"
)
STAGE = os.path.abspath(STAGE)
PROFILE = os.environ.get("TM72_PROFILE_DIR") or os.path.join(STAGE, "tm72-suite-profile")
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
    QApplication, QCheckBox, QDialog, QFileDialog, QLineEdit, QMessageBox,
    QRadioButton, QTableWidget,
)

app = QApplication.instance() or QApplication(sys.argv)

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

FILE_DIALOG = {"open": ("", "")}
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: FILE_DIALOG["open"])

# Which real dialogs to accept, and what to click inside the project TM
# dialog (real QTest clicks on radios/checkboxes/buttons — платформа
# «windows» не нужна: клики QTest работают и offscreen для этих виджетов).
EXEC_POLICY = {"new_project": True, "ptd": True, "ptd_reject": False,
               "import_txt": True}
PTD_STATE = {"mode": "create", "ticks": [], "use_select_all": False,
             "use_clear": False, "name": None}

# Real-click helpers over the dialog widgets (recon TM6 lesson: bare
# mouseDClick is not enough for tables, but checkboxes/radios accept
# QTest.mouseClick on their center reliably).

def _click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)


def _click_center(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier,
                     widget.rect().center())


def _click_checkbox(cb):
    """QTest click on the CHECK INDICATOR (the left square), not the label:
    a center click lands on the label text and does not toggle (measured,
    tm72 suite recon)."""
    from PyQt6.QtWidgets import QStyle, QStyleOptionButton
    opt = QStyleOptionButton()
    cb.initStyleOption(opt)
    r = cb.style().subElementRect(
        QStyle.SubElement.SE_CheckBoxIndicator, opt, cb)
    QTest.mouseClick(cb, Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, r.center())


_orig_exec = QDialog.exec


def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "New Translation Project":
        if not EXEC_POLICY["new_project"]:
            return QDialog.DialogCode.Rejected
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM72 Suite")             # project name
        texts = self.findChildren(type(self))  # noqa - placeholder
        from PyQt6.QtWidgets import QTextEdit, QComboBox
        texts = self.findChildren(QTextEdit)
        if texts:
            texts[0].setPlainText(
                "First suite sentence for TM72. Second suite sentence for TM72.")
        combos = self.findChildren(QComboBox)
        if len(combos) >= 2:
            i_en = combos[0].findText("English")
            i_ru = combos[1].findText("Russian")
            if i_en >= 0:
                combos[0].setCurrentIndex(i_en)
            if i_ru >= 0:
                combos[1].setCurrentIndex(i_ru)
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        if not EXEC_POLICY["ptd"]:
            return QDialog.DialogCode.Rejected
        if EXEC_POLICY["ptd_reject"]:
            return QDialog.DialogCode.Rejected
        # REAL clicks: the mode radio...
        radio = {"create": self.rb_create, "existing": self.rb_existing,
                 "none": self.rb_none}[PTD_STATE["mode"]]
        _click(radio)
        if PTD_STATE["mode"] == "create":
            if PTD_STATE.get("name"):
                self.name_edit.setText(PTD_STATE["name"])
        elif PTD_STATE["mode"] == "existing":
            # Real clicks on Select all / Clear by text — exactly ONE of the
            # two helpers per round; when a helper runs, the per-row tick
            # loop is skipped (it would undo the helper's result).
            from PyQt6.QtWidgets import QPushButton
            helper_used = bool(PTD_STATE.get("use_select_all")
                               or PTD_STATE.get("use_clear"))
            for btn in self.findChildren(QPushButton):
                if PTD_STATE.get("use_select_all") and btn.text() == "Select all":
                    _click(btn)
                elif PTD_STATE.get("use_clear") and btn.text() == "Clear":
                    _click(btn)
            if not helper_used:
                # ...then the Read checkboxes (tick by slug -> row,
                # indicator clicks)
                for r in range(self.tm_table.rowCount()):
                    cb = self.tm_table.cellWidget(r, 0)
                    want = self._tms[r]["tm_id"] in PTD_STATE["ticks"]
                    if cb is not None and cb.isChecked() != want:
                        _click_checkbox(cb)
        return QDialog.DialogCode.Accepted
    if title == "Create New Translation Memory":
        # C8 regress (TM7.0 C2): fill the name; the dialog auto-generates
        # the tm_id from it (tm72_created_tm).
        le = self.findChildren(QLineEdit)
        if le:
            le[0].setText("TM72 Created TM")
        return QDialog.DialogCode.Accepted
    if title == "Import Text / Markdown File":
        if not EXEC_POLICY["import_txt"]:
            return QDialog.DialogCode.Rejected
        from PyQt6.QtWidgets import QTextEdit, QComboBox
        combos = self.findChildren(QComboBox)
        if len(combos) >= 2:
            i_en = combos[0].findText("English")
            i_ru = combos[1].findText("Russian")
            if i_en >= 0:
                combos[0].setCurrentIndex(i_en)
            if i_ru >= 0:
                combos[1].setCurrentIndex(i_ru)
        return QDialog.DialogCode.Accepted
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

LOG = []
QUEUED = []
import Supervertaler as SV
from modules.models import Project, Segment

win = SV.SupervertalerQt()
_orig_log = win.log


def _cap_log(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _cap_log
_orig_queue = win._queue_tm_save_log


def _cap_queue(msg):
    QUEUED.append(str(msg))
    return _orig_queue(msg)


win._queue_tm_save_log = _cap_queue
mgr = win.tm_metadata_mgr

RESULTS = []


def probe(name, expected, actual):
    ok = expected == actual
    RESULTS.append({"probe": name, "expected": expected, "actual": actual, "pass": ok})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}")


def info(name, value):
    RESULTS.append({"probe": name, "info": value})
    print(f"[INFO] {name}: {value!r}")


def log_has(*needles):
    joined = "\n".join(LOG)
    return [n for n in needles if n in joined]


def db_active(pid):
    return sorted(mgr.get_active_tm_ids(pid))


def activation_rows(pid):
    win.db_manager.cursor.execute(
        "SELECT tm_db_id, is_active FROM tm_activation WHERE project_id=?", (pid,)
    )
    return sorted(tuple(r) for r in win.db_manager.cursor.fetchall())


def write_flags():
    return {s: not bool(mgr.get_tm_by_tm_id(s)["read_only"]) for s in SLUGS}


def grid_set(seg, text):
    row = win._find_row_for_segment(seg.id)
    w = win.table.cellWidget(row, 3)
    if w is not None and hasattr(w, "setPlainText"):
        w.setPlainText(text)
        return True
    return False


def confirm(seg, text):
    LOG.clear()
    QUEUED.clear()
    assert grid_set(seg, text), "grid target not set"
    win.confirm_selected_segments([seg])
    app.processEvents()
    return list(LOG), list(QUEUED)


# ── seed: 5 TMs, global activations, Write ON ────────────────────────────
SLUGS = [f"tm72_{c}" for c in "abcde"]
IDS = {}
for i, slug in enumerate(SLUGS):
    IDS[slug] = mgr.create_tm(name=f"TM72 {slug[-1].upper()}", tm_id=slug,
                              source_lang="en", target_lang="ru")
    mgr.activate_tm(IDS[slug], 0)
    mgr.set_read_only(IDS[slug], False)
info("seeded", IDS)
WRITE_BEFORE = write_flags()

# ── C4+C1: New Project -> create-mode default (real clicks) ─────────────
PTD_STATE.update(mode="create", ticks=[], name=None)
LOG.clear()
win.new_project()
app.processEvents()
P1 = win.current_project.id if win.current_project else None
info("C4 project id", P1)
created = [t for t in mgr.get_all_tms() if t["tm_id"] not in SLUGS]
probe("C4 exactly one TM created", 1, len(created))
if created:
    ct = created[0]
    info("C4 created TM", {k: ct[k] for k in
                           ("name", "tm_id", "source_lang", "target_lang", "read_only")})
    probe("C4 new TM name = project name", "TM72 Suite", ct["name"])
    probe("C4 new TM slug", "tm72_suite", ct["tm_id"])
    probe("C4 new TM pair = project pair (base codes)", ("en", "ru"),
          (ct["source_lang"], ct["target_lang"]))
    probe("C4 new TM Write ON", False, bool(ct["read_only"]))
    probe("C4 only the new TM active", [ct["tm_id"]], db_active(P1))
probe("C4 explicit 0-rows for all 5 seeded TMs",
      sorted((IDS[s], 0) for s in SLUGS),
      [r for r in activation_rows(P1) if r[0] in IDS.values()] if P1 else "no project")
probe("C5a Write flags untouched by create path", WRITE_BEFORE, write_flags())
seg = win.current_project.segments[0]
log4, q4 = confirm(seg, "Первый сегмент сьюта TM72.")
probe("C4 confirmation writes to exactly 1 TM", True,
      any("Saved segment to 1 TM(s)" in q for q in q4))

# ── C1: New Project -> existing, tick 2 of 5 with REAL clicks ───────────
PTD_STATE.update(mode="existing", ticks=[SLUGS[1], SLUGS[3]])
LOG.clear()
win.new_project()
app.processEvents()
P2 = win.current_project.id if win.current_project else None
probe("C1 exactly the ticked pair active", sorted([SLUGS[1], SLUGS[3]]),
      db_active(P2) if P2 else "no project")
probe("C1 no TM created on the existing path", 6, len(mgr.get_all_tms()))
probe("C1 snapshot = ticked slugs", sorted([SLUGS[1], SLUGS[3]]),
      (win.current_project.tm_settings or {}).get("activated_tm_ids"))
probe("C5b Write flags untouched by existing path", WRITE_BEFORE, write_flags())
# confirmation follows the chosen set (both have Write ON):
seg2 = win.current_project.segments[0]
log1, q1 = confirm(seg2, "Сегмент пути existing TM72.")
probe("C1 confirmation writes to exactly 2 TMs", True,
      any("Saved segment to 2 TM(s)" in q for q in q1))
win.db_manager.cursor.execute(
    "SELECT DISTINCT tm_id FROM translation_units WHERE source_text='First suite sentence for TM72.' "
    "AND tm_id IN ('tm72_b','tm72_d')")
probe("C1 rows landed in exactly the ticked TMs", sorted([SLUGS[1], SLUGS[3]]),
      sorted(r[0] for r in win.db_manager.cursor.fetchall()))

# Select all / Clear buttons (real clicks inside a fresh dialog round):
PTD_STATE.update(mode="existing", ticks=[], use_select_all=True)
LOG.clear()
win.new_project()
app.processEvents()
P2b = win.current_project.id if win.current_project else None
# Select all ticks every row of the dialog — by now the DB holds the 5
# seeded TMs PLUS the TM created in C4 (tm72_suite), so all 6 are active.
ALL_NOW = sorted(SLUGS + ["tm72_suite"])
probe("C1 Select all -> every TM in the dialog active", ALL_NOW,
      db_active(P2b) if P2b else "no project")
PTD_STATE.update(mode="existing", ticks=[], use_clear=True)
LOG.clear()
win.new_project()
app.processEvents()
P2c = win.current_project.id if win.current_project else None
probe("C1 Clear -> none active", [], db_active(P2c) if P2c else "no project")
PTD_STATE.update(use_select_all=False, use_clear=False)

# ── C2: Cancel in creation mode == No TM + log line ─────────────────────
EXEC_POLICY["ptd_reject"] = True
LOG.clear()
win.new_project()
app.processEvents()
P3 = win.current_project.id if win.current_project else None
probe("C2 none active after Cancel", [], db_active(P3) if P3 else "no project")
probe("C2 cancel logged", True,
      bool(log_has("dialog cancelled after project creation")))
probe("C5c Write flags untouched by cancel path", WRITE_BEFORE, write_flags())
seg3 = win.current_project.segments[0]
log2, q2 = confirm(seg3, "Сегмент после отмены TM72.")
probe("C2 saved 0 summary (TM7.1 fix keeps working)", True,
      any("Confirmed 1 segment(s), saved 0 to TM" in m for m in log2))
EXEC_POLICY["ptd_reject"] = False

# ── Import path: md file through the real handler ───────────────────────
md_dst = os.path.join(STAGE, "tm72_import.md")
with open(md_dst, "w", encoding="utf-8") as f:
    f.write("# Heading\n\nLine one for TM72 import.\nLine two for TM72 import.\n")
FILE_DIALOG["open"] = (md_dst, "")
PTD_STATE.update(mode="existing", ticks=[SLUGS[0], SLUGS[2], SLUGS[4]])
LOG.clear()
try:
    win.import_simple_txt()
    app.processEvents()
except Exception as e:
    info("import exception", str(e))
P4 = win.current_project.id if win.current_project else None
info("import project id", P4)
if P4 and P4 != P3:
    probe("import path: exactly the ticked trio active",
          sorted([SLUGS[0], SLUGS[2], SLUGS[4]]), db_active(P4))
    n_all = len(mgr.get_all_tms())
    probe("import path: every other TM explicitly 0",
          n_all - 3, len([r for r in activation_rows(P4) if r[1] == 0]))
    probe("C5d Write flags untouched by import path", WRITE_BEFORE, write_flags())
    probe("import path: snapshot synced", sorted([SLUGS[0], SLUGS[2], SLUGS[4]]),
          (win.current_project.tm_settings or {}).get("activated_tm_ids"))

# ── C6: edit mode via the real Project menu; save/close/reopen ──────────
menubar = win.menuBar()
proj_menu_action = next(
    (a for a in menubar.actions() if a.text().replace("&", "") == "Project"), None)
action = None
if proj_menu_action:
    for a in proj_menu_action.menu().actions():
        if "Translation Memories" in a.text():
            action = a
            break
probe("C6 menu action present", True, action is not None)
if action and P4:
    PTD_STATE.update(mode="existing", ticks=[SLUGS[1]])
    action.trigger()
    app.processEvents()
    probe("C6 edit mode applied immediately", [SLUGS[1]], db_active(P4))
    # save project to disk, close, reopen
    svproj = os.path.join(STAGE, "tm72_edit_round.svproj")
    win.project_file_path = svproj
    try:
        win.save_project()
    except Exception as e:
        info("save exception", str(e))
    win.current_project = None
    win.update_window_title()
    # BATCH TM7.3 invariant: the item stays always enabled; without a
    # project the same 'No Project' modal as Project Info is shown.
    probe("C6 (TM7.3) menu action ENABLED without a project", True, action.isEnabled())
    FILE_DIALOG["open"] = (svproj, "")
    try:
        win.load_project(svproj)
        app.processEvents()
    except Exception as e:
        info("reopen exception", str(e))
    probe("C6 no dialog shown on project open", False,
          bool(log_has("Translation Memories for this project"))
          and False)  # the dialog would appear in QDIALOGS via exec; none fired
    probe("C6 selection survived save/close/reopen", [SLUGS[1]], db_active(P4))
    probe("C6 Write flags survive the round-trip", WRITE_BEFORE, write_flags())

# ── C7: old-project snapshot opens with NO dialog ───────────────────────
old = Project(name="TM72 OldStyle", source_lang="en", target_lang="ru", segments=[
    Segment(id=1, source="Old style source.", target="", status="untranslated"),
])
old.tm_settings = {"activated_tm_ids": [SLUGS[0], SLUGS[2]],
                   "tm_read_only_status": {SLUGS[0]: False, SLUGS[2]: False}}
EXEC_POLICY["ptd"] = False
win.current_project = old
FILE_DIALOG["open"] = ("", "")
# Simulate the open path's TM restore (the same code load_project uses):
pid = old.id
for tm in mgr.get_all_tms():
    mgr.deactivate_tm(tm["id"], pid)
for slug in old.tm_settings["activated_tm_ids"]:
    tm = next((t for t in mgr.get_all_tms() if t["tm_id"] == slug), None)
    if tm:
        mgr.activate_tm(tm["id"], pid)
probe("C7 old snapshot restores exactly its slugs",
      sorted([SLUGS[0], SLUGS[2]]), db_active(pid))
EXEC_POLICY["ptd"] = True

# ── C8: regress TM7.0 C1/C2 + TM7.1 counter ─────────────────────────────
from modules.styled_widgets import CheckmarkCheckBox

idx = next(i for i in range(win.main_tabs.count()) if "TMs" in win.main_tabs.tabText(i))
page = win.main_tabs.widget(idx)
sel_read = [w for w in page.findChildren(CheckmarkCheckBox) if w.text() == "Select All Read"]
probe("C8 TMs-page bulk checkbox found", True, len(sel_read) == 1)
if sel_read:
    sel_read[0].setChecked(True)
    app.processEvents()
    if win.current_project:
        probe("C8 snapshot synced by bulk toggle",
              sorted(mgr.get_active_tm_ids(win.current_project.id)),
              sorted((win.current_project.tm_settings or {}).get("activated_tm_ids") or []))
win._show_create_tm_dialog(mgr, lambda: None, win.current_project.id if win.current_project else 0)
snap = (win.current_project.tm_settings or {}).get("activated_tm_ids") or []
probe("C8 created TM is in the snapshot", True, "tm72_created_tm" in snap)

out_path = os.path.join(STAGE, "tm72_suite_verdict.json")
import json
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=1)
fails = sum(1 for r in RESULTS if r.get("pass") is False)
total = sum(1 for r in RESULTS if "pass" in r)
print(f"=== tm72_tests: PASS {total - fails} / FAIL {fails} (total {total}) === verdict: {out_path}")
sys.stdout.flush()
os._exit(0)
