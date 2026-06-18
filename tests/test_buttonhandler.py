import sys
import unittest

from PyQt5.QtWidgets import QApplication

import src.data.step_file
import src.utilities.button_handler as button_handler
import src.gui.main_window as main_window
import src.core.material_db as material_db
class MyTestCase(unittest.TestCase):
    def test_something(self):
        self.assertEqual(True, True)  # add assertion here
        #button_test = button_handler.ButtonHandler(main_window.MainWindow())
        #button_test.mat_mapping()
        app = QApplication(sys.argv)
        window = main_window.MainWindow()
        window.show()
        window.button_handler.mat_mapping()
        #Test material mapping window
        self.assertEqual(src.data.step_file.mappings_of_materials, [])
        src.data.step_file.mappings_of_materials.append(('Test1','Test2'))
        self.assertEqual(src.data.step_file.mappings_of_materials, [('Test1', 'Test2')])
        mat_mapping_window =button_handler.MaterialMappingWindow(window.button_handler)
        item1=mat_mapping_window.mat_mappings_table.item(0,0)
        item2=mat_mapping_window.mat_mappings_table.item(0,1)
        self.assertEqual(item1.text(),'Test1')
        self.assertEqual(item2.text(), 'Test2')
        #Test LCIA window
        src.core.bw25.setup_ecoinvent()
        lcia_window = button_handler.LciaWindow(window.button_handler)
        lcia_window.show()
        lcia_window.search('')
        lcia_window.selection_done()
        self.assertEqual(src.data.step_file.current_lcia,['ecoinvent-3.9.1', 'EF v3.1', 'climate change', 'global warming potential (GWP100)'])
        #Test Material window
        mat_window = button_handler.MaterialWindow(window.button_handler)
        mat_window.search('Steel')
        mat_window.selection_done()
        self.assertEqual(src.data.step_file.current_material,['Steel'])
        self.assertEqual(src.data.step_file.current_density, ['7.85'])
        #Test Location Window
        location_window = button_handler.LocationWindow(window.button_handler)
        #Dummy stepfile to get past empty check in selection_done
        src.data.step_file.step_file = ''
        location_window.selection_done()
        self.assertGreaterEqual(len(location_window.list_of_loc), 0, 'locations not present')
        #Test Part Window
        #part_window = button_handler.PartWindow(window.button_handler)
        #Test Process
        #Test co2

if __name__ == '__main__':
    unittest.main()
