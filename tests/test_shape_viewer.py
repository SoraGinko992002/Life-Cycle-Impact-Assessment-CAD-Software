import unittest
from unittest.mock import MagicMock
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCC.Core.TopoDS import TopoDS_Shape
from src.renderer.shape_viewer import ShapeViewer
from src.renderer.renderer import Renderer


class TestShapeViewer(unittest.TestCase):
    def setUp(self):
        """Initialisiert ShapeViewer mit einem Mock-Renderer."""
        self.mock_renderer = MagicMock(spec=Renderer)
        self.mock_renderer.display = MagicMock()
        self.viewer = ShapeViewer(renderer=self.mock_renderer)

    def test_initial_material_index(self):
        """Testet, ob der Materialindex korrekt initialisiert wird."""
        self.assertEqual(self.viewer.material_index, 0)

    def test_change_color_of_shape(self):
        """Testet, ob die Methode zum Ändern der Formfarbe korrekt funktioniert."""
        fake_shape = MagicMock(spec=TopoDS_Shape)
        initial_index = self.viewer.material_index
        self.viewer.change_color_of_shape(fake_shape)
        self.mock_renderer.display_shape.assert_called_with(
            fake_shape, update=True, material=self.viewer.materials[initial_index]
        )
        self.assertEqual(self.viewer.material_index, (initial_index + 1) % len(self.viewer.materials))

    def test_load_and_display_shapes(self):
        """Testet das Laden und Anzeigen von Formen."""
        real_shape = BRepPrimAPI_MakeBox(10, 20, 30).Shape()
        step_file = {real_shape: ("TestLabel", None)}

        self.viewer.load_and_display_shapes(step_file)

        # Überprüfen, dass das Hauptshape hinzugefügt wurde
        self.assertIn(real_shape, self.viewer.shapes)

        # Sicherstellen, dass der Renderer aufgerufen wurde
        self.mock_renderer.display_shape.assert_any_call(real_shape)

    def test_on_click(self):
        """Testet die Callback-Funktion bei einem Klick."""
        fake_shape = BRepPrimAPI_MakeBox(10, 20, 30).Shape()
        self.viewer.shapes.append(fake_shape)
        self.viewer.shape_names.append("TestShape")

        with unittest.mock.patch('OCC.Core.BRepGProp.brepgprop.VolumeProperties') as mock_volume:
            mock_volume.return_value = None  # Simuliere Volumenberechnung
            self.viewer.on_click([fake_shape])
            mock_volume.assert_called_once_with(fake_shape, unittest.mock.ANY)
            self.mock_renderer.display_shape.assert_called_once_with(
                fake_shape, update=True, material=self.viewer.materials[0]
            )


if __name__ == '__main__':
    unittest.main()
