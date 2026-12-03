
"""A tiny calculator module."""


def add(a, b):
    return a + b


def subtract(a, b):
    return a - b


def multiply(a, b):
    return a * b


def divide(a, b):
    if b == 0:
        raise ZeroDivisionError("Cannot divide by zero")
    return a / b


def average(numbers):
    """Return the average of a list of numbers (0 for an empty list)."""
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)
