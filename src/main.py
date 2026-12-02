"""Read a configuration file and save its values in a JSON file."""

import argparse
import json
import sys
from pathlib import Path

from converter import convert


def main():
    """Read CLI options, convert the file and return the exit code."""
    parser = argparse.ArgumentParser(description="Конфигурация в JSON")
    parser.add_argument("-i", "--input", type=Path, required=True,
                        help="путь к исходной конфигурации")
    parser.add_argument("-o", "--output", type=Path, required=True,
                        help="путь к файлу JSON")
    args = parser.parse_args()
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError("укажите разные файлы для входа и выхода")
        source = args.input.read_text(encoding="utf-8-sig")
        result = json.dumps(convert(source), indent=2, allow_nan=False)
        args.output.write_text(result + "\n", encoding="utf-8")
    except (OSError, ValueError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
