"""Baut ein Gaming-Storytelling-Video im Stil von @producer.lyra IM Projekt (Standard "Games").
Aufruf: python3 build_lyra.py spec.json [--preview]
Aufbau (Lyra-Stil, analysiert 20.11.2026):
  - Hook: Fail-Clip, darüber Titel (Poppins Bold, weiß, Schlüsselwörter rot, 3 Zeilen, Bildmitte), KEINE Untertitel im Hook.
    Am Hook-Ende gelb->roter Farbblitz, erster Gameplay-Clip startet rot getönt und blendet aus (beides per ffmpeg eingebacken).
  - Danach Gameplay im Vollbild (9:16 aus 16:9), Schnitte ~1,2-2,5 s immer auf Wortanfängen, passend zum Gesagten.
  - Untertitel (Nutzer 20.11.2026): wie die Musik-Videos – Stil der Projektvorlage (en.ttf, weiß, Kontur, Schatten, mittig),
    max. 2 Wörter, Schnitte nur auf Untertitelanfängen. ("sub_style": "lyra" = alter 1-Wort-Poppins-Stil.)
  - Hook OHNE Blur/Abdeckung: sauberen Clip ohne eingebrannten Text nehmen (Original per Google Lens suchen).
  - Stimme: die bereits geschnittene Voiceover-Spur des Projekts bleibt unverändert (spec "voice_track": Index der Audiospur).
spec: {
  "project": "Games", "voice_track": 4, "keep_text_track": 2,
  "words": "<words.json [{w,s,e}] passend zur geschnittenen Stimme>",
  "fix": {"Salticor": "Saltatore"},
  "title": [["Spiele, In Denen Man", ""], ["Charaktere Töten", "red"], ...]  # Zeilen, Teile mit Farbe
  "hook": "<fertig eingebackene Hook-Datei>", "hook_end": "In",   # Hook läuft bis zum Start dieses Worts
  "footage": "<ordner>", "clip_len": 1.6,
  "blocks": [["<Anfang des nächsten Abschnitts>" | "END", [["datei", startSek, xVersatz], ...]], ...]
}
CapCut vorher zur Startseite. Sicherung in ~/Movies/TikTok-Footage/Projekt-Backups/.
"""
import json, os, sys, uuid, subprocess, copy, time, glob, shutil, re

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
FF = os.path.expanduser('~/bin/ffmpeg')
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
FR = 1_000_000 / 30
US = lambda s: int(round(round(s * 1e6 / FR) * FR))
POPPINS_ID = '7312373689708712449'
POPPINS = glob.glob(os.path.join(ROOT, '..', '..', 'Cache', 'effect', POPPINS_ID, '*', 'Poppins-Bold.ttf'))
POPPINS = os.path.realpath(POPPINS[0]) if POPPINS else '/Applications/CapCut.app/Contents/Resources/Font/SystemFont/en.ttf'
RED = [0.93, 0.07, 0.11]


def nid():
    return str(uuid.uuid4()).upper()


def probe(p):
    out = subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-show_entries',
                                   'stream=codec_type,width,height:format=duration', '-of', 'json', p])
    j = json.loads(out)
    v = [s for s in j['streams'] if s['codec_type'] == 'video']
    return (v[0]['width'], v[0]['height']) if v else (0, 0), int(float(j['format']['duration']) * 1e6)


def tokens(words, fix):
    toks = []
    for x in words:  # "Mario" + "-Brüder" -> "Mario-Brüder"
        w = x['w'].strip()
        if toks and w.startswith('-'):
            toks[-1]['w'] += w; toks[-1]['e'] = x['e']
        else:
            toks.append({'w': w, 's': x['s'], 'e': x['e']})
    for t in toks:
        t['p'] = bool(re.search(r'[.,!?;:]["]?$', t['w']))
        core = re.sub(r'[.,!?;:"]', '', t['w'])
        t['w'] = fix.get(core, core)
    return toks


def chunks(toks, starts, breaks, hook_end):
    """Musik-Stil (Nutzer 20.11.2026): max. 2 Wörter je Untertitel; neuer Untertitel nach Satzzeichen,
    bei >= 14 Zeichen, langen Wörtern und immer an Block-Ankern (dort liegt ein Schnitt)."""
    out, cur = [], []
    for i, t in enumerate(toks):
        if starts[i] < hook_end:
            continue
        if cur and i in breaks:
            out.append(cur); cur = []
        cur.append(i)
        txt = ' '.join(toks[k]['w'] for k in cur)
        if t['p'] or len(cur) == 2 or len(txt) >= 14 or len(t['w']) >= 10:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def style(rng, color, size, font):
    return {'fill': {'content': {'solid': {'color': color}, 'render_type': 'solid'}}, 'range': rng,
            'shadows': [{'thickness_projection_distance': 0, 'thickness_projection_angle': -45, 'diffuse': 0.15,
                         'distance': 4.0, 'content': {'solid': {'color': [0, 0, 0]}, 'render_type': 'solid'},
                         'thickness_projection_enable': False, 'angle': -60}],
            'strokes': [{'width': 0.06, 'mode': 0, 'content': {'solid': {'color': [0, 0, 0]}, 'render_type': 'solid'}}],
            'size': size, 'font': {'path': font, 'id': POPPINS_ID if font == POPPINS else ''}}


def main(spec, preview_only=False):
    proj = os.path.join(ROOT, spec.get('project', 'Games'))
    foot = os.path.expanduser(spec['footage'])
    d = json.load(open(os.path.join(proj, 'draft_info.json')))
    keep_id = d['id']
    m = d['materials']
    where = {x['id']: (k, x) for k, lst in m.items() if isinstance(lst, list)
             for x in lst if isinstance(x, dict) and 'id' in x}
    vt = [t for t in d['tracks'] if t['type'] == 'video'][0]
    vtrack_i = spec.get('voice_track')
    at = d['tracks'][vtrack_i]
    tt = d['tracks'][spec.get('keep_text_track')]
    assert at['type'] == 'audio' and tt['type'] == 'text'
    if spec.get('voice_file'):  # Stimme direkt aus Datei (vorbereitet mit prep_voice.py, Lücken raus)
        vf = os.path.expanduser(spec['voice_file'])
        _, vdur = probe(vf)
        vseg = copy.deepcopy(sorted(at['segments'], key=lambda x: x['target_timerange']['start'])[0])
        vseg['id'] = nid()
        refs = []
        for r in vseg.get('extra_material_refs', []):
            if r in where:
                k, x = where[r]; y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y); refs.append(y['id'])
        vseg['extra_material_refs'] = refs
        k, x = where[vseg['material_id']]
        y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y)
        y.update(path=vf, name=os.path.basename(vf), duration=vdur)
        if 'local_material_id' in y:
            y['local_material_id'] = str(uuid.uuid4())
        vseg['material_id'] = y['id']
        vseg['source_timerange'] = {'start': 0, 'duration': vdur}
        vseg['target_timerange'] = {'start': 0, 'duration': vdur}
        vseg['speed'] = 1.0; vseg['volume'] = 1.0
        at['segments'] = [vseg]
    total = max(s['target_timerange']['start'] + s['target_timerange']['duration'] for s in at['segments'])
    clip_tpl = sorted(vt['segments'], key=lambda s: s['target_timerange']['start'])[1]
    text_tpl = tt['segments'][0]
    sub_tpl = sorted(tt['segments'], key=lambda x: x['target_timerange']['start'])[min(1, len(tt['segments']) - 1)]

    def clone(seg_tpl):
        seg = copy.deepcopy(seg_tpl); seg['id'] = nid()
        refs = []
        for r in seg.get('extra_material_refs', []):
            if r in where:
                k, x = where[r]; y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y); refs.append(y['id'])
        seg['extra_material_refs'] = refs
        k, x = where[seg['material_id']]
        y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y)
        seg['material_id'] = y['id']
        return seg, y

    toks = tokens(json.load(open(os.path.expanduser(spec['words']))), spec.get('fix', {}))
    starts = [US(t['s']) for t in toks]
    starts[0] = 0
    norm = lambda x: re.sub(r'[^a-zäöüß0-9 ]', ' ', x.lower()).split()
    flat = [(i, w) for i, t in enumerate(toks) for w in norm(t['w'])]

    def anchor(a, after=0):
        if a == 'END':
            return total
        key = norm(a)
        for j in range(len(flat) - len(key) + 1):
            if [w for _, w in flat[j:j + len(key)]] == key and starts[flat[j][0]] > after:
                return starts[flat[j][0]]
        raise SystemExit('Anker nicht gefunden: %s' % a)

    hook_end = anchor(spec['hook_end'])
    musik = spec.get('sub_style', 'musik') == 'musik'
    breaks, tt0 = set(), hook_end
    for end, _ in spec['blocks']:
        a = anchor(end, after=tt0)
        if end != 'END':
            breaks.add(starts.index(a))
        tt0 = a
    subs = chunks(toks, starts, breaks, hook_end) if musik else [[i] for i, x in enumerate(starts) if x >= hook_end]
    cut_ok = {starts[c[0]] for c in subs}
    # ---------- Video ----------
    shots = []  # (file, src_start_us, dur_us, x, scale)
    hp = os.path.expanduser(spec['hook'])
    shots.append((hp, 0, hook_end, 0.0, None, 0.0))
    t, pos = hook_end, {}
    cl, MIN = spec.get('clip_len', 1.6), US(0.7)
    for end, srcs in spec['blocks']:
        end_us = anchor(end, after=t)
        span = end_us - t
        n = max(1, min(len(srcs) if spec.get('one_per_src') else 99, round(span / 1e6 / cl)))
        n = max(n, len(srcs)) if span / len(srcs) >= MIN else n
        cand = [c for c in sorted(cut_ok) if t + MIN <= c <= end_us - MIN]
        bounds, prev = [t], t
        for i in range(1, n):
            target = t + span * i / n
            ok = [c for c in cand if c - prev >= MIN and c > bounds[-1]]
            if not ok:
                break
            best = min(ok, key=lambda c: abs(c - target))
            bounds.append(best); prev = best
        bounds.append(end_us)
        shift = 0
        for i in range(len(bounds) - 1):
            src = srcs[(i + shift) % len(srcs)]
            # nie dieselbe Quelle zweimal hintereinander (Nutzerregel)
            lastf = os.path.basename(shots[-1][0]) if shots else None
            tries = 0
            while os.path.basename(src[0]) == lastf and tries < len(srcs):
                shift += 1; tries += 1
                src = srcs[(i + shift) % len(srcs)]
            f, s0, xo = src[0], src[1], src[2]
            sc = src[3] if len(src) > 3 else None
            yo = float(src[4]) if len(src) > 4 else 0.0  # CapCut-y: negativ = Bild nach unten (oberer Teil sichtbar)
            ln = bounds[i + 1] - bounds[i]
            key = (f, s0)
            st = pos.get(key, US(s0))
            pos[key] = st + ln
            shots.append((os.path.join(foot, f) if not f.startswith('/') else f, st, ln, float(xo), sc, yo))
        t = end_us
    assert t == total, 'letzter Block muss "END" sein'

    if preview_only:
        return shots, toks, starts, hook_end, total

    bk = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/%s_%s' % (os.path.basename(proj), time.strftime('%Y%m%d-%H%M%S')))
    shutil.copytree(proj, bk)
    print('Backup', bk)
    new_v, tl, log = [], 0, []
    for p, st, ln, xo, sc, yo in shots:
        seg, mat = clone(clip_tpl)
        (w, h), dur = probe(p)
        assert st + ln <= dur + 50_000, 'Clip zu kurz: %s ab %.2f (+%.2f) > %.2f' % (p, st / 1e6, ln / 1e6, dur / 1e6)
        mat.update(path=p, material_name=os.path.basename(p), width=w, height=h, duration=dur,
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        if 'local_material_id' in mat:
            mat['local_material_id'] = str(uuid.uuid4())
        fill = max(1080 / w, 1920 / h) / min(1080 / w, 1920 / h)  # Bild füllt 9:16
        s = fill * (sc or 1.0)
        seg['source_timerange'] = {'start': st, 'duration': ln}
        seg['target_timerange'] = {'start': tl, 'duration': ln}
        seg['clip']['scale'] = {'x': s, 'y': s}
        lim = (s - 1) if w / h > 9 / 16 else 0
        ylim = (sc or 1.0) - 1
        seg['clip']['transform'] = {'x': max(-lim, min(lim, xo)), 'y': max(-ylim, min(ylim, yo))}
        seg['volume'] = 0.0
        seg['speed'] = 1.0
        new_v.append(seg)
        log.append('%6.2f %-22s src %6.2f  len %.2f  x %+.2f' % (tl / 1e6, os.path.basename(p), st / 1e6, ln / 1e6, xo))
        tl += ln
    vt['segments'] = new_v
    open(os.path.join(foot, 'schnittliste.txt'), 'w').write('\n'.join(log) + '\n')

    # ---------- Texte ----------
    def text_seg(parts, st, en, size, y=0.0):
        seg, mat = clone(text_tpl)
        txt = ''.join(p for p, _ in parts)
        styles, i = [], 0
        for p, col in parts:
            n16 = len(p.encode('utf-16-le')) // 2
            styles.append(style([i, i + n16], RED if col == 'red' else [1, 1, 1], size, POPPINS)); i += n16
        mat['content'] = json.dumps({'styles': styles, 'text': txt}, ensure_ascii=False)
        mat['base_content'] = ''
        mat.update(recognize_text=txt.replace('\n', ' '), font_path=POPPINS, font_size=float(size),
                   font_resource_id=POPPINS_ID, font_title='none', line_max_width=0.95, alignment=1,
                   border_width=0.06, shadow_distance=4.0, line_spacing=0.0,
                   words={'start_time': [], 'end_time': [], 'text': []})
        mat['fonts'] = [{'id': nid(), 'resource_id': POPPINS_ID, 'third_resource_id': '', 'category_id': '',
                         'category_name': '', 'source_platform': 1, 'path': POPPINS, 'effect_id': POPPINS_ID,
                         'title': 'Poppins-Bold', 'team_id': '', 'file_uri': '', 'request_id': ''}]
        seg['target_timerange'] = {'start': st, 'duration': en - st}
        seg['clip']['transform'] = {'x': 0.0, 'y': y}
        seg['clip']['scale'] = {'x': 1.0, 'y': 1.0}
        return seg

    new_t = []
    title = []
    for li, line in enumerate(spec['title']):
        for k, (p, col) in enumerate(line):
            title.append((p + (' ' if k < len(line) - 1 else ''), col))
        if li < len(spec['title']) - 1:
            title.append(('\n', ''))
    if spec.get('title_style', 'musik') == 'musik':  # Nutzer 20.11.2026: Titel in derselben Schrift wie die Untertitel
        seg, mat = clone(sub_tpl)
        base = json.loads(mat['content'])['styles'][0]
        styles, i = [], 0
        for p, col in title:
            n16 = len(p.encode('utf-16-le')) // 2
            st_ = copy.deepcopy(base); st_['range'] = [i, i + n16]
            st_['fill']['content']['solid']['color'] = RED if col == 'red' else [1, 1, 1]
            if spec.get('title_size'):
                st_['size'] = spec['title_size']
            styles.append(st_); i += n16
        txt = ''.join(p for p, _ in title)
        mat['content'] = json.dumps({'styles': styles, 'text': txt}, ensure_ascii=False)
        mat['recognize_text'] = txt.replace('\n', ' ')
        mat['words'] = {'start_time': [], 'end_time': [], 'text': []}
        mat['line_max_width'] = 0.95
        seg['target_timerange'] = {'start': 0, 'duration': hook_end}
        seg['clip']['transform'] = {'x': 0.0, 'y': spec.get('title_y', 0.0)}
        # Nutzer 01.12.2026: Text-Hook muss in den TikTok-Frame (safe x 60-940): max. 800 px breit, Mitte bei x=500
        try:
            from PIL import ImageFont
            fp = base.get('font', {}).get('path')
            fsz = base.get('size', mat.get('font_size', 10))
            if fp and os.path.exists(fp):
                fnt = ImageFont.truetype(fp, 100)
                tw = max(fnt.getlength(l) for l in txt.split('\n')) * 0.064 * fsz  # kalibriert 01.12. am Export Games(1)(4): 1438 PIL@100 -> ~900 px bei size 10 (+Kontur)
                sc = min(1.0, 800.0 / tw) if tw else 1.0
                seg['clip']['scale'] = {'x': sc, 'y': sc}
                seg['clip']['transform']['x'] = spec.get('title_x', -0.074)
                print('Titel: %.0f px breit -> scale %.3f, x %.3f' % (tw, sc, seg['clip']['transform']['x']))
            else:
                print('WARNUNG: Titel-Schrift fehlt, Breite nicht geprüft')
        except ImportError:
            print('WARNUNG: Pillow fehlt, Titelbreite nicht geprüft')
        for r in seg['extra_material_refs']:  # Nutzer 20.11.2026: Hook-Titel ohne Einblend-Animation
            for a in m.get('material_animations', []):
                if a['id'] == r:
                    a['animations'] = []
        new_t.append(seg)
    else:
        new_t.append(text_seg(title, 0, hook_end, spec.get('title_size', 9), spec.get('title_y', 0.0)))
    for k, c in enumerate(subs):
        st = starts[c[0]]
        en = starts[subs[k + 1][0]] if k + 1 < len(subs) else total
        txt = ' '.join(toks[i]['w'] for i in c)
        if musik:  # Stil 1:1 aus der Projektvorlage (wie Musik-Videos: en.ttf, weiß, Kontur, Schatten, mittig)
            seg, mat = clone(sub_tpl)
            cj = json.loads(mat['content'])
            n16 = len(txt.encode('utf-16-le')) // 2
            st0 = cj['styles'][0]; st0['range'] = [0, n16]
            mat['content'] = json.dumps({'styles': [st0], 'text': txt}, ensure_ascii=False)
            mat['recognize_text'] = txt
            mat['words'] = {'start_time': [], 'end_time': [], 'text': []}
            seg['target_timerange'] = {'start': st, 'duration': en - st}
            new_t.append(seg)
        else:
            new_t.append(text_seg([(txt, '')], st, en, spec.get('sub_size', 10), spec.get('sub_y', 0.0)))
    tt['segments'] = new_t
    tt['attribute'] = 0
    at['attribute'] = 0
    # Hintergrundmusik (spec "music_file", "music_volume" linear, "music_start" s) als eigene Audiospur
    mt = None
    if spec.get('music_file'):
        mf = os.path.expanduser(spec['music_file'])
        _, mdur = probe(mf)
        mstart = int(spec.get('music_start', 0) * 1e6)
        w2 = {x['id']: (k, x) for k, lst in m.items() if isinstance(lst, list)
              for x in lst if isinstance(x, dict) and 'id' in x}
        mt = copy.deepcopy(at); mt['id'] = str(uuid.uuid4()).upper()
        mseg = copy.deepcopy(at['segments'][0])
        k, x = w2[mseg['material_id']]
        y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y)
        y.update(path=mf, name=os.path.basename(mf), duration=mdur)
        if 'local_material_id' in y:
            y['local_material_id'] = str(uuid.uuid4())
        segs, t = [], 0
        while t < total:  # bei zu kurzer Musik loopen
            s2 = copy.deepcopy(mseg); s2['id'] = nid(); s2['material_id'] = y['id']
            refs = []
            for r in mseg.get('extra_material_refs', []):
                if r in w2:
                    k2, x2 = w2[r]; z = copy.deepcopy(x2); z['id'] = nid(); m[k2].append(z); refs.append(z['id'])
            s2['extra_material_refs'] = refs
            src = mstart if not segs else 0
            dur = min(mdur - src, total - t)
            s2['source_timerange'] = {'start': src, 'duration': dur}
            s2['target_timerange'] = {'start': t, 'duration': dur}
            s2['speed'] = 1.0; s2['volume'] = float(spec.get('music_volume', 0.16))
            segs.append(s2); t += dur
        mt['segments'] = segs; mt['attribute'] = 0
        d['tracks'].insert(d['tracks'].index(at) + 1, mt)
    # andere Text-/Audiospuren (zweites Voiceover) aus der Timeline nehmen – Original liegt in der Sicherung
    d['tracks'] = [x for x in d['tracks'] if x is vt or x is at or x is tt or x is mt or x['type'] not in ('audio', 'text')]
    used = {s['material_id'] for tk in d['tracks'] for s in tk['segments']}
    for k in ('videos', 'texts', 'audios'):
        m[k] = [x for x in m[k] if x['id'] in used]
    d['duration'] = total
    assert d['id'] == keep_id
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for base in [proj] + glob.glob(os.path.join(proj, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    print('OK %s: %.2f s, %d Clips, %d Untertitel, Schrift %s' % (os.path.basename(proj), total / 1e6, len(new_v), len(new_t) - 1, os.path.basename(POPPINS)))


def preview(spec, outdir):
    """Kontaktbogen: je Clip ein Bild aus der Clipmitte im sichtbaren 9:16-Ausschnitt."""
    shots, *_ = main(spec, preview_only=True)
    os.makedirs(outdir, exist_ok=True)
    tiles = []
    for k, (p, st, ln, xo, sc, yo) in enumerate(shots):
        (w, h), _ = probe(p)
        fill = max(1080 / w, 1920 / h) / min(1080 / w, 1920 / h)
        s = fill * (sc or 1.0)
        if w / h > 9 / 16:
            vw = w / s * 1  # sichtbare Breite in Quellpixeln (bei Höhe = h/sc...)
            vh = h / (sc or 1.0)
            vw = vh * 9 / 16
            cx = w / 2 - xo * (w / s) / 2
            x0 = max(0, min(w - vw, cx - vw / 2))
            y0 = max(0, min(h - vh, (h - vh) / 2 + yo * h / (2 * (sc or 1.0))))
            vf = 'crop=%d:%d:%d:%d,scale=180:320' % (vw, vh, x0, y0)
        else:
            vf = 'scale=180:320'
        o = os.path.join(outdir, '%03d.jpg' % k)
        subprocess.run([FF, '-v', 'error', '-y', '-ss', '%.3f' % ((st + ln / 2) / 1e6), '-i', p, '-frames:v', '1', '-vf', vf, o])
        tiles.append(o)
    cols = 10
    rows = (len(tiles) + cols - 1) // cols
    args = []
    for o in tiles:
        args += ['-i', o]
    lay = '|'.join('%d_%d' % ((i % cols) * 180, (i // cols) * 320) for i in range(len(tiles)))
    subprocess.run([FF, '-v', 'error', '-y'] + args + ['-filter_complex', 'xstack=inputs=%d:layout=%s:fill=black' % (len(tiles), lay),
                                                      os.path.join(outdir, 'all.jpg')])
    for k, (p, st, ln, xo, sc, yo) in enumerate(shots):
        print('%2d %-20s %6.2f %.2f x%+.2f' % (k, os.path.basename(p), st / 1e6, ln / 1e6, xo))


if __name__ == '__main__':
    sp = json.load(open(sys.argv[1]))
    if '--preview' in sys.argv:
        preview(sp, sys.argv[sys.argv.index('--preview') + 1])
    else:
        main(sp)
