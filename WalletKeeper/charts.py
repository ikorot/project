from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QFont
from PyQt6.QtCore import Qt, QRectF
from utils import ColorPalette


class PieChart(QWidget)
    def __init__(self, parent=None)
        super().__init__(parent)
        self.data = []
        self.setMinimumSize(320, 320)

    def set_data(self, data)
        self.data = [(k, float(v)) for k, v in data if v  0]
        self.update()

    def paintEvent(self, event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 40
        rect = QRectF(20, 20, side, side)
        total = sum(v for _, v in self.data)
        if total = 0
            p.setPen(Qt.GlobalColor.gray)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, Нет данных)
            return
        a0 = 0
        for label, val in self.data
            span = int(360  16  val  total)
            p.setBrush(QColor(ColorPalette.color_for(label)))
            p.setPen(QPen(Qt.GlobalColor.white, 1))
            p.drawPie(rect, int(a0), span)
            a0 += span
        p.setFont(QFont(Arial, 9))
        x, y = int(rect.right()) + 20, 30
        for label, val in self.data
            pct = 100  val  total
            p.setBrush(QColor(ColorPalette.color_for(label)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRect(x, y, 12, 12)
            p.setPen(Qt.GlobalColor.black)
            p.drawText(x + 18, y + 11, f{label} {pct.1f}%)
            y += 20