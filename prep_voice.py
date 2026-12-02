"""Bereitet die Stimme (VoiceStudio-WAV oder ElevenLabs-MP3) für ein Video vor (siehe voicestudio.md).
Aufruf: python3 prep_voice.py <voice.mp3> [ordner]
- Wortzeiten mit mlx_whisper (gespeichert als words_raw.json, wird wiederverwendet)
- Whisper-Halluzinationen nach dem Audio-Ende werden entfernt
- ALLE Lücken (silencedetect -35 dB, ab 80 ms) werden rausgeschnitten, je 25 ms Rest
  (Nutzerregel 19.11.2026: Lücken in der MP3 immer rausschneiden)
Ausgabe im Ordner: voice_cut.wav, words_cut.json
"""
import json, os, re, subprocess, sys

FF = os.path.expanduser('~/bin/ffmpeg')
FP = os.path.expanduser('~/bin/ffprobe')
NOISE, MIN_GAP, KEEP = -35, 0.08, 0.025
# --soft (Gaming/Lyra, Nutzer 26.11.2026: Stimme „laggt“, als wären Teile rausgeschnitten):
# nur echte Pausen ab 250 ms kürzen, je 75 ms Rest (natürliche Mikropausen bleiben),
# Schwelle -45 dB (leise Wortenden bleiben drin), jede Schnittstelle mit 8-ms-Fades.
SOFT = '--soft' in sys.argv
args = [a for a in sys.argv[1:] if a != '--soft']
if SOFT:
    NOISE, MIN_GAP, KEEP = -45, 0.25, 0.075
# PREP_MINGAP/PREP_KEEP (Musik, Nutzer 30.11.2026: „abgehackte Roboterstimme“ – Satzpausen auf 75 ms gequetscht):
# natürliche Atempausen behalten, nur lange Pausen kürzen.
if os.environ.get('PREP_MINGAP'): MIN_GAP = float(os.environ['PREP_MINGAP'])
if os.environ.get('PREP_KEEP'): KEEP = float(os.environ['PREP_KEEP'])

src = os.path.expanduser(args[0])
out = os.path.expanduser(args[1]) if len(args) > 1 else os.path.dirname(src)
dur = float(subprocess.check_output([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src]))

raw = os.path.join(out, 'words_raw.json')
if not os.path.exists(raw):
    import mlx_whisper
    r = mlx_whisper.transcribe(src, path_or_hf_repo='mlx-community/whisper-large-v3-turbo', word_timestamps=True, language='de')
    json.dump([{'w': x['word'], 's': round(x['start'], 3), 'e': round(x['end'], 3)} for s in r['segments'] for x in s['words']],
              open(raw, 'w'), ensure_ascii=False)
words = json.load(open(raw))
# Halluzinationen: Wörter ohne Dauer am Ende / nach Audio-Ende
clean = []
for x in words:
    if x['s'] >= dur - 0.15 or (x['e'] - x['s'] < 0.005 and x['s'] > dur - 1.0):
        break
    clean.append(x)
words = clean

log = subprocess.run([FF, '-hide_banner', '-i', src, '-af', f'silencedetect=n={NOISE}dB:d={MIN_GAP}', '-f', 'null', '-'],
                     capture_output=True, text=True).stderr
starts = [float(v) for v in re.findall(r'silence_start: ([\d.]+)', log)]
ends = [float(v) for v in re.findall(r'silence_end: ([\d.]+)', log)]
sil = list(zip(starts, ends + [dur] * (len(starts) - len(ends))))
end_speech = words[-1]['e'] + 0.15
keep, t = [], 0.0
for a, b in sil:
    a2, b2 = a + KEEP, b - KEEP
    if a2 >= end_speech:
        break
    if b2 - a2 > 0.02:
        keep.append((t, a2)); t = b2
keep.append((t, min(dur, end_speech)))
if keep[0][0] < 0.001 and sil and sil[0][0] < 0.01:  # Stille am Anfang
    keep[0] = (max(0, sil[0][1] - KEEP), keep[0][1])


def remap(x):
    off = 0.0
    for s, e in keep:
        if x <= e:
            return off + max(0.0, x - s)
        off += e - s
    return off


for x in words:
    x['s'] = round(remap(x['s']), 3); x['e'] = round(max(remap(x['e']), x['s'] + 0.02), 3)
json.dump(words, open(os.path.join(out, 'words_cut.json'), 'w'), ensure_ascii=False)
if SOFT:
    FD = 0.008
    parts = ''.join(f'[0:a]atrim={s:.4f}:{e:.4f},asetpts=PTS-STARTPTS,afade=t=in:d={FD},afade=t=out:st={max(0, e - s - FD):.4f}:d={FD}[p{i}];'
                    for i, (s, e) in enumerate(keep))
    fc = parts + ''.join(f'[p{i}]' for i in range(len(keep))) + f'concat=n={len(keep)}:v=0:a=1[a]'
    subprocess.run([FF, '-v', 'error', '-y', '-i', src, '-filter_complex', fc, '-map', '[a]', '-c:a', 'pcm_s16le', '-ar', '44100',
                    os.path.join(out, 'voice_cut.wav')], check=True)
else:
    f = '+'.join(f'between(t,{s:.3f},{e:.3f})' for s, e in keep)
    subprocess.run([FF, '-v', 'error', '-y', '-i', src, '-af', f"aselect='{f}',asetpts=N/SR/TB", '-c:a', 'pcm_s16le', '-ar', '44100',
                    os.path.join(out, 'voice_cut.wav')], check=True)
total = sum(e - s for s, e in keep)
print(f'{len(keep) - 1} Lücken raus, {dur:.2f} s -> {total:.2f} s, {len(words)} Wörter')
# Whisper setzt Wortanfänge nach Pausen (v. a. Zahlen wie „2026“) oft zu spät -> an den echten Sprechbeginn rücken
subprocess.run(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fix_onsets.py'), out], check=True)
