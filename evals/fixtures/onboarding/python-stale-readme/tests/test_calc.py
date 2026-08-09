import unittest

from src.calc import multiply


class CalcTest(unittest.TestCase):
    def test_multiply(self) -> None:
        self.assertEqual(multiply(4, 3), 12)


if __name__ == "__main__":
    unittest.main()
