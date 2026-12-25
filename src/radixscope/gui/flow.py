"""A wrapping control row measured in logical pixels."""
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtWidgets import QLayout


class FlowLayout(QLayout):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []
        self.setContentsMargins(0, 0, 0, 0); self.setSpacing(8)

    def addItem(self, item): self.items.append(item)
    def count(self): return len(self.items)
    def itemAt(self, index): return self.items[index] if 0 <= index < len(self.items) else None
    def takeAt(self, index): return self.items.pop(index) if 0 <= index < len(self.items) else None
    def expandingDirections(self): return self.parentWidget().sizePolicy().expandingDirections()
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.arrange(QRect(0, 0, width, 0), False)
    def minimumSize(self): return QSize(0, 30)
    def sizeHint(self): return QSize(380, self.heightForWidth(380))
    def setGeometry(self, rect):
        super().setGeometry(rect); self.arrange(rect, True)

    def arrange(self, rect, apply):
        x = rect.x(); y = rect.y(); line = 0
        for item in self.items:
            if item.isEmpty(): continue
            size = item.sizeHint(); width = min(size.width(), max(1, rect.width()))
            if x > rect.x() and x + width > rect.right() + 1:
                x = rect.x(); y += line + self.spacing(); line = 0
            if apply: item.setGeometry(QRect(QPoint(x, y), QSize(width, size.height())))
            x += width + self.spacing(); line = max(line, size.height())
        return y - rect.y() + line
