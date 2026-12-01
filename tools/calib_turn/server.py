"""Trang web hieu chinh TRACK_WIDTH_M (xoay tai cho) qua Wi-Fi.

Chay tren may tinh cung mang voi xe:
    python3 tools/calib_turn/server.py [IP_xe]      (mac dinh 192.168.0.121)
roi mo http://localhost:8766

May tinh dang nhap API cua xe (tai khoan lay tu firmware/config.py), gui lenh xoay tai cho
moi 150 ms va doc quang duong co dau cua tung banh. Nguoi dung bam DUNG khi mui xe ve dung
vach sau N vong, nhap goc that; TRACK_WIDTH_M hieu dung = (quang trai - quang phai) / goc that.
Neu trang web khong hoi trang thai qua 1,5 s (dong tab, mat mang) thi xe tu dung.
"""
import json
import math
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'firmware' / 'config.py'
PAGE = Path(__file__).with_name('index.html')
PORT = 8766
CONTROL_S = 0.15
STATUS_S = 0.4
PAGE_TIMEOUT_S = 1.5
SETTLE_S = 2.0
LEAD_S = 0.15       # dung som theo toc do xoay; tu hoc lai sau moi luot tu dung


def read_config():
    text = CONFIG.read_text(encoding='utf-8')
    get = lambda k: re.search(r'^%s\s*=\s*(.+?)\s*(#.*)?$' % k, text, re.M).group(1)
    return {'user': eval(get('LOGIN_USERNAME')), 'password': eval(get('LOGIN_PASSWORD')),
            'track': float(get('TRACK_WIDTH_M')), 'min_rpm': float(get('MIN_WHEEL_RPM')),
            'max_rpm': float(get('MAX_RPM'))}


def write_track(width):
    text = CONFIG.read_text(encoding='utf-8')
    new, n = re.subn(r'^TRACK_WIDTH_M\s*=\s*[0-9.]+(.*)$',
                     'TRACK_WIDTH_M = %.3f      # hieu chinh bang tools/calib_turn (%s)'
                     % (width, time.strftime('%d/%m')), text, count=1, flags=re.M)
    if n != 1:
        raise ValueError('khong tim thay dong TRACK_WIDTH_M')
    CONFIG.write_text(new, encoding='utf-8')


class Car:
    def __init__(self, ip):
        self.ip = ip
        self.lock = threading.Lock()
        self.token = self.session = None
        self.seq = 0
        self.status = None
        self.status_at = 0
        self.error = ''
        self.phase = 'idle'          # idle | spinning | settling | waiting_angle
        self.direction = 1
        self.rpm = 100
        self.mode = 'spin'
        self.cmd = (0, 1)
        self.target = None           # goc tu dung (do), None = tu bam DUNG
        self.prev = None             # (thoi diem, goc) de uoc toc do xoay
        self.lead = LEAD_S
        self.stop_rate = 0.0
        self.start = None            # (trai, phai) quang duong luc bat dau
        self.end = None
        self.stop_at = 0
        self.page_seen = time.time()
        self.runs = []
        self.log = []

    def note(self, text):
        self.log.append((time.strftime('%H:%M:%S'), text))
        del self.log[:-60]
        print(text, flush=True)

    def call(self, method, path, data=None, timeout=2.5):
        body = None if data is None else json.dumps(data).encode()
        req = urllib.request.Request('http://%s%s' % (self.ip, path), data=body, method=method)
        if body is not None:
            req.add_header('Content-Type', 'application/json')
        if self.token:
            req.add_header('Authorization', 'Bearer ' + self.token)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get('error', '')
            except Exception:
                msg = ''
            raise RuntimeError('HTTP %d %s' % (e.code, msg))

    def login(self):
        cfg = read_config()
        self.token = None
        self.token = self.call('POST', '/api/login', {'username': cfg['user'], 'password': cfg['password']})['token']
        self.note('Đã đăng nhập xe %s' % self.ip)

    def ensure_login(self):
        if not self.token:
            self.login()

    @staticmethod
    def sides(status):
        """Quang duong co dau trung binh moi ben, bo banh dang loi."""
        sums = {'l': [], 'r': []}
        for w in status.get('wheels') or []:
            if not w.get('fault'):
                sums['l' if w['name'].endswith('_left') else 'r'].append(w['signed_distance_m'])
        if not sums['l'] or not sums['r']:
            return None
        return sum(sums['l']) / len(sums['l']), sum(sums['r']) / len(sums['r'])

    def refresh(self):
        try:
            self.ensure_login()
            t0 = time.time()
            self.status = self.call('GET', '/api/status')
            # Moi yeu cau mat ~0,2 s: lay moc giua de uoc goc dung thoi diem hon.
            self.status_at = (t0 + time.time()) / 2
            if self.phase == 'spinning':
                self.track_wheels()
            if self.error.startswith('Mất kết nối'):
                self.error = ''
        except Exception as e:
            if 'HTTP 401' in str(e):
                self.token = None
            self.error = 'Mất kết nối với xe: %s' % e

    MODES = {'spin': 'xoay tại chỗ', 'pivot': 'quay quanh bánh trong', 'arc': 'vòng cung'}

    def command_for(self, mode, direction, rpm):
        """(throttle, steering) cho tung kieu quay. Ben trong < MIN_WHEEL_RPM thi firmware dung han ben do."""
        if mode == 'pivot':          # ben ngoai chay rpm, ben trong dung
            return 0.5, 0.5 * direction
        if mode == 'arc':            # ben trong chay vua tren nguong toi thieu
            inner = read_config()['min_rpm'] + 5
            if rpm < inner + 5:
                raise RuntimeError('Vòng cung cần tốc độ ít nhất %.0f RPM' % (inner + 5))
            k = inner / rpm
            return (1 + k) / 2, (1 - k) / 2 * direction
        return 0, direction

    def begin(self, direction, rpm, target=None, mode='spin'):
        with self.lock:
            if self.phase == 'spinning':
                return
            self.ensure_login()
            self.direction = 1 if direction >= 0 else -1
            self.rpm = rpm
            self.mode = mode if mode in self.MODES else 'spin'
            self.cmd = self.command_for(self.mode, self.direction, rpm)
            self.target = target if target and target > 0 else None
            self.prev = None
            try:
                self.call('POST', '/api/map_reset', {})
            except Exception as e:
                self.note('Không đặt lại được bản đồ (%s), vẫn tiếp tục' % e)
            self.status = self.call('GET', '/api/status')
            self.start = self.sides(self.status)
            self.wstart = {w['name']: w['signed_distance_m'] for w in self.status.get('wheels') or []}
            self.wstats = {}
            if self.start is None:
                raise RuntimeError('Bánh đang báo lỗi, chưa đo được')
            self.session = self.call('POST', '/api/arm', {})['session']
            self.seq = 0
            self.end = None
            self.error = ''
            self.page_seen = time.time()
            self.phase = 'spinning'
            self.note('Bắt đầu %s, %s ở %d RPM%s' % (self.MODES[self.mode], 'phải (cùng chiều kim đồng hồ)' if self.direction > 0
                                                      else 'trái (ngược chiều kim đồng hồ)', rpm,
                                                      ', tự dừng ở %.0f°' % self.target if self.target else ''))

    def halt(self, why='Đã dừng'):
        with self.lock:
            was = self.phase == 'spinning'
            try:
                if self.token:
                    self.call('POST', '/api/stop', {'session': self.session}, timeout=1.5)
            except Exception as e:
                self.note('Gửi lệnh dừng lỗi: %s' % e)
            self.session = None
            if was:
                self.report_wheels()
                self.phase = 'settling'
                self.stop_at = time.time()
                self.note(why + ', chờ xe đứng yên…')

    def worker(self):
        last_status = 0
        while True:
            now = time.time()
            if self.phase == 'spinning':
                if now - self.page_seen > PAGE_TIMEOUT_S:
                    self.halt('Trang web mất kết nối nên xe tự dừng')
                else:
                    try:
                        self.seq += 1
                        self.call('POST', '/api/control', {'session': self.session, 'sequence': self.seq,
                                                           'throttle': self.cmd[0], 'steering': self.cmd[1],
                                                           'max_rpm': self.rpm}, timeout=1.0)
                    except Exception as e:
                        self.error = 'Xe từ chối lệnh: %s' % e
                        self.halt('Lỗi lệnh')
                    else:
                        if self.target:
                            self.refresh()
                            last_status = time.time()
                            self.check_target()
            if now - last_status >= STATUS_S:
                last_status = now
                self.refresh()
                if self.phase == 'settling' and now - self.stop_at >= SETTLE_S and self.status:
                    self.end = self.sides(self.status)
                    if self.end and self.target and self.stop_rate > 30:
                        # Hoc do vot/thieu cua luot nay de luot sau dung sat goc hon.
                        miss = self.angle_now() - self.target
                        self.lead = min(0.5, max(0.0, self.lead + 0.5 * miss / self.stop_rate))
                        self.note('Encoder sau khi dừng hẳn: %.0f° (lệch %+.0f° so với đặt)' % (self.target + miss, miss))
                        self.stop_rate = 0.0
                    self.phase = 'waiting_angle' if self.end else 'idle'
                    if not self.end:
                        self.error = 'Bánh báo lỗi trong lúc xoay, lượt này bỏ'
            time.sleep(CONTROL_S)

    def angle_now(self):
        m = self.moved()
        return None if not m else abs(math.degrees((m[0] - m[1]) / read_config()['track']))

    def check_target(self):
        # Moi lan hoi xe mat ~0,2 s nen goc doc duoc rat thua (100-200 do mot lan o 100 RPM).
        # Ngoai suy theo toc do xoay va hen gio gui lenh dung giua hai lan doc.
        ang, at = self.angle_now(), self.status_at
        if ang is None:
            return
        rate = 0.0
        if self.prev and at > self.prev[0]:
            rate = max(0.0, (ang - self.prev[1]) / (at - self.prev[0]))
        self.prev = (at, ang)
        if ang >= self.target:
            self.stop_rate = rate
            self.halt('Encoder báo đủ %.0f°' % self.target)
            return
        if rate < 30:
            return
        when = at + (self.target - ang) / rate - self.lead
        wait = when - time.time()
        if wait < 0.7:              # truoc lan doc ke tiep
            time.sleep(max(0.0, wait))
            self.stop_rate = rate
            self.halt('Đến lúc dừng theo ước tính (%.0f°)' % self.target)

    NAMES = {'front_left': 'Trước trái', 'front_right': 'Trước phải', 'rear_left': 'Sau trái',
             'rear_right': 'Sau phải'}

    def track_wheels(self):
        for w in self.status.get('wheels') or []:
            st = self.wstats.setdefault(w['name'], {'n': 0, 'rpm': 0.0, 'pwm': 0.0, 'zero': 0, 'fault': None})
            st['n'] += 1
            st['rpm'] += w['rpm']
            st['pwm'] = max(st['pwm'], abs(w['pwm']))
            st['zero'] += w['rpm'] < 5
            st['fault'] = st['fault'] or w['fault']
            st['dist'] = w['signed_distance_m'] - self.wstart.get(w['name'], 0)

    def report_wheels(self):
        for name, st in sorted(getattr(self, 'wstats', {}).items()):
            if not st['n']:
                continue
            self.note('  %s: quãng %+.1f cm, RPM TB %.0f, đứng yên %d/%d lần đọc, PWM tối đa %.0f%%%s'
                      % (self.NAMES.get(name, name), st.get('dist', 0) * 100, st['rpm'] / st['n'], st['zero'],
                         st['n'], st['pwm'] * 100, ', LỖI ' + st['fault'] if st['fault'] else ''))

    def moved(self):
        base = self.start
        cur = self.end if self.phase == 'waiting_angle' else (self.sides(self.status) if self.status else None)
        if not base or not cur:
            return None
        return cur[0] - base[0], cur[1] - base[1]

    def record(self, real_deg):
        m = self.moved()
        if self.phase != 'waiting_angle' or not m or real_deg <= 0:
            raise RuntimeError('Chưa có lượt xoay để tính')
        diff = abs(m[0] - m[1])
        cfg = read_config()
        width = diff / math.radians(real_deg)
        run = {'dir': self.direction, 'rpm': self.rpm, 'target': self.target, 'mode': self.mode, 'left': m[0], 'right': m[1], 'real': real_deg,
               'encoder_deg': math.degrees(diff / cfg['track']), 'track_used': cfg['track'], 'width': width,
               'balance': (abs(m[0]) - abs(m[1])) / max(1e-6, (abs(m[0]) + abs(m[1])) / 2) * 100}
        self.runs.append(run)
        self.phase = 'idle'
        self.note('Lượt %d: góc thật %.0f°, encoder tính %.0f°, bề rộng hiệu dụng %.3f m'
                  % (len(self.runs), real_deg, run['encoder_deg'], width))

    def snapshot(self):
        cfg = read_config()
        m = self.moved()
        wheels = [{'name': w['name'], 'rpm': w['rpm'], 'target': w['target_rpm'], 'pwm': w.get('pwm'), 'fault': w['fault']}
                  for w in (self.status or {}).get('wheels') or []]
        return {'ip': self.ip, 'phase': self.phase, 'error': self.error, 'config': cfg,
                'connected': bool(self.status) and time.time() - self.status_at < 3,
                'reason': (self.status or {}).get('reason'), 'wheels': wheels,
                'moved': m, 'encoder_deg': None if not m else math.degrees((m[0] - m[1]) / cfg['track']),
                'direction': self.direction, 'rpm': self.rpm, 'target': self.target, 'runs': self.runs, 'log': self.log}


class Handler(BaseHTTPRequestHandler):
    car = None

    def log_message(self, *a):
        pass

    def reply(self, code, obj, ctype='application/json'):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/':
            return self.reply(200, PAGE.read_bytes(), 'text/html; charset=utf-8')
        if self.path == '/state':
            self.car.page_seen = time.time()
            return self.reply(200, self.car.snapshot())
        self.reply(404, {'error': 'not_found'})

    def do_POST(self):
        car = self.car
        try:
            n = int(self.headers.get('Content-Length') or 0)
            data = json.loads(self.rfile.read(n) or b'{}')
            if self.path == '/start':
                car.begin(int(data.get('direction', 1)), float(data.get('rpm', 100)), float(data.get('target') or 0), data.get('mode', 'spin'))
            elif self.path == '/stop':
                car.halt('Đã bấm DỪNG')
            elif self.path == '/angle':
                car.record(float(data['real_deg']))
            elif self.path == '/discard':
                car.phase = 'idle'
                car.note('Bỏ lượt vừa xoay')
            elif self.path == '/delete':
                del car.runs[int(data['index'])]
            elif self.path == '/apply':
                width = float(data['width'])
                if not 0.05 <= width <= 1:
                    raise RuntimeError('Giá trị ngoài khoảng 0,05–1 m')
                write_track(width)
                car.note('Đã ghi TRACK_WIDTH_M = %.3f vào firmware/config.py (cần nạp lại code)' % width)
            else:
                return self.reply(404, {'error': 'not_found'})
            self.reply(200, {'ok': True})
        except Exception as e:
            car.error = str(e)
            car.note('Lỗi: %s' % e)
            self.reply(409, {'error': str(e)})


def main():
    ip = sys.argv[1] if len(sys.argv) > 1 else '192.168.0.121'
    car = Car(ip)
    Handler.car = car
    threading.Thread(target=car.worker, daemon=True).start()
    server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print('Mở http://localhost:%d  (xe: %s). Ctrl+C để thoát.' % (PORT, ip), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        car.halt('Thoát chương trình')


if __name__ == '__main__':
    main()
