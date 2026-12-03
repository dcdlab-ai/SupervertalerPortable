"""BATCH U2.3 Part 1 tests — checkbox/radio marks at the theme level.

Real application stylesheet (ThemeManager.apply_theme → AppStyle proxy), real
widgets, QT_QPA_PLATFORM=windows, Light (Default) + Dark.

Checks
  * checked / partially-checked checkbox and checked radio show ink inside the
    indicator; unchecked ones do not;
  * the mark colour reaches >= 3:1 against the indicator fill (measured from
    the rendered pixels);
  * a mouse click toggles the state and the mark appears/disappears;
  * Checkmark* widgets (which paint their own mark over their own QSS) are
    byte-identical to the pre-fix baseline PNGs — the fix must not touch them;
  * the theme stylesheet no longer contains QCheckBox::indicator rules (the
    root cause of the missing glyph).

Run:
  QT_QPA_PLATFORM=windows E:\\Dev\\python-embed\\python.exe -u u23_p1_checkbox_tests.py <outdir>
Exit code 0 = all checks passed.
"""
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

OUT = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\Work_temp\SupervertalerPortable\u23\tests\p1"
os.makedirs(OUT, exist_ok=True)

REPO = os.environ.get("U23_REPO", r"E:\Dev\SupervertalerPortable")
os.environ.setdefault("QT_QPA_PLATFORM", "windows")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.path.insert(0, REPO)

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QHBoxLayout, QRadioButton, QStyleOptionButton,
    QVBoxLayout,
)

app = QApplication.instance() or QApplication(sys.argv)

from modules.theme_manager import ThemeManager


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def contrast_ratio(a, b):
    def lum(hx):
        hx = hx.lstrip("#")
        r, g, b2 = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
        return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b2)
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

from modules.styled_widgets import (
    CheckmarkCheckBox, CheckmarkRadioButton, CustomRadioButton,
    TealCheckmarkCheckBox, BlueCheckmarkCheckBox, OrangeCheckmarkCheckBox,
    PinkCheckmarkCheckBox,
)

tm = ThemeManager(Path(OUT))
text = tm.apply_theme(app)  # returns None; stylesheet lives on the app

# Pre-fix baseline hashes (u23_p1_checkbox_recon.py run before the batch fix).
BASELINE = {
    ("Light (Default)", "CM_checkmark"): "15c2e5e83c62",
    ("Light (Default)", "CM_teal"): "213740c47e7e",
    ("Light (Default)", "CM_blue"): "aa5cb644b3ae",
    ("Light (Default)", "CM_orange"): "995084838a68",
    ("Light (Default)", "CM_pink"): "0b448ed36380",
    ("Light (Default)", "CM_radio"): "dfbc1793aaf9",
    ("Light (Default)", "CM_customradio"): "164ebb902c32",
    ("Dark", "CM_checkmark"): "1fea72ad7075",
    ("Dark", "CM_teal"): "23358a94c6ca",
    ("Dark", "CM_blue"): "57dccb3848d7",
    ("Dark", "CM_orange"): "2769e8483fef",
    ("Dark", "CM_pink"): "5a1c9732a9f3",
    ("Dark", "CM_radio"): "6f8f89d75ed8",
    ("Dark", "CM_customradio"): "eb1668dc6802",
}


def indicator_rect(w):
    opt = QStyleOptionButton()
    w.initStyleOption(opt)
    sub = (w.style().SubElement.SE_RadioButtonIndicator
           if isinstance(w, QRadioButton)
           else w.style().SubElement.SE_CheckBoxIndicator)
    return w.style().subElementRect(sub, opt, w)


def analyze(img: QImage, rect, inset=2):
    """Dominant fill + the most common non-fill colour inside the indicator."""
    inner = rect.adjusted(inset, inset, -inset, -inset)
    crop = img.copy(inner).convertToFormat(QImage.Format.Format_RGB32)
    colors = [crop.pixelColor(x, y).rgb() & 0xFFFFFF
              for y in range(crop.height()) for x in range(crop.width())]
    if not colors:
        return "#ffffff", 0, None
    dominant, _ = Counter(colors).most_common(1)[0]
    dr, dg, db = (dominant >> 16) & 255, (dominant >> 8) & 255, dominant & 255

    def far(v):
        r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
        return abs(r - dr) + abs(g - dg) + abs(b - db) > 90

    ink_pixels = [v for v in colors if far(v)]
    ink = None
    if ink_pixels:
        ink = Counter(ink_pixels).most_common(1)[0][0]
    return f"#{dominant:06x}", len(ink_pixels), (f"#{ink:06x}" if ink else None)


class Panel(QDialog):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.cb_unchecked = QCheckBox("unchecked")
        self.cb_checked = QCheckBox("checked")
        self.cb_checked.setChecked(True)
        self.cb_partial = QCheckBox("partial")
        self.cb_partial.setTristate(True)
        self.cb_partial.setCheckState(Qt.CheckState.PartiallyChecked)
        self.cb_disabled = QCheckBox("disabled")
        self.cb_disabled.setChecked(True)
        self.cb_disabled.setEnabled(False)
        for w in (self.cb_unchecked, self.cb_checked, self.cb_partial, self.cb_disabled):
            row.addWidget(w)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.rb_unchecked = QRadioButton("radio off")
        self.rb_checked = QRadioButton("radio on")
        self.rb_checked.setChecked(True)
        for w in (self.rb_unchecked, self.rb_checked):
            row2.addWidget(w)
        lay.addLayout(row2)
        row3 = QHBoxLayout()
        self.cm_cb = CheckmarkCheckBox("checkmark")
        self.cm_cb.setChecked(True)
        self.cm_teal = TealCheckmarkCheckBox("teal")
        self.cm_teal.setChecked(True)
        self.cm_blue = BlueCheckmarkCheckBox("blue")
        self.cm_blue.setChecked(True)
        self.cm_orange = OrangeCheckmarkCheckBox("orange")
        self.cm_orange.setChecked(True)
        self.cm_pink = PinkCheckmarkCheckBox("pink")
        self.cm_pink.setChecked(True)
        for w in (self.cm_cb, self.cm_teal, self.cm_blue, self.cm_orange, self.cm_pink):
            row3.addWidget(w)
        lay.addLayout(row3)
        row4 = QHBoxLayout()
        self.cm_rb = CheckmarkRadioButton("cm radio")
        self.cm_rb.setChecked(True)
        self.custom_rb = CustomRadioButton("custom radio")
        self.custom_rb.setChecked(True)
        row4.addWidget(self.cm_rb)
        row4.addWidget(self.custom_rb)
        lay.addLayout(row4)

    def widgets(self):
        return {
            "cb_unchecked": self.cb_unchecked, "cb_checked": self.cb_checked,
            "cb_partial": self.cb_partial, "cb_disabled": self.cb_disabled,
            "rb_unchecked": self.rb_unchecked, "rb_checked": self.rb_checked,
            "CM_checkmark": self.cm_cb, "CM_teal": self.cm_teal,
            "CM_blue": self.cm_blue, "CM_orange": self.cm_orange,
            "CM_pink": self.cm_pink, "CM_radio": self.cm_rb,
            "CM_customradio": self.custom_rb,
        }


CM_CLASSES = {
    "CM_checkmark": CheckmarkCheckBox, "CM_teal": TealCheckmarkCheckBox,
    "CM_blue": BlueCheckmarkCheckBox, "CM_orange": OrangeCheckmarkCheckBox,
    "CM_pink": PinkCheckmarkCheckBox, "CM_radio": CheckmarkRadioButton,
    "CM_customradio": CustomRadioButton,
}


def standalone_cm_hash(cls):
    """Hash of the indicator area of a fresh widget at a fixed size.

    The Checkmark* widgets keep their own stylesheet and hand-painted mark;
    the U2.3 change must not alter them. Rendering on a fixed 160x28 canvas
    makes the left-26px crop independent of the surrounding dialog layout.
    """
    w = cls("probe")
    w.setChecked(True)  # render the mark itself, not just the empty box
    w.resize(160, 28)
    w.move(-4000, -4000)
    w.show()
    QTest.qWait(40)
    crop = w.grab().toImage().copy(0, 0, 26, 28)
    w.hide()
    w.deleteLater()
    tmp = os.path.join(OUT, f"cm_{cls.__name__}.png")
    crop.save(tmp)
    import hashlib as _h
    return _h.sha256(open(tmp, "rb").read()).hexdigest()[:12]


BASELINE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "u23_p1_checkmark_baseline.json")
BASELINE_MODE = bool(os.environ.get("U23_BASELINE_MODE"))

panel = Panel()
panel.move(-4000, -4000)
panel.show()
QTest.qWait(150)

checks = {}
report = {}
for theme_name in ("Light (Default)", "Dark"):
    tm.set_theme(theme_name)
    tm.apply_theme(app)
    QTest.qWait(100)
    panel.update()
    row = {}
    for name, w in panel.widgets().items():
        rect = indicator_rect(w)
        img = w.grab().toImage()
        png = os.path.join(OUT, f"{theme_name.replace(' ', '_').replace('(', '').replace(')', '')}__{name}.png")
        img.save(png)
        sha = hashlib.sha256(open(png, "rb").read()).hexdigest()[:12]
        is_radio = isinstance(w, QRadioButton)
        fill, ink_px, ink = analyze(img, rect, inset=3 if is_radio else 2)
        row[name] = {"fill": fill, "ink_pixels": ink_px, "ink": ink, "sha": sha}
    report[theme_name] = row

    for name in ("cb_checked", "cb_partial", "cb_disabled", "rb_checked"):
        r = row[name]
        checks[f"{theme_name}:{name}:mark_present"] = r["ink_pixels"] > 0
        if r["ink"]:
            checks[f"{theme_name}:{name}:contrast>=3"] = contrast_ratio(r["ink"], r["fill"]) >= 3.0
    for name in ("cb_unchecked", "rb_unchecked"):
        checks[f"{theme_name}:{name}:no_mark"] = row[name]["ink_pixels"] == 0


# Checkmark* widgets unchanged (standalone fixed-size indicator render)
cm_hashes = {name: standalone_cm_hash(cls) for name, cls in CM_CLASSES.items()}
if BASELINE_MODE:
    with open(os.path.join(OUT, "p1_cm_baseline.json"), "w", encoding="utf-8") as f:
        json.dump(cm_hashes, f, indent=2)
    print("BASELINE MODE hashes:", json.dumps(cm_hashes), flush=True)
else:
    with open(BASELINE_FILE, encoding="utf-8") as f:
        baseline = json.load(f)
    for name, sha in cm_hashes.items():
        checks[f"{name}:unchanged"] = sha == baseline.get(name)

# click toggles the state and the mark appears / disappears
tm.set_theme("Light (Default)")
tm.apply_theme(app)
QTest.qWait(100)
cb = panel.cb_unchecked
cb.setChecked(False)
QTest.qWait(50)
img0 = cb.grab().toImage()
QTest.mouseClick(cb, Qt.MouseButton.LeftButton)
QTest.qWait(80)
_, ink_after_click, _ = analyze(cb.grab().toImage(), indicator_rect(cb))
checks["click_marks checked"] = cb.isChecked() and ink_after_click > 0
QTest.mouseClick(cb, Qt.MouseButton.LeftButton)
QTest.qWait(80)
_, ink_after_second, _ = analyze(cb.grab().toImage(), indicator_rect(cb))
checks["click_marks unchecked"] = (not cb.isChecked()) and ink_after_second == 0

# root cause gone: no ::indicator rules in the theme stylesheet
sheet = app.styleSheet()
checks["no QSS indicator rules"] = ("QCheckBox::indicator" not in sheet
                                    and "QRadioButton::indicator" not in sheet)

if BASELINE_MODE:
    checks = {k: v for k, v in checks.items() if "unchanged" in k}
ok = all(checks.values())
with open(os.path.join(OUT, "p1_verdict.json"), "w", encoding="utf-8") as f:
    json.dump({"checks": checks, "measurements": report}, f, indent=2)
print(json.dumps(checks, indent=1), flush=True)
bad = [k for k, v in checks.items() if not v]
print(f"FAILED: {bad}" if bad else "ALL CHECKS PASSED", flush=True)
app.quit()
sys.exit(0 if ok else 1)
