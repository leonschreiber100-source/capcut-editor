#!/usr/bin/env python3
"""Deutsche Transkription von Abschnitten: tr_de.py datei.mp4:start:ende [...] (mlx_whisper small)."""
import sys, subprocess, tempfile, os, mlx_whisper
for arg in sys.argv[1:]:
    p, s, e = arg.rsplit(':', 2); s, e = float(s), float(e)
    w = tempfile.mktemp(suffix='.wav')
    subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-v', 'error', '-y', '-ss', str(s), '-t', str(e - s), '-i', p, '-ac', '1', '-ar', '16000', w], check=True)
    r = mlx_whisper.transcribe(w, path_or_hf_repo='mlx-community/whisper-small-mlx', language='de', condition_on_previous_text=False)
    print('==', os.path.basename(p))
    seen = set()
    for g in r['segments']:
        t = g['text'].strip()
        if t and t not in seen:
            seen.add(t); print(f"{s+g['start']:7.1f}-{s+g['end']:7.1f} {t[:160]}")
    os.remove(w)
