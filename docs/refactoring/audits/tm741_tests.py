"""
BATCH TM7.4.1 test suite — the «after» gate.

Real paths, REAL prefetch worker thread, isolated profile, fresh process.
Cases:
  S1  setup-in-suite: TM 'TM3-2-1' (tm_id tm3_2), a 1-segment project, real
      .svproj save (evidence for the restart case).
  S2  WORKER-FIRST ordering (the TM7.4 bug shape): clear caches, run the REAL
      prefetch worker (_start_prefetch_worker), THEN let the main thread
      render: the prefetch metadata carries the NAME (snapshot read, no DB),
      no 'Error fetching TMs: SQLite objects…' anywhere in the log, and the
      main-thread helper returns the name even though the worker ran first.
  S3  helper called from a WORKER thread first, then main — no exception, no
      poisoned missing-set, main sees the name (prompt T-case).
  S4  helper from a worker on an UNKNOWN id -> slug, no missing-poisoning;
      after the TM appears (create_tm + main-thread snapshot rebuild) the
      main thread shows the NAME.
  S5  rename (real itemChanged flow) -> prefetch metadata carries the NEW
      name immediately (snapshot was rebuilt on the main thread in
      on_tm_name_changed); match cache invalidated.
  S6  Match Panel render is the authority: a cached match dict with the slug
      in metadata still renders the NAME (main-thread resolve).
  S7  SuperLookup worker path: perform_lookup (engine map built on the main
      thread) — results carry names, no sqlite-thread errors.

Run (from the repo, background):
  TM741_STAGE_DIR=<stage> python -u tm741_tests.py > <stage>/out/tests.log 2>&1
Code exit: 0 = all PASS, 1 = any FAIL. os._exit after the verdict.
"""

import json
import os
import pathlib
import sys
import threading

STAGE = pathlib.Path(os.environ.get(
    "TM741_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\tm741\suite-run-001"))
ISO = STAGE / "iso-suite"
OUT = STAGE / "out"
OUT.mkdir(parents=True, exist_ok=True)

import shutil

if ISO.exists():
    shutil.rmtree(ISO)
os.makedirs(OUT / "tm741-evidence", exist_ok=True)

os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ.pop('QT_QPA_PLATFORM', None)  # REAL windows platform

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)

import faulthandler

faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox, QLineEdit,
                             QComboBox, QTextEdit, QTableWidget)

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
        print('FAIL', name, '->', repr(detail)[:300], flush=True)


app = QApplication.instance() or QApplication(sys.argv)
MAIN_TID = threading.get_ident()
_screen = QGuiApplication.primaryScreen().availableGeometry()

MSGBOX = []
QMessageBox.information = staticmethod(
    lambda *a, **k: (MSGBOX.append(str(a[2] if len(a) >= 3 else '')),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.critical = staticmethod(
    lambda *a, **k: (MSGBOX.append(str(a[2] if len(a) >= 3 else '')),
                     QMessageBox.StandardButton.Ok)[-1])

import PyQt6.QtWidgets as QW

QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QW.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))


def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM741 Suite")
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
            texts[0].setPlainText("Suite source sentence for TM741.")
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
win.move(_screen.right() + 50, _screen.top() + 50)
win.show()
_orig_log = win.log


def _capture(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_log(msg, *a, **k)


win.log = _capture
# TM4 lesson: db_manager.log and mgr.log were captured at construction —
# rebind the MANAGER's log too so the sqlite-thread error cannot hide.
_mgrlog_orig = win.tm_metadata_mgr.log
win.tm_metadata_mgr.log = lambda m, *a, **k: (
    LOG.append("[mgr] " + str(m)), _mgrlog_orig(m, *a, **k))[1]

for _ in range(60):
    app.processEvents()
print('[tm741] window built', flush=True)

SRC = 'Suite source sentence for TM741.'
TGT = 'Съютовое предложение для ТМ741.'
mgr = win.tm_metadata_mgr
cur = win.db_manager.cursor

FIX = OUT / 'tm741_suite_fixture.txt'
FIX.write_text(SRC + '\n', encoding='utf-8')

# ═══ S1: TM + project + real .svproj save ═══════════════════════════════
mgr.create_tm(name='TM3-2-1', tm_id='tm3_2', source_lang='en', target_lang='ru')
win.db_manager.add_translation_unit(source=SRC, target=TGT,
                                    source_lang='en', target_lang='ru',
                                    tm_id='tm3_2')
_open_q = []
QW.QFileDialog.getOpenFileName = staticmethod(
    lambda *a, **k: (_open_q.pop(0) if _open_q else '', ''))


def import_fixture():
    _open_q.append(str(FIX))
    win.import_simple_txt()
    for _ in range(60):
        app.processEvents()


import_fixture()
proj = win.current_project
check('S1 project imported', proj is not None,
      None if proj is None else len(proj.segments))
if proj is None:
    print('FATAL: no project; aborting', flush=True)
    os._exit(1)
for s in proj.segments:
    s.target = ''
    s.status = 'untranslated'
win._handle_target_text_debounced_by_id = lambda *a, **k: None
if proj.id is None:
    proj.id = 1
proj.source_lang = 'en'
proj.target_lang = 'ru'
win.initialize_tm_database()
proj.tm_settings = {}
meta = mgr.get_tm_by_tm_id('tm3_2')
mgr.activate_tm(meta['id'], proj.id)
proj.tm_settings['activated_tm_ids'] = mgr.get_active_tm_ids(proj.id)
check('S1 TM activated', proj.tm_settings['activated_tm_ids'] == ['tm3_2'],
      proj.tm_settings)

PROJ = STAGE / 'tm741_suite.svproj'
win.save_project_to_file(str(PROJ))
for _ in range(20):
    app.processEvents()
check('S1 .svproj saved', PROJ.exists(), PROJ)

seg = proj.segments[0]

# build the snapshot BEFORE the worker (as load_project now does)
win._invalidate_tm_display_names()


def prefetch_and_wait(seg_obj):
    """Run the REAL prefetch worker and wait for it to finish."""
    win.translation_matches_cache.clear()
    win._instant_tm_guard = None
    win._start_prefetch_worker([seg_obj.id])
    w = getattr(win, 'prefetch_worker_thread', None)
    tid = w.ident if w is not None else None
    if w is not None:
        w.join(timeout=30)
    for _ in range(40):
        app.processEvents()
    return tid


def sql_errors():
    return [m for m in LOG if 'Error fetching TMs' in m]


def label_text():
    lbl = getattr(win, 'match_panel_tm_target_label', None)
    return lbl.text() if lbl is not None else None


# ═══ S2: worker-first ordering through the REAL prefetch ════════════════
tid = prefetch_and_wait(seg)
check('S2 prefetch ran in a non-main thread',
      tid is not None and tid != MAIN_TID, {'worker': tid, 'main': MAIN_TID})
entry = win.translation_matches_cache.get(seg.id) or {}
tm_names = [m.metadata.get('tm_name') for m in entry.get('TM', [])]
check('S2 prefetch metadata carries the NAME (snapshot read, no DB)',
      tm_names == ['TM3-2-1'], tm_names)
check('S2 no "Error fetching TMs" in the log (incl. mgr channel)',
      len(sql_errors()) == 0, sql_errors()[:2])
name_main = win._tm_display_name('tm3_2')
check('S2 main-thread helper returns the name after the worker ran first',
      name_main == 'TM3-2-1', name_main)

# real click -> real label
win._instant_tm_guard = None
win._show_instant_tm_match(seg)
for _ in range(30):
    app.processEvents()
txt = label_text()
check('S2 label shows the NAME', txt is not None and 'TM3-2-1' in txt
      and 'tm3_2' not in txt, txt)

# ═══ S3: worker-first helper call, then main ════════════════════════════
# The snapshot stays as the app keeps it (built at startup / rebuild points) —
# a worker with no snapshot at all is S4's case (unknown id -> slug fallback).
win._invalidate_tm_display_names()
SV.SupervertalerQt._tm_display_name_missing.clear()
S3 = {}


def worker_call():
    try:
        S3['worker_result'] = win._tm_display_name('tm3_2', allow_refresh=False)
        S3['worker_exc'] = None
    except Exception as e:
        S3['worker_result'] = None
        S3['worker_exc'] = f'{type(e).__name__}: {e}'


t = threading.Thread(target=worker_call)
t.start()
t.join()
check('S3 worker helper call: no exception',
      S3.get('worker_exc') is None, S3.get('worker_exc'))
check('S3 worker helper returns the name from the snapshot',
      S3.get('worker_result') == 'TM3-2-1', S3.get('worker_result'))
check('S3 missing-set NOT poisoned by the worker call',
      'tm3_2' not in SV.SupervertalerQt._tm_display_name_missing,
      sorted(SV.SupervertalerQt._tm_display_name_missing))
S3['main_result'] = win._tm_display_name('tm3_2')
check('S3 main-thread helper after the worker-first call: the name',
      S3['main_result'] == 'TM3-2-1', S3['main_result'])

# ═══ S4: unknown id in a worker -> slug, no poison; then TM appears ═════
SV.SupervertalerQt._tm_display_name_cache = None
SV.SupervertalerQt._tm_display_name_missing.clear()
win._invalidate_tm_display_names()  # snapshot without ghost yet
S4 = {}


def worker_unknown():
    try:
        S4['worker_result'] = win._tm_display_name('ghost_slug',
                                                   allow_refresh=False)
    except Exception as e:
        S4['worker_result'] = f'EXC:{type(e).__name__}: {e}'


t = threading.Thread(target=worker_unknown)
t.start()
t.join()
check('S4 worker on unknown id -> slug (no exception)',
      S4.get('worker_result') == 'ghost_slug', S4.get('worker_result'))
check('S4 unknown id NOT added to missing by the worker',
      'ghost_slug' not in SV.SupervertalerQt._tm_display_name_missing,
      sorted(SV.SupervertalerQt._tm_display_name_missing))
# TM appears (creation through the manager), main thread rebuilds the snapshot
mgr.create_tm(name='Ghost Named TM', tm_id='ghost_slug',
              source_lang='en', target_lang='ru')
win._invalidate_tm_display_names()  # what "+ Create New TM" now does
S4['main_after'] = win._tm_display_name('ghost_slug')
check('S4 after creation the main thread shows the NAME',
      S4['main_after'] == 'Ghost Named TM', S4['main_after'])
check('S4 still no sqlite-thread errors', len(sql_errors()) == 0,
      sql_errors()[:2])

# ═══ S5: rename -> prefetch carries the NEW name immediately ════════════
win._switch_main_tab('TMs')
app.processEvents()


def find_tm_table():
    tables = [t for t in win.findChildren(QTableWidget)
              if t.columnCount() == 8 and t.horizontalHeaderItem(0)
              and t.horizontalHeaderItem(0).text() == 'TM Name']
    return tables[0] if tables else None


table = find_tm_table()
check('S5 TM List table found', table is not None, None)
_cb = getattr(win, 'tm_tab_refresh_callback', None)
if _cb:
    _cb()
for _ in range(10):
    app.processEvents()
renamed = False
if table is not None:
    for r in range(table.rowCount()):
        it = table.item(r, 0)
        if it is not None and it.data(Qt.ItemDataRole.UserRole) == meta['id']:
            table.setCurrentCell(r, 0)
            app.processEvents()
            it.setText('TM3-2-2-renamed')
            for _ in range(20):
                app.processEvents()
            renamed = True
            break
check('S5 rename applied', renamed, renamed)
cur.execute('SELECT name FROM translation_memories WHERE id = ?', (meta['id'],))
check('S5 rename persisted in DB',
      cur.fetchone()['name'] == 'TM3-2-2-renamed', None)
check('S5 match cache invalidated by rename',
      len(getattr(win, 'translation_matches_cache', {})) == 0,
      len(getattr(win, 'translation_matches_cache', {})))
tid2 = prefetch_and_wait(seg)
entry2 = win.translation_matches_cache.get(seg.id) or {}
tm_names2 = [m.metadata.get('tm_name') for m in entry2.get('TM', [])]
check('S5 prefetch after rename carries the NEW name',
      tm_names2 == ['TM3-2-2-renamed'], tm_names2)
check('S5 still no sqlite-thread errors after rename+prefetch',
      len(sql_errors()) == 0, sql_errors()[:2])

# ═══ S6: render authority over a slug-carrying cached dict ══════════════
fake = {'source': SRC, 'target': TGT, 'tm_name': 'tm3_2',
        'tm_id': 'tm3_2', 'match_pct': 100, 'reverse_match': False}
win.match_panel_tm_matches = [fake]
win.match_panel_tm_index = 0
win._update_match_panel_tm_display()
for _ in range(10):
    app.processEvents()
txt6 = label_text()
check('S6 render replaces the slug in cached metadata with the NAME',
      txt6 is not None and 'TM3-2-2-renamed' in txt6 and 'tm3_2' not in txt6,
      txt6)

# ═══ S7: SuperLookup real search — names, no errors ═════════════════════
tab = getattr(win, '_superlookup_top_widget', None)
if tab is None:
    for t in win.findChildren(SV.SuperlookupTab):
        tab = t
        break
check('S7 SuperLookup tab found', tab is not None, type(tab).__name__)
if tab is not None:
    try:
        tab.source_text.setCurrentText(SRC)
        tab.perform_lookup()
        deadline = 20.0
        while deadline > 0 and tab.tm_results_table.rowCount() == 0:
            app.processEvents()
            import time as _time
            _time.sleep(0.05)
            deadline -= 0.05
        rows = tab.tm_results_table.rowCount()
        check('S7 SuperLookup produced TM rows', rows > 0, rows)
        names7 = []
        for r in range(rows):
            it = tab.tm_results_table.item(r, 2)
            if it is not None:
                names7.append(it.text())
        check('S7 SuperLookup shows the NAME (no slug)',
              bool(names7) and all(n == 'TM3-2-2-renamed' for n in names7),
              names7)
    except Exception as e:
        check('S7 SuperLookup produced TM rows', False, f'EXC:{e}')
        check('S7 SuperLookup shows the NAME (no slug)', False, 'skipped')
check('S7 no sqlite-thread errors in the whole suite',
      len(sql_errors()) == 0, sql_errors()[:3])

# ═══ restart evidence saved for the report (svproj + db live in ISO) ═══
FACTS = {
    's2_names': tm_names,
    's3': S3,
    's4': S4,
    's5_names_after_rename': tm_names2,
    's6_label': txt6,
    'sql_errors': sql_errors(),
    'svproj': str(PROJ),
    'iso': str(ISO),
}

print(f'SUMMARY: {PASSED} passed, {FAILED} failed', flush=True)
if FAILNAMES:
    print('FAILED:', FAILNAMES, flush=True)

verdict = {
    'batch': 'TM7.4.1',
    'phase': 'tests-after',
    'passed': PASSED,
    'failed': FAILED,
    'failnames': FAILNAMES,
    'facts': {k: (v if isinstance(v, str) and len(v) < 300 else str(v)[:300])
              for k, v in FACTS.items()},
}
with open(OUT / 'tm741_tests_verdict.json', 'w', encoding='utf-8') as f:
    json.dump(verdict, f, ensure_ascii=False, indent=1)
print('WROTE', OUT / 'tm741_tests_verdict.json', flush=True)

os._exit(0 if FAILED == 0 else 1)
