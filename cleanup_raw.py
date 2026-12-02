"""Löscht Rohdateien in Footage-Ordnern, sobald ein Video fertig ist (Nutzer 23.11.2026: Festplatte lief täglich voll).

Gelöscht werden in ~/Movies/TikTok-Footage/<Ordner>/:
- Unterordner raw/, raw_lf/ (loader.fo), orig/, _in/, src/, unused/ (Originale vor normalize.py, volle Downloads, verworfene Clips)
- *_full.mp4 direkt im Ordner
Behalten wird jede Datei, deren Pfad in irgendeinem CapCut-Projekt steht (draft_info/draft_content/meta, auch Timelines/).
Ordner, in denen in den letzten 3 Stunden etwas geändert wurde, werden übersprungen (laufende Arbeit).

Aufruf:
  python3 cleanup_raw.py <ordner> [...]   # bestimmte Footage-Ordner (Name oder Pfad)
  python3 cleanup_raw.py --all            # alle Footage-Ordner
  python3 cleanup_raw.py --musik          # überholte Musik-Ordner komplett löschen (Nutzer 24.11.2026)
  --dry-run                               # nur anzeigen

--musik: löscht jeden Ordner Musik-*, der in keiner CapCut-Timeline (draft_info/draft_content, ohne
.cloud_cache/.recycle_bin) mehr vorkommt und in den letzten 3 Stunden nicht geändert wurde.
Ein Eintrag nur in der Medienliste (draft_meta_info.json) zählt nicht als Nutzung.
"""
import os, sys, time, shutil

FOOTAGE = os.path.expanduser('~/Movies/TikTok-Footage')
PROJECTS = os.path.expanduser('~/Movies/CapCut/User Data/Projects/com.lveditor.draft')
SUBDIRS = ('raw', 'raw_lf', 'orig', '_in', 'src', 'unused')
SKIP_DIRS = ('Specs', 'Projekt-Backups')
ACTIVE_SEC = 3 * 3600


def project_text():
    """Alle Projekt-JSONs als ein Text, um referenzierte Pfade zu erkennen."""
    parts = []
    for root, _, files in os.walk(PROJECTS):
        for f in files:
            if f.endswith('.json') or f.endswith('.bak') or f.endswith('.tmp'):
                try:
                    parts.append(open(os.path.join(root, f), encoding='utf-8', errors='ignore').read())
                except OSError:
                    pass
    return '\n'.join(parts)


def recently_changed(folder):
    cutoff = time.time() - ACTIVE_SEC
    for root, _, files in os.walk(folder):
        for f in files:
            try:
                if os.path.getmtime(os.path.join(root, f)) > cutoff:
                    return True
            except OSError:
                pass
    return False


def candidates(folder):
    for sub in SUBDIRS:
        d = os.path.join(folder, sub)
        if os.path.isdir(d):
            for root, _, files in os.walk(d):
                for f in files:
                    yield os.path.join(root, f)
    for f in os.listdir(folder):
        if f.endswith('_full.mp4'):
            yield os.path.join(folder, f)


def timeline_text():
    parts = []
    for root, _, files in os.walk(PROJECTS):
        if '.cloud_cache' in root or '.recycle_bin' in root:
            continue
        for f in files:
            if f in ('draft_info.json', 'draft_content.json'):
                try:
                    parts.append(open(os.path.join(root, f), encoding='utf-8', errors='ignore').read())
                except OSError:
                    pass
    return '\n'.join(parts)


def dir_size(folder):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(folder) for f in fs
               if os.path.isfile(os.path.join(r, f)))


def musik(dry):
    refs = timeline_text()
    total = 0
    for n in sorted(os.listdir(FOOTAGE)):
        folder = os.path.join(FOOTAGE, n)
        if not (n.startswith('Musik-') and os.path.isdir(folder)):
            continue
        if f'TikTok-Footage/{n}/' in refs:
            print(f'behalten (in Timeline): {n}'); continue
        if recently_changed(folder):
            print(f'behalten (in Arbeit): {n}'); continue
        size = dir_size(folder)
        if not dry:
            shutil.rmtree(folder)
        total += size
        print(f'{n}: {size / 1e9:.2f} GB {"würden frei" if dry else "frei"}')
    print(f'SUMME: {total / 1e9:.2f} GB {"würden frei" if dry else "frei"}')


def main(args):
    dry = '--dry-run' in args
    if '--musik' in args:
        musik(dry); return
    names = [a for a in args if not a.startswith('--')]
    if '--all' in args:
        folders = [os.path.join(FOOTAGE, n) for n in sorted(os.listdir(FOOTAGE))
                   if os.path.isdir(os.path.join(FOOTAGE, n)) and n not in SKIP_DIRS]
    elif names:
        folders = [os.path.expanduser(n) if os.sep in n else os.path.join(FOOTAGE, n) for n in names]
    else:
        print(__doc__); sys.exit(1)

    refs = project_text()
    total = 0
    for folder in folders:
        if not os.path.isdir(folder):
            print('fehlt:', folder); continue
        if recently_changed(folder):
            print(f'übersprungen (in Arbeit): {os.path.basename(folder)}'); continue
        freed, kept = 0, 0
        for p in candidates(folder):
            if p in refs:
                kept += 1; continue
            size = os.path.getsize(p)
            if not dry:
                os.remove(p)
            freed += size
        if not dry:
            for sub in SUBDIRS:
                d = os.path.join(folder, sub)
                if os.path.isdir(d) and not any(files for _, _, files in os.walk(d)):
                    shutil.rmtree(d)
        if freed or kept:
            print(f'{os.path.basename(folder)}: {freed / 1e9:.2f} GB {"würden frei" if dry else "frei"}'
                  + (f', {kept} referenzierte Datei(en) behalten' if kept else ''))
        total += freed
    print(f'SUMME: {total / 1e9:.2f} GB {"würden frei" if dry else "frei"}')


main(sys.argv[1:])
