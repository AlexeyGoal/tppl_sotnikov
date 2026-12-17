import io
import os
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from glowinterp.checker import MAX_DURATION_MS, check_program
from glowinterp.device import DeviceClient, build_frame, effective_color
from glowinterp.errors import DeviceError, LexerError, ParserError, SemanticError
from glowinterp.interpreter import Interpreter, LedState
from glowinterp.lexer import tokenize
from glowinterp.parser import parse


def compile_source(source):
    program = parse(tokenize(source))
    check_program(program)
    return program


def run_trace(source):
    out = io.StringIO()
    interpreter = Interpreter(compile_source(source), mode="simulate", out=out)
    interpreter.run()
    return interpreter.trace, out.getvalue()


class LexerTests(unittest.TestCase):
    def test_tokenization_valid_program(self):
        source = """leds 3; // комментарий
        set all color #00aaFF;
        repeat 2 { on 1; wait 300 ms; }
        """
        tokens = tokenize(source)
        kinds = [token.kind for token in tokens]
        self.assertEqual(
            kinds,
            [
                "LEDS",
                "INTEGER",
                "SEMI",
                "SET",
                "ALL",
                "COLOR_KEYWORD",
                "COLOR",
                "SEMI",
                "REPEAT",
                "INTEGER",
                "LBRACE",
                "ON",
                "INTEGER",
                "SEMI",
                "WAIT",
                "INTEGER",
                "MS",
                "SEMI",
                "RBRACE",
                "EOF",
            ],
        )
        color_token = tokens[6]
        self.assertEqual(color_token.value, "00AAFF")
        self.assertEqual((color_token.line, color_token.column), (2, 23))
        wait_number = tokens[15]
        self.assertEqual((wait_number.value, wait_number.line, wait_number.column), (300, 3, 31))

    def test_no_space_between_number_and_unit(self):
        tokens = tokenize("wait 500ms; wait 1s;")
        self.assertEqual(
            [token.kind for token in tokens],
            ["WAIT", "INTEGER", "MS", "SEMI", "WAIT", "INTEGER", "S", "SEMI", "EOF"],
        )

    def test_invalid_color_and_symbol(self):
        with self.assertRaises(LexerError) as ctx:
            tokenize("leds 1;\nset 0 color #FF00;")
        self.assertEqual(ctx.exception.line, 2)
        self.assertIn("цветовой литерал", ctx.exception.message)

        with self.assertRaises(LexerError) as ctx:
            tokenize("leds 1;\n@")
        self.assertEqual((ctx.exception.line, ctx.exception.column), (2, 1))
        self.assertIn("недопустимый символ", ctx.exception.message)


class ParserTests(unittest.TestCase):
    def test_syntax_error_position(self):
        with self.assertRaises(ParserError) as ctx:
            parse(tokenize("leds 1;\nset 0 color #FF0000\n"))
        error = ctx.exception
        self.assertEqual(error.line, 3)
        self.assertEqual(error.column, 1)
        self.assertIn("';'", error.message)

    def test_unclosed_block(self):
        with self.assertRaises(ParserError) as ctx:
            parse(tokenize("leds 1;\nrepeat 2 {\n on 0;\n"))
        self.assertEqual(ctx.exception.line, 4)
        self.assertIn("незакрытый блок", ctx.exception.message)

    def test_program_must_start_with_leds(self):
        with self.assertRaises(ParserError) as ctx:
            parse(tokenize("set all brightness 50%;"))
        self.assertEqual((ctx.exception.line, ctx.exception.column), (1, 1))
        self.assertIn("leds", ctx.exception.message)


class SemanticTests(unittest.TestCase):
    def test_index_out_of_range_and_brightness(self):
        program = parse(tokenize("leds 3;\nset 5 brightness 150%;"))
        with self.assertRaises(SemanticError) as ctx:
            check_program(program)
        messages = [error.format() for error in ctx.exception.errors]
        self.assertIn("Строка 2: индекс светодиода 5 вне диапазона 0..2", messages)
        self.assertIn("Строка 2: яркость 150% вне диапазона 0-100%", messages)

    def test_repeat_zero_body_is_still_checked(self):
        program = parse(tokenize("leds 2;\nrepeat 0 {\n set 9 color #FFFFFF;\n}\n"))
        with self.assertRaises(SemanticError) as ctx:
            check_program(program)
        self.assertTrue(any("индекс светодиода 9" in e.format() for e in ctx.exception.errors))

    def test_leds_positive(self):
        program = parse(tokenize("leds 0;"))
        with self.assertRaises(SemanticError) as ctx:
            check_program(program)
        self.assertIn("положительным", ctx.exception.errors[0].format())

    def test_duration_limit(self):
        too_big = MAX_DURATION_MS + 1
        program = parse(tokenize(f"leds 1;\nwait {too_big}ms;"))
        with self.assertRaises(SemanticError) as ctx:
            check_program(program)
        self.assertIn("превышает", ctx.exception.errors[0].format())

    def test_wait_zero_valid(self):
        compile_source("leds 1;\nwait 0ms;\nrepeat 0 { wait 1s; }")


class InterpreterTests(unittest.TestCase):
    def test_trace_example_and_time(self):
        source = """leds 1;
            set 0 color #FF0000;
            on 0;
            wait 500ms;
            off 0;
            """
        trace, output = run_trace(source)
        self.assertEqual(
            trace,
            [
                "0ms: LED 0 off, color #000000, brightness 100%",
                "0ms: LED 0 off, color #FF0000, brightness 100%",
                "0ms: LED 0 on, color #FF0000, brightness 100%",
                "500ms: LED 0 off, color #FF0000, brightness 100%",
                "Время завершения программы: 500 ms.",
            ],
        )
        self.assertEqual(output, "\n".join(trace) + "\n")

    def test_color_and_brightness_preserved_after_off_on(self):
        source = """leds 1;
            set 0 color #123456;
            set 0 brightness 40%;
            on 0;
            off 0;
            on 0;
            """
        trace, _ = run_trace(source)
        self.assertEqual(trace[3], "0ms: LED 0 on, color #123456, brightness 40%")
        self.assertEqual(trace[4], "0ms: LED 0 off, color #123456, brightness 40%")
        self.assertEqual(trace[5], "0ms: LED 0 on, color #123456, brightness 40%")

    def test_repeat_zero_and_nested_loops(self):
        source = """leds 1;
            repeat 0 { on 0; wait 5s; }
            repeat 2 {
            repeat 3 { on 0; off 0; }
            wait 100ms;
            }
            """
        trace, _ = run_trace(source)
        # 2 * (3 * 2) = 12 строк состояний плюс начальная строка.
        led_lines = [line for line in trace if "LED 0" in line]
        self.assertEqual(len(led_lines), 13)
        self.assertEqual(trace[-1], "Время завершения программы: 200 ms.")

    def test_all_applies_to_every_led_at_same_time(self):
        source = """leds 3;
            set all color #00FF00;
            set all brightness 75%;
            on all;
            wait 1s;
            off all;
            """
        trace, _ = run_trace(source)
        initial = trace[:3]
        self.assertEqual(
            initial,
            [
                "0ms: LED 0 off, color #000000, brightness 100%",
                "0ms: LED 1 off, color #000000, brightness 100%",
                "0ms: LED 2 off, color #000000, brightness 100%",
            ],
        )
        # set all color -> 3 строки, set all brightness -> 3, on all -> 3
        on_lines = trace[3 + 3 + 3:3 + 3 + 3 + 3]
        self.assertEqual(
            on_lines,
            [
                "0ms: LED 0 on, color #00FF00, brightness 75%",
                "0ms: LED 1 on, color #00FF00, brightness 75%",
                "0ms: LED 2 on, color #00FF00, brightness 75%",
            ],
        )
        off_lines = trace[-4:-1]
        self.assertTrue(all(line.startswith("1000ms:") and " off," in line for line in off_lines))
        self.assertEqual(trace[-1], "Время завершения программы: 1000 ms.")

    def test_time_accumulation_and_units(self):
        source = "leds 1;\nwait 250ms;\nwait 1s;\nwait 0ms;\nwait 2s;\n"
        trace, _ = run_trace(source)
        self.assertEqual(trace[-1], "Время завершения программы: 3250 ms.")


class DeviceProtocolTests(unittest.TestCase):
    def test_frame_pads_to_eight_leds(self):
        leds = [LedState()]
        leds[0].on = True
        leds[0].color = "FF0000"
        self.assertEqual(build_frame(leds), "F" + "FF0000" + "000000" * 7)

    def test_brightness_and_off_in_frame(self):
        led = LedState()
        led.on = True
        led.color = "FFFFFF"
        led.brightness = 50
        self.assertEqual(effective_color(led), "808080")
        led.on = False
        self.assertEqual(effective_color(led), "000000")

    def test_too_many_leds_for_device_frame(self):
        with self.assertRaises(DeviceError):
            build_frame([LedState() for _ in range(9)])

    def test_device_client_configures_serial_port(self):
        import pty
        import termios

        master_fd, slave_fd = pty.openpty()
        path = os.ttyname(slave_fd)
        try:
            with DeviceClient(path, baud=115200) as client:
                attrs = termios.tcgetattr(client.fd)
                self.assertEqual(attrs[0], 0)
                self.assertEqual(attrs[1], 0)
                self.assertEqual(attrs[3], 0)
                self.assertEqual(attrs[4], termios.B115200)
                self.assertEqual(attrs[5], termios.B115200)
            with self.assertRaises(DeviceError) as ctx:
                DeviceClient(path, baud=123456)
            self.assertIn("неподдерживаемая скорость", ctx.exception.message)
        finally:
            os.close(slave_fd)
            os.close(master_fd)

    def test_device_mode_with_pty(self):
        import pty
        import tty

        master_fd, slave_fd = pty.openpty()
        tty.setraw(master_fd)
        tty.setraw(slave_fd)
        slave_path = os.ttyname(slave_fd)
        received = []
        errors = []

        def fake_device():
            try:
                # Как и предоставленный simulator.py, сообщаем READY при подключении.
                os.write(master_fd, b"READY\n")
                buffer = b""
                while True:
                    chunk = os.read(master_fd, 1024)
                    if not chunk:
                        break
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        received.append(line.rstrip(b"\r").decode("ascii"))
                        os.write(master_fd, b"OK\n")
            except OSError:
                pass
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        thread = threading.Thread(target=fake_device, daemon=True)
        thread.start()
        try:
            source = "leds 2;\nset all color #FF0000;\non 0;\nwait 10ms;\noff 0;\n"
            program = compile_source(source)
            out = io.StringIO()
            interpreter = Interpreter(
                program,
                mode="device",
                device_path=slave_path,
                out=out,
                sleep=lambda seconds: None,
            )
            interpreter.run()
        finally:
            os.close(slave_fd)
            os.close(master_fd)
            thread.join(timeout=1)

        self.assertEqual(errors, [])
        self.assertEqual(
            received,
            [
                "F" + "000000" * 8,
                "F" + "FF0000" + "000000" * 7,
                "F" + "000000" * 8,
            ],
        )
        self.assertEqual(interpreter.virtual_time_ms, 10)


class CliTests(unittest.TestCase):
    def run_cli(self, source, *args):
        with tempfile.NamedTemporaryFile("w", suffix=".glow", delete=False, encoding="utf-8") as f:
            f.write(source)
            path = f.name
        try:
            return subprocess.run(
                [sys.executable, os.path.join(ROOT, "main.py"), path, *args],
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
        finally:
            os.unlink(path)

    def test_successful_cli(self):
        result = self.run_cli("leds 1;\non 0;\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("0ms: LED 0 on", result.stdout)
        self.assertIn("Время завершения программы: 0 ms.", result.stdout)

    def test_semantic_errors_cli(self):
        result = self.run_cli("leds 3;\nset 5 brightness 150%;\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Строка 2: индекс светодиода 5 вне диапазона 0..2", result.stderr)
        self.assertIn("Строка 2: яркость 150% вне диапазона 0-100%", result.stderr)

    def test_missing_file_cli(self):
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "main.py"), "/nonexistent/nope.glow"],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("не удалось прочитать файл", result.stderr)


if __name__ == "__main__":
    unittest.main()
