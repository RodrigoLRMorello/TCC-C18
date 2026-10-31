"""Native opportunities for all 20 selected operators."""

from production.support import increment


def less(left, right):
    return left < right


def less_equal(left, right):
    return left <= right


def greater(left, right):
    return left > right


def greater_equal(left, right):
    return left >= right


def equal(left, right):
    return left == right


def not_equal(left, right):
    return left != right


def conjunction(left, right):
    return left and right


def disjunction(left, right):
    return left or right


def add(left, right):
    return left + right


def subtract(left, right):
    return left - right


def dependency(value):
    return increment(value)


def multiply(left, right):
    return left * right


def divide(left, right):
    return left / right


def constant():
    return 5


def true_value():
    return True


def false_value():
    return False


def negate(value):
    return -value


def logical_not(value):
    return not value
