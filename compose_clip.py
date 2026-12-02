#!/usr/bin/env python3
"""Clip aus max. 2 Einstellungen bauen (Szenenwechsel-Regel 24.11.2026: höchstens 1 Schnitt, in der Mitte).
compose_clip.py out.mp4 quelle.mp4 "a-b[@tempo],c-d[@tempo]" [--vf "crop=...,eq=..."] [--audio datei.wav:verschiebung]
tempo < 1 = Zeitlupe (0.8 = 1,25x langsamer). --audio ersetzt den Ton: Quelle-Zeit t -> datei bei t+verschiebung
(z. B. deutsche Tonspur unter HD-Bild). Danach normalize.py auf den Ordner."""
import sys, os, subprocess
FF = os.path.expanduser('~/bin/ffmpeg')
out, src, segs = sys.argv[1], sys.argv[2], sys.argv[3]
a = sys.argv[4:]; vf = ''; aud = None
if '--vf' in a: vf = a[a.index('--vf') + 1] + ','
if '--audio' in a: f, off = a[a.index('--audio') + 1].rsplit(':', 1); aud = (f, float(off))
def atempo(t):
    fs = []
    while t < 0.5: fs.append('atempo=0.5'); t /= 0.5
    fs.append(f'atempo={t:.5f}'); return ','.join(fs)
inp = ['-i', src] + (['-i', aud[0]] if aud else [])
fc = []; n = 0; total = 0; cut = None
for i, s in enumerate(segs.split(',')):
    rng, _, tp = s.partition('@'); tp = float(tp or 1); x, y = map(float, rng.split('-'))
    fc.append(f'[0:v]trim={x}:{y},setpts=(PTS-STARTPTS)/{tp},{vf}scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1[v{i}]')
    if aud: fc.append(f'[1:a]atrim={x+aud[1]}:{y+aud[1]},asetpts=PTS-STARTPTS,{atempo(tp)},aresample=48000,aformat=channel_layouts=stereo[a{i}]')
    else: fc.append(f'[0:a]atrim={x}:{y},asetpts=PTS-STARTPTS,{atempo(tp)},aresample=48000,aformat=channel_layouts=stereo[a{i}]')
    total += (y - x) / tp; n += 1
    if i == 0: cut = total
fc.append(''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[v][a]')
subprocess.run([FF, '-v', 'error', '-y', *inp, '-filter_complex', ';'.join(fc), '-map', '[v]', '-map', '[a]',
                '-fps_mode', 'passthrough', '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', out], check=True)
print(f'{os.path.basename(out)}: {total:.2f} s' + (f', Schnitt bei {cut:.2f} s' if n > 1 else ', kein Schnitt'))
