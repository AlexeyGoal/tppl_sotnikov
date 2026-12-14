import sys
import json

from Src.errors import LexError, SyntaxErrorP, RuntimeErrorP
from Src.lexer import tokenize
from Src.parser import parse
from Src.interpreter import interpret


def main(argv):
    if len(argv) != 2:
        print("usage: python main.py path/to/program.pas", file=sys.stderr)
        return 1

    path = argv[1]
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
    except FileNotFoundError:
        print(f"{path}: file not found", file=sys.stderr)
        return 1
    except IsADirectoryError:
        print(f"{path}: is a directory", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"{path}: {e}", file=sys.stderr)
        return 1

    try:
        tokens = tokenize(src)
        program = parse(tokens)
        result = interpret(program)
    except LexError as e:
        print(f"{path}:{e.line}:{e.col}: lexical: {e.message}", file=sys.stderr)
        return 1
    except SyntaxErrorP as e:
        print(f"{path}:{e.line}:{e.col}: syntax: {e.message}", file=sys.stderr)
        return 1
    except RuntimeErrorP as e:
        print(f"{path}:{e.line}:{e.col}: runtime: {e.message}", file=sys.stderr)
        return 1

    
    out = {k: result[k] for k in sorted(result)}
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))