#!/usr/bin/env python3
"""Effekte, Übergänge, Animationen und Keyframes in CapCut-Projekte (draft_info.json) schreiben.

Ohne Abhängigkeiten. Katalog (fx/fx_catalog.json) = Effekt-IDs aus pyCapCut 0.0.4 (Stand 30.11.2026).
Lernt aus den eigenen Projekten: `learn` liest alle Projekte, merkt sich deutsche Namen,
Cache-Pfade und echte CapCut-Strukturen (fx/fx_learned.json). Echte Vorlagen schlagen den Katalog.

CLI:
  python3 capcut_fx.py learn                         # eigene Projekte auswerten (nach neuen Effekten in CapCut)
  python3 capcut_fx.py search zoom [--cat video_in]  # Effekt suchen (deutsch, englisch, chinesisch, ID)
  python3 capcut_fx.py cats                          # Kategorien + Anzahl
  python3 capcut_fx.py list <draft_info.json>        # Effekte/Animationen/Übergänge/Keyframes eines Projekts

Python:
  import sys; sys.path.insert(0, os.path.expanduser("~/.claude/skills/capcut-video"))
  import capcut_fx as fx
  fx.add_animation(d, seg, "Heranzoomen", kind="in")          # Clip/Text: in | out | combo | loop
  fx.add_transition(d, seg, "Weiß blitzen", duration_us=400000) # Übergang ans ENDE von seg (zum nächsten Clip)
  fx.add_keyframes(seg, "scale", [(0, 1.0), (3_000_000, 1.25)]) # Zeiten relativ zum Segmentstart, µs
  fx.add_scene_effect(d, "Farbstörung 2", start_us, dur_us, params={"effects_adjust_speed": 0.7})
Kategorien: transition, video_in, video_out, video_combo, text_in, text_out, text_loop, scene_effect, face_effect.
Nach dem Ändern json.dump(d, ...) wie in den build_*.py (CapCut vorher beenden/Startseite).
"""
import json, os, sys, uuid, glob, copy, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
CAT_FILE = os.path.join(HERE, "fx", "fx_catalog.json")
LEARN_FILE = os.path.join(HERE, "fx", "fx_learned.json")
PROJECTS = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")

ANIM_KIND = {"in": "in", "out": "out", "combo": "group", "loop": "loop"}
KF_PROP = {"scale": "KFTypeScaleX", "scale_x": "KFTypeScaleX", "scale_y": "KFTypeScaleY",
           "x": "KFTypePositionX", "y": "KFTypePositionY", "rotation": "KFTypeRotation",
           "alpha": "KFTypeAlpha", "volume": "KFTypeVolume", "saturation": "KFTypeSaturation",
           "contrast": "KFTypeContrast", "brightness": "KFTypeBrightness"}


def _uid():
    return str(uuid.uuid4()).upper()


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode() or str(s)
    return s.lower().replace("_", " ").strip()


_cat = _learned = None


def catalog():
    global _cat
    if _cat is None:
        # Katalog optional: ohne ihn werden nur per `learn` gelernte Effekte gefunden
        _cat = json.load(open(CAT_FILE)) if os.path.exists(CAT_FILE) else {}
    return _cat


def learned():
    global _learned
    if _learned is None:
        _learned = json.load(open(LEARN_FILE)) if os.path.exists(LEARN_FILE) else {"names": {}, "templates": {}}
    return _learned


# ---------------------------------------------------------------- lernen
def learn(projects=PROJECTS, quiet=False):
    """Alle Projekte lesen: deutsche Namen, Cache-Pfade, Parameter und echte Strukturen merken."""
    L = {"names": {}, "templates": {}}
    files = sorted(glob.glob(os.path.join(projects, "*", "draft_info.json")), key=os.path.getmtime)
    for f in files:  # älteste zuerst → neueste Vorlagen gewinnen
        try:
            d = json.load(open(f))
        except Exception:
            continue
        proj = os.path.basename(os.path.dirname(f))
        m = d.get("materials", {})

        def note(rid, name, kind, path="", extra=None):
            if not rid:
                return
            e = L["names"].setdefault(str(rid), {"name": name, "kind": kind, "uses": 0, "projects": []})
            e["name"], e["kind"] = name or e["name"], kind
            e["uses"] += 1
            if path:
                e["path"] = path
            if proj not in e["projects"]:
                e["projects"].append(proj)
            if extra:
                e.update(extra)

        for a in m.get("material_animations", []):
            for x in a.get("animations", []):
                note(x.get("resource_id"), x.get("name"), "anim_" + x.get("type", ""), x.get("path", ""),
                     {"material_type": x.get("material_type")})
                L["templates"]["animation"] = x
        for e in m.get("transitions", []):
            note(e.get("resource_id"), e.get("name"), "transition", e.get("path", ""))
            L["templates"]["transition"] = e
        for e in m.get("video_effects", []):
            note(e.get("resource_id"), e.get("name"), e.get("type", "video_effect"), e.get("path", ""),
                 {"adjust_params": e.get("adjust_params")})
            L["templates"]["video_effect"] = e
        for e in m.get("effects", []):
            if e.get("type") == "filter":
                note(e.get("resource_id"), e.get("name"), "filter", e.get("path", ""))
        for t in d.get("tracks", []):
            if t.get("type") == "effect" and t.get("segments"):
                L["templates"]["effect_track"] = {k: v for k, v in t.items() if k != "segments"}
                L["templates"]["effect_segment"] = t["segments"][0]
            for s in t.get("segments", []):
                for k in s.get("common_keyframes", []) or []:
                    if k.get("keyframe_list"):
                        L["templates"]["keyframe"] = k["keyframe_list"][0]
    os.makedirs(os.path.dirname(LEARN_FILE), exist_ok=True)
    json.dump(L, open(LEARN_FILE, "w"), ensure_ascii=False, indent=1)
    global _learned
    _learned = L
    if not quiet:
        print(f"{len(files)} Projekte, {len(L['names'])} Effekt-IDs gelernt, Vorlagen: {sorted(L['templates'])}")
    return L


# ---------------------------------------------------------------- suchen
# Viele Katalognamen sind chinesisch: deutsche/englische Suchwörter → chinesische Teilwörter
ALIAS = {"wackeln": ["抖动", "震动", "晃动", "shake"], "shake": ["抖动", "震动", "晃动"], "zittern": ["抖动"],
         "blitz": ["闪", "flash"], "flash": ["闪"], "zoom": ["放大", "缩小", "拉近", "缩放"],
         "heranzoomen": ["放大", "拉近"], "rauszoomen": ["缩小", "拉远"], "unscharf": ["模糊", "blur"],
         "blur": ["模糊"], "glitch": ["故障"], "stoerung": ["故障"], "farbstorung": ["色差故障"],
         "einblenden": ["渐显", "fade"], "ausblenden": ["渐隐", "fade"], "fade": ["渐显", "渐隐", "叠化"],
         "schieben": ["滑", "推", "slide"], "slide": ["滑", "推"], "drehen": ["旋转", "spin"],
         "rotate": ["旋转"], "licht": ["光"], "light": ["光"], "feuer": ["火"], "herz": ["爱心", "心"],
         "regen": ["雨"], "schnee": ["雪"], "vhs": ["VHS", "录像"], "retro": ["复古"], "film": ["胶片", "电影"],
         "weiss": ["白"], "schwarz": ["黑"], "wischen": ["擦除", "wipe"], "springen": ["弹", "跳"],
         "pulsieren": ["脉冲", "心跳"], "beben": ["震动"], "kamera": ["镜头"], "rgb": ["RGB", "色差"]}


def search(query, cat=None, free_only=False, limit=30):
    q = _norm(query)
    terms = [q] + [_norm(x) if x.isascii() else x for x in ALIAS.get(q, [])]
    names = learned()["names"]
    hits = []
    for c, rows in catalog().items():
        if cat and c != cat:
            continue
        for r in rows:
            de = names.get(r["resource_id"], {}).get("name", "")
            hay = " ".join([_norm(r["name"]), r["name"], _norm(de), r["resource_id"]])
            if q and not any(t in hay for t in terms) and q != r["resource_id"]:
                continue
            if free_only and r.get("vip"):
                continue
            score = (0 if _norm(de) == q or _norm(r["name"]) == q or r["resource_id"] == q else 1,
                     0 if de else 1, r.get("vip", False))
            hits.append((score, dict(r, cat=c, name_de=de, used=names.get(r["resource_id"], {}).get("uses", 0))))
    hits.sort(key=lambda h: h[0])
    return [h[1] for h in hits[:limit]]


def resolve(spec, cats):
    """Name (deutsch/englisch/chinesisch) oder ID → Katalogeintrag. cats = erlaubte Kategorien."""
    if isinstance(spec, dict):
        return spec
    cats = [cats] if isinstance(cats, str) else list(cats)
    for c in cats:
        res = search(str(spec), cat=c, limit=5)
        exact = [r for r in res if str(spec) in (r["resource_id"], r["name"], r["name_de"])
                 or _norm(spec) in (_norm(r["name"]), _norm(r["name_de"]))]
        if exact:
            return exact[0]
    # unbekannt im Katalog, aber in eigenen Projekten gesehen
    for rid, e in learned()["names"].items():
        if str(spec) in (rid, e.get("name")):
            return {"name": e["name"], "resource_id": rid, "effect_id": rid, "cat": cats[0], "name_de": e["name"]}
    raise KeyError(f"Effekt '{spec}' nicht gefunden in {cats} – `capcut_fx.py search {spec}` probieren")


def _path(rid):
    return learned()["names"].get(str(rid), {}).get("path", "")


# ---------------------------------------------------------------- schreiben
def _seg_is_text(d, seg):
    return any(t["type"] == "text" and seg in t["segments"] for t in d["tracks"])


def add_animation(d, seg, spec, kind="in", duration_us=None):
    """Ein-/Aus-/Kombi-/Loop-Animation an ein Video- oder Textsegment hängen (ersetzt gleiche Art)."""
    text = _seg_is_text(d, seg)
    kinds = {"in": "text_in" if text else "video_in", "out": "text_out" if text else "video_out",
             "combo": "video_combo", "loop": "text_loop"}
    r = resolve(spec, kinds[kind])
    seg_dur = seg["target_timerange"]["duration"]
    dur = seg_dur if kind in ("combo", "loop") else int(duration_us or r.get("dur_us") or 500000)
    dur = min(dur, seg_dur)
    start = seg_dur - dur if kind == "out" else 0
    mats = d["materials"].setdefault("material_animations", [])
    mat = next((m for m in mats if m["id"] in seg.get("extra_material_refs", [])), None)
    if mat is None:
        mat = {"id": _uid(), "type": "sticker_animation", "animations": [], "multi_language_current": "none"}
        mats.append(mat)
        seg.setdefault("extra_material_refs", []).append(mat["id"])
    t = ANIM_KIND[kind]
    mat["animations"] = [a for a in mat["animations"] if a.get("type") != t]
    a = copy.deepcopy(learned()["templates"].get("animation", {}))
    a.update({"id": "", "type": t, "start": start, "duration": dur, "path": _path(r["resource_id"]),
              "platform": "all", "resource_id": r["resource_id"], "third_resource_id": r["resource_id"],
              "source_platform": 1, "name": r.get("name_de") or r["name"], "category_id": "", "category_name": "",
              "panel": "" if text else "video", "material_type": "sticker" if text else "video",
              "anim_adjust_params": None, "request_id": ""})
    mat["animations"].append(a)
    return a


def add_transition(d, seg, spec, duration_us=None):
    """Übergang am Ende von seg zum nächsten Clip derselben Spur."""
    r = resolve(spec, "transition")
    mats = d["materials"].setdefault("transitions", [])
    refs = seg.setdefault("extra_material_refs", [])
    old = {m["id"] for m in mats if m["id"] in refs}
    refs[:] = [x for x in refs if x not in old]
    d["materials"]["transitions"] = [m for m in mats if m["id"] not in old]
    e = copy.deepcopy(learned()["templates"].get("transition", {}))
    e.update({"id": _uid(), "type": "transition", "name": r.get("name_de") or r["name"],
              "effect_id": r["effect_id"], "resource_id": r["resource_id"], "third_resource_id": r["resource_id"],
              "duration": int(duration_us or r.get("dur_us") or 500000), "is_overlap": r.get("overlap", True),
              "path": _path(r["resource_id"]), "platform": "all", "category_id": "", "category_name": "",
              "request_id": "", "source_platform": 1})
    d["materials"]["transitions"].append(e)
    refs.append(e["id"])
    return e


def add_keyframes(seg, prop, points, curve="Line"):
    """points = [(zeit_µs_ab_Segmentstart, wert), ...]. prop: scale, scale_x/y, x, y, rotation, alpha, volume …
    x/y in halben Bildbreiten/-höhen wie clip.transform; scale 1.0 = unverändert (bezogen auf clip.scale)."""
    ptype = KF_PROP[prop]
    if prop == "scale":
        seg.setdefault("uniform_scale", {"on": True, "value": 1.0})
        if seg["uniform_scale"] is None:
            seg["uniform_scale"] = {"on": True, "value": 1.0}
        seg["uniform_scale"]["on"] = True
    kfs = seg.setdefault("common_keyframes", [])
    kfs[:] = [k for k in kfs if k.get("property_type") != ptype]
    tpl = learned()["templates"].get("keyframe", {})
    lst = []
    for t, v in sorted(points):
        k = copy.deepcopy(tpl)
        k.update({"id": _uid(), "curveType": curve, "time_offset": int(t),
                  "left_control": {"x": 0.0, "y": 0.0}, "right_control": {"x": 0.0, "y": 0.0},
                  "values": [float(v)], "string_value": "", "graphID": ""})
        lst.append(k)
    kfs.append({"id": _uid(), "material_id": "", "property_type": ptype, "keyframe_list": lst})
    return kfs[-1]


def add_scene_effect(d, spec, start_us, dur_us, params=None):
    """Videoeffekt (z. B. Wackeln, Blitz, Farbstörung) auf eigener Effektspur über alle Clips."""
    r = resolve(spec, ["scene_effect", "face_effect"])
    T = learned()["templates"]
    e = copy.deepcopy(T.get("video_effect", {}))
    known = {p["name"]: p for p in r.get("params") or []}
    adj = [{"name": n, "value": float((params or {}).get(n, p["default"])), "default_value": p["default"]}
           for n, p in known.items()]
    e.update({"id": _uid(), "effect_id": r["effect_id"], "resource_id": r["resource_id"],
              "name": r.get("name_de") or r["name"], "type": "face_effect" if r["cat"] == "face_effect" else "video_effect",
              "path": _path(r["resource_id"]), "value": 1.0, "category_id": "", "category_name": "",
              "platform": "all", "apply_target_type": 2, "source_platform": 1, "adjust_params": adj,
              "render_index": 0, "track_render_index": 0, "common_keyframes": [], "request_id": "",
              "time_range": None, "apply_time_range": None, "bind_segment_id": "", "version": ""})
    d["materials"].setdefault("video_effects", []).append(e)
    tracks = [t for t in d["tracks"] if t["type"] == "effect"]
    s_new = {"start": int(start_us), "duration": int(dur_us)}
    track = None
    for t in tracks:  # Spur ohne Überlappung wiederverwenden
        if all(s["target_timerange"]["start"] + s["target_timerange"]["duration"] <= start_us or
               s["target_timerange"]["start"] >= start_us + dur_us for s in t["segments"]):
            track = t
            break
    if track is None:
        track = copy.deepcopy(T.get("effect_track", {"type": "effect", "flag": 0, "attribute": 0,
                                                      "name": "", "is_default_name": True}))
        track.update({"id": _uid(), "type": "effect", "segments": []})
        d["tracks"].append(track)
    seg = copy.deepcopy(T.get("effect_segment", {}))
    seg.update({"id": _uid(), "material_id": e["id"], "source_timerange": None, "target_timerange": s_new,
                "render_timerange": {"start": 0, "duration": 0}, "extra_material_refs": [],
                "render_index": 11000, "track_render_index": len(tracks), "common_keyframes": [],
                "keyframe_refs": [], "visible": True, "speed": 1.0, "volume": 1.0})
    track["segments"].append(seg)
    track["segments"].sort(key=lambda s: s["target_timerange"]["start"])
    return seg


def describe(d):
    m = d["materials"]
    out = []
    for a in m.get("material_animations", []):
        for x in a.get("animations", []):
            out.append(f"Animation {x['type']:5} {x['name']}  ({x['resource_id']}, {x['duration']/1e6:.2f}s)")
    for e in m.get("transitions", []):
        out.append(f"Übergang  {e['name']}  ({e['resource_id']}, {e['duration']/1e6:.2f}s)")
    for e in m.get("video_effects", []):
        out.append(f"Effekt    {e['name']}  ({e['resource_id']})")
    n = sum(len(s.get("common_keyframes") or []) for t in d["tracks"] for s in t["segments"])
    out.append(f"Keyframe-Spuren: {n}")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
    elif a[0] == "learn":
        learn()
    elif a[0] == "cats":
        print({k: len(v) for k, v in catalog().items()})
    elif a[0] == "list":
        print("\n".join(describe(json.load(open(a[1])))))
    elif a[0] == "search":
        cat = a[a.index("--cat") + 1] if "--cat" in a else None
        for r in search(a[1], cat=cat, free_only="--free" in a):
            print(f"{r['cat']:12} {r['resource_id']}  {r['name']:28} {r['name_de']:22} "
                  f"{'VIP ' if r.get('vip') else ''}{'genutzt %dx' % r['used'] if r['used'] else ''}")
    else:
        print(__doc__)
