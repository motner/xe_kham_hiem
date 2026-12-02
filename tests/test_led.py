"""2 LED trang thai (led.py): xanh = san sang, do = vat can gan hoac su co."""
import pathlib
import sys
import types
import unittest
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'firmware'))
import config
from led import Lights

GREEN, RED, OFF = (True, False), (False, True), (False, False)


def fake_robot(front=None, **kw):
    r = types.SimpleNamespace(fault=None, session=None, reason='boot',
                              scanner=types.SimpleNamespace(front_cm=front))
    r.__dict__.update(kw)
    return r


class LightsTests(unittest.TestCase):
    def setUp(self):
        self.writes = []
        self.lights = Lights(config, lambda g, r: self.writes.append((g, r)))
        self.lights.ready = True

    def test_off_until_wifi_connected(self):
        self.lights.ready = False
        self.assertEqual(self.lights.state(fake_robot()), OFF)

    def test_ready_is_green(self):
        self.assertEqual(self.lights.state(fake_robot()), GREEN)
        self.assertEqual(self.lights.state(fake_robot(front=80, session='s', reason='running')), GREEN)
        # Nguoi lai tu tha joystick: khong phai su co.
        self.assertEqual(self.lights.state(fake_robot(reason='released')), GREEN)

    def test_obstacle_is_red(self):
        self.assertEqual(self.lights.state(fake_robot(front=config.LED_OBSTACLE_CM - 1)), RED)
        self.assertEqual(self.lights.state(fake_robot(front=config.LED_OBSTACLE_CM)), GREEN)

    def test_fault_or_lost_connection_is_red(self):
        self.assertEqual(self.lights.state(fake_robot(fault='motor_stop_error')), RED)
        self.assertEqual(self.lights.state(fake_robot(reason='command_timeout')), RED)
        # Nguoi lai lay lai quyen dieu khien: het do.
        self.assertEqual(self.lights.state(fake_robot(reason='armed', session='s')), GREEN)

    def test_writes_only_on_change(self):
        robot = fake_robot()
        self.lights.update(robot)
        self.lights.update(robot)
        robot.scanner.front_cm = 10
        self.lights.update(robot)
        self.assertEqual(self.writes, [GREEN, RED])


class LedConfigTests(unittest.TestCase):
    def test_default_led_config_valid(self):
        with patch.multiple(config, LED_ENABLED=True):
            config.validate_hardware()

    def test_led_pin_must_not_clash(self):
        for pin in (config.SERVO_PIN, config.LED_GREEN_PIN):
            with patch.multiple(config, LED_ENABLED=True, LED_RED_PIN=pin):
                with self.assertRaises(ValueError):
                    config.validate_hardware()


if __name__ == '__main__':
    unittest.main()
