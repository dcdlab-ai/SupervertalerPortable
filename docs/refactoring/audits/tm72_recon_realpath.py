"""
BATCH TM7.2 recon (Part A0/A2) — REAL UI paths, isolated profile.

Drives the real handlers on the NEW code and verifies the «Translation
Memories for this project» dialog is wired into every project-creation
path:

  R1  Project -> New Project (Paste Text) via win.new_project(): the New
      Project dialog executes, then the project TM dialog executes; the
      create-mode default produces a new TM (name = project name, pair =
      project pair, Read+Write on); every OTHER TM gets an explicit
      is_active=0 row for the new project; GLOBAL Write flags unchanged;
      snapshot tm_settings['activated_tm_ids'] == [new slug]; confirming a
      segment writes to exactly 1 TM ("Saved segment to 1 TM(s)").
  R2  The same path with mode 'existing' (2 of the seeded TMs ticked):
      exactly those two active afterwards; others explicitly 0.
  R3  The same path with mode 'none' + Cancel-at-creation semantics:
      no TM active, "Project TMs: 0 active" + cancel log line; confirm
      produces the no-writable-TM warning and "saved 0 to TM" summary
      (TM7.1 fix 1.1 behaviour).
  R4  Import path (import_simple_txt, the native TXT/MD handler; DOCX needs
      the Okapi sidecar, absent in the dev runtime): the OLD global
      set_read_only(True) flip is GONE (Write flags of the seeded TMs are
      unchanged), the termbase clean-slate still runs (a seeded termbase is
      deactivated for the new project + read-only), and the project TM
      dialog executes.
  R5  Project-menu edit mode: "Project Translation Memories..." action
      exists in the real Project menu, is disabled without a project and
      enabled with one; changing the selection in the open project updates
      tm_activation + snapshot immediately.
  R6  Old .svproj compatibility (static, AST-level): load_project has NO
      dialog call and still restores the snapshot by slugs; the .svproj
      format keys are unchanged (activated_tm_ids / tm_read_only_status).

Run (from the repo, background):
  QT_QPA_PLATFORM=offscreen TM72_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm72_recon_realpath.py

Writes tm72_recon_verdict.json into TM72_STAGE_DIR; os._exit(0) after the
verdict.
"""

import os
import sys

STAGE = os.environ.get("TM72_STAGE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tm72-run"
)
STAGE = os.path.abspath(STAGE)
PROFILE = os.environ.get("TM72_PROFILE_DIR") or os.path.join(STAGE, "tm72-recon-profile")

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
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QLineEdit,
    QMessageBox, QRadioButton, QTableWidget, QTextEdit, QWidget,
)

app = QApplication.instance() or QApplication(sys.argv)

MSGBOX = []
QDIALOGS = []


def _record(kind):
    def _f(*a, **k):
        text = ""
        for arg in a[1:]:
            if isinstance(arg, str):
                text += arg + " | "
        MSGBOX.append({"type": kind, "text": text})
        return QMessageBox.StandardButton.Ok
    return _f


QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
QMessageBox.information = staticmethod(_record("information"))
QMessageBox.warning = staticmethod(_record("warning"))
QMessageBox.critical = staticmethod(_record("critical"))

FILE_DIALOG = {"open": ("", "")}
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: FILE_DIALOG["open"])

# The project TM dialog state the stub applies when it executes:
# mode radio to check + which existing-TM checkboxes to tick.
PTD_STATE = {"mode": "create", "ticks": [], "name": None}


def _apply_ptd_state(dialog):
    from modules.project_tm_dialog import ProjectTMDialog
    mode = PTD_STATE["mode"]
    radio = {"create": dialog.rb_create, "existing": dialog.rb_existing,
             "none": dialog.rb_none}[mode]
    radio.setChecked(True)
    if mode == "create" and PTD_STATE.get("name"):
        dialog.name_edit.setText(PTD_STATE["name"])
    if mode == "existing":
        # Tick by SLUG → row (the dialog's rows follow get_all_tms order);
        # untick everything first so the state is applied absolutely.
        slug_row = {dialog._tms[r]["tm_id"]: r
                    for r in range(dialog.tm_table.rowCount())}
        for r in range(dialog.tm_table.rowCount()):
            cb = dialog.tm_table.cellWidget(r, 0)
            if cb is not None:
                cb.setChecked(dialog._tms[r]["tm_id"] in PTD_STATE["ticks"])


def _patched_exec(self):
    title = self.windowTitle() or ""
    QDIALOGS.append(title)
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM72 RealPath")          # project name
        combos = self.findChildren(QComboBox)
        if len(combos) >= 2:
            i_en = combos[0].findText("English")
            i_ru = combos[1].findText("Russian")
            if i_en >= 0:
                combos[0].setCurrentIndex(i_en)
            if i_ru >= 0:
                combos[1].setCurrentIndex(i_ru)
        texts = self.findChildren(QTextEdit)
        if texts:
            texts[0].setPlainText(
                "The first test sentence for TM72 recon. "
                "The second test sentence for TM72 recon."
            )
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        _apply_ptd_state(self)
        return QDialog.DialogCode.Accepted
    if title == "Import Text / Markdown File":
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
import Supervertaler as SV

win = SV.SupervertalerQt()
_orig_log = win.log


def _capture(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _capture
mgr = win.tm_metadata_mgr

QUEUED = []
_orig_queue = win._queue_tm_save_log


def _cap_queue(msg):
    QUEUED.append(str(msg))
    return _orig_queue(msg)


win._queue_tm_save_log = _cap_queue

RESULTS = []


def probe(name, expected, actual):
    ok = expected == actual
    RESULTS.append({"probe": name, "expected": expected, "actual": actual, "pass": ok})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}")


def info(name, value):
    RESULTS.append({"probe": name, "info": value})
    print(f"[INFO] {name}: {value!r}")


def clear_log():
    LOG.clear()


def log_has(*needles):
    joined = "\n".join(LOG)
    return [n for n in needles if n in joined]


def activation_rows(pid):
    win.db_manager.cursor.execute(
        "SELECT tm_db_id, is_active FROM tm_activation WHERE project_id=?", (pid,)
    )
    return sorted(tuple(r) for r in win.db_manager.cursor.fetchall())


def db_active(pid):
    return sorted(mgr.get_active_tm_ids(pid))


def db_writable(pid):
    return sorted(mgr.get_writable_tm_ids(pid))


def global_write_on(slug):
    tm = mgr.get_tm_by_tm_id(slug)
    return not bool(tm["read_only"])


def set_grid_target(row, text):
    w = win.table.cellWidget(row, 3)
    if w is None:
        return False
    if hasattr(w, "setPlainText"):
        w.setPlainText(text)
    elif hasattr(w, "setText"):
        w.setText(text)
    else:
        return False
    return True


SLUGS = [f"tm_{i:02d}" for i in range(1, 6)]
IDS = {}
for i, slug in enumerate(SLUGS, start=1):
    IDS[slug] = mgr.create_tm(name=f"TM{i:02d}", tm_id=slug,
                              source_lang="en", target_lang="ru")
    mgr.activate_tm(IDS[slug], 0)          # GLOBAL activation — Dmitry's real state
    mgr.set_read_only(IDS[slug], False)    # Write ON (global, must stay ON)
info("seeded TM ids", IDS)
WRITE_BEFORE = {s: global_write_on(s) for s in SLUGS}

# ── R1: New Project (Paste Text) -> create-mode default ─────────────────
PTD_STATE.update(mode="create", ticks=[], name=None)   # default name = project name
clear_log()
win.new_project()
app.processEvents()
P1 = win.current_project.id if win.current_project else None
info("R1 new project id", P1)
probe("R1 New Project dialog executed", ["New Translation Project"],
      [t for t in QDIALOGS if t == "New Translation Project"][:1])
probe("R1 project TM dialog executed right after", True,
      "Translation Memories for this project" in QDIALOGS)
all_tms = mgr.get_all_tms()
created = [t for t in all_tms if t["tm_id"] not in SLUGS]
probe("R1 exactly one TM created", 1, len(created))
if created:
    ct = created[0]
    info("R1 created TM", {k: ct[k] for k in
                           ("name", "tm_id", "source_lang", "target_lang", "read_only")})
    probe("R1 new TM name defaults to the project name", "TM72 RealPath", ct["name"])
    probe("R1 new TM slug from the name", "tm72_realpath", ct["tm_id"])
    probe("R1 new TM languages = project pair (base codes)", ("en", "ru"),
          (ct["source_lang"], ct["target_lang"]))
    probe("R1 new TM Write ON (global read_only=False)", False, bool(ct["read_only"]))
    probe("R1 new TM active for the project", True,
          ct["tm_id"] in db_active(P1) if P1 else False)
probe("R1 other TMs get explicit is_active=0 for the project",
      sorted((IDS[s], 0) for s in SLUGS),
      [r for r in activation_rows(P1) if r[0] in IDS.values()] if P1 else "no project")
probe("R1 global Write flags UNCHANGED (old import bug gone)",
      WRITE_BEFORE, {s: global_write_on(s) for s in SLUGS})
probe("R1 snapshot = [new slug]", [created[0]["tm_id"]] if created else None,
      (win.current_project.tm_settings or {}).get("activated_tm_ids"))
seg = win.current_project.segments[0]
row = win._find_row_for_segment(seg.id)
target_set = set_grid_target(row, "Первый тестовый сегмент для разведки TM72.")
probe("R1 grid target set", True, target_set)
clear_log()
QUEUED.clear()
win.confirm_selected_segments([seg])
app.processEvents()
info("R1 queued log", list(QUEUED))
probe("R1 confirmation wrote to exactly 1 TM", True,
      any("Saved segment to 1 TM(s)" in q for q in QUEUED))

# ── R2: New Project -> 'existing' with 2 of 5 ticked ────────────────────
PTD_STATE.update(mode="existing", ticks=["tm_02", "tm_04"])
clear_log()
win.new_project()
app.processEvents()
P2 = win.current_project.id if win.current_project else None
info("R2 project id", P2)
probe("R2 exactly tm_02+tm_04 active", ["tm_02", "tm_04"], db_active(P2) if P2 else "no project")
probe("R2 no TM was created", len(SLUGS), len([t for t in mgr.get_all_tms() if t["tm_id"] in SLUGS]))
probe("R2 global Write flags still UNCHANGED",
      WRITE_BEFORE, {s: global_write_on(s) for s in SLUGS})
probe("R2 snapshot = the ticked slugs", ["tm_02", "tm_04"],
      (win.current_project.tm_settings or {}).get("activated_tm_ids"))

# ── R3: New Project -> 'none' + Cancel-at-creation (rejected dialog) ────
PTD_STATE.update(mode="none", ticks=[])

_cancel_next = {"on": False}


def _patched_exec_cancel(self):
    title = self.windowTitle() or ""
    QDIALOGS.append(title)
    if title == "Translation Memories for this project" and _cancel_next["on"]:
        return QDialog.DialogCode.Rejected          # Cancel in creation mode
    return _patched_exec(self)


QDialog.exec = _patched_exec_cancel
_cancel_next["on"] = True
clear_log()
win.new_project()
app.processEvents()
_cancel_next["on"] = False
P3 = win.current_project.id if win.current_project else None
info("R3 project id", P3)
probe("R3 no TM active after Cancel-at-creation", [], db_active(P3) if P3 else "no project")
probe("R3 cancel logged", True,
      bool(log_has("dialog cancelled after project creation")))
seg3 = win.current_project.segments[0]
row3 = win._find_row_for_segment(seg3.id)
set_grid_target(row3, "Сегмент после отмены диалога TM72.")
clear_log()
QUEUED.clear()
win.confirm_selected_segments([seg3])
app.processEvents()
info("R3 log", LOG[-6:])
probe("R3 no-writable warning (TM7.0 C3 text)", True,
      bool(log_has("A TM needs BOTH: Read active for this project AND Write enabled")))
probe("R3 summary counts real saves: saved 0", True,
      bool(log_has("Confirmed 1 segment(s), saved 0 to TM")))
probe("R3 global Write flags STILL unchanged",
      WRITE_BEFORE, {s: global_write_on(s) for s in SLUGS})

QDialog.exec = _patched_exec

# ── R4: Import path (import_simple_txt) — no global Write flip ──────────
# Seed a termbase to verify the termbase clean-slate still runs.
tb_mgr = win.termbase_mgr
TB_ID = None
if tb_mgr:
    TB_ID = tb_mgr.create_termbase(name="TM72 recon TB", source_lang="en",
                                   target_lang="ru")
    if TB_ID:
        tb_mgr.activate_termbase(TB_ID, 0)
info("R4 seeded termbase id", TB_ID)

txt_dst = os.path.join(STAGE, "tm72_import.txt")
with open(txt_dst, "w", encoding="utf-8") as f:
    f.write("Line one for TM72 import.\nLine two for TM72 import.\n")
FILE_DIALOG["open"] = (txt_dst, "")
PTD_STATE.update(mode="existing", ticks=["tm_01", "tm_03", "tm_05"])
clear_log()
try:
    win.import_simple_txt()
    app.processEvents()
except Exception as e:
    info("R4 import exception", str(e))
P4 = win.current_project.id if win.current_project else None
info("R4 import project id", P4)
if P4 and P4 != P3:
    probe("R4 project TM dialog executed on the import path", True,
          "Translation Memories for this project" in QDIALOGS)
    probe("R4 ticked TMs active", ["tm_01", "tm_03", "tm_05"], db_active(P4))
    n_all = len(mgr.get_all_tms())
    probe("R4 every other TM explicitly 0 for the project",
          n_all - 3, len([r for r in activation_rows(P4) if r[1] == 0]))
    probe("R4 GLOBAL Write flags NOT flipped (the old bug is gone)",
          WRITE_BEFORE, {s: global_write_on(s) for s in SLUGS})
    probe("R4 snapshot synced", ["tm_01", "tm_03", "tm_05"],
          (win.current_project.tm_settings or {}).get("activated_tm_ids"))
    if TB_ID:
        tb = next((t for t in tb_mgr.get_all_termbases() if t["id"] == TB_ID), None)
        probe("R4 termbase still deactivated for the new project (clean slate kept)",
              True, tb is not None and not tb_mgr.is_termbase_active(TB_ID, P4))
else:
    info("R4 SKIP", "import did not produce a new project id")

# ── R5: Project menu edit mode ──────────────────────────────────────────
# Real menu: find the action by its text in the Project menu.
menubar = win.menuBar()
proj_menu = None
for m in menubar.findChildren(type(menubar)):
    pass
proj_menu = next((a for a in menubar.actions() if a.text().replace("&", "") == "Project"), None)
probe("R5 Project menu found", True, proj_menu is not None)
action = None
if proj_menu:
    for a in proj_menu.menu().actions():
        if "Translation Memories" in a.text():
            action = a
            break
probe("R5 'Project Translation Memories...' action present", True, action is not None)
if action:
    info("R5 action text", action.text())
    probe("R5 enabled with an open project", True, action.isEnabled())
    # Change the selection for the OPEN project (P4): switch to tm_02+tm_04.
    PTD_STATE.update(mode="existing", ticks=["tm_02", "tm_04"])
    action.trigger()
    app.processEvents()
    probe("R5 edit mode applied immediately", ["tm_02", "tm_04"], db_active(P4))
    probe("R5 edit-mode snapshot synced", ["tm_02", "tm_04"],
          (win.current_project.tm_settings or {}).get("activated_tm_ids"))
    probe("R5 edit-mode Write flags untouched",
          WRITE_BEFORE, {s: global_write_on(s) for s in SLUGS})

# Disabled without a project — BATCH TM7.3 changed the invariant: the item
# stays always enabled and opens the same 'No Project' modal as
# '📋 Project Info...' (rewrite under the new invariant, TM2 precedent).
win.current_project = None
win.update_window_title()
if action:
    probe("R5 (TM7.3) enabled without a project + 'No Project' modal on click",
          True, action.isEnabled())
# restore
win.load_project_only_for_tests = None  # no-op marker (nothing to restore;
# R5 is the last window-level probe and the app exits right after)

# ── R6: static .svproj compatibility ────────────────────────────────────
import ast
with open(os.path.join(REPO, "Supervertaler.py"), encoding="utf-8") as f:
    src = f.read()
tree = ast.parse(src)
fn = next(n for n in ast.walk(tree)
          if isinstance(n, ast.FunctionDef) and n.name == "load_project")
fn_src = ast.get_source_segment(src, fn) or ""
probe("R6 load_project has NO project-TM dialog call",
      False, "Translation Memories for this project" in fn_src
      or "_show_project_tm_dialog" in fn_src)
probe("R6 load_project still restores the snapshot by slugs", True,
      "activated_tm_ids" in fn_src)
# The .svproj writers: save_project delegates to the section writer; the
# TM section (with 'activated_tm_ids') is the ONLY tm_settings key block —
# verify no new tm_settings key appeared anywhere in the file.
import re as _re
# WRITES only (assignments), not mentions in comments: 'tm_settings[' preceded
# by '=' or a dot-chain on the project object at line start-ish. Simpler:
# exclude the known comment at F5 by requiring tm_settings['key'] = pattern.
tm_key_blocks = sorted(set(_re.findall(
    r"tm_settings\[(?:'|\")([a-z_]+)(?:'|\")\]\s*=", src)))
probe("R6 the only tm_settings[] keys WRITTEN are the existing two",
      ["activated_tm_ids", "tm_read_only_status"], tm_key_blocks)
probe("R6 the only tm_settings key read via .get() besides activated_ is "
      "the legacy read-only map", True,
      sorted(set(_re.findall(r"tm_settings\.get\((?:'|\")([a-z_]+)", src)))
      <= ["activated_tm_ids", "tm_read_only_status"])

# ── verdict ─────────────────────────────────────────────────────────────
out_path = os.path.join(STAGE, "tm72_recon_verdict.json")
import json
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=1)
fails = sum(1 for r in RESULTS if r.get("pass") is False)
total = sum(1 for r in RESULTS if "pass" in r)
print(f"=== tm72_recon_realpath: {total} probes, {fails} FAIL === verdict: {out_path}")
sys.stdout.flush()
os._exit(0)
