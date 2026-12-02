#!/usr/bin/env python3
"""Voice-Over gegen das Skript prüfen (Nutzer 26.11.2026: jedes Mal, vor dem Bauen).
Aufruf: python3 vo_check.py <ordner>   (nimmt <ordner>/voice_cut.wav + <ordner>/skript.txt)
Transkribiert mit whisper-large-v3 und listet jede Abweichung mit Zeitstempel sowie Pausen > 0,35 s.
Abweichungen anhören/prüfen; Verhaspler, verschluckte Wortanfänge, falsche Wörter -> Satz in VoiceStudio
neu erzeugen (2 Seeds), mit vo_check-Transkript prüfen, einsetzen und words_cut.json anpassen."""
import sys, re, difflib, mlx_whisper
d = sys.argv[1].rstrip('/')
r = mlx_whisper.transcribe(f'{d}/voice_cut.wav', language='de', path_or_hf_repo='mlx-community/whisper-large-v3-mlx', word_timestamps=True)
ws = [w for s in r['segments'] for w in s['words']]
norm = lambda t: re.sub(r'[^a-zäöüßáàâéèêíìîóòôúùûñç0-9 ]', ' ', t.lower().replace('-', ' ')).split()
a = norm(open(f'{d}/skript.txt').read()); flat, tm = [], []
for w in ws:
    for x in norm(w['word']): flat.append(x); tm.append(w['start'])
n = 0
for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, flat, autojunk=False).get_opcodes():
    if op != 'equal':
        n += 1; print(f"{op:8s} {' '.join(a[i1:i2])!r:40s} -> {' '.join(flat[j1:j2])!r:40s} @ {tm[j1] if j1 < len(tm) else -1:.2f}s")
for x, y in zip(ws, ws[1:]):
    if y['start'] - x['end'] > 0.35: n += 1; print(f"Pause {y['start'] - x['end']:.2f}s @ {x['end']:.2f}s")
print('OK – keine Abweichung' if n == 0 else f'{n} Stellen prüfen (Namen/Schreibweisen sind oft nur Whisper)')
