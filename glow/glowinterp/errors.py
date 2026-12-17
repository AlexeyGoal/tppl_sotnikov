
class GlowError(Exception):
    """Базовая ошибка с необязательной позицией в исходном файле."""

    def __init__(self, message, line=None, column=None):
        super().__init__(message)
        self.message = message
        self.line = line
        self.column = column

    def format(self):
        if self.line is not None and self.column is not None:
            return f"Строка {self.line}, столбец {self.column}: {self.message}"
        if self.line is not None:
            return f"Строка {self.line}: {self.message}"
        return self.message


class LexerError(GlowError):
    pass


class ParserError(GlowError):
    pass


class SemanticError(GlowError):
    def __init__(self, errors):
        self.errors = list(errors)
        first = self.errors[0] if self.errors else "семантическая ошибка"
        if isinstance(first, GlowError):
            super().__init__(first.message, first.line, first.column)
        else:
            super().__init__(str(first))


class DeviceError(GlowError):
    pass
