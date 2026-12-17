from dataclasses import dataclass, field


@dataclass
class Target:
    all_leds: bool
    index: int
    line: int
    column: int


@dataclass
class Program:
    leds_count: int
    leds_line: int
    leds_column: int
    statements: list = field(default_factory=list)


@dataclass
class SetColor:
    target: Target
    color: str
    line: int
    column: int


@dataclass
class SetBrightness:
    target: Target
    brightness: int
    line: int
    column: int
    brightness_line: int
    brightness_column: int


@dataclass
class TurnOn:
    target: Target
    line: int
    column: int


@dataclass
class TurnOff:
    target: Target
    line: int
    column: int


@dataclass
class Wait:
    duration: int
    unit: str
    line: int
    column: int
    duration_line: int
    duration_column: int


@dataclass
class Repeat:
    count: int
    body: list
    line: int
    column: int
    count_line: int
    count_column: int
