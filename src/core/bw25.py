# Import necessary packages
# Brightway packages for importing and managing life cycle inventory (LCI) data
import bw2io as bi  # Used for data import, including the ecoinvent database
import bw2data as bd  # Used for managing and interacting with Brightway projects and databases
import bw2calc as bc
import logging

# Package for loading environment variables from a .env file
from dotenv import load_dotenv
import os  # For accessing environment variables directly


def setup_ecoinvent():
    """
    Sets up the ecoinvent 3.9.1 database with a cutoff system model in a Brightway project named 'import_ecoinvent'.

    This function performs the following steps:
    1. Switches to or creates a Brightway project named 'import_ecoinvent'.
    2. Checks if the ecoinvent 3.9.1 cutoff database is already present.
    3. If not present, loads API credentials from environment variables, and imports the database.

    Environment Variables:
        API_USERNAME: Username for the ecoinvent API.
        API_PASSWORD: Password for the ecoinvent API.

    Requirements:
        The `.env` file should contain the API credentials as:
            API_USERNAME=<your_username>
            API_PASSWORD=<your_password>

    Returns:
        None
    """

    logging.getLogger("brightway2").setLevel(logging.WARNING)
    logging.getLogger("peewee").setLevel(logging.WARNING)
    logging.getLogger("fsspec").setLevel(logging.WARNING)
    logging.basicConfig(level=logging.WARNING)

    # Set or create the current project as 'import_ecoinvent'
    bd.projects.set_current("import_ecoinvent")

    # Check if the ecoinvent database already exists in the project
    if 'ecoinvent-3.9.1-cutoff' in bd.databases:
        print('ecoinvent 3.9.1 is already present in the project')
    else:
        # Load environment variables from a .env file
        load_dotenv()

        # Retrieve API credentials for accessing ecoinvent
        username = os.getenv("API_USERNAME")
        password = os.getenv("API_PASSWORD")

        # Import the ecoinvent database release with specified parameters
        bi.import_ecoinvent_release(
            version='3.9.1',
            system_model='cutoff',  # Options: cutoff, apos, consequential, EN15804
            username=username,
            password=password
        )

def get_material_list(material):
    """
    This function filters the ecoinvent database to find processes related to the
    specified material.

    Args:
        material (str): The material name to search for in the database.

    Returns:
        list: A list of processes related to the specified material.
    """
    db = bd.Database("ecoinvent-3.9.1-cutoff")
    # Search for material production processes in the ecoinvent database
    material_processes = [act for act in db if material.lower() in act['name'].lower()]

    return material_processes

def get_material_list_sorted_location(material_processes, location):
    """
    Filters a list of material processes by geographic location.

    Args:
        material_processes (list): A list of material processes to filter.
        location (str): The geographic location to filter by.

    Returns:
        list: A list of material processes that match the specified location.
    """
    locations = [act['location'] for act in material_processes if 'location' in act]
    unique_locations = sorted(set(locations))
    locations_string = ", ".join(unique_locations)
    while location not in unique_locations:
        print(f"Location {location} is not possible. Possible Locations:")
        print(locations_string)
        selected_location = input("Enter the name of the location: ")
        location = selected_location

    material_list_sorted = []
    for process in material_processes:
        if process['location'].lower() == location.lower():
            material_list_sorted.append(process)
    return material_list_sorted

def get_location_list(material_processes):
    """
    Filters a list of material processes by geographic location.

    Args:
        material_processes (list): A list of material processes to filter.

    Returns:
        list: A list of locations for material processes.
    """
    locations = [act['location'] for act in material_processes if 'location' in act]
    unique_locations = sorted(set(locations))
    locations_string = ", ".join(unique_locations)
    return locations_string
    """
    while location not in unique_locations:
        print(f"Location {location} is not possible. Possible Locations:")
        print(locations_string)
        selected_location = input("Enter the name of the location: ")
        location = selected_location

    material_list_sorted = []
    for process in material_processes:
        if process['location'].lower() == location.lower():
            material_list_sorted.append(process)
    return material_list_sorted
    """

def get_material_list_sorted_unit(material_processes, unit):
    """
    Filters a list of material processes by unit.

    Args:
        material_processes (list): A list of material processes to filter.
        unit (str): The unit to filter by.

    Returns:
        list: A list of material processes that match the specified unit.
    """
    units = [act['unit'] for act in material_processes if 'unit' in act]
    unique_units = sorted(set(units))
    unit_string = ", ".join(unique_units)
    while unit not in unique_units:
        print(f"Unit {unit} is not possible. Possible Units:")
        print(unit_string)
        selected_unit = input("Enter the name of the unit: ")
        unit = selected_unit

    material_list_sorted = []
    for process in material_processes:
        if process['unit'].lower() == unit.lower():
            material_list_sorted.append(process)
    return material_list_sorted

def select_material(material_list):
    """
    Allows the user to select a material process from a given list.

    Args:
        material_list (list): A list of material processes to choose from.

    Returns:
        dict or None: The selected material process as a dictionary, or None if
        the selection is invalid.
    """
    for i, process in enumerate(material_list):
        print(f"{i}: {process['name']} - {process['unit']} - {process['location']}")

    while True:
        try:
            selection_index = int(input("Enter the number of the desired material: "))
            if 0 <= selection_index < len(material_list):
                material_process = material_list[selection_index]
                break
            else:
                print(f"{selection_index} is not possible. Enter a number between 0 and {len(material_list) - 1}.")
        except ValueError:
            print("Invalid input. Please enter a valid integer.")

    return material_process

def select_lcia_method():
    """
    This function filters the Brightway2 methods to find all those related to 
    "climate change" and "EF v3.1". 

    Returns:
        tuple or None: The selected LCIA method as a tuple, or None if the 
        selection is invalid.
    """
    ef_gwp_key = [
        m for m in bd.methods
        if ("EF v3.1" == m[1] or "IPCC 2021 no LT" in m[1]) and "global warming potential (GWP100)" in m[3]

    ]
    print("Available LCIA methods: ")
    for i, method in enumerate(ef_gwp_key):
        print(f"{i}: {method}")

    choice = None
    while not isinstance(choice,int) or choice < 0  or choice >= len(ef_gwp_key):
        try:
            choice = int(input("Select LCIA method to use: "))
        except ValueError:
            print("Not a number")
    return ef_gwp_key[choice]

def list_of_lcia_methods():
    """
    This function filters the Brightway2 methods to find all those related to
    "climate change" and "EF v3.1".

    Returns:
        List of all LCIA methods
    """
    ef_gwp_key = [
        m for m in bd.methods
        if ("EF v3.1" == m[1] or "IPCC 2021 no LT" in m[1]) and "global warming potential (GWP100)" in m[3]

    ]
    #print("Available LCIA methods: ")
    for i, method in enumerate(ef_gwp_key):
        print(f"{i}: {method}")
    list_of_lcia = []
    for count in range(0, len(ef_gwp_key)):
        list_of_lcia.append(ef_gwp_key[count])
    #return ef_gwp_key[choice]
    return list_of_lcia

def get_material_footprint(material, selected_lcia_method):
    """
    Calculates the environmental footprint of a given material process.

    Args:
        material (dict): A dictionary representing the selected material
        process, containing keys like 'name', 'unit', and 'location'.

    Returns:
        float: The calculated carbon footprint, or None if the process or method selection is invalid.
    """
    if material:
        print(f"Selected process: {material['name']}")

    # Select the desired LCIA method (e.g., IPCC 2021 no LT (GWP100) or EF v3.1 (GWP100))
    ef_gwp_key = selected_lcia_method

    my_functional_unit, data_objs, _ = bd.prepare_lca_inputs(
        {material: 1},
        method=ef_gwp_key,
    )
    my_lca = bc.LCA(demand=my_functional_unit, data_objs=data_objs)
    my_lca.lci()
    my_lca.lcia()

    # Print the result in kg CO2-equivalents
    print(f"Carbon footprint of 1 kg {material['name']}: {my_lca.score} kg CO2-eq")
    print(f"To calculate the footprint the following method was used: {ef_gwp_key}")
    return my_lca.score
