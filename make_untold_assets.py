"""Grafiken für das Format „Untold Facts“ (deutsche Nachbauten von @untldfcts, eingerichtet 30.11.2026):
  label <Text> <out.png>          transparentes 1080x1920-PNG: weißes Kästchen mit Namen + 😳 oben (im TikTok-Frame, y≈230)
  hook  <bild> <Titel> <out.png>  1080x1920-Hookbild: unscharfer Hintergrund + Bild mittig + weißes Titel-Kästchen (2–3 Zeilen)
Schrift Helvetica Bold, Emoji aus Apple Color Emoji (Bitmap 160 px, skaliert)."""
import sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

FONT = '/System/Library/Fonts/Helvetica.ttc'
EMOJI = '/System/Library/Fonts/Apple Color Emoji.ttc'
W, H = 1080, 1920


def font(size):
    return ImageFont.truetype(FONT, size, index=1)  # Helvetica Bold


def emoji_img(ch, px):
    f = ImageFont.truetype(EMOJI, 160)
    im = Image.new('RGBA', (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=f, embedded_color=True)
    im = im.crop(im.getbbox())
    return im.resize((px, int(px * im.height / im.width)), Image.LANCZOS)


def split_emoji(text):
    t = text.rstrip()
    if t and ord(t[-1]) > 0x2000:
        return t[:-1].rstrip(), t[-1]
    return t, None


def wrap(text, f, maxw):
    if '\n' in text:   # feste Umbrüche wie im CapCut-Text
        return [l.strip() for l in text.split('\n')]
    lines, cur = [], ''
    for w in text.split():
        trial = (cur + ' ' + w).strip()
        if f.getlength(trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    return lines


def box(canvas, text, cy, size, maxw):
    """Weißes Kästchen (abgerundet) mit schwarzem Text, mittig bei cy; letzte Zeile endet ggf. mit Emoji."""
    body, emo = split_emoji(text)
    f = font(size)
    lines = wrap(body, f, maxw - (size if emo else 0))
    lh = int(size * 1.22)
    widths = [f.getlength(l) for l in lines]
    if emo:
        widths[-1] += size * 1.4
    bw = int(max(widths)) + 2 * int(size * 0.55)
    bh = lh * len(lines) + int(size * 0.7)
    x0, y0 = (W - bw) // 2, int(cy - bh / 2)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=int(size * 0.35), fill=(255, 255, 255, 255))
    y = y0 + int(size * 0.35)
    for i, l in enumerate(lines):
        lw = widths[i]
        x = (W - lw) / 2
        d.text((x, y), l, font=f, fill=(0, 0, 0, 255))
        if emo and i == len(lines) - 1:
            e = emoji_img(emo, int(size * 1.0))
            canvas.alpha_composite(e, (int(x + f.getlength(l) + size * 0.3), int(y + size * 0.05)))
        y += lh
    return canvas


def label(text, out, cy=232, size=46):
    c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    box(c, text, cy, size, 860)
    c.save(out)


def hook(img, title, out, cy=1010, size=50):
    im = ImageOps.exif_transpose(Image.open(img)).convert('RGB')
    bg = ImageOps.fit(im, (W, H)).filter(ImageFilter.GaussianBlur(40))
    s = min(W / im.width, H / im.height) * 1.2
    ph = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    bg.paste(ph, ((W - ph.width) // 2, (H - ph.height) // 2))
    c = bg.convert('RGBA')
    box(c, title, cy, size, 800)
    c.convert('RGB').save(out)


if __name__ == '__main__':
    if sys.argv[1] == 'label':
        label(sys.argv[2], os.path.expanduser(sys.argv[3]))
    elif sys.argv[1] == 'hook':
        hook(os.path.expanduser(sys.argv[2]), sys.argv[3], os.path.expanduser(sys.argv[4]))
    print('OK', sys.argv[-1])
