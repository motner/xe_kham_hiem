#!/usr/bin/env python3
"""Gop nhieu bo du lieu YOLO (tai tu Roboflow, tu gan nhan...) thanh mot bo voi danh sach lop chung.

Moi bo goc tu danh so lop rieng (bo chai: 0=bottle, bo lon: 0=can). Script doc ten lop trong
data.yaml cua tung bo, doi sang so lop chung theo bang anh xa ten, giu nguyen chia train/valid/test.

Vi du:
    python3 tools/merge_yolo.py --classes chai_nhua,lon --out datasets/rac \\
        datasets/plastic-bottle:bottle=chai_nhua \\
        datasets/cans:can=lon,Can=lon \\
        datasets/xe_tu_chup:chai_nhua=chai_nhua,lon=lon

Lop khong co trong bang anh xa bi bo. Anh co nhan bi bo thi KHONG chep (mac dinh), vi neu giu,
vat do thanh "nen" trong anh va model hoc sai rang no khong phai vat can tim.
Anh khong co nhan nao tu dau (anh nen) van duoc chep.
"""
import argparse
import os
import re
import shutil
import sys

IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.bmp', '.webp')
SPLITS = {'train': 'train', 'valid': 'valid', 'val': 'valid', 'test': 'test'}


def read_names(yaml_path):
    """Doc 'names' trong data.yaml (dang list hoac dict), khong can thu vien yaml."""
    text = open(yaml_path, encoding='utf-8').read()
    try:
        import yaml
        names = yaml.safe_load(text)['names']
    except ImportError:
        m = re.search(r'^names:\s*\[(.*?)\]', text, re.M | re.S)
        if m:
            names = [n.strip().strip('\'"') for n in m.group(1).split(',') if n.strip()]
        else:
            block = re.search(r'^names:\s*\n((?:\s+.*\n?)+)', text, re.M).group(1)
            names = {}
            for line in block.splitlines():
                k, _, v = line.strip().partition(':')
                if k.strip().isdigit():
                    names[int(k)] = v.strip().strip('\'"')
    if isinstance(names, dict):
        names = [names[i] for i in sorted(names)]
    return list(names)


def parse_source(spec):
    path, _, mapping = spec.partition(':')
    pairs = {}
    for item in filter(None, mapping.split(',')):
        src, _, dst = item.partition('=')
        if not dst:
            sys.exit('Anh xa sai "%s": can dang ten_goc=ten_moi' % item)
        pairs[src.strip()] = dst.strip()
    if not pairs:
        sys.exit('Thieu anh xa lop cho %s (vd: %s:bottle=chai_nhua)' % (path, path))
    return path.rstrip('/'), pairs


def find_split_dirs(root):
    """Tra ve [(ten_split_chuan, thu_muc_anh, thu_muc_nhan)] theo cau truc Roboflow/Ultralytics."""
    found = []
    for name in sorted(os.listdir(root)):
        split = SPLITS.get(name)
        if split and os.path.isdir(os.path.join(root, name, 'images')):
            found.append((split, os.path.join(root, name, 'images'), os.path.join(root, name, 'labels')))
    images = os.path.join(root, 'images')
    if not found and os.path.isdir(images):   # kieu images/train, labels/train
        for name in sorted(os.listdir(images)):
            split = SPLITS.get(name)
            if split:
                found.append((split, os.path.join(images, name), os.path.join(root, 'labels', name)))
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--classes', required=True, help='danh sach lop chung theo thu tu, vd chai_nhua,lon')
    ap.add_argument('--out', required=True, help='thu muc bo du lieu gop')
    ap.add_argument('--keep-partial', action='store_true',
                    help='van chep anh co nhan bi bo (khong khuyen dung)')
    ap.add_argument('sources', nargs='+', help='thu_muc:ten_goc=ten_moi,...')
    args = ap.parse_args()

    classes = [c.strip() for c in args.classes.split(',') if c.strip()]
    if os.path.exists(args.out) and os.listdir(args.out):
        sys.exit('%s da co du lieu: xoa di hoac chon thu muc khac' % args.out)
    counts = {}   # (split, lop) -> so khung
    images_out = {}
    skipped = 0
    converted = 0
    for spec in args.sources:
        root, mapping = parse_source(spec)
        yaml_path = os.path.join(root, 'data.yaml')
        if not os.path.exists(yaml_path):
            sys.exit('Khong thay %s' % yaml_path)
        names = read_names(yaml_path)
        for src, dst in mapping.items():
            if src not in names:
                sys.exit('%s: khong co lop "%s". Cac lop co: %s' % (root, src, names))
            if dst not in classes:
                sys.exit('Lop dich "%s" khong nam trong --classes %s' % (dst, classes))
        remap = {i: classes.index(mapping[n]) for i, n in enumerate(names) if n in mapping}
        prefix = re.sub(r'[^A-Za-z0-9]+', '_', os.path.basename(root)) + '__'
        dropped = [n for n in names if n not in mapping]
        print('%s: %s%s' % (root, ', '.join('%s->%s' % (n, mapping[n]) for n in names if n in mapping),
                            ('; bo lop: ' + ', '.join(dropped)) if dropped else ''))
        splits = find_split_dirs(root)
        if not splits:
            sys.exit('%s: khong thay thu muc train/valid/test' % root)
        for split, img_dir, lbl_dir in splits:
            out_img = os.path.join(args.out, split, 'images')
            out_lbl = os.path.join(args.out, split, 'labels')
            os.makedirs(out_img, exist_ok=True)
            os.makedirs(out_lbl, exist_ok=True)
            for fname in sorted(os.listdir(img_dir)):
                stem, ext = os.path.splitext(fname)
                if ext.lower() not in IMAGE_EXT:
                    continue
                lines, lost = [], False
                lbl_path = os.path.join(lbl_dir, stem + '.txt')
                if os.path.exists(lbl_path):
                    for line in open(lbl_path, encoding='utf-8'):
                        parts = line.split()
                        if not parts:
                            continue
                        cls = int(parts[0])
                        if cls not in remap:
                            lost = True
                            continue
                        coords = parts[1:]
                        if len(coords) > 4:
                            # Nhan da giac (segmentation) lan trong bo detect: YOLO se bo het da giac
                            # neu tron hai kieu, nen doi thanh khung chu nhat bao quanh.
                            xs = [float(v) for v in coords[0::2]]
                            ys = [float(v) for v in coords[1::2]]
                            x0, x1 = max(0.0, min(xs)), min(1.0, max(xs))
                            y0, y1 = max(0.0, min(ys)), min(1.0, max(ys))
                            if x1 <= x0 or y1 <= y0:
                                continue
                            coords = ['%.6f' % v for v in ((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)]
                            converted += 1
                        lines.append(' '.join([str(remap[cls])] + coords))
                if lost and not args.keep_partial:
                    skipped += 1
                    continue
                shutil.copy2(os.path.join(img_dir, fname), os.path.join(out_img, prefix + fname))
                with open(os.path.join(out_lbl, prefix + stem + '.txt'), 'w') as f:
                    f.write('\n'.join(lines) + ('\n' if lines else ''))
                images_out[split] = images_out.get(split, 0) + 1
                for line in lines:
                    key = (split, classes[int(line.split()[0])])
                    counts[key] = counts.get(key, 0) + 1

    with open(os.path.join(args.out, 'data.yaml'), 'w', encoding='utf-8') as f:
        f.write('path: %s\n' % os.path.abspath(args.out))
        f.write('train: train/images\nval: valid/images\n')
        if images_out.get('test'):
            f.write('test: test/images\n')
        f.write('nc: %d\nnames: [%s]\n' % (len(classes), ', '.join(classes)))
    print('\nDa gop vao %s (bo %d anh co lop khong dung, doi %d da giac thanh khung)' % (args.out, skipped, converted))
    for split in ('train', 'valid', 'test'):
        if split in images_out:
            per = ', '.join('%s %d' % (c, counts.get((split, c), 0)) for c in classes)
            print('  %-5s %5d anh | khung: %s' % (split, images_out[split], per))


if __name__ == '__main__':
    main()
