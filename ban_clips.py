#!/usr/bin/env python3
"""Sperrt Stellen aus dem letzten Bau (falsche Person, Text, dunkel) für den nächsten Bau.
Aufruf: python3 ban_clips.py <spec.json> <nr> [nr ...]   (nr = Index auf dem Kontaktbogen = Zeile in schnittliste.txt)
Sperrt je Stelle die Quelle von src-6 s bis src+12 s (Moderator-Einstellungen dauern meist länger)."""
import json, os, sys
sp = sys.argv[1]; s = json.load(open(sp)); F = os.path.expanduser(s['footage'])
L = [l.split() for l in open(F + '/schnittliste.txt')]
ban = s.setdefault('ban', {})
for n in map(int, sys.argv[2:]):
    l = L[n - 1]; f, src = l[1], float(l[3])
    ban.setdefault(f, []).append([round(src - 6, 2), round(src + 12, 2)]); print('gesperrt', n, f, src)
json.dump(s, open(sp, 'w'), ensure_ascii=False, indent=1)
