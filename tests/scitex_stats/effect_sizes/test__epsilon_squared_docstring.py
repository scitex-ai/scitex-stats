"""The examples in the docstring of epsilon_squared give what they say."""

import doctest

import numpy as np

from scitex_stats.effect_sizes import epsilon_squared


def test_the_examples_of_the_docstring_are_right():
    """Up to 1.3.0 the docstring said .857 where the function gives .5096."""
    # Arrange
    names = {"np": np, "epsilon_squared": epsilon_squared}
    runner = doctest.DocTestRunner(optionflags=doctest.ELLIPSIS)
    # Act
    for example in doctest.DocTestFinder().find(epsilon_squared, globs=names):
        runner.run(example)
    # Assert
    assert (runner.failures, runner.tries) == (0, 7)
