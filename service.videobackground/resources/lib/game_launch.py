# -*- coding: utf-8 -*-
"""Keeps the background off while Kodi Game Launcher starts a game.

Game Launcher reacts to its trigger video (Play.avi): it stops it at once, shows its
splash, starts the game and waits for the game to take the foreground. Without this, the
background would start again in that gap (a video stopped, nothing playing, Kodi still
in front) and play behind the splash while the game loads, and Game Launcher, which
stops any video played during a launch, could stop it again.

So when the trigger file plays, a "game launching" state begins, and the background stays
off until one of these happens:

  * the game took the foreground and Kodi is in front again  -> the game has ended;
  * Game Launcher's splash was seen and closed while Kodi stayed in front and nothing plays
    -> the launch was cancelled (Back on the splash) or failed;
  * Game Launcher's own splash timeout (+ splash time + a margin) passed while Kodi never
    lost the foreground -> safety net, so the background never stays off for good.

Game Launcher is not changed: its trigger name and timings are only read.
"""
import os
import threading
import time

import xbmcaddon

GL_ID = 'service.gamelauncher'
DEFAULT_TRIGGER = 'play.avi'
MARGIN = 10.0            # seconds added to Game Launcher's own timeout
CANCEL_SETTLE = 2.0      # splash gone, Kodi in front, nothing playing for this long


def _gl_settings():
    """(trigger name, timeout seconds) or None when Game Launcher is not installed."""
    try:
        a = xbmcaddon.Addon(GL_ID)
    except Exception:
        return None
    trigger = (a.getSetting('trigger_name') or DEFAULT_TRIGGER).strip().lower()

    def num(key, default, lo, hi):
        try:
            return min(hi, max(lo, int(a.getSetting(key) or default)))
        except ValueError:
            return default
    timeout = num('splash_timeout', 30, 5, 600) + num('splash_time', 3, 1, 7) + MARGIN
    return trigger, float(timeout)


class GameLaunch(object):
    def __init__(self, log, debug):
        self.log, self.debug = log, debug
        self._lock = threading.Lock()
        self.active = False
        self._since = 0.0
        self._timeout = 0.0
        self._lost_focus = False
        self._saw_splash = False
        self._quiet_since = None

    @staticmethod
    def is_trigger(path):
        """True when `path` is Game Launcher's trigger file."""
        if not path:
            return False
        gl = _gl_settings()
        if gl is None:
            return False
        name = os.path.basename(path.replace('\\', '/')).lower()
        return name == gl[0]

    def begin(self, path):
        """Trigger file started (called from Kodi's callback and from the service loop)."""
        gl = _gl_settings()
        with self._lock:
            if self.active:
                return
            self.active = True
            self._since = time.monotonic()
            self._timeout = gl[1] if gl else 60.0
            self._lost_focus = False
            self._saw_splash = False
            self._quiet_since = None
        self.log('Game launch (%s): background off until the game ends' % os.path.basename(path))

    def end(self, why):
        with self._lock:
            if not self.active:
                return
            self.active = False
        self.log('Game launch over (%s): background allowed again' % why)

    def update(self, has_focus, addon_window, playing):
        """Called every tick while active. Returns True while the background must stay off."""
        if not self.active:
            return False
        now = time.monotonic()
        if playing:
            self._since = now        # the timeout counts from when Play.avi stopped (intro mode)
        if not has_focus:
            self._lost_focus = True              # the game is in front
            self._quiet_since = None
            return True
        if self._lost_focus:
            self.end('game closed, Kodi is in front again')
            return False
        if addon_window:
            self._saw_splash = True
            self._quiet_since = None
            return True
        if self._saw_splash and not playing:
            if self._quiet_since is None:
                self._quiet_since = now
            elif now - self._quiet_since >= CANCEL_SETTLE:
                self.end('splash closed without a game (cancelled or failed)')
                return False
        else:
            self._quiet_since = None
        if now - self._since > self._timeout:
            self.end('no game took the foreground within %d s' % self._timeout)
            return False
        return True
