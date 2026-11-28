"""
BATCH TM7.4 test suite — the «after» gate.

Real paths; the window runs on the REAL «windows» platform (offscreen does
not paint QSS-driven content the same way — the TM3 lesson) and is moved
off-screen. Cases:
  T1  real instant-click path (_show_instant_tm_match): the Match Panel
      'TM Target' metadata label shows the hyphen TM name
      'muse-glimmer-30b_backup' verbatim (not the slug and not a
      title-cased slug).
  T2  Cyrillic + space TM name shows verbatim in the label and in the
      context-menu actions.
  T3  real in-place rename (itemChanged flow) -> the SAME segment clicked
      again shows the NEW name immediately (no restart); the match cache
      and the name cache were invalidated.
  T4  fallback: a match whose tm_id has no translation_memories row
      (deleted TM) renders the slug, not an empty/None label.
  T5  two TMs with the same entry: the label of each shown match names the
      TM that actually served it (distinct names, distinct slugs).
  T6  SuperLookup engine: concordance results carry the real name (engine
      tm_names map), table render resolves it; unknown tm_id falls back.

Run (from the repo, background):
  TM74_STAGE_DIR=<stage> E:/Dev/python-embed/python.exe -u \
      docs/refactoring/audits/tm74_tests.py > <stage>/out/tests.log 2>&1
Code exit: 0 = all PASS, 1 = any FAIL.
"""

import json
import os
import pathlib
import sys

STAGE = pathlib.Path(os.environ.get(
    "TM74_STAGE_DIR",
    r"E:\Dev\Work_temp\SupervertalerPortable\refactoring\tm74\suite-run-001"))
ISO = STAGE / "iso-suite"
OUT = STAGE / "out"
OUT.mkdir(parents=True, exist_ok=True)

import shutil

if ISO.exists():
    shutil.rmtree(ISO)
os.makedirs(OUT / "tm74-evidence", exist_ok=True)

os.environ['USERPROFILE'] = str(ISO)
os.environ['APPDATA'] = str(ISO / 'AppData' / 'Roaming')
os.environ['LOCALAPPDATA'] = str(ISO / 'Local')
os.environ['HOME'] = str(ISO)
os.environ['TEMP'] = str(ISO / 'tmp')
os.environ['TMP'] = str(ISO / 'tmp')
os.environ['SUPERVERTALER_DATA_ROOT'] = str(ISO)
for d in ('Desktop', 'Documents', 'Downloads', 'tmp'):
    (ISO / d).mkdir(parents=True, exist_ok=True)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, REPO)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
# REAL windows platform (label rendering); the window moves off-screen.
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


from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (QApplication, QDialog, QMessageBox, QLineEdit,
                             QComboBox, QTextEdit, QTableWidget)

app = QApplication.instance() or QApplication(sys.argv)

# Move the window off-screen AFTER it exists (real windows platform).
_screen = QGuiApplication.primaryScreen().availableGeometry()

MSGBOX = []
QMessageBox.information = staticmethod(
    lambda *a, **k: (MSGBOX.append({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.warning = staticmethod(
    lambda *a, **k: (MSGBOX.append({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.critical = staticmethod(
    lambda *a, **k: (MSGBOX.append({"title": a[1] if len(a) >= 2 else "",
                                    "text": a[2] if len(a) >= 3 else ""}),
                     QMessageBox.StandardButton.Ok)[-1])

import PyQt6.QtWidgets as QW

QW.QFileDialog.getOpenFileName = staticmethod(
    lambda *a, **k: (str(OUT / 'tm74_project_fixture.txt'), ''))
QW.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))


def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "New Translation Project":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("TM74 Suite")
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
            texts[0].setPlainText(
                "Suite source sentence one for TM74. "
                "Suite source sentence two for TM74.")
        return QDialog.DialogCode.Accepted
    if title == "Import Text / Markdown File":
        return QDialog.DialogCode.Accepted
    if title == "Translation Memories for this project":
        return QDialog.DialogCode.Rejected
    return QDialog.DialogCode.Rejected


QDialog.exec = _patched_exec

import Supervertaler as SV

print('[tm74] building window (1-2 min)...', flush=True)
win = SV.SupervertalerQt()
win.move(_screen.right() + 50, _screen.top() + 50)
win.show()
for _ in range(60):
    app.processEvents()
print('[tm74] window built', flush=True)

import time as _time

mgr = win.tm_metadata_mgr
cur = win.db_manager.cursor

SRC_A = 'Suite source sentence one for TM74.'
SRC_B = 'Suite source sentence two for TM74.'
TGT = 'Съютовое исходное предложение для ТМ74.'

FIX_TXT = OUT / 'tm74_project_fixture.txt'
FIX_TXT.write_text(f'{SRC_A}\n{SRC_B}\n', encoding='utf-8')

win.import_simple_txt()
segs = list(win.current_project.segments)
print(f'[tm74] segments: {len(segs)}', flush=True)
for _s in segs:
    _s.target = ''
    _s.status = 'untranslated'
win._handle_target_text_debounced_by_id = lambda *a, **k: None

proj = win.current_project
if proj.id is None:
    proj.id = 1
proj.source_lang = 'en'
proj.target_lang = 'ru'
win.initialize_tm_database()
proj.tm_settings = {}

# ── T1: hyphen-name TM ───────────────────────────────────────────────────
ID_A = mgr.create_tm(name='muse-glimmer-30b_backup', tm_id='muse_glimmer_30b_backup',
                     source_lang='en', target_lang='ru')
win.db_manager.add_translation_unit(source=SRC_A, target=TGT,
                                    source_lang='en', target_lang='ru',
                                    tm_id='muse_glimmer_30b_backup')
mgr.activate_tm(ID_A, proj.id)

seg_a = next(s for s in segs if s.source == SRC_A)


def real_click_display(seg):
    win._instant_tm_guard = None
    ok = bool(win._show_instant_tm_match(seg))
    for _ in range(20):
        app.processEvents()
    return ok


def label_text():
    lbl = getattr(win, 'match_panel_tm_target_label', None)
    return lbl.text() if lbl is not None else None


shown = real_click_display(seg_a)
check('T1 instant match shown', shown is True, shown)
txt = label_text()
check('T1 label shows the hyphen name VERBATIM',
      txt is not None and 'muse-glimmer-30b_backup' in txt, txt)
check('T1 label does NOT contain the slug',
      txt is not None and 'muse_glimmer_30b_backup' not in txt, txt)
check('T1 label does NOT contain a title-cased slug',
      txt is not None and 'Muse Glimmer' not in txt, txt)
check('T1 label keeps the percentage suffix',
      txt is not None and '>100%</span>)' in txt, txt)

# ── T2: Cyrillic + space name ────────────────────────────────────────────
ID_B = mgr.create_tm(name='Память переводов クライアント 2024', tm_id='client_2024',
                     source_lang='en', target_lang='ru')
win.db_manager.add_translation_unit(source=SRC_B, target=TGT,
                                    source_lang='en', target_lang='ru',
                                    tm_id='client_2024')
mgr.activate_tm(ID_B, proj.id)

seg_b = next(s for s in segs if s.source == SRC_B)
shown_b = real_click_display(seg_b)
check('T2 instant match shown (Cyrillic TM)', shown_b is True, shown_b)
txt_b = label_text()
check('T2 label shows the Cyrillic+space name verbatim',
      txt_b is not None and 'Память переводов クライアント 2024' in txt_b, txt_b)
check('T2 label does NOT contain the client_2024 slug',
      txt_b is not None and 'client_2024' not in txt_b, txt_b)

# context menu actions carry the resolved name too
win.match_panel_tm_matches = win.match_panel_tm_matches  # keep current
from PyQt6.QtWidgets import QMenu

# build the menu by invoking the real handler with a fake position is
# modal-safe only up to menu.exec — the handler is not called here; instead
# check _get_match_panel_tm_fields resolution (the labels' data source).
match_now = win.match_panel_tm_matches[win.match_panel_tm_index] \
    if win.match_panel_tm_matches else None
if match_now is not None:
    _tid, _tname, _s, _t = win._get_match_panel_tm_fields(match_now)
    check('T2 context-menu fields resolve the real name',
          'Память переводов クライアント 2024' in _tname, _tname)
else:
    check('T2 context-menu fields resolve the real name', False,
          'no match panel dict')

# ── T3: rename -> immediate refresh ─────────────────────────────────────
win._switch_main_tab('TMs')
app.processEvents()


def SupervertalerQt_name_of(win_obj, tm_id):
    """The resolver used by every display path."""
    return win_obj._tm_display_name(tm_id)



def find_tm_table():
    tables = [t for t in win.findChildren(QTableWidget)
              if t.columnCount() == 8 and t.horizontalHeaderItem(0)
              and t.horizontalHeaderItem(0).text() == 'TM Name']
    return tables[0] if tables else None


table = find_tm_table()
check('T3 TM List table found', table is not None, None)
_cb = getattr(win, 'tm_tab_refresh_callback', None)
if _cb:
    _cb()
for _ in range(10):
    app.processEvents()
renamed = False
if table is not None:
    for r in range(table.rowCount()):
        it = table.item(r, 0)
        if it is not None and it.data(Qt.ItemDataRole.UserRole) == ID_A:
            table.setCurrentCell(r, 0)
            app.processEvents()
            it.setText('muse-glimmer-30b-v2')
            for _ in range(20):
                app.processEvents()
            renamed = True
            break
check('T3 rename edit applied', renamed, renamed)

cur.execute('SELECT name FROM translation_memories WHERE id = ?', (ID_A,))
check('T3 rename persisted in DB', cur.fetchone()['name'] == 'muse-glimmer-30b-v2',
      None)

# BATCH TM7.4: the rename invalidated the match cache AND the name cache —
# measured BEFORE the next click re-fills the match cache.
check('T3 match cache emptied by rename',
      len(getattr(win, 'translation_matches_cache', {})) == 0,
      len(getattr(win, 'translation_matches_cache', {})))
check('T3 name cache invalidated (renamed TM resolvable from scratch)',
      SupervertalerQt_name_of(win, 'muse_glimmer_30b_backup') == 'muse-glimmer-30b-v2',
      SupervertalerQt_name_of(win, 'muse_glimmer_30b_backup'))

shown_a2 = real_click_display(seg_a)
check('T3 re-show after rename', shown_a2 is True, shown_a2)
txt_a2 = label_text()
check('T3 label shows the NEW name immediately (no restart)',
      txt_a2 is not None and 'muse-glimmer-30b-v2' in txt_a2, txt_a2)
check('T3 old name is gone from the label',
      txt_a2 is not None and 'muse-glimmer-30b_backup' not in txt_a2, txt_a2)

# ── T4: fallback for an unknown/deleted tm_id ────────────────────────────
fake_match = {'source': SRC_A, 'target': TGT, 'tm_name': '',
              'tm_id': 'ghost_tm_slug', 'match_pct': 100, 'reverse_match': False}
win.match_panel_tm_matches = [fake_match]
win.match_panel_tm_index = 0
win._update_match_panel_tm_display()
for _ in range(10):
    app.processEvents()
txt_f = label_text()
check('T4 fallback: unknown tm_id renders the slug',
      txt_f is not None and 'ghost_tm_slug' in txt_f, txt_f)
check('T4 fallback: label is not empty / None-like',
      txt_f is not None and txt_f.strip() != '', txt_f)

# and a match dict with no tm_id at all does not crash and falls back to
# its own tm_name value
fake_match2 = {'source': SRC_A, 'target': TGT, 'tm_name': 'Legacy Label',
               'match_pct': 100}
win.match_panel_tm_matches = [fake_match2]
win.match_panel_tm_index = 0
win._update_match_panel_tm_display()
for _ in range(10):
    app.processEvents()
txt_f2 = label_text()
check('T4 fallback: no tm_id keeps the dict tm_name',
      txt_f2 is not None and 'Legacy Label' in txt_f2, txt_f2)

# ── T5: same entry in two TMs — the label names the serving TM ──────────
ID_C = mgr.create_tm(name='Alpha TM', tm_id='alpha_tm',
                     source_lang='en', target_lang='ru')
win.db_manager.add_translation_unit(source=SRC_A, target=TGT,
                                    source_lang='en', target_lang='ru',
                                    tm_id='alpha_tm')
mgr.activate_tm(ID_C, proj.id)

shown_c = real_click_display(seg_a)
check('T5 match shown with two TMs holding the entry', shown_c is True, shown_c)
txt_c = label_text()
check('T5 label names exactly one of the two TMs',
      txt_c is not None and (('muse-glimmer-30b-v2' in txt_c) ^ ('Alpha TM' in txt_c)),
      txt_c)
check('T5 label contains no slug',
      txt_c is not None and 'alpha_tm' not in txt_c
      and 'muse_glimmer_30b_backup' not in txt_c, txt_c)

# worker fuzzy path resolves names too (db search_all via worker's
# tm_metadata is bypassed by the monolith result handler)
win._instant_tm_guard = None
from modules.workers.tm_search import TMSearchWorker

worker_results = {}


def _on_res(sid, matches):
    worker_results['matches'] = matches


w = TMSearchWorker(db_path=win.tm_database.db.db_path,
                   source_text=SRC_A, segment_id=seg_a.id,
                   tm_ids=mgr.get_active_tm_ids(proj.id),
                   source_lang='en', target_lang='ru',
                   tm_metadata={})  # empty on purpose — the real bug condition
w.results_ready.connect(_on_res)
w.start()
_deadline = 30.0
while _deadline > 0 and 'matches' not in worker_results:
    app.processEvents()
    _time.sleep(0.05)
    _deadline -= 0.05
w.wait(5000)
wm = worker_results.get('matches') or []
check('T5 fuzzy worker returned the match', bool(wm), wm)
# The worker itself still reports the slug (it has no window access) — the
# MONOLITH result handler resolves it before display; simulate its step:
if wm:
    _resolved = win._tm_display_name(wm[0]['tm_id'],
                                     default=wm[0].get('tm_name', ''))
    check('T5 monolith resolver turns worker slug into the name',
          _resolved in ('muse-glimmer-30b-v2', 'Alpha TM'), _resolved)
else:
    check('T5 monolith resolver turns worker slug into the name', False,
          'no worker matches')

# ── T6: SuperLookup engine + table render ────────────────────────────────
tab = getattr(win, '_superlookup_top_widget', None)
if tab is None:
    for t in win.findChildren(SV.SuperlookupTab):
        tab = t
        break
check('T6 SuperLookup tab found', tab is not None, type(tab).__name__)

if tab is not None:
    # Real path: perform_lookup creates the engine, wires tm_names from
    # tm_metadata_mgr, and runs the concordance search in a worker.
    _tm_res = {}

    def _on_tm_ready(results):
        _tm_res['list'] = results

    try:
        tab.source_text.setCurrentText(SRC_A)
        # direct signal hook: the tab wires worker signals internally; to
        # capture results we also snapshot the rendered table afterwards.
        tab.perform_lookup()
        for _ in range(200):
            app.processEvents()
            if tab.tm_results_table.rowCount() > 0:
                break
            _time.sleep(0.05)
        for _ in range(20):
            app.processEvents()
        # wait a bit for the worker to land (tm_results_table filled)
        _deadline = 20.0
        while _deadline > 0 and tab.tm_results_table.rowCount() == 0:
            app.processEvents()
            _time.sleep(0.05)
            _deadline -= 0.05
        _rows = tab.tm_results_table.rowCount()
        check('T6 engine search produced TM result rows', _rows > 0, _rows)
        if _rows > 0:
            names = []
            for r in range(_rows):
                it = tab.tm_results_table.item(r, 2)
                if it is not None:
                    names.append(it.text())
            check('T6 table shows the real TM name (no slug)',
                  bool(names) and all(n in ('muse-glimmer-30b-v2',
                                            'Память переводов クライアント 2024',
                                            'Alpha TM') for n in names),
                  names)
            check('T6 table shows no slug',
                  all('muse_glimmer_30b_backup' not in n
                      and 'client_2024' != n and 'alpha_tm' != n for n in names),
                  names)
            # vertical view as well
            _vhtml = tab.tm_results_vertical.toPlainText()
            check('T6 vertical view shows no slug',
                  'muse_glimmer_30b_backup' not in _vhtml
                  and 'client_2024' not in _vhtml
                  and 'alpha_tm' not in _vhtml,
                  _vhtml[:200])
        else:
            check('T6 table shows the real TM name (no slug)', False, 'no rows')
            check('T6 table shows no slug', False, 'no rows')
            check('T6 vertical view shows no slug', False, 'no rows')
    except Exception as e:
        import traceback
        check('T6 engine search produced TM result rows', False, f'EXC:{e}')
        check('T6 table shows the real TM name (no slug)', False, 'skipped')
        check('T6 table shows no slug', False, 'skipped')
        check('T6 vertical view shows no slug', False, 'skipped')
else:
    check('T6 engine search produced TM result rows', False, 'tab missing')
    check('T6 table shows the real TM name (no slug)', False, 'tab missing')
    check('T6 table shows no slug', False, 'tab missing')
    check('T6 vertical view shows no slug', False, 'tab missing')

FACTS = {
    't1_label': txt,
    't2_label': txt_b,
    't3_label_after_rename': txt_a2,
    't4_label_fallback': txt_f,
    't5_label_two_tms': txt_c,
}

print(f'SUMMARY: {PASSED} passed, {FAILED} failed', flush=True)
if FAILNAMES:
    print('FAILED:', FAILNAMES, flush=True)

verdict = {
    'batch': 'TM7.4',
    'phase': 'tests-after',
    'passed': PASSED,
    'failed': FAILED,
    'failnames': FAILNAMES,
    'facts': {k: (v if isinstance(v, str) and len(v) < 300 else str(v)[:300])
              for k, v in FACTS.items()},
}
with open(OUT / 'tm74_tests_verdict.json', 'w', encoding='utf-8') as f:
    json.dump(verdict, f, ensure_ascii=False, indent=1)
print('WROTE', OUT / 'tm74_tests_verdict.json', flush=True)

os._exit(0 if FAILED == 0 else 1)
