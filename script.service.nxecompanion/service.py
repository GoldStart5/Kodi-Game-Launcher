# -*- coding: utf-8 -*-
"""NXE Companion: small helper service for the NXE Reborn skin.

Home-window properties it publishes (read by the skin):
  nxe.companion  '1' while the service runs under skin.nxe
  nxe.tint       sparkle colour, AARRGGBB (adaptive: artwork of the focused item, else the wallpaper)
  nxe.focus      '1' / '0' : is Kodi the foreground window (sparkles stop drawing when '0')
  nxe.pagefloor  floor setting of the current library page: show / hide / auto
It watches that last property: when the skin changes it, the value is stored for the page
that was showing (Container.FolderPath), and it is restored when you come back to that page.

Cost: about six Kodi info calls every 0.15 seconds while Kodi has focus, one image
read per new artwork (in a helper thread, cached), nothing at all while Kodi is in the background."""
import colorsys
import io
import json
import math
import os
import threading
import time
from urllib.parse import unquote

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON = xbmcaddon.Addon()
HOME = xbmcgui.Window(10000)
SKIN = 'skin.nxe'
DEFAULT_WALL = 'special://skin/media/nxe/background.jpg'
WARM_WHITE = 'FFF2D8'
THRESHOLD = 28.0
PROPS = ('nxe.companion', 'nxe.tint', 'nxe.focus', 'nxe.pagefloor')


def log(msg):
    xbmc.log('[NXE Companion] %s' % msg, xbmc.LOGINFO)


# ------------------------------------------------------------------ colour maths
def _rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _hex(c):
    return '%02X%02X%02X' % tuple(max(0, min(255, int(round(x * 255)))) for x in c)


def mix(a, b, t):
    return _hex(tuple(x * (1 - t) + y * t for x, y in zip(_rgb(a), _rgb(b))))


def distance(a, b):
    return math.sqrt(sum(((x - y) * 255.0) ** 2 for x, y in zip(_rgb(a), _rgb(b))))


def blend(a, b, t):
    """Straight crossfade in RGB with an ease. (The old version went round the colour wheel, so a change from
    orange to blue passed through green and purple: that was the flashing of other colours.)"""
    t = t * t * (3 - 2 * t)
    return mix(a, b, t)


def dominant(pixels):
    """Most prominent colourful hue of the picture (greys / near-black ignored) as RRGGBB, or None."""
    bins = 24
    wt = [0.0] * bins
    sat = [0.0] * bins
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
        wt[k] += w
        sat[k] += w * s
    if not n or total / n < 0.012:
        return None
    best = max(range(bins), key=lambda i: wt[i] + 0.5 * (wt[(i - 1) % bins] + wt[(i + 1) % bins]))
    if wt[best] <= 0:
        return None
    hue = ((best + 0.5) / bins) % 1.0
    s = max(0.7, min(1.0, sat[best] / wt[best] * 1.25))
    return _hex(colorsys.hsv_to_rgb(hue, s, 1.0))


def tint_of(base):
    return mix(base, 'FFFFFF', 0.2)


# ------------------------------------------------------------------ Kodi has the foreground?
class FocusWatcher(object):
    def __init__(self):
        self._pid = os.getpid()
        self._ok = False
        self._last = True
        if os.name != 'nt':
            return
        try:
            import ctypes
            from ctypes import wintypes
            u = ctypes.WinDLL('user32', use_last_error=True)
            u.GetForegroundWindow.argtypes = []
            u.GetForegroundWindow.restype = wintypes.HWND
            u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            u.GetWindowThreadProcessId.restype = wintypes.DWORD
            self._c, self._w, self._u = ctypes, wintypes, u
            self._ok = True
        except Exception as exc:
            log('focus detection unavailable: %r' % exc)

    def has_focus(self):
        if not self._ok:
            return True
        try:
            hwnd = self._u.GetForegroundWindow()
            if not hwnd:
                return self._last
            pid = self._w.DWORD(0)
            self._u.GetWindowThreadProcessId(hwnd, self._c.byref(pid))
            self._last = (pid.value == self._pid)
        except Exception:
            self._last = True
        return self._last


# ------------------------------------------------------------------ adaptive colour
class Adaptive(object):
    def __init__(self):
        self.target = None        # colour (RRGGBB base) we are heading to
        self.shown = None         # colour currently published
        self._from = None
        self._t = 1.0
        self._seen = None
        self._seen_at = 0.0
        self._done = None         # source the current target came from
        self._job = None
        self._result = None
        self._cache = {}
        self._lock = threading.Lock()
        self._evt = threading.Event()
        self._thread = None
        self._stopping = False
        self._warned = False
        self.fading = False

    @staticmethod
    def source():
        for label in ('ListItem.Art(fanart)', 'ListItem.Art(tvshow.fanart)', 'ListItem.Art(thumb)'):
            v = xbmc.getInfoLabel(label)
            if v:
                return v
        wall = xbmc.getInfoLabel('Skin.String(Background.Image)')
        return wall or DEFAULT_WALL

    @staticmethod
    def is_artwork(src):
        return src != (xbmc.getInfoLabel('Skin.String(Background.Image)') or DEFAULT_WALL)

    def _accept(self, base):
        base = base or WARM_WHITE
        if self.target is not None and distance(base, self.target) < THRESHOLD:
            return
        self._from = self.shown or base
        self.target = base
        self._t = 0.0

    def poll(self):
        """Look at what is showing (call about twice a second)."""
        with self._lock:
            res, self._result = self._result, None
        if res is not None:
            self._cache[res[0]] = res[1]
            if res[0] == self._done:        # a late answer for something no longer showing is only cached
                self._accept(res[1])
        src = self.source()
        now = time.time()
        if src != self._seen:
            self._seen, self._seen_at = src, now
        # artwork: react quickly; falling back to the wallpaper waits a little, because focus often
        # passes through items whose artwork has not loaded yet (that caused the extra colour flashes)
        settle = 0.35 if self.is_artwork(src) else 0.9
        if src != self._done and now - self._seen_at >= settle:
            self._done = src
            if src in self._cache:
                self._accept(self._cache[src])
            else:
                self._submit(src)

    def tick(self, dt):
        """Advance the cross-fade; returns the new AARRGGBB when it changed."""
        if self.target is None:
            return None
        if self._t < 1.0:
            self._t = min(1.0, self._t + dt / 0.7)
            self.shown = blend(self._from, self.target, self._t)
            self.fading = self._t < 1.0
            return 'FF' + tint_of(self.shown)
        self.fading = False
        return None

    def current(self):
        return 'FF' + tint_of(self.shown or WARM_WHITE)

    def _submit(self, path):
        with self._lock:
            self._job = path
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name='nxecompanion-colour')
            self._thread.daemon = True
            self._thread.start()
        self._evt.set()

    def stop(self):
        """End the colour thread. Kodi waits for every thread of an add-on before it can exit."""
        self._stopping = True
        self._evt.set()
        if self._thread is not None:
            self._thread.join()

    def _run(self):
        while not self._stopping:
            self._evt.wait()
            self._evt.clear()
            if self._stopping:
                break
            with self._lock:
                path, self._job = self._job, None
            if not path:
                continue
            try:
                col = self._compute(path)
            except Exception as exc:
                log('colour failed: %r' % exc)
                col = None
            with self._lock:
                self._result = (path, col)

    @staticmethod
    def _source_file(p):
        try:
            name = xbmc.getCacheThumbName(p)
            base = name.rsplit('.', 1)[0]
            for ext in ('jpg', 'png'):
                cand = 'special://thumbnails/%s/%s.%s' % (base[0], base, ext)
                if xbmcvfs.exists(cand):
                    return cand
        except Exception:
            pass
        if p.startswith('image://'):
            p = unquote(p[8:]).rstrip('/')
        return p

    def _compute(self, path):
        try:
            from PIL import Image
        except Exception:
            if not self._warned:
                self._warned = True
                log('Pillow add-on (script.module.pil) not found: sparkles stay warm white')
            return None
        f = xbmcvfs.File(self._source_file(path))
        try:
            data = bytes(f.readBytes())
        finally:
            f.close()
        if not data or len(data) > 30 * 1024 * 1024:
            return None
        im = Image.open(io.BytesIO(data))
        try:
            im.draft('RGB', (240, 240))
        except Exception:
            pass
        im = im.convert('RGB').resize((64, 36))
        return dominant(list(im.getdata()))


# ------------------------------------------------------------------ floor setting per library page
class PageFloor(object):
    def __init__(self):
        self.dir = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
        self.file = os.path.join(self.dir, 'floor_pages.json')
        self.data = {}
        self.key = None
        self.last_pub = ''
        try:
            with open(self.file, 'r', encoding='utf-8') as fh:
                self.data = json.load(fh)
        except Exception:
            self.data = {}

    def _save(self):
        try:
            if not os.path.isdir(self.dir):
                xbmcvfs.mkdirs(self.dir)
            tmp = self.file + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as fh:
                json.dump(self.data, fh)
            os.replace(tmp, self.file)
        except Exception as exc:
            log('could not save floor pages: %r' % exc)

    def step(self):
        prop = HOME.getProperty('nxe.pagefloor')
        if prop != self.last_pub:                      # the skin changed it: remember it for this page
            self.last_pub = prop
            if self.key:
                if prop in ('show', 'hide'):
                    self.data[self.key] = prop
                else:
                    self.data.pop(self.key, None)
                if len(self.data) > 3000:
                    for k in list(self.data)[:200]:
                        self.data.pop(k, None)
                self._save()
        if xbmc.getCondVisibility('System.HasModalDialog'):
            return                                      # a dialog is open: the page behind is unchanged
        key = None
        if xbmc.getCondVisibility('Window.IsMedia'):
            key = xbmc.getInfoLabel('Container.FolderPath') or None
        if key != self.key:
            self.key = key
            want = self.data.get(key, '') if key else ''
            if want != prop:
                HOME.setProperty('nxe.pagefloor', want)
            self.last_pub = want


# ------------------------------------------------------------------ main
def clear():
    for p in PROPS:
        HOME.clearProperty(p)


def main():
    mon = xbmc.Monitor()
    focus = FocusWatcher()
    adaptive = Adaptive()
    pages = PageFloor()
    active = False
    in_focus = None
    n = 0
    last = time.time()
    log('started')
    while not mon.abortRequested():
        if n % 20 == 0:
            now_active = (xbmc.getSkinDir() == SKIN)
            if now_active != active:
                active = now_active
                if active:
                    HOME.setProperty('nxe.companion', '1')
                    HOME.setProperty('nxe.tint', adaptive.current())
                else:
                    clear()
                    in_focus = None
        n += 1
        if not active:
            if mon.waitForAbort(5.0):
                break
            n = 0
            continue
        f = focus.has_focus()
        if f != in_focus:
            in_focus = f
            HOME.setProperty('nxe.focus', '1' if f else '0')
        if not f:
            if mon.waitForAbort(1.0):
                break
            last = time.time()
            continue
        now = time.time()
        dt = now - last
        last = now
        adaptive.poll()
        col = adaptive.tick(dt)
        if col:
            HOME.setProperty('nxe.tint', col)
        elif adaptive.target is not None and HOME.getProperty('nxe.tint') == '':
            HOME.setProperty('nxe.tint', adaptive.current())
        pages.step()
        if mon.waitForAbort(0.05 if adaptive.fading else 0.15):
            break
    adaptive.stop()
    clear()
    log('stopped')


if __name__ == '__main__':
    main()
