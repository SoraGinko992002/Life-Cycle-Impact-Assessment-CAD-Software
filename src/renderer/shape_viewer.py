from src.renderer.renderer import *
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps
from OCC.Core.TopoDS import TopoDS_Iterator
from OCC.Core.Graphic3d import (
    Graphic3d_NOM_BRASS, Graphic3d_NOM_BRONZE, Graphic3d_NOM_COPPER,
    Graphic3d_NOM_GOLD, Graphic3d_NOM_PEWTER, Graphic3d_NOM_PLASTER,
    Graphic3d_NOM_PLASTIC, Graphic3d_NOM_SILVER, Graphic3d_NOM_STEEL,
    Graphic3d_NOM_STONE, Graphic3d_NOM_SHINY_PLASTIC, Graphic3d_NOM_SATIN,
    Graphic3d_NOM_METALIZED, Graphic3d_NOM_NEON_GNC, Graphic3d_NOM_CHROME,
    Graphic3d_NOM_ALUMINIUM, Graphic3d_NOM_OBSIDIAN, Graphic3d_NOM_NEON_PHC,
    Graphic3d_NOM_JADE, Graphic3d_NOM_CHARCOAL, Graphic3d_NOM_WATER,
    Graphic3d_NOM_GLASS, Graphic3d_NOM_DIAMOND, Graphic3d_NOM_TRANSPARENT,
    Graphic3d_NOM_DEFAULT, Graphic3d_NOM_UserDefined
)


class ShapeViewer:
    """Verwaltet die Anzeige und Manipulation von Formen."""

    def __init__(self, renderer=None):
        self.renderer = renderer or Renderer(enable_display=True)
        self.materials = [
            Graphic3d_NOM_BRASS, Graphic3d_NOM_BRONZE, Graphic3d_NOM_COPPER,
            Graphic3d_NOM_GOLD, Graphic3d_NOM_PEWTER, Graphic3d_NOM_PLASTER,
            Graphic3d_NOM_PLASTIC, Graphic3d_NOM_SILVER, Graphic3d_NOM_STEEL,
            Graphic3d_NOM_STONE, Graphic3d_NOM_SHINY_PLASTIC, Graphic3d_NOM_SATIN,
            Graphic3d_NOM_METALIZED, Graphic3d_NOM_NEON_GNC, Graphic3d_NOM_CHROME,
            Graphic3d_NOM_ALUMINIUM, Graphic3d_NOM_OBSIDIAN, Graphic3d_NOM_NEON_PHC,
            Graphic3d_NOM_JADE, Graphic3d_NOM_CHARCOAL, Graphic3d_NOM_WATER,
            Graphic3d_NOM_GLASS, Graphic3d_NOM_DIAMOND, Graphic3d_NOM_TRANSPARENT,
            Graphic3d_NOM_DEFAULT, Graphic3d_NOM_UserDefined
        ]
        self.material_index = 0
        self.shapes = []
        self.shape_names = []

        # Verknüpfe die Callback-Funktion mit der Renderer-Interaktion
        if self.renderer.display:
            self.renderer.display.register_select_callback(self.on_click)

    def change_color_of_shape(self, shape):
        """Ändert die Farbe einer Form."""
        if self.material_index >= len(self.materials):
            self.material_index = 0
        self.renderer.display_shape(shape, update=True, material=self.materials[self.material_index])
        self.material_index = (self.material_index + 1) % len(self.materials)


    def load_and_display_shapes(self, step_file):
        """Lädt Formen aus einer STEP-Datei und zeigt sie an."""
        for shape_label_color in step_file:
            label, _ = step_file[shape_label_color]

            # Speichere das Hauptshape
            self.shapes.append(shape_label_color)
            self.shape_names.append(label)
            self.renderer.display_shape(shape_label_color)

            # Iteriere über Subshapes (optional)
            it = TopoDS_Iterator(shape_label_color)
            while it.More():
                sub_shape = it.Value()
                self.shapes.append(sub_shape)
                self.shape_names.append(f"{label} - Subshape")
                self.renderer.display_shape(sub_shape)
                it.Next()

        self.renderer.fit_all()

    def calculate_volume(self, shape):
        """Berechnet das Volumen einer Form."""
        props = GProp_GProps()
        brepgprop.VolumeProperties(shape, props)
        return props.Mass()

    def on_click(self, shapes, *args):
        """Callback für Klicks auf Formen."""
        for shape in shapes:
            if shape in self.shapes:
                index = self.shapes.index(shape)
                print(f"Shape selected: {self.shape_names[index]}")
                volume = self.calculate_volume(shape)
                print(f"Volume: {volume}")
                self.change_color_of_shape(shape)