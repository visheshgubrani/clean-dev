import ast
import unittest
from pathlib import Path

LOWEST = {"money", "store"}


class ImportsTest(unittest.TestCase):
    def test_imports_flow_one_way(self):
        for path in Path("tally").glob("*.py"):
            if path.stem in ("cli", "__main__", "__init__"):
                continue
            used = {node.module for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.ImportFrom)}
            self.assertNotIn("tally.cli", used, path)
            if path.stem in LOWEST:
                self.assertFalse([name for name in used if name and name.startswith("tally")], path)


if __name__ == "__main__":
    unittest.main()
