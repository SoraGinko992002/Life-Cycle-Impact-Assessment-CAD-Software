import re

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QVBoxLayout, QTableWidget, QTableWidgetItem, QDialog, QPushButton, QHBoxLayout, QMessageBox)

from src.core.bw25 import get_material_list, setup_ecoinvent
from src.core.material_db import MaterialDB


class DatabaseViewer(QDialog):
    def __init__(self):
        super().__init__()

        self.db = MaterialDB()

        self.setWindowTitle("Edit DB")
        self.resize(500, 1000)
        setup_ecoinvent()
        layout = QVBoxLayout()

        self.table = QTableWidget()
        layout.addWidget(self.table)

        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        button_layout = QHBoxLayout()
        self.add_button = QPushButton("Add Row")
        self.add_button.clicked.connect(self.add_row)
        button_layout.addWidget(self.add_button)
        layout.addLayout(button_layout)

        self.delete_button = QPushButton("Delete Row")
        self.delete_button.clicked.connect(self.delete_row)
        button_layout.addWidget(self.delete_button)

        self.setLayout(layout)


        self.table.cellClicked.connect(self.cell_clicked)
        self.table.itemChanged.connect(self.cell_edited)

        self.is_loading = False
        self.load_data()

    def load_data(self):
        try:
            self.is_loading = True
            self.db.connect()
            connection = self.db.connection
            cursor = connection.cursor()

            cursor.execute("SELECT rowid, * FROM materials")
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description[1:]]

            self.table.setRowCount(len(rows))
            self.table.setColumnCount(len(columns))
            self.table.setHorizontalHeaderLabels(columns)

            for row_idx, row_data in enumerate(rows):
                for col_idx, col_data in enumerate(row_data[1:]):
                    self.table.setItem(row_idx, col_idx, QTableWidgetItem(str(col_data)))

            connection.close()

        except Exception as e:
            print(f"Error loading DB: {e}")
        finally:
            self.is_loading = False
            self.db.close()

    def cell_clicked(self, row, column):
        cell_value = self.table.item(row, column).text() if self.table.item(row, column) else "(Empty)"
        print(f"Cell clicked: Row {row}, Column {column}, Value: {cell_value}")

    def cell_edited(self, item):
        if self.is_loading:
            return

        try:
            row = item.row()
            column = item.column()
            new_value = item.text()

            column_name = self.table.horizontalHeaderItem(column).text()

            if column_name == "material":
                if not re.match(r"^[A-Z][a-zA-Z]*$", new_value):
                    QMessageBox.warning(self, "Invalid Input", "Material must only contain letters and start with a capital letter.")
                    self.load_data()
                    return

                if not get_material_list(new_value):
                    QMessageBox.warning(self, "Material not in Ecoinvent DB",
                                        "Material must be available in the Ecoinvent DB.")
                    self.load_data()
                    return

                self.db.connect()
                connection = self.db.connection
                cursor = connection.cursor()
                cursor.execute("SELECT COUNT(*) FROM materials WHERE material = ?", (new_value,))
                if cursor.fetchone()[0] > 0:
                    QMessageBox.warning(self, "Duplicate Entry", "A material with this name already exists.")
                    self.load_data()
                    return
            elif column_name == "density":
                if not re.match(r"^\d+(\.\d+)?$", new_value):
                    QMessageBox.warning(self, "Invalid Input", "Density must be a number with a dot as the decimal separator.")
                    self.load_data()
                    return

            self.db.connect()
            connection = self.db.connection
            cursor = connection.cursor()

            cursor.execute("SELECT rowid FROM materials")
            rowid = cursor.fetchall()[row][0]

            query = f"""
                            UPDATE materials
                            SET {column_name} = ?
                            WHERE rowid = ?
                        """
            cursor.execute(query, (new_value, rowid))
            connection.commit()

            print(f"Database updated: Row {row}, Column {column}, New Value: {new_value}")

        except Exception as e:
            print(f"Error updating DB: {e}")
        finally:
            self.db.close()

    def add_row(self):
        try:
            self.db.connect()
            connection = self.db.connection
            cursor = connection.cursor()

            cursor.execute("INSERT INTO materials (material, density) VALUES (?, ?)", ("", ""))
            connection.commit()

            self.load_data()

            print("New row added to the database.")

        except Exception as e:
            print(f"Error adding new row: {e}")
        finally:
            self.db.close()

    def delete_row(self):
        try:
            selected_row = self.table.currentRow()
            if selected_row == -1:
                print("No row selected to delete.")
                return

            row_data = []
            for col_idx in range(self.table.columnCount()):
                item = self.table.item(selected_row, col_idx)
                row_data.append(item.text() if item else "(Empty)")

            row_content = ", ".join(row_data)

            confirm = QMessageBox.question(
                self, "Confirm Deletion",
                f"Are you sure you want to delete\n {row_content} ?",
                QMessageBox.Yes | QMessageBox.No
            )

            if confirm == QMessageBox.No:
                return

            self.db.connect()
            connection = self.db.connection
            cursor = connection.cursor()

            cursor.execute("SELECT rowid FROM materials")
            rowid = cursor.fetchall()[selected_row][0]

            cursor.execute("DELETE FROM materials WHERE rowid = ?", (rowid,))
            connection.commit()
            self.load_data()

            print(f"Row {selected_row} deleted from the database.")

        except Exception as e:
            print(f"Error deleting row: {e}")
        finally:
            self.db.close()

    def closeEvent(self, event):
        incomplete_rows = []
        for row in range(self.table.rowCount()):
            material_item = self.table.item(row, 0)
            density_item = self.table.item(row, 1)

            if not material_item or not material_item.text().strip() or not density_item or not density_item.text().strip():
                incomplete_rows.append(row)

        if incomplete_rows:
            QMessageBox.warning(self, "Incomplete entries", "There are incomplete rows. Please fill all fields before closing.")
            event.ignore()
        else:
            event.accept()