
"""Small text helpers."""


def word_count(text):
    """Count the words in a string."""
    return len(text.split())


def is_palindrome(word):
    """True if the word reads the same backwards (ignoring case)."""
    word = word.lower()
    return word == word[::-1]


def title_case(text):
    """Capitalise the first letter of every word."""
    return " ".join(w[:1].upper() + w[1:] for w in text.split())
