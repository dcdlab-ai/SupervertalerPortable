"""BATCH U2.3 Part 1 recon — QCheckBox/QRadioButton indicator marks per theme.

Builds the real application stylesheet via ThemeManager.apply_theme() (the
same call SupervertalerQt.__init__ makes) and renders plain QCheckBox /
QRadioButton widgets in every state, in the Light (Default) and Dark themes.

For each state it reports the dominant colour inside the indicator and the
number of interior pixels that differ from it — a checkmark/dot shows up as
a large non-fill pixel count, a "fill only" bug as ~0.

Also renders the project's Checkmark* widgets, whose PNGs are compared
byte-wise before/after the batch fix (they must not change).

Run (repo cwd):
  QT_QPA_PLATFORM=windows E:\\Dev\\python-embed\\python.exe -u u23_p1_checkbox_recon.py <outdir>
"""
import hashlib
import os
import sys
from collections import Counter

OUT = sys.argv[1] if len(sys.argv) > 1 else r"E:\Dev\Work_temp\SupervertalerPortable\u23\recon\p1"
os.makedirs(OUT, exist_ok=True)

REPO = os.environ.get("U23_REPO", r"E:\Dev\SupervertalerPortable")
os.environ.setdefault("QT_QPA_PLATFORM", "windows")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.path.insert(0, REPO)

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel, QRadioButton,
    QStyleOptionButton, QVBoxLayout, QWidget,
)

app = QApplication.instance() or QApplication(sys.argv)

from modules.theme_manager import ThemeManager
from modules.styled_widgets import (
    CheckmarkCheckBox, CheckmarkRadioButton, CustomRadioButton,
    TealCheckmarkCheckBox, BlueCheckmarkCheckBox, OrangeCheckmarkCheckBox,
    PinkCheckmarkCheckBox,
)

tm = ThemeManager(__import__("pathlib").Path(OUT))


def interior_colors(img: QImage, rect):
    """Most common colour + count of pixels far from it inside the crop."""
    crop = img.copy(rect)
    c = crop.convertToFormat(QImage.Format.Format_RGB32)
    colors = []
    for y in range(c.height()):
        for x in range(c.width()):
            colors.append(c.pixelColor(x, y).rgb() & 0xFFFFFF)
    if not colors:
        return "—", 0
    dominant, dom_n = Counter(colors).most_common(1)[0]
    dr, dg, db = (dominant >> 16) & 255, (dominant >> 8) & 255, dominant & 255
    far = 0
    for v in colors:
        r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
        if abs(r - dr) + abs(g - dg) + abs(b - db) > 90:
            far += 1
    return f"#{dominant:06x}", far


def srgb_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(hexcolor):
    r = int(hexcolor[1:3], 16); g = int(hexcolor[3:5], 16); b = int(hexcolor[5:7], 16)
    return 0.2126 * srgb_lin(r) + 0.7152 * srgb_lin(g) + 0.0722 * srgb_lin(b)


def contrast(a, b):
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def indicator_rect(w):
    opt = QStyleOptionButton()
    if isinstance(w, QRadioButton):
        w.initStyleOption(opt)
        sub = w.style().SubElement.SE_RadioButtonIndicator
    else:
        w.initStyleOption(opt)
        sub = w.style().SubElement.SE_CheckBoxIndicator
    return w.style().subElementRect(sub, opt, w)


class Panel(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("u23 p1")
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        row = QHBoxLayout()
        self.cb_unchecked = QCheckBox("unchecked")
        self.cb_checked = QCheckBox("checked"); self.cb_checked.setChecked(True)
        self.cb_partial = QCheckBox("partial"); self.cb_partial.setTristate(True)
        self.cb_partial.setCheckState(Qt.CheckState.PartiallyChecked)
        self.cb_disabled = QCheckBox("disabled"); self.cb_disabled.setChecked(True)
        self.cb_disabled.setEnabled(False)
        for w in (self.cb_unchecked, self.cb_checked, self.cb_partial, self.cb_disabled):
            row.addWidget(w)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        self.rb_unchecked = QRadioButton("radio off")
        self.rb_checked = QRadioButton("radio on"); self.rb_checked.setChecked(True)
        self.rb_disabled = QRadioButton("radio disabled"); self.rb_disabled.setChecked(True)
        self.rb_disabled.setEnabled(False)
        for w in (self.rb_unchecked, self.rb_checked, self.rb_disabled):
            row2.addWidget(w)
        lay.addLayout(row2)

        row3 = QHBoxLayout()
        self.cm_cb = CheckmarkCheckBox("checkmark"); self.cm_cb.setChecked(True)
        self.cm_teal = TealCheckmarkCheckBox("teal"); self.cm_teal.setChecked(True)
        self.cm_blue = BlueCheckmarkCheckBox("blue"); self.cm_blue.setChecked(True)
        self.cm_orange = OrangeCheckmarkCheckBox("orange"); self.cm_orange.setChecked(True)
        self.cm_pink = PinkCheckmarkCheckBox("pink"); self.cm_pink.setChecked(True)
        lay.addLayout(row3)

        row4 = QHBoxLayout()
        self.cm_rb = CheckmarkRadioButton("cm radio"); self.cm_rb.setChecked(True)
        self.custom_rb = CustomRadioButton("custom radio"); self.custom_rb.setChecked(True)
        row4.addWidget(self.cm_rb); row4.addWidget(self.custom_rb)
        lay.addLayout(row4)

        lay.addWidget(QLabel("u23 p1 probe"))

    def names(self):
        return [
            ("cb_unchecked", self.cb_unchecked), ("cb_checked", self.cb_checked),
            ("cb_partial", self.cb_partial), ("cb_disabled", self.cb_disabled),
            ("rb_unchecked", self.rb_unchecked), ("rb_checked", self.rb_checked),
            ("rb_disabled", self.rb_disabled),
            ("CM_checkmark", self.cm_cb), ("CM_teal", self.cm_teal),
            ("CM_blue", self.cm_blue), ("CM_orange", self.cm_orange),
            ("CM_pink", self.cm_pink), ("CM_radio", self.cm_rb),
            ("CM_customradio", self.custom_rb),
        ]


panel = Panel()
panel.move(-4000, -4000)
panel.show()
for _ in range(20):
    app.processEvents()

report = []
for theme_name in ("Light (Default)", "Dark"):
    tm.set_theme(theme_name)
    tm.apply_theme(app)
    for _ in range(10):
        app.processEvents()
    panel.update(); panel.repaint()
    for _ in range(5):
        app.processEvents()
    theme = tm.current_theme
    print(f"\n=== theme {theme_name}: window_bg={theme.window_bg} base={theme.base} "
          f"highlight={theme.highlight} ===", flush=True)
    for name, w in panel.names():
        rect = indicator_rect(w)
        img = w.grab().toImage()
        dom, far = interior_colors(img, rect)
        png = os.path.join(OUT, f"{theme_name.replace(' ', '_').replace('(', '').replace(')', '')}__{name}.png")
        img.save(png)
        sha = hashlib.sha256(open(png, "rb").read()).hexdigest()[:12]
        ratio = contrast(dom, theme.window_bg) if dom.startswith("#") else 0.0
        print(f"{name:14s} ind=({rect.x()},{rect.y()},{rect.width()}x{rect.height()}) "
              f"dominant={dom} nonfill={far:4d} contrast_vs_bg={ratio:.2f} png={sha}", flush=True)
        report.append((theme_name, name, dom, far, round(ratio, 2), sha))

with open(os.path.join(OUT, "verdict.txt"), "w", encoding="utf-8") as f:
    for row in report:
        f.write(" | ".join(str(x) for x in row) + "\n")

app.quit()
os._exit(0)
