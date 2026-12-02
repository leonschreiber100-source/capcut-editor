#!/usr/bin/env python3
"""Szenenwechsel-Regel für Film-Listen (Nutzer 24.11.2026):
Hook: KEIN Schnitt. Einträge: kein Schnitt am Anfang (erste 2,0 s) oder ganz am Ende (letzte 1,0 s),
höchstens 1 Schnitt (in der Mitte), am besten keiner.
Aufruf: scene_check.py spec.json [--hook-len 3.6] [--total 60]   → Exit 1 bei Verstoß.
Auch einzeln: scene_check.py --file clip.mp4 START LAENGE"""
import sys, json, os, re, subprocess
FF = os.path.expanduser('~/bin/ffmpeg')
THR = 5.0
HEAD, TAIL = 2.0, 1.0

def cuts(path, start, length):
    out = subprocess.run([FF, '-hide_banner', '-ss', str(start), '-t', str(length), '-i', path,
                          '-vf', f'scdet=threshold={THR}:sc_pass=1', '-an', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    return [round(float(t), 2) for t in re.findall(r'lavfi\.scd\.time: ([0-9.]+)', out)]

def check_entry(name, path, start, length, hook=False):
    c = cuts(path, start, length)
    bad = []
    if hook and c:
        bad.append('Schnitt im Hook')
    if not hook:
        if any(t < HEAD for t in c): bad.append(f'Schnitt in den ersten {HEAD:.0f} s')
        if any(t > length - TAIL for t in c): bad.append(f'Schnitt in der letzten {TAIL:.0f} s')
        if len(c) > 1: bad.append(f'{len(c)} Schnitte (max. 1)')
    print(f"{'FEHLER' if bad else 'ok    '} {name:14s} Start {start:7.2f} Länge {length:4.1f}  Schnitte bei {c}  {'; '.join(bad)}")
    return not bad

def main():
    a = sys.argv[1:]
    if a and a[0] == '--list':   # --list clip.mp4 START LAENGE → alle Schnittzeiten (Quellzeit)
        st = float(a[2]); print(' '.join(str(round(st + t, 2)) for t in cuts(a[1], st, float(a[3])))); return
    if a and a[0] == '--find':   # --find clip.mp4 VON BIS [LAENGE] → regelkonforme Startzeiten
        fr, to = float(a[2]), float(a[3]); L = float(a[4]) if len(a) > 4 else 9.4
        cs = [fr + t for t in cuts(a[1], fr, to - fr + L)]
        res = []; st = fr
        while st <= to:
            c = [t - st for t in cs if st < t < st + L]
            if len(c) <= 1 and all(HEAD <= t <= L - TAIL for t in c):
                res.append((round(st, 1), [round(x, 1) for x in c]))
            st += 0.1
        # zu Bereichen zusammenfassen
        out = []; 
        for st, c in res:
            if out and abs(out[-1][1] - st) < 0.15 and len(out[-1][2]) == len(c): out[-1][1] = st
            else: out.append([st, st, c])
        for a0, a1, c in out: print(f"Start {a0}–{a1}  Schnitte {len(c)} (rel. {c[0] if c else '-'})")
        return
    if a and a[0] == '--file':
        ok = check_entry(os.path.basename(a[1]), a[1], float(a[2]), float(a[3]), hook=('--hook' in a))
        sys.exit(0 if ok else 1)
    spec = json.load(open(a[0]))
    hook_len = float(a[a.index('--hook-len') + 1]) if '--hook-len' in a else 3.6
    total = float(a[a.index('--total') + 1]) if '--total' in a else float(spec.get('total', 60))
    foot = os.path.expanduser(spec['footage'])
    ok = True
    if spec.get('hook'):
        hp, hs = os.path.expanduser(spec['hook'][0]), spec['hook'][1]
        ok &= check_entry('HOOK', hp, hs, hook_len, hook=True)
    n = len(spec['entries']); ln = (total - hook_len) / n
    for e in spec['entries']:
        p = os.path.join(foot, e[0] + '.mp4')
        ok &= check_entry(e[0], p, e[1], ln)
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
