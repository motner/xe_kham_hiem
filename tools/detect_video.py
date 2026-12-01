#!/usr/bin/env python3
"""Chay model YOLO nhan rac tren video quay san, xuat video da ve khung + thong ke.

    .venv-yolo/bin/python tools/detect_video.py videos/thu1.mp4
    .venv-yolo/bin/python tools/detect_video.py videos/                  # moi video trong thu muc
    .venv-yolo/bin/python tools/detect_video.py videos/thu1.mov --show   # vua xu ly vua xem (q de dung)
    .venv-yolo/bin/python tools/detect_video.py anh.jpg                  # anh cung duoc

Ket qua trong runs/detect_video/<ten_video>/:
    <ten>_yolo.mp4   video da ve khung, ten lop, do tin cay, so chai/lon moi khung hinh
    best_*.jpg       3 khung hinh nhan dien chac chan nhat cua moi lop (dua vao bao cao)
    summary.json     so khung hinh co chai/lon, so vat nhieu nhat cung luc, toc do xu ly
Video iPhone (.MOV, HEVC, quay doc) doc duoc truc tiep; OpenCV tu xoay theo huong quay.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO_EXT = ('.mp4', '.mov', '.avi', '.mkv', '.m4v', '.webm')
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.bmp', '.webp')
COLORS = [(60, 180, 75), (0, 130, 255), (230, 50, 240), (255, 200, 0)]   # BGR theo so lop


def draw(frame, result, names, conf_min):
    """Ve khung len frame, tra ve {lop: [do tin cay...]} cua cac vat dat nguong."""
    import cv2
    found = {}
    scale = max(1.0, frame.shape[1] / 1280)   # video 4K: chu va net to hon cho de doc
    for box in result.boxes:
        conf = float(box.conf[0])
        if conf < conf_min:
            continue
        cls = int(box.cls[0])
        name = names[cls]
        found.setdefault(name, []).append(conf)
        x0, y0, x1, y1 = (int(v) for v in box.xyxy[0])
        color = COLORS[cls % len(COLORS)]
        cv2.rectangle(frame, (x0, y0), (x1, y1), color, max(2, int(2 * scale)))
        label = '%s %.2f' % (name, conf)
        fs, th_ = 0.6 * scale, max(1, int(2 * scale))
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fs, th_)
        bar = int(32 * scale)
        ty = y0 if y0 - th - 8 >= bar else max(y0, bar) + th + 8   # sat mep tren: dat nhan vao trong khung, duoi thanh den
        cv2.rectangle(frame, (x0, ty - th - 8), (x0 + tw + 6, ty), color, -1)
        cv2.putText(frame, label, (x0 + 3, ty - 5), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), th_)
    info = ', '.join('%s: %d' % (n, len(c)) for n, c in found.items()) or 'khong thay rac'
    bar = int(32 * scale)
    cv2.rectangle(frame, (0, 0), (frame.shape[1], bar), (0, 0, 0), -1)
    cv2.putText(frame, info, (8, int(22 * scale)), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * scale, (255, 255, 255), max(1, int(scale)))
    return found


def keep_best(best, name, conf, frame, idx, limit=3):
    """Giu toi da `limit` khung hinh co do tin cay cao nhat moi lop, cach nhau >= 1 giay video."""
    items = best.setdefault(name, [])
    if any(abs(idx - i) < 30 for _, i, _ in items):
        better = [k for k, (c, i, _) in enumerate(items) if abs(idx - i) < 30 and conf > c]
        if not better:
            return
        items.pop(better[0])
    items.append((conf, idx, frame.copy()))
    items.sort(key=lambda t: -t[0])
    del items[limit:]


def process_video(model, path, args):
    import cv2
    names = model.names
    stem = os.path.splitext(os.path.basename(path))[0]
    out_dir = os.path.join(args.out, stem)
    os.makedirs(out_dir, exist_ok=True)
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        print('Khong mo duoc %s (dinh dang/codec khong ho tro?)' % path)
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    writer = None
    out_path = os.path.join(out_dir, stem + '_yolo.mp4')
    frames_with = {names[i]: 0 for i in names}
    max_count = {names[i]: 0 for i in names}
    best = {}
    idx = 0
    t_start = time.time()
    print('\n%s: %d khung hinh, %.0f fps' % (path, total, fps))
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        result = model.predict(frame, imgsz=args.imgsz, conf=0.05, device=args.device, verbose=False)[0]
        found = draw(frame, result, names, args.conf)
        for name, confs in found.items():
            frames_with[name] += 1
            max_count[name] = max(max_count[name], len(confs))
            keep_best(best, name, max(confs), frame, idx)
        if writer is None:
            h, w = frame.shape[:2]
            writer = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
        writer.write(frame)
        if args.show:
            view = frame
            if view.shape[1] > 1280:
                view = cv2.resize(view, (1280, int(view.shape[0] * 1280 / view.shape[1])))
            cv2.imshow('YOLO rac - q de dung', view)
            if cv2.waitKey(1) & 0xFF in (ord('q'), 27):
                break
        idx += 1
        if idx % 50 == 0:
            el = time.time() - t_start
            print('  %d/%d khung (%.1f khung/s)' % (idx, total, idx / el), end='\r', flush=True)
    cap.release()
    if writer:
        writer.release()
    if args.show:
        cv2.destroyAllWindows()
    elapsed = time.time() - t_start
    snaps = []
    for name, items in best.items():
        for k, (conf, i, img) in enumerate(items, 1):
            p = os.path.join(out_dir, 'best_%s_%d.jpg' % (name, k))
            cv2.imwrite(p, img)
            snaps.append({'file': os.path.basename(p), 'class': name, 'conf': round(conf, 3), 'time_s': round(i / fps, 2)})
    summary = {'video': path, 'frames': idx, 'fps_video': round(fps, 2), 'conf_min': args.conf,
               'process_fps': round(idx / max(elapsed, 1e-3), 1),
               'frames_with': frames_with, 'percent_frames_with': {n: round(100 * c / max(idx, 1), 1) for n, c in frames_with.items()},
               'max_at_once': max_count, 'best_frames': snaps, 'output_video': out_path}
    with open(os.path.join(out_dir, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print('  Xong %d khung trong %.0f s (%.1f khung/s)        ' % (idx, elapsed, summary['process_fps']))
    for n in frames_with:
        print('  %-10s co trong %5.1f%% khung hinh, nhieu nhat %d vat cung luc'
              % (n, summary['percent_frames_with'][n], max_count[n]))
    print('  Video: %s' % out_path)
    return summary


def process_image(model, path, args):
    import cv2
    out_dir = os.path.join(args.out, 'anh')
    os.makedirs(out_dir, exist_ok=True)
    frame = cv2.imread(path)
    result = model.predict(frame, imgsz=args.imgsz, conf=0.05, device=args.device, verbose=False)[0]
    found = draw(frame, result, model.names, args.conf)
    out = os.path.join(out_dir, os.path.basename(path))
    cv2.imwrite(out, frame)
    print('%s: %s -> %s' % (path, {n: len(c) for n, c in found.items()} or 'khong thay rac', out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+', help='file video/anh hoac thu muc')
    ap.add_argument('--model', default=os.path.join(ROOT, 'runs/rac/weights/best.pt'))
    ap.add_argument('--conf', type=float, default=0.4, help='nguong tin cay toi thieu de ve khung')
    ap.add_argument('--imgsz', type=int, default=640)
    ap.add_argument('--device', default=None, help='0 = GPU, cpu = CPU (mac dinh tu chon)')
    ap.add_argument('--show', action='store_true', help='hien cua so trong luc xu ly')
    ap.add_argument('--out', default=os.path.join(ROOT, 'runs/detect_video'))
    args = ap.parse_args()
    try:
        from ultralytics import YOLO
    except ImportError:
        sys.exit('Chay bang moi truong YOLO: .venv-yolo/bin/python tools/detect_video.py ...')
    if not os.path.exists(args.model):
        sys.exit('Khong thay model %s (train xong chua?)' % args.model)
    files = []
    for item in args.inputs:
        if os.path.isdir(item):
            files += sorted(os.path.join(item, f) for f in os.listdir(item)
                            if f.lower().endswith(VIDEO_EXT + IMAGE_EXT))
        elif os.path.exists(item):
            files.append(item)
        else:
            sys.exit('Khong thay %s' % item)
    if not files:
        sys.exit('Khong co video/anh nao.')
    model = YOLO(args.model)
    print('Model: %s | lop: %s | nguong %.2f' % (args.model, ', '.join(model.names[i] for i in sorted(model.names)), args.conf))
    for path in files:
        if path.lower().endswith(IMAGE_EXT):
            process_image(model, path, args)
        else:
            process_video(model, path, args)


if __name__ == '__main__':
    main()
