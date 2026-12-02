#!/usr/bin/env python3
"""Findet Quellvideos mit gleichem Inhalt (z. B. zwei Uploads desselben Freestyles).

Aufruf: python3 dupe_scan.py <footage-ordner>
Vergleicht kleine Graustufen-Bilder (16x9, 1 pro Sekunde) aller *.mp4 paarweise.
Ausgabe: Paare mit vielen fast gleichen Bildern -> eine der beiden Quellen in pool_skip setzen.
Cache: <datei>.mp4.thumbs.npy
"""
import glob, os, subprocess, sys
import numpy as np

d = os.path.expanduser(sys.argv[1])
FF = os.path.expanduser('~/bin/ffmpeg')
th = {}
for p in sorted(glob.glob(d + '/*.mp4')):
    if 'vorschau' in p:
        continue
    c = p + '.thumbs.npy'
    if not os.path.exists(c):
        raw = subprocess.run([FF, '-v', 'error', '-i', p, '-map', '0:v:0', '-vf', 'fps=1,scale=16:9,format=gray',
                              '-f', 'rawvideo', '-'], capture_output=True).stdout
        a = np.frombuffer(raw, np.uint8).reshape(-1, 144).astype(np.float32)
        a = a - a.mean(1, keepdims=True)
        a /= (np.linalg.norm(a, axis=1, keepdims=True) + 1e-6)
        np.save(c, a)
    th[os.path.basename(p)[:-4]] = np.load(c)
names = list(th)
found = 0
for i, a in enumerate(names):
    for b in names[i + 1:]:
        A, B = th[a], th[b]
        if not len(A) or not len(B):
            continue
        sim = A @ B.T  # Korrelation je Bildpaar
        hit = (sim.max(1) > 0.97).mean()  # Anteil von A, der in B fast identisch vorkommt
        hit2 = (sim.max(0) > 0.97).mean()
        if max(hit, hit2) > 0.15:
            found += 1
            print(f'DOPPELT {a} <-> {b}: {100 * hit:.0f} % / {100 * hit2:.0f} %')
print('keine Doppelten' if not found else f'{found} Paare')
