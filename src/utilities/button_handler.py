# Standard library
import os
import sys
import re
import json
import ast
import math

# Third-party
import bw2data.backends.proxies  # used for isinstance(..., Activity)

from PyQt5 import QtCore
from PyQt5.QtCore import Qt, QPoint, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
  QApplication,
  QMainWindow,
  QWidget,
  QDialog,
  QPushButton,
  QLabel,
  QVBoxLayout,
  QHBoxLayout,
  QToolButton,
  QLineEdit,
  QTableWidget,
  QTableWidgetItem,
  QHeaderView,
  QAbstractItemView,
  QFileDialog,
  QMessageBox,
  QComboBox,
  QCheckBox,
  QSizePolicy,
  QShortcut,
  QApplication,
  QFormLayout
)

# OCC / pythonOCC
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps
from OCC.Core.TopLoc import TopLoc_Location
from OCC.Core.gp import gp_Trsf, gp_Vec

from OCC.Extend.DataExchange import read_step_file_with_names_colors

# currently redundant
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.STEPCAFControl import STEPCAFControl_Reader
from OCC.Core.TDF import TDF_LabelSequence
from OCC.Core.TDocStd import TDocStd_Document
from OCC.Core.XCAFDoc import XCAFDoc_DocumentTool
from OCC.Extend.TopologyUtils import TopologyExplorer
from OCC.Core.TopoDS import TopoDS_Iterator

# Project imports
import src.core.bw25
import src.data.step_file

from src.renderer.db_viewer import DatabaseViewer
from src.renderer.shape_viewer import ShapeViewer
from src.utilities.heatmap_service import HeatmapService

global selected_density
global selected_material


class MaterialWindow(QWidget):
   def __init__(self, buttonhandler):
     super().__init__()
     layout = QVBoxLayout()
     self.label = QLabel("Select from the material database")
     layout.addWidget(self.label)
     material_db = src.core.material_db.MaterialDB()
     material_list = material_db.list_of_materials_in_db()
     density_list = []
     for material in material_list:
         density_list.append(material_db.get_density(material))
         #print(material + " " + str(material_db.get_density(material)))
     self.buttonhandler = buttonhandler
     self.query = QLineEdit()
     self.query.setPlaceholderText("Enter material name")
     self.query.textEdited.connect(self.search)
     self.query.returnPressed.connect(self.selection_done)

     row = len(material_list)
     cols = 2

     self.mat_table = QTableWidget(self)
     self.mat_table.setRowCount(row)
     self.mat_table.setColumnCount(cols)
     self.mat_table.setHorizontalHeaderLabels(["Material", "Density"])
     for r in range(0, row):
         mat_name = QTableWidgetItem(str(material_list[r]))
         density = QTableWidgetItem(str(density_list[r]))
         mat_name.setFlags(mat_name.flags() ^ QtCore.Qt.ItemIsEditable)
         density.setFlags(density.flags() ^ QtCore.Qt.ItemIsEditable)
         self.mat_table.setItem(r, 0, mat_name)
         self.mat_table.setItem(r, 1, density)
     #print("material window done")
     layout.addWidget(self.query)
     layout.addWidget(self.mat_table)
     self.setLayout(layout)
     self.mat_table.setSelectionBehavior(QAbstractItemView.SelectRows)
     self.mat_table.cellClicked.connect(self.on_table_cell_clicked)

   def search(self, text):
     items = self.mat_table.findItems(text, Qt.MatchContains)
     if items:
         item = items[0]
         self.mat_table.setCurrentItem(item)

   def selection_done(self):
       global selected_material
       global selected_density

       current = self.mat_table.currentItem()
       if current is None:
           return
       row = current.row()

       material_item = self.mat_table.item(row, 0)
       density_item = self.mat_table.item(row, 1)
       if material_item is None or density_item is None:
           return

       selected_material = material_item.text().strip()
       selected_density = density_item.text().strip()  # DB density in g/cm³ (string)

       # Update global/current selection
       src.data.step_file.current_material = [selected_material]
       src.data.step_file.current_density = [selected_density]

       main_row = self.buttonhandler.parent.table_widget.currentRow()
       if main_row < 0:
           return

       t = self.buttonhandler.parent.table_widget

       # Convert density g/cm³ -> kg/m³ (x1000), display as whole integer
       density_kg_m3 = ""
       try:
           density_kg_m3 = str(int(round(float(selected_density) * 1000.0)))
       except Exception:
           density_kg_m3 = ""

       co2 = getattr(self.buttonhandler, "co2_service", None)
       if co2 is not None:
           co2.set_bulk_guard(True)
           co2._co2_write_guard = True  # extra safety: prevent re-entry during flush/write
       t.blockSignals(True)
       try:
           # --- CRITICAL FIX: flush dependent fields BEFORE overwriting material ---
           # (do not touch Label col 7 or Density unit col 6)
           t.setItem(main_row, 2, QTableWidgetItem(""))  # Process
           t.setItem(main_row, 3, QTableWidgetItem(""))  # Location
           t.setItem(main_row, 4, QTableWidgetItem(""))  # CO2 per unit

           # Material col 1
           t.setItem(main_row, 1, QTableWidgetItem(selected_material))

           # Density col 5
           t.setItem(main_row, 5, QTableWidgetItem(density_kg_m3))

           # Density unit col 6 (keep)
           t.setItem(main_row, 6, QTableWidgetItem("kg/m³"))

           # Make density/unit read-only (optional)
           for c in (5, 6):
               it = t.item(main_row, c)
               if it:
                   it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)

           # Optional: keep CO2 read-only if you enforce it
           it4 = t.item(main_row, 4)
           if it4:
               it4.setFlags(it4.flags() & ~QtCore.Qt.ItemIsEditable)

       finally:
           t.blockSignals(False)
           if co2 is not None:
               co2._co2_write_guard = False
               co2.set_bulk_guard(False)

       # Keep existing update call (material cell etc.)
       self.buttonhandler.main_table_update()

       # Recompute CO2 for that row (will remain empty until process+location selected)
       if co2 is not None:
           co2.recompute_co2_for_row(main_row)

   def on_table_cell_clicked(self, row: int, col: int):
     """
     Paste clicked cell text into the input box.
     Edge cases:
       - Always wipe input first
       - If Density column clicked, paste Material from the same row instead
     """
     self.query.clear()

     if col == 1:
         item = self.mat_table.item(row, 0)
     else:
         item = self.mat_table.item(row, col)

     if item is None:
         return

     text = item.text() if item.text() is not None else ""
     self.query.setText(text)
     self.query.setFocus(QtCore.Qt.OtherFocusReason)
     self.query.setCursorPosition(len(text))


class LciaWindow(QWidget):
   def __init__(self, buttonhandler):
     super().__init__()
     layout = QVBoxLayout()
     self.label = QLabel("Select available LCIA-method")
     layout.addWidget(self.label)
     lcia_list = src.core.bw25.list_of_lcia_methods()

     self.buttonhandler = buttonhandler
     self.query = QPushButton("Select LCIA method")
     self.query.clicked.connect(self.selection_done)

     row = len(lcia_list)
     cols = 4

     self.mat_table = QTableWidget(self)
     self.mat_table.setRowCount(row)
     self.mat_table.setColumnCount(cols)
     self.mat_table.setColumnWidth(3, 300)
     self.mat_table.setColumnWidth( 2, 400)
     self.mat_table.setColumnWidth(1, 200)
     self.mat_table.setColumnWidth(0, 200)
     self.mat_table.setHorizontalHeaderLabels(["Database","Method","Variant", "Description"])
     #self.tableWidget.setEditTriggers(QtWidgets.QTableWidget.NoEditTriggers)
     for r in range(0, row):
         database = QTableWidgetItem(str(lcia_list[r][0]))
         method = QTableWidgetItem(str(lcia_list[r][1]))
         variant = QTableWidgetItem(str(lcia_list[r][2]))
         description = QTableWidgetItem(str(lcia_list[r][3]))
         method.setFlags(method.flags() ^ QtCore.Qt.ItemIsEditable)
         variant.setFlags(variant.flags() ^ QtCore.Qt.ItemIsEditable)
         description.setFlags(description.flags() ^ QtCore.Qt.ItemIsEditable)

         self.mat_table.setItem(r, 0 , database)
         self.mat_table.setItem(r, 1, method)
         self.mat_table.setItem(r, 2, variant)
         self.mat_table.setItem(r, 3, description)

     layout.addWidget(self.query)
     layout.addWidget(self.mat_table)
     self.setLayout(layout)

   def search(self, text):
     items = self.mat_table.findItems(text, Qt.MatchContains)
     if items:
         item = items[0]
         self.mat_table.setCurrentItem(item)

   def selection_done(self):
     name_of_selected_lcia =self.mat_table.currentItem()
     density_of_selected_material = self.mat_table.selectRow(self.mat_table.currentItem().row())
     selected_row = self.mat_table.selectedItems()
     src.data.step_file.current_lcia = []
     src.data.step_file.current_lcia.append(selected_row[0].text())
     src.data.step_file.current_lcia.append(selected_row[1].text())
     src.data.step_file.current_lcia.append(selected_row[2].text())
     src.data.step_file.current_lcia.append(selected_row[3].text())
     self.buttonhandler.main_table_update()


class PartWindow(QWidget):
   def __init__(self, buttonhandler):
     if not src.data.step_file.step_file:
         super().__init__()
         msg = QMessageBox()
         msg.setText("Load in a STEP-file first!")
         msg.exec()
         self.close()
     else:
         super().__init__()
         self.buttonhandler = buttonhandler
         self.layout = QVBoxLayout()
         self.label = QLabel(
             "Select a part from below.\n You can also select a \ncolumn or field in the main table which will \nthen be considered selected")
         self.layout.addWidget(self.label)
         self.combobox = QComboBox(self)
         for name in src.data.step_file.solid_names:
             self.combobox.addItem(name)
         self.combobox.activated.connect(self.table_select)
         self.buttonhandler.parent.table_widget.selectRow(0)
         self.layout.addWidget(self.combobox)
         self.setLayout(self.layout)
   def table_select(self, index):
     self.buttonhandler.parent.table_widget.selectRow(index)


class co2Window(QWidget):
   def __init__(self,buttonhandler):
       super().__init__()
       self.buttonhandler = buttonhandler
       num_of_rows = self.buttonhandler.parent.table_widget.rowCount()
       print(num_of_rows)
       sum = 0.0
       for i in range(0, num_of_rows):
           if not self.buttonhandler.parent.table_widget.item(i,4):
               msg = QMessageBox()
               msg.setWindowTitle("Co2 calculation")
               msg.setText("Please enter all Co2 information first")
               msg.exec()
               self.close()
               return
           sum += float(self.buttonhandler.parent.table_widget.item(i, 4).text())
       msg = QMessageBox()
       msg.setWindowTitle("Co2 calculation")
       msg.setText(f"Total Co2[kg2 Co2-eq]: {sum}")
       msg.exec()
       self.close()


class ProcessWindow(QWidget):
   """ Creates a window that handles the assigning of processes to parts.
   Can also be used to assign materials.
   """
   def __init__(self, buttonhandler):
       # If no file loaded
       if getattr(src.data.step_file, "step_file", None) is None:
           super().__init__()
           msg = QMessageBox()
           msg.setText("Select a STEP-file first")
           msg.exec()
           self.close()
           return

       # If no selected lcia
       if not getattr(src.data.step_file, "current_lcia", None):
           super().__init__()
           msg = QMessageBox()
           msg.setText("Select an LCIA method first")
           msg.exec()
           self.close()
           return

       super().__init__()
       self.buttonhandler = buttonhandler

       layout = QVBoxLayout()
       self.setLayout(layout)

       self.label = QLabel("Select available process (activity-first, then location)")
       layout.addWidget(self.label)

       # Current row in main table (part)
       self.main_row = self.buttonhandler.parent.table_widget.currentRow()

       # Material input
       self.query = QLineEdit()
       self.query.setPlaceholderText("Enter material to load processes")
       self.query.returnPressed.connect(self.selection_material_done)
       layout.addWidget(self.query)

       # Default filter keywords (expandable)
       self.REQUIRED_ACTIVITY_KEYWORDS = ["market for"]

       # Toggle: show all vs filtered
       self.show_all_activities = QCheckBox("Show all activities (including non-market)")
       self.show_all_activities.setChecked(False)  # default: filtered
       self.show_all_activities.toggled.connect(self.selection_material_done)
       layout.addWidget(self.show_all_activities)

       # Available locations for selected process
       self.locationstitle = QLabel("Available locations for selected process:")
       self.locations = QLabel()
       self.locations.setWordWrap(True)
       self.locations.setText("Select a process to see locations.")
       layout.addWidget(self.locationstitle)
       layout.addWidget(self.locations)

       # Location input + dropdown button (uses existing LocationPickerPopup style)
       loc_row = QHBoxLayout()
       self.query2 = QLineEdit()
       self.query2.setPlaceholderText("Pick location (after selecting a process)")
       self.query2.returnPressed.connect(self.selection_done)

       self.loc_btn = QToolButton()
       self.loc_btn.setArrowType(Qt.DownArrow)
       self.loc_btn.setToolTip("Pick location")
       self.loc_btn.clicked.connect(self.open_location_picker_for_process)

       loc_row.addWidget(self.query2, 1)
       loc_row.addWidget(self.loc_btn, 0)
       layout.addLayout(loc_row)

       # Confirm button
       self.confirm_btn = QPushButton("Apply selection to main table")
       self.confirm_btn.clicked.connect(self.selection_for_main_table_done)
       layout.addWidget(self.confirm_btn)

       # Process table (activity-first list)
       self.mat_table = QTableWidget(self)
       self.mat_table.setColumnCount(2)
       self.mat_table.setHorizontalHeaderLabels(["Process", "Variants"])
       header = self.mat_table.horizontalHeader()
       header.setSectionResizeMode(0, QHeaderView.Stretch)
       header.setSectionResizeMode(1, QHeaderView.ResizeToContents)

       self.mat_table.itemSelectionChanged.connect(self.on_process_selected)
       layout.addWidget(self.mat_table)

       # Internal state
       self._all_activities = []
       self._proc_groups = {}        # key -> list[Activity]
       self._selected_key = None
       self._selected_activity = None
       self._enabled_locations = []  # list of locations for selected process
       self._enabled_location_set = set()
       self._picker_popup = None

       # If there is already a material in the main table, preload
       mat_item = self.buttonhandler.parent.table_widget.item(self.main_row, 1)
       if mat_item is not None and mat_item.text().strip():
           self.query.setText(mat_item.text().strip())
           self.selection_material_done()

       # If there is already a location in the main table, preload into query2 (won't validate until process selected)
       loc_item = self.buttonhandler.parent.table_widget.item(self.main_row, 3)
       if loc_item is not None and loc_item.text().strip():
           self.query2.setText(loc_item.text().strip())

   def selection_material_done(self):
       """Load all activities for the material (no location filter). Then show unique process names."""
       material = self.query.text().strip()
       if not material:
           return

       acts = src.core.bw25.get_material_list(material)

       if self.show_all_activities.isChecked():
           self._all_activities = acts
       else:
           required = [k.lower().strip() for k in getattr(self, "REQUIRED_ACTIVITY_KEYWORDS", []) if k.strip()]
       def matches_required(act) -> bool:
           try:
               name = str(act.get("name", "")).lower()
           except Exception:
               name = str(act).lower()
           return all(k in name for k in required) if required else True

       self._all_activities = [a for a in acts if matches_required(a)]

       # Group by a stable-ish key: (name, reference product) if present, else fallback to name/str
       groups = {}
       for act in self._all_activities:
           try:
               name = act.get("name", None)
               refp = act.get("reference product", None)
               key = (name, refp) if name is not None else (str(act), None)
           except Exception:
               key = (str(act), None)
           groups.setdefault(key, []).append(act)

       self._proc_groups = groups
       self._selected_key = None
       self._selected_activity = None
       self._enabled_locations = []
       self._enabled_location_set = set()
       self.locations.setText("Select a process to see locations.")
       self.query2.setText("")

       # Populate table: one row per process key
       keys = list(self._proc_groups.keys())
       self.mat_table.setRowCount(len(keys))
       for r, key in enumerate(keys):
           name, refp = key
           label = name if refp in (None, "") else f"{name} | {refp}"
           item0 = QTableWidgetItem(str(label))
           item0.setFlags(item0.flags() ^ QtCore.Qt.ItemIsEditable)
           item0.setData(Qt.UserRole, key)

           item1 = QTableWidgetItem(str(len(self._proc_groups[key])))
           item1.setFlags(item1.flags() ^ QtCore.Qt.ItemIsEditable)

           self.mat_table.setItem(r, 0, item0)
           self.mat_table.setItem(r, 1, item1)

   def on_process_selected(self):
       """When user selects a process, compute allowed locations for that process."""
       row = self.mat_table.currentRow()
       if row < 0:
           return

       key_item = self.mat_table.item(row, 0)
       if key_item is None:
            return

       key = key_item.data(Qt.UserRole)
       if key is None or key not in self._proc_groups:
           return

       self._selected_key = key
       acts = self._proc_groups[key]

       # Collect locations for this process family
       locs = []
       for act in acts:
           try:
               loc = act.get("location", None)
           except Exception:
               loc = None

           if loc is None:
               # last resort: don't crash; skip unknowns
               continue
           locs.append(str(loc).strip())

       # Keep unique set, then order by LOCATION_DB_ORDERED if present
       loc_set = {l for l in locs if l}
       ordered = []
       if hasattr(LocationWindow, "LOCATION_DB_ORDERED"):
           for l in LocationWindow.LOCATION_DB_ORDERED:
               if l in loc_set:
                   ordered.append(l)
           # include any unexpected locations at the end
           for l in sorted(loc_set):
               if l not in ordered:
                   ordered.append(l)
       else:
           ordered = sorted(loc_set)

       self._enabled_locations = ordered
       self._enabled_location_set = set(ordered)
       self.locations.setText("; ".join(ordered) if ordered else "(no locations found)")
       self.query2.setText("")
       self._selected_activity = None

   def open_location_picker_for_process(self):
       """Open picker only after a process has been selected."""
       if not self._enabled_location_set:
           msg = QMessageBox()
           msg.setText("Select a process first to get valid locations.")
           msg.exec()
           return

       # Use existing popup class
       self._picker_popup = LocationPickerPopup(
           parent=self,
           ordered_locations=LocationWindow.LOCATION_DB_ORDERED,
           enabled_locations=self._enabled_location_set
       )

       anchor = self.query2
       global_pos = anchor.mapToGlobal(QtCore.QPoint(0, anchor.height()))
       self._picker_popup.move(global_pos)
       self._picker_popup.show()

   def set_location_text(self, text: str):
       """Called by LocationPickerPopup (wipe-then-paste)."""
       self.query2.clear()
       self.query2.setText(text)
       self.query2.setFocus(QtCore.Qt.OtherFocusReason)
       self.query2.setCursorPosition(len(text))
       # Optional: auto-validate location immediately
       self.selection_done()

   def selection_done(self):
       """Resolve selected (process key + location) into a concrete Activity object."""
       if self._selected_key is None:
           msg = QMessageBox()
           msg.setText("Select a process first.")
           msg.exec()
           return

       location = self.query2.text().strip()
       if location not in self._enabled_location_set:
           msg = QMessageBox()
           msg.setText("Does not match an available location for the selected process!")
           msg.exec()
           self._selected_activity = None
           return

       # Pick the matching activity variant by location
       acts = self._proc_groups[self._selected_key]
       chosen = None
       for act in acts:
           try:
               if str(act.get("location", "")).strip() == location:
                   chosen = act
                   break
           except Exception:
               continue

       if chosen is None:
           msg = QMessageBox()
           msg.setText("Could not resolve an activity for that location.")
           msg.exec()
           self._selected_activity = None
           return


       self._selected_activity = chosen

   def selection_for_main_table_done(self):
       """Apply process + location + CO2 to main table for the selected part."""
       if self._selected_activity is None:
           # Try to resolve if user didn't press Enter
           self.selection_done()
           if self._selected_activity is None:
               return

       parent_row = self.buttonhandler.parent.table_widget.currentRow()
       if parent_row < 0:
           msg = QMessageBox()
           msg.setText("Select a part row in the main table first.")
           msg.exec()
           return

       # LCIA tuple
       lcia_tuple = (
           src.data.step_file.current_lcia[0],
           src.data.step_file.current_lcia[1],
           src.data.step_file.current_lcia[2],
           src.data.step_file.current_lcia[3],
       )

       # CO2 per kg for this activity
       carbon_per_kg = src.core.bw25.get_material_footprint(self._selected_activity, lcia_tuple)

       # Update main table: process + location
       location = self.query2.text().strip()
       self.buttonhandler.parent.table_widget.setItem(parent_row, 2, QTableWidgetItem(str(self._selected_activity)))
       self.buttonhandler.parent.table_widget.setItem(parent_row, 3, QTableWidgetItem(location))

       # Recompute TOTAL CO2 for the row using Co2Service (volume * density * co2_per_kg)
       if hasattr(self.buttonhandler, "co2_service") and self.buttonhandler.co2_service is not None:
           self.buttonhandler.co2_service.recompute_co2_for_row(parent_row)


class LocationWindow(QWidget):
   LOCATION_DB_ORDERED = [s.strip() for s in (
       "AL; AR; AT; AU; BA; BE; BG; BR; BR-AC; BR-AL; BR-AM; BR-AP; BR-BA; BR-CE; BR-DF; BR-ES; "
       "BR-GO; BR-MA; BR-MG; BR-MS; BR-MT; BR-North-eastern grid; BR-Northern grid; BR-PA; BR-PB; "
       "BR-PE; BR-PI; BR-PR; BR-RJ; BR-RN; BR-RO; BR-RR; BR-RS; BR-SC; BR-SE; BR-SP; "
       "BR-South-eastern/Mid-western grid; BR-Southern grid; BR-TO; CA; CA-AB; CA-BC; CA-NS; CA-ON; "
       "CA-PE; CA-QC; CH; CI; CL; CM; CN; CN-FJ; CN-GD; CN-SH; CO; CR; CY; CZ; DE; DK; EC; EE; ES; "
       "FI; FR; GB; GH; GR; HN; HR; HU; ID; IE; IL; IN; IN-AP; IN-BR; IN-CT; IN-GA; IN-GJ; IN-HR; "
       "IN-KA; IN-KL; IN-MH; IN-MP; IN-OR; IN-PB; IN-RJ; IN-TN; IN-UP; IN-UT; IN-WB; IS; IT; JP; "
       "KE; KR; KZ; LK; LT; LU; LV; ME; MG; MK; MT; MX; MY; NL; NO; NZ; PE; PG; PH; PL; PT; RO; RS; "
       "RU; SE; SI; SK; TH; TR; TW; TZ; UA; US; US-ASCC; US-HICC; US-MRO; US-NPCC; US-RFC; US-SERC; "
       "US-TRE; US-WECC; VN; XK; ZA; ZM; Europe without Austria; Europe without Switzerland; "
       "Europe without Switzerland and Austria; GLO; IAI Area, Africa; IAI Area, Asia, without China and GCC; "
       "IAI Area, EU27 & EFTA; IAI Area, Gulf Cooperation Council; IAI Area, North America; "
       "IAI Area, Russia & RER w/o EU27 & EFTA; IAI Area, South America; North America without Quebec; "
       "RER; RER w/o CH+DE; RLA; RNA; RoW; UN-OCEANIA"
   ).split(";") if s.strip()]

   def __init__(self, buttonhandler):
       print("Location window")

       if not src.data.step_file.current_material:
           super().__init__()
           msg = QMessageBox()
           msg.setText("Select a material first")
           msg.exec()
           self.close()
           return

       super().__init__()
       self.buttonhandler = buttonhandler
       row = self.buttonhandler.parent.table_widget.currentRow()
       proc_item = self.buttonhandler.parent.table_widget.item(row, 2)

       layout = QVBoxLayout()
       layout.setContentsMargins(10, 10, 10, 10)
       layout.setSpacing(8)
       layout.setAlignment(Qt.AlignTop)
       self.setLayout(layout)

       self.title = QLabel("Available locations for the current material:")
       layout.addWidget(self.title)

       raw_loc = src.core.bw25.get_location_list(
           src.core.bw25.get_material_list(src.data.step_file.current_material[0])
       )
       self.available_locations = self._normalize_locations(raw_loc)
       self.available_set = set(self.available_locations)


       self.query = QLabel()
       self.query.setWordWrap(True)
       self.query.setAlignment(Qt.AlignLeft | Qt.AlignTop)
       self.query.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
       # Display available locations intuitively
       self.query.setText("; ".join(self.available_locations))
       layout.addWidget(self.query)

       row_layout = QHBoxLayout()

       self.result = QLineEdit()
       self.result.setPlaceholderText("Enter location name")
       self.result.returnPressed.connect(self.selection_done)

       self.drop_btn = QToolButton()
       self.drop_btn.setArrowType(Qt.DownArrow)
       self.drop_btn.setToolTip("Pick location")
       self.drop_btn.clicked.connect(self.open_location_picker)

       row_layout.addWidget(self.result, 1)
       row_layout.addWidget(self.drop_btn, 0)
       layout.addLayout(row_layout)
       layout.addStretch(1)

       self._picker_popup = None

   def _normalize_locations(self, loc_data):
       """
       Converts whatever bw25 returns into a clean list of strings.
       Avoids substring membership bugs by ensuring exact tokens.
       """
       if loc_data is None:
           return []

       if isinstance(loc_data, (list, tuple, set)):
           return [str(x).strip() for x in loc_data if str(x).strip()]

       s = str(loc_data).strip()
       if not s:
           return []
       if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
           try:
               parsed = ast.literal_eval(s)
               if isinstance(parsed, (list, tuple, set)):
                   return [str(x).strip() for x in parsed if str(x).strip()]
           except Exception:
               pass
       if ";" in s:
           return [x.strip() for x in s.split(";") if x.strip()]
       if "," in s:
           parts = s.split(",")
           return [x.strip() for x in parts if x.strip()]
       if "\n" in s:
           return [x.strip() for x in s.splitlines() if x.strip()]

       return [s]

   def open_location_picker(self):
       self._picker_popup = LocationPickerPopup(
           parent=self,
           ordered_locations=self.LOCATION_DB_ORDERED,
           enabled_locations=self.available_set
       )

       anchor = self.result
       global_pos = anchor.mapToGlobal(QtCore.QPoint(0, anchor.height()))
       self._picker_popup.move(global_pos)
       self._picker_popup.show()

   def set_location_text(self, text: str):
       """
       Wipe-then-paste rule
       """
       self.result.clear()
       self.result.setText(text)
       self.result.setFocus(QtCore.Qt.OtherFocusReason)
       self.result.setCursorPosition(len(text))

   def selection_done(self):
       if src.data.step_file.step_file is None:
           msg = QMessageBox()
           msg.setText("Please load in a step file first!")
           msg.exec()
           return

       row = self.buttonhandler.parent.table_widget.currentRow()
       chosen = self.result.text().strip()

       if chosen in self.available_set:
           self.buttonhandler.parent.table_widget.setItem(row, 3, QTableWidgetItem(chosen))
       else:
           msg = QMessageBox()
           msg.setText("Does not match an available location!")
           msg.exec()


class LocationPickerPopup(QDialog):
   """
   Google-Translate-ish popup:
     - Qt.Popup so it behaves like a dropdown (closes on click-outside / Esc)
     - Search bar
     - 4x40 grid filled row-major
   """
   def __init__(self, parent, ordered_locations, enabled_locations=None):
       super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
       self.ordered_locations = ordered_locations[:]  # keep order
       self.enabled_set = set(enabled_locations) if enabled_locations is not None else None

       layout = QVBoxLayout()
       layout.setContentsMargins(10, 10, 10, 10)
       self.setLayout(layout)
       self.search_box = QLineEdit(self)
       self.search_box.setPlaceholderText("Search locations")
       self.search_box.textEdited.connect(self._search_first_match)

       layout.addWidget(self.search_box)
       self.table = QTableWidget(self)
       self.table.setRowCount(40)
       self.table.setColumnCount(4)
       self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
       self.table.setSelectionMode(QAbstractItemView.SingleSelection)
       self.table.setSelectionBehavior(QAbstractItemView.SelectItems)

       # picker panel
       self.table.horizontalHeader().setVisible(False)
       self.table.verticalHeader().setVisible(False)
       self.table.setShowGrid(False)

       header = self.table.horizontalHeader()
       header.setSectionResizeMode(QHeaderView.Stretch)

       self.table.setMouseTracking(True)
       self.table.viewport().setMouseTracking(True)
       self.table.setCursor(Qt.PointingHandCursor)
       self.table.setStyleSheet("""
           QTableWidget {
               background: white;
           }
           QTableWidget::item {
               border: 1px solid #d0d0d0;
               border-radius: 6px;
               padding: 6px 10px;
               margin: 4px;
           }
           QTableWidget::item:hover {
               background: #f2f2f2;
           }
           QTableWidget::item:selected {
               background: #e6e6e6;
           }
       """)

       self._populate_table_row_major()
       self.table.cellClicked.connect(self._on_cell_clicked)
       self.table.cellClicked.connect(self._on_cell_clicked)
       layout.addWidget(self.table)
       self.resize(650, 520)

   def _populate_table_row_major(self):
       max_cells = 40 * 4
       for idx in range(max_cells):
           r = idx // 4
           c = idx % 4
           if idx < len(self.ordered_locations):
               loc = self.ordered_locations[idx]
               item = QTableWidgetItem(loc)
               item.setTextAlignment(Qt.AlignCenter)
               if self.enabled_set is not None and loc not in self.enabled_set:
                   item.setFlags(item.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsSelectable)
                   item.setForeground(QtCore.Qt.gray)
               else:
                   item.setFlags(item.flags() ^ Qt.ItemIsEditable)
               self.table.setItem(r, c, item)
           else:
               empty = QTableWidgetItem("")
               empty.setTextAlignment(Qt.AlignCenter)
               empty.setFlags(empty.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsSelectable)
               self.table.setItem(r, c, empty)

   def _on_cell_clicked(self, row: int, col: int):
       item = self.table.item(row, col)
       if item is None:
           return

       text = item.text().strip()
       if not text:
           return

       if not (item.flags() & Qt.ItemIsEnabled):
           return

       if hasattr(self.parent(), "set_location_text"):
           self.parent().set_location_text(text)

       self.close()

   def _search_first_match(self, text: str):
       needle = text.strip().lower()
       if not needle:
           return

       for r in range(self.table.rowCount()):
           for c in range(self.table.columnCount()):
               item = self.table.item(r, c)
               if not item:
                   continue
               if not (item.flags() & Qt.ItemIsEnabled):
                   continue
               if needle in item.text().lower():
                   self.table.setCurrentItem(item)
                   self.table.scrollToItem(item, QAbstractItemView.PositionAtCenter)
                   return

   def showEvent(self, event):
       super().showEvent(event)
       self.search_box.setFocus(QtCore.Qt.OtherFocusReason)


class Co2Service:
   def __init__(self, parent):
      self.parent = parent
      self._bulk_update_guard = False
      self._co2_write_guard = False

   def set_bulk_guard(self, on: bool):
      self._bulk_update_guard = bool(on)

   def _lcia_tuple_or_none(self):
      import src.data.step_file
      if not src.data.step_file.current_lcia or len(src.data.step_file.current_lcia) < 4:
          return None
      return (
          src.data.step_file.current_lcia[0],
          src.data.step_file.current_lcia[1],
          src.data.step_file.current_lcia[2],
          src.data.step_file.current_lcia[3],
      )

   def _ensure_volume_maps(self):
      import src.data.step_file
      if not hasattr(src.data.step_file, "part_volume_m3"):
          src.data.step_file.part_volume_m3 = {}   # partname -> volume_m3
      if not hasattr(src.data.step_file, "row_volume_m3"):
          src.data.step_file.row_volume_m3 = {}    # row -> volume_m3

   def _partname_for_row(self, row: int) -> str:
      t = self.parent.table_widget
      it = t.item(row, 0)
      return it.text().strip() if it and it.text() else ""

   def _compute_volume_m3_for_row(self, row: int) -> float:
      """
      STEP geometric units are mm -> OCC volume is mm^3.
      Convert mm^3 -> m^3 by * 1e-9.
      Stores into src.data.step_file.part_volume_m3 and row_volume_m3.
      """
      import src.data.step_file
      from OCC.Core.GProp import GProp_GProps
      from OCC.Core.BRepGProp import brepgprop

      self._ensure_volume_maps()

      if row < 0 or row >= len(getattr(src.data.step_file, "shapes", [])):
          return 0.0

      shape = src.data.step_file.shapes[row]
      props = GProp_GProps()
      brepgprop.VolumeProperties(shape, props)
      vol_mm3 = props.Mass()  # volume in model-units^3 (mm^3 here)

      try:
          vol_m3 = float(vol_mm3) * 1e-9
      except Exception:
          vol_m3 = 0.0

      partname = self._partname_for_row(row)
      if partname:
          src.data.step_file.part_volume_m3[partname] = vol_m3
      src.data.step_file.row_volume_m3[row] = vol_m3

      return vol_m3

   def _density_kg_m3_for_part(self, partname: str, material: str):
      """
      Returns density normalized to kg/m^3.

      Sources:
        1) JSON-imported per-part density (payload is g/cm^3 in your project) -> *1000
        2) MaterialDB density (g/cm^3) -> *1000
        3) STEP-extracted density (already kg/m^3 per your context)
           - safety heuristic: if <= 50, treat as g/cm^3 and convert
      """
      import src.data.step_file

      # 1) JSON density (g/cm^3)
      dmap = getattr(src.data.step_file, "json_part_material_density", {})
      if partname in dmap:
          try:
              d_g_cm3 = float(dmap[partname])
              return d_g_cm3 * 1000.0
          except Exception:
              pass

      # 2) DB density (g/cm^3)
      if material:
          try:
              from src.core.material_db import MaterialDB
              db = MaterialDB()
              db.connect()
              d = db.get_density(material)
              if d is not None:
                  return float(d) * 1000.0
          except Exception:
              pass

      # 3) STEP density (kg/m^3)
      sdmap = getattr(src.data.step_file, "step_part_material_density", {})
      if partname in sdmap:
          try:
              d = float(sdmap[partname])
              # heuristic: if looks like g/cm^3, convert
              if d <= 50.0:
                  return d * 1000.0
              return d
          except Exception:
              pass

      return None

   def _flatten_activities(self, x):
      flat = []

      def _rec(v):
          if v is None:
              return
          if isinstance(v, (list, tuple)):
              for y in v:
                  _rec(y)
          else:
              flat.append(v)

      _rec(x)
      return flat

   def _parse_process_cell(self, process_text: str):
      """
      Parses strings like:
        "'market for scrap aluminium' (kilogram, CH, None)"
      Returns (name, unit, location).
      """
      s = (process_text or "").strip()
      if not s:
          return None, None, None

      m = re.search(r"'([^']+)'", s)
      name = m.group(1).strip() if m else None

      m2 = re.search(r"\(([^)]+)\)", s)
      unit = location = None
      if m2:
          parts = [p.strip() for p in m2.group(1).split(",")]
          if len(parts) >= 1:
              unit = parts[0] or None
          if len(parts) >= 2:
              location = parts[1] or None
          if unit == "None":
              unit = None
          if location == "None":
              location = None

      return name, unit, location

   def _find_activity_from_process_text(self, activities, process_text: str, expected_location: str = ""):
      """
      Robust match:
        1) exact str(act) match
        2) parse (name, unit, location) and match act.get fields
        3) fallback: match by act["name"]
      """
      for act in activities:
          try:
              if str(act) == process_text:
                  return act
          except Exception:
              pass

      name, unit, loc_from_text = self._parse_process_cell(process_text)
      if not name:
          return None

      loc_target = loc_from_text or (expected_location.strip() if expected_location else None)

      for act in activities:
          try:
              an = act.get("name", None)
              au = act.get("unit", None)
              al = act.get("location", None)

              if an != name:
                  continue
              if unit is not None and au != unit:
                  continue
              if loc_target is not None and al != loc_target:
                  continue
              return act
          except Exception:
              continue

      for act in activities:
          try:
              if act.get("name", "") == name:
                  return act
          except Exception:
              continue

      return None

   def recompute_co2_for_row(self, row: int):
      import src.data.step_file
      import src.core.bw25
      from PyQt5.QtWidgets import QTableWidgetItem

      lcia = self._lcia_tuple_or_none()
      if lcia is None:
          return

      t = self.parent.table_widget
      name_item = t.item(row, 0)
      mat_item = t.item(row, 1)
      proc_item = t.item(row, 2)
      loc_item = t.item(row, 3)

      if not name_item or not mat_item or not proc_item:
          return

      partname = name_item.text().strip()
      material = mat_item.text().strip()
      process_text = proc_item.text().strip()
      location = loc_item.text().strip() if loc_item else ""

      if not partname or not material or not process_text:
          return

      density_kg_m3 = self._density_kg_m3_for_part(partname, material)
      if density_kg_m3 is None:
          return

      # compute/store volume (m^3)
      vol_m3 = self._compute_volume_m3_for_row(row)
      if vol_m3 <= 0.0:
          return

      mass_kg = float(density_kg_m3) * float(vol_m3)

      # candidate activities
      try:
          mat_list = src.core.bw25.get_material_list(material)
          if location:
              candidates = src.core.bw25.get_material_list_sorted_location(mat_list, location)
          else:
              candidates = mat_list
      except Exception:
          return

      flat = self._flatten_activities(candidates)
      act = self._find_activity_from_process_text(flat, process_text, expected_location=location)
      if act is None:
          return

      try:
          co2_per_kg = src.core.bw25.get_material_footprint(act, lcia)
          if co2_per_kg is None:
              return
          total_co2 = float(co2_per_kg) * float(mass_kg)
      except Exception:
          return

      # write TOTAL CO2 (per part)
      self._co2_write_guard = True
      try:
          t.setItem(row, 4, QTableWidgetItem(str(total_co2)))
          item = t.item(row, 4)
          if item:
              item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
      finally:
          self._co2_write_guard = False

   def recompute_all_co2(self):
      t = self.parent.table_widget
      for r in range(t.rowCount()):
          self.recompute_co2_for_row(r)

   def on_main_table_item_changed(self, item):
       from PyQt5.QtWidgets import QTableWidgetItem

       if self._co2_write_guard:
           return
       if self._bulk_update_guard:
           return
       if item is None:
           return

       col = item.column()
       row = item.row()

       t = self.parent.table_widget

       # If material changes, invalidate dependent fields to avoid illegal (material, process, location) combos
       if col == 1:
           self._co2_write_guard = True
           self._bulk_update_guard = True
           t.blockSignals(True)
           try:
               # Clear Process, Location, CO2
               t.setItem(row, 2, QTableWidgetItem(""))
               t.setItem(row, 3, QTableWidgetItem(""))
               t.setItem(row, 4, QTableWidgetItem(""))
               it = t.item(row, 4)
               if it:
                   it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
           finally:
               t.blockSignals(False)
               self._bulk_update_guard = False
               self._co2_write_guard = False
           return

       # recompute when process/location changes
       if col in (2, 3):
           self.recompute_co2_for_row(row)


class StepImportService:
   def __init__(self, parent, co2_service: Co2Service):
      self.parent = parent
      self.co2 = co2_service

   def _extract_materials_from_step_text(self, step_path: str) -> dict:
       """
       AP242-focused parser (works with multiline entities).
       Returns:
         {part_name: {"material": str|None, "density": float|None}}
       Density returned in kg/m^3 (auto-converts from kg/mm^3 when model uses mm).
       """
       try:
           with open(step_path, "r", encoding="utf-8", errors="ignore") as f:
               text = f.read()
       except Exception as e:
           print("Failed reading STEP text:", e)
           return {}

       # -------- helper: capture full entity bodies across newlines up to ';' --------
       def find_entities(entity_name: str):
           # #123=ENTITY_NAME( ... ) ;
           # DOTALL via [\s\S]*?
           pattern = rf"#(\d+)\s*=\s*{entity_name}\s*\(([\s\S]*?)\)\s*;"
           for m in re.finditer(pattern, text, re.IGNORECASE):
               yield int(m.group(1)), m.group(2)

       # -------- 1) solid_id -> part name (MANIFOLD_SOLID_BREP('Block (1)', ...)) --------
       id_to_partname = {}
       for sid, body in find_entities("MANIFOLD_SOLID_BREP"):
           m = re.match(r"\s*'([^']*)'", body)
           if m:
               name = m.group(1).strip()
               if name:
                   id_to_partname[sid] = name

       # -------- 2) shape_aspect_id -> solid_id (GEOMETRIC_ITEM_SPECIFIC_USAGE(...,#aspect,...,#solid)) --------
       aspect_to_solid = {}
       for _eid, body in find_entities("GEOMETRIC_ITEM_SPECIFIC_USAGE"):
           refs = [int(x) for x in re.findall(r"#(\d+)", body)]
           if len(refs) >= 2:
               aspect_id = refs[0]
               solid_id = refs[-1]
               aspect_to_solid[aspect_id] = solid_id

       # -------- 3) aspect_id -> PROPERTY_DEFINITION id for name/density --------
       aspect_to_prop_name = {}
       aspect_to_prop_density = {}
       for propdef_id, body in find_entities("PROPERTY_DEFINITION"):
           # Example:
           # #112=PROPERTY_DEFINITION('material property','density',#123);
           strings = re.findall(r"'([^']*)'", body)
           prop_kind = (strings[1].strip().lower() if len(strings) >= 2 else "")
           refs = [int(x) for x in re.findall(r"#(\d+)", body)]
           aspect_id = refs[-1] if refs else None
           if aspect_id is None:
               continue

           # AP242 exporters vary: "density", "density of part", etc.
           if "material name" in prop_kind:
               aspect_to_prop_name[aspect_id] = propdef_id
           elif "density" in prop_kind:
               aspect_to_prop_density[aspect_id] = propdef_id

       # -------- 4) PROPERTY_DEFINITION_REPRESENTATION: propdef_id -> repr_id --------
       propdef_to_repr = {}
       for _eid, body in find_entities("PROPERTY_DEFINITION_REPRESENTATION"):
           refs = [int(x) for x in re.findall(r"#(\d+)", body)]
           if len(refs) >= 2:
               propdef_to_repr[refs[0]] = refs[1]

       # -------- 5) REPRESENTATION: repr_id -> item_id --------
       repr_to_item = {}
       for rid, body in find_entities("REPRESENTATION"):
           refs = [int(x) for x in re.findall(r"#(\d+)", body)]
           if refs:
               repr_to_item[rid] = refs[0]

       # -------- 6) DESCRIPTIVE_REPRESENTATION_ITEM: item_id -> string value --------
       item_to_string = {}
       for iid, body in find_entities("DESCRIPTIVE_REPRESENTATION_ITEM"):
           strings = re.findall(r"'([^']*)'", body)
           if len(strings) >= 2:
               item_to_string[iid] = strings[1]

       # -------- 7) MEASURE_REPRESENTATION_ITEM('density measure', POSITIVE_RATIO_MEASURE(x), ...) --------
       item_to_density_raw = {}
       for iid, body in find_entities("MEASURE_REPRESENTATION_ITEM"):
           if "density measure" not in body.lower():
               continue
           m = re.search(r"POSITIVE_RATIO_MEASURE\s*\(\s*([0-9Ee\+\-\.]+)\s*\)", body)
           if m:
               try:
                   item_to_density_raw[iid] = float(m.group(1))
               except Exception:
                   pass

       # -------- 8) unit detection: if model uses millimetres, density is typically kg/mm^3 -> kg/m^3 --------
       uses_mm = ".MILLI.,.METRE." in text

       def convert_density_to_kg_m3(d: float) -> float:
           # 1 mm^3 = 1e-9 m^3 => kg/mm^3 * 1e9 = kg/m^3
           return d * 1e9 if uses_mm else d

       # -------- assemble per part --------
       result = {}
       for aspect_id, solid_id in aspect_to_solid.items():
           partname = id_to_partname.get(solid_id)
           if not partname:
               continue
           mat = None
           den = None

           # material name
           prop_name_id = aspect_to_prop_name.get(aspect_id)
           if prop_name_id is not None:
               repr_id = propdef_to_repr.get(prop_name_id)
               item_id = repr_to_item.get(repr_id) if repr_id is not None else None
               if item_id is not None:
                   mat = item_to_string.get(item_id)

           # density
           prop_den_id = aspect_to_prop_density.get(aspect_id)
           if prop_den_id is not None:
               repr_id = propdef_to_repr.get(prop_den_id)
               item_id = repr_to_item.get(repr_id) if repr_id is not None else None
               if item_id is not None:
                   raw = item_to_density_raw.get(item_id)
                   if raw is not None:
                       den = convert_density_to_kg_m3(raw)

           result[partname] = {"material": mat, "density": den}
       return result

   def _apply_step_materials_and_density_to_table(self, step_path: str):
       """
       Fill:
         - Material (col 1) with canonical DB material (after aliasing if rules exist)
         - Density (col 5) with kg/m³ as whole integer (authoritative: DB density if canonical exists)
         - Density unit (col 6) = "kg/m³"
         - Label (col 7) with the original STEP raw material string (or same as material if no alias match)

       Primary mapping: by part name (table col 0).
       Fallback mapping: by row index if names don't match / are not unique (e.g. "SOLID").
       """
       import src.data.step_file

       extracted_map = self._extract_materials_from_step_text(step_path)

       # store globally (optional)
       src.data.step_file.step_part_material_name = {}
       src.data.step_file.step_part_material_density = {}

       # deterministic-ish order for fallback mode
       extracted_items = [(k, v) for k, v in extracted_map.items()]

       t = self.parent.table_widget

       # Check if name-based matching is even possible (unique & actually matches)
       names = []
       for row in range(t.rowCount()):
           it = t.item(row, 0)
           names.append(it.text().strip() if it else "")

       name_is_useless = (len(set(names)) <= 1)  # e.g. all "SOLID"
       name_match_count = sum(1 for n in names if n in extracted_map)
       use_fallback = name_is_useless or (name_match_count == 0)

       # Get alias service if available
       alias_service = None
       try:
           if hasattr(self.parent, "button_handler") and hasattr(self.parent.button_handler, "alias_service"):
               alias_service = self.parent.button_handler.alias_service
       except Exception:
           alias_service = None

       # Helper: canonicalize + label
       def canonicalize_and_label(raw_mat: str):
           raw_mat = (raw_mat or "").strip()
           if not raw_mat:
               return "", ""
           if alias_service is None:
               return raw_mat, raw_mat
           try:
               return alias_service.canonicalize(raw_mat)
           except Exception:
               return raw_mat, raw_mat

       # Helper: prefer DB density for canonical material; else fallback to STEP density
       def density_kg_m3_authoritative(canonical_mat: str, step_den_kg_m3):
           den_val = None

           # 1) DB density if canonical exists in DB (DB is g/cm³)
           if canonical_mat:
               try:
                   from src.core.material_db import MaterialDB
                   db = MaterialDB()
                   d = db.get_density(canonical_mat)  # g/cm³ or None
                   if d is not None and str(d).strip() != "":
                       den_val = float(d) * 1000.0  # -> kg/m³
               except Exception:
                   den_val = None

           # 2) fallback to STEP density (already kg/m³ from your extractor)
           if den_val is None and step_den_kg_m3 is not None:
               try:
                   den_val = float(step_den_kg_m3)
               except Exception:
                   den_val = None

           return den_val

       self.co2.set_bulk_guard(True)
       t.blockSignals(True)
       try:
           if not use_fallback:
               # ---------- Name-based fill ----------
               for row in range(t.rowCount()):
                   name_item = t.item(row, 0)
                   if not name_item:
                       continue
                   partname = name_item.text().strip()
                   md = extracted_map.get(partname)
                   if not md:
                       continue

                   raw_mat = (md.get("material") or "").strip()
                   step_den = md.get("density", None)

                   canonical_mat, label_raw = canonicalize_and_label(raw_mat)

                   # Material (canonical) + Label (raw)
                   t.setItem(row, 1, QTableWidgetItem(canonical_mat))
                   t.setItem(row, 7, QTableWidgetItem(label_raw))

                   if canonical_mat:
                       src.data.step_file.step_part_material_name[partname] = canonical_mat

                   # Density (authoritative)
                   den_val = density_kg_m3_authoritative(canonical_mat, step_den)
                   if den_val is not None:
                       t.setItem(row, 5, QTableWidgetItem(str(int(round(den_val)))))  # whole integer
                       t.setItem(row, 6, QTableWidgetItem("kg/m³"))
                       src.data.step_file.step_part_material_density[partname] = float(den_val)
                   else:
                       t.setItem(row, 5, QTableWidgetItem(""))
                       t.setItem(row, 6, QTableWidgetItem("kg/m³"))

           else:
               # ---------- Fallback: row index fill ----------
               max_rows = min(t.rowCount(), len(extracted_items))
               for row in range(max_rows):
                   partname, md = extracted_items[row]

                   raw_mat = (md.get("material") or "").strip()
                   step_den = md.get("density", None)

                   canonical_mat, label_raw = canonicalize_and_label(raw_mat)

                   # Material (canonical) + Label (raw)
                   t.setItem(row, 1, QTableWidgetItem(canonical_mat))
                   t.setItem(row, 7, QTableWidgetItem(label_raw))

                   if canonical_mat:
                       src.data.step_file.step_part_material_name[partname] = canonical_mat

                   # Density (authoritative)
                   den_val = density_kg_m3_authoritative(canonical_mat, step_den)
                   if den_val is not None:
                       t.setItem(row, 5, QTableWidgetItem(str(int(round(den_val)))))  # whole integer
                       t.setItem(row, 6, QTableWidgetItem("kg/m³"))
                       src.data.step_file.step_part_material_density[partname] = float(den_val)
                   else:
                       t.setItem(row, 5, QTableWidgetItem(""))
                       t.setItem(row, 6, QTableWidgetItem("kg/m³"))

               if t.rowCount() != len(extracted_items):
                   print(
                       f"[STEP material fill] fallback used. table_rows={t.rowCount()} extracted_solids={len(extracted_items)}")

           # Make density/unit/label columns read-only
           for row in range(t.rowCount()):
               for col in (5, 6, 7):
                   it = t.item(row, col)
                   if it:
                       it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)

       finally:
           t.blockSignals(False)
           self.co2.set_bulk_guard(False)

   def load_and_read_step_file(self, read_step_file_with_names_colors):
      import src.data.step_file

      file_path, _ = QFileDialog.getOpenFileName(
          self.parent, "Select a STEP File", "", "STEP Files (*.step *.stp);;All Files (*)"
      )
      if not file_path:
          print("No file selected.")
          return None

      src.data.step_file.loaded_step_path = file_path
      print(f"Selected file: {file_path}")

      old_stdout = sys.stdout
      sys.stdout = open(os.devnull, "w")
      try:
          src.data.step_file.step_file = read_step_file_with_names_colors(file_path)
      finally:
          sys.stdout = old_stdout

      if src.data.step_file.step_file is None:
          print("STEP file could not be loaded.")
          return None

      # reset globals
      src.data.step_file.shapes = []
      src.data.step_file.shape_names = []
      src.data.step_file.solids = []
      src.data.step_file.solid_names = []
      src.data.step_file.colors = []
      src.data.step_file._exploded = False
      src.data.step_file._original_locations = []
      src.data.step_file.backup_shapes = []

      # populate shapes/names/colors
      for shape_label_color in src.data.step_file.step_file:
          label, c = src.data.step_file.step_file[shape_label_color]
          src.data.step_file.shapes.append(shape_label_color)
          src.data.step_file.shape_names.append(label)
          src.data.step_file.colors.append(c)

      self.parent.list_names = []
      self.parent.table_widget.clear()
      self.parent.table_widget.setHorizontalHeaderLabels(self.parent.header_labels)

      for num in range(len(src.data.step_file.shapes)):
          if src.data.step_file.shapes[num].ShapeType() == 2:
              self.parent.list_names.append(src.data.step_file.shape_names[num])
              src.data.step_file.solids.append(src.data.step_file.shapes[num])
              src.data.step_file.backup_shapes.append(src.data.step_file.shapes[num])
              src.data.step_file.solid_names.append(src.data.step_file.shape_names[num])

      self.parent.table_widget.setRowCount(len(self.parent.list_names))
      for i in range(len(self.parent.list_names)):
          self.parent.table_widget.setItem(i, 0, QTableWidgetItem(self.parent.list_names[i]))
          current_mat = QTableWidgetItem("")
          current_mat.setFlags(current_mat.flags() ^ QtCore.Qt.ItemIsEditable)
          self.parent.table_widget.setItem(i, 1, current_mat)

      self.parent.update()

      self._apply_step_materials_and_density_to_table(file_path)

      try:
          cur = self.parent.table_widget.currentRow()
          if cur < 0 and self.parent.table_widget.rowCount() > 0:
              self.parent.table_widget.setCurrentCell(0, 0)
              cur = 0
          if hasattr(self.parent, "button_handler"):
              self.parent.button_handler._sync_current_material_density_from_row(cur)
      except Exception:
          pass

      return file_path


   def _pretty_density_kg_m3(self, d: float) -> str:
       """
       Formats density nicely for UI.
       - If it's basically an integer (floating-point artifact), show as int (e.g. 7850)
       - Else show up to 3 decimals, trimming trailing zeros
       """
       if d is None:
           return ""

       try:
           d = float(d)
       except Exception:
           return str(d)

       nearest = round(d)
       # snap if within a tiny absolute tolerance
       if math.isclose(d, nearest, rel_tol=0.0, abs_tol=1e-6):
           return str(int(nearest))
       s = f"{d:.3f}".rstrip("0").rstrip(".")
       return s


class MaterialAliasService:
    """
    Stores rules: search_string -> target_material (must exist in MaterialDB).
    Applies rules to STEP raw material strings:
      - Material column gets canonical DB material (target)
      - Label column stores original raw string
    Persists rules to a small json file in src/data (same folder as your DB file).
    """
    RULES_FILENAME = "material_alias_rules.json"

    def __init__(self, parent):
        self.parent = parent
        self.rules = []  # list of dicts: {"search": "...", "target": "..."}
        self._load_rules_best_effort()

    def _rules_path(self) -> str:
        # put next to material_density.db (src/data)
        project_folder = os.path.dirname(os.path.dirname(__file__))  # .../src
        data_folder = os.path.join(project_folder, "data")
        return os.path.join(data_folder, self.RULES_FILENAME)

    def _load_rules_best_effort(self):
        path = self._rules_path()
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self.rules = [
                        {"search": str(x.get("search", "")).strip(), "target": str(x.get("target", "")).strip()}
                        for x in data if isinstance(x, dict)
                    ]
        except Exception:
            self.rules = []

    def save_rules_best_effort(self):
        path = self._rules_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.rules, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def get_rules(self):
        """Return a copy of rules for UI listing."""
        return [{"search": r.get("search", ""), "target": r.get("target", "")} for r in (self.rules or [])]

    def remove_rule_at(self, idx: int) -> bool:
        """Remove a rule by index (used by remove-only popup)."""
        try:
            if not isinstance(self.rules, list):
                self.rules = []
                return False
            if idx < 0 or idx >= len(self.rules):
                return False
            del self.rules[idx]
            return True
        except Exception:
            return False

    # compatibility name if you prefer calling it this from UI code
    def save_rules(self):
        self.save_rules_best_effort()

    def export_rules(self):
        # used by JSON export
        return [{"search": r.get("search", ""), "target": r.get("target", "")} for r in (self.rules or [])]

    def import_rules(self, rules_list):
        # used by JSON import
        if not isinstance(rules_list, list):
            return
        cleaned = []
        for x in rules_list:
            if not isinstance(x, dict):
                continue
            s = str(x.get("search", "")).strip()
            t = str(x.get("target", "")).strip()
            if s and t:
                cleaned.append({"search": s, "target": t})
        if cleaned:
            self.rules = cleaned
            self.save_rules_best_effort()

    def _target_exists_in_db(self, target: str) -> bool:
        try:
            from src.core.material_db import MaterialDB
            db = MaterialDB()
            mats = db.list_of_materials_in_db()
            mats_lower = {m.lower(): m for m in mats}
            return target.lower() in mats_lower
        except Exception:
            return False

    def _search_is_exact_db_material(self, search: str) -> bool:
        """
        Guardrail: disallow search strings that are EXACT matches of real DB materials.
        Prevents rules like "Copper" -> "Steel" that would hijack legitimate materials.
        Case-insensitive exact match only (substrings like "Nickel" are still allowed if Nickel
        is not a DB entry; but if Nickel IS a DB entry, exact "Nickel" becomes forbidden).
        """
        s = (search or "").strip()
        if not s:
            return False
        try:
            from src.core.material_db import MaterialDB
            db = MaterialDB()
            mats = db.list_of_materials_in_db() or []
            mats_lower = {m.lower() for m in mats if isinstance(m, str)}
            return s.lower() in mats_lower
        except Exception:
            # If DB can't be read, don't block adding rules (fail-open)
            return False

    def add_or_update_rule(self, search: str, target: str) -> (bool, str):
        search = (search or "").strip()
        target = (target or "").strip()
        if not search:
            return False, "Search string is empty."
        if not target:
            return False, "Target material is empty."
        if not self._target_exists_in_db(target):
            return False, "Target material does not exist in MaterialDB."

        if self._search_is_exact_db_material(search):
            return False, (
                "Search string is a valid MaterialDB material name.\n"
                "This is forbidden because it can hijack legitimate materials (e.g., Copper → Steel).\n"
                "Use a more specific substring (e.g., 'Nickel_' or 'Ni_' or 'Nickel-') instead."
            )

        # Update if same search exists (case-insensitive)
        for r in self.rules:
            if str(r.get("search", "")).strip().lower() == search.lower():
                r["search"] = search
                r["target"] = target
                self.save_rules_best_effort()
                return True, "Rule updated."

        self.rules.append({"search": search, "target": target})
        self.save_rules_best_effort()
        return True, "Rule added."

    def _match_rule(self, raw_label: str):
        """
        Matching:
          - case-insensitive substring
          - prefer longest search (more specific)
          - tie-break: earlier rule wins
        """
        s = (raw_label or "").strip()
        if not s:
            return None
        s_low = s.lower()

        best = None  # (len(search), -idx, rule)
        for idx, r in enumerate(self.rules or []):
            search = str(r.get("search", "")).strip()
            target = str(r.get("target", "")).strip()
            if not search or not target:
                continue
            if search.lower() in s_low:
                cand = (len(search), -idx, r)
                if best is None or cand > best:
                    best = cand

        return best[2] if best else None

    def canonicalize(self, raw_material_string: str):
        """
        Returns (canonical_material, label_raw)
        - If rule matches: canonical = rule.target, label = raw input
        - Else: canonical = raw input, label = raw input
        """
        raw = (raw_material_string or "").strip()
        if not raw:
            return "", ""

        r = self._match_rule(raw)
        if r is None:
            return raw, raw

        return str(r.get("target", "")).strip(), raw

    def _label_col_index(self, table) -> int:
        """
        Label column is right-most AFTER Density unit.
        Your current table has 7 cols: 0..6.
        Label should become col 7 (8th col). We assume it exists.
        If not, we return 7 anyway (caller should ensure the column exists).
        """
        return 7

    def apply_aliases_to_current_table(self, button_handler=None):
        """
        Re-parse all rows after user changes alias rules.
        Uses existing Label column as the raw source if present,
        otherwise falls back to current Material cell text.
        Updates density + unit.
        """
        from PyQt5.QtWidgets import QTableWidgetItem
        from PyQt5.QtCore import Qt

        t = getattr(self.parent, "table_widget", None)
        if t is None:
            return

        label_col = 7  # right-most after Density unit (col 6)

        # --- ensure label column exists ---
        if t.columnCount() <= label_col:
            t.setColumnCount(label_col + 1)

            if hasattr(self.parent, "header_labels"):
                hdrs = list(self.parent.header_labels)
                while len(hdrs) < t.columnCount():
                    hdrs.append("")
                hdrs[label_col] = "Label"
                self.parent.header_labels = hdrs
                t.setHorizontalHeaderLabels(hdrs)
            else:
                headers = [t.horizontalHeaderItem(i).text() if t.horizontalHeaderItem(i) else "" for i in
                           range(t.columnCount())]
                headers[label_col] = "Label"
                t.setHorizontalHeaderLabels(headers)

        co2 = getattr(button_handler, "co2_service", None) if button_handler is not None else None

        if co2 is not None:
            co2.set_bulk_guard(True)
        t.blockSignals(True)

        try:
            from src.core.material_db import MaterialDB
            db = MaterialDB()
            db.connect()

            for row in range(t.rowCount()):
                raw = ""
                label_item = t.item(row, label_col)
                if label_item and label_item.text().strip():
                    raw = label_item.text().strip()
                else:
                    mat_item = t.item(row, 1)
                    raw = mat_item.text().strip() if mat_item else ""

                canonical, label = self.canonicalize(raw)

                t.setItem(row, 1, QTableWidgetItem(canonical))
                t.setItem(row, label_col, QTableWidgetItem(label))

                density_kg_m3 = ""
                try:
                    d = db.get_density(canonical)  # g/cm3
                    if d is not None and str(d).strip() != "":
                        density_kg_m3 = str(int(round(float(d) * 1000.0)))
                except Exception:
                    density_kg_m3 = ""

                t.setItem(row, 5, QTableWidgetItem(density_kg_m3))
                t.setItem(row, 6, QTableWidgetItem("kg/m³"))

                for c in (5, 6, label_col):
                    it = t.item(row, c)
                    if it:
                        it.setFlags(it.flags() & ~Qt.ItemIsEditable)

        finally:
            t.blockSignals(False)
            if co2 is not None:
                co2.set_bulk_guard(False)

        if co2 is not None:
            co2.recompute_all_co2()


class SetLabelDialog(QDialog):
    """
    Popup for adding/updating alias rules.
    Two inputs: search string and target string.
    """
    def __init__(self, parent, alias_service: MaterialAliasService, button_handler):
        super().__init__(parent)
        self.alias_service = alias_service
        self.button_handler = button_handler

        self.setWindowTitle("Set Label (Material Alias)")
        layout = QFormLayout()
        self.setLayout(layout)

        self.search_box = QLineEdit()
        self.target_box = QLineEdit()
        self.search_box.setPlaceholderText("Search string (e.g., Nickel)")
        self.target_box.setPlaceholderText("Target DB material (e.g., Nickel)")

        layout.addRow("Search string:", self.search_box)
        layout.addRow("Target material:", self.target_box)

        btn_row = QHBoxLayout()
        self.btn_apply = QPushButton("Add/Update rule + Apply now")
        self.btn_close = QPushButton("Close")
        btn_row.addWidget(self.btn_apply)
        btn_row.addWidget(self.btn_close)
        layout.addRow(btn_row)

        self.btn_apply.clicked.connect(self._apply)
        self.btn_close.clicked.connect(self.close)

    def _apply(self):
        search = self.search_box.text().strip()
        target = self.target_box.text().strip()
        ok, msg_text = self.alias_service.add_or_update_rule(search, target)

        msg = QMessageBox(self)
        msg.setWindowTitle("Set Label")
        if ok:
            msg.setIcon(QMessageBox.Information)
            msg.setText(msg_text + "\n\nRe-applying aliases to the table now.")
            msg.exec()
            self.alias_service.apply_aliases_to_current_table(self.button_handler)
        else:
            msg.setIcon(QMessageBox.Warning)
            msg.setText(msg_text)
            msg.exec()


class LabelRulesEditorWindow(QDialog):
    """
    Remove-only editor for material label/alias rules.
    Does NOT allow adding new rules.
    """
    def __init__(self, handler):
        super().__init__(handler.parent)
        self.handler = handler
        self.setWindowTitle("Edit Label rules (remove only)")
        self.resize(720, 420)

        layout = QVBoxLayout()
        self.setLayout(layout)

        layout.addWidget(QLabel("Select one or more rules and click Remove. Adding new rules is disabled here."))

        self.table = QTableWidget(self)
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["Search string", "Target material"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        self.remove_btn = QPushButton("Remove selected")
        self.remove_btn.clicked.connect(self._remove_selected)
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.close)
        btn_row.addWidget(self.remove_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.close_btn)
        layout.addLayout(btn_row)

        self._reload()

    def _reload(self):
        svc = getattr(self.handler, "alias_service", None)
        rules = []
        if svc is not None:
            try:
                rules = svc.get_rules() or []
            except Exception:
                rules = []

        self.table.setRowCount(len(rules))
        for r, rule in enumerate(rules):
            s = str(rule.get("search", "") if isinstance(rule, dict) else "")
            t = str(rule.get("target", "") if isinstance(rule, dict) else "")
            self.table.setItem(r, 0, QTableWidgetItem(s))
            self.table.setItem(r, 1, QTableWidgetItem(t))

        self.table.resizeColumnsToContents()

    def _remove_selected(self):
        svc = getattr(self.handler, "alias_service", None)
        if svc is None:
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Warning)
            msg.setText("Alias service not found on handler (handler.alias_service).")
            msg.exec()
            return

        rows = sorted({idx.row() for idx in self.table.selectionModel().selectedRows()}, reverse=True)
        if not rows:
            return

        removed = 0
        for row in rows:
            try:
                # remove by index (stable + simple)
                if svc.remove_rule_at(row):
                    removed += 1
            except Exception:
                pass

        try:
            svc.save_rules()
        except Exception:
            pass

        # Re-apply aliases to current table so materials/labels stay consistent
        try:
            svc.apply_aliases_to_current_table(self.handler)
        except Exception:
            pass

        self._reload()

        msg = QMessageBox(self)
        msg.setWindowTitle("Label rules")
        msg.setText(f"Removed {removed} rule(s).")
        msg.exec()


class ProjectJsonService:
   def __init__(self, parent, co2_service: Co2Service):
       self.parent = parent
       self.co2 = co2_service

   def export_project_json(self):
       import src.data.step_file
       if not src.data.step_file.step_file:
           msg = QMessageBox()
           msg.setText("Load a STEP file first before exporting project JSON.")
           msg.exec()
           return

       path, _ = QFileDialog.getSaveFileName(
           self.parent, "Export Project JSON", "", "JSON Files (*.json);;All Files (*)"
       )
       if not path:
           return
       if not path.lower().endswith(".json"):
           path += ".json"

       from src.core.material_db import MaterialDB
       db = MaterialDB()
       db.connect()

       data = {"format": "character-generator-project-v2", "parts": [], "alias_rules": []}

       # export current alias rules (best-effort)
       try:
           if hasattr(self.parent, "button_handler") and hasattr(self.parent.button_handler, "alias_service"):
               data["alias_rules"] = self.parent.button_handler.alias_service.export_rules()
       except Exception:
           data["alias_rules"] = []

       rows = self.parent.table_widget.rowCount()
       for r in range(rows):
           name_item = self.parent.table_widget.item(r, 0)
           if not name_item:
               continue
           partname = name_item.text().strip()
           if not partname:
               continue

           mat_item = self.parent.table_widget.item(r, 1)
           proc_item = self.parent.table_widget.item(r, 2)
           loc_item = self.parent.table_widget.item(r, 3)

           mat = mat_item.text().strip() if mat_item else ""
           proc = proc_item.text().strip() if proc_item else ""
           loc = loc_item.text().strip() if loc_item else ""

           dens = None
           if mat:
               try:
                   dens = float(db.get_density(mat))
               except Exception:
                   dens = None
           if dens is None:
               dens = getattr(src.data.step_file, "step_part_material_density", {}).get(partname, None)

           dens_item = self.parent.table_widget.item(r, 5)
           densu_item = self.parent.table_widget.item(r, 6)

           dens_table = None
           if dens_item and dens_item.text().strip() != "":
               try:
                   dens_table = float(dens_item.text().strip())
               except Exception:
                   dens_table = None

           densu = densu_item.text().strip() if densu_item else ""

           label_item = self.parent.table_widget.item(r, 7)
           label = label_item.text().strip() if label_item else ""

           data["parts"].append({
               "row": r,  # <- preserves duplicates and order
               "name": partname,
               "material": mat,
               "density": dens_table,
               "density_unit": densu,
               "label": label,
               "process": proc,
               "location": loc
           })

       with open(path, "w", encoding="utf-8") as f:
           json.dump(data, f, indent=2, ensure_ascii=False)

       msg = QMessageBox()
       msg.setText("Project JSON exported.")
       msg.exec()

   def import_project_json(self):
       import src.data.step_file

       if not getattr(src.data.step_file, "current_lcia", None):
           msg = QMessageBox(self.parent)
           msg.setIcon(QMessageBox.Warning)
           msg.setWindowTitle("LCIA not selected")
           msg.setText("Select an LCIA method first (Edit → Select LCIA-method) before importing project JSON.")
           msg.exec()
           return

       if not src.data.step_file.step_file:
           msg = QMessageBox()
           msg.setText("Load a STEP file first, then import project JSON.")
           msg.exec()
           return

       path, _ = QFileDialog.getOpenFileName(
           self.parent, "Import Project JSON", "", "JSON Files (*.json);;All Files (*)"
       )
       if not path:
           return

       try:
           with open(path, "r", encoding="utf-8") as f:
               data = json.load(f)
       except Exception as e:
           msg = QMessageBox()
           msg.setText(f"Failed to read JSON: {e}")
           msg.exec()
           return

       try:
           rules = data.get("alias_rules", None)
           if rules is not None and hasattr(self.parent, "button_handler") and hasattr(self.parent.button_handler, "alias_service"):
               self.parent.button_handler.alias_service.import_rules(rules)
       except Exception:
           pass

       parts = data.get("parts", None)

       # v1 (bad): dict keyed by name
       # v2 (good): list with row index
       if isinstance(parts, dict):
           # old format; duplicates were already lost at export time
           parts_list = []
           for name, payload in parts.items():
               payload = dict(payload or {})
               payload["name"] = name
               parts_list.append(payload)
       elif isinstance(parts, list):
           parts_list = parts
       else:
           msg = QMessageBox()
           msg.setText("Invalid JSON format: 'parts' must be a list (v2) or dict (v1).")
           msg.exec()
           return

       # Map name -> list of rows (supports duplicates like "SOLID")
       name_to_rows = {}
       for r in range(self.parent.table_widget.rowCount()):
           name_item = self.parent.table_widget.item(r, 0)
           if not name_item:
               continue
           n = name_item.text().strip()
           if not n:
               continue
           name_to_rows.setdefault(n, []).append(r)

       # We will consume rows in order for duplicate names
       name_to_rows_cursor = {k: 0 for k in name_to_rows.keys()}

       if not hasattr(src.data.step_file, "json_part_material_density"):
           src.data.step_file.json_part_material_density = {}
       if not hasattr(src.data.step_file, "json_part_material_name"):
           src.data.step_file.json_part_material_name = {}

       imported = 0
       skipped = 0

       # bulk update (no itemChanged spam)
       self.co2.set_bulk_guard(True)
       self.parent.table_widget.blockSignals(True)

       try:
           for payload in parts_list:
               if not isinstance(payload, dict):
                   skipped += 1
                   continue

               # Prefer row-based matching (v2)
               row = payload.get("row", None)
               if isinstance(row, int) and 0 <= row < self.parent.table_widget.rowCount():
                   r = row
               else:
                   # fallback: name-based (v1)
                   partname = str(payload.get("name", "")).strip()
                   if not partname:
                       skipped += 1
                       continue

                   # match first row with that name (duplicates can't be recovered in v1 anyway)
                   r = None
                   for rr in range(self.parent.table_widget.rowCount()):
                       it = self.parent.table_widget.item(rr, 0)
                       if it and it.text().strip() == partname:
                           r = rr
                           break
                   if r is None:
                       skipped += 1
                       continue

               mat = str(payload.get("material", "")).strip()
               proc = str(payload.get("process", "")).strip()
               loc = str(payload.get("location", "")).strip()
               dens = payload.get("density", None)
               densu = str(payload.get("density_unit", "")).strip()
               label = str(payload.get("label", "")).strip()

               # write empties too
               self.parent.table_widget.setItem(r, 1, QTableWidgetItem(mat))
               self.parent.table_widget.setItem(r, 2, QTableWidgetItem(proc))
               self.parent.table_widget.setItem(r, 3, QTableWidgetItem(loc))

               # density col 5, unit col 6
               if dens is None or str(dens).strip() == "":
                   self.parent.table_widget.setItem(r, 5, QTableWidgetItem(""))
               else:
                   try:
                       self.parent.table_widget.setItem(
                           r, 5, QTableWidgetItem(str(int(round(float(dens)))))  # whole int
                       )
                   except Exception:
                       self.parent.table_widget.setItem(r, 5, QTableWidgetItem(""))

               self.parent.table_widget.setItem(r, 6, QTableWidgetItem(densu))
               self.parent.table_widget.setItem(r, 7, QTableWidgetItem(label))

               imported += 1
       finally:
           self.parent.table_widget.blockSignals(False)
           self.co2.set_bulk_guard(False)

       try:
           if hasattr(self.parent, "button_handler") and hasattr(self.parent.button_handler, "alias_service"):
               self.parent.button_handler.alias_service.apply_aliases_to_current_table(self.parent.button_handler)
       except Exception:
           pass

       # single recompute pass
       self.co2.recompute_all_co2()
       msg = QMessageBox()
       msg.setText(f"Project JSON imported.\nApplied: {imported}\nUnmatched parts skipped: {skipped}")
       msg.exec()

   def export_external_json(self):
       """
       External export: exports main table columns 0..4:
         Name, Material, Process, Location, Co2
       No internal stuff (density/unit/label/alias rules).
       """
       import src.data.step_file

       if not src.data.step_file.step_file:
           msg = QMessageBox()
           msg.setText("Load a STEP file first before exporting.")
           msg.exec()
           return

       path, _ = QFileDialog.getSaveFileName(
           self.parent, "Export External JSON", "", "JSON Files (*.json);;All Files (*)"
       )
       if not path:
           return
       if not path.lower().endswith(".json"):
           path += ".json"

       t = self.parent.table_widget

       data = {
           "format": "character-generator-external-v1",
           "columns": ["Name", "Material", "Process", "Location", "Co2"],
           "rows": []
       }

       for r in range(t.rowCount()):
           row_obj = {
               "row": r,
               "name": (t.item(r, 0).text().strip() if t.item(r, 0) else ""),
               "material": (t.item(r, 1).text().strip() if t.item(r, 1) else ""),
               "process": (t.item(r, 2).text().strip() if t.item(r, 2) else ""),
               "location": (t.item(r, 3).text().strip() if t.item(r, 3) else ""),
               "co2": None,
           }

           co2_item = t.item(r, 4)
           if co2_item and co2_item.text().strip() != "":
               try:
                   row_obj["co2"] = float(co2_item.text().strip())
               except Exception:
                   # keep as raw string if it's not parseable
                   row_obj["co2"] = co2_item.text().strip()

           data["rows"].append(row_obj)

       with open(path, "w", encoding="utf-8") as f:
           json.dump(data, f, indent=2, ensure_ascii=False)

       msg = QMessageBox()
       msg.setText("External JSON exported.")
       msg.exec()


class ExplodedViewService:
   def __init__(self, parent):
      self.parent = parent

   def showExplodedView(self):
      import src.data.step_file
      shapes = getattr(src.data.step_file, "shapes", None)
      if not shapes:
          print("error: no shapes loaded")
          return

      if getattr(src.data.step_file, "_exploded", False):
          print("Exploded view already active; ignoring.")
          return

      src.data.step_file._backup_shapes_for_explode = list(src.data.step_file.shapes)
      src.data.step_file._exploded = True

      # NOTE: keep OCC imports at top of file
      for i, shape in enumerate(src.data.step_file.shapes):
          if shape.ShapeType() != 2:
              continue
          props = GProp_GProps()
          brepgprop.VolumeProperties(shape, props)
          x, y, z = props.CentreOfMass().Coord()
          T = gp_Trsf()
          T.SetTranslation(gp_Vec(5 * x, 5 * y, 5 * z))
          loc = TopLoc_Location(T)
          src.data.step_file.shapes[i] = shape.Moved(loc)

      src.data.step_file.solids = [s for s in src.data.step_file.shapes if s.ShapeType() == 2]
      self.parent.update()

   def resetExplodedView(self):
      import src.data.step_file
      if not getattr(src.data.step_file, "_exploded", False):
          print("Exploded view is not active; ignoring reset.")
          return

      backup = getattr(src.data.step_file, "_backup_shapes_for_explode", None)
      if not backup:
          print("error: exploded flag set but no backup available")
          return

      src.data.step_file.shapes = list(backup)
      src.data.step_file.solids = [s for s in src.data.step_file.shapes if s.ShapeType() == 2]
      src.data.step_file._exploded = False
      src.data.step_file._backup_shapes_for_explode = []
      self.parent.update()


class UiWindowsService:
   def __init__(self, parent):
      self.parent = parent

   def choose_lcia(self, handler):
      handler.lcia_window = LciaWindow(handler)
      handler.lcia_window.setFixedWidth(1400)
      handler.lcia_window.setFixedHeight(1400)
      handler.lcia_window.show()

   def choose_co2(self, handler):
      handler.co2_window = co2Window(handler)

   def choose_location(self, handler):
      import src.data.step_file
      handler.location_window = LocationWindow(handler)
      if src.data.step_file.current_material:
          handler.location_window.setFixedWidth(1000)
          handler.location_window.setFixedHeight(1000)
          handler.location_window.show()

   def choose_process(self, handler):
      import src.data.step_file
      handler.process_window = ProcessWindow(handler)
      if src.data.step_file.current_lcia:
          handler.process_window.setFixedWidth(1400)
          handler.process_window.setFixedHeight(1400)
          handler.process_window.show()

   def choose_first_part(self, handler):
      import src.data.step_file
      handler.part_window = PartWindow(handler)
      if src.data.step_file.step_file:
          handler.part_window.setFixedWidth(400)
          handler.part_window.setFixedHeight(400)
          handler.part_window.show()

   def choosePart(self, handler):
      handler.material_window = MaterialWindow(handler)
      handler.material_window.setFixedHeight(1000)
      handler.material_window.setFixedWidth(1000)
      handler.material_window.show()
      handler.main_table_update()

   def editDB(self, handler):
      db_viewer = DatabaseViewer()
      db_viewer.exec_()


class DeferredInstaller:
   """
   Utility: retry-install hooks until a widget exists.
   """
   def __init__(self, parent, tries=50, interval_ms=50):
       self.parent = parent
       self.tries = tries
       self.interval_ms = interval_ms

   def run(self, install_fn, is_done_fn, warn_msg="Warning: deferred install failed."):
       def _tick(tries_left):
           install_fn()
           if is_done_fn():
               return
           if tries_left <= 0:
               print(warn_msg)
               return
           QtCore.QTimer.singleShot(self.interval_ms, lambda: _tick(tries_left - 1))

       QtCore.QTimer.singleShot(0, lambda: _tick(self.tries))


class RowSyncService:
   """
   Keeps src.data.step_file.current_material/current_density synchronized with the selected row.
   This makes STEP/JSON autofill behave like manual selection.
   """
   def __init__(self, parent):
       self.parent = parent
       self._installed = False

   def install_once(self):
       if self._installed:
           return
       table = getattr(self.parent, "table_widget", None)
       if table is None:
           return

       table.currentCellChanged.connect(self._on_current_cell_changed)
       self._installed = True
       print("RowSyncService installed (currentCellChanged).")

   def is_installed(self) -> bool:
       return bool(self._installed)

   def _on_current_cell_changed(self, row, col, prev_row, prev_col):
       self.sync_from_row(row)

   def sync_from_row(self, row: int):
       import src.data.step_file
       from src.core.material_db import MaterialDB

       t = getattr(self.parent, "table_widget", None)
       if t is None:
           return
       if row < 0 or row >= t.rowCount():
           return

       # Material in main table col 1
       mat_item = t.item(row, 1)
       material = mat_item.text().strip() if mat_item and mat_item.text() else ""

       # Always keep list-shape consistent
       src.data.step_file.current_material = [material]

       # Density in UI col 5 is kg/m^3. Convert -> g/cm^3 string for current_density.
       density_g_cm3 = ""
       den_item = t.item(row, 5)
       if den_item and den_item.text().strip():
           try:
               density_kg_m3 = float(den_item.text().strip())
               density_g_cm3 = str(density_kg_m3 / 1000.0)
           except Exception:
               density_g_cm3 = ""

       # fallback to DB (DB returns g/cm^3)
       if (not density_g_cm3) and material:
           try:
               db = MaterialDB()
               db.connect()
               d = db.get_density(material)
               if d is not None:
                   density_g_cm3 = str(float(d))
           except Exception:
               pass

       src.data.step_file.current_density = [density_g_cm3]


class RowClipboardService:
   """
   Ctrl+C / Ctrl+V row payload handling.
   Copies: material, process, location, and DENSITY (from visible density column if possible).
   Pastes: overwrites current row, including empty values, and recomputes CO2 for that row.
   """
   _CG_CLIP_PREFIX = "CHAR_GEN_ROW_V1:"

   def __init__(self, parent, co2_service):
       self.parent = parent
       self.co2_service = co2_service
       self._installed = False
       self._sc_copy = None
       self._sc_paste = None

   def install_shortcuts_once(self):
       if self._installed:
           return
       table = getattr(self.parent, "table_widget", None)
       if table is None:
           return

       self._sc_copy = QShortcut(QKeySequence.Copy, table)
       self._sc_copy.activated.connect(self.copy_current_row_payload)

       self._sc_paste = QShortcut(QKeySequence.Paste, table)
       self._sc_paste.activated.connect(self.paste_to_current_row_payload)

       self._installed = True
       print("RowClipboardService installed (Ctrl+C / Ctrl+V).")

   def is_installed(self) -> bool:
       return bool(self._installed)

   def _ensure_density_maps(self):
       import src.data.step_file
       if not hasattr(src.data.step_file, "json_part_material_density"):
           src.data.step_file.json_part_material_density = {}
       if not hasattr(src.data.step_file, "json_part_material_name"):
           src.data.step_file.json_part_material_name = {}

   def _get_partname_for_row(self, row: int) -> str:
       t = getattr(self.parent, "table_widget", None)
       if t is None:
           return ""
       it = t.item(row, 0)
       return it.text().strip() if it and it.text() else ""

   def _get_cell_text(self, row: int, col: int) -> str:
       t = getattr(self.parent, "table_widget", None)
       if t is None:
           return ""
       it = t.item(row, col)
       return it.text() if it else ""

   def _effective_density_g_cm3_for_part(self, partname: str, material: str):
       """
       Returns density in g/cm^3 if possible.
       Priority:
         1) json_part_material_density[partname]
         2) DB density for material
         3) step_part_material_density[partname] (best-effort normalize)
       """
       import src.data.step_file
       self._ensure_density_maps()

       dmap = getattr(src.data.step_file, "json_part_material_density", {})
       if partname in dmap:
           try:
               return float(dmap[partname])
           except Exception:
               pass

       if material:
           try:
               from src.core.material_db import MaterialDB
               db = MaterialDB()
               db.connect()
               d = db.get_density(material)
               if d is not None:
                   return float(d)
           except Exception:
               pass

       sdmap = getattr(src.data.step_file, "step_part_material_density", {})
       if partname in sdmap:
           try:
               d = float(sdmap[partname])
               # if it's kg/m^3 scale, convert -> g/cm^3
               if d > 50.0:
                   d = d / 1000.0
               return d
           except Exception:
               pass

       return None

   def copy_current_row_payload(self):
       t = getattr(self.parent, "table_widget", None)
       if t is None:
           return
       row = t.currentRow()
       if row < 0:
           return

       partname = self._get_partname_for_row(row)
       if not partname:
           return

       material = self._get_cell_text(row, 1).strip()
       process = self._get_cell_text(row, 2).strip()
       location = self._get_cell_text(row, 3).strip()

       # Prefer visible Density column (col 5, kg/m^3) -> payload g/cm^3
       dens_cell = self._get_cell_text(row, 5).strip()
       density_unit = self._get_cell_text(row, 6).strip()
       dens_g_cm3 = None
       if dens_cell != "":
           try:
               dens_g_cm3 = float(dens_cell) / 1000.0
           except Exception:
               dens_g_cm3 = None

       # fallback to hidden effective density
       if dens_g_cm3 is None:
           dens_g_cm3 = self._effective_density_g_cm3_for_part(partname, material)

       payload = {
           "material": material,
           "density_g_cm3": dens_g_cm3,
           "density_unit": density_unit,
           "process": process,
           "location": location
       }
       text = self._CG_CLIP_PREFIX + json.dumps(payload, ensure_ascii=False)
       QApplication.clipboard().setText(text)


   def paste_to_current_row_payload(self):
       clip = QApplication.clipboard().text() or ""
       if not clip.startswith(self._CG_CLIP_PREFIX):
           return
       try:
           payload = json.loads(clip[len(self._CG_CLIP_PREFIX):])
       except Exception:
           return

       t = getattr(self.parent, "table_widget", None)
       if t is None:
           return
       row = t.currentRow()
       if row < 0:
           return

       partname = self._get_partname_for_row(row)
       if not partname:
           return

       self._ensure_density_maps()
       import src.data.step_file

       material = str(payload.get("material", ""))
       process = str(payload.get("process", ""))
       location = str(payload.get("location", ""))
       dens_g_cm3 = payload.get("density_g_cm3", None)
       density_unit = str(payload.get("density_unit", "")).strip()

       # convert g/cm^3 -> kg/m^3 integer string for UI col 5
       density_kg_m3_str = ""
       if dens_g_cm3 is not None and not (isinstance(dens_g_cm3, str) and dens_g_cm3.strip() == ""):
           try:
               density_kg_m3_str = str(int(round(float(dens_g_cm3) * 1000.0)))
           except Exception:
               density_kg_m3_str = ""

       # bulk guard to avoid recompute storms
       self.co2_service.set_bulk_guard(True)
       t.blockSignals(True)
       try:
           t.setItem(row, 1, QTableWidgetItem(material))
           t.setItem(row, 2, QTableWidgetItem(process))
           t.setItem(row, 3, QTableWidgetItem(location))
           t.setItem(row, 5, QTableWidgetItem(density_kg_m3_str))
           t.setItem(row, 6, QTableWidgetItem(density_unit))

           # keep hidden maps in sync
           dmap = src.data.step_file.json_part_material_density
           nmap = src.data.step_file.json_part_material_name
           nmap[partname] = material

           if dens_g_cm3 is None or (isinstance(dens_g_cm3, str) and dens_g_cm3.strip() == ""):
               dmap.pop(partname, None)
           else:
               try:
                   dmap[partname] = float(dens_g_cm3)
               except Exception:
                   dmap.pop(partname, None)
       finally:
           t.blockSignals(False)
           self.co2_service.set_bulk_guard(False)

       # recompute only this row
       self.co2_service.recompute_co2_for_row(row)


class MaterialProcessBatchConvertService:
    """
    Batch-convert (process+location+density/material payload) across rows that share the same material.
    Uses existing RowClipboardService copy/paste.
    """

    def __init__(self, parent, row_clipboard_service, co2_service):
        self.parent = parent
        self.clip = row_clipboard_service
        self.co2 = co2_service

    def batch_convert_from_selected_row(self):
        t = getattr(self.parent, "table_widget", None)
        if t is None:
            return

        src_row = t.currentRow()
        if src_row < 0:
            msg = QMessageBox(self.parent)
            msg.setWindowTitle("Batch convert")
            msg.setText("Select a part row first.")
            msg.exec()
            return

        # Template material is whatever is currently in Material column (col 1)
        src_mat_item = t.item(src_row, 1)
        src_material = src_mat_item.text().strip() if src_mat_item and src_mat_item.text() else ""
        if not src_material:
            msg = QMessageBox(self.parent)
            msg.setWindowTitle("Batch convert")
            msg.setText("Selected row has no material. Assign a material first.")
            msg.exec()
            return

        # Confirm
        msg = QMessageBox(self.parent)
        msg.setWindowTitle("Batch convert")
        msg.setIcon(QMessageBox.Question)
        msg.setText(f"Batch-convert all parts with material '{src_material}' to the same process + location as the selected row?")
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        res = msg.exec()
        if res != QMessageBox.Yes:
            return

        # Save clipboard so we don't destroy user clipboard contents
        old_clip = QApplication.clipboard().text() or ""

        # Build list of target rows (same material, excluding source row is fine either way)
        src_material_low = src_material.lower()
        target_rows = []
        for r in range(t.rowCount()):
            it = t.item(r, 1)
            mat = it.text().strip() if it and it.text() else ""
            if mat.lower() == src_material_low:
                target_rows.append(r)

        if not target_rows:
            done = QMessageBox(self.parent)
            done.setWindowTitle("Batch convert")
            done.setText("No matching rows found.")
            done.exec()
            return

        # Copy payload from template row using your existing service
        t.setCurrentCell(src_row, 0)  # ensure currentRow aligns
        self.clip.copy_current_row_payload()

        # Bulk guard: we will paste many rows; do not recompute per paste (paste already recomputes per row)
        # We'll temporarily silence recompute inside paste by using bulk_guard, and do one pass at the end.
        self.co2.set_bulk_guard(True)
        t.blockSignals(True)

        applied = 0
        try:
            for r in target_rows:
                # Select row, then paste payload
                t.setCurrentCell(r, 0)

                # OPTIONAL: clear process/location/co2-per-unit just before paste (your earlier “flush on overwrite” idea).
                # This prevents intermediate invalid state when signals are enabled.
                # (We are signals-blocked anyway, but keeping this makes behavior deterministic.)
                t.setItem(r, 2, QTableWidgetItem(""))
                t.setItem(r, 3, QTableWidgetItem(""))
                t.setItem(r, 4, QTableWidgetItem(""))

                self.clip.paste_to_current_row_payload()
                applied += 1
        finally:
            t.blockSignals(False)
            self.co2.set_bulk_guard(False)

            # restore clipboard
            QApplication.clipboard().setText(old_clip)

        # One clean recompute pass (recommended; paste_to_current_row_payload recomputes per row,
        # but we bulk-guarded it so that recompute_co2_for_row should have done nothing).
        self.co2.recompute_all_co2()

        done = QMessageBox(self.parent)
        done.setWindowTitle("Batch convert")
        done.setText(f"Applied to {applied} row(s) with material '{src_material}'.")
        done.exec()


class ButtonHandler:
   def __init__(self, parent):
       self.parent = parent

       # compose services
       self.co2_service = Co2Service(parent)
       self.row_clipboard_service = RowClipboardService(parent, self.co2_service)
       self.step_service = StepImportService(parent, self.co2_service)
       self.json_service = ProjectJsonService(parent, self.co2_service)
       self.exploded_service = ExplodedViewService(parent)
       self.ui_service = UiWindowsService(parent)
       self.alias_service = MaterialAliasService(parent)
       self.row_sync = RowSyncService(parent)
       self.row_clip = RowClipboardService(parent, self.co2_service)
       self.batch_convert_service = MaterialProcessBatchConvertService(parent, self.row_clipboard_service, self.co2_service)
       self.heatmap_service = HeatmapService(parent, co2_service=self.co2_service)

       # windows
       self.material_window = None
       self.lcia_window = None
       self.location_window = None
       self.process_window = None
       self.part_window = None
       self.co2_window = None

       # deferred installs (table_widget often not ready in __init__)
       installer = DeferredInstaller(parent)
       installer.run(
           install_fn=self.row_clip.install_shortcuts_once,
           is_done_fn=self.row_clip.is_installed,
           warn_msg="Warning: could not install Ctrl+C/Ctrl+V shortcuts (table_widget not found)."
       )
       installer.run(
           install_fn=self.row_sync.install_once,
           is_done_fn=self.row_sync.is_installed,
           warn_msg="Warning: could not install row sync hook (table_widget not found)."
       )

   def load_and_read_step_file(self):
       return self.step_service.load_and_read_step_file(read_step_file_with_names_colors)

   def export_project_json(self):
       return self.json_service.export_project_json()

   def export_external_json(self):
       return self.json_service.export_external_json()

   def import_project_json(self):
       return self.json_service.import_project_json()

   # CO2 hooks
   def on_main_table_item_changed(self, item):
       return self.co2_service.on_main_table_item_changed(item)

   def recompute_all_co2(self):
       return self.co2_service.recompute_all_co2()

   # exploded view
   def showExplodedView(self):
       return self.exploded_service.showExplodedView()

   def resetExplodedView(self):
       return self.exploded_service.resetExplodedView()

   def toggle_co2_density_heatmap(self):
       return self.heatmap_service.toggle_density_heatmap()

   def toggle_co2_total_heatmap(self):
       return self.heatmap_service.toggle_total_heatmap()

   # UI windows
   def choose_lcia(self):
       return self.ui_service.choose_lcia(self)

   def choose_co2(self):
       return self.ui_service.choose_co2(self)

   def choose_location(self):
       return self.ui_service.choose_location(self)

   def choose_process(self):
       return self.ui_service.choose_process(self)

   def choose_first_part(self):
       return self.ui_service.choose_first_part(self)

   def choosePart(self):
       return self.ui_service.choosePart(self)

   def editDB(self):
       return self.ui_service.editDB(self)

   def set_label(self):
       dlg = SetLabelDialog(self.parent, self.alias_service, self)
       dlg.exec()

   def open_set_label(self):
       # keep your existing Set Label popup trigger
       return self.ui_service.open_set_label(self) if hasattr(self, "ui_service") else None

   def open_edit_label_rules(self):
       # remove-only editor popup
       dlg = LabelRulesEditorWindow(self)
       dlg.exec()

   # keep existing behavior (minimal)
   def main_table_update(self):
       import src.data.step_file
       selected_row = self.parent.table_widget.currentRow()
       if src.data.step_file.current_lcia:
           self.parent.line_above_table.setText(
               str(src.data.step_file.current_lcia[1] + " " +
                   src.data.step_file.current_lcia[2] + " " +
                   src.data.step_file.current_lcia[3])
           )

       if selected_row > -1 and len(src.data.step_file.shapes) > 0:
           if len(src.data.step_file.current_material) < 1:
               src.data.step_file.current_material.append('')
           if len(src.data.step_file.current_density) < 1:
               src.data.step_file.current_density.append('')
           self.parent.table_widget.setItem(
               selected_row, 1, QTableWidgetItem(src.data.step_file.current_material[0])
           )

   def copy_current_row_payload(self):
       return self.row_clip.copy_current_row_payload()

   def paste_to_current_row_payload(self):
       return self.row_clip.paste_to_current_row_payload()

   def batch_convert_material_process(self):
       return self.batch_convert_service.batch_convert_from_selected_row()
