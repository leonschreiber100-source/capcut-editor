#!/usr/bin/env python3
"""Ruckel-Prüfung je 0,5 s (Nutzer 24.11.2026: keine laggenden Clips).

Aufruf: python3 lag_scan.py <datei.mp4> [...]
Schreibt <datei>.mp4.lag.json: {"step":0.5,"fps":..,"h":<Bildhöhe>,"bins":[{"t","dup","gap"}]}
dup = Anteil eingefrorener (doppelter) Bilder im Abschnitt (mpdecimate bei nativer Bildrate),
gap = längste Lücke zwischen echten neuen Bildern (s). Ruckeln: gap > 0.09 (mehr als 2 Bildperioden ohne neues Bild).
build_musik.py nutzt das automatisch (ok_q), wenn die Datei existiert.
"""
import json, os, re, subprocess, sys

FF = os.path.expanduser('~/bin/ffmpeg')
FP = os.path.expanduser('~/bin/ffprobe')
for p in sys.argv[1:]:
    pr = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height,r_frame_rate',
                         '-show_entries', 'format=duration', '-of', 'json', p], capture_output=True, text=True).stdout
    j = json.loads(pr)
    a, b = j['streams'][0]['r_frame_rate'].split('/')
    fps = float(a) / float(b)
    h = int(j['streams'][0]['height'])
    dur = float(j['format']['duration'])
    # echte Quellauflösung (normalize.py skaliert auf 1080 hoch): Original in raw_lf/ bzw. raw/ nachsehen
    d, b = os.path.split(p); base = re.sub(r'_\d+$', '', b[:-4])
    for o in (os.path.join(d, 'raw_lf', base + '.mp4'), os.path.join(d, 'raw', b)):
        if os.path.exists(o):
            h = int(subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height',
                                    '-of', 'csv=p=0', o], capture_output=True, text=True).stdout.split()[0])
            break
    out = subprocess.run([FF, '-v', 'info', '-i', p, '-an', '-vf', 'scale=320:-2,mpdecimate=hi=384:lo=192:frac=0.5,showinfo',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    ts = [float(x) for x in re.findall(r'pts_time:([\d.]+)', out)]
    n = int(dur * 2) + 1
    kept = [[] for _ in range(n)]
    for t in ts:
        k = int(t * 2)
        if k < n:
            kept[k].append(t)
    bins, prev = [], 0.0
    allk = sorted(ts)
    import bisect
    for k in range(n):
        t0, t1 = k * 0.5, min(dur, k * 0.5 + 0.5)
        exp = max(1, round((t1 - t0) * fps))
        d = max(0.0, 1 - len(kept[k]) / exp)
        i0 = bisect.bisect_left(allk, t0) - 1
        i1 = bisect.bisect_right(allk, t1)
        seg = allk[max(0, i0):i1 + 1]
        gap = max((y - x for x, y in zip(seg, seg[1:])), default=0.5)
        bins.append({'t': t0, 'dup': round(d, 3), 'gap': round(gap, 3)})
    json.dump({'step': 0.5, 'fps': round(fps, 3), 'h': h, 'bins': bins}, open(p + '.lag.json', 'w'))
    bad = sum(1 for x in bins if x['gap'] > 0.09)
    print(f'{os.path.basename(p)}: {h}p {fps:.0f} fps, {bad}/{n} ruckelnde Abschnitte ({100 * bad // max(n, 1)} %)')
