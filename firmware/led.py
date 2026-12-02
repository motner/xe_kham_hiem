"""2 LED bao trang thai cho nguoi o gan xe (nguoi lai xem trang web).

    Xanh (GPIO2) : xe san sang, duong trong
    Do  (GPIO12) : vat can gan (< LED_OBSTACLE_CM) hoac xe loi / mat ket noi da tu dung
Khong nhay; chua ket noi Wi-Fi thi ca 2 tat. Logic (Lights) tach khoi phan cung de test tren may tinh.
"""

# Ly do dung xe vi su co (khong phai nguoi lai tu tha joystick).
SAFETY_STOPS = ('command_timeout', 'network_io_error', 'control_loop_late', 'server_error',
                'motor_stop_error', 'control_exception')


class Lights:
    def __init__(self, cfg, write):
        self.write = write                 # write(xanh, do) voi gia tri True/False
        self.obstacle_cm = cfg.LED_OBSTACLE_CM
        self.ready = False                 # main.py bat True khi da ket noi Wi-Fi
        self.last = None

    def state(self, robot):
        """Tra ve (xanh, do)."""
        if not self.ready or robot is None:
            return False, False
        if robot.fault or (robot.session is None and robot.reason in SAFETY_STOPS):
            return False, True
        front = robot.scanner.front_cm if robot.scanner else None
        if front is not None and front < self.obstacle_cm:
            return False, True
        return True, False

    def update(self, robot=None):
        now = self.state(robot)
        if now != self.last:
            self.write(*now)
            self.last = now

    def off(self):
        self.last = (False, False)
        self.write(False, False)


def make_lights(cfg):
    from machine import Pin
    green = Pin(cfg.LED_GREEN_PIN, Pin.OUT, value=0)
    red = Pin(cfg.LED_RED_PIN, Pin.OUT, value=0)

    def write(g, r):
        green.value(1 if g else 0)
        red.value(1 if r else 0)

    return Lights(cfg, write)
