import unittest
from src.gui.treeWidget import convertToTrees

class MyTestCase(unittest.TestCase):
    def test_something(self):
        self.assertEqual(convertToTrees(0.0),'Carbon equivalent of this \nmany trees:\n\U0001F331')
        self.assertEqual(convertToTrees(2700000.0),'Too many trees for this GUI ')
        self.assertEqual(convertToTrees(2700.0),'Carbon equivalent of this \nmany trees:\n\U0001F333\n 1 trees')

if __name__ == '__main__':
    unittest.main()
