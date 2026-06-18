import unittest
from unittest.mock import patch
import bw2data as bd
from src.core.bw25 import setup_ecoinvent, get_material_list, get_material_list_sorted_location, get_material_list_sorted_unit, select_material


class TestEcoinventIntegration(unittest.TestCase):

    @patch('bw2data.projects')
    @patch('bw2io.import_ecoinvent_release')
    @patch('os.getenv')
    def test_setup_ecoinvent(self, mock_getenv, mock_import_ecoinvent_release, mock_projects):
        mock_projects.set_current.return_value = None
        bd.databases = {}

        mock_getenv.side_effect = lambda x: "test_user" if x == "API_USERNAME" else "test_pass"

        setup_ecoinvent()

        mock_projects.set_current.assert_called_with("import_ecoinvent")
        mock_getenv.assert_any_call("API_USERNAME")
        mock_getenv.assert_any_call("API_PASSWORD")
        mock_import_ecoinvent_release.assert_called_with(
            version='3.9.1',
            system_model='cutoff',
            username='test_user',
            password='test_pass'
        )

    @patch('bw2data.Database')
    def test_get_material_list(self, mock_database):

        mock_database.return_value = [
            {'name': 'Steel production', 'location': 'GLO'},
            {'name': 'Aluminum production', 'location': 'GLO'}
        ]

        result = get_material_list("steel")

        # Assertions
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['name'], 'Steel production')

    def test_get_material_list_sorted_location(self):

        material_processes = [
            {'name': 'Steel production', 'location': 'GLO'},
            {'name': 'Steel production', 'location': 'EU'},
        ]
        location = 'EU'
        result = get_material_list_sorted_location(material_processes, location)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['location'], 'EU')

    def test_get_material_list_sorted_unit(self):

        material_processes = [
            {'name': 'Steel production', 'unit': 'kilogram'},
            {'name': 'Steel production', 'unit': 'ton'},
        ]
        unit = 'kilogram'
        result = get_material_list_sorted_unit(material_processes, unit)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['unit'], 'kilogram')

    def test_select_material(self):

        material_list = [
            {'name': 'Steel production', 'unit': 'kilogram', 'location': 'GLO'}
        ]

        result = select_material(material_list)
        self.assertIsNotNone(result)
        self.assertEqual(result['name'], 'Steel production')


