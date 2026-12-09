from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class PlaceholderPage(QWidget):
    def __init__(self, title: str, phase: str, parent=None):
        super().__init__(parent)
        lab = QLabel(f"<h2>{title}</h2><p>Mô-đun này sẽ được phát triển ở {phase}.</p>")
        lab.setAlignment(Qt.AlignCenter)
        QVBoxLayout(self).addWidget(lab)
