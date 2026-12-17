import sys
import time

from .ast_nodes import (
    Repeat,
    SetBrightness,
    SetColor,
    TurnOff,
    TurnOn,
    Wait,
)
from .checker import MAX_DURATION_MS, check_program
from .device import DEFAULT_BAUD, DeviceClient, build_frame
from .errors import DeviceError


class LedState:
    __slots__ = ("on", "color", "brightness")

    def __init__(self):
        self.on = False
        self.color = "000000"
        self.brightness = 100


class Interpreter:
    def __init__(
        self,
        program,
        mode="simulate",
        device_path=None,
        baud=DEFAULT_BAUD,
        out=None,
        sleep=time.sleep,
    ):
        self.program = program
        self.mode = mode
        self.device_path = device_path
        self.baud = baud
        self.out = out if out is not None else sys.stdout
        self.sleep = sleep
        self.virtual_time_ms = 0
        self.leds = [LedState() for _ in range(max(program.leds_count, 0))]
        self.trace = []
        self.frames_sent = 0
        self.device = None

    def _emit_line(self, line):
        self.trace.append(line)
        print(line, file=self.out)

    def _trace_led(self, index):
        led = self.leds[index]
        state = "on" if led.on else "off"
        self._emit_line(
            f"{self.virtual_time_ms}ms: LED {index} {state}, "
            f"color #{led.color}, brightness {led.brightness}%"
        )

    def _trace_all(self):
        self._emit_line(
            f"{self.virtual_time_ms}ms: "
            + f"{len(self.leds)} LED(s), "
            + ", ".join(
                f"LED {i} {'on' if led.on else 'off'} "
                f"color #{led.color} brightness {led.brightness}%"
                for i, led in enumerate(self.leds)
            )
        )

    def _targets(self, target):
        if target.all_leds:
            return range(len(self.leds))
        return (target.index,)

    def _apply_and_notify(self, target):
        if self.mode == "device":
            self._send_current_frame()
        else:
            for index in self._targets(target):
                self._trace_led(index)

    def _send_current_frame(self):
        frame = build_frame(self.leds)
        self.device.send_frame(frame)
        self.frames_sent += 1

    def _execute_statements(self, statements):
        for stmt in statements:
            self._execute_statement(stmt)

    def _execute_statement(self, stmt):
        if isinstance(stmt, SetColor):
            for index in self._targets(stmt.target):
                self.leds[index].color = stmt.color
            self._apply_and_notify(stmt.target)
        elif isinstance(stmt, SetBrightness):
            for index in self._targets(stmt.target):
                self.leds[index].brightness = stmt.brightness
            self._apply_and_notify(stmt.target)
        elif isinstance(stmt, TurnOn):
            for index in self._targets(stmt.target):
                self.leds[index].on = True
            self._apply_and_notify(stmt.target)
        elif isinstance(stmt, TurnOff):
            for index in self._targets(stmt.target):
                self.leds[index].on = False
            self._apply_and_notify(stmt.target)
        elif isinstance(stmt, Wait):
            duration_ms = stmt.duration * (1000 if stmt.unit == "s" else 1)
            if self.mode == "device":
                if duration_ms > 0:
                    self.sleep(duration_ms / 1000.0)
            self.virtual_time_ms += duration_ms
        elif isinstance(stmt, Repeat):
            for _ in range(stmt.count):
                self._execute_statements(stmt.body)
        else:
            raise RuntimeError(f"неизвестный узел AST: {type(stmt).__name__}")

    def run(self):
        check_program(self.program)
        if self.mode == "simulate":
            # Начальное состояние: каждый светодиод в отдельной строке трассы.
            for index in range(len(self.leds)):
                self._trace_led(index)
            self._execute_statements(self.program.statements)
            self._emit_line(f"Время завершения программы: {self.virtual_time_ms} ms.")
            return 0

        if self.mode != "device":
            raise ValueError(f"неизвестный режим: {self.mode}")
        if not self.device_path:
            raise DeviceError("для режима устройства не указан путь к устройству (--device)")
        if len(self.leds) > 8:
            raise DeviceError(
                f"протокол устройства поддерживает не более 8 светодиодов, "
                f"в программе задано {len(self.leds)}"
            )
        self.device = DeviceClient(self.device_path, baud=self.baud)
        try:
            self._execute_statements(self.program.statements)
        finally:
            self.device.close()
            self.device = None
        return 0


def execute(
    program,
    mode="simulate",
    device_path=None,
    baud=DEFAULT_BAUD,
    out=None,
    sleep=time.sleep,
):
    return Interpreter(
        program,
        mode=mode,
        device_path=device_path,
        baud=baud,
        out=out,
        sleep=sleep,
    ).run()
