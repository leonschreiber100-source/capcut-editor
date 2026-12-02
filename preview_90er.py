#!/usr/bin/env python3
"""Grobe Vorschau des CapCut-Projekts „90er“ (ohne CapCut): 540x960, Clips mit Skalierung/y-Versatz,
Clip-Ton mit CapCut-Volumen, Titel/Namen als Text. Aufruf: python3 preview_90er.py <ausgabe.mp4> [projekt]"""
import json, os, subprocess, sys, tempfile
out = os.path.expanduser(sys.argv[1]); proj = sys.argv[2] if len(sys.argv) > 2 else '90er'
FF = os.path.expanduser('~/bin/ffmpeg')
d = json.load(open(os.path.expanduser(f'~/Movies/CapCut/User Data/Projects/com.lveditor.draft/{proj}/draft_info.json')))
mats = {m['id']: m for m in d['materials']['videos']}
texts = {m['id']: m for m in d['materials']['texts']}
vt = next(t for t in d['tracks'] if t['type'] == 'video')
tts = [t for t in d['tracks'] if t['type'] == 'text']
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
def txt(m):
    try: return json.loads(m['content'])['text']
    except Exception: return m.get('content', '')
tmp = tempfile.mkdtemp(); parts = []
for i, s in enumerate(vt['segments']):
    m = mats[s['material_id']]; p = m['path']
    st = s['source_timerange']['start'] / 1e6; ln = s['target_timerange']['duration'] / 1e6
    t0 = s['target_timerange']['start'] / 1e6
    sc = s['clip']['scale']['x']; y = s['clip']['transform']['y']
    w, h = m.get('width') or 1920, m.get('height') or 1080
    W = int(540 * sc * (w / h) / (w / h)) // 2 * 2  # Breite relativ zur Canvas-Breite
    H = int(W * h / w) // 2 * 2
    cy = int(480 - H / 2 - y * 480)
    draws = []
    for tt in tts:
        for ts in tt['segments']:
            a = ts['target_timerange']['start'] / 1e6; b = a + ts['target_timerange']['duration'] / 1e6
            if a < t0 + ln - 0.01 and b > t0 + 0.01:
                tm = texts[ts['material_id']]; ty = ts['clip']['transform']['y']
                lines = txt(tm).split('\n')
                for k, L in enumerate(lines):
                    L = L.replace(':', '\\:').replace("'", "’")
                    yy = int(480 - ty * 480 - (len(lines) * 34) / 2 + k * 34)
                    draws.append(f"drawtext=fontfile='{FONT}':text='{L}':fontsize=30:fontcolor=white:borderw=3:bordercolor=black:x=(w-tw)/2:y={yy}")
    vf = f"scale={W}:{H},setsar=1,pad=w=max(iw\\,540):h=max(ih\\,960):x=(ow-iw)/2:y=0:color=black"
    vf = f"color=black:540x960:d={ln}[bg];[0:v]scale={W}:{H},setsar=1[v];[bg][v]overlay=x=(540-{W})/2:y={cy}:shortest=1"
    vf += (',' + ','.join(draws)) if draws else ''
    o = f'{tmp}/{i:02d}.mp4'
    subprocess.run([FF, '-v', 'error', '-y', '-ss', str(st), '-t', str(ln), '-i', p, '-filter_complex',
                    vf + f"[vo];[0:a]volume={s.get('volume',1.0)},aresample=44100[ao]", '-map', '[vo]', '-map', '[ao]',
                    '-r', '30', '-ar', '44100', '-ac', '2', '-c:v', 'libx264', '-crf', '24', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '128k', o], check=True)
    parts.append(o)
open(f'{tmp}/l.txt', 'w').write(''.join(f"file '{x}'\n" for x in parts))
subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{tmp}/l.txt', '-c:v', 'libx264', '-crf', '24', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out], check=True)
print(out)
