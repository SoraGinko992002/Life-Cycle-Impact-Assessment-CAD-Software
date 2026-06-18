import OCC
from OCC.Core.Quantity import Quantity_Color


import src.data.step_file
from PyQt5.QtWidgets import (
 QMainWindow, QPushButton, QLabel,
 QWidget, QVBoxLayout, QHBoxLayout
)


from src.renderer.step_displayer import StepDisplayer
from src.utilities.button_handler import ButtonHandler
from PyQt5.QtWidgets import *
from OCC.Display.qtDisplay import qtViewer3d
from PyQt5.QtWidgets import QSplitter
from PyQt5.QtCore import Qt


class MainWindow(QMainWindow):
  def __init__(self):
     super().__init__()

     # Set up the main window
     self.setWindowTitle("Character Generator")

     # Instantiate the button handler
     self.button_handler = ButtonHandler(self)
     try:
         lcia_list = src.core.bw25.list_of_lcia_methods()
         if isinstance(lcia_list, list) and len(lcia_list) > 1:
             default = lcia_list[1]  # index 1 -> ecoinvent-3.9.1 (as you stated)
             src.data.step_file.current_lcia = [str(default[0]), str(default[1]), str(default[2]), str(default[3])]
     except Exception:
         # If bw25 isn't ready or list call fails, don't crash startup.
         pass
     self.step_displayer = StepDisplayer(self)
     self.initUI()

  def initUI(self):
     """
     Initialize the main user interface components.
     """
     # Create a central widget
     central_widget = QWidget()
     self.setCentralWidget(central_widget)

     self.splitter = QSplitter(Qt.Horizontal)
     self.splitter.setSizes([520, 1400])
     self.splitter.setHandleWidth(6)
     self.splitter.setStyleSheet("""
     QSplitter::handle:horizontal {
         background: #b0b0b0;   /* the line color */
     }
     """)

     # Left panel widget
     self.left_panel_widget = QWidget()
     self.left_panel_layout = self.createButtonsPanel()
     self.left_panel_widget.setLayout(self.left_panel_layout)

     # Right panel widget (container; viewer will be swapped inside this)
     self.right_panel_widget = QWidget()
     self.right_panel_layout = QVBoxLayout()
     self.right_panel_layout.setContentsMargins(0, 0, 0, 0)
     self.right_panel_widget.setLayout(self.right_panel_layout)

     # Placeholder content in right panel (will be replaced on update())
     self.right_placeholder = self.createRightContent()
     self.right_panel_layout.addWidget(self.right_placeholder)

     # Add both panels to the splitter
     self.splitter.addWidget(self.left_panel_widget)
     self.splitter.addWidget(self.right_panel_widget)

     # Give initial proportions (left narrower, right wider)
     self.splitter.setStretchFactor(0, 1)
     self.splitter.setStretchFactor(1, 3)
     self.splitter.setCollapsible(0, False)
     self.splitter.setCollapsible(1, False)

     # Put splitter into the central layout
     central_layout = QHBoxLayout()
     central_layout.setContentsMargins(0, 0, 0, 0)
     central_layout.addWidget(self.splitter)
     central_widget.setLayout(central_layout)

     # Add menu bar
     self.createMenuBar()

     # Open the window maximized
     self.showMaximized()

  def createMenuBar(self):
     """
     Create the menu bar with basic functionality.
     """
     menu_bar = self.menuBar()

     # Add "File" menu
     file_menu = menu_bar.addMenu("File")
     edit_menu = menu_bar.addMenu("Edit")
     view_menu = menu_bar.addMenu("View")

     # Add "Open" action
     open_action = QAction("Import STEP File", self)
     open_action.triggered.connect(self.button_handler.load_and_read_step_file)
     file_menu.addAction(open_action)

     import_json_action = QAction("Import Project JSON", self)
     import_json_action.triggered.connect(self.button_handler.import_project_json)
     file_menu.addAction(import_json_action)

     export_json_action = QAction("Export Project JSON", self)
     export_json_action.triggered.connect(self.button_handler.export_project_json)
     file_menu.addAction(export_json_action)

     open_action = QAction("Select LCIA-method", self)
     open_action.triggered.connect(self.button_handler.choose_lcia)
     edit_menu.addAction(open_action)

     open_action = QAction("Edit DB", self)
     open_action.triggered.connect(self.button_handler.editDB)
     edit_menu.addAction(open_action)

     open_action = QAction("Exploded View", self)
     open_action.triggered.connect(self.button_handler.showExplodedView)
     view_menu.addAction(open_action)

     open_action = QAction("Reset Exploded View", self)
     open_action.triggered.connect(self.button_handler.resetExplodedView)
     view_menu.addAction(open_action)

     open_action = QAction("Set Label", self)
     open_action.triggered.connect(self.button_handler.set_label)
     edit_menu.addAction(open_action)

     edit_label_rules_action = QAction("Edit Label rules", self)
     edit_label_rules_action.triggered.connect(self.button_handler.open_edit_label_rules)
     edit_menu.addAction(edit_label_rules_action)

     heatmap_action = QAction("CO2 Density Heatmap", self)
     heatmap_action.triggered.connect(self.button_handler.toggle_co2_density_heatmap)
     view_menu.addAction(heatmap_action)

     heatmap_total_action = QAction("CO2 Total Heatmap", self)
     heatmap_total_action.triggered.connect(self.button_handler.toggle_co2_total_heatmap)
     view_menu.addAction(heatmap_total_action)

     export_external_action = QAction("Export External JSON", self)
     export_external_action.triggered.connect(self.button_handler.export_external_json)
     file_menu.addAction(export_external_action)

  def createButtonsPanel(self):
     """
     Create the left panel with buttons.
     Returns:
         QVBoxLayout: The vertical layout containing buttons.
     """
     left_layout = QVBoxLayout()
     left_layout.setContentsMargins(10, 10, 10, 10)


     # Define buttons and their labels
     buttons = {
         "Select Part": self.button_handler.choose_first_part,
         "Select Material": self.button_handler.choosePart,
         "Select Process": self.button_handler.choose_process,
         "CO2-Footprint": self.button_handler.choose_co2,
         "Batch convert material process": self.button_handler.batch_convert_material_process
         # Add more buttons and their corresponding handler methods here
     }

     # Add buttons to the layout
     for label, handler in buttons.items():
         button = QPushButton(label)
         button.clicked.connect(handler)  # Connect button to its handler
         left_layout.addWidget(button)

     self.line_above_table = QLineEdit(self)
     self.line_above_table.setReadOnly(True)
     self.line_above_table.setText('No LCIA method selected. Press Edit -> Select LCIA-method')
     left_layout.addWidget(self.line_above_table)
     if getattr(src.data.step_file, "current_lcia", None) and len(src.data.step_file.current_lcia) >= 4:
         self.line_above_table.setText(
             f"{src.data.step_file.current_lcia[1]} {src.data.step_file.current_lcia[2]} {src.data.step_file.current_lcia[3]}"
         )

     self.table_widget = QTableWidget(self)
     self.list_names = []
     self.table_widget.setColumnCount(8)
     self.header_labels = ["Name", "Material", "Process", "Location", "kg CO2 eq", "Density", "Density unit", "Label"]
     self.table_widget.setHorizontalHeaderLabels(self.header_labels)

     main_header = self.table_widget.horizontalHeader()
     main_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
     main_header.setSectionResizeMode(7, QHeaderView.ResizeToContents)

     # LCIA moved to header
     self.table_widget.setColumnWidth(4, 200)
     left_layout.addWidget(self.table_widget)

     self.table_widget.itemChanged.connect(self.button_handler.on_main_table_item_changed)

     return left_layout

  def createRightContent(self):
     """
     Create an empty placeholder widget for the right content area.
     Returns:
         QWidget: The placeholder widget.
     """
     placeholder = QWidget()
     placeholder.setLayout(QVBoxLayout())
     return placeholder

  def update(self):
     """
     Update the right content area with the provided widget.
     """
     # Remove existing viewer/placeholder from right panel layout
     if self.right_placeholder is not None:
         self.right_panel_layout.removeWidget(self.right_placeholder)
         self.right_placeholder.deleteLater()
         self.right_placeholder = None

     print("Rendering new content...")

     new_viewer = qtViewer3d(self)
     new_viewer.InitDriver()
     new_viewer.resize(1500, 1500)

     for i in range(0, len(src.data.step_file.shapes)):
         shape = src.data.step_file.shapes[i]
         # Only solids are rendered, this is to prevent the exploded view bugging out for 0 volume parts
         if shape.ShapeType() == 2:
             new_viewer._display.DisplayShape(
                 shape,
                 color=Quantity_Color(
                     src.data.step_file.colors[i].Red(),
                     src.data.step_file.colors[i].Green(),
                     src.data.step_file.colors[i].Blue(),
                     OCC.Core.Quantity.Quantity_TOC_RGB
                 )
             )

     new_viewer._display.FitAll()
     new_viewer._display.register_select_callback(self.on_click)

     if new_viewer is None:
         print("Error: Could not render content.")
         new_viewer = QLabel("Error: Could not render content.")

     # Add the new viewer to the right panel container
     self.right_placeholder = new_viewer
     self.right_panel_layout.addWidget(self.right_placeholder)

     print("New content added to the layout.")
     self.showNormal()
     self.showFullScreen()
     self.showMaximized()

  def on_click(self, *kwargs):
     print(kwargs)
     for shape in kwargs[0]:
         print("Shape selected", shape)
         for iter_shape in range(0, len(src.data.step_file.solids)):
             if shape == src.data.step_file.solids[iter_shape]:
                 print("matches")
                 print(iter_shape)
                 self.table_widget.selectRow(iter_shape)