# -*- coding: utf-8 -*-
"""Plays the background video and watches over it.

Kodi loops the video itself: it is the only item of the video playlist, played
windowed (so the menus stay on screen) with repeat one. The skin shows the playing
video behind its menus. Every half second the service decides whether the video
should be playing and starts or stops it:

  * stops it while Kodi is not the foreground app (a game is running), after the
    idle time (Kodi never starts the screensaver while a video plays), while the
    screensaver or an addon window (the Game Launcher splash) is open, and in the
    library when "Show behind the library" is off;
  * never starts it while other media plays, and waits `restart_delay` seconds after
    a movie, show, song or game video ends, or after you press stop;
  * stays off from Game Launcher's Play.avi until the game has ended (game_launch.py);
  * turns repeat off again whenever other media starts or the video is stopped, so
    your own videos never inherit repeat one;
  * clears the resume point Kodi stores for the background file.
"""
import json
import os
import time
import traceback

import xbmc
import xbmcgui
import xbmcvfs

from .common import ADDON_ID, Config, debug, log, notify, set_debug
from .focus import FocusWatcher
from .prepare import FINAL_EXT, Preparer, cache_key
from .themes_link import ThemesLink, data_dir as themes_data_dir
from .game_launch import GameLaunch

TICK = 0.5
FAST_TICK = 0.05             # while a screen delay runs, so it is exact
R_LIBRARY = 'library'
R_INFO = 'movie or TV show information'
GAME_TICK = 0.1              # during a game launch: never miss the game taking the foreground
UNKNOWN_WINDOW = 5.0         # a video we could not name: watch this long for Game Launcher's splash
START_SETTLE = 3.0           # seconds after login before the first start
ERROR_PAUSE = 60.0           # pause after the video failed to play several times
START_GRACE = 10.0           # Kodi may take a moment to open the file after play()
BLANK_IMAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'media', 'blank.png')
LIBRARY = 'Window.IsVisible(videos) | Window.IsVisible(music) | Window.IsVisible(musicinformation)'
VIDEO_INFO = 'Window.IsVisible(movieinformation)'    # info screen of movies, shows and episodes


def rpc(method, params=None):
    req = {'jsonrpc': '2.0', 'id': 1, 'method': method}
    if params is not None:
        req['params'] = params
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(req)))
    except Exception:
        return {}


def video_player_id():
    for p in rpc('Player.GetActivePlayers').get('result') or []:
        if p.get('type') == 'video':
            return p.get('playerid')
    return None


def get_repeat(pid):
    res = rpc('Player.GetProperties', {'playerid': pid, 'properties': ['repeat']})
    return (res.get('result') or {}).get('repeat')


def set_repeat(mode):
    pid = video_player_id()
    if pid is None:
        return False
    if get_repeat(pid) == mode:
        return True
    res = rpc('Player.SetRepeat', {'playerid': pid, 'repeat': mode})
    return res.get('result') == 'OK'


def same_file(a, b):
    if not a or not b:
        return False
    na = os.path.normcase(os.path.normpath(xbmcvfs.translatePath(a)))
    nb = os.path.normcase(os.path.normpath(xbmcvfs.translatePath(b)))
    return na == nb


class _Monitor(xbmc.Monitor):
    def __init__(self, service):
        super(_Monitor, self).__init__()
        self._service = service

    def onSettingsChanged(self):
        self._service.settings_dirty = True


class _Player(xbmc.Player):
    """Records events for the service loop. One thing is done at once, here in Kodi's
    callback: when media other than the background starts, Cinema Themes gets its
    "fade on playback" back right away, so the theme fades as the movie starts."""

    def __init__(self, on_started=None):
        super(_Player, self).__init__()
        self.events = []
        self._on_started = on_started

    def onPlayBackStarted(self):
        # Kodi's earliest notice: Game Launcher stops Play.avi about 0.1 s after it starts,
        # often before onAVStarted, so the name is read here first
        self._notify()

    def onAVStarted(self):
        self._notify()

    def _notify(self):
        if not self._on_started:
            return
        path = ''
        try:
            path = self.getPlayingFile()
        except Exception:
            pass
        if not path:
            try:
                path = xbmc.getInfoLabel('Player.Filenameandpath')
            except Exception:
                path = ''
        try:
            self._on_started(path)
        except Exception:
            pass

    def onPlayBackStopped(self):
        self.events.append('stopped')

    def onPlayBackEnded(self):
        self.events.append('ended')

    def onPlayBackError(self):
        self.events.append('error')

    def drain(self):
        ev, self.events = self.events, []
        return ev


class BackgroundService(object):
    def __init__(self):
        self.settings_dirty = False
        self.cfg = Config()
        set_debug(self.cfg.debug)
        self.monitor = _Monitor(self)
        self.player = _Player(self._on_av_started)
        self.focus = FocusWatcher(log)
        self.themes = ThemesLink(themes_data_dir(ADDON_ID), log, debug)
        self.themes.restore_after_crash()
        cache = xbmcvfs.translatePath('special://profile/addon_data/%s/prepared/' % ADDON_ID)
        self.preparer = Preparer(cache, log, debug)
        self.preparer.on_encode_start = self._on_encode_start

        self.playing = None          # file we started and believe is playing
        self.stopping = False        # we asked the player to stop
        self.repeat_set = False
        self.hold_until = time.monotonic() + START_SETTLE
        self.other_file = None       # other media we already reset repeat for
        self.errors = 0
        self.pending_clear = []      # (due, file): resume points to clear
        self.last_reason = None
        self.warned = set()
        self.cleaned_for = None
        self.fs_next = 0.0
        self.started_at = 0.0
        self.game = GameLaunch(log, debug)
        self.screen_enter = None        # when the library / information screen was entered
        self.fast_until = 0.0
        self.unknown_start_at = None

    # -- helpers ---------------------------------------------------------
    def _on_av_started(self, path):
        """Kodi callback thread, when any media starts.

        * Game Launcher's Play.avi -> game launch begins. Cinema Themes is NOT touched:
          writing its settings makes it reload and choose its theme again from the screen,
          which mid-launch is the root or home theme instead of the game's theme.
        * A real movie/episode (named, not Play.avi) -> Cinema Themes fades as usual.
        * No name (already stopped) -> only remembered; the loop decides.
        """
        if self.playing and same_file(path, self.playing):
            return
        if not path:
            self.unknown_start_at = time.monotonic()
            return
        if self.game.is_trigger(path):
            self.game.begin(path)
        elif not self.game.active:
            self.themes.release('a video started')

    def _on_encode_start(self, enc):
        notify('Preparing the background video (%s). It starts when it is ready.' %
               ('graphics card' if enc != 'cpu' else 'CPU, low priority'), 6000)

    def _warn_once(self, key, msg):
        if key not in self.warned:
            self.warned.add(key)
            log(msg)
            notify(msg, 6000)

    def source(self):
        v = self.cfg.video
        if not v:
            return None
        if not xbmcvfs.exists(v):
            self._warn_once(('missing', v), 'Background video not found: %s' % v)
            return None
        return v

    def ffmpeg(self):
        if not self.cfg.prepare or not self.cfg.ffmpeg:
            return None
        p = xbmcvfs.translatePath(self.cfg.ffmpeg)
        if not os.path.isfile(p):
            self._warn_once(('ffmpeg', p), 'ffmpeg not found: %s. Playing the video as it is.' % p)
            return None
        return p

    def target_file(self, src):
        """The file to play now; starts preparing it when needed."""
        local = xbmcvfs.translatePath(src)
        ffmpeg = self.ffmpeg()
        if not ffmpeg:
            if os.path.splitext(local)[1].lower() == FINAL_EXT:
                return src
            self._warn_once(('ext', src), 'Without ffmpeg the background video must be an .avi '
                            'file. Set ffmpeg.exe, or rename the video to .avi.')
            return None
        if '://' in local:
            debug('Network video, ffmpeg cannot read it: playing it as it is')
            return src
        key = cache_key(local, self.cfg.target_minutes, self.cfg.encoder)
        ready = self.preparer.cached(key)
        if ready:
            if self.cleaned_for != key:
                self.cleaned_for = key
                self.preparer.cleanup(keep=ready)     # old prepared videos
            return ready
        if key in self.preparer.failed:
            self._warn_once(('failed', key), 'Could not prepare the background video. '
                            'Turn on debug logging and check kodi.log.')
        elif not self.preparer.busy and self._can_work():
            self.preparer.start(ffmpeg, local, key, self.cfg.target_minutes, self.cfg.encoder)
        # Meanwhile play the original only if it is an .avi too: another extension could be
        # sent to an external player by playercorefactory.xml and open in front of Kodi.
        if os.path.splitext(local)[1].lower() == FINAL_EXT:
            return src
        return None

    def _can_work(self):
        """ffmpeg only runs while Kodi is in front and nothing else is playing."""
        if not self.focus.has_focus():
            return False
        return not (self.player.isPlaying() and not self.playing)

    def wanted(self):
        """(True, '') or (False, reason)."""
        c = self.cfg
        if not c.enabled:
            return False, 'switched off'
        if c.stop_unfocused and not self.focus.has_focus():
            return False, 'Kodi is in the background'
        if c.idle_minutes and xbmc.getGlobalIdleTime() >= c.idle_minutes * 60:
            return False, 'idle'
        if xbmc.getCondVisibility('System.ScreenSaverActive'):
            return False, 'screensaver'
        if self.game.active:
            return False, 'game launching'
        if not c.show_in_info and xbmc.getCondVisibility(VIDEO_INFO):
            return False, R_INFO
        if not c.show_in_library and xbmc.getCondVisibility(LIBRARY):
            return False, R_LIBRARY
        for wid in (xbmcgui.getCurrentWindowDialogId(), xbmcgui.getCurrentWindowId()):
            if 13000 <= wid <= 13099:          # windows made by addons (Game Launcher splash)
                return False, 'addon window'
        return True, ''

    # -- player actions ----------------------------------------------------
    @staticmethod
    def _blank_item(path):
        """A list item that gives the skin's "now playing" nothing to show: a blank title
        (a single space, because with no title at all Kodi shows the file name) and a
        transparent image for every artwork type (with none, Kodi shows its default icon).
        The skin may still draw its own frame, progress bar or play icon."""
        blank = ' '
        li = xbmcgui.ListItem(blank, blank, path=path)
        li.setProperty('StartOffset', '0')
        try:
            tag = li.getVideoInfoTag()             # Kodi 20+
            tag.setTitle(blank)
            tag.setOriginalTitle(blank)
            tag.setPlot('')
        except AttributeError:
            li.setInfo('video', {'title': blank, 'originaltitle': blank, 'plot': ''})
        art = BLANK_IMAGE
        li.setArt({k: art for k in ('thumb', 'icon', 'poster', 'fanart', 'landscape', 'banner',
                                    'clearlogo', 'clearart', 'discart', 'keyart')})
        return li

    def start(self, path):
        log('Starting background video: %s' % path)
        pl = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
        pl.clear()
        pl.add(path, self._blank_item(path))
        self.playing = path
        self.started_at = time.monotonic()
        self.repeat_set = False
        self.stopping = False
        if self.cfg.keep_themes:
            self.themes.hold()       # before playing, so the theme never starts to fade
        self.player.play(pl, windowed=True)

    def _keep_in_background(self, now):
        """The background is never meant to be watched fullscreen: if Kodi switched to the
        fullscreen video window (at the start or when the loop restarts), toggle back to the
        menus. The video keeps playing behind them."""
        if now < self.fs_next or not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
            return
        self.fs_next = now + 1.5
        debug('Kodi went fullscreen on the background video: back to the menus')
        xbmc.executebuiltin('Action(FullScreen)')

    def stop(self, why):
        log('Stopping background video (%s)' % why)
        set_repeat('off')
        self.stopping = True
        self.player.stop()

    def _ours_gone(self, events, now):
        path, self.playing = self.playing, None
        self.pending_clear.append((now + 3.0, path))
        if self.stopping:
            self.stopping = False
            self.hold_until = now + 0.5
        elif 'error' in events:
            self.errors += 1
            self.hold_until = now + (ERROR_PAUSE if self.errors >= 3 else 2.0)
            log('Background video failed to play (%d)' % self.errors)
        elif 'ended' in events:
            self.hold_until = now           # repeat did not hold: start it again at once
        else:
            debug('Background video stopped from outside')
            self.hold_until = now + self.cfg.restart_delay

    def _clear_resume(self, now):
        due = [p for p in self.pending_clear if now >= p[0]]
        if not due or self.player.isPlaying():
            return
        for item in due:
            self.pending_clear.remove(item)
            path = item[1]
            res = rpc('Files.SetFileDetails', {'file': path, 'media': 'video',
                                               'resume': {'position': 0, 'total': 0}})
            debug('Resume point cleared for %s: %s' % (path, res.get('result', res.get('error'))))

    # -- main loop -----------------------------------------------------------
    def tick(self):
        now = time.monotonic()
        if self.settings_dirty:
            self.settings_dirty = False
            old = self.cfg
            self.cfg = Config()
            set_debug(self.cfg.debug)
            if old.prepare_key() != self.cfg.prepare_key() or old.video != self.cfg.video:
                self.preparer.cancel()
                self.preparer.failed.clear()
            self.warned.clear()
            self.errors = 0
            self.hold_until = min(self.hold_until, now + 0.5)

        events = self.player.drain()
        playing = self.player.isPlaying()
        cur = ''
        if playing:
            try:
                cur = self.player.getPlayingFile()
            except RuntimeError:
                cur = ''
        ours = bool(playing and self.playing and same_file(cur, self.playing))

        starting = (self.playing and not playing and not events
                    and now - self.started_at < START_GRACE)
        if starting:
            pass                                   # Kodi is still opening the file
        elif self.playing and not playing:
            self._ours_gone(events, now)
        elif playing and not ours:
            if cur and self.game.is_trigger(cur):    # normally caught in the callback
                self.game.begin(cur)
            elif cur and not self.game.active:
                self.themes.release('other media playing')
            if self.playing:                       # other media replaced the background
                debug('Other media replaced the background video: %s' % cur)
                self.pending_clear.append((now + 3.0, self.playing))
                self.playing = None
                self.stopping = False
            if cur and cur != self.other_file:
                self.other_file = cur
                set_repeat('off')
            self.hold_until = now + self.cfg.restart_delay
            if self.preparer.busy:
                self.preparer.cancel()
        if not playing:
            self.other_file = None

        if ours and not self.repeat_set:
            self.repeat_set = set_repeat('one')
            if self.repeat_set:
                self.errors = 0

        addon_win = any(13000 <= w <= 13099 for w in
                        (xbmcgui.getCurrentWindowDialogId(), xbmcgui.getCurrentWindowId()))
        u = self.unknown_start_at
        if u is not None:
            if now - u > UNKNOWN_WINDOW:
                self.unknown_start_at = None
            elif not playing:
                # a video started and stopped before its name could be read: do not
                # start the background yet, and if Game Launcher's splash shows, it was Play.avi
                self.hold_until = max(self.hold_until, u + self.cfg.restart_delay)
                if addon_win and not self.game.active:
                    self.game.begin('Game Launcher splash')
                    self.unknown_start_at = None
        if self.game.active:
            if not self.game.update(self.focus.has_focus(), addon_win, playing):
                self.hold_until = now + 1.0            # let Kodi settle after the game
        want, reason = self.wanted()
        want, reason = self._screen_delays(want, reason, ours, now)
        if not self.cfg.enabled or not self.cfg.keep_themes:
            self.themes.release('switched off')
        if reason != self.last_reason:
            self.last_reason = reason
            debug('Wanted: %s %s' % (want, reason))
        if not self.focus.has_focus() and self.preparer.busy:
            self.preparer.cancel()

        src = self.source() if want or ours else None
        if ours:
            if not want:
                self.stop(reason)
            elif not src:
                self.stop('no video set')
            else:
                target = self.target_file(src)
                if not target:
                    # e.g. the video was changed and the new one is still being prepared
                    self.stop('the video changed')
                elif not same_file(target, self.playing):
                    # stop first; the normal start below picks the new file half a second later
                    self.stop('switching to the prepared video')
                else:
                    self._keep_in_background(now)
        elif starting:
            if not want:                           # e.g. Kodi lost focus while opening
                self.stop(reason)
        elif want and not playing and now >= self.hold_until and not self.stopping:
            target = self.target_file(src) if src else None
            if target:
                self.start(target)

        self._clear_resume(now)

    def _screen_delays(self, want, reason, ours, now):
        """Custom delays for the library and the movie/TV show information screen:
        the video keeps playing for `stop_delay` after you enter, and after you leave it
        waits `start_delay` before it starts again."""
        c = self.cfg
        if reason in (R_LIBRARY, R_INFO):
            if self.screen_enter is None:
                self.screen_enter = now
                self.fast_until = now + c.stop_delay + 0.2
            if ours and now - self.screen_enter < c.stop_delay:
                return True, ''                    # not yet: keep playing
        elif self.screen_enter is not None:
            self.screen_enter = None
            if want and not ours and c.start_delay:
                self.hold_until = max(self.hold_until, now + c.start_delay)
                self.fast_until = now + c.start_delay + 0.2
                debug('Left the library/information: starting in %d ms' % int(c.start_delay * 1000))
        return want, reason

    def run(self):
        log('Service started')
        # wait for the home screen before the first start
        while not self.monitor.abortRequested():
            if xbmc.getCondVisibility('Window.IsVisible(home)'):
                break
            if self.monitor.waitForAbort(0.5):
                break
        while not self.monitor.abortRequested():
            try:
                self.tick()
            except Exception:
                log('Unexpected error:\n%s' % traceback.format_exc(), xbmc.LOGERROR)
            fast = self.game.active or time.monotonic() < self.fast_until
            if self.monitor.waitForAbort(GAME_TICK if self.game.active else FAST_TICK if fast else TICK):
                break
        self.preparer.cancel()
        self.themes.release('Kodi is closing')
        if self.playing:
            try:
                set_repeat('off')
            except Exception:
                pass
        log('Service stopped')


def run():
    BackgroundService().run()
