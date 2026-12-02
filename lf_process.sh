#!/bin/bash
# loader.fo-Downloads aus <ordner>/raw_lf/<name>.mp4 remuxen nach <ordner>/<name>.mp4 und scannen.
# Aufruf: bash lf_process.sh <ordner> name...   (Videos > 400 s werden in 120-s-Abschnitte <name>_1.. zerlegt, max 4)
D="$1"; shift; FF=~/bin/ffmpeg
for n in "$@"; do
  r="$D/raw_lf/$n.mp4"; [ -f "$r" ] || { echo "fehlt $n"; continue; }
  dur=$(~/bin/ffprobe -v error -show_entries format=duration -of csv=p=0 "$r" 2>/dev/null | cut -d. -f1)
  h=$(~/bin/ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$r" 2>/dev/null)
  [ -z "$dur" ] && { echo "KAPUTT $n"; continue; }
  if [ "$dur" -gt 400 ]; then
    k=1; for st in $(python3 -c "d=$dur;print(' '.join(str(int(d*f)) for f in (0.15,0.38,0.6,0.82)))"); do
      o="$D/${n}_$k.mp4"; [ -f "$o" ] || $FF -v error -y -ss $st -i "$r" -t 120 -c copy -movflags +faststart "$o" < /dev/null; L+=("${n}_$k"); k=$((k+1)); done
  else
    o="$D/$n.mp4"; [ -f "$o" ] || $FF -v error -y -i "$r" -c copy -movflags +faststart "$o" < /dev/null; L+=("$n")
  fi
  echo "$n ${dur}s ${h}p"
done
for x in "${L[@]}"; do
  [ -f "$D/$x.mp4.faces.json" ] || ~/bin/face_scan "$D/$x.mp4" 0.5 >/dev/null 2>&1 < /dev/null
  [ -f "$D/$x.mp4.qual.json" ] || python3 ~/.claude/skills/capcut-video/qual_scan.py "$D/$x.mp4" < /dev/null >/dev/null
  [ -f "$D/$x.mp4.lag.json" ] || python3 ~/.claude/skills/capcut-video/lag_scan.py "$D/$x.mp4" < /dev/null >/dev/null
done
echo SCAN_FERTIG
