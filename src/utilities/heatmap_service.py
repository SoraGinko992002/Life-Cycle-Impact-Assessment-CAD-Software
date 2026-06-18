import re
from PyQt5.QtWidgets import QMessageBox
from OCC.Core.Quantity import Quantity_Color, Quantity_TOC_RGB

import src.data.step_file
import src.core.bw25


class HeatmapService:
    """
    Toggle viewer heatmaps by overwriting src.data.step_file.colors[] (MainWindow.update() uses it).

    Modes:
      - "density": CO2 per kg (CO2/kg) based on selected activity + LCIA
      - "total":   Total CO2 per part (reads main table col 4)

    Only one mode can be active at a time.
    """

    def __init__(self, parent, co2_service=None):
        self.parent = parent
        self.co2_service = co2_service

        if not hasattr(src.data.step_file, "_heatmap_mode"):
            src.data.step_file._heatmap_mode = None  # None | "density" | "total"
        if not hasattr(src.data.step_file, "_heatmap_prev_colors"):
            src.data.step_file._heatmap_prev_colors = None

    # -------------------- helpers --------------------
    def _lcia_tuple_or_none(self):
        l = getattr(src.data.step_file, "current_lcia", None)
        if not l or len(l) < 4:
            return None
        return (l[0], l[1], l[2], l[3])

    def _solid_shape_indices(self):
        shapes = getattr(src.data.step_file, "shapes", []) or []
        idxs = []
        for i, s in enumerate(shapes):
            try:
                if s.ShapeType() == 2:
                    idxs.append(i)
            except Exception:
                pass
        return idxs

    def _heat_color_for_ratio(self, ratio: float) -> Quantity_Color:
        PURPLE = Quantity_Color(0.50, 0.00, 0.50, Quantity_TOC_RGB)
        RED    = Quantity_Color(1.00, 0.00, 0.00, Quantity_TOC_RGB)
        ORANGE = Quantity_Color(1.00, 0.55, 0.00, Quantity_TOC_RGB)
        YELLOW = Quantity_Color(1.00, 1.00, 0.00, Quantity_TOC_RGB)
        GREEN  = Quantity_Color(0.00, 0.80, 0.00, Quantity_TOC_RGB)

        if ratio >= 0.8:
            return PURPLE
        if ratio >= 0.6:
            return RED
        if ratio >= 0.4:
            return ORANGE
        if ratio >= 0.2:
            return YELLOW
        return GREEN

    def _parse_process_cell(self, process_text: str):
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

    def _find_activity_from_process_text(self, activities, process_text: str, expected_location: str = ""):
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

    def _co2_per_kg_for_table_row(self, row: int, lcia):
        t = getattr(self.parent, "table_widget", None)
        if t is None:
            return None

        mat_item = t.item(row, 1)
        proc_item = t.item(row, 2)
        loc_item = t.item(row, 3)

        material = mat_item.text().strip() if mat_item and mat_item.text() else ""
        process_text = proc_item.text().strip() if proc_item and proc_item.text() else ""
        location = loc_item.text().strip() if loc_item and loc_item.text() else ""

        if not material or not process_text:
            return None

        try:
            mat_list = src.core.bw25.get_material_list(material)
            if location:
                candidates = src.core.bw25.get_material_list_sorted_location(mat_list, location)
            else:
                candidates = mat_list
        except Exception:
            return None

        flat = self._flatten_activities(candidates)
        act = self._find_activity_from_process_text(flat, process_text, expected_location=location)
        if act is None:
            return None

        try:
            v = src.core.bw25.get_material_footprint(act, lcia)
            if v is None:
                return None
            return float(v)
        except Exception:
            return None

    def _total_co2_for_table_row(self, row: int):
        """
        Reads total CO2 from main table col 4 (string -> float).
        If empty/non-numeric -> None.
        """
        t = getattr(self.parent, "table_widget", None)
        if t is None:
            return None

        it = t.item(row, 4)
        if it is None:
            return None
        s = (it.text() or "").strip()
        if not s:
            return None
        try:
            return float(s)
        except Exception:
            return None

    # -------------------- core toggle logic --------------------
    def toggle_density_heatmap(self):
        self._toggle_mode("density")

    def toggle_total_heatmap(self):
        self._toggle_mode("total")

    def _toggle_mode(self, mode: str):
        if getattr(src.data.step_file, "step_file", None) is None:
            msg = QMessageBox(self.parent)
            msg.setText("Load a STEP file first.")
            msg.exec()
            return

        # density mode requires LCIA; total mode does not (it uses col 4)
        if mode == "density":
            lcia = self._lcia_tuple_or_none()
            if lcia is None:
                msg = QMessageBox(self.parent)
                msg.setText("Select an LCIA method first (Edit → Select LCIA-method).")
                msg.exec()
                return
        else:
            lcia = None

        current_mode = getattr(src.data.step_file, "_heatmap_mode", None)

        # If clicking same mode again => disable
        if current_mode == mode:
            self._disable_heatmap()
            return

        # If another mode is active => disable first (restore), then enable requested mode
        if current_mode in ("density", "total"):
            self._disable_heatmap()

        self._enable_heatmap(mode, lcia)

    def _enable_heatmap(self, mode: str, lcia):
        # snapshot current colors so OFF restores exactly what the user sees now
        prev = list(getattr(src.data.step_file, "colors", []) or [])
        src.data.step_file._heatmap_prev_colors = prev

        t = getattr(self.parent, "table_widget", None)
        if t is None:
            return

        solid_idxs = self._solid_shape_indices()
        if not solid_idxs:
            return

        # Compute metric per row
        values = []
        if mode == "density":
            for r in range(t.rowCount()):
                values.append(self._co2_per_kg_for_table_row(r, lcia))
        else:  # "total"
            for r in range(t.rowCount()):
                values.append(self._total_co2_for_table_row(r))

        defined = [v for v in values if isinstance(v, (int, float))]
        if not defined:
            msg = QMessageBox(self.parent)
            if mode == "density":
                msg.setText("No valid (material + process) rows found to compute CO2/kg heatmap.")
            else:
                msg.setText("No total CO2 values found in the CO2 column (col 4). Compute CO2 first.")
            msg.exec()
            return

        x = max(defined)
        if x == 0:
            x = 1e-12

        # Apply colors to solids only (row order assumed to match solids order)
        for r in range(min(t.rowCount(), len(solid_idxs))):
            shape_i = solid_idxs[r]
            v = values[r]
            ratio = (float(v) / float(x)) if isinstance(v, (int, float)) else 0.0
            src.data.step_file.colors[shape_i] = self._heat_color_for_ratio(ratio)

        src.data.step_file._heatmap_mode = mode
        self.parent.update()

    def _disable_heatmap(self):
        prev = getattr(src.data.step_file, "_heatmap_prev_colors", None)
        if isinstance(prev, list) and len(prev) == len(getattr(src.data.step_file, "colors", [])):
            src.data.step_file.colors = list(prev)

        src.data.step_file._heatmap_prev_colors = None
        src.data.step_file._heatmap_mode = None
        self.parent.update()