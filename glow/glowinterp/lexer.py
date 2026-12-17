from dataclasses import dataclass

from .errors import LexerError

KEYWORDS = {
    "leds": "LEDS",
    "set": "SET",
    "color": "COLOR_KEYWORD",
    "brightness": "BRIGHTNESS",
    "on": "ON",
    "off": "OFF",
    "wait": "WAIT",
    "repeat": "REPEAT",
    "all": "ALL",
    "ms": "MS",
    "s": "S",
}

HEX_DIGITS = set("0123456789abcdefABCDEF")
DIGITS = set("0123456789")


@dataclass
class Token:
    kind: str
    value: object
    line: int
    column: int
    lexeme: str

    def format(self):
        if self.kind == "EOF":
            return "конец файла"
        return f"'{self.lexeme}'"


class Lexer:
    def __init__(self, source):
        self.source = source
        self.length = len(source)
        self.pos = 0
        self.line = 1
        self.column = 1

    def _peek(self, offset=0):
        index = self.pos + offset
        if index >= self.length:
            return ""
        return self.source[index]

    def _advance(self):
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _is_ident_start(self, ch):
        return ch.isalpha() or ch == "_"

    def _is_ident_part(self, ch):
        return ch.isalnum() or ch == "_"

    def _skip_ws_and_comments(self):
        while self.pos < self.length:
            ch = self._peek()
            if ch in " \t\r\n":
                self._advance()
            elif ch == "/" and self._peek(1) == "/":
                self._advance()
                self._advance()
                while self.pos < self.length and self._peek() not in "\r\n":
                    self._advance()
            else:
                break

    def _lex_color(self):
        start_line, start_col = self.line, self.column
        start_pos = self.pos
        self._advance()  # '#'
        digits = []
        for _ in range(6):
            ch = self._peek()
            if ch == "" or ch not in HEX_DIGITS:
                # Съедаем оставшуюся часть попытки, чтобы показать понятный фрагмент.
                while self.pos < self.length and self._is_ident_part(self._peek()):
                    self._advance()
                lexeme = self.source[start_pos:self.pos]
                raise LexerError(
                    f"недопустимый цветовой литерал {lexeme!r}: "
                    "требуется ровно шесть шестнадцатеричных цифр #RRGGBB",
                    start_line,
                    start_col,
                )
            digits.append(self._advance())
        next_ch = self._peek()
        if next_ch and (next_ch in HEX_DIGITS or self._is_ident_part(next_ch)):
            while self.pos < self.length and self._is_ident_part(self._peek()):
                self._advance()
            lexeme = self.source[start_pos:self.pos]
            raise LexerError(
                f"недопустимый цветовой литерал {lexeme!r}: "
                "требуется ровно шесть шестнадцатеричных цифр #RRGGBB",
                start_line,
                start_col,
            )
        value = "".join(digits).upper()
        return Token("COLOR", value, start_line, start_col, self.source[start_pos:self.pos])

    def tokenize(self):
        tokens = []
        while True:
            self._skip_ws_and_comments()
            if self.pos >= self.length:
                tokens.append(Token("EOF", None, self.line, self.column, ""))
                return tokens

            ch = self._peek()
            line, col = self.line, self.column
            start_pos = self.pos

            if ch in DIGITS:
                while self.pos < self.length and self._peek() in DIGITS:
                    self._advance()
                lexeme = self.source[start_pos:self.pos]
                tokens.append(Token("INTEGER", int(lexeme), line, col, lexeme))
                continue

            if ch == "#":
                tokens.append(self._lex_color())
                continue

            if self._is_ident_start(ch):
                while self.pos < self.length and self._is_ident_part(self._peek()):
                    self._advance()
                lexeme = self.source[start_pos:self.pos]
                kind = KEYWORDS.get(lexeme)
                if kind is not None:
                    tokens.append(Token(kind, lexeme, line, col, lexeme))
                else:
                    tokens.append(Token("IDENT", lexeme, line, col, lexeme))
                continue

            punctuation = {
                ";": "SEMI",
                "{": "LBRACE",
                "}": "RBRACE",
                "%": "PERCENT",
            }
            if ch in punctuation:
                self._advance()
                tokens.append(Token(punctuation[ch], ch, line, col, ch))
                continue

            raise LexerError(f"недопустимый символ {ch!r}", line, col)


def tokenize(source):
    """Преобразует исходный текст в список токенов (последний — EOF)."""
    return Lexer(source).tokenize()
