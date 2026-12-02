#!/bin/bash
# Projekt "Musik" aus der Vorlagen-Sicherung zurücksetzen und mit spec neu bauen. CapCut vorher zur Startseite!
# Projektname aus spec["project"] (Ordner kann z. B. nach Cloud-Sync „Musik(1)“ heißen).
# Aufruf: bash rebuild_musik.sh <spec.json>   (pool wird automatisch um alle gescannten Clips ergänzt, außer "pool_skip")
PN=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('project','Musik'))" "$1"); P=~/Movies/CapCut/"User Data/Projects/com.lveditor.draft/$PN"; B=~/Movies/TikTok-Footage/Projekt-Backups/Musik_20261119-073110
python3 - "$1" <<'E'
import json,glob,os,sys
s=json.load(open(sys.argv[1])); F=os.path.expanduser(s['footage'])
if 'pool' in s:
    skip=set(s.get('pool_skip',[]))
    allc=sorted(os.path.basename(q)[:-14] for q in glob.glob(F+'/*.mp4.qual.json')
                     if os.path.exists(q[:-10]+'.faces.json') and os.path.basename(q)[:-14] not in skip)
    pre=s.get('noface_prefix')
    if 'pool2' in s and pre:  # pool2 = Anime/Grafik-Quellen (Präfix), pool = Rest
        s['pool2']=[c for c in allc if c.startswith(pre)]; allc=[c for c in allc if not c.startswith(pre)]
    s['pool']=allc
    json.dump(s,open(sys.argv[1],'w'),ensure_ascii=False,indent=1); print('Pool:',len(s['pool']),'Quellen', ('+ pool2: %d' % len(s['pool2'])) if 'pool2' in s else '')
E
for f in draft_info.json draft_info.json.bak template-2.tmp; do cp "$B/$f" "$P/$f"; done
for f in "$B"/Timelines/*/; do id=$(basename "$f"); for g in draft_info.json draft_info.json.bak template-2.tmp; do [ -f "$f$g" ] && cp "$f$g" "$P/Timelines/$id/$g"; done; done
python3 ~/.claude/skills/capcut-video/build_musik.py "$1"; r=$?
ls -d ~/Movies/TikTok-Footage/Projekt-Backups/Musik_* | grep -v 073110 | xargs rm -rf
exit $r
