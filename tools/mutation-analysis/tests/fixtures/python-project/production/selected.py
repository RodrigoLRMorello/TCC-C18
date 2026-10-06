"""One native opportunity for each of the ten selected operators."""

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
