#!/usr/bin/env python3
"""„Folge mir für mehr“-Animation (Nutzer 25.11.2026: in Film-Videos zwischen Sekunde 40 und 45).
Weiße Pille mit Profilbild (Filme-Follow/avatar.png), Text, rotem „Folgen“-Knopf; eine Hand tippt drauf,
Knopf wird zu „Gefolgt ✓“, dann verschwindet alles. Ausgabe: ProRes 4444 mit Alpha (für ffmpeg-overlay).
Aufruf: [FOLLOW_AVATAR=bild] [FOLLOW_SUB="für mehr …!"] python3 make_follow.py [out.mov]   (Standard ~/Movies/TikTok-Footage/Filme-Follow/follow.mov)
build_filme.py brennt die Datei mit "follow_at" in den Clip ein, der zu dem Zeitpunkt läuft."""
import os, sys, subprocess, math, shutil, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

DIR = os.path.expanduser('~/Movies/TikTok-Footage/Filme-Follow')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DIR, 'follow.mov')
W, H, FPS, DUR = 960, 400, 30, 3.8
BOLD = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
EMOJI = '/System/Library/Fonts/Apple Color Emoji.ttc'
f_big, f_small, f_btn = ImageFont.truetype(BOLD, 54), ImageFont.truetype(BOLD, 34), ImageFont.truetype(BOLD, 40)
hand = Image.new('RGBA', (180, 180), 0)
ImageDraw.Draw(hand).text((10, 10), '👆', font=ImageFont.truetype(EMOJI, 160), embedded_color=True)
hand = hand.crop(hand.getbbox()).resize((120, 140), Image.LANCZOS)
av = Image.open(os.path.expanduser(os.environ.get('FOLLOW_AVATAR', os.path.join(DIR, 'avatar.png')))).convert('RGBA').resize((180, 180), Image.LANCZOS)
m = Image.new('L', av.size, 0); ImageDraw.Draw(m).ellipse((0, 0, 179, 179), fill=255); av.putalpha(m)

def ease_back(t):  # 0..1 mit Überschwingen
    c = 1.70158; t -= 1
    return 1 + (c + 1) * t ** 3 + c * t ** 2

def card(followed, press):
    c = Image.new('RGBA', (900, 230), 0); d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, 899, 229), 115, fill=(255, 255, 255, 255))
    c.alpha_composite(av, (25, 25))
    d.text((228, 52), 'Folge mir', font=f_big, fill=(20, 20, 20))
    d.text((228, 118), os.environ.get('FOLLOW_SUB', 'für mehr Filmszenen!'), font=f_small, fill=(90, 90, 90))
    bw, bh = 250, 96; bx, by = 900 - bw - 35, (230 - bh) // 2
    s = 1 - 0.08 * press
    x0, y0 = bx + bw * (1 - s) / 2, by + bh * (1 - s) / 2
    col = (225, 225, 228) if followed else (254, 44, 85)
    d.rounded_rectangle((x0, y0, x0 + bw * s, y0 + bh * s), 22, fill=col)
    txt, tc = ('Gefolgt', (30, 30, 30)) if followed else ('+ Folgen', (255, 255, 255))
    tw = d.textlength(txt, font=f_btn) + (44 if followed else 0)
    tx0 = bx + (bw - tw) / 2
    d.text((tx0, by + 26), txt, font=f_btn, fill=tc)
    if followed:  # Haken selbst zeichnen (Arial hat kein ✓)
        cx = tx0 + tw - 30
        d.line([(cx, by + 50), (cx + 10, by + 61), (cx + 28, by + 36)], fill=tc, width=7, joint='curve')
    return c, (bx + bw / 2, by + bh / 2)

tmp = tempfile.mkdtemp()
N = int(DUR * FPS)
for i in range(N):
    t = i / FPS
    followed = t >= 1.9
    press = max(0.0, 1 - abs(t - 1.85) / 0.12) if 1.7 < t < 2.0 else 0.0
    c, (hx, hy) = card(followed, press)
    if t < 0.45: sc = max(0.01, ease_back(t / 0.45))
    elif t > DUR - 0.4: sc = max(0.01, 1 - (t - (DUR - 0.4)) / 0.4)
    else: sc = 1.0
    alpha = 1.0 if t < DUR - 0.4 else max(0.0, 1 - (t - (DUR - 0.4)) / 0.4)
    fr = Image.new('RGBA', (W, H), 0)
    # Schatten
    sh = Image.new('RGBA', (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((30, 45, 30 + 900, 45 + 230), 115, fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    layer = Image.new('RGBA', (W, H), 0); layer.alpha_composite(sh); layer.alpha_composite(c, (30, 35))
    # Hand: fährt 1.2–1.75 s von unten rechts zum Knopf, tippt, fährt 2.3–2.7 s wieder raus
    if 1.2 <= t <= 2.7:
        tx, ty = 30 + hx - 45, 35 + hy - 5
        if t < 1.75: k = (t - 1.2) / 0.55; k = 1 - (1 - k) ** 3; px, py = tx + (1 - k) * 160, ty + (1 - k) * 220
        elif t < 2.3: px, py = tx, ty + 10 * press
        else: k = (t - 2.3) / 0.4; px, py = tx + k * 160, ty + k * 220
        layer.alpha_composite(hand, (int(px), int(py)))
    if sc != 1.0:
        lw, lh = max(1, int(W * sc)), max(1, int(H * sc))
        small = layer.resize((lw, lh), Image.LANCZOS)
        layer = Image.new('RGBA', (W, H), 0); layer.alpha_composite(small, ((W - lw) // 2, (H - lh) // 2))
    if alpha < 1.0:
        a = layer.getchannel('A').point(lambda v: int(v * alpha)); layer.putalpha(a)
    fr.alpha_composite(layer)
    fr.save(os.path.join(tmp, f'{i:04d}.png'))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
subprocess.run([os.path.expanduser('~/bin/ffmpeg'), '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', OUT], check=True)
shutil.rmtree(tmp)
print('OK', OUT, DUR, 's')
