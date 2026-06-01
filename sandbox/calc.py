def add(a, b):
    """Return the sum of two numbers."""
    return a + b


def subtract(a, b):
    """Return the difference between two numbers."""
    return a - b


def multiply(a, b):
    """Return the product of two numbers."""
    return a * b


def divide(a, b):
    """Return the quotient of two numbers or raise ValueError if division by zero is attempted."""
    if b == 0:
        raise ValueError('division by zero')
    return a / b


if __name__ == "__main__":
    print(add(2, 3))
    print(subtract(5, 2))
