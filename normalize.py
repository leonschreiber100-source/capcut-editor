"""Vereinheitlicht Footage-Clips für Film-/Gaming-Listen (Nutzerwunsch 18.11.2026):
- schwarze Balken weg (cropdetect), auf 16:9 zugeschnitten, 1920x1080 -> alle Clips gleich groß wie La Roue
- Lautheit auf -16 LUFS (loudnorm) -> gleichmäßige Lautstärke
- meldet Schwarz-Weiß-Clips (Sättigung) -> solche Clips NICHT verwenden, immer Farbe
Originale wandern nach <ordner>/raw/, normalisierte Datei behält den Namen.
Aufruf: python3 normalize.py <footage-ordner> [Name ...]
"""
import os, sys, subprocess, re, shutil

FF = os.path.expanduser('~/bin/ffmpeg')
SAT_MIN = 4.0  # 75%-Perzentil der mittleren Sättigung; darunter = praktisch schwarz-weiß


def run(args):
    return subprocess.run(args, capture_output=True, text=True)


def saturation(p):
    r = run([FF, '-v', 'error', '-i', p, '-vf',
             'fps=1/5,signalstats,metadata=print:key=lavfi.signalstats.SATAVG:file=-', '-an', '-f', 'null', '-'])
    vals = sorted(float(x) for x in re.findall(r'SATAVG=([0-9.]+)', r.stdout))
    return vals[int(len(vals) * 0.75)] if vals else 0.0


def is_hdr(p):
    r = run([os.path.expanduser('~/bin/ffprobe'), '-v', 'error', '-select_streams', 'v:0',
             '-show_entries', 'stream=color_transfer', '-of', 'csv=p=0', p])
    return r.stdout.strip() in ('smpte2084', 'arib-std-b67')


# HDR (4K-Uploads, 10 bit) -> SDR; sonst erkennt cropdetect die Balken nicht und CapCut zeigt flaue Farben
TONEMAP = 'zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p'


def crop_box(p, pre=''):
    r = run([FF, '-i', p, '-vf', pre + 'fps=1,cropdetect=24:2:0', '-an', '-f', 'null', '-'])
    boxes = re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)', r.stderr)
    if not boxes:
        return None
    # größte erkannte Fläche nehmen (dunkle Szenen liefern zu kleine Boxen)
    w, h, x, y = max((tuple(map(int, b)) for b in boxes), key=lambda b: b[0] * b[1])
    return w, h, x, y


def is_normalized(p):
    r = run([os.path.join(os.path.dirname(FF), 'ffprobe'), '-v', 'error', '-show_entries', 'format_tags=comment', '-of', 'csv=p=0', p])
    return 'capcut-normalized' in r.stdout


def main(folder, names):
    folder = os.path.expanduser(folder)
    raw = os.path.join(folder, 'raw'); os.makedirs(raw, exist_ok=True)
    files = [n + '.mp4' for n in names] if names else sorted(f for f in os.listdir(folder) if f.endswith('.mp4'))
    for f in files:
        src = os.path.join(raw, f)
        cur = os.path.join(folder, f)
        # Neuer Download mit gleichem Namen ersetzt das alte Original (Fehler 20.11.2026: altes raw/ gewann).
        # Eigene Ausgaben tragen comment=capcut-normalized und werden nie als Original behandelt.
        # raw/ kann nach cleanup_raw.py fehlen: bereits normalisierte Datei dann nicht erneut verarbeiten.
        if os.path.exists(cur) and not os.path.exists(src) and is_normalized(cur):
            print(f'{f}: schon normalisiert, Original gelöscht – übersprungen'); continue
        if os.path.exists(cur) and (not os.path.exists(src) or not is_normalized(cur)):
            shutil.move(cur, src)
        sat = saturation(src)
        hdr = is_hdr(src)
        w, h, x, y = crop_box(src, TONEMAP + ',' if hdr else '') or (None,) * 4
        vf = [TONEMAP] if hdr else []
        if w:
            vf.append(f'crop={w}:{h}:{x}:{y}')
        vf += ["crop='min(iw,ih*16/9)':'min(ih,iw*9/16)'", 'scale=1920:1080:flags=lanczos', 'setsar=1', 'format=yuv420p']
        out = os.path.join(folder, f)
        r = run([FF, '-v', 'error', '-y', '-i', src, '-vf', ','.join(vf),
                 '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '48000',
                 '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-c:a', 'aac', '-b:a', '192k',
                 '-metadata', 'comment=capcut-normalized', out])
        if r.returncode:
            print('FEHLER', f, r.stderr[-300:]); continue
        flag = '  <-- SCHWARZ-WEISS, ersetzen!' if sat < SAT_MIN else ''
        print(f'{f}: crop={w}x{h} sat={sat:.1f}{" HDR->SDR" if hdr else ""}{flag}')


main(sys.argv[1], sys.argv[2:])
