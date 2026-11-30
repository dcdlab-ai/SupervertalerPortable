"""BATCH U2.0 u20_sidecar_tests — 2.17a zip-slip safe extraction +
2.17b PID-identity check before taskkill (modules/okapi_sidecar.py).

No Qt, no app, no real JVM. Offline.
"""
import io
import json
import os
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, r'E:\Dev\SupervertalerPortable')
import modules.okapi_sidecar as osc
from modules.okapi_sidecar import OkapiSidecar, OkapiSidecarError

STAGE = os.path.dirname(os.path.abspath(__file__))
PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else FAIL and "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""), flush=True)

def make_zip(stage, members):
    p = os.path.join(stage, "bundle.zip")
    with zipfile.ZipFile(p, "w") as zf:
        for name, data in members:
            zf.writestr(name, data)
    return p

def run_extract(members, tag):
    """Run _download_install_zip_bundle with a stubbed download; return
    (result, files_written_relative_to_base)."""
    base = Path(STAGE) / f"zip-{tag}"
    if base.exists():
        import shutil
        shutil.rmtree(base)
    base.mkdir(parents=True)
    target = base / "okapi-sidecar"
    sc = OkapiSidecar(sidecar_dir=str(target))
    zip_path = make_zip(STAGE, members)
    written = []

    def fake_stream(url, out_path, cb, sha):
        with open(zip_path, "rb") as src, open(out_path, "wb") as dst:
            dst.write(src.read())

    orig_stream = sc._stream_to_file
    sc._stream_to_file = fake_stream
    outside = base.parent / "EVIL-OUTSIDE.txt"
    if outside.exists():
        outside.unlink()
    try:
        ok = sc._download_install_zip_bundle("http://fake/url", target, None)
    except OkapiSidecarError as e:
        ok = f"REFUSED:{e}"
    finally:
        sc._stream_to_file = orig_stream
    for root, _dirs, files in os.walk(base.parent):
        for f in files:
            written.append(os.path.relpath(os.path.join(root, f), base.parent))
    if outside.exists():
        written.append("!!OUTSIDE-WRITTEN!!")
        outside.unlink()
    return ok, sorted(written), target

jar_bytes = b"PK-JAR-STUB"

# Z1: safe bundle extracts and jar lands in place
ok, files, target = run_extract(
    [("okapi-sidecar/okapi-sidecar.jar", jar_bytes), ("okapi-sidecar/bin/runtime.dll", b"x")], "z1")
check("Z1 safe bundle ok", ok is True, str(ok))
check("Z1 jar in place", (target / "okapi-sidecar.jar").read_bytes() == jar_bytes)
check("Z1 subdir extracted", (target / "bin" / "runtime.dll").exists())

# Z2: ../ escapes -> refused, nothing written outside
ok, files, target = run_extract(
    [("okapi-sidecar/okapi-sidecar.jar", jar_bytes), ("../EVIL-OUTSIDE.txt", b"x")], "z2")
check("Z2 ..-path refused", not ok, str(ok))
check("Z2 nothing outside", not any("EVIL" in f for f in files), str(files))

# Z3: absolute path refused
ok, files, target = run_extract(
    [("okapi-sidecar/okapi-sidecar.jar", jar_bytes), ("/EVIL-OUTSIDE.txt", b"x")], "z3")
check("Z3 absolute path refused", not ok, str(ok))
check("Z3 nothing outside", not any("EVIL" in f for f in files), str(files))

# Z4: drive-letter path refused
ok, files, target = run_extract(
    [("okapi-sidecar/okapi-sidecar.jar", jar_bytes), ("C:/EVIL-OUTSIDE.txt", b"x")], "z4")
check("Z4 drive path refused", not ok, str(ok))
check("Z4 nothing outside", not any("EVIL" in f for f in files), str(files))

# Z5: benign nested paths with ./ still extract
ok, files, target = run_extract(
    [("okapi-sidecar/okapi-sidecar.jar", jar_bytes), ("./okapi-sidecar/legal/README.txt", b"hi")], "z5")
check("Z5 ./-prefixed legal path ok", ok is True and (target / "legal" / "README.txt").exists(), str(ok))

# ── 2.17b PID identity check ────────────────────────────────────────
OUR_DIR = os.path.join(STAGE, "sc-k")
os.makedirs(OUR_DIR, exist_ok=True)
sc = OkapiSidecar(sidecar_dir=OUR_DIR)

def fake_run_factory(output):
    def fake_run(cmd, **kw):
        class R:
            stdout = output
            stderr = ""
        return R()
    return fake_run

our_cmdline = (
    "CommandLine=java.exe -jar "
    f"{os.path.join(OUR_DIR, 'okapi-sidecar.jar').lower()}\r\n"
    "Name=java.exe\r\n"
)
other_jar_cmdline = (
    "CommandLine=java.exe -jar d:\\somewhere-else\\okapi-sidecar.jar\r\n"
    "Name=java.exe\r\n"
)
notepad_cmdline = "CommandLine=notepad.exe\r\nName=notepad.exe\r\n"

orig_run = osc.subprocess.run

# K1: java + our jar + our dir -> ours
osc.subprocess.run = fake_run_factory(our_cmdline)
check("K1 our java+jar+dir", sc._pid_is_our_sidecar(4242) is True)

# K2: notepad -> not ours
osc.subprocess.run = fake_run_factory(notepad_cmdline)
check("K2 notepad refused", sc._pid_is_our_sidecar(4242) is False)

# K3: java + foreign jar -> not ours
osc.subprocess.run = fake_run_factory(other_jar_cmdline)
check("K3 foreign jar refused", sc._pid_is_our_sidecar(4242) is False)

# K4: java + our jar but other dir -> not ours
osc.subprocess.run = fake_run_factory(other_jar_cmdline.replace("somewhere-else", "our_dir_mismatch"))
check("K4 other dir refused", sc._pid_is_our_sidecar(4242) is False)

# K5: wmic failure (exception) -> not ours
def boom(cmd, **kw):
    raise OSError("wmic gone")
osc.subprocess.run = boom
check("K5 check failure is conservative", sc._pid_is_our_sidecar(4242) is False)

# K6: _stop_foreign_sidecar end-to-end — foreign PID is NOT taskkilled
osc.subprocess.run = fake_run_factory(notepad_cmdline)
sc._find_port_pid = staticmethod(lambda port: 999)
sc.is_running = lambda: False  # port freed after polite shutdown attempt
killed = []
orig_taskkill_runner = osc.subprocess.run
def spy_run(cmd, **kw):
    if "taskkill" in str(cmd):
        killed.append(cmd)
    class R:
        stdout = ""
        stderr = ""
    return R()
osc.subprocess.run = spy_run
sc._stop_foreign_sidecar()
check("K6 foreign PID not taskkilled", killed == [], str(killed))

# K7: OUR sidecar PID IS taskkilled (identity passes, port stuck)
osc.subprocess.run = fake_run_factory(our_cmdline)
sc2 = OkapiSidecar(sidecar_dir=OUR_DIR)
sc2._find_port_pid = staticmethod(lambda port: 1001)
killed2 = []
def fake_is_running():
    return not killed2  # busy until the kill happens
sc2.is_running = fake_is_running
def spy_run2(cmd, **kw):
    cmd_str = str(cmd)
    if "taskkill" in cmd_str:
        killed2.append(cmd)
        class R:
            stdout = ""
            stderr = ""
        return R()
    # wmic identity lookup during the kill path
    class R:
        stdout = our_cmdline
        stderr = ""
    return R()
osc.subprocess.run = spy_run2
sc2._stop_foreign_sidecar()
check("K7 our PID taskkilled", len(killed2) == 1 and "1001" in killed2[0], str(killed2))

osc.subprocess.run = orig_run

print(f"\n== u20_sidecar_tests: {len(PASS)} pass / {len(FAIL)} fail ==", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
sys.exit(0 if not FAIL else 1)
