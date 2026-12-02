"""Baut ein neues Video im CapCut-Projekt „90er“ (Format @90erstories): Hook (KI-Kind) + 4 Serien + CTA.
Aufruf: python3 build_90er.py spec.json   (CapCut darf „90er“ dabei NICHT geöffnet haben)
spec: {"footage": "~/Movies/TikTok-Footage/<ordner>", "title": "Zeile1\\nZeile2",
       "hook": ["Hook.mp4", startSek, dauerSek, volumen],
       "target_lufs": -24,
       "entries": [["Datei.mp4", startSek, "Name - Jahr"], ... 2 bis 4]}
Layout wie Vorlage: Clip ~1082 px hoch (füllt die Breite), y -0.04, Text „Name - Jahr“ darüber.
Lautstärke: jeder Serien-Clip wird über das CapCut-Volumen auf target_lufs (gemessen im benutzten Abschnitt) gesetzt.
"""
import json, os, sys, uuid, subprocess, time, shutil, glob, re

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
PROJ = os.path.join(ROOT, '90er')
FR = 1_000_000 / 30
# Ganzes Bild (Hook, Clips, alle Texte) nach unten, damit es in den TikTok-Frame passt (Wunsch 24.11.2026).
# CapCut-y: negativ = unten, 1.0 = halbe Bildhöhe (0.07 ≈ 67 px). Pro Spec über "shift_y" änderbar.
SHIFT_Y = 0.07
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
TARGET_H = 1082.0
TOTAL = 60_000_000
BIN = os.path.expanduser('~/bin')
VORLAGE = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/90er-Vorlage-4er/draft_info.json')  # Stand mit 4 Einträgen


def fr(us):
    return int(round(us / FR) * FR)


def probe(p):
    j = json.loads(subprocess.check_output([f'{BIN}/ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                            '-show_entries', 'stream=width,height:format=duration', '-of', 'json', p]))
    return j['streams'][0]['width'], j['streams'][0]['height'], int(float(j['format']['duration']) * 1e6)


def lufs(p, s, d):
    out = subprocess.run([f'{BIN}/ffmpeg', '-nostats', '-ss', str(s), '-t', str(d), '-i', p, '-vn', '-af', 'ebur128',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', out)
    return float(m[-1])


def set_text(mat, text):
    c = json.loads(mat['content'])
    c['text'] = text
    n = len(text.encode('utf-16-le')) // 2
    for st in c['styles']:
        st['range'] = [0, n]
    mat['content'] = json.dumps(c, ensure_ascii=False)


def swap(mat, p):
    w, h, dur = probe(p)
    mat.update(path=p, material_name=os.path.basename(p), width=w, height=h, duration=dur,
               unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()))
    return w, h, dur


def main(spec):
    shift = float(spec.get('shift_y', SHIFT_Y))
    bk = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/90er_%s' % time.strftime('%Y%m%d-%H%M%S'))
    shutil.copytree(PROJ, bk)
    print('Backup', bk)
    d = json.load(open(os.path.join(PROJ, 'draft_info.json')))
    keep_id = d['id']
    if len([t for t in d['tracks'] if t['type'] == 'video'][0]['segments']) < len(spec['entries']) + 1:
        # letztes Video hatte weniger Einträge -> Struktur aus der 4er-Sicherung holen (gleiches Projekt, gleiche ID)
        d = json.load(open(VORLAGE))
        assert d['id'] == keep_id
    vids = {v['id']: v for v in d['materials']['videos']}
    texts = {t['id']: t for t in d['materials']['texts']}
    vt = [t for t in d['tracks'] if t['type'] == 'video'][0]
    tt = [t for t in d['tracks'] if t['type'] == 'text']
    vsegs = sorted(vt['segments'], key=lambda s: s['target_timerange']['start'])
    tsegs = sorted(tt[0]['segments'], key=lambda s: s['target_timerange']['start'])
    n = len(spec['entries'])
    assert len(vsegs) >= n + 1 and len(tsegs) >= n + 1 and 2 <= n <= 4, 'Vorlage braucht Hook + bis zu 4 Einträge'
    for s in vsegs[n + 1:]:  # weniger Einträge: überzählige Clips/Texte entfernen
        vt['segments'].remove(s)
    for s in tsegs[n + 1:]:
        tt[0]['segments'].remove(s)
    vsegs, tsegs = vsegs[:n + 1], tsegs[:n + 1]
    foot = os.path.expanduser(spec['footage'])
    target = spec.get('target_lufs', -24)

    # Hook: Zuschnitt/Größe/Position der Vorlage behalten, nur Datei + Länge
    hf, hs, hd, hv = spec['hook']
    hlen = fr(hd * 1e6)
    hp = os.path.join(foot, hf)
    if spec.get('hook_crop'):  # KI-Clips mit Seitenstreifen: nur das saubere Mittelbild behalten
        x0, y0, x1, y1 = spec['hook_crop']
        clean = hp[:-4] + '_clean.mp4'
        subprocess.run([f'{BIN}/ffmpeg', '-loglevel', 'error', '-y', '-i', hp, '-vf',
                        f'crop={x1-x0}:{y1-y0}:{x0}:{y0},scale=iw*2:ih*2:flags=lanczos', '-c:v', 'libx264',
                        '-crf', '14', '-preset', 'slow', '-c:a', 'copy', clean], check=True)
        hp = clean
    hmat = vids[vsegs[0]['material_id']]
    _, _, dur = swap(hmat, hp)
    if spec.get('hook_crop'):
        hmat.update(crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        vsegs[0]['clip']['scale'] = {'x': 1.0, 'y': 1.0}  # füllt genau die Breite
        vsegs[0]['clip']['transform'] = {'x': 0.0, 'y': spec.get('hook_y', -0.2) - shift}
    assert hs * 1e6 + hlen <= dur, 'Hook zu kurz'
    vsegs[0]['source_timerange'] = {'start': int(hs * 1e6), 'duration': hlen}
    vsegs[0]['target_timerange'] = {'start': 0, 'duration': hlen}
    # Hook wie die Clips auf target_lufs bringen (Nutzer 26.11.2026: Lautstärke überall gleich; vorher fest 1.0 → Hook ~10 dB zu laut)
    HL = lufs(hp, hs, hlen / 1e6)
    hv = min(1.0, 10 ** ((target + spec.get('hook_offset_lu', 0) - HL) / 20))
    vsegs[0]['volume'] = hv
    print(f'Hook                          {HL:.1f} LUFS -> vol {hv:.2f}')
    tsegs[0]['target_timerange'] = {'start': 0, 'duration': hlen}
    set_text(texts[tsegs[0]['material_id']], spec['title'])

    # Serien: Rest gleichmäßig aufteilen
    ln = fr((TOTAL - hlen) / n)
    t = hlen
    for i, (f, s, name) in enumerate(spec['entries']):
        seg, tseg = vsegs[i + 1], tsegs[i + 1]
        this = TOTAL - t if i == n - 1 else ln
        p = os.path.join(foot, f)
        mat = vids[seg['material_id']]
        w, h, dur = swap(mat, p)
        mat.update(crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        assert s * 1e6 + this <= dur, (f, 'Clip zu kurz')
        seg['source_timerange'] = {'start': int(s * 1e6), 'duration': this}
        seg['target_timerange'] = {'start': t, 'duration': this}
        tseg['target_timerange'] = {'start': t, 'duration': this}
        sc = TARGET_H * w / (1080 * h)
        seg['clip']['scale'] = {'x': sc, 'y': sc}
        seg['clip']['transform'] = {'x': 0.0, 'y': -0.04 - shift}
        L = lufs(p, s, this / 1e6)
        vol = min(1.0, 10 ** ((target - L) / 20))
        seg['volume'] = vol
        set_text(texts[tseg['material_id']], name)
        print(f'{name:28s} {t/1e6:6.2f}+{this/1e6:5.2f}s  src {s}s  {w}x{h} scale {sc:.3f}  {L:.1f} LUFS -> vol {vol:.2f}')
        t += this
    # Texte liegen absolut in der Vorlage: nur die Differenz zum schon angewendeten Versatz verschieben
    mark = os.path.join(PROJ, '.shift_y')
    done = float(open(mark).read()) if os.path.exists(mark) else 0.0
    if abs(shift - done) > 1e-6:
        if not spec.get('hook_crop'):  # Hook behält sonst die Vorlagen-Position
            vsegs[0]['clip']['transform']['y'] -= shift - done
        for tr in d['tracks']:
            if tr['type'] == 'text':
                for ts in tr['segments']:
                    ts['clip']['transform']['y'] -= shift - done
        open(mark, 'w').write(str(shift))
    print(f'Versatz nach unten: {shift}')
    d['duration'] = TOTAL
    assert d['id'] == keep_id
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for base in [PROJ] + glob.glob(os.path.join(PROJ, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    print('OK – Projekt 90er umgebaut')


main(json.load(open(os.path.expanduser(sys.argv[1]))))
