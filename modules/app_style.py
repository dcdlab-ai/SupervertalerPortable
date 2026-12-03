"""Application-level style for Supervertaler (BATCH U2.3).

Why this module exists
----------------------
The theme stylesheet (modules/theme_manager.py) used to style
``QCheckBox::indicator`` / ``QRadioButton::indicator`` with a border and a
``:checked`` background colour but no image. As soon as a stylesheet touches
the indicator sub-control, Qt's QStyleSheetStyle takes over the indicator
rendering and the native checkmark glyph is gone: every plain QCheckBox /
QRadioButton in the app showed only a filled or empty box, with no ✓ and no
radio dot (reported again in U2.2 / T-U22a). Per-widget workarounds
(CheckmarkCheckBox, CheckmarkRadioButton) cover most of the UI, but each new
plain widget re-introduced the bug.

This module fixes it once, at the application level:

* the theme no longer emits ``::indicator`` rules (see apply_theme);
* an AppStyle(QProxyStyle) draws PE_IndicatorCheckBox / PE_IndicatorRadioButton
  itself — box/circle + a hand-painted ✓ / dot / dash, in colours taken from
  the active Theme, for enabled / checked / partially-checked / disabled and
  hover states. Nothing is read from disk: the marks are painted, so the
  portable build needs no icon files.

The same proxy keeps the two behaviours that used to live in a local class in
Supervertaler.main(): focus rectangles are suppressed and tab bars are
left-aligned (SH_TabBar_Alignment), both CSS-independent.

Checkmark* widgets keep their own per-widget stylesheet and pixel-painted mark;
QStyleSheetStyle handles those before this proxy is reached, so their look does
not change (verified byte-wise before/after in u23_p1_checkbox_tests.py).
"""

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QProxyStyle, QStyle

# Kept alive for the application's lifetime: QProxyStyle owns its base style.
_INSTANCE = None


def _srgb_linear(channel: int) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    """WCAG relative luminance of '#rrggbb' (0..1)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (0.2126 * _srgb_linear(r) + 0.7152 * _srgb_linear(g)
            + 0.0722 * _srgb_linear(b))


def contrast_ratio(a: str, b: str) -> float:
    """WCAG contrast ratio between two '#rrggbb' colours."""
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _blend(a: str, b: str, t: float) -> str:
    """Linear blend of two '#rrggbb' colours, t=0 -> a, t=1 -> b."""
    ah, bh = a.lstrip("#"), b.lstrip("#")
    out = []
    for i in (0, 2, 4):
        ca, cb = int(ah[i:i + 2], 16), int(bh[i:i + 2], 16)
        out.append(int(round(ca + (cb - ca) * t)))
    return "#{:02x}{:02x}{:02x}".format(*out)


def ink_for(fill: str) -> str:
    """Mark colour with >= 3:1 contrast against the indicator fill."""
    white, ink = "#ffffff", "#1a1a1a"
    return white if contrast_ratio(white, fill) >= contrast_ratio(ink, fill) else ink


class AppStyle(QProxyStyle):
    """Proxy style that paints checkbox/radio indicators from the Theme."""

    def __init__(self, base_style=None):
        super().__init__(base_style)
        self._theme = None

    # ------------------------------------------------------------------
    # Theme plumbing
    # ------------------------------------------------------------------
    def set_theme(self, theme) -> None:
        self._theme = theme

    def _colors(self, option):
        t = self._theme
        if t is not None:
            return {
                "base": t.base, "border": t.border, "highlight": t.highlight,
                "window": t.window_bg, "text_disabled": t.text_disabled,
            }
        pal = option.palette
        return {
            "base": pal.base().color().name(),
            "border": pal.mid().color().name(),
            "highlight": pal.highlight().color().name(),
            "window": pal.window().color().name(),
            "text_disabled": pal.mid().color().name(),
        }

    # ------------------------------------------------------------------
    # Style hooks
    # ------------------------------------------------------------------
    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PrimitiveElement.PE_FrameFocusRect:
            return  # no dotted focus rectangles anywhere (pre-U2.3 behaviour)
        if element == QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            self._draw_indicator(option, painter, radio=False)
            return
        if element == QStyle.PrimitiveElement.PE_IndicatorRadioButton:
            self._draw_indicator(option, painter, radio=True)
            return
        super().drawPrimitive(element, option, painter, widget)

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_TabBar_Alignment:
            return int(Qt.AlignmentFlag.AlignLeft)
        return super().styleHint(hint, option, widget, returnData)

    # ------------------------------------------------------------------
    # Indicator painting
    # ------------------------------------------------------------------
    def _draw_indicator(self, option, painter: QPainter, radio: bool) -> None:
        c = self._colors(option)
        state = option.state
        enabled = bool(state & QStyle.StateFlag.State_Enabled)
        checked = bool(state & QStyle.StateFlag.State_On)
        partial = bool(state & QStyle.StateFlag.State_NoChange)
        hover = bool(state & QStyle.StateFlag.State_MouseOver)

        fill = c["base"]
        border = c["highlight"] if hover else c["border"]
        if checked or partial:
            fill = c["highlight"] if enabled else _blend(c["highlight"], c["window"], 0.55)
            border = fill

        ink = self._mark_ink(fill, enabled, c["text_disabled"])

        rect = QRectF(option.rect).adjusted(0.5, 0.5, -0.5, -0.5)
        if rect.width() < 4 or rect.height() < 4:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(border), 1.0))
        painter.setBrush(QColor(fill))

        if radio:
            painter.drawEllipse(rect)
            if checked:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(ink))
                d = min(rect.width(), rect.height()) * 0.52
                painter.drawEllipse(rect.center(), d / 2, d / 2)
        else:
            radius = 3.0 if rect.width() >= 12 else 2.0
            painter.drawRoundedRect(rect, radius, radius)
            if checked:
                self._draw_checkmark(painter, rect, ink)
            elif partial:
                # Partially checked -> crisp dash. A 1.8 px anti-aliased line at
                # a 13 px indicator has no fully saturated pixel (measured 2.3:1
                # contrast); a filled 2 px bar keeps the mark solid.
                bar_h = max(2.0, min(rect.width(), rect.height()) * 0.16)
                bar = QRectF(
                    rect.left() + rect.width() * 0.26,
                    rect.center().y() - bar_h / 2,
                    rect.width() * 0.48,
                    bar_h,
                )
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(ink))
                painter.drawRect(bar)
        painter.restore()

    @staticmethod
    def _mark_ink(fill: str, enabled: bool, text_disabled: str) -> str:
        """Mark colour: >= 3:1 against the indicator fill in every state.

        Disabled marks keep the muted theme colour when it still reaches 3:1;
        otherwise a slightly stronger grey is used so the ✓ / dot stays
        legible on the blended disabled fill.
        """
        if enabled:
            return ink_for(fill)
        if contrast_ratio(text_disabled, fill) >= 3.0:
            return text_disabled
        return "#6b6b6b" if relative_luminance(fill) > 0.4 else "#cfcfcf"

    @staticmethod
    def _draw_checkmark(painter: QPainter, rect: QRectF, ink: str) -> None:
        w, h = rect.width(), rect.height()
        pad = min(w, h) * 0.18
        x, y = rect.left() + pad, rect.top() + pad
        w, h = w - 2 * pad, h - 2 * pad

        pen = QPen(QColor(ink), max(1.4, min(rect.width(), rect.height()) * 0.14))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.drawLine(
            QPointF(x + w * 0.10, y + h * 0.52),
            QPointF(x + w * 0.38, y + h * 0.76),
        )
        painter.drawLine(
            QPointF(x + w * 0.38, y + h * 0.76),
            QPointF(x + w * 0.92, y + h * 0.22),
        )


def find_app_style(app):
    """Return the installed AppStyle, or None."""
    style = app.style()
    seen = set()
    while style is not None and id(style) not in seen:
        if isinstance(style, AppStyle):
            return style
        seen.add(id(style))
        getter = getattr(style, "baseStyle", None)
        if not callable(getter):
            break
        try:
            style = getter()
        except Exception:
            break
    return None


def ensure_app_style(app):
    """Install the AppStyle proxy once; returns the AppStyle instance."""
    global _INSTANCE
    style = find_app_style(app)
    if style is not None:
        _INSTANCE = style
        return style
    style = AppStyle(app.style())
    _INSTANCE = style
    app.setStyle(style)
    return style


def set_app_style_theme(theme) -> None:
    """Push the active Theme into the installed style (no-op if absent)."""
    if _INSTANCE is not None:
        _INSTANCE.set_theme(theme)
