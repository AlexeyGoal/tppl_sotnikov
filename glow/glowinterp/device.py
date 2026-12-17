"""Протокол и клиент устройства Glow."""

import os
import select
import time

try:
    import termios
except ImportError:  # pragma: no cover - не POSIX
    termios = None

from .errors import DeviceError

PROTOCOL_LED_COUNT = 8
DEFAULT_BAUD = 115200


def effective_color(led, brightness_applied=True):
    """Возвращает RGB-строку для кадра устройства.

    Выключенный светодиод передаётся как #000000. Для включённого цвет
    масштабируется яркостью (округление к ближайшему целому).
    """
    if not led.on:
        return "000000"
    r = int(led.color[0:2], 16)
    g = int(led.color[2:4], 16)
    b = int(led.color[4:6], 16)
    if brightness_applied:
        level = led.brightness
        r = (r * level + 50) // 100
        g = (g * level + 50) // 100
        b = (b * level + 50) // 100
    return f"{r:02X}{g:02X}{b:02X}"


def build_frame(leds):
    """Формирует кадр F + 8*RRGGBB без завершающего перевода строки."""
    if len(leds) > PROTOCOL_LED_COUNT:
        raise DeviceError(
            f"протокол устройства поддерживает не более {PROTOCOL_LED_COUNT} светодиодов, "
            f"в программе задано {len(leds)}"
        )
    parts = ["F"]
    for index in range(PROTOCOL_LED_COUNT):
        if index < len(leds):
            parts.append(effective_color(leds[index]))
        else:
            parts.append("000000")
    return "".join(parts)


class DeviceClient:
    """Клиент последовательного устройства (PTY/serial) по протоколу Glow."""

    def __init__(self, path, timeout=5.0, baud=DEFAULT_BAUD):
        self.path = path
        self.timeout = timeout
        self.baud = baud
        self.fd = None
        try:
            self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
        except OSError as exc:
            raise DeviceError(f"не удалось открыть устройство {path!r}: {exc}") from exc
        self._buffer = b""
        try:
            self._configure_serial(baud)
        except Exception:
            self.close()
            raise

    def _configure_serial(self, baud):
        """Переводит tty в raw 8N1 и задаёт скорость обмена (Linux/POSIX)."""
        if termios is None or not os.isatty(self.fd):
            return
        baud_const = getattr(termios, f"B{baud}", None)
        if baud_const is None:
            raise DeviceError(f"неподдерживаемая скорость порта: {baud}")
        try:
            attrs = termios.tcgetattr(self.fd)
        except termios.error as exc:
            raise DeviceError(
                f"не удалось прочитать настройки порта {self.path!r}: {exc}"
            ) from exc
        attrs[0] = 0  # iflag: без преобразований ввода
        attrs[1] = 0  # oflag: без преобразований вывода
        attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0  # lflag: raw-режим, без echo и канонического ввода
        attrs[4] = baud_const  # ispeed
        attrs[5] = baud_const  # ospeed
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 0
        try:
            termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        except termios.error as exc:
            raise DeviceError(
                f"не удалось настроить порт {self.path!r}: {exc}"
            ) from exc

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            finally:
                self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def _read_line(self):
        deadline = time.monotonic() + self.timeout
        while b"\n" not in self._buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise DeviceError("таймаут ожидания ответа устройства")
            ready, _, _ = select.select([self.fd], [], [], remaining)
            if not ready:
                raise DeviceError("таймаут ожидания ответа устройства")
            try:
                chunk = os.read(self.fd, 128)
            except OSError as exc:
                raise DeviceError(f"ошибка чтения от устройства: {exc}") from exc
            if not chunk:
                raise DeviceError("устройство закрыло соединение")
            self._buffer += chunk
        line, self._buffer = self._buffer.split(b"\n", 1)
        return line.rstrip(b"\r").decode("ascii", errors="replace").strip()

    def send_frame(self, frame):
        data = (frame + "\n").encode("ascii")
        try:
            total = 0
            while total < len(data):
                written = os.write(self.fd, data[total:])
                if written <= 0:
                    raise DeviceError("не удалось записать кадр в устройство")
                total += written
        except OSError as exc:
            raise DeviceError(f"ошибка записи в устройство: {exc}") from exc

        while True:
            response = self._read_line()
           
            if response == "READY":
                continue
            break
        if response != "OK":
            if response == "ERR":
                raise DeviceError("устройство отклонило кадр (ERR)")
            raise DeviceError(f"неожиданный ответ устройства: {response!r}")
        return response
