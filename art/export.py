"""Turns the renders into the site images. python export.py <folder with cup.png icon.png floor.png badge.png>"""
import sys, pathlib
import numpy as np
from PIL import Image, ImageChops, ImageFilter

src, site = pathlib.Path(sys.argv[1]), pathlib.Path(__file__).resolve().parent.parent / 'site'
load = lambda n: Image.open(src / f'{n}.png').convert('RGBA')
BG = (5, 7, 11)


def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def icon(scale):
    """Cup on a near-black studio: faint warm glow behind, mirror floor fading out, light bloom on the highlights."""
    cup, floor = load('icon'), load('floor'); N = cup.width
    x0, y0, x1, y1 = cup.getchannel('A').point(lambda a: 255 * (a > 128)).getbbox()
    s = scale * N / (y1 - y0)
    yy, xx = np.mgrid[0:N, 0:N]
    m = smooth((yy - y1 + .10 * N) / (.07 * N)) * smooth((N - 1 - yy) / (N - y1)) * smooth((1 - abs(xx - N / 2) / (.5 * N)) * 1.6)
    floor.putalpha(ImageChops.multiply(floor.getchannel('A'), Image.fromarray((m * 170).astype('u1'))))
    g = np.exp(-(((xx - N / 2) / (.36 * N))**2 + ((yy - .46 * N) / (.40 * N))**2))[..., None] * np.array([30, 23, 13])
    out = Image.fromarray(np.clip(np.array(BG) + g + np.random.default_rng(1).normal(0, .5, (N, N, 1)), 0, 255).astype('u1')).convert('RGBA')
    n = round(N * s); at = (round(N / 2 - (x0 + x1) / 2 * s), round(N / 2 - (y0 + y1) / 2 * s))
    for layer in (floor, cup):
        pad = Image.new('RGBA', (N, N)); pad.paste(layer.resize((n, n), Image.LANCZOS), at); out.alpha_composite(pad)
    rgb = out.convert('RGB')
    hot = rgb.point(lambda v: max(0, v - 170) * 2).filter(ImageFilter.GaussianBlur(N / 45)).point(lambda v: v * .35)
    return ImageChops.screen(rgb, hot), pad.getchannel('A')


def save(im, name, px):
    im.resize((px, px), Image.LANCZOS).filter(ImageFilter.UnsharpMask(.8, 60, 0)).save(site / name, optimize=True)


big, _ = icon(.86)
save(big, 'icon-512.png', 512); save(big, 'icon-192.png', 192)
mask, a = icon(.70)
save(mask, 'icon-maskable-512.png', 512)
yy, xx = np.nonzero(np.array(a) > 20); N = a.width
assert np.hypot(yy - N / 2, xx - N / 2).max() <= .4 * N, 'maskable cup leaves the safe circle'

cup = load('cup'); cup = cup.crop(cup.getchannel('A').getbbox())
cup.resize((round(cup.width * 600 / cup.height), 600), Image.LANCZOS).save(site / 'trophy.webp', quality=86, method=6)

a = load('badge').getchannel('A'); a = a.crop(a.getbbox()); a = a.resize((round(a.width * 88 / a.height), 88), Image.LANCZOS)
badge = Image.new('RGBA', (96, 96), (255, 255, 255, 0)); al = Image.new('L', (96, 96)); al.paste(a, ((96 - a.width) // 2, 4))
badge.putalpha(al); badge.save(site / 'badge-96.png', optimize=True)

for f, kb in (('trophy.webp', 80), ('icon-512.png', 350), ('icon-maskable-512.png', 350), ('icon-192.png', 80), ('badge-96.png', 10)):
    p = site / f; print(f, Image.open(p).size, f'{p.stat().st_size / 1024:.0f} KB'); assert p.stat().st_size < kb * 1024, f
