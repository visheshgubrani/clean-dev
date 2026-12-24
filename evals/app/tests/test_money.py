import unittest

from tally.money import format_pence, parse_pence


class MoneyTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_pence("10.50"), 1050)
        self.assertEqual(parse_pence("3"), 300)

    def test_format(self):
        self.assertEqual(format_pence(1050), "£10.50")


if __name__ == "__main__":
    unittest.main()
