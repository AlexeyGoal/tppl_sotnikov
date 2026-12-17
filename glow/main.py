import argparse
import sys

from glowinterp.checker import check_program
from glowinterp.device import DEFAULT_BAUD
from glowinterp.errors import DeviceError, GlowError, SemanticError
from glowinterp.interpreter import execute
from glowinterp.lexer import tokenize
from glowinterp.parser import parse


def build_arg_parser():
    parser = argparse.ArgumentParser(
        prog="glow",
        description="Интерпретатор DSL Glow для управления RGB-светодиодами",
    )
    parser.add_argument("program", help="путь к файлу исходного кода .glow")
    parser.add_argument(
        "--mode",
        choices=("simulate", "device"),
        default="simulate",
        help="режим работы: simulate (по умолчанию) или device",
    )
    parser.add_argument(
        "--device",
        help="путь к устройству/PTY для режима device (например, /dev/ttyUSB0 или /dev/pts/13)",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=DEFAULT_BAUD,
        help=f"скорость последовательного порта для режима device (по умолчанию {DEFAULT_BAUD})",
    )
    return parser


def read_source(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        raise GlowError(f"не удалось прочитать файл {path!r}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise GlowError(f"файл {path!r} не является текстом UTF-8: {exc}") from exc


def main(argv=None):
    arg_parser = build_arg_parser()
    args = arg_parser.parse_args(argv)

    if args.mode == "device" and not args.device:
        print("Ошибка: для режима device необходимо указать --device PATH", file=sys.stderr)
        return 2

    try:
        source = read_source(args.program)
        tokens = tokenize(source)
        program = parse(tokens)
        check_program(program)
        return execute(
            program,
            mode=args.mode,
            device_path=args.device,
            baud=args.baud,
        )
    except SemanticError as exc:
        errors = exc.errors if getattr(exc, "errors", None) else [exc]
        for error in errors:
            if isinstance(error, GlowError):
                print(error.format(), file=sys.stderr)
            else:
                print(str(error), file=sys.stderr)
        return 1
    except DeviceError as exc:
        print(exc.format(), file=sys.stderr)
        return 2
    except GlowError as exc:
        print(exc.format(), file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 1


if __name__ == "__main__":
    sys.exit(main())
