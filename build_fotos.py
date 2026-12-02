"""Baut ein „Seltene Fotos“-Video (deutsche Fassung von @oddly.amazing_, eigener Account des Nutzers) im CapCut-Projekt
„Seltene Fotos“ – im Stil des Nutzer-Projekts „0319“ (so hat er diese Videos selbst gebaut, Nutzer 24.11.2026):
  - Spur 1: Fotos (nur das Foto, extract_photos.py -> photos/foto/), Hintergrund = CapCut-Unschärfe (canvas_blur 0.375),
    Foto ~1,2x gezoomt (Querformat ~1,3x), keine Animation
  - Text: Untertitel 1–2 Wörter, Schrift/Kontur/Schatten aus 0319, y −0.349; erster Untertitel „Seltene Fotos“
  - Overlay-Spur: Follow-Animation (Kombinationsclip mit Greenscreen + Profilbild) wie in 0319 bei ~45,5 s
  - Audio: Stimme ohne Pausen, Lautstärke auf -14 LUFS (0319-Wert 8.2 wäre umgerechnet übersteuert)
Fehlt das Projekt, wird es als Ordnerkopie von 0319 angelegt (id = Timeline-ID bleibt, neue draft_id).
Aufruf: python3 build_fotos.py spec.json [--register]   (--register nur bei beendetem CapCut)
spec: {"project": "Seltene Fotos", "template": "0319", "voice": wav, "words": json [{w,s,e}], "photos": "<…/photos/foto>",
       "shots": [["p01","Seltene Fotos"], ["p02","Bei dieser"], …], "fix": {…}, "follow_at": 45.5}
"""
import json, os, sys, uuid, copy, time, glob, shutil, re, subprocess, math

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
FR = 1_000_000 / 30
US = lambda s: int(round(round(s * 1e6 / FR) * FR))
nid = lambda: str(uuid.uuid4()).upper()
FF = os.path.expanduser('~/bin/ffmpeg')
TPL_VOICE_LUFS_FILE = os.path.expanduser('~/Downloads/ElevenLabs_2026-07-09T07_44_24_didyouknow_ivc_sp100_s50_sb75_se0_b_m2.mp3')
TPL_VOICE_VOL = 8.215848922729492


def lufs(p):
    r = subprocess.run([FF, '-v', 'info', '-i', p, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[0-9.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None


def capcut_running():
    return subprocess.run(['pgrep', '-x', 'CapCut'], capture_output=True).returncode == 0


def make_project(spec, register):
    proj = os.path.join(ROOT, spec['project'])
    if not os.path.exists(proj):
        src = os.path.join(ROOT, spec.get('template', '0319'))
        shutil.copytree(src, proj, ignore=shutil.ignore_patterns('draft_info.prev-*'))
        mp = os.path.join(proj, 'draft_meta_info.json')
        mi = json.load(open(mp))
        mi.update(draft_id=nid(), draft_name=spec['project'], draft_fold_path=proj)
        for k in list(mi):
            if k.startswith('tm_draft_cloud') or k.startswith('cloud_'):
                mi[k] = False if isinstance(mi[k], bool) else type(mi[k])()
        json.dump(mi, open(mp, 'w'), ensure_ascii=False)
        print('Projekt angelegt:', proj)
    if register:
        if capcut_running():
            raise SystemExit('CapCut läuft – erst beenden, dann --register')
        rp = os.path.join(ROOT, 'root_meta_info.json')
        r = json.load(open(rp))
        mi = json.load(open(os.path.join(proj, 'draft_meta_info.json')))
        ex = [e for e in r['all_draft_store'] if e.get('draft_fold_path') == proj]
        shutil.copy(rp, os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/root_meta_info_%s.json' % time.strftime('%Y%m%d-%H%M%S')))
        if ex:  # CapCut hat den Ordner evtl. selbst erkannt (eigene draft_id) -> angleichen
            mi['draft_id'] = ex[0]['draft_id']
            json.dump(mi, open(os.path.join(proj, 'draft_meta_info.json'), 'w'), ensure_ascii=False)
        else:
            tpl = next(e for e in r['all_draft_store'] if e.get('draft_name') == spec.get('template', '0319'))
            e = copy.deepcopy(tpl)
            for k in list(e):
                if k.startswith('tm_draft_cloud') or k.startswith('cloud_'):
                    e[k] = False if isinstance(e[k], bool) else type(e[k])()
            e.update(draft_id=mi['draft_id'], draft_name=spec['project'], draft_fold_path=proj,
                     draft_json_file=os.path.join(proj, 'draft_info.json'), draft_cover=os.path.join(proj, 'draft_cover.jpg'))
            r['all_draft_store'].insert(0, e)
            json.dump(r, open(rp, 'w'), ensure_ascii=False)
            print('In root_meta_info.json eingetragen')
    return proj


def chunks(words, fix, per=2, mx=14):
    """1–2 Wörter je Untertitel wie in 0319 (max. ~14 Zeichen), Satzzeichen weg."""
    toks = []
    for x in words:
        if toks and x['w'].lstrip().startswith(('-', '.')) and not x['w'].strip().startswith('...'):
            toks[-1]['w'] = toks[-1]['w'].rstrip() + x['w'].strip(); toks[-1]['e'] = x['e']
        else:
            toks.append(dict(x))
    for t in toks:
        for a, b in fix.items():
            t['w'] = t['w'].replace(a, b)
    out, cur = [], []
    clean = lambda c: ' '.join(re.sub(r'^[„"]|[.,!?;:"“]+$', '', x['w'].strip()) for x in c).strip()
    for t in toks:
        if cur and len(clean(cur + [t])) > mx:  # nie zwei Wörter über 14 Zeichen (Text muss ins Bild)
            out.append([clean(cur), cur[0]['s'], cur[-1]['e']]); cur = []
        cur.append(t)
        w = t['w'].strip()
        if w[-1:] in '.,!?;:' or len(cur) >= per or len(clean(cur)) >= mx or (mx <= 14 and len(w) >= 10):
            out.append([clean(cur), cur[0]['s'], cur[-1]['e']]); cur = []
    if cur:
        out.append([clean(cur), cur[0]['s'], cur[-1]['e']])
    return [o for o in out if o[0]]


def main(spec, register=False):
    proj = make_project(spec, register)
    bk = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/%s_%s' % (spec['project'], time.strftime('%Y%m%d-%H%M%S')))
    shutil.copytree(proj, bk, ignore=shutil.ignore_patterns('Resources'))
    keep_id = json.load(open(os.path.join(proj, 'draft_info.json')))['id']  # = Timeline-ID dieses Ordners
    tdir = os.path.join(ROOT, spec.get('template', '0319'))
    d = json.load(open(os.path.join(tdir, 'draft_info.json')))
    d['id'] = keep_id
    for f in glob.glob(os.path.join(tdir, '*_*-sdr709.png')):  # Platzhalterbild des Follow-Kombinationsclips
        shutil.copy(f, proj)
    m = d['materials']
    where = {x['id']: (k, x) for k, l in m.items() if isinstance(l, list) for x in l if isinstance(x, dict) and 'id' in x}
    vtracks = [t for t in d['tracks'] if t['type'] == 'video']
    vt = next(t for t in vtracks if t.get('attribute') == 1) if any(t.get('attribute') == 1 for t in vtracks) else vtracks[0]
    ot = [t for t in vtracks if t is not vt]  # Overlay (Follow-Animation)
    tt = next(t for t in d['tracks'] if t['type'] == 'text')
    at = next(t for t in d['tracks'] if t['type'] == 'audio')
    clip_tpl = sorted(vt['segments'], key=lambda s: s['target_timerange']['start'])[1]
    tseg = sorted(tt['segments'], key=lambda s: s['target_timerange']['start'])[1]
    aseg0 = sorted(at['segments'], key=lambda s: s['target_timerange']['start'])[0]

    def clone(seg_tpl):
        seg = copy.deepcopy(seg_tpl); seg['id'] = nid()
        refs = []
        for r in seg['extra_material_refs']:
            if r in where:
                k, x = where[r]
                if k == 'time_marks':
                    continue
                y = copy.deepcopy(x); y['id'] = nid()
                m[k].append(y); refs.append(y['id'])
        seg['extra_material_refs'] = refs
        k, x = where[seg['material_id']]
        y = copy.deepcopy(x); y['id'] = nid(); m[k].append(y)
        seg['material_id'] = y['id']
        return seg, y

    vp = os.path.expanduser(spec['voice'])
    vdur = int(float(subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', vp])) * 1e6)
    total = US(vdur / 1e6)
    subs = chunks(json.load(open(os.path.expanduser(spec['words']))), spec.get('fix', {}), spec.get('words_per_sub', 2), spec.get('sub_max_chars', 14))
    norm = lambda x: re.sub(r'[^a-zäöüß0-9 ]', '', x.lower()).split()
    flat = [(i, w) for i, (txt, _, _) in enumerate(subs) for w in norm(txt)]

    def anchor(a):
        key = norm(a)
        for j in range(len(flat) - len(key) + 1):
            if [w for _, w in flat[j:j + len(key)]] == key:
                i = flat[j][0]
                return 0 if i == 0 else US(max(subs[i - 1][2], subs[i][1] - 0.12))
        raise SystemExit('Anker nicht gefunden: %s' % a)

    pdir = os.path.expanduser(spec['photos'])
    starts = [anchor(a) for _, a in spec['shots']] + [total]
    assert starts == sorted(starts), ('Anker nicht aufsteigend', starts)
    import struct
    def png_size(p):
        with open(p, 'rb') as f:
            h = f.read(24)
        return struct.unpack('>II', h[16:24])
    new_v = []
    for (name, a), s0, s1 in zip(spec['shots'], starts, starts[1:]):
        p = os.path.join(pdir, name + '.png')
        hook_img = os.path.expanduser(spec.get('hook_image', '')) if s0 == 0 else ''
        if hook_img:  # Hook wie im englischen Original: Vollbild inkl. Etikett „Seltene Fotos“, ohne Zoom
            p = hook_img
        hook_vid = os.path.expanduser(spec.get('hook_video', '')) if s0 == 0 else ''
        if hook_vid:  # Untold (1.12.): Hook = echter Meme-Clip wie im Original, Titel als CapCut-Text darüber
            pr = json.loads(subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-select_streams', 'v:0',
                 '-show_entries', 'stream=width,height:format=duration', '-of', 'json', hook_vid]))
            w, h = pr['streams'][0]['width'], pr['streams'][0]['height']
            seg, mat = clone(clip_tpl)
            mat.update(type='video', path=hook_vid, material_name=os.path.basename(hook_vid), width=w, height=h,
                       duration=int(float(pr['format']['duration']) * 1e6), crop=dict(FULL), crop_ratio='free', crop_scale=1.0, has_audio=True)
            p = hook_vid
        else:
            w, h = png_size(p)
            seg, mat = clone(clip_tpl)
            mat.update(type='photo', path=p, material_name=os.path.basename(p), width=w, height=h, duration=10800000000,
                       crop=dict(FULL), crop_ratio='free', crop_scale=1.0, has_audio=False)
        if 'local_material_id' in mat:
            mat['local_material_id'] = str(uuid.uuid4())
        ar = w / h
        sc = spec.get('scale_landscape', 1.3) if ar > 1.15 else spec.get('scale_square', 1.1) if ar > 0.87 else spec.get('scale_portrait', 1.2)
        if hook_img:
            sc = 1.0
            if spec.get('hook_static'):   # Untold: Hook-Titel darf nicht mitzoomen (sonst aus dem TikTok-Frame)
                seg['common_keyframes'] = []; seg['keyframe_refs'] = []
        if hook_vid:
            sc = spec.get('hook_scale', 1.0)
            seg['common_keyframes'] = []; seg['keyframe_refs'] = []
            seg['volume'] = spec.get('hook_volume', 0.0); seg['last_nonzero_volume'] = 1.0
        seg['source_timerange'] = {'start': US(spec.get('hook_start', 0.0)) if hook_vid else 0, 'duration': s1 - s0}
        seg['target_timerange'] = {'start': s0, 'duration': s1 - s0}
        seg['clip']['scale'] = {'x': sc, 'y': sc}
        seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
        new_v.append(seg)
        print('%6.2f-%6.2f %s %dx%d x%.2f (%s)' % (s0 / 1e6, s1 / 1e6, name, w, h, sc, a))
    vt['segments'] = new_v
    if spec.get('label_png'):  # Untold-Facts-Stil: Namens-Etikett oben (transparentes 1080x1920-PNG) ab Shot label_from
        lp = os.path.expanduser(spec['label_png']); lw, lh = png_size(lp)
        l0 = starts[spec.get('label_from', 1)]; l1 = starts[spec['label_to']] if spec.get('label_to') is not None else total
        seg, mat = clone(clip_tpl)
        mat.update(type='photo', path=lp, material_name=os.path.basename(lp), width=lw, height=lh, duration=10800000000,
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0, has_audio=False)
        if 'local_material_id' in mat:
            mat['local_material_id'] = str(uuid.uuid4())
        canv = {x['id'] for x in m.get('canvases', [])}
        seg['extra_material_refs'] = [r for r in seg['extra_material_refs'] if r not in canv]
        seg['source_timerange'] = {'start': 0, 'duration': l1 - l0}
        seg['target_timerange'] = {'start': l0, 'duration': l1 - l0}
        seg['clip']['scale'] = {'x': 1.0, 'y': 1.0}; seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
        seg['common_keyframes'] = []; seg['keyframe_refs'] = []   # kein Zoom (Vorlage zoomt 1,0→1,27)
        lt = copy.deepcopy(ot[0]); lt['id'] = nid(); lt['segments'] = [seg]; lt['attribute'] = 0
        d['tracks'].insert(d['tracks'].index(ot[0]), lt)
        print('Etikett %s %.2f-%.2f s' % (os.path.basename(lp), l0 / 1e6, l1 / 1e6))
    # Follow-Animation (Overlay) an die gewünschte Stelle
    fa = US(spec.get('follow_at', 45.5))
    # Nutzer 27.11.2026: auffälligere Follow-Animation wie bei den Film-Videos (make_follow.py, weiße Karte mit
    # Profilbild, rotem „+ Folgen“-Knopf und tippender Hand) statt des kleinen Greenscreen-Kombinationsclips.
    fm = os.path.expanduser(spec.get('follow_mov', '~/Movies/TikTok-Footage/Fotos-Assets/follow_fotos.mov'))
    use_mov = spec.get('follow_style', 'film') == 'film' and os.path.exists(fm)
    for t in ot:
        for s in t['segments']:
            if use_mov:
                fdur = US(3.8)
                old = next(x for x in m['videos'] if x['id'] == s['material_id'])
                nm = copy.deepcopy(old); nm.update(id=nid(), path=fm, material_name=os.path.basename(fm), width=960, height=400,
                                                    duration=fdur, has_audio=False, extra_type_option=0, type='video')
                m['videos'].append(nm); s['material_id'] = nm['id']
                drop = {x['id'] for k in ('drafts', 'chromas', 'material_animations', 'placeholder_infos') for x in m.get(k, [])}
                s['extra_material_refs'] = [r for r in s['extra_material_refs'] if r not in drop]
                s['source_timerange'] = {'start': 0, 'duration': fdur}
                s['target_timerange']['duration'] = fdur
                # Nutzer 30.11.2026: Karte muss in den TikTok-Frame passen (Safe Zone ca. x 60–940, y 130–1450 bei
                # 1080x1920; rechts Like/Kommentar-Leiste, unten Caption). 0.76 = sichtbare Karte ~780 px, Mitte bei x≈480.
                sc = spec.get('follow_scale', 0.76)
                s['clip']['scale'] = {'x': sc, 'y': sc}
                s['clip']['transform'] = {'x': spec.get('follow_x', -0.11), 'y': spec.get('follow_y', 0.2734 if spec.get('label_text') else 0.52)}  # Untold: Nutzer-Einstellung 1.12. (unter dem Etikett)   # y>0 = nach oben. Nutzer 30.11.: Karte nie über den Untertiteln (y≈1295) -> oben, sichtbar y≈320–630
            dur = s['target_timerange']['duration']
            s['target_timerange']['start'] = min(fa, total - dur)
    # Stimme
    seg, mat = clone(aseg0)
    mat.update(path=vp, name=os.path.basename(vp), duration=vdur)
    for k in ('local_material_id', 'music_id'):
        if k in mat:
            mat[k] = str(uuid.uuid4())
    seg['source_timerange'] = {'start': 0, 'duration': min(vdur, total)}
    seg['target_timerange'] = {'start': 0, 'duration': min(vdur, total)}
    # Nutzer-Vorlage 0319 hat 8.2 auf der rohen Datei -> umgerechnet wäre das ~-1 LUFS (übersteuert);
    # deshalb auf Ziel-Lautheit (Standard -14 LUFS, TikTok) einstellen
    lv = lufs(vp)
    vol = 10 ** ((spec.get('voice_lufs', -14.0) - lv) / 20) if lv is not None else 1.0
    print('Stimme %.1f LUFS -> Volumen %.2f (Ziel %.1f LUFS)' % (lv or 0, vol, spec.get('voice_lufs', -14.0)))
    seg['volume'] = vol
    seg['last_nonzero_volume'] = vol
    at['segments'] = [seg]
    # Untertitel, lückenlos
    new_t = []; where_new = {}
    if spec.get('hook_image') or spec.get('hook_video') or spec.get('hook_title'):  # im Hook keine Untertitel (wie im Original), erster Untertitel ab Hook-Ende
        hook_end = starts[1]
        subs = [x for x in subs if US(x[1]) >= hook_end - US(0.05)]
    for i, (txt, s, e) in enumerate(subs):
        st = (US(s) if i else 0) if not (spec.get('hook_image') or spec.get('hook_video') or spec.get('hook_title')) else (US(s) if i else starts[1])
        en = US(subs[i + 1][1]) if i + 1 < len(subs) else total
        if en <= st:
            en = st + US(0.1)
        seg, mat = clone(tseg)
        c = json.loads(mat['content'])
        c['text'] = txt
        n16 = len(txt.encode('utf-16-le')) // 2
        for stl in c['styles']:
            stl['range'] = [0, n16]
            if spec.get('sub_size') and not spec.get('sub_box'):
                stl['size'] = spec['sub_size']
            if spec.get('sub_stroke') and not spec.get('sub_box'):  # dickere Kontur, lesbar auf hellen Bildern
                for sk in stl.get('strokes', []):
                    sk['width'] = spec['sub_stroke']
            if spec.get('sub_box'):  # schwarzer Text in weißem Kästchen, ohne Kontur/Schatten
                stl['fill'] = {'content': {'solid': {'color': [0, 0, 0]}, 'render_type': 'solid'}}
                stl['strokes'] = []; stl['shadows'] = []
                stl['size'] = spec.get('sub_size', stl.get('size', 10))
        if spec.get('sub_box'):
            # Hintergrund-Kästchen rendert CapCut nur bei Typ „text“ (wie in „Filme“), nicht bei automatischen Untertiteln
            for stl in c['styles']:
                stl['useLetterColor'] = True
            mat.update(type='text', base_content='', use_effect_default_color=False, add_type=0, operation_type=0,
                       group_id='', recognize_task_id='', recognize_text='', subtitle_keywords=None)
            mat.update(text_color='#000000', has_shadow=False, border_width=0.0, background_color='#FFFFFF',
                       background_alpha=1.0, background_style=1, background_round_radius=spec.get('sub_box_radius', 0.3),
                       background_width=0.14, background_height=0.14, font_size=spec.get('sub_size', mat.get('font_size', 10)),
                       check_flag=(mat.get('check_flag', 7) | 16) & ~8 & ~32)
        if spec.get('sub_size') and not spec.get('sub_box'):
            mat['font_size'] = spec['sub_size']
        if spec.get('sub_stroke') and not spec.get('sub_box'):
            mat['border_width'] = spec['sub_stroke']
        if spec.get('sub_y') is not None:
            seg['clip']['transform'] = {'x': 0.0, 'y': spec['sub_y']}
        mat['content'] = json.dumps(c, ensure_ascii=False)
        mat['recognize_text'] = '' if spec.get('sub_box') else txt
        mat['words'] = {'start_time': [], 'end_time': [], 'text': []}
        seg['target_timerange'] = {'start': st, 'duration': en - st}
        new_t.append(seg); where_new[seg['material_id']] = mat
    tt['segments'] = new_t
    if spec.get('sub_box'):
        tt['flag'] = 0

    def box_text(txt, t0, t1, y, size, radius=0.3):
        """Echter CapCut-Text: schwarze Schrift in weißem, abgerundetem Kasten (Kasten nur mit check_flag-Bit 16)."""
        seg, mat = clone(tseg)
        c = json.loads(mat['content']); c['text'] = txt
        n16 = len(txt.encode('utf-16-le')) // 2
        for stl in c['styles']:
            stl['range'] = [0, n16]; stl['size'] = size; stl['useLetterColor'] = True
            stl['fill'] = {'content': {'solid': {'color': [0, 0, 0]}, 'render_type': 'solid'}}
            stl['strokes'] = []; stl['shadows'] = []
        c['styles'] = c['styles'][:1]
        mat.update(type='text', base_content='', use_effect_default_color=False, add_type=0, operation_type=0, group_id='',
                   recognize_task_id='', recognize_text='', subtitle_keywords=None, text_color='#000000', has_shadow=False,
                   border_width=0.0, background_color='#FFFFFF', background_alpha=1.0, background_style=1,
                   background_round_radius=radius, background_width=0.14, background_height=0.14,
                   background_horizontal_offset=0.0, background_vertical_offset=0.0, font_size=size,
                   check_flag=(mat.get('check_flag', 7) | 16) & ~8 & ~32, alignment=1,
                   words={'start_time': [], 'end_time': [], 'text': []}, content=json.dumps(c, ensure_ascii=False))
        seg['target_timerange'] = {'start': t0, 'duration': t1 - t0}
        seg['clip']['scale'] = {'x': 1.0, 'y': 1.0}; seg['clip']['transform'] = {'x': 0.0, 'y': y}
        seg['common_keyframes'] = []; seg['keyframe_refs'] = []
        nt = copy.deepcopy(tt); nt['id'] = nid(); nt['flag'] = 0; nt['segments'] = [seg]
        d['tracks'].append(nt)
        return seg

    if spec.get('hook_title'):   # y>0 = nach oben; Original: Kasten knapp unter der Mitte
        box_text(spec['hook_title'], 0, starts[1], spec.get('hook_title_y', 0.5896), spec.get('hook_title_size', 7.5))  # Nutzer-Einstellung 1.12. (Untold-02)
        print('Hook-Titel (CapCut-Text): %r' % spec['hook_title'])
    if spec.get('label_text'):   # Namens-Etikett oben im TikTok-Frame (y≈232 px)
        l0 = starts[spec.get('label_from', 1)]
        box_text(spec['label_text'], l0, total, spec.get('label_y', 0.5358), spec.get('label_size', 7.5))  # Nutzer-Einstellung 1.12. (Untold-02)
        print('Etikett (CapCut-Text): %r ab %.2f s' % (spec['label_text'], l0 / 1e6))
    if spec.get('sub_png'):
        # Untold-Stil (30.11.): CapCut zeichnet das weiße Text-Kästchen per JSON nicht (im Editor mehrfach geprüft) ->
        # jeder Untertitel als transparentes 1080x1920-PNG (weißes Kästchen, schwarze Helvetica Bold) auf eigener Overlay-Spur
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import make_untold_assets as mua
        from PIL import Image
        sdir = os.path.join(os.path.dirname(os.path.expanduser(spec['label_png'] if spec.get('label_png') else spec['words'])), 'subs_png')
        os.makedirs(sdir, exist_ok=True)
        cy = spec.get('sub_png_cy', 1295); fsz = spec.get('sub_png_size', 50)
        st_segs = []
        for j, sg in enumerate(new_t):
            txt = json.loads(where_new[sg['material_id']]['content'])['text']
            fp = os.path.join(sdir, 's%03d.png' % j)
            c = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0)); mua.box(c, txt, cy, fsz, 860); c.save(fp)
            seg, mat = clone(clip_tpl)
            mat.update(type='photo', path=fp, material_name=os.path.basename(fp), width=1080, height=1920, duration=10800000000,
                       crop=dict(FULL), crop_ratio='free', crop_scale=1.0, has_audio=False)
            if 'local_material_id' in mat:
                mat['local_material_id'] = str(uuid.uuid4())
            canv = {x['id'] for x in m.get('canvases', [])}
            seg['extra_material_refs'] = [r for r in seg['extra_material_refs'] if r not in canv]
            tr = sg['target_timerange']
            seg['source_timerange'] = {'start': 0, 'duration': tr['duration']}
            seg['target_timerange'] = dict(tr)
            seg['clip']['scale'] = {'x': 1.0, 'y': 1.0}; seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
            seg['common_keyframes'] = []; seg['keyframe_refs'] = []
            st_segs.append(seg)
        sbt = copy.deepcopy(ot[0]); sbt['id'] = nid(); sbt['segments'] = st_segs; sbt['attribute'] = 0
        d['tracks'].insert(d['tracks'].index(ot[0]), sbt)
        d['tracks'].remove(tt)
        print('Untertitel als PNG: %d Stück in %s' % (len(st_segs), sdir))
    # Aufräumen: unbenutzte Materialien der Vorlage weg
    used = {s['material_id'] for tk in d['tracks'] for s in tk['segments']}
    refs = {r for tk in d['tracks'] for s in tk['segments'] for r in s['extra_material_refs']}
    for k in ('videos', 'texts', 'audios'):
        m[k] = [x for x in m[k] if x['id'] in used]
    for k, l in m.items():
        if isinstance(l, list) and k not in ('videos', 'texts', 'audios', 'drafts') and l and isinstance(l[0], dict) and 'id' in l[0]:
            m[k] = [x for x in l if x['id'] in refs or x['id'] in used]
    d['duration'] = total
    # Profilbild im Follow-Kombinationsclip (Vorlage 0319: IMG_1396 (1).JPG, 1024x784) ersetzen
    av = os.path.expanduser(spec.get('avatar', '~/Movies/TikTok-Footage/Fotos-Assets/profilbild_kamera.jpg'))
    if os.path.exists(av):
        for sub in m.get('drafts', []):
            for v in sub.get('draft', {}).get('materials', {}).get('videos', []):
                if 'IMG_1396' in v.get('path', '') or v.get('path') == av:
                    v['path'] = av
                    v['material_name'] = os.path.basename(av)
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for base in [proj] + glob.glob(os.path.join(proj, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    # Medienliste im Projekt: nur noch die eigenen Dateien (geerbte Vorlagen-Medien raus)
    mp = os.path.join(proj, 'draft_meta_info.json')
    mi = json.load(open(mp))
    paths = {x.get('path') for x in m['videos'] + m['audios']}
    for grp in mi.get('draft_materials', []):
        if isinstance(grp.get('value'), list):
            grp['value'] = [v for v in grp['value'] if v.get('file_Path') in paths]
    mi['tm_duration'] = total
    mi['tm_draft_modified'] = int(time.time() * 1e6)
    json.dump(mi, open(mp, 'w'), ensure_ascii=False)
    print('OK', spec['project'], 'Länge %.2f s, %d Fotos, %d Untertitel, Follow bei %.1f s' % (total / 1e6, len(new_v), len(new_t), fa / 1e6))


if __name__ == '__main__':
    main(json.load(open(sys.argv[1])), '--register' in sys.argv)
