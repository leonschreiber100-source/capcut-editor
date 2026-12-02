"""Grobe ffmpeg-Vorschau eines „Seltene Fotos“-Projekts (nachgebaut wie CapCut: Unschärfe-Hintergrund, Foto, Untertitel,
Follow-Animation mit Profilbild). Aufruf: python3 preview_fotos.py <Projektname> <footage-ordner> [voice.wav]
Ausgabe: <footage>/vorschau_0319stil.mp4 (540x960)."""
import json, os, sys, subprocess, cv2
proj, fd = sys.argv[1], os.path.expanduser(sys.argv[2])
voice = sys.argv[3] if len(sys.argv) > 3 else os.path.join(fd, 'voice_cut.wav')
FF = os.path.expanduser('~/bin/ffmpeg')
G = '/Applications/TikTok 4K Green+Bluescreen Follow Animation Template [Super Duper MEGA ULTRA QUALITY 4K UHD!!!1!].mp4'
P = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft/%s/draft_info.json' % proj)
d = json.load(open(P)); m = d['materials']; vids = {x['id']: x for x in m['videos']}; tx = {x['id']: x for x in m['texts']}
vt = [t for t in d['tracks'] if t['type'] == 'video' and t.get('attribute') == 1][0]
os.makedirs(os.path.join(fd, 'prev'), exist_ok=True); L = []
vtr = [t for t in d['tracks'] if t['type'] == 'video']
lab = [t['segments'][0] for t in vtr[1:-1] if len(t['segments']) == 1 and vids[t['segments'][0]['material_id']]['path'].endswith('.png')]
subt = [t for t in vtr[1:-1] if len(t['segments']) > 1 and vids[t['segments'][0]['material_id']]['path'].endswith('.png')]
lab = (cv2.imread(vids[lab[0]['material_id']]['path'], cv2.IMREAD_UNCHANGED), lab[0]['target_timerange']['start'],
       lab[0]['target_timerange']['start'] + lab[0]['target_timerange']['duration']) if lab else None
# Kasten-Texte (check_flag-Bit 16: echter CapCut-Text mit weißem Kasten) -> für die Vorschau mit PIL nachgezeichnet
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_untold_assets as mua
from PIL import Image
import numpy as np
boxes = []
for t in d['tracks']:
    if t['type'] != 'text':
        continue
    for s in t['segments']:
        mt = tx[s['material_id']]
        if mt.get('check_flag', 0) & 16 and mt.get('background_alpha', 0) > 0:
            cimg = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0))
            mua.box(cimg, json.loads(mt['content'])['text'], 960 - s['clip']['transform']['y'] * 960, int(7.4 * mt.get('font_size', 7)), 860)
            a0 = s['target_timerange']['start']
            boxes.append((cv2.cvtColor(np.array(cimg), cv2.COLOR_RGBA2BGRA), a0, a0 + s['target_timerange']['duration']))
for i, s in enumerate(sorted(vt['segments'], key=lambda s: s['target_timerange']['start'])):
    x = vids[s['material_id']]
    if x.get('type') == 'video':   # Hook-Clip: mittleres Bild als Standbild
        cap = cv2.VideoCapture(x['path']); cap.set(cv2.CAP_PROP_POS_MSEC, (s['source_timerange']['start'] + s['source_timerange']['duration'] / 2) / 1000)
        _, img = cap.read(); cap.release()
    else:
        img = cv2.imread(x['path'])
    h, w = img.shape[:2]
    cs = max(1080 / w, 1920 / h); bg = cv2.resize(img, (int(w * cs) + 1, int(h * cs) + 1))
    y0 = (bg.shape[0] - 1920) // 2; x0 = (bg.shape[1] - 1080) // 2
    bg = cv2.GaussianBlur(bg[y0:y0 + 1920, x0:x0 + 1080], (0, 0), 40)
    fs = min(1080 / w, 1920 / h) * s['clip']['scale']['x']; ph = cv2.resize(img, (int(w * fs), int(h * fs)))
    H, W = ph.shape[:2]; ox = (1080 - W) // 2; oy = (1920 - H) // 2
    a, b = max(0, -ox), max(0, -oy); cx, cy = max(0, ox), max(0, oy)
    crop = ph[b:b + 1920 - cy, a:a + 1080 - cx]; bg[cy:cy + crop.shape[0], cx:cx + crop.shape[1]] = crop
    if lab is not None and lab[1] <= s['target_timerange']['start'] < lab[2]:   # Namens-Etikett (Alpha)
        al = lab[0][:, :, 3:4] / 255.0; bg = (bg * (1 - al) + lab[0][:, :, :3] * al).astype('uint8')
    for bimg, b0, b1 in boxes:
        if b0 <= s['target_timerange']['start'] < b1:
            al = bimg[:, :, 3:4] / 255.0; bg = (bg * (1 - al) + bimg[:, :, :3] * al).astype('uint8')
    f = os.path.join(fd, 'prev', 'f%02d.png' % i); cv2.imwrite(f, bg)
    L.append("file '%s'\nduration %.3f" % (f, s['target_timerange']['duration'] / 1e6))
L.append(L[-1].split('\n')[0]); open(os.path.join(fd, 'prev_list.txt'), 'w').write('\n'.join(L) + '\n')
tts = [s for t in d['tracks'] if t['type'] == 'text' for s in t['segments'] if not (tx[s['material_id']].get('check_flag', 0) & 16)]
font = json.loads(tx[tts[0]['material_id']]['content'])['styles'][0]['font']['path'] if tts else ''
dt = []
SUBIN = ''
if subt:   # Untertitel als PNG-Spur (Untold-Stil): als Bildfolge mit Alpha drüberlegen
    import numpy as np
    blank = os.path.join(fd, 'prev', 'blank.png'); cv2.imwrite(blank, np.zeros((1920, 1080, 4), 'uint8'))
    SL, tcur = [], 0
    for s2 in sorted(subt[0]['segments'], key=lambda s: s['target_timerange']['start']):
        a2 = s2['target_timerange']['start']
        if a2 > tcur:
            SL.append("file '%s'\nduration %.3f" % (blank, (a2 - tcur) / 1e6))
        SL.append("file '%s'\nduration %.3f" % (vids[s2['material_id']]['path'], s2['target_timerange']['duration'] / 1e6))
        tcur = a2 + s2['target_timerange']['duration']
    SL.append(SL[-1].split('\n')[0]); open(os.path.join(fd, 'prev_subs.txt'), 'w').write('\n'.join(SL) + '\n')
for s in tts:
    t = json.loads(tx[s['material_id']]['content'])['text'].replace("'", "’").replace(':', '\\:').replace(',', '\\,')
    a = s['target_timerange']['start'] / 1e6; b = a + s['target_timerange']['duration'] / 1e6
    y = 960 - s['clip']['transform']['y'] * 960
    if tx[s['material_id']].get('check_flag', 0) & 16:   # (Kasten-Texte werden oben per PIL gezeichnet)
        fsz = int(78 * tx[s['material_id']].get('font_size', 10) / 10)
        dt.append(f"drawtext=fontfile='{font}':text='{t}':fontsize={fsz}:fontcolor=black:box=1:boxcolor=white:boxborderw=16:x=(w-tw)/2:y={y:.0f}-th/2:enable='between(t,{a:.3f},{b:.3f})'")
    else:
        fz = int(78 * tx[s['material_id']].get('font_size', 10) / 10)
        dt.append(f"drawtext=fontfile='{font}':text='{t}':fontsize={fz}:fontcolor=white:borderw={max(3, int(fz * tx[s['material_id']].get('border_width', 0.0625)))}:bordercolor=black:shadowcolor=black@0.6:shadowx=3:shadowy=3:x=(w-tw)/2:y={y:.0f}-th/2:enable='between(t,{a:.3f},{b:.3f})'")
fo = [t for t in d['tracks'] if t['type'] == 'video'][-1]['segments'][0]
fa = fo['target_timerange']['start'] / 1e6; sc = fo['clip']['scale']['x']; fy = fo['clip']['transform']['y']; fx = fo['clip']['transform'].get('x', 0.0)
fmat = vids[fo['material_id']]
if fmat['path'].endswith('.mov'):   # neue Film-Stil-Animation (make_follow.py, Alpha)
    base = ("[0]fps=30" + (',' + ','.join(dt) if dt else '') + "[v0];")
    if subt:
        base += "[3]fps=30,format=rgba[sb];[v0][sb]overlay=0:0:format=auto[v];"
    else:
        base += "[v0]null[v];"
    flt = (base +
           f"[2]format=rgba,scale={int(1080 * sc)}:-1,setpts=PTS+{fa}/TB[fol];"
           f"[v][fol]overlay=(W-w)/2+{fx * 540:.0f}:(H-h)/2-{fy * 960:.0f}:eof_action=pass:format=auto,scale=540:960[out]")
    open(os.path.join(fd, 'prev_filter.txt'), 'w').write(flt)
    out = os.path.join(fd, 'vorschau_0319stil.mp4')
    subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(fd, 'prev_list.txt'), '-i', voice,
                    '-i', fmat['path']] + (['-f', 'concat', '-safe', '0', '-i', os.path.join(fd, 'prev_subs.txt')] if subt else []) + ['-/filter_complex', os.path.join(fd, 'prev_filter.txt'),
                    '-map', '[out]', '-map', '1:a', '-c:v', 'h264_videotoolbox', '-b:v', '4M', '-c:a', 'aac', '-shortest', out], check=True)
    print('Vorschau', out, 'Follow bei %.1f s' % fa); sys.exit()
av = [v['path'] for v in m['drafts'][0]['draft']['materials']['videos'] if v['type'] == 'photo' and 'placeholder' not in v['path']][0]
flt = ("[0]fps=30," + ','.join(dt) + "[v];"
       "color=0x00D800:s=1080x1920:d=3.2,format=rgba[c];[2]scale=1080:-1[av];[c][av]overlay=0:(H-h)/2-98[ab];"
       "[3]format=rgba,scale=1080:-1,colorkey=0x000DFF:0.3:0.05[tp];[ab][tp]overlay=0:(H-h)/2,tpad=stop_mode=clone:stop_duration=1,format=rgba,colorkey=0x00D800:0.3:0.05,"
       f"scale={int(1080 * sc)}:-1,setpts=PTS+{fa}/TB[fol];"
       f"[v][fol]overlay=(W-w)/2:(H-h)/2-{fy * 960:.0f}:eof_action=pass:enable='between(t,{fa},{fa + 3.13})',scale=540:960[out]")
open(os.path.join(fd, 'prev_filter.txt'), 'w').write(flt)
out = os.path.join(fd, 'vorschau_0319stil.mp4')
subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(fd, 'prev_list.txt'), '-i', voice,
                '-loop', '1', '-t', '3.2', '-i', av, '-i', G, '-/filter_complex', os.path.join(fd, 'prev_filter.txt'),
                '-map', '[out]', '-map', '1:a', '-c:v', 'h264_videotoolbox', '-b:v', '4M', '-c:a', 'aac', '-shortest', out], check=True)
print('Vorschau', out, 'Follow bei %.1f s' % fa)
