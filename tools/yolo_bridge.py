#!/usr/bin/env python3
"""Cau noi YOLO: doc camera iPhone, nhan chai/lon, phat lai cho trang web cua xe.

ESP32 khong du suc chay YOLO nen may tinh lam viec nay:
    iPhone (SimpleIPCamera) --MJPEG--> may tinh (YOLO) --MJPEG da ve khung + JSON--> trang web xe
Trang web lay vi tri khung trong anh + vi tri/huong xe de cham rac len ban do.

    .venv-yolo/bin/python tools/yolo_bridge.py                              # cho trang web gui dia chi camera
    .venv-yolo/bin/python tools/yolo_bridge.py --source videos/thu1.mp4     # thu bang video quay san

Tren trang web xe chi can bam "Bat camera": trang tu tim may nay (YOLO_URL trong index.html) va
gui kem dia chi camera iPhone (?source=...), may nay tu doc camera do.
    /stream.mjpg   hinh da ve khung
    /detections    JSON: cac vat thay o khung hinh moi nhat (toa do khung chuan hoa 0..1)
"""
import argparse
import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLORS = [(60, 180, 75), (0, 130, 255), (230, 50, 240), (255, 200, 0)]


class Shared:
    """Khung hinh moi nhat tu camera va ket qua YOLO moi nhat, dung chung giua cac luong."""

    def __init__(self):
        self.lock = threading.Lock()
        self.new_frame = threading.Condition(self.lock)
        self.new_jpeg = threading.Condition(self.lock)
        self.frame = None
        self.frame_time = 0.0
        self.frame_id = 0
        self.jpeg = None
        self.jpeg_id = 0
        self.result = {'seq': 0, 'objects': [], 'age_s': None, 'source_ok': False}
        self.source_ok = False
        self.source_error = ''
        self.infer_fps = 0.0
        self.source = None        # dia chi camera dang doc; trang web doi duoc qua ?source=
        self.source_changed = threading.Event()


def reader(shared, stop):
    """Doc camera lien tuc, chi giu khung moi nhat (YOLO cham hon thi bo khung cu, khong tre dan)."""
    import cv2
    while not stop.is_set():
        with shared.lock:
            source = shared.source
        if not source:
            with shared.lock:
                shared.source_ok, shared.source_error = False, 'chua co dia chi camera'
            shared.source_changed.wait(0.5)
            shared.source_changed.clear()
            continue
        shared.source_changed.clear()
        src = int(source) if source.isdigit() else source
        is_file = isinstance(src, str) and os.path.exists(src)
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            with shared.lock:
                shared.source_ok = False
                shared.source_error = 'khong mo duoc ' + str(source)
            print('Khong mo duoc camera %s, thu lai sau 2 s...' % source, flush=True)
            shared.source_changed.wait(2)
            continue
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        print('Da mo camera %s' % source, flush=True)
        while not stop.is_set() and not shared.source_changed.is_set():
            t0 = time.time()
            ok, frame = cap.read()
            if not ok:
                break
            with shared.lock:
                shared.frame, shared.frame_time = frame, time.time()
                shared.frame_id += 1
                shared.source_ok, shared.source_error = True, ''
                shared.new_frame.notify_all()
            if is_file:   # video quay san: phat dung toc do that, het thi quay lai tu dau
                time.sleep(max(0.0, 1.0 / fps - (time.time() - t0)))
        cap.release()
        if shared.source_changed.is_set():
            continue
        with shared.lock:
            shared.source_ok = False
            shared.source_error = 'mat hinh tu camera'
        if not is_file:
            print('Mat hinh tu camera, ket noi lai...', flush=True)
            time.sleep(1)


def set_source(shared, query):
    """Trang web gui ?source=<dia chi camera iPhone>: chi nhan http(s), doi thi mo lai camera."""
    from urllib.parse import parse_qs, urlsplit
    url = parse_qs(query).get('source', [''])[0].strip()
    if not url or urlsplit(url).scheme not in ('http', 'https') or len(url) > 300:
        return
    with shared.lock:
        if url == shared.source:
            return
        shared.source = url
    print('Trang web chon camera: %s' % url, flush=True)
    shared.source_changed.set()


def detector(shared, model, args, stop):
    import cv2
    names = model.names
    last_id = 0
    seq = 0
    t_fps, n_fps = time.time(), 0
    while not stop.is_set():
        with shared.lock:
            shared.new_frame.wait_for(lambda: shared.frame_id != last_id or stop.is_set(), timeout=1)
            if shared.frame_id == last_id:
                continue
            frame, captured, last_id = shared.frame.copy(), shared.frame_time, shared.frame_id
        r = model.predict(frame, imgsz=args.imgsz, conf=args.conf, device=args.device, verbose=False)[0]
        h, w = frame.shape[:2]
        objects = []
        scale = max(1.0, w / 1280)
        for box in r.boxes:
            cls, conf = int(box.cls[0]), float(box.conf[0])
            x0, y0, x1, y1 = (float(v) for v in box.xyxy[0])
            objects.append({'cls': names[cls], 'conf': round(conf, 3),
                            'box': [round(x0 / w, 4), round(y0 / h, 4), round(x1 / w, 4), round(y1 / h, 4)]})
            color = COLORS[cls % len(COLORS)]
            cv2.rectangle(frame, (int(x0), int(y0)), (int(x1), int(y1)), color, max(2, int(2 * scale)))
            label = '%s %.2f' % (names[cls], conf)
            fs, th_ = 0.6 * scale, max(1, int(2 * scale))
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fs, th_)
            ty = int(y0) if y0 - th - 8 >= 0 else int(y0) + th + 8
            cv2.rectangle(frame, (int(x0), ty - th - 8), (int(x0) + tw + 6, ty), color, -1)
            cv2.putText(frame, label, (int(x0) + 3, ty - 5), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), th_)
        if w > args.max_width:   # giam kich thuoc luong phat lai cho nhe Wi-Fi
            frame = cv2.resize(frame, (args.max_width, int(h * args.max_width / w)))
        ok, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
        seq += 1
        n_fps += 1
        if time.time() - t_fps >= 2:
            shared.infer_fps = n_fps / (time.time() - t_fps)
            t_fps, n_fps = time.time(), 0
        with shared.lock:
            if ok:
                shared.jpeg, shared.jpeg_id = buf.tobytes(), shared.jpeg_id + 1
                shared.new_jpeg.notify_all()
            shared.result = {'seq': seq, 'captured': captured, 'width': w, 'height': h, 'objects': objects}


def make_handler(shared):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def _cors(self):
            # Trang web nam tren ESP32 (dia chi khac) nen phai cho phep doc cheo nguon.
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Private-Network', 'true')
            self.send_header('Cache-Control', 'no-store')

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.send_header('Access-Control-Allow-Methods', 'GET')
            self.send_header('Access-Control-Allow-Headers', '*')
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_GET(self):
            path, _, query = self.path.partition('?')
            set_source(shared, query)
            if path == '/detections':
                with shared.lock:
                    res = dict(shared.result)
                    ok, err = shared.source_ok, shared.source_error
                cap = res.pop('captured', None)
                res['age_s'] = round(time.time() - cap, 3) if cap else None
                res['source_ok'], res['source_error'] = ok, err
                res['infer_fps'] = round(shared.infer_fps, 1)
                body = json.dumps(res).encode()
                self.send_response(200)
                self._cors()
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == '/stream.mjpg':
                self.send_response(200)
                self._cors()
                self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
                self.end_headers()
                last = 0
                try:
                    while True:
                        with shared.lock:
                            shared.new_jpeg.wait_for(lambda: shared.jpeg_id != last, timeout=5)
                            if shared.jpeg_id == last:
                                continue
                            jpg, last = shared.jpeg, shared.jpeg_id
                        self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n' % len(jpg))
                        self.wfile.write(jpg + b'\r\n')
                except (BrokenPipeError, ConnectionResetError):
                    pass
            elif path == '/':
                body = (b'<html><body style="margin:0;background:#111"><img src="/stream.mjpg" style="width:100%">'
                        b'</body></html>')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_error(404)
    return Handler


def local_ips():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return sorted(ips) or ['127.0.0.1']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', default=None, help='(tuy chon) file video/so webcam de thu; mac dinh do trang web gui')
    ap.add_argument('--model', default=os.path.join(ROOT, 'runs/rac3/weights/best.pt'))
    ap.add_argument('--conf', type=float, default=0.5, help='nguong tin cay (0.5 la vua)')
    ap.add_argument('--imgsz', type=int, default=640)
    ap.add_argument('--device', default=None)
    ap.add_argument('--port', type=int, default=8770)
    ap.add_argument('--max-width', type=int, default=960, help='chieu ngang toi da cua hinh phat lai')
    args = ap.parse_args()
    try:
        from ultralytics import YOLO
    except ImportError:
        sys.exit('Chay bang moi truong YOLO: .venv-yolo/bin/python tools/yolo_bridge.py ...')
    if not os.path.exists(args.model):
        sys.exit('Khong thay model %s' % args.model)
    model = YOLO(args.model)
    print('Model %s | lop: %s | nguong %.2f' % (args.model, ', '.join(model.names.values()), args.conf))
    shared = Shared()
    stop = threading.Event()
    shared.source = args.source
    threading.Thread(target=reader, args=(shared, stop), daemon=True).start()
    threading.Thread(target=detector, args=(shared, model, args, stop), daemon=True).start()
    server = ThreadingHTTPServer(('0.0.0.0', args.port), make_handler(shared))
    server.daemon_threads = True
    print('\nYOLO dang chay. Dia chi may nay (trang web xe dung YOLO_URL = mot trong cac dia chi duoi):')
    for ip in local_ips():
        print('    http://%s:%d' % (ip, args.port))
    print('Xem thu tren may tinh: http://127.0.0.1:%d   (Ctrl+C de dung)\n' % args.port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == '__main__':
    main()
