"""
BATCH TM7.4.1 recon — Dmitry's failed T-TM7.4a reproduced on the TM7.4 code
through the REAL prefetch thread, in a NEW process (a "restart").

Two phases (same script, MODE env):
  MODE=setup  (main process): build the app, create a TM with a hyphen name
       ('TM3-2-1' / tm_id 'tm3_2'), one entry, a 1-segment project, activate
       the TM, save a real .svproj, print the state, exit.
  MODE=reopen (the "restart"): a NEW process on the SAME profile opens the
       .svproj through the real load_project(), waits for the prefetch worker
       to actually run, clicks the segment through the real click chain, and
       reads the 'TM Target' metadata label.

Measured on the TM7.4 code ( Dmitry's symptom expected):
  - the label shows the SLUG (tm3_2), not the name;
  - the log contains "Error fetching TMs: SQLite objects created in a thread…"
    (from tm_metadata_manager.get_all_tms via _tm_display_name called inside
    the prefetch worker thread on the main-thread sqlite connection);
  - threading.get_ident() of the helper call vs the main thread is recorded.

Run (from the repo, background):
  QT_QPA_PLATFORM=offscreen TM741_MODE=setup|reopen TM741_STAGE_DIR=<stage> \
  python -u tm741_recon_before.py
Writes tm741_recon_<mode>_verdict.json; os._exit after the verdict.
"""

import json
import os
import pathlib
import sys
import threading

MODE = os.environ.get("TM741_MODE", "setup")
STAGE = pathlib.Path(os.environ.get(
    "TM741_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\tm741\recon\run-001"))
# TM7.4.1 harness note: a "restart" is a NEW PROCESS on the SAME profile dir.
# Both modes share iso-main; only MODE=setup (re)creates it. iso-reopen name
# kept for evidence-path compatibility but unused.
ISO = STAGE / ("iso-main" if MODE == "setup" else "iso-main")
OUT = STAGE / "out"
OUT.mkdir(parents=True, exist_ok=True)

import shutil

if MODE == "setup":
    if ISO.exists():
        shutil.rmtree(ISO)
if not ISO.exists():
    for d in ('Desktop', 'Documents', 'Downloads', 'tmp'):
        (ISO / d).mkdir(parents=True, exist_ok=True)

os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

import faulthandler

faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox, QLineEdit,
                             QComboBox, QTextEdit)

app = QApplication.instance() or QApplication(sys.argv)
MAIN_TID = threading.get_ident()

QMessageBox.information = staticmethod(
    lambda *a, **k: (LOG.append("MSGBOX " + str(a[2] if len(a) >= 3 else '')),
                     QMessageBox.StandardButton.Ok)[-1] if 'LOG' in globals() else QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

_open_queue = []


def _stub_open(*a, **k):
    return (_open_queue.pop(0) if _open_queue else '', '')


import PyQt6.QtWidgets as QW

QW.QFileDialog.getOpenFileName = staticmethod(_stub_open)
QW.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))


def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM741 Recon")
        combos = [c for c in self.findChildren(QComboBox)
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
            texts[0].setPlainText("Recon sentence one for TM741.")
        return QDialog.DialogCode.Accepted
    if title == "Import Text / Markdown File":
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        return QDialog.DialogCode.Rejected
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

import Supervertaler as SV

LOG = []
print('[tm741] building window (1-2 min)...', flush=True)
win = SV.SupervertalerQt()
_orig_log = win.log


def _capture(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _capture
for _ in range(60):
    app.processEvents()
print('[tm741] window built', flush=True)

PROJ = STAGE / "tm741_recon.svproj"

RESULTS = []
FACTS = {"mode": MODE, "main_tid": MAIN_TID}


def check(name, cond, detail=None):
    RESULTS.append({"probe": name, "pass": bool(cond), "detail": repr(detail)[:400]})
    print(("PASS " if cond else "FAIL ") + name + " -> " + repr(detail)[:200], flush=True)


def info(name, value):
    FACTS[name] = str(value)[:400]
    print(f"[INFO] {name}: {value!r}", flush=True)


def pump(n=20):
    for _ in range(n):
        app.processEvents()


# ═══ MODE=setup: build TM + project + .svproj ═══════════════════════════
if MODE == "setup":
    SRC = "Recon sentence one for TM741."
    mgr = win.tm_metadata_mgr
    mgr.create_tm(name="TM3-2-1", tm_id="tm3_2", source_lang="en", target_lang="ru")
    win.db_manager.add_translation_unit(
        source=SRC, target="Разведочное предложение для ТМ741.",
        source_lang="en", target_lang="ru", tm_id="tm3_2")

    FIX = OUT / "tm741_project_fixture.txt"
    FIX.write_text(SRC + "\n", encoding="utf-8")
    _open_queue.append(str(FIX))
    win.import_simple_txt()
    pump(40)
    proj = win.current_project
    assert proj is not None, "import failed"
    for s in proj.segments:
        s.target = ""
        s.status = "untranslated"
    win._handle_target_text_debounced_by_id = lambda *a, **k: None
    if proj.id is None:
        proj.id = 1
    proj.source_lang = "en"
    proj.target_lang = "ru"
    win.initialize_tm_database()
    proj.tm_settings = {}
    meta = mgr.get_tm_by_tm_id("tm3_2")
    mgr.activate_tm(meta["id"], proj.id)
    proj.tm_settings["activated_tm_ids"] = mgr.get_active_tm_ids(proj.id)

    # real save path
    win.save_project_to_file(str(PROJ))
    pump(20)
    check("setup: .svproj written", PROJ.exists(), PROJ)
    check("setup: TM exists with hyphen name",
          (meta or {}).get("name") == "TM3-2-1", meta)
    info("setup label check", win._tm_display_name("tm3_2"))

# ═══ MODE=reopen: the "restart" — new process, real load_project ════════
else:
    check("reopen: .svproj exists from setup", PROJ.exists(), PROJ)
    win.load_project(str(PROJ))
    pump(60)
    proj = win.current_project
    check("reopen: project loaded", proj is not None,
          None if proj is None else len(proj.segments))

    if proj is not None:
        seg = proj.segments[0]
        info("reopen segment source", seg.source)
        # Force the real prefetch path: invalidate so the worker must run,
        # then wait for it to finish (the worker is a daemon threading.Thread).
        win.translation_matches_cache.clear()
        win._instant_tm_guard = None
        win._start_prefetch_worker([seg.id])
        worker = getattr(win, "prefetch_worker_thread", None)
        info("reopen prefetch thread is not main",
             worker is not None and worker.ident != MAIN_TID)
        if worker is not None:
            worker.join(timeout=30)
        pump(40)
        info("reopen prefetch done", True)

        # what did the worker put in the cache?
        entry = win.translation_matches_cache.get(seg.id)
        tm_meta_names = []
        if entry:
            for m in entry.get("TM", []):
                tm_meta_names.append(m.metadata.get("tm_name"))
        info("reopen prefetch TM metadata names", tm_meta_names)

        # real click chain: select the row (selectRow -> on_cell_selected ->
        # _show_instant_tm_match) and read the real label
        row = None
        for r in range(win.table.rowCount()):
            it = win.table.item(r, 0)
            if it is not None and it.text().isdigit():
                row = r
                break
        if row is not None:
            win.table.selectRow(row)
            pump(40)
        win._instant_tm_guard = None
        shown = bool(win._show_instant_tm_match(seg))
        pump(30)
        info("reopen instant shown", shown)
        lbl = getattr(win, "match_panel_tm_target_label", None)
        txt = lbl.text() if lbl is not None else None
        info("reopen label", txt)
        check("reopen FAIL-EXPECTED: label shows the SLUG (Dmitry's symptom)",
              txt is not None and "tm3_2" in txt and "TM3-2-1" not in txt, txt)

        # helper state after the prefetch ran (hypothesis: poisoned cache)
        cache = SV.SupervertalerQt._tm_display_name_cache
        missing = set(SV.SupervertalerQt._tm_display_name_missing)
        info("reopen name cache", cache)
        info("reopen missing set", sorted(missing))
        check("reopen FAIL-EXPECTED: worker poisoned the missing-set with tm3_2",
              "tm3_2" in missing, sorted(missing))
        check("reopen FAIL-EXPECTED: name cache is empty (worker refresh failed)",
              isinstance(cache, dict) and cache == {}, cache)

        # main-thread helper after the poisoning: still slug?
        name_after = win._tm_display_name("tm3_2")
        info("reopen main-thread helper result", name_after)
        check("reopen FAIL-EXPECTED: main-thread helper ALSO returns the slug",
              name_after == "tm3_2", name_after)

        # thread-error evidence in the captured log
        errs = [m for m in LOG if "Error fetching TMs" in m
                and "SQLite objects created in a thread" in m]
        info("reopen sqlite-thread log lines", len(errs))
        check("reopen FAIL-EXPECTED: 'Error fetching TMs: SQLite objects…' in log",
              len(errs) > 0, errs[:2])

        # 0.4: did the prefetch lose the TM match itself?
        check("reopen prefetch still carried the TM entry",
              bool(tm_meta_names), tm_meta_names)

verdict = {
    "batch": "TM7.4.1",
    "phase": "recon-before",
    "mode": MODE,
    "passed": sum(1 for r in RESULTS if r["pass"]),
    "failed": sum(1 for r in RESULTS if not r["pass"]),
    "results": RESULTS,
    "facts": FACTS,
}
outp = OUT / f"tm741_recon_{MODE}_verdict.json"
with open(outp, "w", encoding="utf-8") as f:
    json.dump(verdict, f, ensure_ascii=False, indent=1)
print("WROTE", outp, flush=True)
os._exit(0)
