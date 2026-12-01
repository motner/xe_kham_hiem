#!/usr/bin/env python3
"""Cho model YOLO gan nhan truoc cho anh moi chup, roi dua len Roboflow chi can SUA nhan.

    .venv-yolo/bin/python tools/prelabel.py ~/plastic_bottle_and_can
    .venv-yolo/bin/python tools/prelabel.py ~/anh_moi --out ~/anh_moi_nhan --conf 0.3

Tao thu muc moi (mac dinh <thu_muc>_nhan) gom: anh (chep, bo anh trung lap), file nhan YOLO .txt
cung ten, data.yaml (ten lop). Tren Roboflow: Upload Data -> Select Folder -> chon thu muc nay,
khung co san; vao Annotate kiem tra TUNG anh: doi lop sai, ve them khung thieu, xoa khung thua.
Anh goc khong bi dong vao.
"""
import argparse
import hashlib
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.bmp', '.webp')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder', help='thu muc anh da chup')
    ap.add_argument('--out', default=None, help='thu muc ket qua (mac dinh <folder>_nhan)')
    ap.add_argument('--model', default=os.path.join(ROOT, 'runs/rac2/weights/best.pt'))
    ap.add_argument('--conf', type=float, default=0.35,
                    help='nguong tin cay; thap thi it sot vat nhung nhieu khung thua phai xoa')
    ap.add_argument('--imgsz', type=int, default=640)
    args = ap.parse_args()
    try:
        from ultralytics import YOLO
    except ImportError:
        sys.exit('Chay bang moi truong YOLO: .venv-yolo/bin/python tools/prelabel.py ...')
    src = os.path.abspath(os.path.expanduser(args.folder))
    out = os.path.abspath(os.path.expanduser(args.out or src.rstrip('/') + '_nhan'))
    if os.path.exists(out) and os.listdir(out):
        sys.exit('%s da co du lieu: xoa di hoac chon --out khac' % out)
    os.makedirs(out, exist_ok=True)
    files = sorted(f for f in os.listdir(src) if f.lower().endswith(IMAGE_EXT))
    if not files:
        sys.exit('Khong co anh trong %s' % src)
    model = YOLO(args.model)
    names = [model.names[i] for i in sorted(model.names)]
    seen, dup = set(), 0
    counts = [0] * len(names)
    empty = 0
    for k, fname in enumerate(files, 1):
        path = os.path.join(src, fname)
        digest = hashlib.md5(open(path, 'rb').read()).hexdigest()
        if digest in seen:   # anh trung: chi giu 1 ban, tranh lot vao ca train lan test
            dup += 1
            continue
        seen.add(digest)
        r = model.predict(path, imgsz=args.imgsz, conf=args.conf, verbose=False)[0]
        lines = []
        for box in r.boxes:
            cls = int(box.cls[0])
            x, y, w, h = (float(v) for v in box.xywhn[0])
            lines.append('%d %.6f %.6f %.6f %.6f' % (cls, x, y, w, h))
            counts[cls] += 1
        empty += not lines
        shutil.copy2(path, os.path.join(out, fname))
        with open(os.path.join(out, os.path.splitext(fname)[0] + '.txt'), 'w') as f:
            f.write('\n'.join(lines) + ('\n' if lines else ''))
        print('  %d/%d' % (k, len(files)), end='\r', flush=True)
    with open(os.path.join(out, 'data.yaml'), 'w', encoding='utf-8') as f:
        f.write('nc: %d\nnames: [%s]\n' % (len(names), ', '.join(names)))
    print('\nXong: %d anh -> %s (bo %d anh trung)' % (len(seen), out, dup))
    print('  Khung model doan: %s' % ', '.join('%s %d' % (n, c) for n, c in zip(names, counts)))
    print('  %d anh model khong thay gi (can ve tay)' % empty)
    print('Roboflow: Upload Data -> Select Folder -> %s' % out)


if __name__ == '__main__':
    main()
