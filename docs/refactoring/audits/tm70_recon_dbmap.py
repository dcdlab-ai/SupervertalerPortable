"""
BATCH TM7.0 recon (task 0.1/0.2) — TM<->project link at the DB level, no Qt.

NOTE (BATCH TM7.1): unit-level probe — it exercises the TMMetadataManager /
DatabaseManager API directly, NOT the UI. Conclusions that depend on UI wiring
(e.g. "a new project starts clean") were NOT derived from this script's
activation matrix alone; see tm71_recon_realpath.py for the real-path evidence
(the Project -> New Project dialog inherits the TM state; only the Import paths
deactivate resources).

Verifies, on an isolated profile with a real DatabaseManager:
  1. Schema: translation_memories columns (is_project_tm / read_only /
     project_id / superlookup_enabled / bridged_to_trados) and
     tm_activation (tm_db_id, project_id, is_active).
  2. create_tm() defaults: read_only=False -> a NEW TM is WRITABLE by
     default (Write checkbox ON), even though the SQL column default is 1.
  3. Flag semantics matrix for a project id P:
       - no activation record            -> not active, not writable
       - active + read_only=0            -> active + writable
       - active + read_only=1            -> active, NOT writable
       - NOT active + read_only=0        -> NOT writable (Write alone is not enough)
  4. Global (project_id=0) fallback: a TM activated ONLY globally is
     active/writable for project P; one explicit project record (even
     is_active=0) suppresses the global fallback for that TM.
  5. is_tm_active() precedence (project record wins over global).
  6. set_as_project_tm() writes is_project_tm=1 + project_id and does NOT
     change activation/writability (metadata nobody reads for behavior).
  7. delete_tm() cascades tm_activation rows (PRAGMA foreign_keys=ON).
  8. Legacy 'project'/'big_mama' slugs: translation_units rows with those
     slugs never surface through get_active_tm_ids/get_writable_tm_ids.

Run (from the repo):
  QT_QPA_PLATFORM not required.
  SUPERVERTALER_DATA_ROOT=<iso profile> E:/Dev/python-embed/python.exe \
      docs/refactoring/audits/tm70_recon_dbmap.py

Exit code 0 = all recon probes produced measurements (PASS/FAIL reported
per probe; FAILs are evidence, the script still exits 0 so numbers land).
"""

import os
import sys
import json

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

PROFILE = os.environ.get("TM70_PROFILE_DIR") or os.path.join(
    os.environ.get("TM70_STAGE_DIR", os.path.join(REPO, "..", "Work_temp", "SupervertalerPortable")),
    "tm7-dbmap-profile",
)
os.makedirs(PROFILE, exist_ok=True)
os.environ["SUPERVERTALER_DATA_ROOT"] = PROFILE

from modules.database_manager import DatabaseManager
from modules.tm_metadata_manager import TMMetadataManager

RESULTS = []


def probe(name, expected, actual):
    ok = expected == actual
    RESULTS.append({"probe": name, "expected": expected, "actual": actual, "pass": ok})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: expected={expected!r} actual={actual!r}")


def info(name, value):
    RESULTS.append({"probe": name, "info": value})
    print(f"[INFO] {name}: {value!r}")


def main():
    db_path = os.path.join(PROFILE, "Supervertaler", "supervertaler.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    db = DatabaseManager(db_path)
    db.connect()
    mgr = TMMetadataManager(db, log_callback=lambda *_: None)

    P = 424242  # synthetic project id (as Project.id: int(md5(name_created)[:8], 16))

    # ── 1. Schema ────────────────────────────────────────────────────────
    db.cursor.execute("PRAGMA table_info(translation_memories)")
    tm_cols = [r[1] for r in db.cursor.fetchall()]
    info("translation_memories columns", tm_cols)
    probe("tm col is_project_tm present", True, "is_project_tm" in tm_cols)
    probe("tm col read_only present", True, "read_only" in tm_cols)
    probe("tm col project_id present", True, "project_id" in tm_cols)
    probe("tm col superlookup_enabled present", True, "superlookup_enabled" in tm_cols)

    db.cursor.execute("PRAGMA table_info(tm_activation)")
    ta_cols = [r[1] for r in db.cursor.fetchall()]
    info("tm_activation columns", ta_cols)
    probe("tm_activation shape", ["tm_db_id", "project_id", "is_active", "activated_date"], ta_cols)

    db.cursor.execute("PRAGMA foreign_keys")
    probe("PRAGMA foreign_keys ON", 1, db.cursor.fetchone()[0])

    # ── 2. create_tm defaults ────────────────────────────────────────────
    a = mgr.create_tm(name="TM Alpha", tm_id="alpha_tm", source_lang="en", target_lang="ru")
    b = mgr.create_tm(name="TM Beta", tm_id="beta_tm", source_lang="en", target_lang="ru")
    c = mgr.create_tm(name="TM Gamma", tm_id="gamma_tm", source_lang="en", target_lang="ru")
    info("created db ids", {"alpha": a, "beta": b, "gamma": c})
    tm_a = mgr.get_tm_by_tm_id("alpha_tm")
    probe("create_tm default read_only (0 = writable)", 0, tm_a["read_only"] if isinstance(tm_a["read_only"], int) else (0 if not tm_a["read_only"] else 1))
    probe("create_tm default project_id (NULL=global)", None, tm_a["project_id"])
    probe("create_tm default is_project_tm", False, bool(tm_a["is_project_tm"]))

    # ── 3. Flag semantics matrix for project P ───────────────────────────
    probe("no records: active list", [], mgr.get_active_tm_ids(P))
    probe("no records: writable list", [], mgr.get_writable_tm_ids(P))

    mgr.activate_tm(a, P)                       # Read ON
    probe("Read ON only: active", ["alpha_tm"], mgr.get_active_tm_ids(P))
    probe("Read ON only: writable", ["alpha_tm"], mgr.get_writable_tm_ids(P))

    mgr.set_read_only(a, True)                  # Write OFF (global flag)
    probe("Read ON + Write OFF: active", ["alpha_tm"], mgr.get_active_tm_ids(P))
    probe("Read ON + Write OFF: writable", [], mgr.get_writable_tm_ids(P))

    mgr.set_read_only(a, False)                 # Write ON again
    probe("Read ON + Write ON: writable", ["alpha_tm"], mgr.get_writable_tm_ids(P))

    mgr.deactivate_tm(a, P)                     # Read OFF (explicit 0-record)
    probe("Read OFF + Write ON: active", [], mgr.get_active_tm_ids(P))
    probe("Read OFF + Write ON: writable", [], mgr.get_writable_tm_ids(P))

    # ── 4. Global fallback (project_id=0) ────────────────────────────────
    mgr.activate_tm(b, 0)                       # Beta activated GLOBALLY only
    probe("global-only Beta: active for P", ["beta_tm"], mgr.get_active_tm_ids(P))
    probe("global-only Beta: writable for P", ["beta_tm"], mgr.get_writable_tm_ids(P))

    mgr.deactivate_tm(a, P)                     # Alpha has an explicit 0-record now
    db.cursor.execute("SELECT is_active FROM tm_activation WHERE tm_db_id=? AND project_id=?", (a, P))
    row = db.cursor.fetchone()
    info("explicit 0-record for Alpha@P", tuple(row) if row is not None else None)
    probe("explicit is_active=0 record exists", (0,), tuple(row) if row is not None else None)

    # Explicit 0-record must suppress the global fallback; activate Gamma
    # globally to show a TM WITHOUT a project record still falls back.
    mgr.activate_tm(c, 0)
    probe("fallback: Alpha suppressed, Beta+Gamma global",
          ["beta_tm", "gamma_tm"], sorted(mgr.get_active_tm_ids(P)))

    mgr.set_read_only(b, True)                  # Write off for Beta globally
    probe("fallback writable: only Gamma", ["gamma_tm"], mgr.get_writable_tm_ids(P))

    # ── 5. is_tm_active precedence ───────────────────────────────────────
    probe("is_tm_active Alpha@P (0-record)", False, mgr.is_tm_active(a, P))
    probe("is_tm_active Gamma@P (global fallback)", True, mgr.is_tm_active(c, P))
    probe("is_tm_active unknown TM@P", False, mgr.is_tm_active(999999, P))
    probe("is_tm_active project_id=None", False, mgr.is_tm_active(c, None))

    # ── 6. set_as_project_tm: metadata only ──────────────────────────────
    mgr.activate_tm(a, P)                       # make Alpha readable again
    mgr.set_as_project_tm(a, P)
    ptm = mgr.get_project_tm(P)
    info("get_project_tm(P)", ptm)
    probe("project TM found by id", a, (ptm or {}).get("id"))
    probe("project TM is_project_tm", True, bool((ptm or {}).get("is_project_tm")))
    probe("project TM project_id stamped", P, (ptm or {}).get("project_id"))
    probe("set_as_project_tm does NOT change activation", ["alpha_tm", "beta_tm", "gamma_tm"],
          sorted(mgr.get_active_tm_ids(P)))
    mgr.unset_project_tm(a)
    probe("unset_project_tm clears flag", None, (mgr.get_project_tm(P) or {}).get("id"))

    # ── 7. delete cascade ────────────────────────────────────────────────
    db.cursor.execute("SELECT COUNT(*) FROM tm_activation WHERE tm_db_id=?", (b,))
    before = db.cursor.fetchone()[0]
    info("Beta activation rows before delete", before)
    probe("Beta has activation rows", True, before > 0)
    mgr.delete_tm(b, delete_entries=True)
    db.cursor.execute("SELECT COUNT(*) FROM tm_activation WHERE tm_db_id=?", (b,))
    after = db.cursor.fetchone()[0]
    probe("tm_activation rows cascaded on delete", 0, after)

    # ── 8. Legacy slugs never surface ────────────────────────────────────
    db.cursor.execute(
        "INSERT INTO translation_units (source_text, target_text, source_lang, target_lang, tm_id, source_hash)"
        " VALUES ('legacy src', 'legacy tgt', 'en', 'ru', 'project', 'legacy-hash')"
    )
    db.connection.commit()
    mgr.activate_tm(c, P)
    probe("legacy 'project' slug not in active list",
          ["alpha_tm", "gamma_tm"], sorted(mgr.get_active_tm_ids(P)))
    probe("legacy 'project' slug not in writable list",
          ["alpha_tm", "gamma_tm"], sorted(mgr.get_writable_tm_ids(P)))

    db.close() if hasattr(db, "close") else None

    out_path = os.path.join(
        os.environ.get("TM70_STAGE_DIR", PROFILE), "tm70_dbmap_verdict.json"
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, ensure_ascii=False, indent=1)
    fails = sum(1 for r in RESULTS if r.get("pass") is False)
    print(f"=== tm70_recon_dbmap: {len(RESULTS)} probes, {fails} FAIL === verdict json: {out_path}")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
