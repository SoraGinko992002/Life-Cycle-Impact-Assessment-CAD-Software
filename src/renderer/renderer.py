from OCC.Display.SimpleGui import init_display
from OCC.Display.backend import get_qt_modules
from PyQt5.QtCore import QRegularExpression
from PyQt5.QtGui import QRegularExpressionValidator
from PyQt5.QtWidgets import *
import sys
from OCC.Display.backend import load_backend
load_backend("pyqt5")
from OCC.Display.qtDisplay import qtViewer3d
from src.gui.treeWidget import convertToTrees
QtCore, QtGui, QtWidgets, QtOpenGL = get_qt_modules()
"""Function to get the viewer from the simplegui"""
def get_viewer():
    app = QtWidgets.QApplication.instance()
    if not app:
        app = QtWidgets.QApplication(sys.argv)
    widgets = app.topLevelWidgets()
    for wi in widgets:
        if hasattr(wi, "_menus"):
            viewer = wi.findChild(qtViewer3d,"qt_viewer_3d")
            wi.close()
            return viewer

class Renderer:
    """Abstraktion für das Rendering, um den Code testbar zu machen."""

    def __init__(self, enable_display=True):
        if enable_display:
            self.display, self.start_display, _, _ = init_display()
        else:
            self.display = None

    def display_shape(self, shape, update=False, material=None):
        """Zeigt eine Form an (optional mit Material)."""
        if self.display:
            self.display.DisplayShape(shape, update=update, material=material)

    def fit_all(self):
        """Skaliert die Ansicht auf alle Formen."""
        if self.display:
            self.display.FitAll()

    def start(self):
        """Startet die grafische Anzeige."""
        if self.display:
            viewer = get_viewer()

            """
            Fetches the viewer from the simple GUI and puts into a new PyQt app.
            Grid layout for additional widgets in GUI
            Ensures only floats can be input into the GUI line.
            """
            app = QApplication(sys.argv)
            layout = QGridLayout()
            layout.addWidget(viewer, 0 , 1, 5, 5)
            self.tree_text_box = QLabel('Enter C02 to convert to trees ')
            layout.addWidget(self.tree_text_box, 1, 0)

            self.line = QLineEdit()
            line_float_validator = QRegularExpressionValidator(
                QRegularExpression("^\d+(?:\.\d+)?"),self.line
            )
            self.line.setValidator(line_float_validator)
            self.line.setFixedWidth(120)
            layout.addWidget(self.line, 2, 0)
            self.line.editingFinished.connect(self.entry_tree_widget)

            widget = QWidget()
            widget.setGeometry( 0, 0, 1400, 800)
            widget.setWindowTitle("characterGenerator")
            widget.show()
            widget.setLayout(layout)
            sys.exit(app.exec_())