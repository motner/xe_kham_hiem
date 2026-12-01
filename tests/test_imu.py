"""Gyro: goc ban do lay tu gyro, giu huong khi di thang (khong can ESP32)."""
import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'firmware'))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import config
from imu import Gyro
from robot import Robot
from test_control import make_wheel


def dps_to_raw(dps):
    return int(round(dps * 65.5))


class GyroTests(unittest.TestCase):
    def test_calibrate_and_sign(self):
        raw = [dps_to_raw(3.0)]
        g = Gyro(lambda: raw[0])
        g.calibrate(20)
        self.assertAlmostEqual(g.bias, 3.0, delta=0.02)
        raw[0] = dps_to_raw(3.0 + 90)   # chip: +Z = quay trai 90 do/s
        rate = g.update(still=False)
        self.assertAlmostEqual(math.degrees(rate), -90, delta=0.1)  # quy uoc xe: duong = quay phai

    def test_still_tracks_bias_drift(self):
        raw = [dps_to_raw(1.0)]
        g = Gyro(lambda: raw[0])
        g.calibrate(10)
        raw[0] = dps_to_raw(2.0)
        for _ in range(300):
            self.assertEqual(g.update(still=True), 0.0)
        self.assertAlmostEqual(g.bias, 2.0, delta=0.05)

    def test_read_errors_set_fault(self):
        def boom():
            raise OSError(5)
        g = Gyro(boom)
        for _ in range(5):
            self.assertIsNone(g.update(still=False))
        self.assertEqual(g.fault, 'imu_read_error')


class FakeGyro:
    def __init__(self):
        self.rate = 0.0
        self.fault = None
        self.stills = []

    def update(self, still):
        self.stills.append(still)
        return 0.0 if still else self.rate

    def status(self):
        return {'ok': self.fault is None}


class RobotGyroTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.wheels = [make_wheel(n) for n in ('front_left', 'rear_left', 'rear_right', 'front_right')]
        self.gyro = FakeGyro()
        self.robot = Robot(self.wheels, config, clock=lambda: self.now, gyro=self.gyro)
        self.session = self.robot.arm()
        self.seq = 0

    def command(self, throttle, steering, maximum=100):
        self.seq += 1
        self.robot.command(self.session, self.seq, throttle, steering, maximum)

    def step(self, n=1):
        for _ in range(n):
            self.now += 50
            self.robot.update(0.05)

    def targets(self):
        left = [w.requested for w in self.wheels if w.name.endswith('_left')]
        right = [w.requested for w in self.wheels if w.name.endswith('_right')]
        return left[0], right[0]

    def test_heading_from_gyro_not_encoder(self):
        self.command(0, 1)          # xoay tai cho: banh dung yen trong fake
        self.gyro.rate = math.radians(90)
        self.step(20)               # 1 s
        self.assertAlmostEqual(math.degrees(self.robot.odometry.th), 90, delta=0.5)

    def test_small_steering_is_ignored_and_hold_corrects(self):
        self.command(1, 0.05)
        self.assertIsNotNone(self.robot.hold_target)
        self.assertEqual(self.targets(), (100, 100))
        # Xe troi sang phai 10 do/s: gyro cong vao goc, giu huong lam ben phai nhanh hon.
        self.gyro.rate = math.radians(10)
        self.step(10)
        left, right = self.targets()
        self.assertLess(left, right)
        self.assertGreaterEqual(min(left, right), config.MIN_WHEEL_RPM)
        self.assertLessEqual(max(left, right), config.MAX_RPM)

    def test_hold_in_reverse_turns_correct_way(self):
        self.command(-1, 0)
        self.gyro.rate = math.radians(10)   # xe dang quay phai khi lui
        self.step(10)
        left, right = self.targets()
        # Can quay trai: left - right < 0 (theo cong thuc goc encoder) -> |left| lon hon khi lui.
        self.assertLess(left, right)
        self.assertLess(left, 0)
        self.assertLess(right, 0)

    def test_real_turn_disables_hold(self):
        self.command(1, 0)
        self.assertIsNotNone(self.robot.hold_target)
        self.command(1, 0.5)
        self.assertIsNone(self.robot.hold_target)

    def test_gyro_fault_falls_back(self):
        self.gyro.fault = 'imu_read_error'
        self.command(1, 0.05)
        self.assertIsNone(self.robot.hold_target)
        self.assertNotEqual(*self.targets())   # lech joystick duoc giu nguyen nhu truoc

    def test_still_flag_only_when_stopped(self):
        self.step(12)
        self.assertTrue(self.gyro.stills[-1])
        self.command(1, 0)
        self.step(1)
        self.assertFalse(self.gyro.stills[-1])


if __name__ == '__main__':
    unittest.main()
