"""SG90 xoay HC-SR04: quet nhieu goc moi SCAN_PERIOD_MS, giua cac lan quet thi nhin thang.

Scanner chi la logic, phan cung truyen vao qua set_angle(do) va ping() -> cm hoac None,
nen test duoc tren may tinh. Goc duong la ben phai. update() chay trong vong PID:
moi lan ping khong qua vai chuc ms vi co timeout theo tam do toi da.
"""
import math

_PING_LIMIT_S = 0.05  # HC-SR04 can nghi giua hai lan do de tieng vong cu tat han (tam do <= 1,5 m).
_MAX_SPREAD_CM = 10   # Chi co 2 lan do hop le ma lech nhau hon muc nay: khong tin ca hai.


def all_silent(values):
    """Moi lan ping deu khong co tieng vong: phia truoc trong trong tam do (khac voi do loan)."""
    return bool(values) and all(v is None for v in values)


def robust_cm(values, needed):
    """Trung vi cac lan do hop le; None neu so lan hop le < needed hoac 2 lan lech xa."""
    valid = sorted(v for v in values if v is not None)
    n = len(valid)
    if n < needed or n == 0:
        return None
    if n == 2 and valid[1] - valid[0] > _MAX_SPREAD_CM:
        return None
    if n % 2:
        return valid[n // 2]
    return (valid[n // 2 - 1] + valid[n // 2]) / 2


class Scanner:
    def __init__(self, cfg, set_angle, ping, close=None):
        self.set_angle = set_angle
        self.ping = ping
        self._close = close
        self.period = cfg.SCAN_PERIOD_MS / 1000
        self.angles = tuple(cfg.SCAN_ANGLES)
        self.settle = cfg.SCAN_SETTLE_MS / 1000
        # Thoi gian cho servo ty le voi goc phai quay: buoc 15 do chi can ~90 ms, ve giua 60 do ~180 ms.
        self.ms_per_deg = getattr(cfg, 'SERVO_MS_PER_DEG', 0) / 1000
        self._angle = 0
        self.guard_period = max(cfg.GUARD_PERIOD_MS / 1000, _PING_LIMIT_S)
        self.max_cm = cfg.SCAN_MAX_CM
        self.offset_m = cfg.SCANNER_OFFSET_M
        # Moi diem = trung vi cua N lan do: bo tieng vong lac/do hut cua HC-SR04.
        self.samples = max(1, getattr(cfg, 'SCAN_SAMPLES', 3))
        self.needed = self.samples // 2 + 1   # can qua nua so lan do co tieng vong
        self._batch = []
        self._front = []
        self.sweeping = False
        self.sweep_enabled = True   # Tat khi xe tu quay ve: servo nhin thang de canh vat can.
        self.sweep_id = 0
        self.points = []
        self.point_seq = 0
        self.front_cm = None
        self.seen_echo = False
        self._index = 0
        self._wait = self.settle
        self._since_sweep = 0.0
        self._since_ping = self.guard_period
        self._since_point = 1.0
        self.set_angle(0)
        # Luc bat xe servo co the dang o bat ky dau (toi +-90 do): cho du quay ve giua roi moi do.
        self._wait = self.settle + 90 * self.ms_per_deg

    def _measure(self):
        value = self.ping()
        if value is None or not 2 <= value <= self.max_cm:
            return None
        self.seen_echo = True
        return value

    def _add_point(self, pose, angle, cm, hit=True):
        """hit=False: khong co tieng vong -> gui diem cuoi tia o tam do toi da (vung trong)."""
        if pose is None or cm is None:
            return
        a = pose.th + math.radians(angle)
        # Cam bien lap truoc tam xe; goc servo tinh tu cam bien.
        sx = pose.x + self.offset_m * math.sin(pose.th)
        sy = pose.y + self.offset_m * math.cos(pose.th)
        self.point_seq += 1
        # (seq, x, y, sx, sy, hit): kem vi tri cam bien de trang web danh dau doan tia la vung trong.
        self.points.append((self.point_seq, round(sx + cm / 100 * math.sin(a), 3),
                            round(sy + cm / 100 * math.cos(a), 3), round(sx, 3), round(sy, 3), 1 if hit else 0))
        # Trang web lay 1 lan/giay va bo diem da co: 24 diem du cho vai giay mat ket noi.
        if len(self.points) > 24:
            self.points.pop(0)

    def _begin_sweep(self):
        self.sweeping = True
        self._since_sweep = 0.0
        self._index = 0
        self._batch = []
        self._front = []
        self._move(self.angles[0])

    def _update_sweep(self, dt, pose):
        self._wait -= dt
        if self._wait > 1e-6:  # bo sai so cong tru so thuc (0,05 - 0,05 != 0)
            return
        if self._index >= len(self.angles):
            # Servo da ve giua va on dinh: tro lai canh phia truoc.
            self.sweeping = False
            self.sweep_id += 1
            self._since_ping = self.guard_period
            return
        angle = self.angles[self._index]
        self._batch.append(self._measure())
        if len(self._batch) < self.samples:
            self._wait = _PING_LIMIT_S
            return
        cm = robust_cm(self._batch, self.needed)
        if cm is not None:
            self._add_point(pose, angle, cm)
        elif all_silent(self._batch):
            self._add_point(pose, angle, self.max_cm, hit=False)
        # Con lai (vua co vua khong, hoac lech xa nhau): do khong dang tin -> khong gui gi.
        self._batch = []
        self._index += 1
        self._move(self.angles[self._index] if self._index < len(self.angles) else 0)

    def _move(self, angle):
        self._wait = self.settle + abs(angle - self._angle) * self.ms_per_deg
        self._angle = angle
        self.set_angle(angle)

    def update(self, dt, pose=None):
        self._since_sweep += dt
        self._since_point += dt
        if self.sweeping:
            self._update_sweep(dt, pose)
            return
        if self._since_sweep >= self.period and self.sweep_enabled:
            self._begin_sweep()
            return
        self._since_ping += dt
        if self._wait > 0:
            self._wait -= dt
            return
        if self._since_ping < self.guard_period:
            return
        self._since_ping = 0.0
        self._front.append(self._measure())
        if len(self._front) > self.samples:
            self._front.pop(0)
        cm = robust_cm(self._front, min(self.needed, len(self._front)))
        self.front_cm = cm
        if self._since_point >= 0.3 and len(self._front) >= self.samples:
            if cm is not None:
                self._since_point = 0.0
                self._add_point(pose, 0, cm)
            elif all_silent(self._front):
                self._since_point = 0.0
                self._add_point(pose, 0, self.max_cm, hit=False)

    def look_ahead(self):
        """Bo luot quet dang do, quay servo ve giua va chi do phia truoc."""
        self.sweep_enabled = False
        if self.sweeping:
            self.sweeping = False
            self._batch = []
            self._move(0)
        self._front = []
        self.front_cm = None

    def status(self):
        return {'sweep_id': self.sweep_id, 'seen_echo': self.seen_echo,
                'front_cm': None if self.front_cm is None else round(self.front_cm, 1),
                'points': self.points}

    def close(self):
        if self._close:
            self._close()


def make_scanner(cfg):
    """Tao Scanner voi SG90 + HC-SR04 that. Chan Echo phai duoc chia ap xuong 3,3 V."""
    import time
    from machine import PWM, Pin, time_pulse_us
    servo = PWM(Pin(cfg.SERVO_PIN), freq=50, duty_u16=0)
    trigger = Pin(cfg.ULTRASONIC_TRIGGER_PIN, Pin.OUT, value=0)
    echo = Pin(cfg.ULTRASONIC_ECHO_PIN, Pin.IN)
    timeout_us = int(cfg.SCAN_MAX_CM * 58.3)
    sign = -1 if cfg.SERVO_INVERTED else 1

    def set_angle(angle):
        us = cfg.SERVO_CENTER_US + sign * angle * cfg.SERVO_US_PER_DEG
        us = max(500, min(2500, us))
        servo.duty_u16(int(us * 65535 / 20000))

    def ping():
        trigger.value(0)
        time.sleep_us(2)
        trigger.value(1)
        time.sleep_us(10)
        trigger.value(0)
        duration = time_pulse_us(echo, 1, timeout_us)
        return None if duration < 0 else duration / 58.3

    def close():
        servo.deinit()
        trigger.value(0)

    return Scanner(cfg, set_angle, ping, close)
