"""Baut ein Musik-Voiceover-Video IM Projekt "Musik" neu (Stil der Vorlage: Hook, ~1,3-s-Schnitte, Wort-Untertitel).
Aufruf: python3 build_musik.py spec.json
spec: {
  "project": "Musik",
  "voice": "<wav/mp3 ohne Pausen>",
  "words": "<json [{w,s,e}] Wortzeiten in Sekunden, passend zu voice>",
  "fix": {"Eli Otto": "ElyOtto", ...},          # Ersetzungen im Untertiteltext (optional)
  "hook": ["<datei>", startSek, dauerSek],       # stumm, Hochkant wird eingepasst
  "clip_len": 1.35,
  "blocks": [["<Anfang des nächsten Satzes>" | "END", [["<datei im footage-ordner>", startSek, xVersatz, volumen], ...]], ...],
  "footage": "<ordner>"
}
Jeder Block läuft vom Ende des vorigen (bzw. Hook-Ende) bis zum Anker-Text (Untertitel-Start) und wird in ~clip_len-Schnitte
geteilt, die immer auf einem Untertitel-Start liegen (Nutzerregel 19.11.2026). Untertitel: max. 2 Wörter, im Hook 1 Wort;
die Quellen werden reihum benutzt, jede läuft beim nächsten Einsatz weiter. CapCut vorher zur Startseite schalten.
Vorher-Stand: Sicherung in ~/Movies/TikTok-Footage/Projekt-Backups/.
"""
import json, os, sys, uuid, subprocess, copy, time, glob, shutil, re

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
FR = 1_000_000 / 30
US = lambda s: int(round(round(s * 1e6 / FR) * FR))  # auf 30-fps-Frames runden


def nid():
    return str(uuid.uuid4()).upper()


def probe(p):
    out = subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-show_entries',
                                   'stream=codec_type,width,height:format=duration', '-of', 'json', p])
    j = json.loads(out)
    v = [s for s in j['streams'] if s['codec_type'] == 'video']
    a = any(s['codec_type'] == 'audio' for s in j['streams'])
    return (v[0]['width'], v[0]['height']) if v else (0, 0), int(float(j['format']['duration']) * 1e6), a


def chunks(words, fix, hook_s=0.0):
    """1-2 Wörter je Untertitel (im Hook 1), Satzzeichen weg, Ersetzungen anwenden."""
    toks = []
    for x in words:  # Whisper trennt Bindestrich-Wörter ("Online" + "-Unterricht") -> zusammenführen
        if toks and x['w'].lstrip().startswith('-'):
            toks[-1]['w'] = toks[-1]['w'].rstrip() + x['w'].strip(); toks[-1]['e'] = x['e']
        else:
            toks.append(dict(x))
    for a, b in fix.items():
        # (Mehr-)Wort-Ersetzung, Wörter werden zusammengeführt
        parts = a.split()
        i = 0
        while i <= len(toks) - len(parts):
            seq = [re.sub(r'[.,!?;:]', '', toks[i + k]['w'].strip()) for k in range(len(parts))]
            if seq == parts:
                tail = re.sub(r'^[^.,!?;:]*', '', toks[i + len(parts) - 1]['w'].strip())
                toks[i]['w'] = b + tail
                toks[i]['e'] = toks[i + len(parts) - 1]['e']
                del toks[i + 1:i + len(parts)]
            i += 1
    # Nutzerregel 19.11.2026: max. 2 Wörter je Untertitel, im Hook genau 1 Wort
    out, cur = [], []
    for t in toks:
        w = t['w'].strip()
        cur.append(t)
        clean = ' '.join(re.sub(r'[.,!?;:"]', '', x['w'].strip()) for x in cur)
        end_punct = w[-1] in '.,!?;:'
        in_hook = cur[0]['s'] < hook_s
        if in_hook or end_punct or len(cur) == 2 or len(clean) >= 14 or len(w) >= 10:
            out.append((clean, cur[0]['s'], cur[-1]['e'])); cur = []
    if cur:
        out.append((' '.join(re.sub(r'[.,!?;:"]', '', x['w'].strip()) for x in cur), cur[0]['s'], cur[-1]['e']))
    return out


def main(spec):
    proj = os.path.join(ROOT, spec['project'])
    bk = os.path.expanduser('~/Movies/TikTok-Footage/Projekt-Backups/%s_%s' % (spec['project'], time.strftime('%Y%m%d-%H%M%S')))
    shutil.copytree(proj, bk)
    print('Backup', bk)
    d = json.load(open(os.path.join(proj, 'draft_info.json')))
    keep_id = d['id']
    m = d['materials']
    where = {}
    for k, lst in m.items():
        if isinstance(lst, list):
            for x in lst:
                if isinstance(x, dict) and 'id' in x:
                    where[x['id']] = (k, x)
    tr = {t['type']: t for t in d['tracks']}
    vt, tt, at = tr['video'], tr['text'], tr['audio']
    vsegs = sorted(vt['segments'], key=lambda s: s['target_timerange']['start'])
    tseg0 = sorted(tt['segments'], key=lambda s: s['target_timerange']['start'])[1]
    aseg0 = at['segments'][0]
    hook_tpl, clip_tpl = vsegs[0], vsegs[1]

    def clone(seg_tpl):
        seg = copy.deepcopy(seg_tpl)
        seg['id'] = nid()
        refs = []
        for r in seg['extra_material_refs']:
            if r in where:
                k, x = where[r]
                y = copy.deepcopy(x); y['id'] = nid()
                m[k].append(y); refs.append(y['id'])
        seg['extra_material_refs'] = refs
        k, x = where[seg['material_id']]
        y = copy.deepcopy(x); y['id'] = nid()
        m[k].append(y)
        seg['material_id'] = y['id']
        return seg, y

    def set_media(mat, path):
        (w, h), dur, _ = probe(path)
        mat.update(path=path, material_name=os.path.basename(path), width=w, height=h, duration=dur,
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        for k in ('unique_id',):
            if k in mat:
                mat[k] = uuid.uuid4().hex
        if 'local_material_id' in mat:
            mat['local_material_id'] = str(uuid.uuid4())
        return w, h, dur

    # Untertitel zuerst: ihre Startzeiten sind die Schnittpunkte der Clips (Nutzerregel 19.11.2026)
    hp, hs, hd = spec['hook']
    # Nutzer 24.11. + 27.11.2026: Möwen-Clip ("Entenclip") NIE als Hook – harte Sperre
    if any(x in os.path.basename(hp).lower() for x in ('seagull', 'moewe', 'möwe', 'gull')):
        raise SystemExit('Hook gesperrt (Möwe/Ente, Nutzer: nie wieder): ' + hp)
    vp = os.path.expanduser(spec['voice'])
    _, vdur, _ = probe(vp)
    total = US(vdur / 1e6)
    words = json.load(open(os.path.expanduser(spec['words'])))
    ch = chunks(words, spec.get('fix', {}), hook_s=hd)
    cs = [US(s) for _, s, _ in ch]
    cs[0] = 0
    norm = lambda x: re.sub(r'[^a-zäöüß0-9 ]', '', x.lower()).split()

    def anchor(a):
        if a == 'END':
            return total
        if isinstance(a, (int, float)):
            return min(cs, key=lambda c: abs(c - US(a)))
        key = norm(a)
        flat = [(i, w) for i, (txt, _, _) in enumerate(ch) for w in norm(txt)]
        for j in range(len(flat) - len(key) + 1):
            if [w for _, w in flat[j:j + len(key)]] == key:
                return cs[flat[j][0]]
        raise SystemExit('Anker nicht gefunden: %s' % a)

    new_v = []
    # Hook (endet auf einem Untertitel-Start nahe dauerSek)
    hook_end = min(cs[1:], key=lambda c: abs(c - US(hd)))
    seg, mat = clone(hook_tpl)
    w, h, dur = set_media(mat, os.path.expanduser(hp))
    seg['source_timerange'] = {'start': US(hs), 'duration': hook_end}
    seg['target_timerange'] = {'start': 0, 'duration': hook_end}
    sc = max(1080 / w, 1920 / h) / min(1080 / w, 1920 / h) if w and h else 1.0  # Bild füllen
    seg['clip']['scale'] = {'x': sc, 'y': sc}; seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
    seg['volume'] = 0.0
    new_v.append(seg); t = hook_end
    # Nutzer 24.11.2026: Hook darf keinen Schnitt/keine Schwarzblende enthalten (Huhn-Clip lief 0,2 s in Schwarz)
    try:
        hpath = os.path.expanduser(hp)
        r = subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-v', 'info', '-ss', str(hs), '-t', str(hook_end / 1e6), '-i', hpath,
                            '-an', '-vf', "setpts=PTS-STARTPTS,blackdetect=d=0.04:pix_th=0.12,select='gt(scene,0.3)',showinfo", '-f', 'null', '-'],
                           capture_output=True, text=True, timeout=120)
        bad = re.findall(r'pts_time:([0-9.]+)', r.stderr) + re.findall(r'black_start:([0-9.]+)', r.stderr)
        if bad:
            print('WARNUNG Hook: Schnitt/Schwarz bei %s s (relativ zum Hook-Start %.2f) – Hook-Start verschieben' % (', '.join(sorted(set(bad))), hs))
    except Exception as e:
        print('Hook-Prüfung übersprungen:', e)
    # Blöcke: Ende = Text-Anker (Beginn des nächsten Satzes) oder "END"; Schnitte nur auf Untertitel-Starts
    foot = os.path.expanduser(spec['footage'])
    pos = {}
    cl = spec.get('clip_len', 1.35)
    MIN = US(0.6)
    log = []
    faces, cursor = {}, {}

    def fdata(p):
        if p not in faces:
            fp = p + '.faces.json'
            assert os.path.exists(fp), 'erst face_scan laufen lassen: ' + fp
            faces[p] = json.load(open(fp))
        return faces[p]

    NOFACE = spec.get('noface_prefix')  # z. B. "an_": Anime/Grafik – Gesichtserkennung greift nicht, nur Qualität + Szenen

    NOFACE_LIST = set(spec.get('noface', []))  # einzelne Quellen ohne Gesichtsprüfung (z. B. animierte Musikvideos des Künstlers)

    def nf(p):
        b = os.path.basename(p)
        return (bool(NOFACE) and b.startswith(NOFACE)) or b[:-4] in NOFACE_LIST

    def good(smp, p=''):  # genau 1 Gesicht, groß genug, nicht am Rand (Splitscreens)
        if nf(p):
            return True
        fs = smp['faces']
        return len(fs) == 1 and spec.get('min_face', 0.05) <= fs[0][2] <= spec.get('max_face', 0.25) and 0.25 <= fs[0][0] <= 0.75  # zu nah = nur Haut im 9:16-Ausschnitt

    quals = {}

    lagd = {}

    def lags(p):
        if p not in lagd:
            lp = p + '.lag.json'
            lagd[p] = json.load(open(lp)) if os.path.exists(lp) else None
        return lagd[p]

    def ok_q(p, t0, t1):
        """Bild sauber? kein S/W, nicht dunkel, keine schwarzen Ränder (qual_scan.py -> <datei>.qual.json)."""
        if p not in quals:
            qp = p + '.qual.json'
            if os.path.exists(qp):
                j = json.load(open(qp))
                quals[p] = ({round(x['t'] * 2): x for x in j['samples']}, j.get('cuts', []))
            else:
                quals[p] = None
        if quals[p] is None:
            return True
        q, cuts = quals[p]
        lg = lags(p)  # Nutzer 24.11.: keine laggenden Clips (lag_scan.py)
        if lg is not None:
            if lg['h'] < spec.get('min_h', 1080) and os.path.basename(p)[:-4] not in spec.get('min_h_ok', []):  # Nutzer 24.11.: keine niedrige Auflösung
                return False
            mg = spec.get('max_gap', 0.09)
            if os.path.basename(p)[:-4] not in spec.get('lag_ok', []) and \
                    any(x['gap'] > mg for x in lg['bins'][int(t0 * 2):int(t1 * 2) + 1]):  # lag_ok: Doku-Quellen mit Standbildern (kein Ruckeln, nur Stillstand)
                return False
        if any(t0 - 0.05 < c < t1 + 0.05 for c in cuts):  # kein Szenenwechsel im Clip
            return False
        for k in range(int(t0 * 2), int(t1 * 2) + 1):
            x = q.get(k)
            bo = os.path.basename(p)[:-4] in spec.get('bars_ok', [])  # dunkle Bühnenränder außerhalb des 9:16-Ausschnitts
            if x and (x['sat'] < 4 or x['y'] < 35 or x['y'] > 200 or (not bo and (x['bw'] < 0.97 or x['bh'] < 0.97))):
                return False
        return True

    used = {}

    BAN = spec.get('ban', {})

    def banned(p, t0, t1):
        return any(a < t1 and t0 < b for a, b in BAN.get(os.path.basename(p)[:-4], []))

    def face_pick(p, ln, dur):
        """Freie Stelle mit genau 1 Person; jede Stelle nur einmal. None, wenn die Quelle erschöpft ist."""
        fd = fdata(p); st = fd['step']; smp = fd['samples']
        need = int((ln / 1e6) / st) + 2
        u = used.setdefault(p, set())
        c0 = cursor.get(p, 0)
        order = list(range(c0, len(smp) - need)) + list(range(0, min(c0, len(smp) - need)))
        for k in order:
            if banned(p, smp[k]['t'], smp[min(k + need, len(smp) - 1)]['t']):  # spec["ban"]: falsche Person/Text an dieser Stelle
                continue
            if not u.intersection(range(k, k + need)) and all(good(x, p) for x in smp[k:k + need]) \
                    and ok_q(p, smp[k]['t'], smp[k]['t'] + ln / 1e6):
                u.update(range(k, k + need))
                cursor[p] = k + need + int(2.5 / st)  # etwas Abstand für Abwechslung
                return US(smp[k]['t'] + 0.05)
        return None

    def face_x(p, start, ln, sc):
        if nf(p):
            return 0.0
        fd = fdata(p)
        xs = [x['faces'][0][0] for x in fd['samples']
              if start / 1e6 - 0.3 <= x['t'] <= (start + ln) / 1e6 + 0.3 and len(x['faces']) >= 1]
        if not xs:
            return 0.0
        cx = sum(xs) / len(xs)
        disp = 1080 * sc  # angezeigte Breite in px bei 1080 Canvas-Breite
        lim = (disp - 1080) / 1080
        return round(max(-lim, min(lim, (0.5 - cx) * disp / 540)), 3)
    uses, last = {}, [None]
    # Nutzer 24.11.2026: Abschnitte eines Videos (<name>_1.._N aus lf_process/Zerlegung) sind EINE Quelle –
    # nie direkt hintereinander, und dieselbe Basis erst wieder nach mehreren anderen Clips.
    base = lambda q: re.sub(r'_\d+$', '', q) if q else q
    recent, buses = [], {}
    GAP = spec.get('src_gap', 4)
    pool_rr = {k: list(v) for k, v in spec.items() if k.startswith('pool') and isinstance(v, list) and k != 'pool_skip'}
    vibe_q = sorted(spec.get('vibe', []))
    for end, srcs in spec['blocks']:
        end_us = anchor(end)
        assert end_us > t, ('Block-Anker liegt vor dem Blockanfang', end)
        span = end_us - t
        n = max(1, round(span / 1e6 / cl))
        cand = [c for c in cs if t + MIN <= c <= end_us - MIN]
        bounds, prev = [t], t
        for i in range(1, n):
            target = t + span * i / n
            ok = [c for c in cand if c - prev >= MIN]
            if not ok:
                break
            best = min(ok, key=lambda c: abs(c - target))
            if bounds and best == bounds[-1]:
                continue
            bounds.append(best); prev = best
        bounds.append(end_us)
        for i in range(len(bounds) - 1):
            f, s0, xo, vol = srcs[i % len(srcs)]
            ln = bounds[i + 1] - bounds[i]
            # Nutzer 25.11.2026: Stimmungs-Clips der Vorlage (tanzendes Kind blaue Jacke, Klavier) immer einstreuen.
            # spec "vibe": [[zeitSek, "<datei>", startSek, xVersatz], ...] -> erster Schnitt ab zeitSek wird dieser Clip.
            while vibe_q and bounds[i] >= US(vibe_q[0][0]):
                vz = vibe_q.pop(0)
                if base(vz[1]) != base(last[0]):
                    f, s0, xo, vol = vz[1], vz[2], vz[3], 0
                    break
            if not f.startswith('POOL') and base(f) == base(last[0]) and spec.get('pool'):  # nie 2x hintereinander dieselbe Quelle
                f, s0 = 'POOL', 'auto'
            if f.startswith('POOL'):  # POOL -> spec['pool'], POOL2 -> spec['pool2'] …
                # Pool erschöpft -> anderer Pool aus demselben Block (z. B. POOL2) als Ersatz
                pks = [f.lower()] + [x[0].lower() for x in srcs if x[0].startswith('POOL') and x[0].lower() != f.lower()]
                mu = spec.get('max_use', 2)
                found = False
                for pk in pks:
                    PL = spec[pk]; rr = pool_rr[pk]  # Nutzer 19.11.2026: jede Quelle nur 1-2x -> am wenigsten benutzte Quelle mit freier Stelle
                    order = sorted([q for q in PL if uses.get(q, 0) < spec.get('max_use_src', {}).get(q, mu) and base(q) != base(last[0]) and buses.get(base(q), 0) < spec.get('max_use_base_src', {}).get(base(q), spec.get('max_use_base', 3))],  # Nutzer 24.11.: nicht dieselben Clips das ganze Video -> je Video (alle Abschnitte zusammen) max. 3x  # max_use_src: Ausnahme je Quelle
                                   key=lambda q: (base(q) in recent[-GAP:], uses.get(q, 0), buses.get(base(q), 0), rr.index(q)))
                    if spec.get('reserve', False):  # Notreserve nur auf Wunsch (Nutzer: Quelle wirklich max. 2x)
                        order += sorted([q for q in PL if uses.get(q, 0) == mu and base(q) != base(last[0])],
                                        key=lambda q: rr.index(q))
                    for q in order:
                        st_ = face_pick(os.path.join(foot, q + '.mp4'), ln, None)
                        if st_ is not None:
                            f, s0 = q, st_ / 1e6; rr.remove(q); rr.append(q); found = True
                            break
                    if found:
                        break
                if not found:
                    raise SystemExit('%s erschöpft (%.2f s, Cliplänge %.2f s) – mehr Clips laden; Nutzung: %s' % ('/'.join(pks), bounds[i] / 1e6, ln / 1e6, {q: uses.get(q, 0) for pk in pks for q in spec[pk]}))
            p = os.path.join(foot, f + '.mp4')
            uses[f] = uses.get(f, 0) + 1; last[0] = f
            recent.append(base(f)); buses[base(f)] = buses.get(base(f), 0) + 1
            seg, mat = clone(clip_tpl)
            w, h, dur = set_media(mat, p)
            sc = (1920 / 1080) * (w / h) if w and h else 3.15  # 16:9 -> 3.15 wie Vorlage
            if s0 == 'auto':  # Stelle mit genau einer Person suchen (face_scan.swift -> <datei>.faces.json)
                start = face_pick(p, ln, dur)
                for fb in ([] if start is not None else spec.get('fallback', [])):  # Quelle erschöpft -> Ersatz
                    p2 = os.path.join(foot, fb + '.mp4')
                    start = face_pick(p2, ln, None)
                    if start is not None:
                        f, p, vol = fb, p2, 0
                        w, h, dur = set_media(mat, p)
                        sc = (1920 / 1080) * (w / h) if w and h else 3.15
                        break
                if start is None:
                    raise SystemExit('keine freie Stelle mit 1 Person für %s (%.2f s)' % (f, ln / 1e6))
            else:
                start = pos.get((f, s0), US(s0))
                if start + ln > dur:
                    start = max(0, dur - ln - US(0.1))
                pos[(f, s0)] = start + ln + US(0.2)
                if not ok_q(p, start / 1e6, (start + ln) / 1e6):
                    print('WARNUNG: %s ab %.2f s hat S/W, Dunkel oder schwarze Ränder' % (f, start / 1e6))
            if xo == 'face':
                xo = face_x(p, start, ln, sc)
            seg['source_timerange'] = {'start': start, 'duration': ln}
            seg['target_timerange'] = {'start': bounds[i], 'duration': ln}
            seg['clip']['scale'] = {'x': sc, 'y': sc}
            seg['clip']['transform'] = {'x': float(xo), 'y': 0.0}
            log.append('%6.2f %-18s src %6.2f x %+.2f' % (bounds[i] / 1e6, f, start / 1e6, float(xo)))
            seg['volume'] = float(vol)
            if vol:
                seg['last_nonzero_volume'] = float(vol)
            new_v.append(seg)
        t = end_us
    print('Nutzung je Quelle:', ', '.join('%s %d' % kv for kv in sorted(uses.items(), key=lambda kv: -kv[1])))
    open(os.path.join(foot, 'schnittliste.txt'), 'w').write('\n'.join(log) + '\n')
    assert t == total, 'letzter Block muss "END" sein'
    vt['segments'] = new_v
    # Audio: eine Stimme ohne Pausen
    seg, mat = clone(aseg0)
    mat.update(path=vp, name=os.path.basename(vp), duration=vdur)
    if 'local_material_id' in mat:
        mat['local_material_id'] = str(uuid.uuid4())
    if 'music_id' in mat:
        mat['music_id'] = str(uuid.uuid4())
    vl = min(vdur, total)
    seg['source_timerange'] = {'start': 0, 'duration': vl}
    seg['target_timerange'] = {'start': 0, 'duration': vl}
    seg['volume'] = float(spec.get('voice_volume', 0.31600967049598694))  # Nutzer 02.12. (nach Pumped Up Kicks): Stimme auf 31,6 % gestellt, gilt für alle Musik-Videos (vorher 44,4 %)
    at['segments'] = [seg]
    # Untertitel (lückenlos bis zum nächsten)
    new_t = []
    for i, (txt, s, e) in enumerate(ch):
        st = cs[i]
        en = cs[i + 1] if i + 1 < len(ch) else total
        seg, mat = clone(tseg0)
        c = json.loads(mat['content'])
        c['text'] = txt
        n16 = len(txt.encode('utf-16-le')) // 2
        for stl in c['styles']:
            stl['range'] = [0, n16]
        mat['content'] = json.dumps(c, ensure_ascii=False)
        # Nutzer 02.12.: keine Auto-Untertitel (CapCut-Pro-Hinweis) -> normale, selbst gesetzte Texte
        mat['type'] = 'text'
        mat['recognize_text'] = ''
        mat['recognize_task_id'] = ''
        mat['recognize_type'] = 0
        mat['group_id'] = ''
        mat['add_type'] = 0
        mat['base_content'] = ''
        mat['language'] = ''
        mat['words'] = {'start_time': [], 'end_time': [], 'text': []}
        mat['current_words'] = {'start_time': [], 'end_time': [], 'text': []}
        seg['target_timerange'] = {'start': st, 'duration': en - st}
        new_t.append(seg)
    tt['segments'] = new_t
    tt['flag'] = 0  # normale Textspur statt Untertitelspur
    d.setdefault('config', {})['subtitle_taskinfo'] = []
    d['config']['subtitle_recognition_id'] = ''
    # unbenutzte Video/Text/Audio-Materialien entfernen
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
    print('OK', spec['project'], 'Länge %.2f s, %d Clips, %d Untertitel' % (total / 1e6, len(new_v), len(new_t)))


if __name__ == '__main__':
    main(json.load(open(sys.argv[1])))
