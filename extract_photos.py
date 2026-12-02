"""Holt je Einstellung ein sauberes Vollbild (1080x1920) aus einem „Rare Photos“-Video (@oddly.amazing_ = eigener
Account des Nutzers), ohne die eingebrannten englischen Wort-Untertitel.
Aufruf: python3 extract_photos.py <video.mp4> <ausgabeordner> [--zone 1270 1395]
Hintergrund (unscharf) und Foto sind je Einstellung statisch -> Bilder mit 8 fps, Untertitel-Pixel im Streifen
(weiß mit schwarzer Kontur bzw. Abweichung vom Median) maskieren, Median der unmaskierten Bilder, Reste per cv2.inpaint.
Ausgabe: <ordner>/p01.png … (Vollbild) + <ordner>/foto/p01.png … (nur das Foto, für CapCut mit Hintergrund-Unschärfe wie Projekt 0319)
+ shots.json. Nur Ausschneiden: extract_photos.py --crop <ordner>.
"""
import sys, os, re, json, subprocess, shutil, tempfile, warnings
import numpy as np, cv2

FF = os.path.expanduser('~/bin/ffmpeg')
warnings.simplefilter('ignore')


def cuts(v):
    r = subprocess.run([FF, '-v', 'info', '-i', v, '-an', '-vf', "select='gt(scene,0.25)',showinfo", '-f', 'null', '-'],
                       capture_output=True, text=True)
    return [float(x) for x in re.findall(r'pts_time:([0-9.]+)', r.stderr)]


def dur(v):
    return float(subprocess.check_output([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-show_entries',
                                          'format=duration', '-of', 'csv=p=0', v]))


def clean(frames, zt, zb):
    st = np.stack(frames).astype(np.int16)  # N,H,W,3
    med = np.median(st, axis=0)
    out = med.copy()
    z = st[:, zt:zb]
    zm = med[zt:zb]
    masks = []
    for f in z:
        white = (f.min(axis=2) > 205).astype(np.uint8)
        dark = (f.max(axis=2) < 80).astype(np.uint8)
        core = white & cv2.dilate(dark, np.ones((9, 9), np.uint8))  # weiße Schrift mit schwarzer Kontur
        core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        near = cv2.dilate(core, np.ones((31, 31), np.uint8))
        diff = (np.abs(f - zm).max(axis=2) > 30).astype(np.uint8)
        mm = cv2.dilate(core, np.ones((13, 13), np.uint8)) | (near & (dark | white | diff))
        masks.append(cv2.dilate(mm, np.ones((7, 7), np.uint8)) > 0)
    valid = ~np.stack(masks)
    cnt = valid.sum(axis=0)
    for c in range(3):
        mc = np.nanmedian(np.where(valid, z[..., c], np.nan), axis=0)
        out[zt:zb, :, c] = np.where(cnt > 0, mc, zm[..., c])
    out = np.clip(np.nan_to_num(out), 0, 255).astype(np.uint8)
    rest = np.zeros(out.shape[:2], np.uint8)
    rest[zt:zb] = (cnt == 0) * 255
    if rest.any():
        out = cv2.inpaint(out, cv2.dilate(rest, np.ones((9, 9), np.uint8)), 9, cv2.INPAINT_TELEA)
    return out, int((cnt == 0).sum())


def main(v, od, zt=1270, zb=1395):
    os.makedirs(od, exist_ok=True)
    D = dur(v)
    b = [0.0] + [c for c in cuts(v) if 0.3 < c < D - 0.3] + [D]
    tmp = tempfile.mkdtemp()
    info, n = [], 0
    for i in range(len(b) - 1):
        t0, t1 = b[i] + 0.1, b[i + 1] - 0.1
        if t1 - t0 < 0.3:
            continue
        for f in os.listdir(tmp):
            os.remove(os.path.join(tmp, f))
        subprocess.run([FF, '-v', 'error', '-ss', '%.3f' % t0, '-t', '%.3f' % (t1 - t0), '-i', v, '-vf', 'fps=8',
                        os.path.join(tmp, 'f_%03d.png')], check=True)
        fr = [cv2.imread(os.path.join(tmp, f)) for f in sorted(os.listdir(tmp))]
        if not fr:
            continue
        move = float(np.abs(fr[0].astype(int) - fr[-1].astype(int))[:zt].mean())  # >3 = Bild bewegt sich (Zoom/Video)
        img, rest = clean(fr, zt, zb)
        n += 1
        p = os.path.join(od, 'p%02d.png' % n)
        cv2.imwrite(p, img)
        info.append({'file': os.path.basename(p), 'start': round(b[i], 2), 'end': round(b[i + 1], 2),
                     'inpainted_px': rest, 'motion': round(move, 2)})
        print('%s %5.2f-%5.2f  retuschiert %6d px  Bewegung %.2f' % (p, b[i], b[i + 1], rest, move))
    json.dump(info, open(os.path.join(od, 'shots.json'), 'w'), indent=1)
    shutil.rmtree(tmp)


def photo_band(img, step=4):
    """Höhe h des (vertikal mittigen, volle Breite) Fotos finden: der Hintergrund ist dasselbe Foto auf Bildhöhe
    vergrößert und weichgezeichnet -> für jedes h nachbauen und mit den Rändern vergleichen."""
    H, W = img.shape[:2]
    sm = cv2.resize(img, (W // 4, H // 4)).astype(np.float32)
    h4, w4 = sm.shape[:2]
    best = (1e9, H)
    for h in range(80, h4 - 2, 1):
        y0 = (h4 - h) // 2
        ph = sm[y0:y0 + h]
        s = h4 / h
        bw = int(round(w4 * s))
        bg = cv2.resize(ph, (bw, h4))
        x0 = (bw - w4) // 2
        bg = bg[:, x0:x0 + w4]
        bg = cv2.GaussianBlur(bg, (0, 0), 6)
        rows = np.r_[0:max(1, y0 - 2), min(h4, y0 + h + 2):h4]
        if len(rows) < 6:
            continue
        a, b = sm[rows], bg[rows]
        # Helligkeit/Kontrast des Hintergrunds kann abweichen -> je Kanal normieren
        a = (a - a.mean()) / (a.std() + 1e-3); b = (b - b.mean()) / (b.std() + 1e-3)
        err = float(np.abs(a - b).mean())
        if err < best[0]:
            best = (err, h)
    h = best[1] * 4
    y0 = (H - h) // 2
    return y0, y0 + h, best[0]


def crop_photos(od):
    """Schneidet aus den sauberen Vollbildern p*.png das Foto aus -> <od>/foto/p*.png (für CapCut mit Hintergrund-Unschärfe)."""
    import glob
    os.makedirs(os.path.join(od, 'foto'), exist_ok=True)
    for p in sorted(glob.glob(os.path.join(od, 'p[0-9][0-9].png'))):
        img = cv2.imread(p)
        y0, y1, err = photo_band(img)
        # Feinjustage auf die harte Kante (+-12 px)
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        def edge(y):
            lo, hi = max(1, y - 12), min(g.shape[0] - 1, y + 12)
            d = np.abs(np.diff(g[lo - 1:hi + 1], axis=0)).mean(axis=1)
            return lo + int(np.argmax(d))
        if 0 < y0:
            y0 = edge(y0); y1 = edge(y1)
        cv2.imwrite(os.path.join(od, 'foto', os.path.basename(p)), img[y0:y1])
        print('%s Foto y %d-%d (Höhe %d, Fehler %.3f)' % (os.path.basename(p), y0, y1, y1 - y0, err))


if __name__ == '__main__':
    a = sys.argv
    if '--crop' in a:  # nur Fotos aus vorhandenen Vollbildern ausschneiden: extract_photos.py --crop <ordner>
        crop_photos(a[a.index('--crop') + 1])
    else:
        if '--zone' in a:
            k = a.index('--zone'); main(a[1], a[2], int(a[k + 1]), int(a[k + 2]))
        else:
            main(a[1], a[2])
        crop_photos(a[2])
