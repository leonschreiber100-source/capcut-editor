"""Film-Listenvideo im Stil des CapCut-Projekts „Filme“ (Intro American Psycho 3,6 s, Titel in 3 Zeilen:
weiß / ROT / weiß, darunter Einträge mit Name + Wert, Clip-Ton bleibt, keine Musik). Gebaut wird IM
Zielprojekt (Standard „Filme Laengste“), keine neue Kopie. Vorlage „Filme“ selbst wird nie verändert.
Aufruf: python3 build_filme.py spec.json [zielordner]
spec: {"project": "Filme Laengste", "footage": "<ordner>",
       "title": ["Die längsten", "Filme", "aller Zeiten"],      # Zeile 2 = rot
       "entries": [["Datei ohne .mp4", startSek, "Name", "Wert"], ...]}   # Wert mit \n = zweizeilig
optional: "total": 52 (Länge in s, Standard 60), "follow_at": Sek. (optional; Standard/Pflicht: 30–45 % der Länge, möglichst 45 %, ganz in EINEM Eintrag – wird sonst automatisch gesetzt),
          "show_values": true (Wert-Spur sichtbar, in „Filme“ sonst ausgeblendet), "name_y" 0.67,
          "value_y" 0.568, "value_size" 9 (Name direkt über Wert, Block knapp über dem Clip) (vorher mit mock prüfen: Name/Wert dürfen sich nicht überlappen)
CapCut vorher zur Startseite. Alter Stand -> draft_info.prev-<zeit>.json im Zielordner.
"""
import json, os, sys, uuid, subprocess, copy, time, glob, shutil, re

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
TEMPLATE = os.path.join(ROOT, 'Filme', 'draft_info.json')
INTRO_DIR = os.path.expanduser('~/Movies/TikTok-Footage/Filme-Intro')
FR = 1_000_000 / 30
END = 60_000_000
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
TARGET_H = 1017.0          # Clip-Höhe in px (Nutzer hat Clip 1 am 19.11.2026 selbst so gesetzt: Skalierung 1.674 bei 16:9)
CLIP_Y = -0.0953           # Clip unter der Mitte, mit Abstand zu Name+Wert darüber (Nutzer 19.11.2026)
NAME_Y1, NAME_Y2 = 0.625, 0.69
HOOK_H = 1120.0            # Hook: ~10 % größer als die Clips (1017), nicht riesig (Nutzer 30.11.2026; vorher 1280 = zu groß)


def probe(p):
    out = subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-select_streams', 'v:0',
                                   '-show_entries', 'stream=width,height:format=duration', '-of', 'json', p])
    j = json.loads(out)
    return j['streams'][0]['width'], j['streams'][0]['height'], int(float(j['format']['duration']) * 1e6)


LIT = bytes(1 if v > 18 else 0 for v in range(256))


def active_rows(p, start, dur):
    """Bildbereich ohne schwarze Balken oben/unten im benutzten Abschnitt -> (y0, hoehe) in Quellpixeln.
    Zeilenhelligkeit (Maximum über 6 Frames), längster zusammenhängender heller Block. Logos/Wasserzeichen
    im Balken (z. B. Movieclips) liegen abgesetzt darunter und zählen so nicht zum Bild (Nutzer 19.11.2026).
    Zeile zählt nur als Bild, wenn ein großer Teil ihrer Pixel nicht schwarz ist – Text/Copyright im Balken
    (z. B. „© 2010 Paramount“) füllt nur wenige Prozent und wird mit abgeschnitten (Nutzer 20.11.2026)."""
    ff = os.path.expanduser('~/bin/ffmpeg')
    w, h, _ = probe(p)
    mx = [0.0] * h
    for k in range(6):
        t = start + dur * (k + 0.5) / 6
        raw = subprocess.run([ff, '-v', 'error', '-ss', str(t), '-i', p, '-frames:v', '1', '-vf', 'format=gray',
                              '-f', 'rawvideo', '-'], capture_output=True).stdout
        if len(raw) < w * h:
            continue
        for y in range(h):
            row = raw[y * w:(y + 1) * w]
            mx[y] = max(mx[y], sum(row.translate(LIT)) / w)   # Anteil nicht-schwarzer Pixel
    lit = [v > 0.3 for v in mx]
    runs, y = [], 0
    while y < h:
        if lit[y]:
            y1 = y
            while y < h and (lit[y] or any(lit[y:y + 12])):   # Lücken < 12 Zeilen überbrücken
                y += 1
            runs.append((y1, y - y1))
        y += 1
    if not runs:
        return None
    return max(runs, key=lambda r: r[1])


def clean_window(p, start, dur):
    """Schwarze Balken samt Text darin (Copyright, Logos) wirklich schwarz machen: Ausschnitt start..start+dur
    als eigene Datei mit schwarzen Flächen über/unter dem Bild (Nutzer 20.11.2026). Gibt (pfad, start) zurück."""
    w, h, _ = probe(p)
    box = active_rows(p, start, dur)
    if not box or box[1] > h * 0.97:
        return p, start
    y0, a = box
    out_dir = os.path.join(os.path.dirname(p), 'clean'); os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'{os.path.splitext(os.path.basename(p))[0]}_{start:g}.mp4')
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(p):
        # drawbox mit h=0 füllt das GANZE Bild (ffmpeg: 0 = Eingabehöhe) -> leere Balken weglassen (Film 36 schwarz, 25.11.2026)
        boxes = [f'drawbox=x=0:y=0:w=iw:h={y0}:color=black:t=fill'] if y0 > 0 else []
        if h - y0 - a > 0: boxes.append(f'drawbox=x=0:y={y0 + a}:w=iw:h={h - y0 - a}:color=black:t=fill')
        vf = ','.join(boxes) or 'null'
        subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-v', 'error', '-y', '-ss', str(start), '-t', str(dur + 0.5),
                        '-i', p, '-vf', vf, '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-c:a', 'aac', '-b:a', '256k', out], check=True)
    return out, 0.0


def fit(p, start, dur, w, h, target_h):
    """Skalierung + y-Versatz, damit das eigentliche Bild (ohne Balken) genau target_h px hoch ist."""
    box = active_rows(p, start, dur)
    y0, a = (0, h) if not box or box[1] > h * 0.97 else box
    sc = target_h * w / (1080 * a)
    shown = 1080 * sc / w                      # Bildschirm-px pro Quellpixel
    dy = ((y0 + a / 2) - h / 2) * shown        # Bildmitte unter Rahmenmitte -> nach oben schieben
    return sc, dy / 960, a


FOLLOW = os.path.expanduser('~/Movies/TikTok-Footage/Filme-Follow/follow.mov')   # make_follow.py
FOLLOW_DUR = 3.8


def burn_follow(p, start, dur, at):
    """„Folge mir für mehr“-Animation (Nutzer 25.11.2026, zwischen Sek. 40 und 45) in den Clipausschnitt einbrennen:
    at = Sekunden ab Clipbeginn. Karte unten im sichtbaren Bild, im TikTok-Frame (~777 px breit, 60 px links der Mitte, Unterkante y≈1430)."""
    w, h, _ = probe(p)
    box = active_rows(p, start, dur)
    y0, a = (0, h) if not box or box[1] > h * 0.97 else box
    shown = TARGET_H / a                       # Bildschirm-px pro Quellpixel
    # Nutzer 30.11.2026: Karte muss in den TikTok-Frame passen (Safe Zone ca. x 60–940, y 130–1450 bei 1080x1920).
    # Clip liegt auf dem Bildschirm bei y 543–1560 (TARGET_H 1017, CLIP_Y). Sichtbare Karte ~777 px breit,
    # Unterkante bei Bildschirm-y ≈ 1430, Mitte 60 px links (weg von der Like-Leiste rechts).
    ow = int(960 * 0.855 / shown) // 2 * 2
    oh = int(400 * ow / 960) // 2 * 2
    oy = int(y0 + (887 - 395 * 0.855) / shown)
    ox = int(60 / shown)
    out_dir = os.path.join(os.path.dirname(p), 'follow'); os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'{os.path.splitext(os.path.basename(p))[0]}_{start:g}.mp4')
    fc = (f'[1:v]scale={ow}:{oh},setpts=PTS+{at:.3f}/TB[f];'
          f'[0:v][f]overlay=x=(W-w)/2-{ox}:y={oy}:eof_action=pass:format=auto,format=yuv420p[v]')
    subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-v', 'error', '-y', '-ss', str(start), '-t', str(dur + 0.5), '-i', p,
                    '-i', FOLLOW, '-filter_complex', fc, '-map', '[v]', '-map', '0:a?', '-c:v', 'libx264', '-crf', '14',
                    '-preset', 'fast', '-c:a', 'aac', '-b:a', '256k', out], check=True)
    return out, 0.0


def window_lufs(p, start, dur):
    """Integrierte Lautheit (LUFS) des tatsächlich benutzten Abschnitts."""
    r = subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-nostats', '-ss', str(start), '-t', str(dur), '-i', p,
                        '-vn', '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[0-9.]+) LUFS', r.stderr)
    v = float(m[-1]) if m else -70.0
    return v if v > -60 else None


NAME_SIZE, VAL_SIZE = 12, 10


def uniform(mat, size, wide=False):
    """Gleiche Schriftgröße für alle Einträge; wide = kein automatischer Zeilenumbruch (nur \\n bricht)."""
    c = json.loads(mat['content'])
    for st in c['styles']:
        st['size'] = size
    mat['content'] = json.dumps(c, ensure_ascii=False)
    mat['font_size'] = float(size)
    if wide:
        mat['line_max_width'] = 1.0
        mat['fixed_width'] = -1.0


def set_text(mat, text):
    c = json.loads(mat['content'])
    c['text'] = text
    n = len(text.encode('utf-16-le')) // 2
    for st in c['styles']:
        st['range'] = [0, n]
    mat['content'] = json.dumps(c, ensure_ascii=False)


def find_mat(m, mid):
    for k, lst in m.items():
        if isinstance(lst, list):
            for x in lst:
                if isinstance(x, dict) and x.get('id') == mid:
                    return k, x
    return None, None


def clone_seg(d, seg):
    m = d['materials']
    s = copy.deepcopy(seg)
    s['id'] = str(uuid.uuid4()).upper()
    k, mat = find_mat(m, seg['material_id'])
    nm = copy.deepcopy(mat); nm['id'] = str(uuid.uuid4()).upper(); m[k].append(nm)
    s['material_id'] = nm['id']
    refs = []
    for r in seg.get('extra_material_refs', []):
        k, mat = find_mat(m, r)
        if mat is None:
            refs.append(r); continue
        nm = copy.deepcopy(mat); nm['id'] = str(uuid.uuid4()).upper(); m[k].append(nm)
        refs.append(nm['id'])
    s['extra_material_refs'] = refs
    return s


def main(spec, dst=None):
    dst = dst or os.path.join(ROOT, spec.get('project', 'Filme Laengste'))
    cur_p = os.path.join(dst, 'draft_info.json')
    cur = json.load(open(cur_p))
    keep_id = cur['id']
    open(os.path.join(dst, time.strftime('draft_info.prev-%Y%m%d-%H%M%S.json')), 'w').write(json.dumps(cur, ensure_ascii=False))
    d = json.load(open(TEMPLATE))
    d['id'] = keep_id                         # Timeline-ID des Zielprojekts behalten
    key = lambda s: s['target_timerange']['start']
    for t in d['tracks']:
        t['segments'].sort(key=key)
    v, names, l2, l3, vals = (t['segments'] for t in d['tracks'][:5])
    entries = spec['entries']; n = len(entries)
    have = len(v) - 1
    while have < n:
        v.append(clone_seg(d, v[-1])); names.append(clone_seg(d, names[-1])); vals.append(clone_seg(d, vals[-1])); have += 1
    while have > n:
        v.pop(); names.pop(); vals.pop(); have -= 1
    vids = {x['id']: x for x in d['materials']['videos']}
    texts = {x['id']: x for x in d['materials']['texts']}
    # Intro-Datei aus Downloads in festen Ordner kopieren
    im = vids[v[0]['material_id']]
    os.makedirs(INTRO_DIR, exist_ok=True)
    ip = os.path.join(INTRO_DIR, 'AmericanPsycho_Sigma.mp4')
    if not os.path.exists(ip) and os.path.exists(im['path']):
        shutil.copy2(im['path'], ip)
    im['path'] = ip
    if spec.get('hook'):  # Hook IMMER pro Video wechseln: ["pfad.mp4", startSek]
        hp, hs = os.path.expanduser(spec['hook'][0]), spec['hook'][1]
        hx = spec['hook'][2] if len(spec['hook']) > 2 else 0.0  # x-Versatz, um das Gesicht zu mittig zu setzen
        w, h, dur = probe(hp)
        im.update(path=hp, material_name=os.path.basename(hp), width=w, height=h, duration=dur,
                  unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()),
                  crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        ln = v[0]['target_timerange']['duration']
        assert hs * 1e6 + ln <= dur, 'Hook zu kurz'
        v[0]['source_timerange'] = {'start': int(hs * 1e6), 'duration': ln}
        sc, oy, a = fit(hp, hs, ln / 1e6, w, h, HOOK_H)
        v[0]['clip']['scale'] = {'x': sc, 'y': sc}
        v[0]['clip']['transform'] = {'x': hx, 'y': oy}
        print('Hook', os.path.basename(hp), 'Bildhöhe', a, 'von', h)
        v[0]['volume'] = 1.0
    END = int(spec.get('total', 60) * 1e6)    # Länge frei wählbar (Nutzer 25.11.2026: muss nicht 60 s sein)
    start0 = v[0]['target_timerange']['duration']
    span = END - start0
    bounds = [start0 + int(round(i * span / n / FR) * FR) for i in range(n)] + [END]
    # Folge-Animation immer bei 30–45 % der Videolänge, möglichst 45 % (Nutzer 26.11.2026); ganz in EINEM Eintrag
    lo, hi = 0.30 * END / 1e6, 0.45 * END / 1e6
    fa0 = spec.get('follow_at')
    if fa0 is None or not (lo <= fa0 <= hi):
        fa_best = None
        for k in range(n):
            a, b = bounds[k] / 1e6, bounds[k + 1] / 1e6 - FOLLOW_DUR   # gültige Starts in Eintrag k
            x0, x1 = max(a, lo), min(b, hi)
            if x0 <= x1 and (fa_best is None or x1 > fa_best): fa_best = x1
        assert fa_best is not None, 'keine Stelle für die Folge-Animation bei 30–45 % gefunden'
        if fa0 is not None: print('follow_at', fa0, 'liegt nicht bei 30–45 % -> ersetzt')
        spec['follow_at'] = round(fa_best - 0.05, 2) if fa_best - 0.05 >= lo else round(fa_best, 2)
    print('Folge-Animation bei', spec['follow_at'], 's =', round(100 * spec['follow_at'] * 1e6 / END), '% der Länge')
    foot = os.path.expanduser(spec['footage'])
    for i, (f, s, name, val) in enumerate(entries):
        st, ln = bounds[i], bounds[i + 1] - bounds[i]
        for seg in (v[1 + i], names[1 + i], vals[i]):
            seg['target_timerange'] = {'start': st, 'duration': ln}
        seg = v[1 + i]
        p = os.path.join(foot, f + '.mp4')
        p, s = clean_window(p, s, ln / 1e6)   # Balken + Balkentext schwarz
        fa = spec.get('follow_at')
        if fa is not None and st <= fa * 1e6 and fa * 1e6 + FOLLOW_DUR * 1e6 <= st + ln:
            p, s = burn_follow(p, s, ln / 1e6, fa - st / 1e6)
            print(f, 'Folge-Animation ab', fa, 's')
        w, h, dur = probe(p)
        assert s * 1e6 + ln <= dur, (f, 'Clip zu kurz')
        mat = vids[seg['material_id']]
        mat.update(path=p, material_name=os.path.basename(p), width=w, height=h, duration=dur,
                   unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()),
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        seg['source_timerange'] = {'start': int(s * 1e6), 'duration': ln}
        sc, oy, a = fit(p, s, ln / 1e6, w, h, spec.get('clip_h', TARGET_H))   # Balken -> größer skalieren, gleiche Bildgröße
        seg['clip']['scale'] = {'x': sc, 'y': sc}
        seg['clip']['transform'] = {'x': 0.0, 'y': spec.get('clip_y', CLIP_Y) + oy}
        print(f, 'Bildhöhe', a, 'von', h, 'Skalierung', round(sc, 3))
        seg['volume'] = 1.0
        set_text(texts[names[1 + i]['material_id']], name)
        assert '\n' not in name, 'Namen einzeilig halten (alle Titel gleiche Position)'
        # Name/Wert überall exakt wie beim ersten Eintrag (Größe + Position)
        names[1 + i]['clip']['scale'] = dict(names[1]['clip']['scale'])
        names[1 + i]['clip']['transform'] = {'x': 0.0, 'y': spec.get('name_y', NAME_Y1)}
        vals[i]['clip']['scale'] = dict(vals[0]['clip']['scale'])
        vals[i]['clip']['transform'] = dict(vals[0]['clip']['transform'])
        set_text(texts[vals[i]['material_id']], val)
        # Schriftgröße überall wie Eintrag 1 (Vorlage hat je Eintrag andere Größen 10–13)
        uniform(texts[names[1 + i]['material_id']], NAME_SIZE)
        uniform(texts[vals[i]['material_id']], spec.get('value_size', VAL_SIZE), wide=True)
        if spec.get('show_values'):
            vals[i]['clip']['scale'] = {'x': 1.0, 'y': 1.0}
            vals[i]['clip']['transform'] = {'x': 0.0, 'y': spec.get('value_y', 0.568)}
    if spec.get('show_values'):
        # In der Vorlage „Filme“ ist die Wert-Spur ausgeblendet (attribute 2) -> einblenden
        d['tracks'][4]['attribute'] = 0
    # Lautstärke: jeder Clip (auch Hook) so laut wie der erste Clip nach dem Hook (Nutzer 19.11.2026)
    segs = [(v[0], vids[v[0]['material_id']]['path'])] + [(v[1 + i], vids[v[1 + i]['material_id']]['path']) for i in range(n)]
    louds = [window_lufs(pth, sg['source_timerange']['start'] / 1e6, sg['source_timerange']['duration'] / 1e6) for sg, pth in segs]
    ref = louds[1]
    rv = spec.get('ref_volume', 1.0)  # Volumen, das der Nutzer beim ersten Clip eingestellt hat
    for (sg, pth), L in zip(segs, louds):
        g = rv if ref is None or L is None else min(5.0, max(0.02, rv * 10 ** ((ref - L) / 20)))
        if sg is v[0] and spec.get('hook_mute'):  # Hook ohne Ton (Nutzer 24.11.2026)
            sg['volume'] = 0.0; sg['last_nonzero_volume'] = g
            print('Ton', os.path.basename(pth), 'Hook stumm'); continue
        sg['volume'] = sg['last_nonzero_volume'] = g
        print('Ton', os.path.basename(pth), L, 'LUFS -> Volumen', round(g, 2))
    t1, t2, t3 = spec['title']
    set_text(texts[names[0]['material_id']], t1)
    set_text(texts[l2[0]['material_id']], t2)
    set_text(texts[l3[0]['material_id']], t3)
    if spec.get('follow_at') is not None:
        assert any(b <= spec['follow_at'] * 1e6 and spec['follow_at'] * 1e6 + FOLLOW_DUR * 1e6 <= bounds[k + 1]
                   for k, b in enumerate(bounds[:-1])), 'follow_at muss ganz in einem Eintrag liegen (Zeitpunkt anpassen)'
    d['duration'] = END
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for base in [dst] + glob.glob(os.path.join(dst, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    print('OK', dst, n, 'Einträge, je', round(span / n / 1e6, 2), 's')


if __name__ == '__main__':
    main(json.load(open(sys.argv[1])), sys.argv[2] if len(sys.argv) > 2 else None)
