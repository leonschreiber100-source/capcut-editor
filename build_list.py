"""Baut ein CapCut-Listenvideo als Kopie eines fertigen Projekts (Intro, Musik, Größen bleiben).
Aufruf: python3 build_list.py spec.json
spec: {"src": "Games Entwicklungszeit", "dst": "...", "footage": "<ordner>", "title": "...", "sub": "...",
       "entries": [["Datei ohne .mp4", startSek, "Name", "Wert"], ... genau 7]}
"""
import json, os, sys, uuid, subprocess, copy, time, shutil, glob

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
FR = 1_000_000 / 30
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
TARGET_H = 1080 * 2.8860799873546985 * 818 / 1920  # angezeigte Höhe des ersten Intro-Clips (~1328 px)


def probe(p):
    out = subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-select_streams', 'v:0',
                                   '-show_entries', 'stream=width,height:format=duration', '-of', 'json', p])
    j = json.loads(out)
    return j['streams'][0]['width'], j['streams'][0]['height'], int(float(j['format']['duration']) * 1e6)


# Intro-Clips mit eingebranntem schwarzem Rand: Dateiname -> (oben, unten) als Anteil der Höhe
INTRO_CROP = {'YTDown.com_YouTube_Red-Dead-Redemption-Official-Switch-and-_Media_iQKkEPESuBw_001_1080p.mp4': (0.1, 0.9)}
INTRO_DIR = os.path.expanduser('~/Movies/TikTok-Footage/Intro-Games')
MUSIC = os.path.expanduser('~/Movies/TikTok-Footage/Games-Hintergrundmusik/Imogen-Heap-Headlock.mp4')  # yt roPiy2JydwA, 480p
PART_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'part_counter.json')


def next_part():
    """Blauer Text am Anfang: reihum Part 1 -> Part 2 -> Part 3 -> Part 1 ..."""
    try:
        last = json.load(open(PART_FILE))['last']
    except Exception:
        last = 0
    n = last % 3 + 1
    json.dump({'last': n}, open(PART_FILE, 'w'))
    return 'Part %d' % n


def set_text(mat, text):
    c = json.loads(mat['content'])
    c['text'] = text
    n = len(text.encode('utf-16-le')) // 2
    for st in c['styles']:
        st['range'] = [0, n]
    mat['content'] = json.dumps(c, ensure_ascii=False)


PX_K = 0.0559   # kalibriert 24.11.2026: Breite in Canvas-px = PX_K * PIL-Breite@100pt * size * clip-scale
MAX_W = 900     # Texte nie breiter als ~83 % von 1080 px (Nutzerwunsch: Texte müssen immer gut ins Bild passen)


def fit_text(seg, mat):
    """Verkleinert den Text-Clip, falls die längste Zeile breiter als MAX_W würde."""
    try:
        from PIL import ImageFont
    except ImportError:
        print('WARNUNG: Pillow fehlt, Textbreite nicht geprüft')
        return
    c = json.loads(mat['content'])
    st = c['styles'][0]
    path = st.get('font', {}).get('path')
    if not path or not os.path.exists(path):
        print('WARNUNG: Schrift fehlt, Textbreite nicht geprüft:', c['text'])
        return
    f = ImageFont.truetype(path, 100)
    size = st.get('size', mat.get('font_size', 14))
    sc = seg['clip']['scale']['x']
    w = max(f.getlength(line) for line in c['text'].split('\n')) * PX_K * size * sc
    if w > MAX_W:
        ns = sc * MAX_W / w
        seg['clip']['scale'] = {'x': ns, 'y': ns}
        print('Text verkleinert: %r  %.0f px -> %d px (scale %.3f -> %.3f)' % (c['text'], w, MAX_W, sc, ns))


def main(spec):
    src, dst = os.path.join(ROOT, spec['src']), os.path.join(ROOT, spec['dst'])
    inplace = src == dst
    if inplace:  # im selben Projekt arbeiten: vorher Sicherung anlegen
        bk = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/%s_%s' % (spec['dst'], time.strftime('%Y%m%d-%H%M%S')))
        shutil.copytree(src, bk)
        print('Backup', bk)
    else:
        assert not os.path.exists(dst), 'Ziel existiert schon'
        shutil.copytree(src, dst)
    d = json.load(open(os.path.join(dst, 'draft_info.json')))
    keep_id = d['id']  # = Timeline-ID, NIE ändern
    m = d['materials']
    vids = {v['id']: v for v in m['videos']}
    texts = {t['id']: t for t in m['texts']}
    tracks = d['tracks']
    vsegs = sorted(tracks[0]['segments'], key=lambda s: s['target_timerange']['start'])
    entries = spec['entries']
    assert len(vsegs) in (13, 8) and len(entries) == 7
    hook = spec.get('hook')
    assert hook or len(vsegs) == 13, 'Projekt hat keine Intro-Montage mehr -> Spec braucht "hook"'
    for seg in vsegs[:6] if len(vsegs) == 13 else []:  # Intro: nur Zuschnitt/Größe vereinheitlichen
        mat = vids[seg['material_id']]
        safe = os.path.join(INTRO_DIR, os.path.basename(mat['path']))
        if os.path.exists(safe):  # Downloads wird aufgeräumt -> dauerhafte Kopie nutzen
            mat['path'] = safe
        y0, y1 = INTRO_CROP.get(os.path.basename(mat['path']), (0.0, 1.0))
        mat['crop'] = dict(FULL, upper_left_y=y0, upper_right_y=y0, lower_left_y=y1, lower_right_y=y1)
        mat['crop_scale'] = 1.0
        sc = TARGET_H * mat['width'] / (1080 * mat['height'] * (y1 - y0))  # sichtbarer Inhalt gleich hoch
        seg['clip']['scale'] = {'x': sc, 'y': sc}
    t1 = sorted(tracks[1]['segments'], key=lambda s: s['target_timerange']['start'])
    t2 = sorted(tracks[2]['segments'], key=lambda s: s['target_timerange']['start'])
    if hook:  # Nutzer 01.12.2026: KEINE Intro-Montage mehr – nur der eigene Hook, dann direkt Eintrag 1
        hp, hs = os.path.expanduser(hook[0]), float(hook[1])
        H = int(float(spec.get('hook_len', 2.4)) * 1e6)
        if len(vsegs) == 13:  # Montage (Clips 2-6 des Intros) entfernen
            drop = {id(s) for s in vsegs[1:6]}
            tracks[0]['segments'] = [s for s in tracks[0]['segments'] if id(s) not in drop]
            vsegs = [vsegs[0]] + vsegs[6:]
        esegs = vsegs[1:]
        total = d['duration']
        old = [s['target_timerange']['duration'] for s in esegs]
        f = (total - H) / sum(old)
        start = H
        for i, seg in enumerate(esegs):  # Einträge proportional auf (Gesamt - Hook) verteilen, lückenlos
            ln = (total - start) if i == len(esegs) - 1 else int(old[i] * f)
            for s in (seg, t1[i + 1], t2[i + 1]):
                s['target_timerange'] = {'start': start, 'duration': ln}
            seg['source_timerange']['duration'] = ln
            start += ln
        for s in (t1[0], t2[0]):  # Titel + Part nur über dem Hook
            s['target_timerange'] = {'start': 0, 'duration': H}
        w, h, dur = probe(hp)
        seg = vsegs[0]
        assert sum(1 for s in tracks[0]['segments'] if s['material_id'] == seg['material_id']) == 1
        mat = vids[seg['material_id']]
        mat.update(path=hp, material_name=os.path.basename(hp), width=w, height=h, duration=dur,
                   unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()),
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        assert hs * 1e6 + H <= dur, 'Hook zu kurz'
        seg['target_timerange'] = {'start': 0, 'duration': H}
        seg['source_timerange'] = {'start': int(hs * 1e6), 'duration': H}
        sc = hook[2] if len(hook) > 2 else (1.0 if h > w else TARGET_H * w / (1080 * h))
        seg['clip']['scale'] = {'x': sc, 'y': sc}
        seg['clip']['transform'] = {'x': hook[3] if len(hook) > 3 else 0.0, 'y': 0.0}
        seg['volume'] = 0.0
        print('Hook %s ab %.2f s, %.2f s lang, scale %.2f; Einträge ab %.2f s' % (os.path.basename(hp), hs, H / 1e6, sc, H / 1e6))
    for seg, (f, s, _, _) in zip(vsegs[-7:], entries):
        p = os.path.join(os.path.expanduser(spec['footage']), f + '.mp4')
        w, h, dur = probe(p)
        mat = vids[seg['material_id']]
        mat.update(path=p, material_name=os.path.basename(p), width=w, height=h, duration=dur,
                   unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()),
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        ln = seg['target_timerange']['duration']
        assert s * 1e6 + ln <= dur, (f, 'Clip zu kurz')
        seg['source_timerange'] = {'start': int(s * 1e6), 'duration': ln}
        sc = TARGET_H * w / (1080 * h)
        seg['clip']['scale'] = {'x': sc, 'y': sc}
        seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
    set_text(texts[t1[0]['material_id']], spec['title'])
    set_text(texts[t2[0]['material_id']], spec.get('sub') or next_part())
    for i, (_, _, name, val) in enumerate(entries):
        set_text(texts[t1[i + 1]['material_id']], name)
        set_text(texts[t2[i + 1]['material_id']], val)
    for seg in t1 + t2:  # alle Texte (Titel, Part, Namen, Werte) auf Bildbreite prüfen
        if seg['material_id'] in texts:
            fit_text(seg, texts[seg['material_id']])
    for mat in m['videos']:  # Hintergrundmusik (Headlock-Video) nie aus Downloads referenzieren
        if 'Headlock' in mat.get('path', '') and os.path.exists(MUSIC):
            mat['path'] = MUSIC
            mat['material_name'] = os.path.basename(MUSIC)
    if len(tracks) > 3 and tracks[3]['type'] == 'text':  # verirrter Text der Vorlage („aus Filmen/Serien“)
        tracks[3]['segments'] = []
    assert d['id'] == keep_id
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for base in [dst] + glob.glob(os.path.join(dst, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    if inplace:
        print('OK (im selben Projekt)', spec['dst'])
        return
    mp = os.path.join(dst, 'draft_meta_info.json')
    meta = json.load(open(mp))
    new_id = str(uuid.uuid4()).upper()
    now = int(time.time() * 1e6)
    meta.update(draft_id=new_id, draft_name=spec['dst'], draft_fold_path=dst, tm_draft_create=now, tm_draft_modified=now)
    json.dump(meta, open(mp, 'w'), ensure_ascii=False, separators=(',', ':'))
    rp = os.path.join(ROOT, 'root_meta_info.json')
    root = json.load(open(rp))
    entry = copy.deepcopy([x for x in root['all_draft_store'] if x['draft_name'] == spec['src']][0])
    entry.update(draft_id=new_id, draft_name=spec['dst'], draft_fold_path=dst,
                 draft_json_file=os.path.join(dst, 'draft_info.json'),
                 draft_cover=os.path.join(dst, 'draft_cover.jpg'), tm_draft_create=now, tm_draft_modified=now)
    root['all_draft_store'].insert(0, entry)
    if isinstance(root.get('draft_ids'), int):
        root['draft_ids'] += 1
    json.dump(root, open(rp, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('OK', spec['dst'], new_id)


main(json.load(open(sys.argv[1])))
