"""Check syntax, evaluation, and file conversion through the CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from converter import ConfigError, convert


class ConverterTests(unittest.TestCase):
    """Cover the language constructs and invalid configurations."""

    def test_numeric_forms(self):
        """Read integers, fractional forms and signed exponents."""
        source = "nums = {12, -3, 4., -.5, .2, 1e3, 2.E-1, -.3e+2}"
        self.assertEqual(
            convert(source), {"nums": [12, -3, 4.0, -.5, .2, 1000, .2, -30]}
        )

    def test_names_and_comments(self):
        """Accept valid names and ignore full-line and inline comments."""
        source = "// start\na0_b = 2 // ignore ?\nnext = |+ a0_b 1|"
        self.assertEqual(convert(source), {"a0_b": 2, "next": 3})

    def test_arrays(self):
        """Read empty arrays and arrays nested at several levels."""
        self.assertEqual(convert("x = {1, {}, {{-2}}}"),
                         {"x": [1, [], [[-2]]]})

    def test_add_and_reference(self):
        """Resolve a constant inside a prefix sum."""
        self.assertEqual(convert("a = 3 b = |+ a -2|"), {"a": 3, "b": 1})

    def test_array_functions(self):
        """Sort a copy and count elements, including an empty array."""
        source = "a = {3, -1, 2} b = |sort(a)| c = |len a| d = |len({})|"
        self.assertEqual(convert(source),
                         {"a": [3, -1, 2], "b": [-1, 2, 3], "c": 3, "d": 0})

    def test_nested_expressions(self):
        """Combine operations and place expressions inside nested arrays."""
        source = "list = {4, 1} x = { {|+ |len(sort(list))| + 1 2|} }"
        self.assertEqual(convert(source), {"list": [4, 1], "x": [[5]]})

    def test_function_names_as_constants(self):
        """Allow names that also match the spelling of a function."""
        self.assertEqual(convert("len = {1} x = |len(len)|"),
                         {"len": [1], "x": 1})

    def test_empty_input(self):
        """Produce an empty JSON object for a file with only comments."""
        self.assertEqual(convert("// comment"), {})

    def test_invalid_syntax(self):
        """Reject invalid names, values, arrays and expressions."""
        invalid = (
            "X = 1", "_x = 1", "x = true", 'x = "text"', "x = a",
            "x = +1", "x = 2e", "x = 1.2.3", "x = {1 2}", "x = {1,}",
            "x = {1", "x = |+ 1 2", "x = |+ 1|", "x = |len()|", "x = |+ 1.2.3|",
        )
        for source in invalid:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "синтаксиса"):
                    convert(source)

    def test_evaluation_errors(self):
        """Reject unknown names, duplicates and incorrect operand types."""
        invalid = (
            ("x = |+ y 1| y = 2", "неизвестное имя"),
            ("x = 2 x = 3", "повторное имя"),
            ("x = |+ {} 2|", "два числа"),
            ("x = |len(1)|", "массив"),
            ("x = |sort(1)|", "массив чисел"),
            ("x = |sort({{1}, 2})|", "массив чисел"),
            ("x = 1e999", "вне диапазона"),
            ("x = |+ 1e308 1e308|", "вне диапазона"),
        )
        for source, message in invalid:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, message):
                    convert(source)


class CliTests(unittest.TestCase):
    """Exercise the command-line options and output files."""

    def run_cli(self, source, output):
        """Invoke the same Python process used by the runner."""
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "src" / "main.py"),
             "--input", str(source), "--output", str(output)],
            capture_output=True, encoding="utf-8", check=False,
        )

    def test_examples(self):
        """Convert both configurations and check all output fields."""
        examples = {
            "greenhouse": {
                "temperature_min": 18, "temperature_max": 24,
                "humidity": [.55, .65], "zones": [[18, 24], [19, 25]],
                "zone_count": 2,
            },
            "warehouse": {
                "stock": [12, 4, 20], "stock_sorted": [4, 12, 20],
                "incoming": [2, 5], "category_count": 3,
                "total_categories": 5,
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output data.json"
            for name, expected in examples.items():
                with self.subTest(example=name):
                    source = ROOT / "examples" / f"{name}.cfg"
                    result = self.run_cli(source, output)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(
                        json.loads(output.read_text(encoding="utf-8")),
                        expected,
                    )

    def test_invalid_input_preserves_output(self):
        """Report a syntax error without overwriting existing output."""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad.cfg"
            output = Path(directory) / "output.json"
            source.write_text("a = {1", encoding="utf-8")
            output.write_text("{}", encoding="utf-8")
            result = self.run_cli(source, output)
            self.assertEqual(result.returncode, 1)
            self.assertIn("ошибка синтаксиса", result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "{}")

    def test_missing_input(self):
        """Report file errors and leave the output path empty."""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "missing.cfg"
            output = Path(directory) / "output.json"
            result = self.run_cli(source, output)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Ошибка", result.stderr)
            self.assertFalse(output.exists())

    def test_same_input_and_output(self):
        """Protect the source when both options point to the same file."""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.cfg"
            source.write_text("a = 1", encoding="utf-8")
            result = self.run_cli(source, source)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(source.read_text(encoding="utf-8"), "a = 1")
