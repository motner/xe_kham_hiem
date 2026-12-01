#!/usr/bin/env python3
"""Trang test IMU (MPU6050/6500) doc qua cap USB, khong can sua firmware.

Chay:  python3 tools/imu_test/server.py [/dev/ttyUSB0]
Mo:    http://127.0.0.1:8767

Server ngat main.py tren ESP32 (Ctrl-C), chay vong doc IMU trong raw REPL va
stream du lieu qua serial. Thoat server (Ctrl-C) se reset cung ESP32 de xe chay lai
main.py binh thuong. Thonny phai dong (cong serial chi mo duoc mot ben).
"""
import json
import signal
import math
import os
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'
HTTP_PORT = 8767
SDA, SCL, ADDR = 5, 15, 0x68
ACC_LSB = 8192.0    # +-4 g
GYR_LSB = 65.5      # +-500 do/s
ALPHA = 0.98        # bo loc bu: 98% gyro, 2% gia toc
# Chieu lap chip tren xe: dau +1/-1 cho truc X, Y, Z cua chip de +X huong ve dau xe.
# Chip lap dung chieu: +X cua chip huong ve dau xe (nguoi dung xac nhan).
AXIS_SIGN = (1, 1, 1)
HERE = os.path.dirname(os.path.abspath(__file__))

BOARD_CODE = """
from machine import SoftI2C, Pin
import time, struct
i = SoftI2C(sda=Pin(%d), scl=Pin(%d), freq=400000)
A = %d
try:
    i.writeto_mem(A, 0x6B, b'\\x00')
    time.sleep_ms(100)
    i.writeto_mem(A, 0x1A, b'\\x03')
    i.writeto_mem(A, 0x1B, b'\\x08')
    i.writeto_mem(A, 0x1C, b'\\x08')
    print('W', i.readfrom_mem(A, 0x75, 1)[0])
except OSError as e:
    print('E', 'khong thay IMU tren I2C:', e)
    raise SystemExit
b = bytearray(14)
err = 0
while True:
    t = time.ticks_ms()
    try:
        i.readfrom_mem_into(A, 0x3B, b)
        v = struct.unpack('>7h', b)
        print('D', t, v[0], v[1], v[2], v[3], v[4], v[5], v[6])
        err = 0
    except OSError as e:
        err += 1
        print('E', 'loi doc I2C', err, e)
        time.sleep_ms(100)
    d = 10 - time.ticks_diff(time.ticks_ms(), t)
    if d > 0:
        time.sleep_ms(d)
""" % (SDA, SCL, ADDR)


class Imu:
    def __init__(self):
        self.lock = threading.Lock()
        self.samples = deque(maxlen=2000)
        self.seq = 0
        self.status = 'connecting'
        self.message = 'Dang mo cong serial...'
        self.whoami = None
        self.errors = 0
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.acc_off = [0.0, 0.0, 0.0]
        self.calibrated = False
        self.calib = None           # dict khi dang hieu chinh
        self.calib_result = None
        self.roll = self.pitch = self.yaw = 0.0
        self.last_t = None
        self.times = deque(maxlen=200)
        self.temp = None
        self.stop_flag = False
        self.ser = None

    # ---------- serial ----------
    def run(self):
        while not self.stop_flag:
            try:
                self.session()
            except serial.SerialException as e:
                self.set_status('error', 'Mat ket noi serial: %s. Dang thu lai...' % e)
            except Exception as e:  # noqa
                self.set_status('error', 'Loi: %s' % e)
            if self.ser:
                try:
                    self.ser.close()
                except Exception:
                    pass
                self.ser = None
            time.sleep(2)

    def set_status(self, status, message):
        with self.lock:
            self.status, self.message = status, message

    def session(self):
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = PORT, 115200, 0.2
        s.dtr = s.rts = False       # khong reset bo mach khi mo cong
        s.open()
        self.ser = s
        self.set_status('connecting', 'Dang ngat main.py va nap vong doc IMU...')
        time.sleep(0.5)
        for _ in range(3):
            s.write(b'\x03')
            time.sleep(0.2)
        s.read(20000)
        s.write(b'\x01')
        time.sleep(0.5)
        s.read(5000)
        s.write(BOARD_CODE.encode())
        s.write(b'\x04')
        buf = b''
        last_data = time.time()
        while not self.stop_flag:
            chunk = s.read(4096)
            if chunk:
                buf += chunk
                *lines, buf = buf.split(b'\n')
                seq = self.seq
                for line in lines:
                    self.handle(line.strip().strip(b'\x04').decode(errors='replace'))
                if self.seq != seq:
                    last_data = time.time()
                    with self.lock:
                        if self.status == 'error' and self.message.startswith('Khong nhan'):
                            self.status, self.message = 'ok', 'Dang doc IMU.'
            if time.time() - last_data > 3:
                with self.lock:
                    st = self.status
                if st != 'error':
                    self.set_status('error', 'Khong nhan duoc du lieu IMU trong 3 s.')
                if time.time() - last_data > 6:
                    return  # thu ket noi lai

    def handle(self, line):
        if line.startswith('OK'):
            line = line[2:]
        if line.startswith('D '):
            p = line.split()
            if len(p) == 9:
                try:
                    self.add(*[int(x) for x in p[1:]])
                except ValueError:
                    pass
        elif line.startswith('W '):
            with self.lock:
                self.whoami = int(line.split()[1])
                self.status, self.message = 'ok', 'Dang doc IMU.'
        elif line.startswith('E '):
            with self.lock:
                self.errors += 1
                self.status, self.message = 'error', line[2:]
        elif 'Error' in line or 'Traceback' in line:
            self.set_status('error', 'ESP32 bao loi: ' + line)

    # ---------- xu ly ----------
    def add(self, t, ax, ay, az, tr, gx, gy, gz):
        with self.lock:
            sx, sy, sz = AXIS_SIGN
            a = [sx * ax / ACC_LSB, sy * ay / ACC_LSB, sz * az / ACC_LSB]
            g = [sx * gx / GYR_LSB, sy * gy / GYR_LSB, sz * gz / GYR_LSB]
            if self.calib is not None:
                c = self.calib
                c['n'] += 1
                for k in range(3):
                    c['a'][k] += a[k]
                    c['g'][k] += g[k]
                    c['g2'][k] += g[k] * g[k]
                if c['n'] >= c['need']:
                    self.finish_calib()
            a = [a[k] - self.acc_off[k] for k in range(3)]
            g = [g[k] - self.gyro_bias[k] for k in range(3)]
            dt = 0.01
            if self.last_t is not None:
                dt = ((t - self.last_t) & 0x3FFFFFFF) / 1000.0
                if not 0 < dt < 0.5:
                    dt = 0.01
            self.last_t = t
            roll_acc = math.degrees(math.atan2(a[1], a[2]))
            pitch_acc = math.degrees(math.atan2(-a[0], math.hypot(a[1], a[2])))
            if len(self.samples) == 0:
                self.roll, self.pitch = roll_acc, pitch_acc
            self.roll = wrap(ALPHA * (self.roll + g[0] * dt) + (1 - ALPHA) * roll_acc, self.roll, roll_acc)
            self.pitch = ALPHA * (self.pitch + g[1] * dt) + (1 - ALPHA) * pitch_acc
            self.yaw += g[2] * dt
            if self.whoami == 0x68:
                self.temp = tr / 340.0 + 36.53
            else:
                self.temp = tr / 333.87 + 21.0
            now = time.time()
            self.times.append(now)
            self.seq += 1
            self.samples.append([self.seq, round(now, 3)] + [round(x, 4) for x in a] +
                                [round(x, 3) for x in g] +
                                [round(self.roll, 2), round(self.pitch, 2), round(self.yaw, 2)])

    def start_calib(self, seconds=3.0):
        with self.lock:
            self.calib = {'n': 0, 'need': int(seconds * 100), 'a': [0.0] * 3, 'g': [0.0] * 3, 'g2': [0.0] * 3}
            self.calib_result = None

    def finish_calib(self):
        c, n = self.calib, self.calib['n']
        ma = [c['a'][k] / n for k in range(3)]
        mg = [c['g'][k] / n for k in range(3)]
        sd = [math.sqrt(max(0.0, c['g2'][k] / n - mg[k] ** 2)) for k in range(3)]
        still = max(sd) < 1.0
        self.gyro_bias = mg
        # Gia su IMU dang nam phang: X, Y ve 0, Z ve +1 g (hoac -1 g neu lap up).
        zsign = 1.0 if ma[2] >= 0 else -1.0
        self.acc_off = [ma[0], ma[1], ma[2] - zsign]
        self.calibrated = True
        self.calib = None
        self.yaw = 0.0
        self.calib_result = {'gyro_bias': [round(x, 3) for x in mg], 'acc_offset': [round(x, 4) for x in self.acc_off],
                             'gyro_sd': [round(x, 3) for x in sd], 'still': still, 'upside_down': zsign < 0}

    def zero_yaw(self):
        with self.lock:
            self.yaw = 0.0

    def state(self, since):
        with self.lock:
            rate = 0.0
            if len(self.times) > 2:
                span = self.times[-1] - self.times[0]
                rate = (len(self.times) - 1) / span if span > 0 else 0.0
            new = [s for s in self.samples if s[0] > since] if since >= 0 else list(self.samples)[-1:]
            return {
                'status': self.status, 'message': self.message, 'port': PORT,
                'whoami': self.whoami, 'rate': round(rate, 1), 'errors': self.errors,
                'temp': None if self.temp is None else round(self.temp, 1),
                'calibrated': self.calibrated, 'calibrating': self.calib is not None,
                'calib_progress': 0 if self.calib is None else self.calib['n'] / self.calib['need'],
                'calib_result': self.calib_result,
                'seq': self.seq, 'samples': new[-1500:],
            }

    def release(self):
        """Dung vong doc va reset cung de ESP32 chay lai main.py."""
        self.stop_flag = True
        s = self.ser
        if s:
            try:
                s.write(b'\x03\x03\x02')
                time.sleep(0.2)
                s.rts = True
                time.sleep(0.2)
                s.rts = False
                s.close()
            except Exception:
                pass


def wrap(v, prev, ref):
    # Tranh nhay khi roll di qua +-180 do (xe lat ngua).
    if abs(ref - prev) > 180:
        return ref
    return v


imu = Imu()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype='application/json'):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ('/', '/index.html'):
            with open(os.path.join(HERE, 'index.html'), 'rb') as f:
                self.send(200, f.read(), 'text/html; charset=utf-8')
        elif u.path == '/api/state':
            since = int(parse_qs(u.query).get('since', ['-1'])[0])
            self.send(200, imu.state(since))
        else:
            self.send(404, {'error': 'not found'})

    def do_POST(self):
        if self.path == '/api/calibrate':
            imu.start_calib()
            self.send(200, {'ok': True})
        elif self.path == '/api/zero_yaw':
            imu.zero_yaw()
            self.send(200, {'ok': True})
        else:
            self.send(404, {'error': 'not found'})


def main():
    threading.Thread(target=imu.run, daemon=True).start()
    srv = ThreadingHTTPServer(('127.0.0.1', HTTP_PORT), Handler)
    signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    print('Trang test IMU: http://127.0.0.1:%d  (cong %s)' % (HTTP_PORT, PORT))
    print('Nhan Ctrl-C de thoat; ESP32 se duoc reset de chay lai main.py.')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        imu.release()
        srv.server_close()


if __name__ == '__main__':
    main()
