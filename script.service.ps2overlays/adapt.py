"""Colour maths for the 'Adaptive (from artwork)' colour option (no Kodi imports).

dominant_colour() picks the most prominent *colourful* hue of an image (greys and
near-black are ignored), returned as a vivid RRGGBB base colour. The overlays turn
that base into their own shades with the helpers below."""
import colorsys
import math

FALLBACK = '4A8CF0'          # used until artwork is known, and for grey / colourless artwork


def _hex(rgb):
    return '%02X%02X%02X' % tuple(max(0, min(255, int(round(c * 255)))) for c in rgb)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def dominant_colour(pixels):
    """pixels: iterable of (r, g, b) 0-255. Returns 'RRGGBB' or None (no usable colour)."""
    bins = 24
    weight = [0.0] * bins
    vec = [[0.0, 0.0, 0.0, 0.0] for _ in range(bins)]       # sum cos, sin, s, w per bin
    n = 0
    total = 0.0
    for r, g, b in pixels:
        n += 1
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        if v < 0.14 or s < 0.12:
            continue
        w = (s ** 1.5) * (v ** 0.7)
        total += w
        k = int(h * bins) % bins
        ang = h * 2 * math.pi
        for kk, f in ((k, 1.0), ((k - 1) % bins, 0.5), ((k + 1) % bins, 0.5)):
            weight[kk] += w * f
        e = vec[k]
        e[0] += w * math.cos(ang)
        e[1] += w * math.sin(ang)
        e[2] += w * s
        e[3] += w
    if not n or total / n < 0.012:
        return None
    best = max(range(bins), key=lambda i: weight[i])
    # hue / saturation of the winning bin and its two neighbours
    cs = sn = sat = w = 0.0
    for kk in (best, (best - 1) % bins, (best + 1) % bins):
        e = vec[kk]
        cs += e[0]; sn += e[1]; sat += e[2]; w += e[3]
    if w <= 0:
        return None
    hue = (math.atan2(sn, cs) / (2 * math.pi)) % 1.0
    return vivid(_hex(colorsys.hsv_to_rgb(hue, min(1.0, sat / w), 0.95)))


def vivid(base):
    """Keep the hue, force a clear saturation and a bright value."""
    h, s, v = colorsys.rgb_to_hsv(*_rgb(base))
    return _hex(colorsys.hsv_to_rgb(h, max(0.45, min(0.92, s)), 0.95))


def hsv(base, s_mul, v):
    """Same hue as base, saturation scaled, value set."""
    h, s, _ = colorsys.rgb_to_hsv(*_rgb(base))
    return _hex(colorsys.hsv_to_rgb(h, max(0.0, min(1.0, s * s_mul)), max(0.0, min(1.0, v))))


def mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x * (1 - t) + y * t for x, y in zip(ra, rb)))


def wave_palette(base):
    """(dark, mid, light, accent, tint) for the Waves overlay."""
    return (hsv(base, 0.95, 0.20), hsv(base, 0.85, 0.48), hsv(base, 0.60, 0.82),
            hsv(base, 0.70, 0.62), hsv(base, 0.40, 0.88))


def distance(a, b):
    """How different two colours look (0 - ~440, plain RGB distance)."""
    ra, rb = _rgb(a), _rgb(b)
    return math.sqrt(sum(((x - y) * 255.0) ** 2 for x, y in zip(ra, rb)))


def lerp(a, b, t):
    """Blend a -> b through the colour wheel (shortest way round), so the colour
    stays vivid in between instead of going grey."""
    ha, sa, va = colorsys.rgb_to_hsv(*_rgb(a))
    hb, sb, vb = colorsys.rgb_to_hsv(*_rgb(b))
    dh = ((hb - ha + 0.5) % 1.0) - 0.5
    return _hex(colorsys.hsv_to_rgb((ha + dh * t) % 1.0, sa + (sb - sa) * t, va + (vb - va) * t))
