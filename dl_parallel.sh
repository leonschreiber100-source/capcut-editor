#!/bin/bash
# Wie dl_clips.sh, aber N Clips gleichzeitig (Standard 5). Aufruf: bash dl_parallel.sh <ordner> <liste.txt> [N]
D="$1"; L="$2"; N="${3:-5}"
grep -v '^\s*#' "$L" | grep -v '^\s*$' | while IFS= read -r line; do printf '%s\0' "$line"; done |
  xargs -0 -P "$N" -I{} bash -c 'printf "%s\n" "$1" | bash ~/.claude/skills/capcut-video/dl_clips.sh "$0" | grep -v FERTIG' "$D" {}
echo FERTIG
