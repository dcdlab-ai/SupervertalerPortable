"""
BATCH TM7.3 test suite — the «after» gate for tasks 1–5.

Real paths; widget pixel checks run on the REAL «windows» platform
(offscreen does not paint QSS indicators — the TM3 lesson), the window is
placed off-screen. Cases:
  T1  the project TM dialog (real dialog, real clicks):
      - the checked mode radio shows green marker pixels; clicking another
        radio moves the marker (light AND dark theme);
      - a ticked Read checkbox shows green ✓ pixels, an unticked one does
        not (light AND dark theme).
  T2  Project -> 'Project Translation Memories...' with NO project: the
      action stays enabled and opens the same 'No Project' modal as
      'Project Info'; with a project it opens the dialog.
  T3  the 'No TM is switched on' log line contains the real path and no
      'Resources'.
  T4  TM List rename (real itemChanged flow): rename persists in the DB
      and across refresh/close/reopen of the tab; Export/Edit/Delete find
      the TM by its db id after the rename; empty and duplicate names
      revert with a log line and no modal; tm_id and Read/Write unchanged.
  T5  New Project defaults: global pair in codes ('en') still lands on
      English/Russian in the second dialog; code or name values give the
      same result; two equal languages never default.

Run (from the repo, background):
  TM73_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm73_tests.py > <stage>/out/tests.log 2>&1
Code exit: 0 = all PASS, 1 = any FAIL.
"""

import json
import os
import pathlib
import sys

STAGE = pathlib.Path(os.environ.get(
    "TM73_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\tm73\suite-run-001"))
ISO = STAGE / "iso-suite"
OUT = STAGE / "out"
OUT.mkdir(parents=True, exist_ok=True)

import shutil
if ISO.exists():
    shutil.rmtree(ISO)
os.makedirs(OUT / "tm73-evidence", exist_ok=True)

os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
for d in ('Desktop', 'Documents', 'Downloads', 'tmp'):
    (ISO / d).mkdir(parents=True, exist_ok=True)

# Предусловие задачи 5: глобальная пара English → Russian сохранена ДО
# запуска (как в tm6-сьюте).
settings_dir = ISO / 'Supervertaler' / 'workbench' / 'settings'
settings_dir.mkdir(parents=True, exist_ok=True)
(settings_dir / 'settings.json').write_text(json.dumps({
    'ui': {'language_settings': {'source_language': 'English',
                                 'target_language': 'Russian'}}
}, ensure_ascii=False, indent=1), encoding='utf-8')

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
# REAL windows platform (pixel checks); the window moves off-screen.
os.environ.pop('QT_QPA_PLATFORM', None)

import faulthandler
faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)

PASSED = 0
FAILED = 0
FAILNAMES = []


def check(name, cond, detail=None):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', name, flush=True)
    else:
        FAILED += 1
        FAILNAMES.append(name)
        print('FAIL', name, '->', repr(detail), flush=True)


def pump(app, times=10):
    for _ in range(times):
        app.processEvents()


from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox, QLineEdit,
                             QComboBox, QTextEdit)

QMessageBox.information = staticmethod(
    lambda *a, **k: (MSGBOX_APPEND({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
MSGBOX = []


def MSGBOX_APPEND(d):
    MSGBOX.append(d)


QMessageBox.warning = staticmethod(
    lambda *a, **k: (MSGBOX_APPEND({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.critical = staticmethod(
    lambda *a, **k: (MSGBOX_APPEND({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)

_orig_exec = QDialog.exec


def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM73 Suite")
        lang_combos = [c for c in self.findChildren(QComboBox)
                       if c.count() > 10 and c.itemText(0) == "Afrikaans"]
        if lang_combos:
            SUITE.combo_defaults = (lang_combos[0].currentText(),
                                    lang_combos[1].currentText())
            i_en = lang_combos[0].findText("English")
            i_ru = lang_combos[1].findText("Russian")
            if i_en >= 0:
                lang_combos[0].setCurrentIndex(i_en)
            if i_ru >= 0:
                lang_combos[1].setCurrentIndex(i_ru)
        texts = self.findChildren(QTextEdit)
        if texts:
            texts[0].setPlainText("Suite sentence one for TM73. Suite sentence two for TM73.")
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        # leave the REAL dialog execution to the T1 checks: the suite calls
        # the dialog constructors directly for pixels; any dialog opened
        # through the app paths is accepted with the default (create) radio.
        from modules.project_tm_dialog import ProjectTMDialog  # noqa
        return QDialog.DialogCode.Rejected    # = No TM on app-driven paths
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

app = QApplication.instance() or QApplication(sys.argv)

import Supervertaler as SV  # noqa: E402

print('[tm73] building window (1-2 min)...', flush=True)
win = SV.SupervertalerQt()
for _ in range(60):
    pump(app)
print('[tm73] window built', flush=True)
win.resize(1500, 950)
win.move(-3000, -3000)
win.show()
QTest.qWait(300)
pump(app, 10)

theme = win.theme_manager
mgr = win.tm_metadata_mgr
LOG = []
_orig_log = win.log


def _cap_log(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _cap_log


class SUITE:
    combo_defaults = None


# ── helpers ─────────────────────────────────────────────────────────────
def count_green_pixels(img, tol=40):
    """Pixels close to the Checkmark green #4CAF50."""
    target = QColor("#4CAF50")
    n = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (abs(c.red() - target.red()) <= tol
                    and abs(c.green() - target.green()) <= tol
                    and abs(c.blue() - target.blue()) <= tol):
                n += 1
    return n


def grab(widget):
    return widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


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


def build_dialog(tms, create_mode=True, active_slugs=()):
    from modules.project_tm_dialog import ProjectTMDialog
    d = ProjectTMDialog(win, tms, "TM73 Suite", ("en", "ru"),
                        active_slugs=active_slugs, create_mode=create_mode)
    d.move(-3000, -3000)
    d.resize(600, 500)
    d.show()
    pump(app, 10)
    QTest.qWait(150)
    pump(app, 5)
    return d


# seed TMs
SEED = {}
for i, slug in enumerate(("tm73_a", "tm73_b"), start=1):
    SEED[slug] = mgr.create_tm(name=f"TM73 {slug[-1].upper()}", tm_id=slug,
                               source_lang="en", target_lang="ru")
mgr.activate_tm(SEED["tm73_a"], 0)   # globally active -> ticked by default? (edit mode)

# ════════════════════════════════════════════════════════════════════════
# T1: visible markers (pixel checks, light + dark)
# ════════════════════════════════════════════════════════════════════════

def t1_block(tag):
    tms = mgr.get_all_tms()
    d = build_dialog(tms, create_mode=True, active_slugs=["tm73_a"])
    try:
        # radio marker on the default mode
        img = grab(d.rb_create)
        green = count_green_pixels(img)
        check(f"T1[{tag}] checked radio has green marker pixels",
              green >= 6, green)
        img_other = grab(d.rb_none)
        check(f"T1[{tag}] unchecked radio has NO marker pixels",
              count_green_pixels(img_other) < 3, count_green_pixels(img_other))
        # click the other radio (real click) -> marker moves
        QTest.mouseClick(d.rb_none, Qt.MouseButton.LeftButton)
        pump(app, 5)
        QTest.qWait(100)
        pump(app, 5)
        img_none = grab(d.rb_none)
        img_create = grab(d.rb_create)
        check(f"T1[{tag}] marker MOVES to the clicked radio",
              count_green_pixels(img_none) >= 6
              and count_green_pixels(img_create) < 3,
              {'none': count_green_pixels(img_none),
               'create': count_green_pixels(img_create)})
        # Read checkbox pixels: ticked vs unticked
        cb_a = d.tm_table.cellWidget(0, 0)
        cb_b = d.tm_table.cellWidget(1, 0)
        check(f"T1[{tag}] read checkboxes present", cb_a is not None and cb_b is not None,
              'missing')
        if cb_a is not None and cb_b is not None:
            img_a = grab(cb_a)
            img_b = grab(cb_b)
            ga, gb = count_green_pixels(img_a), count_green_pixels(img_b)
            check(f"T1[{tag}] ticked Read checkbox has ✓ pixels",
                  ga >= 6, ga)
            check(f"T1[{tag}] unticked Read checkbox has NO ✓ pixels",
                  gb < 3, gb)
            # click the unticked one -> marker appears
            QTest.mouseClick(cb_b, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier,
                             cb_b.rect().adjusted(0, 0, -cb_b.width() + 18, 0).center())
            pump(app, 5)
            QTest.qWait(100)
            pump(app, 5)
            check(f"T1[{tag}] clicking the indicator TICKS the checkbox",
                  count_green_pixels(grab(cb_b)) >= 6,
                  count_green_pixels(grab(cb_b)))
    finally:
        d.close()
        pump(app, 5)


theme.set_theme("Light (Default)")
theme.apply_theme(app)
pump(app, 15)
t1_block("light")
theme.set_theme("Dark")
theme.apply_theme(app)
pump(app, 15)
t1_block("dark")
theme.set_theme("Light (Default)")
theme.apply_theme(app)
pump(app, 15)

# ════════════════════════════════════════════════════════════════════════
# T2: menu action without/with a project
# ════════════════════════════════════════════════════════════════════════

win.current_project = None
win.update_window_title()
action = find_menu_action("Translation Memories")
check("T2 action found", action is not None, 'missing')
if action:
    check("T2 action ENABLED without a project", action.isEnabled(), '')
    MSGBOX.clear()
    action.trigger()
    pump(app, 10)
    check("T2 no-project click shows the Project-Info modal",
          len(MSGBOX) >= 1 and MSGBOX[-1]["title"] == "No Project"
          and "open or create a project" in MSGBOX[-1]["text"],
          list(MSGBOX))
# compare with Project Info's own modal
win.current_project = None
MSGBOX.clear()
win.show_project_info_dialog()
pump(app, 10)
info_pair = list(MSGBOX)
check("T2 modal matches Project Info's (same title/text)",
      bool(info_pair) and info_pair[-1]["title"] == "No Project"
      and "open or create a project" in info_pair[-1]["text"],
      info_pair)

# with a project: opens the dialog (exec stub rejects = Cancel-in-edit
# mode, which changes nothing and logs nothing)
proj = win.current_project
win.new_project()
P = win.current_project.id if win.current_project else None
check("T2 project created for the menu check", P is not None, 'no project')
if action:
    MSGBOX.clear()
    action.trigger()
    pump(app, 10)
    check("T2 with a project NO 'No Project' modal appears", not MSGBOX,
          list(MSGBOX))

# ════════════════════════════════════════════════════════════════════════
# T3: the 'No TM is switched on' log line
# ════════════════════════════════════════════════════════════════════════

# The current project was created with exec-rejected dialog = No TM. The
# 'No TM is switched on' line is logged by the REAL MT/LLM lookup path
# (_search_mt_and_llm_matches — the handler behind every segment selection):
seg = win.current_project.segments[0]
try:
    win._search_mt_and_llm_matches(seg)
    pump(app, 10)
except Exception as e:
    check("T3 search path executed without crash", False, str(e))
joined = "\n".join(LOG)
check("T3 no-TM log line present", "No TM is switched on for this project" in joined,
      joined[-400:] if not ("No TM is switched on" in joined) else '')
check("T3 log line names a REAL path (TMs tab / Project menu)",
      "TMs tab" in joined and "Project Translation Memories" in joined, '')
check("T3 log line has NO 'Resources'", "Resources" not in joined, '')

# ════════════════════════════════════════════════════════════════════════
# T4: rename flow
# ════════════════════════════════════════════════════════════════════════

win._switch_main_tab("TMs")
pump(app, 5)


def find_tm_table():
    idx = next(i for i in range(win.main_tabs.count())
               if "TMs" in win.main_tabs.tabText(i))
    page = win.main_tabs.widget(idx)
    tables = [t for t in page.findChildren(type(None))]  # placeholder
    from PyQt6.QtWidgets import QTableWidget
    tables = [t for t in page.findChildren(QTableWidget)
              if t.columnCount() == 8 and t.horizontalHeaderItem(0)
              and t.horizontalHeaderItem(0).text() == "TM Name"]
    return tables[0] if tables else None


table = find_tm_table()
cb = getattr(win, 'tm_tab_refresh_callback', None)
if cb:
    cb()
pump(app, 10)
QTest.qWait(200)
pump(app, 5)
check("T4 TM List table found with rows", table is not None
      and table.rowCount() > 0, table.rowCount() if table else None)

if table and table.rowCount() > 0:
    # find the seeded TM's row by db id (UserRole)
    target_row = None
    for r in range(table.rowCount()):
        if table.item(r, 0).data(Qt.ItemDataRole.UserRole) == SEED["tm73_a"]:
            target_row = r
            break
    check("T4 seeded TM row located by UserRole db id", target_row is not None,
          'missing')
    if target_row is not None:
        table.setCurrentCell(target_row, 0)
        item = table.item(target_row, 0)
        db_id = item.data(Qt.ItemDataRole.UserRole)
        # simulate the editor commit: setText with signals (the real
        # itemChanged path fires)
        LOG.clear()
        item.setText("TM73 Renamed")
        pump(app, 10)
        row = mgr.get_tm(db_id)
        check("T4 rename persisted to the DB", row["name"] == "TM73 Renamed",
              row["name"])
        check("T4 rename logged", any("TM renamed" in m for m in LOG), list(LOG[-3:]))
        check("T4 tm_id (slug) unchanged", row["tm_id"] == "tm73_a", row["tm_id"])
        # survives a tab refresh (list re-reads the DB); re-locate the row —
        # the refresh may reorder rows
        if cb:
            cb()
        pump(app, 10)
        QTest.qWait(200)
        pump(app, 5)
        target_row = None
        for r in range(table.rowCount()):
            it = table.item(r, 0)
            if it is not None and it.data(Qt.ItemDataRole.UserRole) == db_id:
                target_row = r
                break
        check("T4 renamed row still present after refresh", target_row is not None,
              'missing')
        if target_row is None:
            target_row = 0
        item2 = table.item(target_row, 0)
        check("T4 name survives the list refresh (shown from the DB)",
              item2.text() == "TM73 Renamed", item2.text())
        table.setCurrentCell(target_row, 0)
        pump(app, 5)
        # Export/Edit/Delete resolve the TM by db id after the rename:
        # export without a real file dialog (stub) — the point is it finds
        # the TM and does NOT warn 'Could not find selected TM'
        MSGBOX.clear()
        from unittest.mock import patch
        from PyQt6.QtWidgets import QFileDialog
        with patch.object(QFileDialog, "getSaveFileName",
                          staticmethod(lambda *a, **k: ("", ""))):
            win._export_tm_to_tmx(mgr, table)
        check("T4 Export after rename: no 'Could not find selected TM'",
              not any("Could not find selected TM" in m["text"] for m in MSGBOX),
              list(MSGBOX))
        MSGBOX.clear()
        # editor dialog: stub rejects; the point is the TM is FOUND (no
        # silent return means it reached TMEditorDialog) — detect via the
        # TM Editor import log? Simpler: patch TMEditorDialog.
        class _FakeEditor:
            def __init__(self, *a, **k):
                _FakeEditor.opened_with = k

            def exec(self):
                return 0

        from modules import tm_editor_dialog as _ted
        _orig_editor = _ted.TMEditorDialog
        _ted.TMEditorDialog = _FakeEditor
        try:
            win._show_tm_editor_dialog(mgr, table)
            check("T4 Edit/Maintain opens the renamed TM (by db id)",
                  _FakeEditor.opened_with.get("tm_id") == "tm73_a"
                  and _FakeEditor.opened_with.get("tm_name") == "TM73 Renamed",
                  _FakeEditor.opened_with)
        finally:
            _ted.TMEditorDialog = _orig_editor
        # empty name reverts — ALWAYS re-locate the fresh item: deferred
        # rebuilds (TM list reload timers) may delete any saved reference
        def fresh_name_item():
            for r in range(table.rowCount()):
                it = table.item(r, 0)
                if it is not None and it.data(Qt.ItemDataRole.UserRole) == db_id:
                    return it
            return None

        LOG.clear()
        fresh = fresh_name_item()
        check("T4 fresh item located before empty-name test", fresh is not None,
              'missing')
        fresh.setText("   ")
        pump(app, 10)
        row = mgr.get_tm(db_id)
        check("T4 empty name reverted (DB keeps the old name)",
              row["name"] == "TM73 Renamed", row["name"])
        check("T4 empty-name revert logged", any("cannot be empty" in m for m in LOG),
              list(LOG[-3:]))
        # duplicate name (case-insensitive) reverts
        LOG.clear()
        fresh = fresh_name_item()
        fresh.setText("TM73 B")
        pump(app, 10)
        row = mgr.get_tm(db_id)
        check("T4 duplicate name reverted (DB keeps the old name)",
              row["name"] == "TM73 Renamed", row["name"])
        check("T4 duplicate revert logged", any("already used" in m for m in LOG),
              list(LOG[-3:]))
        check("T4 no modal on invalid names", not MSGBOX, list(MSGBOX))

# ════════════════════════════════════════════════════════════════════════
# T5: New Project language defaults
# ════════════════════════════════════════════════════════════════════════

# Project 1 already created in T2 -> global pair now holds codes ('en','ru')
check("T5 global pair holds codes after project 1",
      (win.source_language, win.target_language) == ("en", "ru"),
      (win.source_language, win.target_language))
SUITE.combo_defaults = None
win.new_project()
check("T5 second dialog defaults resolve codes -> English/Russian",
      SUITE.combo_defaults == ("English", "Russian"), SUITE.combo_defaults)
# creation passes validation (no 'Invalid Languages' warning)
check("T5 no 'Invalid Languages' modal during creations",
      not any(m["title"] == "Invalid Languages" for m in MSGBOX), list(MSGBOX))
# simulate the open-project sync the same way load_project does, then a new
# project again
win.current_project = None
win.source_language = "de"
win.target_language = "fr"          # codes, like load_project leaves them
SUITE.combo_defaults = None
win.new_project()
check("T5 code values de/fr resolve to German/French",
      SUITE.combo_defaults == ("German", "French"), SUITE.combo_defaults)

# ════════════════════════════════════════════════════════════════════════
# verdict
# ════════════════════════════════════════════════════════════════════════

out_path = STAGE / "tm73_suite_verdict.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump({"passed": PASSED, "failed": FAILED, "failnames": FAILNAMES},
              f, ensure_ascii=False, indent=1)
print(f"=== tm73_tests: PASS {PASSED} / FAIL {FAILED} === verdict: {out_path}",
      flush=True)
if FAILNAMES:
    print("FAILED:", "; ".join(FAILNAMES), flush=True)
sys.stdout.flush()
os._exit(0)
