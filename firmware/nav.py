"""Chay theo danh sach diem (duong ve do trang web tim bang A*), dung khi gap vat can.

Trang web giu ban do vat can day du va tim duong ngan nhat; firmware chi bam diem:
xoay tai cho cho dung huong, dung han cho het da, roi di thang vua di vua sua huong.
Goc lay tu Odometry (gyro), quy uoc: goc duong = quay phai, x = sin, y = cos.
"""
import math

from odometry import wrap_angle

_SETTLE_S = 0.3   # Dung han sau khi xoay: het da roi moi do lai goc.
_FINE_DEG = 30     # Con lech it hon muc nay: xoay tung nhip ngan roi dung do lai.
_MOVING_DPS = 15   # Gyro quay nhanh hon muc nay (do/giay) moi coi la xe da bat dau xoay.


class Navigator:
    def __init__(self, cfg, points):
        self.cfg = cfg
        self.points = points
        self.index = 0
        self.state = 'turn'
        self.elapsed = 0.0
        self.settle = 0.0
        self.result = None       # 'return_done' | 'return_blocked' | 'return_timeout' khi xong
        self.turn_rpm = cfg.RETURN_TURN_RPM
        self.last_err = None
        self.last_th = None
        self.turn_time = 0.0
        self.burst = None

    def info(self):
        return {'state': self.result or self.state, 'index': self.index, 'total': len(self.points),
                'elapsed_s': round(self.elapsed, 1)}

    def update(self, pose, front_cm, dt):
        """Tra ve (left_rpm, right_rpm). Khi xong thi dat self.result va tra ve (0, 0)."""
        cfg = self.cfg
        self.elapsed += dt
        if self.elapsed > cfg.RETURN_TIMEOUT_S:
            self.result = 'return_timeout'
            return 0, 0
        while True:
            tx, ty = self.points[self.index]
            dx, dy = tx - pose.x, ty - pose.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > cfg.RETURN_ARRIVE_M:
                break
            self.index += 1
            if self.index >= len(self.points):
                self.result = 'return_done'
                return 0, 0
            self.state = 'settle'   # sang doan moi: dung lai roi xoay ve huong diem tiep theo
            self.settle = 0.0
        err = wrap_angle(math.atan2(dx, dy) - pose.th)  # > 0: diem dich lech ben phai
        done = math.radians(cfg.RETURN_TURN_DONE_DEG)

        if self.state == 'settle':
            self.settle += dt
            if self.settle < _SETTLE_S:
                return 0, 0
            self.state = 'drive' if abs(err) <= done * 1.5 else 'turn'
            # Lan xoay sau chi con lech it: xoay cham nhat de khong vot.
            self.turn_rpm = cfg.MIN_WHEEL_RPM
            self.last_err = None
            self.last_th = None
            self.turn_time = 0.0
            # Xe banh hep xoay rat nhanh (~250 do/s o 80 RPM): lech it thi chi xoay mot nhip ngan.
            self.burst = cfg.RETURN_TURN_BURST_S if abs(err) < math.radians(_FINE_DEG) else None

        if self.state == 'turn':
            crossed = self.last_err is not None and err * self.last_err < 0
            rate = 0.0 if self.last_th is None else abs(wrap_angle(pose.th - self.last_th)) / dt if dt > 0 else 0.0
            self.last_err, self.last_th = err, pose.th
            # Chi tinh thoi gian nhip xoay khi gyro thay xe da quay that: banh con dang
            # tang toc/thang ma sat tinh thi chua tinh, neu khong nhip ket thuc truoc khi xe nhuc nhich.
            if rate >= math.radians(_MOVING_DPS):
                self.turn_time += dt
            # Dung som theo toc do xoay: banh con quay theo da sau khi cat dien.
            lead = rate * cfg.RETURN_TURN_LEAD_S
            burst_over = self.burst is not None and self.turn_time >= self.burst
            if abs(err) <= done + lead or crossed or burst_over:
                self.state = 'settle'
                self.settle = 0.0
                return 0, 0
            r = self.turn_rpm if err > 0 else -self.turn_rpm
            return r, -r

        # drive
        if abs(err) > math.radians(cfg.RETURN_TURN_AGAIN_DEG):
            self.state = 'settle'
            self.settle = 0.0
            self.turn_rpm = cfg.RETURN_TURN_RPM
            return 0, 0
        if front_cm is not None and front_cm < cfg.RETURN_STOP_CM and front_cm / 100 < dist:
            self.result = 'return_blocked'
            return 0, 0
        low, high = cfg.MIN_WHEEL_RPM, cfg.MAX_RPM
        base = cfg.RETURN_RPM
        if dist < 0.25:
            base = max(low, base * dist / 0.25)  # cham lai gan diem dich
        corr = cfg.RETURN_KP_RPM_PER_RAD * err
        left, right = base + corr, base - corr
        over = max(left, right) - high
        if over > 0:
            left, right = left - over, right - over
        under = low - min(left, right)
        if under > 0:
            left, right = left + under, right + under
        return max(low, min(high, left)), max(low, min(high, right))


def parse_points(raw, limit):
    if not isinstance(raw, list) or not 1 <= len(raw) <= limit:
        raise ValueError('invalid_waypoints')
    points = []
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError('invalid_waypoints')
        x, y = item
        if not all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= 50 for v in (x, y)):
            raise ValueError('invalid_waypoints')
        points.append((float(x), float(y)))
    return points
