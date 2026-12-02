import math
import time
import os
import binascii
from odometry import Odometry, wrap_angle
from nav import Navigator, parse_points


def now_ms():
    if hasattr(time, 'ticks_ms'):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def elapsed_ms(now, before):
    return time.ticks_diff(now, before) if hasattr(time, 'ticks_diff') else now - before


class Robot:
    def __init__(self, wheels, cfg, clock=now_ms, scanner=None, gyro=None):
        self.wheels, self.cfg, self.clock = wheels, cfg, clock
        self.scanner = scanner
        self.gyro = gyro
        self.lights = None        # Lights (led.py): 2 LED xanh/do
        self.hold_target = None   # huong can giu khi di thang (rad), None = khong giu
        self.hold_sign = True
        self.nav = None           # Navigator khi dang tu quay ve
        self.nav_info = None      # trang thai lan quay ve gan nhat (cho trang web)
        self.hold_correction = 0.0
        self.still_s = 0.0
        self.odometry = Odometry()
        self.ready = bool(wheels) and len(wheels) == 4
        self.session = None
        self.sequence = -1
        self.last_command = clock()
        self.fault = None
        self.reason = 'boot' if self.ready else 'hardware_disabled'
        if self.ready and gyro is None:
            # Huong xe chi lay tu gyro: khong co IMU thi khoa dong co, bao loi tren web.
            self.fault = 'imu_missing'
        self.loop_ms = 0
        self.left = self.right = 0.0

    def check_timeout(self):
        if self.session and elapsed_ms(self.clock(), self.last_command) > self.cfg.COMMAND_TIMEOUT_MS:
            self.stop('command_timeout')

    def clear_recoverable_faults(self):
        # Tre vong lap va banh khong co xung chi dung xe; lan keo moi duoc thu lai,
        # khong phai khoi dong lai bo. Loi dung motor/ngoai le van bi chot.
        if self.fault == 'control_loop_late':
            print('Xoa loi:', self.fault)
            self.fault = None
        for wheel in self.wheels:
            if wheel.fault and wheel.fault.startswith('encoder_or_stall:'):
                print('Xoa loi:', wheel.fault)
                wheel.clear_stall()

    def arm(self):
        if self.nav:
            # Nguoi lai cam joystick: huy quay ve, tra quyen lai ngay.
            self.stop('return_cancelled')
        self.check_timeout()
        if self.ready and not self.session:
            self.clear_recoverable_faults()
        if not self.ready or self.fault:
            raise ValueError(self.fault or 'hardware_disabled')
        if self.session:
            raise ValueError('controller_busy')
        self.stop('armed')
        self.session = binascii.hexlify(os.urandom(16)).decode()
        self.sequence = -1
        self.last_command = self.clock()
        return self.session

    def command(self, session, sequence, throttle, steering, max_rpm):
        if self.nav:
            raise ValueError('returning')
        self.check_timeout()
        if self.ready and not self.fault and not self.session and self.reason == 'command_timeout':
            # Rieng voi loi khac: web duoc phep xin quyen lai neu nguoi lai van giu joystick.
            raise ValueError('command_timeout')
        if not self.ready or self.fault or not self.session or session != self.session:
            raise ValueError('invalid_or_expired_session')
        if type(sequence) is not int or sequence < 0 or sequence > 1000000000 or sequence <= self.sequence:
            raise ValueError('stale_sequence')
        if not all(type(x) in (int, float) and math.isfinite(x) for x in (throttle, steering, max_rpm)):
            raise ValueError('invalid_number')
        if not (-1 <= throttle <= 1 and -1 <= steering <= 1 and 0 <= max_rpm <= self.cfg.MAX_RPM):
            raise ValueError('command_out_of_range')
        straight = (self._gyro_ok() and throttle != 0
                    and abs(steering) <= getattr(self.cfg, 'HEADING_HOLD_MAX_STEERING', 0))
        if straight:
            # Joystick gan nhu thang: bo lai lech nho cua ngon tay, gyro tu giu huong.
            steering = 0
        left, right = throttle + steering, throttle - steering
        scale = max(1, abs(left), abs(right))
        self.left = self._drivable(left / scale * max_rpm)
        self.right = self._drivable(right / scale * max_rpm)
        if straight and self.left:
            previous = self.hold_target is not None and self.hold_sign == (self.left > 0)
            if not previous:
                self.hold_target = self.odometry.th
                self.hold_sign = self.left > 0
        else:
            self.hold_target = None
            self.hold_correction = 0.0
        self.sequence = sequence
        self.last_command = self.clock()
        self.reason = 'running' if self.left or self.right else 'idle'
        self._apply_targets()

    def _gyro_ok(self):
        return self.gyro is not None and self.gyro.fault is None

    def _apply_targets(self):
        left, right = self.left, self.right
        if self.hold_target is not None and left and left == right:
            # Cong/tru vi sai RPM nhung giu moi ben trong [MIN_WHEEL_RPM, MAX_RPM],
            # de khong ben nao bi _drivable() cat ve 0 (xe se giat sang mot ben).
            sign = 1 if left > 0 else -1
            low, high = self.cfg.MIN_WHEEL_RPM, self.cfg.MAX_RPM
            base = abs(left)
            corr = max(-(high - low), min(high - low, self.hold_correction))
            l_mag, r_mag = base + sign * corr, base - sign * corr
            # Ben vuot tran thi giam ben kia thay vi cat (giu nguyen vi sai).
            over = max(l_mag, r_mag) - high
            if over > 0:
                l_mag, r_mag = l_mag - over, r_mag - over
            under = low - min(l_mag, r_mag)
            if under > 0:
                l_mag, r_mag = l_mag + under, r_mag + under
            l_mag, r_mag = max(low, min(high, l_mag)), max(low, min(high, r_mag))
            left, right = sign * l_mag, sign * r_mag
        for wheel in self.wheels:
            # Thu tu danh sach la thu tu test; ben trai/phai lay tu ten banh.
            target = left if wheel.name.endswith('_left') else right
            wheel.set_target_rpm(target)
            if wheel.requested == 0:
                wheel.stop()

    def _update_heading_hold(self, rate):
        if self.hold_target is None or not self.session or not self._gyro_ok():
            if self.hold_target is not None and not self._gyro_ok():
                self.hold_target = None
                self.hold_correction = 0.0
                if self.session:
                    self._apply_targets()
            return
        # err > 0: xe lech sang phai -> can quay trai: ben trai cham lai, ben phai nhanh len.
        err = wrap_angle(self.odometry.th - self.hold_target)
        corr = -(self.cfg.HEADING_KP_RPM_PER_RAD * err + self.cfg.HEADING_KD_RPM_PER_RAD_S * (rate or 0))
        limit = self.cfg.HEADING_MAX_CORRECTION_RPM
        self.hold_correction = max(-limit, min(limit, corr))
        self._apply_targets()

    def _drivable(self, rpm):
        # Duoi nguong banh chay giat: dung han de xe xoay quanh ben trong khi re gat.
        return rpm if abs(rpm) >= self.cfg.MIN_WHEEL_RPM else 0

    def start_return(self, raw_points):
        """Chay theo duong ve (danh sach [x, y] do trang web tinh). Ket thuc o diem cuoi."""
        points = parse_points(raw_points, self.cfg.RETURN_MAX_WAYPOINTS)
        self.check_timeout()
        if not self.ready or self.fault:
            raise ValueError(self.fault or 'hardware_disabled')
        if self.session:
            raise ValueError('controller_busy')
        self.clear_recoverable_faults()
        self.stop('returning')
        self.nav = Navigator(self.cfg, points)
        self.nav_info = self.nav.info()
        self.reason = 'returning'
        if self.scanner:
            self.scanner.look_ahead()

    def _update_nav(self, dt):
        nav = self.nav
        front = self.scanner.front_cm if self.scanner else None
        left, right = nav.update(self.odometry, front, dt)
        self.nav_info = nav.info()
        if nav.result:
            self.stop(nav.result)
            return
        if not left and not right and nav.state == 'settle' and nav.settle >= 0.25:
            # Xe da dung han: quen chieu cu de lenh ke tiep (co the nguoc chieu) chay ngay,
            # khong phai cho REVERSE_WAIT_MS. Neu khong, mot ben chay truoc lam xe lech huong.
            for wheel in self.wheels:
                if abs(wheel.encoder.rpm) <= self.cfg.REVERSE_SAFE_RPM:
                    wheel.direction = 0
        self.left, self.right = left, right
        for wheel in self.wheels:
            target = left if wheel.name.endswith('_left') else right
            wheel.set_target_rpm(target)
            if target == 0:
                wheel.stop()

    def reset_map(self):
        if self.nav:
            raise ValueError('vehicle_moving')
        if self.left or self.right:
            raise ValueError('vehicle_moving')
        self.odometry.reset()

    def _update_odometry(self, rate=None, dt=0.0):
        # Cong quang duong moi cua tung banh, khong cong gia tri tich luy: banh loi roi hoi lai
        # lam doi so banh tinh trung binh, neu khong vi tri tren ban do se nhay.
        left = right = 0.0
        left_count = right_count = 0
        for wheel in self.wheels:
            distance = wheel.signed_distance_m()
            moved = distance - wheel.last_distance_m
            wheel.last_distance_m = distance
            if wheel.fault:
                continue
            if wheel.name.endswith('_left'):
                left += moved
                left_count += 1
            else:
                right += moved
                right_count += 1
        if self.gyro is None:
            return
        # Doc loi le mot lan (rate None): dung toc do quay lan truoc.
        dth = (rate if rate is not None else self.gyro.rate) * dt
        if left_count and right_count:
            self.odometry.update(left / left_count, right / right_count, dth)
        else:
            self.odometry.update(0.0, 0.0, dth)

    def stop(self, reason='stopped'):
        self.session = None
        if self.nav:
            self.nav_info = self.nav.info()
            if not self.nav.result:
                self.nav_info['state'] = reason
            self.nav = None
            if self.scanner:
                self.scanner.sweep_enabled = True
        self.left = self.right = 0
        self.hold_target = None
        self.hold_correction = 0.0
        self.reason = reason
        first_error = None
        for wheel in self.wheels:
            try:
                wheel.stop()
            except Exception as error:
                first_error = error
        if first_error:
            self.fault = 'motor_stop_error'
            raise first_error

    def release(self, session):
        # Lenh dung tre tu phien cu khong duoc huy phien moi.
        if session and session == self.session:
            self.stop('released')

    def update(self, dt):
        self.loop_ms = round(dt * 1000, 1)
        self.check_timeout()
        if dt <= 0 or dt * 1000 > self.cfg.MAX_LOOP_GAP_MS:
            self.fault = 'control_loop_late'
            print('Loi:', self.fault, self.loop_ms, 'ms')
            self.stop(self.fault)
            return
        if self.fault:
            return
        try:
            for wheel in self.wheels:
                wheel.update(dt)
                if wheel.fault:
                    if (wheel.fault.startswith('encoder_or_stall:')
                            and not getattr(self.cfg, 'STOP_ALL_ON_ENCODER_STALL', True)):
                        # Wheel da tu dung/giu loi; van cap nhat PID cac banh khac.
                        continue
                    self.fault = wheel.fault
                    print('Loi:', self.fault)
                    self.stop(self.fault)
                    break
            rate = self._read_gyro(dt)
            if self.gyro is not None and self.gyro.fault:
                # IMU mat lien tuc: khong con biet huong xe -> dung han, bao loi.
                self.fault = self.gyro.fault
                print('Loi:', self.fault)
                self.stop(self.fault)
                return
            self._update_odometry(rate, dt)
            self._update_heading_hold(rate)
            if self.scanner:
                # Sau khi cap nhat vi tri: diem do gan voi vi tri xe ngay luc do.
                self.scanner.update(dt, self.odometry)
            if self.nav and not self.fault:
                self._update_nav(dt)
        except Exception:
            self.fault = 'control_exception'
            self.stop(self.fault)
            raise

    def _read_gyro(self, dt):
        if self.gyro is None:
            return None
        # Xe dung han (khong lenh, banh khong quay) 0,5 s: dung de chinh bias gyro.
        moving = self.left or self.right or any(abs(w.encoder.rpm) >= 1 for w in self.wheels)
        self.still_s = 0.0 if moving else self.still_s + dt
        return self.gyro.update(self.still_s >= 0.5)

    def status(self):
        wheels = [wheel.status() for wheel in self.wheels] if self.ready else None
        return {'device': 'esp32-web', 'motor_ready': self.ready and not self.fault,
                'encoder_ready': self.ready, 'armed': self.session is not None,
                'fault': self.fault, 'reason': self.reason, 'max_rpm': self.cfg.MAX_RPM,
                'wheel_faults': [wheel.fault for wheel in self.wheels if wheel.fault],
                'stop_all_on_encoder_stall': getattr(self.cfg, 'STOP_ALL_ON_ENCODER_STALL', True),
                'loop_ms': self.loop_ms, 'wheels': wheels,
                'pose': self.odometry.status(), 'trail': self.odometry.trail,
                'scan': self.scanner.status() if self.scanner else None,
                'imu': self.gyro.status() if self.gyro else None,
                'nav': self.nav_info,
                'heading_hold': None if self.hold_target is None else {
                    'target': round(self.hold_target, 4), 'correction_rpm': round(self.hold_correction, 1)}}

    def close(self):
        try:
            self.stop('shutdown')
        finally:
            if self.lights:
                try:
                    self.lights.off()
                except Exception as error:
                    print('Cleanup:', error)
            if self.scanner:
                try:
                    self.scanner.close()
                except Exception as error:
                    print('Cleanup:', error)
            for wheel in self.wheels:
                try:
                    wheel.close()
                except Exception as error:
                    print('Cleanup:', error)
