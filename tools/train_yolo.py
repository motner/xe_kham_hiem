#!/usr/bin/env python3
"""Huan luyen YOLO nhan rac (chai_nhua, lon) tren bo du lieu da gop boi tools/merge_yolo.py.

Cai mot lan (moi truong rieng, ~2-3 GB vi co PyTorch CUDA):
    python3 -m venv .venv-yolo && .venv-yolo/bin/pip install ultralytics

Chay:
    .venv-yolo/bin/python tools/train_yolo.py                 # mac dinh: yolo11n, 640, 100 epoch
    .venv-yolo/bin/python tools/train_yolo.py --epochs 30     # chay thu nhanh
    .venv-yolo/bin/python tools/train_yolo.py --resume        # chay tiep lan bi ngat
    .venv-yolo/bin/python tools/train_yolo.py --eval-only     # chi danh gia lai best.pt tren tap test

Ket qua: runs/<name>/ (weights/best.pt, results.png, confusion_matrix.png...) va
runs/<name>/test_metrics.json (mAP tung lop tren tap test, dua vao bao cao).
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def count_dataset(data_yaml):
    """Dem anh/khung moi lop trong tung tap de canh bao lech lop truoc khi ton 1 gio train."""
    import yaml
    cfg = yaml.safe_load(open(data_yaml, encoding='utf-8'))
    base = cfg.get('path') or os.path.dirname(os.path.abspath(data_yaml))
    names = cfg['names']
    names = [names[i] for i in sorted(names)] if isinstance(names, dict) else list(names)
    stats = {}
    for split in ('train', 'val', 'test'):
        if not cfg.get(split):
            continue
        img_dir = os.path.join(base, cfg[split])
        lbl_dir = img_dir.replace(os.sep + 'images', os.sep + 'labels')
        images = [f for f in os.listdir(img_dir) if not f.startswith('.')]
        boxes = [0] * len(names)
        background = 0
        for path in glob.glob(os.path.join(lbl_dir, '*.txt')):
            lines = [l for l in open(path, encoding='utf-8').read().splitlines() if l.strip()]
            if not lines:
                background += 1
            for line in lines:
                boxes[int(line.split()[0])] += 1
        stats[split] = (len(images), boxes, background)
    return names, stats


def print_dataset(names, stats):
    print('Du lieu:')
    for split, (n_img, boxes, bg) in stats.items():
        per = ', '.join('%s %d' % (n, b) for n, b in zip(names, boxes))
        print('  %-5s %5d anh (%d anh nen) | khung: %s' % (split, n_img, bg, per))
    train = stats['train'][1]
    if min(train) == 0:
        sys.exit('Lop "%s" khong co khung nao trong tap train.' % names[train.index(0)])
    ratio = max(train) / min(train)
    if ratio > 2:
        print('  CANH BAO: lop lech %.1f lan (%s nhieu nhat, %s it nhat). Model se thien vi lop nhieu;'
              ' nen bo sung anh cho lop it.' % (ratio, names[train.index(max(train))], names[train.index(min(train))]))


def evaluate(model_path, data_yaml, imgsz, device, out_dir, names):
    from ultralytics import YOLO
    model = YOLO(model_path)
    split = 'test' if 'test' in count_dataset(data_yaml)[1] else 'val'
    print('\nDanh gia %s tren tap %s...' % (model_path, split))
    metrics = model.val(data=data_yaml, split=split, imgsz=imgsz, device=device,
                        project=out_dir, name='test_eval', exist_ok=True, plots=True)
    box = metrics.box
    result = {'split': split, 'model': model_path,
              'mAP50': round(float(box.map50), 4), 'mAP50-95': round(float(box.map), 4),
              'precision': round(float(box.mp), 4), 'recall': round(float(box.mr), 4), 'per_class': {}}
    for i, cls in enumerate(box.ap_class_index):
        p, r, ap50, ap = box.class_result(i)
        result['per_class'][names[int(cls)]] = {'precision': round(float(p), 4), 'recall': round(float(r), 4),
                                                'mAP50': round(float(ap50), 4), 'mAP50-95': round(float(ap), 4)}
    path = os.path.join(out_dir, 'test_metrics.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print('\nKet qua tren tap %s:' % split)
    print('  %-10s %9s %9s %9s %9s' % ('lop', 'precision', 'recall', 'mAP50', 'mAP50-95'))
    for cls, m in result['per_class'].items():
        print('  %-10s %9.3f %9.3f %9.3f %9.3f' % (cls, m['precision'], m['recall'], m['mAP50'], m['mAP50-95']))
    print('  %-10s %9.3f %9.3f %9.3f %9.3f' % ('tat ca', result['precision'], result['recall'],
                                              result['mAP50'], result['mAP50-95']))
    print('Da luu %s' % path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', default=os.path.join(ROOT, 'datasets/rac/data.yaml'))
    ap.add_argument('--model', default='yolo11n.pt', help='trong so khoi dau (COCO): yolo11n.pt nhe nhat, yolo11s.pt chinh xac hon')
    ap.add_argument('--epochs', type=int, default=100)
    ap.add_argument('--imgsz', type=int, default=640, help='vat nho (chai/lon o xa) can 640')
    ap.add_argument('--batch', type=int, default=16, help='GPU 6 GB: 16 voi yolo11n; bao het bo nho thi ha 8')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--patience', type=int, default=30, help='dung som neu mAP khong tang sau ngan nay epoch')
    ap.add_argument('--name', default='rac')
    ap.add_argument('--resume', action='store_true', help='chay tiep tu runs/<name>/weights/last.pt')
    ap.add_argument('--eval-only', action='store_true', help='khong train, chi danh gia runs/<name>/weights/best.pt')
    args = ap.parse_args()

    try:
        import torch
        from ultralytics import YOLO
    except ImportError:
        sys.exit('Chua cai ultralytics. Chay:\n  python3 -m venv .venv-yolo && .venv-yolo/bin/pip install ultralytics\n'
                 'roi chay script bang .venv-yolo/bin/python')
    if not os.path.exists(args.data):
        sys.exit('Khong thay %s. Tao bang tools/merge_yolo.py truoc.' % args.data)

    if torch.cuda.is_available():
        device = 0
        props = torch.cuda.get_device_properties(0)
        print('GPU: %s, %.1f GB' % (props.name, props.total_memory / 1e9))
    else:
        device = 'cpu'
        print('CANH BAO: khong thay GPU CUDA, train bang CPU se rat cham (nhieu gio).')

    names, stats = count_dataset(args.data)
    print_dataset(names, stats)
    project = os.path.join(ROOT, 'runs')
    out_dir = os.path.join(project, args.name)
    best = os.path.join(out_dir, 'weights', 'best.pt')

    if not args.eval_only:
        if args.resume:
            last = os.path.join(out_dir, 'weights', 'last.pt')
            if not os.path.exists(last):
                sys.exit('Khong co %s de chay tiep.' % last)
            YOLO(last).train(resume=True)
        else:
            if os.path.exists(out_dir):
                sys.exit('%s da ton tai: dung --resume de chay tiep, --name khac de train moi.' % out_dir)
            model = YOLO(args.model)   # trong so COCO: da biet hinh chai, hoc nhanh hon tu dau
            model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                        workers=args.workers, device=device, patience=args.patience,
                        project=project, name=args.name, exist_ok=False,
                        # Rac nam nghieng/xoay tuy y tren san: cho xoay nhe them; mac dinh da co
                        # lat ngang, doi mau, mosaic.
                        degrees=10.0, plots=True, seed=0)
    if not os.path.exists(best):
        sys.exit('Khong thay %s' % best)
    evaluate(best, args.data, args.imgsz, device, out_dir, names)
    print('\nModel tot nhat: %s' % best)


if __name__ == '__main__':
    main()
