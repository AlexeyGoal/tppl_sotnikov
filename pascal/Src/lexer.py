"""Лексический анализатор: исходный текст -> список токенов."""

from enum import Enum, auto

from .errors import LexError


class TokKind(Enum):
    BEGIN = auto()
    END = auto()
    ID = auto()
    NUMBER = auto()
    PLUS = auto()
    MINUS = auto()
    MUL = auto()
    MOD = auto()
    PRINT = auto()
    DIV = auto()
    ASSIGN = auto()
    SEMI = auto()
    LPAREN = auto()
    RPAREN = auto()
    DOT = auto()
    EOF = auto()



single = {
    '+': TokKind.PLUS,
    '-': TokKind.MINUS,
    '*': TokKind.MUL,
    '\\': TokKind.DIV,
    '/': TokKind.DIV,
    '%': TokKind.MOD,

    ';': TokKind.SEMI,
    '(': TokKind.LPAREN,
    ')': TokKind.RPAREN,
    '.': TokKind.DOT,
}



class Token:
    __slots__ = ("kind", "value", "line", "col")

    def __init__(self, kind, value, line, col):
        self.kind = kind
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self):
        return f"Token({self.kind.name}, {self.value!r}, {self.line}:{self.col})"


def is_digit(c):
    return '0' <= c <= '9'


def is_id_start(c):
    return ('a' <= c <= 'z') or ('A' <= c <= 'Z') or c == '_'


def is_id_char(c):
    return is_id_start(c) or is_digit(c)


def tokenize(src):
    tokens = []
    i = 0
    n = len(src)
    line = 1
    col = 1

    while i < n:
        c = src[i]

        # Пробельные символы
        if c in (' ', '\t', '\r'):
            i += 1
            col += 1
            continue
        if c == '\n':
            i += 1
            line += 1
            col = 1
            continue

        start_line, start_col = line, col

        # Идентификатор или ключевое слово
        if is_id_start(c):
            j = i
            while j < n and is_id_char(src[j]):
                j += 1
            text = src[i:j]
            upper = text.upper()
            if upper == "BEGIN":
                tokens.append(Token(TokKind.BEGIN, text, start_line, start_col))
            elif upper == "END":
                tokens.append(Token(TokKind.END, text, start_line, start_col))
            elif upper == "PRINT":
                tokens.append(Token(TokKind.PRINT, text, start_line, start_col))
            else:
                tokens.append(Token(TokKind.ID, text, start_line, start_col))
            col += (j - i)
            i = j
            continue

        # Число: digit { digit } [ '.' digit { digit } ]
        if is_digit(c):
            j = i
            while j < n and is_digit(src[j]):
                j += 1
            has_frac = False
            # Точка входит в NUMBER, только если с обеих сторон цифры
            if j < n and src[j] == '.' and j + 1 < n and is_digit(src[j + 1]):
                has_frac = True
                j += 1
                while j < n and is_digit(src[j]):
                    j += 1
            text = src[i:j]
            value = float(text) if has_frac else int(text)
            tokens.append(Token(TokKind.NUMBER, value, start_line, start_col))
            col += (j - i)
            i = j
            continue

        # Двоеточие — только как часть ':='
        if c == ':':
            if i + 1 < n and src[i + 1] == '=':
                tokens.append(Token(TokKind.ASSIGN, ":=", start_line, start_col))
                i += 2
                col += 2
                continue
            raise LexError(start_line, start_col, "недопустимый символ ':'")

        # Односимвольные токены
        if c in single:
            tokens.append(Token(single[c], c, start_line, start_col))
            i += 1
            col += 1
            continue

        
        raise LexError(start_line, start_col, f"недопустимый символ {c!r}")

    
    tokens.append(Token(TokKind.EOF, None, line, col))
    return tokens


