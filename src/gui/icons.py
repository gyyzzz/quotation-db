"""Render bundled Lucide geometry without a network or icon-font dependency.

Lucide paths are distributed under ISC/MIT; see docs/licenses/lucide.txt.
"""
from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication, QStyle
from PyQt6.QtWidgets import QComboBox, QStyleOptionComboBox, QStylePainter


_PATHS = {
    "chevron-down": '<path d="m6 9 6 6 6-6" />',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3" />'
                '<path d="M3 5v14a9 3 0 0 0 18 0V5" /><path d="M3 12a9 3 0 0 0 18 0" />',
    "search": '<path d="m21 21-4.34-4.34" /><circle cx="11" cy="11" r="8" />',
    "upload": '<path d="M12 3v12" /><path d="m17 8-5-5-5 5" />'
              '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />',
    "download": '<path d="M12 15V3" />'
                '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />'
                '<path d="m7 10 5 5 5-5" />',
    "plus": '<path d="M5 12h14" /><path d="M12 5v14" />',
    "pencil": '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z" />'
              '<path d="m15 5 4 4" />',
    "rotate-ccw": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />'
                  '<path d="M3 3v5h5" />',
    "file-spreadsheet": '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />'
                        '<path d="M14 2v5a1 1 0 0 0 1 1h5" />'
                        '<path d="M8 13h2" /><path d="M14 13h2" />'
                        '<path d="M8 17h2" /><path d="M14 17h2" />',
}


def icon(name: str, color: str = "#77808c") -> QIcon:
    if name == "trash-2":
        return QApplication.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
        f'viewBox="0 0 24 24" fill="none" stroke="{QColor(color).name()}" '
        'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
        f'{_PATHS[name]}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    result = QIcon()
    for size in (16, 20, 24, 32, 48, 64):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        result.addPixmap(pixmap)
    return result


class ComboBox(QComboBox):
    """Keep a visible arrow when the platform's native combo decoration is hidden."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._arrow = icon("chevron-down")

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        arrow_rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option,
            QStyle.SubControl.SC_ComboBoxArrow, self,
        )
        painter = QStylePainter(self)
        self._arrow.paint(painter, arrow_rect.adjusted(5, 0, -5, 0), Qt.AlignmentFlag.AlignCenter)
