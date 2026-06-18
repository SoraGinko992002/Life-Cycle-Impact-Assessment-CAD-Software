# Character Creator for assemblies

## Project description
This project aims to create a tool that assists users in analyzing the environmental impact of various material configurations in assembly designs, 
without requiring expertise in life cycle assessment (LCA). The core functionality involves reading an assembly/CAD model in STEP format, 
where each component is analyzed to determine its material and volume. The project calculates a CO2 equivalent for each material based on its mass, 
providing an ecological impact estimate through integration with the Brightway LCA framework.
## Requirements
[Anaconda](https://www.anaconda.com/products/distribution)

## Installation
1. **Clone project with Windows Shell**:
    ```bash
   cd C:/path/to/your/project
    ```
   ```bash
   git clone https://git.rwth-aachen.de/tpse89-stepbaugruppe/oekobilanzbaugruppe.git
   ```

2. **Create Conda environment with Anaconda Shell**:
    ```bash
   cd C:/path/to/your/project/oekobilanzbaugruppe
   ```
   ```bash
   conda env create -f environment.yml
   ```
   ```bash
   conda activate occ_env
   ```
   ```bash
   pip install brightway25 pypardiso 
   ```
   ```bash
   pip install ecoinvent-interface 
   ```
      ```bash
   pip install PyQt5 
   ```


3. **Interpreter**: Use the created occ_env environment as a Python interpreter in your IDE

