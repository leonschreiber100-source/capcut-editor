#!/bin/bash
# Lädt Clips nacheinander (YouTube sperrt bei vielen parallelen Downloads) und scannt sie (Gesichter + Bildqualität).
# Aufruf: bash dl_clips.sh <zielordner> < liste.txt   (Zeilen: name youtubeId|URL [start-ende]; TikTok-URLs gehen, wenn YouTube sperrt; bei Bot-Sperre und Nutzerfreigabe: YTDLP_EXTRA="--cookies-from-browser chrome")
cd "$1" || exit 1
while read -r name id sec; do
  [ -z "$name" ] && continue; case "$name" in \#*) continue;; esac
  if [ ! -f "$name.mp4" ]; then
    case "$id" in http*) url="$id";; *) url="https://youtu.be/$id";; esac
    args=(); [ -n "$sec" ] && args=(--download-sections "*$sec")
    SSL_CERT_FILE=/etc/ssl/cert.pem ~/bin/yt-dlp -q --no-warnings --ffmpeg-location ~/bin \
      -f "bv*[vcodec^=avc1][height=1080]+ba[ext=m4a]/bv*[height=1080]+ba/bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[height<=1080]" \
      ${YTDLP_EXTRA:+$YTDLP_EXTRA} "${args[@]}" --merge-output-format mp4 -o "$name.%(ext)s" "$url" < /dev/null || { echo "FAIL $name"; continue; }
    sleep 5
  fi
  [ -f "$name.mp4.faces.json" ] || ~/bin/face_scan "$name.mp4" 0.5 >/dev/null 2>&1 < /dev/null
  [ -f "$name.mp4.qual.json" ] || python3 ~/.claude/skills/capcut-video/qual_scan.py "$name.mp4" < /dev/null
  [ -f "$name.mp4.lag.json" ] || python3 ~/.claude/skills/capcut-video/lag_scan.py "$name.mp4" < /dev/null  # Nutzer 25.11.: kein Lag, 1080p
done
echo FERTIG
