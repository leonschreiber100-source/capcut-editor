#!/usr/bin/env python3
"""Bringt die geschnittene Stimme auf die Pflichtlänge der Musik-Videos (60–66 s, Nutzer 19.11.2026).

Aufruf: python3 fit_length.py <ordner> [min=60.3] [max=65.6]
Liest <ordner>/voice_cut.wav + words_cut.json (von prep_voice.py). Liegt die Länge außerhalb
[min, max], wird die Stimme per ffmpeg atempo (Tonhöhe bleibt) auf die nächste Grenze gedehnt/gestaucht
und die Wortzeiten werden mitskaliert. Original bleibt als voice_cut.orig.wav / words_cut.orig.json.
(Das Video wird ~0,2 s länger als die Stimme, daher min 60.3 / max 65.6.)
"""
import json, os, shutil, subprocess, sys

d = os.path.expanduser(sys.argv[1])
lo = float(sys.argv[2]) if len(sys.argv) > 2 else 60.3
hi = float(sys.argv[3]) if len(sys.argv) > 3 else 65.6
FF = os.path.expanduser('~/bin/ffmpeg'); FP = os.path.expanduser('~/bin/ffprobe')
wav, wj = f'{d}/voice_cut.wav', f'{d}/words_cut.json'
ow, oj = f'{d}/voice_cut.orig.wav', f'{d}/words_cut.orig.json'
# Fix 27.11.2026: eine alte .orig darf eine neu erzeugte Stimme nicht überdecken. Marker = mtime unserer letzten Ausgabe.
mk = f'{d}/.fit_length_out'
fresh = not os.path.exists(mk) or open(mk).read().strip() != str(os.path.getmtime(wav))
if not os.path.exists(ow) or fresh:
    shutil.copy(wav, ow); shutil.copy(wj, oj)
dur = float(subprocess.check_output([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', ow]))
target = min(max(dur, lo), hi)
f = dur / target  # atempo-Faktor (>1 = schneller)
words = json.load(open(oj))
if abs(f - 1) < 1e-3:
    shutil.copy(ow, wav); shutil.copy(oj, wj)
    print(f'Länge {dur:.2f} s passt, nichts geändert'); open(mk, 'w').write(str(os.path.getmtime(wav))); sys.exit()
subprocess.run([FF, '-v', 'error', '-y', '-i', ow, '-af', f'atempo={f:.5f}', wav], check=True)
for w in words:
    w['s'] = round(w['s'] / f, 3); w['e'] = round(w['e'] / f, 3)
json.dump(words, open(wj, 'w'), ensure_ascii=False)
new = float(subprocess.check_output([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav]))
print(f'{dur:.2f} s -> {new:.2f} s (Tempo {f:.3f}x, {"langsamer" if f < 1 else "schneller"})')
open(mk, 'w').write(str(os.path.getmtime(wav)))
