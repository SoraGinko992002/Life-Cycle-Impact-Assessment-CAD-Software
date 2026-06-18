import sys
import os
import src.data.step_file
from PyQt5.QtWidgets import (
    QMainWindow, QPushButton, QLabel,
    QWidget, QVBoxLayout, QHBoxLayout
)
from PyQt5.QtCore import Qt

from src.utilities.button_handler import ButtonHandler

import OCC.Display.qtDisplay as qtDisplay
from OCC.Display.SimpleGui import init_display
from OCC.Display.backend import get_qt_modules
from PyQt5.QtCore import QRegularExpression
from PyQt5.QtGui import QRegularExpressionValidator
from PyQt5.QtWidgets import *
import sys
from OCC.Display.backend import load_backend
#load_backend("pyqt5")
from OCC.Display.qtDisplay import qtViewer3d
from src.gui.treeWidget import convertToTrees
#QtCore, QtGui, QtWidgets, QtOpenGL = get_qt_modules()
from OCC.Display.SimpleGui import init_display

from OCC.Display.backend import get_qt_modules
from PyQt5.QtCore import QRegularExpression
from PyQt5.QtGui import QRegularExpressionValidator
from PyQt5.QtWidgets import *
from OCC.Display.qtDisplay import qtViewer3d
QtCore, QtGui, QtWidgets, QtOpenGL = get_qt_modules()


class StepDisplayer:
    def __init__(self, parent):
        """
        Initialize the Step Displayer with a reference to the main application window.
        Args:
            parent (QMainWindow): The parent MainWindow instance.
        """
        #
        #super().__init__()
        #
        self.parent = parent
        #this was added
        #self.canvas = qtDisplay.qtViewer3d(self)
        #self.canvas.InitDriver()
        #self.display= self.canvas._display
        #self.display, self.start_display, _, _ = init_display()

    def get_viewer(self):
        app = QtWidgets.QApplication.instance()
        if not app:
            app = QtWidgets.QApplication(sys.argv)
        widgets = app.topLevelWidgets()
        for wi in widgets:
            if hasattr(wi, "_menus"):
                viewer = wi.findChild(qtViewer3d, "qt_viewer_3d")
                wi.close()
                return viewer

    def render(self):
        print("Creating OCC viewer widget...")
        occ_viewer_widget = QWidget()

        # Step 2: Set up a layout for the viewer widget
        print("Setting up layout for viewer widget...")

        viewer_layout = QVBoxLayout(occ_viewer_widget)
        viewer = self.get_viewer()

        #self.canvas = qtDisplay.qtViewer3d(self)
        #print("test")
        #self.display=viewer._display
        viewer_layout.addWidget(viewer)
        #print("displayer")
        # Step 3: Display shapes if available
        #changed this,erase old shapes
        self.display.EraseAll()

        #
        if hasattr(src.data.step_file, 'shapes') and src.data.step_file.shapes:
            print(f"Rendering {len(src.data.step_file.shapes)} shapes...")
            for shape in src.data.step_file.shapes:
                self.display.DisplayShape(shape, update=False)
            # Adjust the view to fit all displayed shapes
            self.display.View.FitAll()
        else:
            print("No shapes found to render.")

        return occ_viewer_widget
    def test_fct(shape, *kwargs):
        print("test_fct")