#!/usr/bin/env python3
"""Grobe Vorschau eines CapCut-Musik-Projekts (ohne CapCut): Videospur + Stimme, 540x960, plus Kontaktbogen.

Aufruf: python3 preview_musik.py [projekt=Musik] [ausgabeordner]
Schreibt <ausgabe>/vorschau-grob.mp4 und <ausgabe>/sheet.jpg (ein Bild je 1,4 s).
Nachbau von Skalierung (scale) und x-Versatz (transform.x in halben Bildbreiten) aus draft_info.json.
"""
import json, os, subprocess, sys, tempfile

proj = sys.argv[1] if len(sys.argv) > 1 else 'Musik'
out = os.path.expanduser(sys.argv[2]) if len(sys.argv) > 2 else os.getcwd()
FF = os.path.expanduser('~/bin/ffmpeg')
P = os.path.expanduser(f'~/Movies/CapCut/User Data/Projects/com.lveditor.draft/{proj}/draft_info.json')
d = json.load(open(P))
mats = {m['id']: m for m in d['materials']['videos']}
auds = {m['id']: m for m in d['materials'].get('audios', [])}
vtrack = next(t for t in d['tracks'] if t['type'] == 'video')
atrack = next((t for t in d['tracks'] if t['type'] == 'audio' and t['segments']), None)
tmp = tempfile.mkdtemp()
parts = []
for i, s in enumerate(vtrack['segments']):
    m = mats[s['material_id']]
    st = s['source_timerange']['start'] / 1e6; ln = s['target_timerange']['duration'] / 1e6
    sc = s['clip']['scale']['x']; x = s['clip']['transform']['x']
    w, h = m.get('width') or 1920, m.get('height') or 1080
    W = int(540 * sc) // 2 * 2; H = int(W * h / w) // 2 * 2
    H = max(H, 960); W = max(W, 540)
    cx = int((W - 540) / 2 - x * 270); cx = max(0, min(W - 540, cx))
    cy = (H - 960) // 2
    o = f'{tmp}/{i:03d}.mp4'
    t0 = s['target_timerange']['start'] / 1e6  # exakte Bildzahl aus der Zeitleiste, sonst driftet die Vorschau (Rundung je Clip)
    nf = round((t0 + ln) * 30) - round(t0 * 30)
    subprocess.run([FF, '-v', 'error', '-y', '-ss', f'{st:.3f}', '-i', m['path'], '-map', '0:v:0', '-an', '-frames:v', str(nf),
                    '-vf', f'scale={W}:{H},crop=540:960:{cx}:{cy},fps=30,setsar=1,tpad=stop_mode=clone:stop_duration=2', '-c:v', 'libx264',
                    '-preset', 'ultrafast', '-crf', '28', '-pix_fmt', 'yuv420p', '-video_track_timescale', '15360', o], check=True)
    parts.append(o)
open(f'{tmp}/l.txt', 'w').write(''.join(f"file '{p}'\n" for p in parts))
os.makedirs(out, exist_ok=True)
cmd = [FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{tmp}/l.txt']
if atrack:
    cmd += ['-i', auds[atrack['segments'][0]['material_id']]['path'], '-c:a', 'aac', '-shortest']
cmd += ['-c:v', 'copy', f'{out}/vorschau-grob.mp4']
subprocess.run(cmd, check=True)
subprocess.run([FF, '-v', 'error', '-y', '-i', f'{out}/vorschau-grob.mp4', '-vf',
                'select=not(mod(n\,42)),scale=135:240,tile=15x3', '-fps_mode', 'vfr', '-frames:v', '1', f'{out}/sheet.jpg'], check=True)
print(f'{len(parts)} Clips -> {out}/vorschau-grob.mp4, sheet.jpg')
