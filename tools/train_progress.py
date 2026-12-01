#!/usr/bin/env python3
"""Xem tien trinh train YOLO: epoch, loss, mAP, thoi gian con lai (doc runs/<name>/results.csv).

    python3 tools/train_progress.py rac2          # in mot lan
    python3 tools/train_progress.py rac2 --watch  # tu cap nhat moi 15 s (Ctrl+C de thoat)
"""
import argparse
import csv
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_args(run_dir):
    epochs = None
    path = os.path.join(run_dir, 'args.yaml')
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            if line.startswith('epochs:'):
                epochs = int(line.split(':')[1])
    return epochs


def show(name):
    run_dir = os.path.join(ROOT, 'runs', name)
    path = os.path.join(run_dir, 'results.csv')
    epochs = read_args(run_dir)
    if not os.path.exists(path):
        return 'Chua co %s (dang khoi dong, hoac epoch dau chua xong).' % path
    rows = [{k.strip(): v.strip() for k, v in r.items()} for r in csv.DictReader(open(path, encoding='utf-8'))]
    if not rows:
        return 'Chua xong epoch nao.'
    lines = ['Run %s: %d/%s epoch' % (name, len(rows), epochs or '?'), '']
    lines.append('%6s %8s %8s %8s %8s %8s %9s' % ('epoch', 'box_loss', 'cls_loss', 'P', 'R', 'mAP50', 'mAP50-95'))
    for r in rows[-12:]:
        lines.append('%6s %8.3f %8.3f %8.3f %8.3f %8.3f %9.3f' % (
            r['epoch'], float(r['train/box_loss']), float(r['train/cls_loss']),
            float(r['metrics/precision(B)']), float(r['metrics/recall(B)']),
            float(r['metrics/mAP50(B)']), float(r['metrics/mAP50-95(B)'])))
    best = max(rows, key=lambda r: float(r['metrics/mAP50-95(B)']))
    lines.append('')
    lines.append('Tot nhat: epoch %s, mAP50 %.3f, mAP50-95 %.3f' % (
        best['epoch'], float(best['metrics/mAP50(B)']), float(best['metrics/mAP50-95(B)'])))
    if 'time' in rows[-1] and epochs:
        spent = float(rows[-1]['time'])
        per = spent / len(rows)
        left = per * (epochs - len(rows))
        lines.append('Da chay %.0f phut, ~%.0f s/epoch, con khoang %.0f phut' % (spent / 60, per, left / 60))
    if os.path.exists(os.path.join(run_dir, 'test_metrics.json')):
        lines.append('DA XONG: xem runs/%s/test_metrics.json' % name)
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('name', nargs='?', default='rac2')
    ap.add_argument('--watch', action='store_true')
    args = ap.parse_args()
    if not args.watch:
        print(show(args.name))
        return
    try:
        while True:
            print('\033[2J\033[H' + show(args.name) + '\n\n(Ctrl+C de thoat, cap nhat moi 15 s)', flush=True)
            time.sleep(15)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
