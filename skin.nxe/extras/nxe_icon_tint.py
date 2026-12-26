# Sets Skin.String(nxe_icon_tint): a bright shade of the box colour (AARRGGBB),
# with alpha taken from the Icon colour intensity setting.
import colorsys

import xbmc


def read(name):
    return xbmc.getInfoLabel('Skin.String({})'.format(name)).strip()


def main():
    # same order as $VAR[NxeCard]
    colour = read('nxebox.color') or read('focuscolor.name') or 'FF5E9E1F'
    try:
        r, g, b = (int(colour[-6:][i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return
    h, s, _ = colorsys.rgb_to_hsv(r, g, b)
    if s >= 0.25:  # greys stay grey
        s = 0.7
    try:
        level = min(100, max(10, int(read('nxe_icon_color_level'))))
    except ValueError:
        level = 50
    argb = [level * 255 // 100] + [int(round(c * 255)) for c in colorsys.hsv_to_rgb(h, s, 1.0)]
    xbmc.executebuiltin('Skin.SetString(nxe_icon_tint,{})'.format(''.join('{:02X}'.format(v) for v in argb)))


main()
