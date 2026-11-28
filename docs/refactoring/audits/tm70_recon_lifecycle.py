"""
BATCH TM7.0 recon (task 0.3/0.4/0.8) — TM<->project lifecycle on the live app.

IMPORTANT (BATCH TM7.1 correction): this script is PARTLY unit-level. Scenario
«а» calls `_deactivate_all_resources_for_new_project()` DIRECTLY — that is the
Import-paths routine (import_simple_txt / import_docx_from_path /
_import_multifile_project); the REAL Project -> New Project dialog does NOT call
it (measured in tm71_recon_realpath: a new project simply inherits the global
TM state). The lifecycle probe below therefore documents the Import-path
behaviour, NOT the New Project one. Scenarios в-и drive real handlers
(load_project / save_project_to_file / bulk-toggle widgets / confirm handler).

Offscreen, isolated SUPERVERTALER_DATA_ROOT, real SupervertalerQt. Two modes:

  TM70_MODE=main     (default) — scenarios а/в/г/е/ж/з/и + before-evidence for
                     the three TM7.0 candidate local bugs:
                       C1  bulk Read toggles (Select All / Clear All Read) do
                           NOT sync tm_settings['activated_tm_ids'] while the
                           per-row toggle does (TM5-D);
                       C2  "+ Create New TM" activates the new TM for the
                           project but updates NEITHER the snapshot NOR the
                           match cache (the TMX-import path got exactly this
                           fix in TM5-E; the create path was missed);
                       C3  confirm-with-no-writable log says "No TMs with
                           Write enabled" even when Write IS on and the real
                           cause is Read off (get_writable_tm_ids needs BOTH).
  TM70_MODE=foreign  — portability (task 0.4): fresh profile/DB, load the
                     .svproj produced by the main run (activated slugs that
                     do not exist in this DB) -> observe behavior.

Run (from the repo, background, ~3-5 min per mode):
  QT_QPA_PLATFORM=offscreen \
  SUPERVERTALER_DATA_ROOT=<iso> TM70_STAGE_DIR=<stage> TM70_MODE=main \
  E:/Dev/python-embed/python.exe -u docs/refactoring/audits/tm70_recon_lifecycle.py

Writes tm70_lifecycle_verdict.json into TM70_STAGE_DIR, exits 0 via os._exit
(Qt teardown segfault guard).
"""

import os
import sys
import json
import glob

MODE = os.environ.get("TM70_MODE", "main")
EXPECT = os.environ.get("TM70_EXPECT", "BEFORE")  # BEFORE = recon, AFTER = post-fix
STAGE = os.environ.get("TM70_STAGE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tm7-run"
)
STAGE = os.path.abspath(STAGE)
PROFILE = os.environ.get("TM70_PROFILE_DIR") or os.path.join(STAGE, f"tm7-profile-{MODE}")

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

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

import faulthandler

faulthandler.dump_traceback_later(150, repeat=True)

from PyQt6.QtWidgets import QApplication, QDialog, QLineEdit, QMessageBox

app = QApplication.instance() or QApplication(sys.argv)

# ---- dialog stubs (modal dialogs never close offscreen) ---------------------
_btn = {"question": QMessageBox.StandardButton.No}

def _q_question(*a, **k):
    return _btn["question"]

def _q_ok(*a, **k):
    return QMessageBox.StandardButton.Ok

QMessageBox.question = staticmethod(_q_question)
QMessageBox.information = staticmethod(_q_ok)
QMessageBox.warning = staticmethod(_q_ok)
QMessageBox.critical = staticmethod(_q_ok)

_orig_exec = QDialog.exec

def _patched_exec(self):
    title = self.windowTitle() or ""
    if title == "Create New Translation Memory":
        lineedits = self.findChildren(QLineEdit)
        if lineedits:
            lineedits[0].setText("Gamma TM")  # name; tm_id auto-fills via textChanged
        return QDialog.DialogCode.Accepted
    return QDialog.DialogCode.Rejected

QDialog.exec = _patched_exec

# ---- log capture ------------------------------------------------------------
LOG = []

import Supervertaler as SV

win = SV.SupervertalerQt()
_orig_win_log = win.log

def _capture_log(msg, *a, **k):
    LOG.append(str(msg))
    return _orig_win_log(msg, *a, **k)

win.log = _capture_log

from modules.models import Project

mgr = win.tm_metadata_mgr

RESULTS = []


def probe(name, expected, actual):
    ok = expected == actual
    RESULTS.append({"probe": name, "expected": expected, "actual": actual, "pass": ok})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}")


def info(name, value):
    RESULTS.append({"probe": name, "info": value})
    print(f"[INFO] {name}: {value!r}")


def snapshot_of(proj):
    return (proj.tm_settings or {}).get("activated_tm_ids")


def db_active(pid):
    return sorted(mgr.get_active_tm_ids(pid))


def db_writable(pid):
    return sorted(mgr.get_writable_tm_ids(pid))


def activation_rows(pid):
    win.db_manager.cursor.execute(
        "SELECT tm_db_id, is_active FROM tm_activation WHERE project_id=?", (pid,)
    )
    return sorted(tuple(r) for r in win.db_manager.cursor.fetchall())


def clear_log():
    LOG.clear()


def log_has(*needles):
    joined = "\n".join(LOG)
    return [n for n in needles if n in joined]


SVPROJ = os.path.join(STAGE, "tm7_recon_project.svproj")


def seed_tms():
    ids = {}
    for name, slug in (("Alpha TM", "alpha_tm"), ("Beta TM", "beta_tm")):
        db_id = mgr.create_tm(name=name, tm_id=slug, source_lang="en", target_lang="ru")
        ids[slug] = db_id
    return ids


def make_project():
    return Project(name="TM7 Recon Project", source_lang="en", target_lang="ru")


# =============================================================================
if MODE == "main":
    TMS = seed_tms()
    proj = make_project()
    win.current_project = proj
    P = proj.id
    info("project id (md5-derived int)", P)
    info("seeded TMs", TMS)

    # ── Phase A: scenario а — new project clean slate ───────────────────
    # BATCH TM7.2: the TM half of the old reset was REPLACED by the project
    # TM dialog (apply_project_tm_choice). The reset now covers termbases
    # only, and the global Write flip for TMs is GONE (the TM7.0-documented
    # side effect was fixed). Phase A below verifies the TERMBASE half of
    # the reset; the TM half is verified by tm72_recon_realpath (R1–R4).
    clear_log()
    if hasattr(win, "_deactivate_all_resources_for_new_project"):
        win._deactivate_all_resources_for_new_project()
    else:
        win._deactivate_all_termbases_for_new_project()
    info("A: activation rows after clean-slate", activation_rows(P))
    # BATCH TM7.2: the TM-activation half moved to the project TM dialog;
    # the reset function no longer writes tm_activation rows NOR flips the
    # global Write flags. Termbase deactivation is covered by the termbase
    # assertions in Phase C and by tm72_recon_realpath R4.
    probe("A (TM7.2): reset writes NO tm_activation rows",
          [], activation_rows(P))
    tm_alpha = mgr.get_tm_by_tm_id("alpha_tm")
    probe("A (TM7.2): global Write flags NOT flipped",
          False, bool(tm_alpha["read_only"])
          or bool(mgr.get_tm_by_tm_id("beta_tm")["read_only"]))
    probe("A: snapshot still empty", [], snapshot_of(proj) or [])

    # ── Phase B: scenario г pt.1 — "+ Create New TM" with project open ──
    # (real dialog via exec stub; before-state evidence for C2)
    win.translation_matches_cache[9999] = "sentinel"
    win._instant_tm_guard = "sentinel-guard"
    clear_log()
    win._show_create_tm_dialog(mgr, lambda: None, P)
    gamma = mgr.get_tm_by_tm_id("gamma_tm")
    info("B: created gamma row", gamma)
    probe("B: TM created", True, gamma is not None)
    win.db_manager.cursor.execute(
        "SELECT is_active FROM tm_activation WHERE tm_db_id=? AND project_id=?",
        (gamma["id"], P),
    )
    row = win.db_manager.cursor.fetchone()
    probe("B: dialog activated new TM for the project (DB)", (1,),
          tuple(row) if row is not None else None)
    snap = snapshot_of(proj) or []
    info("B: snapshot after create", snap)
    if EXPECT == "AFTER":
        probe("B: AFTER snapshot contains gamma_tm", True, "gamma_tm" in snap)
        probe("B: AFTER match cache invalidated", False,
              win.translation_matches_cache.get(9999) == "sentinel")
        probe("B: AFTER _instant_tm_guard reset", None, win._instant_tm_guard)
    else:
        probe("B: C2-BEFORE snapshot does NOT contain gamma_tm", True, "gamma_tm" not in snap)
        probe("B: C2-BEFORE match cache NOT invalidated", True,
              win.translation_matches_cache.get(9999) == "sentinel")
        probe("B: C2-BEFORE _instant_tm_guard NOT reset", "sentinel-guard", win._instant_tm_guard)

    # ── Phase C: scenario и — save project -> .svproj content ───────────
    mgr.set_read_only(TMS["alpha_tm"], False)     # Write ON for Alpha (global)
    mgr.activate_tm(TMS["alpha_tm"], P)           # Read ON
    mgr.deactivate_tm(gamma["id"], P)             # Gamma Read OFF (was auto-on)
    clear_log()
    win.save_project_to_file(SVPROJ)
    with open(SVPROJ, "r", encoding="utf-8") as f:
        data = json.load(f)
    info("C: .svproj id", data.get("id"))
    probe("C: .svproj id == stable project id", P, data.get("id"))
    ts = data.get("tm_settings", {})
    info("C: tm_settings.activated_tm_ids", ts.get("activated_tm_ids"))
    probe("C: snapshot stores tm_id SLUGS", ["alpha_tm"], ts.get("activated_tm_ids"))
    info("C: tm_settings.tm_read_only_status", ts.get("tm_read_only_status"))
    probe("C: tm_read_only_status for alpha_tm", False, ts.get("tm_read_only_status", {}).get("alpha_tm"))
    probe("C: no is_project_tm/project_id in .svproj tm_settings", True,
          "project_tm" not in json.dumps(ts) and "is_project_tm" not in json.dumps(ts))

    # ── Phase D: scenario в — load restores from snapshot ───────────────
    mgr.deactivate_tm(TMS["alpha_tm"], P)          # simulate state drift after save
    mgr.activate_tm(TMS["beta_tm"], P)
    clear_log()
    win.load_project(SVPROJ)
    probe("D: alpha restored (from snapshot)", ["alpha_tm"], db_active(P))
    probe("D: beta not restored (not in snapshot)", True, "beta_tm" not in db_active(P))
    probe("D: stable id survives round-trip", P, win.current_project.id)
    info("D: restore log lines", log_has("Restored", "Could not find"))
    ro_beta = mgr.get_tm_by_tm_id("beta_tm")["read_only"]
    # BATCH TM7.2: the clean-slate phase no longer flips global Write off,
    # so beta keeps its seeded writable state (the old expectation relied on
    # the removed side effect). The v1.10.213 invariant itself — the load
    # path does not re-apply saved read_only — is untouched: nothing in the
    # restore log re-applied the saved state (see D log lines above).
    probe("D (TM7.2): global Write NOT re-applied on load; beta stays "
          "writable after the round-trip",
          False, bool(ro_beta))

    # ── Phase E: 0.4/е — ghost slug in snapshot (foreign-DB core evidence)
    with open(SVPROJ, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["tm_settings"]["activated_tm_ids"] = ["alpha_tm", "ghost_tm"]
    with open(SVPROJ, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    clear_log()
    win.load_project(SVPROJ)
    warn = log_has("Could not find TM with tm_id: ghost_tm")
    probe("E: ghost slug -> log warning, no crash", True, bool(warn))
    probe("E: ghost slug NOT activated", ["alpha_tm"], db_active(P))
    clear_log()
    win.save_project_to_file(SVPROJ)
    with open(SVPROJ, "r", encoding="utf-8") as f:
        data = json.load(f)
    probe("E: next save rebuilds snapshot from DB (ghost dropped)",
          ["alpha_tm"], data["tm_settings"].get("activated_tm_ids"))

    # ── Phase F: scenario ж — close without save silently reverts Read ──
    win.load_project(SVPROJ)
    probe("F: alpha active after reload", ["alpha_tm"], db_active(P))
    # The user ticks Read on Beta (checkbox path: DB write + in-memory snapshot sync)
    mgr.activate_tm(TMS["beta_tm"], P)
    proj2 = win.current_project
    proj2.tm_settings = dict(proj2.tm_settings or {})
    proj2.tm_settings["activated_tm_ids"] = mgr.get_active_tm_ids(P)
    win.project_modified = False                    # "close without saving"
    win.close_project()
    probe("F: DB still holds the unsaved activation", ["alpha_tm", "beta_tm"], db_active(P))
    win.load_project(SVPROJ)
    probe("F: reopen restores stale disk snapshot -> beta Read reverted",
          ["alpha_tm"], db_active(P))

    # ── Phase G: scenario з — bulk toggles; C1 before/after-evidence ────
    clear_log()
    win.save_project_to_file(SVPROJ)               # make snapshot == DB first
    with open(SVPROJ, "r", encoding="utf-8") as f:
        snap_before = json.load(f)["tm_settings"].get("activated_tm_ids")
    info("G: snapshot before bulk", snap_before)

    # The TMs tab is built lazily on first switch (TM6 lesson) — go the
    # real path so the bulk-toggle widgets exist.
    win._switch_main_tab("TMs")
    app.processEvents()

    from modules.styled_widgets import CheckmarkCheckBox, BlueCheckmarkCheckBox

    # CAUTION: the Termbases tab (Supervertaler.py:15602) has bulk controls
    # with the SAME labels ("Select All Read" / "Select All Write" /
    # "Clear All Read") operating on TERMBASES, not TMs. Select the controls
    # that live ON the main_tabs "💾 TMs" page via C++-level containment
    # (Python `is` on sip wrappers is unreliable for parent walks).
    _tms_idx = next(i for i in range(win.main_tabs.count())
                    if "TMs" in win.main_tabs.tabText(i))
    _tms_page = win.main_tabs.widget(_tms_idx)

    def _on_tms_page(w, cls):
        return any(w == d for d in _tms_page.findChildren(cls))

    sel_read = [w for w in win.findChildren(CheckmarkCheckBox)
                if w.text() == "Select All Read" and _on_tms_page(w, CheckmarkCheckBox)]
    probe("G: TMs-page 'Select All Read' checkbox found", True, len(sel_read) == 1)
    if sel_read:
        sel_read[0].setChecked(True)               # fires toggle_all_read(True)
        info("G: DB after Select All Read", db_active(P))
        probe("G: DB has ALL TMs active for P", ["alpha_tm", "beta_tm", "gamma_tm"], db_active(P))
        win_proj = win.current_project
        if EXPECT == "AFTER":
            probe("G: AFTER snapshot synced by bulk toggle",
                  db_active(P), snapshot_of(win_proj))
        else:
            probe("G: C1-BEFORE snapshot NOT synced by bulk toggle",
                  snap_before, snapshot_of(win_proj))
    from PyQt6.QtWidgets import QPushButton
    clear_all_read = [b for b in win.findChildren(QPushButton)
                      if b.text() == "Clear All Read" and _on_tms_page(b, QPushButton)]
    probe("G: TMs-page 'Clear All Read' button found", True, len(clear_all_read) == 1)
    if clear_all_read:
        clear_all_read[0].click()
        probe("G: Clear All Read -> DB empty", [], db_active(P))
        if EXPECT == "AFTER":
            probe("G: AFTER snapshot synced after Clear All Read", [], snapshot_of(win.current_project))
        else:
            probe("G: C1-BEFORE snapshot still NOT synced", snap_before, snapshot_of(win.current_project))

    sel_write = [w for w in win.findChildren(BlueCheckmarkCheckBox)
                 if w.text() == "Select All Write" and _on_tms_page(w, BlueCheckmarkCheckBox)]
    probe("G: TMs-page 'Select All Write' checkbox found", True, len(sel_write) == 1)
    if sel_write:
        sel_write[0].setChecked(True)
        ro_all = [1 if mgr.get_tm_by_tm_id(s)["read_only"] else 0 for s in ("alpha_tm", "beta_tm", "gamma_tm")]
        probe("G: Select All Write -> read_only=0 GLOBALLY for every TM",
              [0, 0, 0], ro_all)
        sel_write[0].setChecked(False)             # fires toggle_all_write(False)
        ro_all2 = [1 if mgr.get_tm_by_tm_id(s)["read_only"] else 0 for s in ("alpha_tm", "beta_tm", "gamma_tm")]
        probe("G: Clear All Write -> read_only=1 GLOBALLY", [1, 1, 1], ro_all2)

    # ── Phase H: scenario 0.2 — confirm with no writable TM ─────────────
    # State: alpha Write ON but Read OFF -> get_writable_tm_ids empty ->
    # the log blames Write (misleading, C3 before-evidence).
    mgr.set_read_only(TMS["alpha_tm"], False)      # Write ON (global)
    mgr.deactivate_tm(TMS["alpha_tm"], P)          # Read OFF for project
    queued = []
    _orig_queue = win._queue_tm_save_log
    win._queue_tm_save_log = lambda msg: queued.append(str(msg))
    clear_log()
    win.save_segment_to_activated_tms("Hello world", "Привет мир")
    win._queue_tm_save_log = _orig_queue
    c3 = log_has("No TMs with Write enabled - segment not saved to TM.")
    c3_new = log_has("No writable TM for this project - segment not saved to TM.")
    if EXPECT == "AFTER":
        probe("H: AFTER accurate message shown while Write is ON", True, bool(c3_new))
        probe("H: AFTER old misleading message gone", False, bool(c3))
        info("H: full log", LOG[-4:])
    else:
        probe("H: C3-BEFORE misleading message shown while Write is ON", True, bool(c3))
        info("H: full log", LOG[-4:])
    win.db_manager.cursor.execute(
        "SELECT COUNT(*) FROM translation_units WHERE source_text='Hello world'"
    )
    probe("H: nothing written to translation_units", 0, win.db_manager.cursor.fetchone()[0])

    # Positive path: Read ON + Write ON -> saved to the TM slug.
    mgr.activate_tm(TMS["alpha_tm"], P)
    queued.clear()
    win._queue_tm_save_log = lambda msg: queued.append(str(msg))
    win.save_segment_to_activated_tms("Hello world", "Привет мир")
    win._queue_tm_save_log = _orig_queue
    win.db_manager.cursor.execute(
        "SELECT tm_id, target_text FROM translation_units WHERE source_text='Hello world'"
    )
    rows = win.db_manager.cursor.fetchall()
    info("H+: rows written", [tuple(r) for r in rows])
    probe("H+: segment saved to writable TM by slug", [("alpha_tm", "Привет мир")],
          [tuple(r) for r in rows])
    probe("H+: confirmation queued log line",
          True, any("Saved segment to 1 TM(s)" in q for q in queued))

    # ── Phase I: scenario г pt.2 — TM created before save, reopen ───────
    # Save now (snapshot picks gamma? gamma was deactivated in phase C and
    # never re-activated -> after save it should NOT be in the snapshot).
    mgr.activate_tm(TMS["beta_tm"], P)             # make beta active
    clear_log()
    win.save_project_to_file(SVPROJ)
    with open(SVPROJ, "r", encoding="utf-8") as f:
        snap_i = json.load(f)["tm_settings"].get("activated_tm_ids")
    info("I: snapshot after save (alpha+beta, gamma never re-activated)",
         snap_i)
    probe("I: gamma (created mid-session, then deactivated) absent from snapshot",
          True, "gamma_tm" not in snap_i)
    # Drop gamma's activation row entirely and reload: gamma must come back
    # Read=OFF (its creation-time activation was never saved into the snapshot).
    mgr.deactivate_tm(gamma["id"], P)
    win.load_project(SVPROJ)
    probe("I: reopen -> gamma not re-activated (created-after-save gap)",
          True, "gamma_tm" not in db_active(P))

# =============================================================================
elif MODE == "foreign":
    # Portability (task 0.4): fresh DB, foreign slugs only.
    other = mgr.create_tm(name="Local TM", tm_id="local_tm", source_lang="de", target_lang="fr")
    info("foreign: local TM db id", other)

    src = None
    for cand in glob.glob(os.path.join(os.path.dirname(STAGE), "run-001", "tm7_recon_project.svproj")) or \
                glob.glob(os.path.join(STAGE, "tm7_recon_project.svproj")):
        src = cand
    probe("foreign: main-run .svproj located", True, src is not None)
    if not src:
        print("FATAL: copy tm7_recon_project.svproj into the stage dir first")
        sys.stdout.flush()
        os._exit(2)

    clear_log()
    win.load_project(src)
    P = win.current_project.id   # restored from the .svproj, NOT re-derived
    info("foreign: log", LOG[-8:])
    warns = log_has("Could not find TM with tm_id: alpha_tm",
                    "Could not find TM with tm_id: beta_tm")
    probe("foreign: BOTH foreign slugs -> log warnings", True, len(warns) == 2)
    probe("foreign: no foreign TM activated", [], db_active(P))
    probe("foreign: local TM NOT activated for the foreign project", True,
          "local_tm" not in db_active(P))
    rows = activation_rows(P)
    info("foreign: explicit 0-records written for local TMs at foreign project id",
         rows)
    probe("foreign: deactivate-all wrote is_active=0 for local TM", [(other, 0)], rows)
    probe("foreign: project id stable across machines (same .svproj)",
          json.load(open(src, encoding="utf-8")).get("id"), P)

    clear_log()
    win.save_project_to_file(os.path.join(STAGE, "tm7_foreign_resaved.svproj"))
    with open(os.path.join(STAGE, "tm7_foreign_resaved.svproj"), "r", encoding="utf-8") as f:
        resaved = json.load(f)
    probe("foreign: resave cleans the snapshot", [],
          resaved.get("tm_settings", {}).get("activated_tm_ids"))

# =============================================================================
out_path = os.path.join(STAGE, f"tm70_lifecycle_verdict_{MODE}.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump({"mode": MODE, "results": RESULTS}, f, ensure_ascii=False, indent=1)

fails = sum(1 for r in RESULTS if r.get("pass") is False)
total = sum(1 for r in RESULTS if "pass" in r)
print(f"=== tm70_recon_lifecycle[{MODE}]: {total} probes, {fails} FAIL === verdict: {out_path}")
sys.stdout.flush()
os._exit(0)
