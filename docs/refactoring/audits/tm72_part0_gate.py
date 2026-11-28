# BATCH TM7.2, Part 0.2 — deterministic unit gate for the Part 0 fix
# (explicit selection text colour in _ROCellEditor, commit e132058c).
#
# Scans 18 adversarial Highlight inputs with a LYING palette
# HighlightedText (#ff00ff — the 2026-11-27 environment reported one
# colour while the engine drew another); asserts that the effective
# per-widget ::selection QSS pair the fix installs satisfies >= 4.5:1
# for every input, including the incident pairs #0078d7 (-> black
# 4.668) and #006dc3 (-> white 5.282). The pre-TM7.2 code installed no
# rule and trusted the palette — its real-world failure (3.98:1) is
# documented in the tm71 run-003 suite log (2026-11-27).
#
# Run from the repo root (E:\Dev\SupervertalerPortable):
#   E:\Dev\python-embed\python.exe -u -I docs/refactoring/audits/tm72_part0_gate.py
# Exit code: 0 = PASS, 1 = FAIL.
import os, sys, re
os.environ["SUPERVERTALER_DATA_ROOT"] = (r"E:\Dev\Work_temp\SupervertalerPortable"
                                         r"\refactoring\tm72\iso")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "modules"))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPalette, QColor
from PyQt6.QtTest import QTest
from tm_manager_qt import _ROCellEditor

app = QApplication(sys.argv)

def lum(color):
    def ch(v):
        v /= 255.0
        return v/12.92 if v <= 0.03928 else ((v+0.055)/1.055)**2.4
    return (0.2126*ch(color.red()) + 0.7152*ch(color.green())
            + 0.0722*ch(color.blue()))

def contrast(c1, c2):
    l1, l2 = sorted((lum(c1), lum(c2)), reverse=True)
    return (l1+0.05)/(l2+0.05)

def qss_pair(ed):
    ss = ed.styleSheet()
    m_bg = re.search(r"background-color:\s*(#[0-9a-fA-F]{6})", ss)
    m_tx = re.search(r";\s*color:\s*(#[0-9a-fA-F]{6})", ss)
    return (m_bg.group(1) if m_bg else None, m_tx.group(1) if m_tx else None)

INPUTS = ["#0078d7", "#006dc3", "#2874a4", "#308cc6", "#2196F3", "#1976D2",
          "#e3f2fd", "#8ab4f8", "#0d47a1", "#0000ff", "#ff0000", "#00ff00",
          "#ffff00", "#808080", "#c0c0c0", "#404040", "#ffffff", "#000000"]

FAILED = []
for hexs in INPUTS:
    pal = app.palette()
    pal.setColor(pal.ColorGroup.Active, pal.ColorRole.Highlight, QColor(hexs))
    pal.setColor(pal.ColorGroup.Inactive, pal.ColorRole.Highlight, QColor(hexs))
    # HighlightedText deliberately WRONG (environment lies — must not be
    # trusted).
    pal.setColor(pal.ColorGroup.Active, pal.ColorRole.HighlightedText, QColor("#ff00ff"))
    pal.setColor(pal.ColorGroup.Inactive, pal.ColorRole.HighlightedText, QColor("#ff00ff"))
    app.setPalette(pal)

    ed = _ROCellEditor("sample text")
    ed.setPlainText("sample text")
    ed.resize(300, 60)
    ed.show()
    QTest.qWait(20)
    ed.close()

    bg_hex, tx_hex = qss_pair(ed)
    if bg_hex is None or tx_hex is None:
        FAILED.append((hexs, "no QSS rule", None, None))
        print(f"input={hexs}: NO RULE")
        continue
    c = contrast(QColor(bg_hex), QColor(tx_hex))
    if c < 4.5:
        FAILED.append((hexs, bg_hex, tx_hex, c))
    print(f"input={hexs}: rule bg={bg_hex} text={tx_hex} c={c:.3f} "
          f"{'OK' if c >= 4.5 else 'FAIL'}")

if FAILED:
    print(f"GATE: FAIL ({len(FAILED)}/{len(INPUTS)})")
    for f in FAILED:
        print("  failed:", f)
    sys.exit(1)
print(f"GATE: PASS ({len(INPUTS)}/{len(INPUTS)} inputs >= 4.5:1 with lying "
      f"palette HighlightedText)")
os._exit(0)
