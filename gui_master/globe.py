from PyQt6 import QtWidgets, QtCore, QtGui
import math
import random

class GlobeWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(260)
        self.angle = 0
        self.city_nodes = self._generate_nodes()
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(40)

    def _generate_nodes(self):
        return [
            ("NYC", -60, 0.55),
            ("LON", 20, 0.52),
            ("TOK", 110, 0.45),
            ("SYD", 170, 0.62),
            ("SFO", -100, 0.60),
            ("BER", 25, 0.40),
            ("DXB", 80, 0.50),
            ("DEL", 95, 0.48),
        ]

    def _tick(self):
        self.angle = (self.angle + 1.5) % 360
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHints(QtGui.QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(10, 10, -10, -10)
        center = rect.center()
        radius = min(rect.width(), rect.height()) // 2

        painter.fillRect(self.rect(), QtGui.QColor(6, 16, 32))

        ring_pen = QtGui.QPen(QtGui.QColor(0, 212, 255, 90), 3)
        painter.setPen(ring_pen)
        painter.drawEllipse(center, radius, radius)

        gradient = QtGui.QRadialGradient(center, radius)
        gradient.setColorAt(0.0, QtGui.QColor(0, 210, 255, 180))
        gradient.setColorAt(1.0, QtGui.QColor(0, 18, 35, 180))
        painter.setBrush(QtGui.QBrush(gradient))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawEllipse(center, int(radius * 0.9), int(radius * 0.9))

        for label, shift, distance in self.city_nodes:
            angle = math.radians(shift + self.angle)
            x = center.x() + int(radius * distance * math.cos(angle))
            y = center.y() + int(radius * distance * math.sin(angle) * 0.7)
            painter.setBrush(QtGui.QColor(0, 255, 255, 220))
            painter.setPen(QtGui.QColor(200, 255, 255, 200))
            painter.drawEllipse(QtCore.QPoint(x, y), 6, 6)
            painter.setFont(QtGui.QFont('Segoe UI', 8))
            painter.drawText(x + 10, y + 4, label)

        orbit_pen = QtGui.QPen(QtGui.QColor(0, 212, 255, 30), 1)
        painter.setPen(orbit_pen)
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        for v in (0.45, 0.65, 0.80):
            painter.drawEllipse(center, int(radius * v), int(radius * v))

        core_pen = QtGui.QPen(QtGui.QColor(0, 255, 255, 180), 3)
        painter.setPen(core_pen)
        painter.setBrush(QtGui.QColor(0, 28, 55, 200))
        painter.drawEllipse(center, int(radius * 0.25), int(radius * 0.25))
