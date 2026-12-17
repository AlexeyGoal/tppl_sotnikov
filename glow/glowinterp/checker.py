"""Семантическая проверка программы Glow."""

from .ast_nodes import (
    Repeat,
    SetBrightness,
    SetColor,
    TurnOff,
    TurnOn,
    Wait,
)
from .errors import GlowError, SemanticError

# Максимальная длительность одной команды wait в миллисекундах.
# Выбрано максимальное значение знакового 32-битного целого.
MAX_DURATION_MS = 2_147_483_647


def _check_target(target, leds_count, errors):
    if target.all_leds:
        return
    if leds_count > 0 and not (0 <= target.index < leds_count):
        errors.append(
            GlowError(
                f"индекс светодиода {target.index} вне диапазона 0..{leds_count - 1}",
                target.line,
            )
        )


def _check_statements(statements, leds_count, errors):
    for stmt in statements:
        if isinstance(stmt, SetColor):
            _check_target(stmt.target, leds_count, errors)
        elif isinstance(stmt, SetBrightness):
            _check_target(stmt.target, leds_count, errors)
            if not (0 <= stmt.brightness <= 100):
                errors.append(
                    GlowError(
                        f"яркость {stmt.brightness}% вне диапазона 0-100%",
                        stmt.brightness_line,
                    )
                )
        elif isinstance(stmt, (TurnOn, TurnOff)):
            _check_target(stmt.target, leds_count, errors)
        elif isinstance(stmt, Wait):
            duration_ms = stmt.duration * (1000 if stmt.unit == "s" else 1)
            if duration_ms > MAX_DURATION_MS:
                errors.append(
                    GlowError(
                        f"длительность {stmt.duration}{stmt.unit} ({duration_ms} ms) "
                        f"превышает максимальное значение {MAX_DURATION_MS} ms",
                        stmt.duration_line,
                    )
                )
        elif isinstance(stmt, Repeat):
            # Проверяем тело даже при repeat 0.
            _check_statements(stmt.body, leds_count, errors)


def check_program(program):
    errors = []
    if program.leds_count <= 0:
        errors.append(
            GlowError(
                "количество светодиодов должно быть положительным",
                program.leds_line,
            )
        )
    _check_statements(program.statements, program.leds_count, errors)
    if errors:
        raise SemanticError(errors)
    return program
