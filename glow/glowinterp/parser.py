from .ast_nodes import (
    Program,
    Repeat,
    SetBrightness,
    SetColor,
    Target,
    TurnOff,
    TurnOn,
    Wait,
)
from .errors import ParserError
from .lexer import tokenize


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def _current(self):
        return self.tokens[self.pos]

    def _advance(self):
        token = self._current()
        if token.kind != "EOF":
            self.pos += 1
        return token

    def _expect(self, kind, description):
        token = self._current()
        if token.kind != kind:
            raise ParserError(
                f"ожидалось {description}, получено {token.format()}",
                token.line,
                token.column,
            )
        return self._advance()

    def _parse_target(self):
        token = self._current()
        if token.kind == "ALL":
            self._advance()
            return Target(True, None, token.line, token.column)
        if token.kind == "INTEGER":
            self._advance()
            return Target(False, token.value, token.line, token.column)
        raise ParserError(
            f"ожидалось 'all' или индекс светодиода, получено {token.format()}",
            token.line,
            token.column,
        )

    def _parse_statement(self):
        token = self._current()

        if token.kind == "SET":
            self._advance()
            target = self._parse_target()
            prop = self._current()
            if prop.kind == "COLOR_KEYWORD":
                self._advance()
                color_token = self._expect("COLOR", "цветовой литерал #RRGGBB")
                self._expect("SEMI", "';'")
                return SetColor(target, color_token.value, token.line, token.column)
            if prop.kind == "BRIGHTNESS":
                self._advance()
                value_token = self._expect("INTEGER", "целое значение яркости")
                self._expect("PERCENT", "'%'")
                self._expect("SEMI", "';'")
                return SetBrightness(
                    target,
                    value_token.value,
                    token.line,
                    token.column,
                    value_token.line,
                    value_token.column,
                )
            raise ParserError(
                "ожидалось 'color' или 'brightness', "
                f"получено {prop.format()}",
                prop.line,
                prop.column,
            )

        if token.kind == "ON":
            self._advance()
            target = self._parse_target()
            self._expect("SEMI", "';'")
            return TurnOn(target, token.line, token.column)

        if token.kind == "OFF":
            self._advance()
            target = self._parse_target()
            self._expect("SEMI", "';'")
            return TurnOff(target, token.line, token.column)

        if token.kind == "WAIT":
            self._advance()
            value_token = self._expect("INTEGER", "целое значение задержки")
            unit_token = self._current()
            if unit_token.kind not in ("MS", "S"):
                raise ParserError(
                    f"ожидалась единица времени 'ms' или 's', получено {unit_token.format()}",
                    unit_token.line,
                    unit_token.column,
                )
            self._advance()
            self._expect("SEMI", "';'")
            return Wait(
                value_token.value,
                unit_token.value,
                token.line,
                token.column,
                value_token.line,
                value_token.column,
            )

        if token.kind == "REPEAT":
            self._advance()
            count_token = self._expect("INTEGER", "целое число повторений")
            open_brace = self._expect("LBRACE", "'{'")
            body = []
            while self._current().kind not in ("RBRACE", "EOF"):
                body.append(self._parse_statement())
            if self._current().kind == "EOF":
                eof = self._current()
                raise ParserError(
                    "незакрытый блок 'repeat': отсутствует '}' "
                    f"(блок открыт в строке {open_brace.line}, столбце {open_brace.column})",
                    eof.line,
                    eof.column,
                )
            self._advance()  # '}'
            
            
            return Repeat(
                count_token.value,
                body,
                token.line,
                token.column,
                count_token.line,
                count_token.column,
            )

        if token.kind == "EOF":
            raise ParserError("неожиданный конец файла", token.line, token.column)

        raise ParserError(
            f"неожиданный токен {token.format()}: ожидалась команда",
            token.line,
            token.column,
        )

    def parse_program(self):
        first = self._current()
        if first.kind != "LEDS":
            raise ParserError(
                f"программа должна начинаться с 'leds', получено {first.format()}",
                first.line,
                first.column,
            )
        self._advance()
        count_token = self._expect("INTEGER", "целое количество светодиодов")
        self._expect("SEMI", "';' после объявления leds")

        statements = []
        while self._current().kind != "EOF":
            statements.append(self._parse_statement())

        return Program(
            count_token.value,
            count_token.line,
            count_token.column,
            statements,
        )


def parse(source_or_tokens):
    """Строит AST из исходного текста или списка токенов."""
    if isinstance(source_or_tokens, str):
        tokens = tokenize(source_or_tokens)
    else:
        tokens = source_or_tokens
    return Parser(tokens).parse_program()
