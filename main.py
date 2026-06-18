import sys


import src.core.bw25
import src.data.step_file

from src.gui.main_window import MainWindow
from PyQt5.QtWidgets import QApplication, QMainWindow, QMenuBar, QAction


if __name__ == "__main__":
    """
    Main entry point
    """
    app = QApplication(sys.argv)
    src.core.bw25.setup_ecoinvent()

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())
