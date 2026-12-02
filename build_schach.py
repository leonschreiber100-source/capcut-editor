"""Schach-Bewertungs-Video (Stil @whocheckmate, deutsch) als CapCut-Projekt mit Ebenen.
Spur 1: base.mp4 (1080x1920, Szene + Unschärfe-Hintergrund, mit Ton)
Spur 2: overlay.mov (transparente Einblendungen aus HyperFrames: Titel, VS-Leiste, Balken, Symbole, Zug-Karten)
Text:   Untertitel aus words.json (max. 5 Wörter, bearbeitbar), Stil der Musik-Vorlage ohne Animation.
Projekt wird bei Bedarf als Ordnerkopie von "Musik(1)" angelegt (build_fotos.make_project).
Aufruf: python3 build_schach.py spec.json [--register]
spec: {"project": "Schach 1", ["narration": ".../narr_timeline.wav", "timeline": ".../timeline.json"], "template": "Musik(1)", "base": ".../base.mp4", "overlay": ".../overlay.mov",
       "words": ".../words.json", "sub_y": -0.53, "sub_size": 7}
"""
import json, os, sys, copy, time, glob, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_fotos as bf

US, nid, FULL = bf.US, bf.nid, bf.FULL


def probe(p):
    import subprocess
    out = subprocess.run([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height:format=duration', '-of', 'json', p], capture_output=True, text=True).stdout
    j = json.loads(out)
    s = j['streams'][0]
    return s['width'], s['height'], int(float(j['format']['duration']) * 1e6)


def groups(words, maxw=5, maxc=32):
    """Saubere Untertitel: Sätze (. ? !) bzw. Satzteile (,) zuerst, lange Stücke gleichmäßig auf <= 5 Wörter / ~32 Zeichen teilen."""
    toks = []
    for x in words:
        if toks and x['w'].startswith('-'):
            toks[-1]['w'] += x['w']; toks[-1]['e'] = x['e']
        else:
            toks.append(dict(x))
    sents, cur = [], []
    for i, w in enumerate(toks):
        cur.append(w)
        gap = toks[i + 1]['s'] - w['e'] if i + 1 < len(toks) else 9
        abbr = w['w'] in ('Mr.', 'Mrs.', 'Ms.', 'Dr.', 'Nr.', 'St.')
        if (w['w'][-1:] in '.?!,;:' and not abbr) or gap > 0.6:
            sents.append(cur); cur = []
    if cur: sents.append(cur)
    out = []
    for snt in sents:
        n = len(snt); chars = len(' '.join(x['w'] for x in snt))
        k = max(1, -(-n // maxw), -(-chars // maxc))
        size = -(-n // k)
        for j in range(0, n, size):
            out.append(snt[j:j + size])
    return out


def main(spec, register=False):
    # Wie bei den Musik-Videos: CapCut darf laufen, nur DIESES Projekt darf nicht geöffnet sein (Startseite).
    # Beenden ist nur für --register (neuer Eintrag in root_meta_info.json) nötig – das prüft make_project.
    if bf.capcut_running():
        print('Hinweis: CapCut läuft – das Projekt darf nicht geöffnet sein (CapCut auf der Startseite lassen).')
    proj = bf.make_project(spec, register)
    bk = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/%s_%s' % (spec['project'], time.strftime('%Y%m%d-%H%M%S')))
    shutil.copytree(proj, bk, ignore=shutil.ignore_patterns('Resources'))
    d = json.load(open(os.path.join(proj, 'draft_info.json')))
    keep_id = d['id']
    if len(next(t for t in d['tracks'] if t['type'] == 'video')['segments']) < 2:
        # schon einmal gebaut -> Vorlagen-Segmente fehlen; frisch aus der Vorlage nehmen, Projekt-ID behalten
        d = json.load(open(os.path.join(bf.ROOT, spec['template'], 'draft_info.json')))
        d['id'] = keep_id
    m = d['materials']
    where = {x['id']: (k, x) for k, l in m.items() if isinstance(l, list) for x in l if isinstance(x, dict) and 'id' in x}
    vt = next(t for t in d['tracks'] if t['type'] == 'video')
    tt = next(t for t in d['tracks'] if t['type'] == 'text')
    at = next(t for t in d['tracks'] if t['type'] == 'audio')
    vtpl = sorted(vt['segments'], key=lambda s: s['target_timerange']['start'])[1]
    ttpl = sorted(tt['segments'], key=lambda s: s['target_timerange']['start'])[1]

    def clone(tpl):
        seg = copy.deepcopy(tpl); seg['id'] = nid()
        refs = []
        for r in seg['extra_material_refs']:
            if r in where and where[r][0] not in ('material_animations', 'effects', 'video_effects'):
                k, x = where[r]; y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y); refs.append(y['id'])
        seg['extra_material_refs'] = refs
        k, x = where[seg['material_id']]
        y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y); seg['material_id'] = y['id']
        return seg, y

    def video_seg(path, vol, render_index):
        w, h, dur = probe(path)
        seg, mat = clone(vtpl)
        mat.update(path=path, material_name=os.path.basename(path), width=w, height=h, duration=dur,
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        if 'local_material_id' in mat: mat['local_material_id'] = str(bf.uuid.uuid4())
        seg['source_timerange'] = {'start': 0, 'duration': dur}
        seg['target_timerange'] = {'start': 0, 'duration': dur}
        seg['clip']['scale'] = {'x': 1.0, 'y': 1.0}
        seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
        seg['volume'] = vol
        if vol: seg['last_nonzero_volume'] = vol
        seg['render_index'] = render_index
        seg['track_render_index'] = render_index
        return seg, dur

    base_seg, total = video_seg(os.path.expanduser(spec['base']), 1.0, 0)
    vt['segments'] = [base_seg]
    hk = spec.get('hook')  # Hook als eigener CapCut-Clip: Szene vergrößert (scale/x/y wie CapCut-Transform), danach normal
    if hk:
        he = US(hk['end'])
        hook_seg, _ = video_seg(os.path.expanduser(spec['base']), 1.0, 0)
        hook_seg['source_timerange'] = {'start': 0, 'duration': he}
        hook_seg['target_timerange'] = {'start': 0, 'duration': he}
        hook_seg['clip']['scale'] = {'x': hk['scale'], 'y': hk['scale']}
        hook_seg['clip']['transform'] = {'x': hk['x'], 'y': hk['y']}
        base_seg['source_timerange'] = {'start': he, 'duration': total - he}
        base_seg['target_timerange'] = {'start': he, 'duration': total - he}
        vt['segments'] = [hook_seg, base_seg]
    vt['attribute'] = 0; vt['flag'] = 0  # Musik(1)-Spur ist stumm geschaltet (attribute=1) -> Ton an
    ov_seg, odur = video_seg(os.path.expanduser(spec['overlay']), 0.0, 1)
    ov_seg['target_timerange']['duration'] = ov_seg['source_timerange']['duration'] = min(odur, total)
    vt2 = copy.deepcopy(vt); vt2['id'] = nid(); vt2['segments'] = [ov_seg]; vt2['attribute'] = 0; vt2['flag'] = 0
    atpl = sorted(at['segments'], key=lambda s: s['target_timerange']['start'])[0] if at['segments'] else None
    at['segments'] = []
    if spec.get('narration'):  # Erzählerstimme als eigene Audiospur (eine Datei auf der Video-Zeitachse)
        npath = os.path.expanduser(spec['narration'])
        import subprocess
        ndur = int(float(subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-show_entries',
                                                  'format=duration', '-of', 'csv=p=0', npath])) * 1e6)
        ndur = min(ndur, total)
        seg, mat = clone(atpl)
        mat.update(path=npath, name=os.path.basename(npath), duration=ndur)
        if 'local_material_id' in mat: mat['local_material_id'] = str(bf.uuid.uuid4())
        seg['source_timerange'] = {'start': 0, 'duration': ndur}
        seg['target_timerange'] = {'start': 0, 'duration': ndur}
        seg['volume'] = spec.get('narration_volume', 1.0); seg['last_nonzero_volume'] = seg['volume']
        at['segments'] = [seg]
    # Standbilder: Untertitel enden spätestens dort
    freezes = []
    if spec.get('timeline'):
        T = json.load(open(os.path.expanduser(spec['timeline'])))
        freezes = [US(x['fs']) for x in [T['title']] + T['moves']]
    # Untertitel
    words = json.load(open(os.path.expanduser(spec['words'])))
    gs = groups(words, spec.get('sub_max_words', 5), spec.get('sub_max_chars', 32))  # Nutzer 26.11.: max. 3 Wörter, größere Schrift
    # Feste Untertitel (z. B. Hook wie in der Vorlage: Satz als eine Zeile, Schlusswort groß + gelb).
    # Wörter, die in ihrem Zeitraum beginnen, fallen aus der automatischen Gruppierung heraus.
    ovr = spec.get('sub_overrides', [])
    if ovr:
        lo, hi = min(o['s'] for o in ovr), max(o['e'] for o in ovr)
        gs = [g for g in gs if not (lo <= g[0]['s'] < hi)]
    items = [(US(g[0]['s']), ' '.join(x['w'] for x in g), US(g[-1]['e'] + 0.4), {}) for g in gs]
    items += [(US(o['s']), o['t'], US(o['e']), o) for o in ovr]
    items.sort(key=lambda x: x[0])
    font = spec.get('sub_font')
    new_t = []
    for i, (st, txt, en0, o) in enumerate(items):
        nxt = items[i + 1][0] if i + 1 < len(items) else total
        en = min(en0, nxt, total)  # nie in den nächsten Untertitel hinein
        fz = [f for f in freezes if f > st]
        if fz: en = min(en, fz[0])
        if en <= st: continue
        size = o.get('size', spec.get('sub_size', 7))
        seg, mat = clone(ttpl)
        c = json.loads(mat['content']); c['text'] = txt
        n16 = len(txt.encode('utf-16-le')) // 2
        for s in c['styles']:
            s['range'] = [0, n16]; s['size'] = size
            if font: s['font'] = {'path': font, 'id': ''}
            s['fill'] = {'content': {'solid': {'color': o.get('color', [1, 1, 1])}, 'render_type': 'solid'}}
        mat['content'] = json.dumps(c, ensure_ascii=False)
        mat['recognize_text'] = txt
        mat['words'] = {'start_time': [], 'end_time': [], 'text': []}
        if 'font_size' in mat: mat['font_size'] = size
        if font: mat['font_path'] = font
        mat['text_color'] = '#%02X%02X%02X' % tuple(round(v * 255) for v in o.get('color', [1, 1, 1]))
        mat['line_max_width'] = o.get('line_max_width', spec.get('sub_max_width', 0.82))  # TikTok: rechte Icon-Spalte x>960 frei
        seg['clip']['transform'] = {'x': 0.0, 'y': o.get('y', spec.get('sub_y', -0.53))}
        seg['clip']['scale'] = {'x': 1.0, 'y': 1.0}
        seg['target_timerange'] = {'start': st, 'duration': en - st}
        new_t.append(seg)
    tt['segments'] = new_t
    # Reihenfolge: Szene, Einblendungen, Text, Audio
    d['tracks'] = [vt, vt2, tt, at]
    used = {s['material_id'] for tk in d['tracks'] for s in tk['segments']}
    for k in ('videos', 'texts', 'audios'):
        m[k] = [x for x in m[k] if x['id'] in used]
    d['duration'] = total
    d['fps'] = 60.0
    assert d['id'] == keep_id
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for b in [proj] + glob.glob(os.path.join(proj, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(b, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    mp = os.path.join(proj, 'draft_meta_info.json')
    mi = json.load(open(mp)); mi['tm_duration'] = total; mi['tm_draft_modified'] = int(time.time() * 1e6)
    json.dump(mi, open(mp, 'w'), ensure_ascii=False)
    print('OK', spec['project'], 'Länge %.2f s, %d Untertitel' % (total / 1e6, len(new_t)))


if __name__ == '__main__':
    main(json.load(open(sys.argv[1])), '--register' in sys.argv)
