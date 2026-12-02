#!/usr/bin/env python3
"""Korrigiert Wortanfänge, die Whisper nach einer Pause zu spät setzt (v. a. Zahlen wie „2026“).
Aufruf: python3 fix_onsets.py <ordner>   (liest/schreibt words_cut.json, misst voice_cut.wav)
Liegt zwischen Ende des Vorworts und Start des Worts > 0,15 s, wird der Start auf das Ende der
ersten Stille (< -33 dB) in dieser Lücke gesetzt (bzw. auf das Vorwort-Ende, wenn keine Stille da ist)."""
import json, os, subprocess, sys
import numpy as np
D = sys.argv[1]; R = 16000; H = 160  # 10-ms-Fenster
a = np.frombuffer(subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-v', 'error', '-i', os.path.join(D, 'voice_cut.wav'),
                                  '-ac', '1', '-ar', str(R), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
db = 20 * np.log10(np.sqrt(np.array([np.mean(a[i:i + H] ** 2) for i in range(0, len(a) - H, H)])) + 1e-9)
P = os.path.join(D, 'words_cut.json'); W = json.load(open(P)); n = 0
for i in range(1, len(W)):
    pe, s = W[i - 1]['e'], W[i]['s']
    if s - pe <= 0.15:
        continue
    k0, k1 = int(pe * 100), int(s * 100)
    sil = [k for k in range(k0, k1) if db[k] < -33]
    if sil:  # Ende der ERSTEN Stille in der Lücke = Sprechbeginn (spätere kurze Dips liegen im Wort)
        k = sil[0]
        while k < k1 and db[k] < -33:
            k += 1
        on = max(pe, k / 100 - 0.05)  # 50 ms Vorlauf fuer weiche Anlaute
    else:
        on = pe
    if on < s - 0.05:
        print('%-22s %.2f -> %.2f' % (W[i]['w'].strip(), s, on)); W[i]['s'] = round(on, 3); n += 1
json.dump(W, open(P, 'w'), ensure_ascii=False)
print(n, 'Wortanfänge korrigiert')
