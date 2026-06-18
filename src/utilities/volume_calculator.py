from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps

class VolumeCalculator:
    """
    Utility class to calculate the volume of a 3D shape.
    """
    @staticmethod
    def calculate_volume(shape):
        """
        Calculates the volume of the given shape.

        Parameters:
            shape (TopoDS_Shape): The shape to calculate volume for.

        Returns:
            volume (float): The volume of the shape.
        """
        properties = GProp_GProps()
        brepgprop.VolumeProperties(shape, properties)
        volume = properties.Mass()

        return volume