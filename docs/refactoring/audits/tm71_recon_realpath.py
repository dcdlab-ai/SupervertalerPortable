"""
BATCH TM7.1 recon (task 0.1-0.6) — REAL UI paths, isolated profile.

HISTORICAL BEFORE (pre-TM7.2): this script documents the OLD behaviour
(New Project inherits TM state, Import flips global Write off, the old
'Resources >' hint). On the current tree (TM7.2+) expect ~15/25 — the
failures are the intentionally changed behaviour; the live regression
checks live in tm71_tests.py (17/17).

Unlike TM7.0's unit-level probes (which called _deactivate_all_resources_for_new_project
DIRECTLY), this script drives the real handlers:

  S1  Project -> New Project (Paste Text) via win.new_project() with the real dialog
      (exec stub fills name/langs/text) — reproduces Dmitry's observation: the new
      project does NOT deactivate anything; all globally-activated TMs keep
      Read/Write/SuperLookup; confirming one segment writes to all of them
      ("Saved segment to 6 TM(s)").
  S2  Confirm with 0 writable TMs (Write off everywhere): warning line + hint text
      (BEFORE evidence: hint still says "Resources > Translation Memories > TM List")
      and the summary line claims "saved 1 to TM" although nothing was written
      (BEFORE evidence for fix 1.1).
  S3  "Set as Project TM" reachability: the TM list table's context menu policy is
      the Qt default — _show_tm_context_menu has no caller (dead code).
  S4  TM Editor -> Import/Export -> export "Project TM only" reproduces
      "No translation units to export" although the TM has entries (legacy key).
  S5  Match Panel rule: get_exact_match returns ONE row
      ORDER BY usage_count DESC, modified_date DESC LIMIT 1 — the shown TM is the
      most-used match, not the newest TM.
  S6  Row 'a' split: the Import path (import_docx_from_path) DOES call
      _deactivate_all_resources_for_new_project (explicit 0-rows + Write off) —
      opposite of the New Project dialog path.

Run (from the repo, background):
  QT_QPA_PLATFORM=offscreen TM71_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm71_recon_realpath.py

Writes tm71_recon_verdict.json into TM71_STAGE_DIR; os._exit(0) after the verdict.
"""

import os
import sys

STAGE = os.environ.get("TM71_STAGE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tm71-run"
)
STAGE = os.path.abspath(STAGE)
PROFILE = os.environ.get("TM71_PROFILE_DIR") or os.path.join(STAGE, "tm71-recon-profile")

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
    QApplication, QComboBox, QDialog, QFileDialog, QLineEdit, QMessageBox,
    QTableWidget, QTextEdit,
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

_EXPORT_PATH = os.path.join(STAGE, "recon_export.tmx")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (_EXPORT_PATH, ""))
FILE_DIALOG = {"open": ("", "")}
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: FILE_DIALOG["open"])

_orig_exec = QDialog.exec


def _patched_exec(self):
    title = self.windowTitle() or ""
    QDIALOGS.append(title)
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM71 RealPath")          # project name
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
                "The first test sentence for TM71 recon. "
                "The second test sentence for TM71 recon."
            )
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

# "💾 Saved segment to N TM(s)" is delivered through the queued log
# (_queue_tm_save_log + timer) — capture it synchronously.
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


SLUGS = [f"tm_{i:02d}" for i in range(1, 7)]
IDS = {}
for i, slug in enumerate(SLUGS, start=1):
    IDS[slug] = mgr.create_tm(name=f"TM{i:02d}", tm_id=slug,
                              source_lang="en", target_lang="ru")
    mgr.activate_tm(IDS[slug], 0)          # GLOBAL activation — Dmitry's real state
    mgr.set_read_only(IDS[slug], False)    # Write ON
    mgr.set_superlookup_enabled(IDS[slug], True)
info("seeded TM ids", IDS)

# ── S1: real New Project (Paste Text) ────────────────────────────────────
clear_log()
win.new_project()
app.processEvents()
P1 = win.current_project.id if win.current_project else None
info("S1 new project id", P1)
probe("S1 new_project dialog executed", ["New Translation Project"], [t for t in QDIALOGS if t == "New Translation Project"][:1])
probe("S1 project has segments", True, bool(P1 and win.current_project.segments))
probe("S1 NO tm_activation rows written for the new project", [], activation_rows(P1) if P1 else "no project")
probe("S1 all 6 TMs Read=ON via GLOBAL fallback", sorted(SLUGS), db_active(P1) if P1 else "no project")
probe("S1 all 6 TMs writable (Write ON)", sorted(SLUGS), db_writable(P1) if P1 else "no project")
probe("S1 snapshot empty (new project)", None, (win.current_project.tm_settings or {}).get("activated_tm_ids"))

seg = win.current_project.segments[0]
row = win._find_row_for_segment(seg.id)
target_set = set_grid_target(row, "Первый тестовый сегмент для разведки TM71.")
probe("S1 grid target set", True, target_set)
clear_log()
QUEUED.clear()
win.confirm_selected_segments([seg])
app.processEvents()
info("S1 log tail", LOG[-6:])
info("S1 queued log", list(QUEUED))
probe("S1 confirmation wrote to 6 TMs (Dmitry's observation)",
      True, any("Saved segment to 6 TM(s)" in q for q in QUEUED))
probe("S1 summary line", True, bool(log_has("Confirmed 1 segment(s), saved 1 to TM")))
win.db_manager.cursor.execute(
    "SELECT COUNT(*), COUNT(DISTINCT tm_id) FROM translation_units WHERE source_hash IN "
    "(SELECT source_hash FROM translation_units WHERE tm_id='tm_01' ORDER BY id DESC LIMIT 1)"
)
info("S1 rows for the confirmed source (count, distinct TM)", tuple(win.db_manager.cursor.fetchone()))

# ── S2: 0 writable TMs — misleading summary + old hint path ─────────────
for slug in SLUGS:
    mgr.set_read_only(IDS[slug], True)     # Write OFF everywhere
seg2 = win.current_project.segments[1]
row2 = win._find_row_for_segment(seg2.id)
set_grid_target(row2, "Второй тестовый сегмент для разведки TM71.")
clear_log()
win.confirm_selected_segments([seg2])
app.processEvents()
info("S2 log", LOG[-6:])
probe("S2 warning present", True,
      bool(log_has("No writable TM for this project - segment not saved to TM.")))
probe("S2 BEFORE-evidence: hint still contains old 'Resources >' path", True,
      bool(log_has("(Resources > Translation Memories > TM List)")))
probe("S2 BEFORE-evidence: summary claims saved 1 although 0 written", True,
      bool(log_has("Confirmed 1 segment(s), saved 1 to TM")))
win.db_manager.cursor.execute(
    "SELECT COUNT(*) FROM translation_units WHERE source_text LIKE 'Второй тестовый%'"
)
probe("S2 nothing was written to TM", 0, win.db_manager.cursor.fetchone()[0])

# ── S3: "Set as Project TM" reachability ─────────────────────────────────
tms_idx = next(i for i in range(win.main_tabs.count()) if "TMs" in win.main_tabs.tabText(i))
tms_page = win.main_tabs.widget(tms_idx)
tm_tables = [t for t in tms_page.findChildren(QTableWidget)
             if t.columnCount() == 8 and t.horizontalHeaderItem(0)
             and t.horizontalHeaderItem(0).text() == "TM Name"]
probe("S3 TM list table found", True, len(tm_tables) >= 1)
if tm_tables:
    pol = tm_tables[0].contextMenuPolicy()
    info("S3 TM list contextMenuPolicy", str(pol))
    probe("S3 TM list uses Qt DEFAULT context menu (no custom menu installed)",
          "ContextMenuPolicy.DefaultContextMenu", str(pol))

# ── S4: TM Editor -> Import/Export -> "Project TM only" ─────────────────
from modules.tm_editor_dialog import TMEditorDialog

MSGBOX.clear()
editor = TMEditorDialog(win, win.db_manager, _capture, tm_id="tm_01", tm_name="TM01")
em = editor._tm_manager
idx = next(i for i in range(em.export_tm_selector.count())
           if em.export_tm_selector.itemData(i) == "project")
info("S4 selector option", (em.export_tm_selector.itemText(idx),
                            em.export_tm_selector.itemData(idx)))
em.export_tm_selector.setCurrentIndex(idx)
em.export_tmx()
app.processEvents()
info("S4 message boxes", MSGBOX)
probe("S4 'Project TM only' -> 'No translation units to export' despite entries",
      True, any("No translation units to export" in m["text"] for m in MSGBOX))
win.db_manager.cursor.execute("SELECT COUNT(*) FROM translation_units WHERE tm_id='tm_01'")
probe("S4 TM01 really has entries", True, win.db_manager.cursor.fetchone()[0] > 0)
editor.close()

# ── S5: Match Panel TM choice rule (7 TMs, same source) ─────────────────
SHARED = "Shared exact source sentence for TM71."
for slug in SLUGS + ["tm_07"]:
    if slug == "tm_07":
        IDS[slug] = mgr.create_tm(name="TM07", tm_id=slug, source_lang="en", target_lang="ru")
        mgr.activate_tm(IDS[slug], 0)
        mgr.set_read_only(IDS[slug], False)
    win.db_manager.add_translation_unit(
        source=SHARED, target=f"target from {slug}",
        source_lang="en", target_lang="ru", tm_id=slug, overwrite=False)
# usage: tm_04 most used, tm_05 newest modified but usage 0
win.db_manager.cursor.execute(
    "UPDATE translation_units SET usage_count=9 WHERE source_text=? AND tm_id='tm_04'", (SHARED,))
win.db_manager.cursor.execute(
    "UPDATE translation_units SET usage_count=0, modified_date='2026-11-27T23:59:00' "
    "WHERE source_text=? AND tm_id='tm_05'", (SHARED,))
win.db_manager.connection.commit()
ALL7 = sorted(SLUGS + ["tm_07"])
m = win.db_manager.get_exact_match(SHARED, tm_ids=ALL7)
info("S5 winner", (m or {}).get("tm_id"))
probe("S5 winner = most-used TM (usage_count DESC), not the newest TM",
      "tm_04", (m or {}).get("tm_id"))
win.db_manager.cursor.execute(
    "UPDATE translation_units SET usage_count=20 WHERE source_text=? AND tm_id='tm_06'", (SHARED,))
win.db_manager.connection.commit()
m2 = win.db_manager.get_exact_match(SHARED, tm_ids=ALL7)
probe("S5 rule: bumping usage switches the shown TM", "tm_06", (m2 or {}).get("tm_id"))
# tie -> newer modified_date wins. NOTE: every successful get_exact_match()
# TOUCHES the winning row (usage_count + 1) — measured directly below.
win.db_manager.cursor.execute(
    "UPDATE translation_units SET usage_count=30, modified_date='2026-11-28T00:01:00' "
    "WHERE source_text=? AND tm_id='tm_07'", (SHARED,))
win.db_manager.connection.commit()
m3 = win.db_manager.get_exact_match(SHARED, tm_ids=ALL7)
probe("S5 rule: higher usage beats the touched tm_06 (tm_07 wins)", "tm_07", (m3 or {}).get("tm_id"))
win.db_manager.cursor.execute(
    "SELECT tm_id, usage_count FROM translation_units WHERE source_text=? ORDER BY tm_id", (SHARED,))
usage_rows = dict(tuple(r) for r in win.db_manager.cursor.fetchall())
info("S5 usage_count after 3 lookups (tm_04 touched at m, tm_06 at m2/m3)", usage_rows)
probe("S5 self-touch: tm_04 usage 9 -> 10 after being the winner once", 10, usage_rows.get("tm_04"))
probe("S5 self-touch: tm_06 usage 20 -> 21 after being the winner once", 21, usage_rows.get("tm_06"))

# ── S6: Import path DOES clean the slate (row 'a' split) ─────────────────
# import_simple_txt is the native TXT/MD import handler; DOCX import needs the
# Okapi sidecar, which is absent in this dev runtime.
txt_dst = os.path.join(STAGE, "tm71_import.txt")
with open(txt_dst, "w", encoding="utf-8") as f:
    f.write("Line one for TM71 import.\nLine two for TM71 import.\n")
for slug in SLUGS:
    mgr.set_read_only(IDS[slug], False)    # Write ON again, so the flip is visible
FILE_DIALOG["open"] = (txt_dst, "")
clear_log()
try:
    win.import_simple_txt()
    app.processEvents()
except Exception as e:
    info("S6 import exception", str(e))
P6 = win.current_project.id if win.current_project else None
info("S6 import project id", P6)
if P6 and P6 != P1:
    rows6 = activation_rows(P6)
    n_tms = len(mgr.get_all_tms())
    info("S6 TMs in DB at import time", n_tms)
    probe("S6 import path writes explicit is_active=0 rows for every TM", n_tms,
          len([r for r in rows6 if r[1] == 0]))
    probe("S6 import path flips Write OFF globally", [1] * 6,
          [1 if mgr.get_tm_by_tm_id(s)["read_only"] else 0 for s in SLUGS])
    probe("S6 import path: no TM active for the new project", [], db_active(P6))
else:
    info("S6 SKIP", "import did not produce a new project id")

# ── verdict ─────────────────────────────────────────────────────────────
out_path = os.path.join(STAGE, "tm71_recon_verdict.json")
import json
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=1)
fails = sum(1 for r in RESULTS if r.get("pass") is False)
total = sum(1 for r in RESULTS if "pass" in r)
print(f"=== tm71_recon_realpath: {total} probes, {fails} FAIL === verdict: {out_path}")
sys.stdout.flush()
os._exit(0)
