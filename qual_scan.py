#!/usr/bin/env python3
"""Bildqualität je 0,5 s für Musik-Clips (Nutzer 19.11.2026: keine schwarzen Ränder, kein S/W, sauber im Bild).

Aufruf: python3 qual_scan.py <datei.mp4> [...]
Schreibt <datei>.mp4.qual.json: {"step":0.5,"samples":[{"t","sat","y","bw","bh"}]}
sat = mittlere Sättigung (signalstats SATAVG, <4 ≈ Schwarz-Weiß; Farbvideos liegen meist bei 8–50), y = mittlere Helligkeit,
cuts = Zeiten von Szenenwechseln (scdet).
bw/bh = Anteil des echten Bildes an Breite/Höhe (cropdetect; <0.97 = schwarze Ränder).
build_musik.py nutzt das automatisch (ok_q), wenn die Datei existiert.
"""
import json, os, re, subprocess, sys

FF = os.path.expanduser('~/bin/ffmpeg')
for p in sys.argv[1:]:
    out = subprocess.run([FF, '-v', 'info', '-i', p, '-an', '-vf',
                          'fps=2,scale=480:-2,cropdetect=limit=24:round=2:reset=1,signalstats,'
                          'metadata=print:key=lavfi.signalstats.SATAVG,metadata=print:key=lavfi.signalstats.YAVG',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    W = H = None
    crops, sats, ys = [], [], []
    for line in out.splitlines():
        m = re.search(r'Stream.*Video:.* (\d{2,5})x(\d{2,5})', line)
        if m and W is None:
            W, H = int(m.group(1)), int(m.group(2))
        m = re.search(r'crop=(\d+):(\d+):', line)
        if m:
            crops.append((int(m.group(1)), int(m.group(2))))
        m = re.search(r'SATAVG=([\d.]+)', line)
        if m:
            sats.append(float(m.group(1)))
        m = re.search(r'YAVG=([\d.]+)', line)
        if m:
            ys.append(float(m.group(1)))
    sw = 480
    sh = 2 * round(480 * H / W / 2) if W else 270
    n = min(len(crops), len(sats), len(ys))
    smp = []
    for i in range(n):
        cw, chh = crops[i]
        smp.append({'t': round(i * 0.5, 2), 'sat': round(sats[i], 1), 'y': round(ys[i], 1),
                    'bw': round(min(1, cw / sw), 3), 'bh': round(min(1, chh / sh), 3)})
    # Szenenwechsel (Nutzer 19.11.2026: innerhalb eines gesetzten Clips darf kein Schnitt im Quellvideo liegen)
    sc = subprocess.run([FF, '-hide_banner', '-i', p, '-an', '-vf', 'scale=320:-2,scdet=threshold=10',
                         '-f', 'null', '-'], capture_output=True, text=True).stderr
    cuts = [round(float(x), 3) for x in re.findall(r'lavfi\.scd\.time: ([\d.]+)', sc)]
    json.dump({'step': 0.5, 'samples': smp, 'cuts': cuts}, open(p + '.qual.json', 'w'))
    bad = sum(1 for s in smp if s['sat'] < 4 or s['y'] < 35 or s['bw'] < 0.97 or s['bh'] < 0.97)
    print(f'{os.path.basename(p)}: {n} Proben, {bad} unbrauchbar ({100 * bad // max(n, 1)} %), {len(cuts)} Szenenwechsel')
