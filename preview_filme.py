"""Vorschau der sichtbaren Ausschnitte: python3 preview_filme.py <footageDir> <outDir> '[["Name",start],...]' [len]
Schreibt je Clip eine Reihe mit 4 Bildern (1, 3.5, 6.5, 9 s) und all.jpg mit allen Reihen."""
import subprocess, re, os, sys, json
FF = os.path.expanduser('~/bin/ffmpeg')
D, out, E = os.path.expanduser(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
L = float(sys.argv[4]) if len(sys.argv) > 4 else 9.4
os.makedirs(out, exist_ok=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_filme import active_rows  # gleiche Balken-/Texterkennung wie beim Bauen

def rows(p, s):
    b = active_rows(p, s, L)
    return b if b else (0, 1080)

rws = []
for n, s in E:
    p = f'{D}/{n}.mp4'; y0, a = rows(p, s)
    if a > 1080 * .97: y0, a = 0, 1080
    vw = int(1080 * a / 1040) // 2 * 2  # sichtbare Quellbreite (Hochkant-Ausschnitt)
    tiles = []
    for k, t in enumerate((1, 3.5, 6.5, 9)):
        f = f'{out}/{n}{s}_{k}.png'
        subprocess.run([FF, '-v', 'error', '-y', '-ss', str(s + t), '-i', p, '-frames:v', '1', '-vf', f'crop={vw}:{a}:(iw-{vw})/2:{y0},scale=-2:400', f])
        tiles.append(f)
    row = f'{out}/{n}{s}_row.png'
    subprocess.run([FF, '-v', 'error', '-y'] + sum([['-i', f] for f in tiles], []) + ['-filter_complex', 'hstack=4,scale=1400:-2', row])
    rws.append(row)
    print(n, s, 'Bildhoehe', a, 'y0', y0)
subprocess.run([FF, '-v', 'error', '-y'] + sum([['-i', r] for r in rws], []) + (['-filter_complex', f'vstack={len(rws)}'] if len(rws) > 1 else []) + [f'{out}/all.jpg'])
