import sqlite3
import os


class MaterialDB:
   """
   A class to interact with the material density database.


   This class provides methods to connect to a SQLite database that stores
   material names and their respective densities. It allows querying for the
   density of a specific material.
   """
   def __init__(self, db_name="material_density.db"):
       """
       Initializes the MaterialDB object with the specified database name.


       Args:
           db_name (str): The name of the SQLite database file. Defaults to "material_density.db".
       """
       project_folder = os.path.dirname(os.path.dirname(__file__))
       data_folder = os.path.join(project_folder, 'data')
       self.db_path = os.path.join(data_folder, db_name)
       self.connection = None


   def connect(self):
       """
       Establishes a connection to the SQLite database.


       This method opens a connection to the database if one does not already exist.
       The connection is stored in the `self.connection` attribute.
       """
       if self.connection is None:
           self.connection = sqlite3.connect(self.db_path)


   def close(self):
       """
        Closes the connection to the SQLite database.


        If there is an open connection, this method will close it and set `self.connection` to None.
        This method should be called when the database is no longer needed.
        """
       if self.connection:
           self.connection.close()
           self.connection = None


   def material_in_db(self):
       material_name = input("Enter the material name (e.g. Steel): ")
       self.connect()
       cursor = self.connection.cursor()
       cursor.execute("SELECT material FROM materials")
       materials = cursor.fetchall()
       material_list = [row[0] for row in materials]
       material_string = ", ".join(material_list)
       while material_name not in material_list:
           print(f"Material {material_name} could not be found in the DB or is misspelled. Chose an option below: ")
           print(material_string)
           material_name = input("Material chosen: ")
       return material_name
   def list_of_materials_in_db(self):
       #material_name = input("Enter the material name (e.g. Steel): ")
       self.connect()
       cursor = self.connection.cursor()
       cursor.execute("SELECT material FROM materials")
       materials = cursor.fetchall()
       material_list = [row[0] for row in materials]
       return material_list
       #material_string = ", ".join(material_list)
       #while material_name not in material_list:
       #    print(f"Material {material_name} could not be found in the DB or is misspelled. Chose an option below: ")
       #    print(material_string)
       #    material_name = input("Material chosen: ")
       #return material_name
   def get_density(self, material):
       """
       Retrieves the density of a specified material from the database.


       Args:
           material (str): The name of the material to query.


       Returns:
           float: The density of the specified material if found.
           None: If the material is not found in the database.


       """
       self.connect()
       cursor = self.connection.cursor()
       cursor.execute("SELECT density FROM materials WHERE LOWER(material) = LOWER(?)", (material,))
       result = cursor.fetchone()
       return result[0]





