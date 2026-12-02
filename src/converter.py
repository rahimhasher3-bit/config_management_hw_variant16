"""Parse the configuration and evaluate declarations in source order."""

from math import isfinite

from lark import Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import VisitError


PARSER = Lark.open(
    "config.lark", rel_to=__file__, parser="earley", maybe_placeholders=False
)


class ConfigError(ValueError):
    """Report a syntax or evaluation error in the input file."""


@v_args(inline=True)
class Evaluator(Transformer):
    """Evaluate one declaration using the constants already defined."""

    def __init__(self, constants):
        """Keep the constants for name lookups."""
        super().__init__()
        self.constants = constants

    def declaration(self, name, value):
        """Store the value of a new constant."""
        if name in self.constants:
            raise ConfigError(f"строка {name.line}: повторное имя «{name}»")
        self.constants[str(name)] = value

    def number(self, token):
        """Convert a number and check that JSON can represent it."""
        text = str(token)
        if "." not in text and "e" not in text.lower():
            return int(text)
        value = float(text)
        if not isfinite(value):
            raise ConfigError(f"строка {token.line}: число вне диапазона")
        return value

    def array(self, *values):
        """Collect array elements in their original order."""
        return list(values)

    def reference(self, name):
        """Look up a constant defined above the expression."""
        if name not in self.constants:
            raise ConfigError(f"строка {name.line}: неизвестное имя «{name}»")
        return self.constants[str(name)]

    def add(self, left, right):
        """Add two numbers."""
        if isinstance(left, list) or isinstance(right, list):
            raise ConfigError("операция + принимает два числа")
        result = left + right
        if isinstance(result, float) and not isfinite(result):
            raise ConfigError("результат сложения вне диапазона")
        return result

    def length(self, values):
        """Return the number of elements in an array."""
        if not isinstance(values, list):
            raise ConfigError("функция len принимает массив")
        return len(values)

    def sort(self, values):
        """Return the numbers in ascending order."""
        if not isinstance(values, list):
            raise ConfigError("функция sort принимает массив чисел")
        if any(isinstance(value, list) for value in values):
            raise ConfigError("функция sort принимает массив чисел")
        return sorted(values)


def evaluate_declaration(evaluator, declaration):
    """Attach the declaration's location to evaluation errors."""
    try:
        evaluator.transform(declaration)
    except VisitError as error:
        problem = error.orig_exc
        if not isinstance(problem, (ValueError, OverflowError)):
            raise
        name = declaration.children[0]
        raise ConfigError(f"константа «{name}»: {problem}") from error


def convert(text):
    """Turn input text into a dictionary ready for JSON encoding."""
    try:
        program = PARSER.parse(text)
    except UnexpectedInput as error:
        location = f"строка {error.line}, столбец {error.column}"
        context = error.get_context(text).rstrip()
        message = f"{location}: ошибка синтаксиса\n{context}"
        raise ConfigError(message) from error

    constants = {}
    evaluator = Evaluator(constants)
    for declaration in program.children:
        evaluate_declaration(evaluator, declaration)
    return constants
