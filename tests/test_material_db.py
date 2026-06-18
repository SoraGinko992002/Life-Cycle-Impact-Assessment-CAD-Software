import os
import unittest
from src.core.material_db import MaterialDB

class TestMaterialDB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Set up a new database for testing."""
        cls.test_db_name = cls.test_db_name = os.path.join(os.path.dirname(__file__), "test_material_density.db")
        cls.db = MaterialDB(db_name=cls.test_db_name)
        cls.db.connect()
        cls.db.connection.execute("CREATE TABLE IF NOT EXISTS materials (material TEXT NOT NULL, density REAL NOT NULL)")
        cls.db.connection.execute("INSERT INTO materials (material, density) VALUES ('Steel', 7.85)")
        cls.db.connection.execute("INSERT INTO materials (material, density) VALUES ('Aluminum', 2.7)")
        cls.db.connection.execute("INSERT INTO materials (material, density) VALUES ('Copper', 8.96)")
        cls.db.connection.commit()

    @classmethod
    def tearDownClass(cls):
        """Clean up the database after testing."""
        cls.db.connection.execute("DROP TABLE materials")
        cls.db.close()

    def test_get_density_existing_material(self):
        """Test density retrieval for an existing material."""
        self.assertEqual(self.db.get_density("Steel"), 7.85)
        self.assertEqual(self.db.get_density("Aluminum"), 2.7)

    def test_get_density_case_insensitive(self):
        """Test density retrieval ignoring case sensitivity."""
        self.assertEqual(self.db.get_density("steel"), 7.85)
        self.assertEqual(self.db.get_density("STEEL"), 7.85)
        self.assertEqual(self.db.get_density("aluminum"), 2.7)


if __name__ == "__main__":
    unittest.main()