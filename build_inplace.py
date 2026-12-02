"""Baut ein Listenvideo IM SELBEN CapCut-Projekt um (kein neues Projekt), mit beliebig vielen Einträgen.
Aufruf: python3 build_inplace.py spec.json [projektordner]
spec: {"project": "Filme Laengste", "footage": "<ordner>", "title": "...", "sub": "...",
       "entries": [["Datei ohne .mp4", startSek, "Name", "Wert"], ...]}   # Name mit \n = zweizeilig
Voraussetzung: Projekt hat den Aufbau von "Games Entwicklungszeit" (Spur 0 Video: 6 Intro + Einträge,
Spur 1 Titel+Namen, Spur 2 Untertitel+Werte, Spur 3 Musik). Intro, Musik, Gesamtlänge bleiben.
CapCut vorher zur Startseite schalten. Vorheriger Stand wird als draft_info.prev-<zeit>.json gesichert.
"""
import json, os, sys, uuid, subprocess, copy, time, glob

ROOT = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
FR = 1_000_000 / 30
FULL = {'upper_left_x': 0.0, 'upper_left_y': 0.0, 'upper_right_x': 1.0, 'upper_right_y': 0.0,
        'lower_left_x': 0.0, 'lower_left_y': 1.0, 'lower_right_x': 1.0, 'lower_right_y': 1.0}
TARGET_H = 1080 * 2.8860799873546985 * 818 / 1920
NAME_Y1, NAME_Y2 = 0.10416666666666669, 0.17


def probe(p):
    out = subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-select_streams', 'v:0',
                                   '-show_entries', 'stream=width,height:format=duration', '-of', 'json', p])
    j = json.loads(out)
    return j['streams'][0]['width'], j['streams'][0]['height'], int(float(j['format']['duration']) * 1e6)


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
    """Kopiert Segment samt Hauptmaterial und extra_material_refs mit neuen IDs."""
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


def main(spec, proj=None):
    dst = proj or os.path.join(ROOT, spec['project'])
    p0 = os.path.join(dst, 'draft_info.json')
    d = json.load(open(p0))
    keep_id = d['id']
    open(os.path.join(dst, time.strftime('draft_info.prev-%Y%m%d-%H%M%S.json')), 'w').write(json.dumps(d, ensure_ascii=False))
    tracks = d['tracks']
    key = lambda s: s['target_timerange']['start']
    for t in tracks[:3]:
        t['segments'].sort(key=key)
    entries = spec['entries']
    n = len(entries)
    v, t1, t2 = tracks[0]['segments'], tracks[1]['segments'], tracks[2]['segments']
    have = len(v) - 6
    assert have >= 1 and len(t1) == len(t2) == have + 1
    while have < n:
        v.append(clone_seg(d, v[-1])); t1.append(clone_seg(d, t1[-1])); t2.append(clone_seg(d, t2[-1])); have += 1
    while have > n:
        v.pop(); t1.pop(); t2.pop(); have -= 1
    start0 = v[6]['target_timerange']['start']
    end = v[-1]['target_timerange']['start'] + v[-1]['target_timerange']['duration']
    span = end - start0
    bounds = [start0 + int(round(i * span / n / FR) * FR) for i in range(n)] + [end]
    vids = {x['id']: x for x in d['materials']['videos']}
    texts = {x['id']: x for x in d['materials']['texts']}
    foot = os.path.expanduser(spec['footage'])
    for i, (f, s, name, val) in enumerate(entries):
        st, ln = bounds[i], bounds[i + 1] - bounds[i]
        for seg in (v[6 + i], t1[1 + i], t2[1 + i]):
            seg['target_timerange'] = {'start': st, 'duration': ln}
        seg = v[6 + i]
        p = os.path.join(foot, f + '.mp4')
        w, h, dur = probe(p)
        assert s * 1e6 + ln <= dur, (f, 'Clip zu kurz')
        mat = vids[seg['material_id']]
        mat.update(path=p, material_name=os.path.basename(p), width=w, height=h, duration=dur,
                   unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()),
                   crop=dict(FULL), crop_ratio='free', crop_scale=1.0)
        seg['source_timerange'] = {'start': int(s * 1e6), 'duration': ln}
        sc = TARGET_H * w / (1080 * h)
        seg['clip']['scale'] = {'x': sc, 'y': sc}
        seg['clip']['transform'] = {'x': 0.0, 'y': 0.0}
        set_text(texts[t1[1 + i]['material_id']], name)
        t1[1 + i]['clip']['transform']['y'] = NAME_Y2 if '\n' in name else NAME_Y1
        set_text(texts[t2[1 + i]['material_id']], val)
    set_text(texts[t1[0]['material_id']], spec['title'])
    set_text(texts[t2[0]['material_id']], spec['sub'])
    d['duration'] = max(d['duration'], end)
    assert d['id'] == keep_id
    out = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    for base in [dst] + glob.glob(os.path.join(dst, 'Timelines', '*') + '/'):
        for fn in ('draft_info.json', 'draft_info.json.bak', 'template-2.tmp'):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                open(fp, 'w').write(out)
    print('OK', dst, n, 'Einträge, je', round(span / n / 1e6, 2), 's')


main(json.load(open(sys.argv[1])), sys.argv[2] if len(sys.argv) > 2 else None)
