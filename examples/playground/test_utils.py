import unittest

from utils import is_palindrome, title_case, word_count


class TestUtils(unittest.TestCase):
    def test_word_count(self):
        self.assertEqual(word_count("hello big world"), 3)

    def test_word_count_extra_spaces(self):
        self.assertEqual(word_count("  hello   world  "), 2)

    def test_palindrome(self):
        self.assertTrue(is_palindrome("level"))

    def test_palindrome_case(self):
        self.assertTrue(is_palindrome("Racecar"))

    def test_title_case(self):
        self.assertEqual(title_case("hello world"), "Hello World")


if __name__ == "__main__":
    unittest.main()
