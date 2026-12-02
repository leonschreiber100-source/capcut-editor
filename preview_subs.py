#!/usr/bin/env python3
"""Brennt die Untertitel eines CapCut-Projekts in eine Vorschau (für die Prüfung am Handy).

Aufruf: python3 preview_subs.py <projekt> <vorschau-grob.mp4> <ausgabe.mp4>
Liest die Textspur aus draft_info.json (Zeiten in µs), schreibt eine ASS-Datei im Stil der Vorlage
(weiß, schwarze Kontur, mittig, Schrift CapCut-System en.ttf = Metropolis) und brennt sie ein.
"""
import json, os, subprocess, sys, tempfile

proj, src, dst = sys.argv[1], os.path.expanduser(sys.argv[2]), os.path.expanduser(sys.argv[3])
FF = os.path.expanduser('~/bin/ffmpeg')
P = os.path.expanduser(f'~/Movies/CapCut/User Data/Projects/com.lveditor.draft/{proj}/draft_info.json')
d = json.load(open(P))
texts = {t['id']: json.loads(t['content'])['text'] for t in d['materials']['texts']}


def ts(us):
    s = us / 1e6
    return '%d:%02d:%05.2f' % (s // 3600, s % 3600 // 60, s % 60)


ev = []
for tr in d['tracks']:
    if tr['type'] != 'text':
        continue
    for s in tr['segments']:
        t = texts.get(s['material_id'])
        if not t:
            continue
        a = s['target_timerange']['start']; b = a + s['target_timerange']['duration']
        ev.append((a, b, t.replace('\n', '\\N')))
ev.sort()

ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 540
PlayResY: 960

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Metropolis,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,3,1,5,20,20,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ass += ''.join('Dialogue: 0,%s,%s,Default,,0,0,0,,%s\n' % (ts(a), ts(b), t) for a, b, t in ev)
tmp = tempfile.mkdtemp()
af = os.path.join(tmp, 'subs.ass')
open(af, 'w').write(ass)
fonts = '/Applications/CapCut.app/Contents/Resources/Font/SystemFont'
subprocess.run([FF, '-v', 'error', '-y', '-i', src, '-vf', f"subtitles={af}:fontsdir={fonts}",
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26', '-c:a', 'aac', '-b:a', '128k',
                '-movflags', '+faststart', dst], check=True)
print('Vorschau mit %d Untertiteln: %s' % (len(ev), dst))
