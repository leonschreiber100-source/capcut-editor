#!/bin/bash
# Nach dem Bau: Regeln prüfen (gleiche Quelle hintereinander, Szenenwechsel), Vorschau rendern,
# Kontaktbogen mit 1 Bild je Clip (Index 0 = Hook, dann Zeile n der schnittliste.txt).
# Aufruf: bash check_musik.sh <footage-ordner> <ausgabe-ordner>
F="$1"; O="$2"; mkdir -p "$O/fr"
echo "gleich hintereinander: $(awk '{b=$2; sub(/_[0-9]+$/,"",b); print b}' "$F/schnittliste.txt" | uniq -c | awk '$1>1' | wc -l | tr -d ' ')"
python3 - "$F" <<'E'
import json,sys
F=sys.argv[1]; L=[l.split() for l in open(F+'/schnittliste.txt')]; n=0
for i,l in enumerate(L):
  t,f,src=float(l[0]),l[1],float(l[3]); end=float(L[i+1][0]) if i+1<len(L) else t+1.3
  if [c for c in json.load(open(f'{F}/{f}.mp4.qual.json')).get('cuts',[]) if src<c<src+(end-t)]: n+=1; print('  Szenenwechsel:',t,f)
print('Clips mit Szenenwechsel:', n)
# Nutzer 01.12.: Szenenwechsel nur in Clips >= 2 s (0,2 s Vorlauf, sonst wird ein Schnitt im 1. Frame uebersehen). Kuerzere Clips streng per scdet (scene_check.cuts) pruefen.
sys.path.insert(0, __import__('os').path.expanduser('~/.claude/skills/capcut-video')); from scene_check import cuts
bad=[]
for i,l in enumerate(L):
  t,f,src=float(l[0]),l[1],float(l[3]); end=float(L[i+1][0]) if i+1<len(L) else t+1.3; d=end-t
  if d<2.0 and [c for c in cuts(f'{F}/{f}.mp4', max(0,src-0.2), d+min(src,0.2)) if c>min(src,0.2)+0.04]: bad.append(i+1); print(f'  Szenenwechsel <2 s: Zeile {i+1} {f} src {src} ({d:.2f} s)')
print('Kurze Clips (<2 s) mit Szenenwechsel:', len(bad), ('-> sperren: ban_clips.py <spec> '+' '.join(map(str,bad))) if bad else '')
E
python3 ~/.claude/skills/capcut-video/preview_musik.py "${3:-Musik}" "$O" >/dev/null 2>&1 && cp "$O/vorschau-grob.mp4" "$F/"
find "$O/fr" -name '*.jpg' -delete; i=0
for t in 1.5 $(awk '{printf "%.2f ", $1+0.6}' "$F/schnittliste.txt"); do
  ~/bin/ffmpeg -v error -y -ss $t -i "$O/vorschau-grob.mp4" -frames:v 1 -vf scale=135:240 "$O/fr/$(printf %03d $i).jpg"; i=$((i+1)); done
~/bin/ffmpeg -v error -y -framerate 1 -i "$O/fr/%03d.jpg" -vf tile=16x3 -frames:v 1 "$O/sheet_$(date +%H%M%S).jpg"
ls -t "$O"/sheet_*.jpg | head -1
awk '{printf "%d:%s  ", NR, $2} NR%8==0{print ""}' "$F/schnittliste.txt"; echo
