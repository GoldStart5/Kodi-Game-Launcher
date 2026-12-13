# -*- coding: utf-8 -*-
"""The Kodi side: watches what the user is looking at and tells the player what to do."""
import time
import traceback
from collections import namedtuple

import xbmc
import xbmcgui

from . import paths
from .common import ADDON_ID, Config, debug, log, set_debug
from .focus import FocusWatcher
from .library import Library
from .mpv_player import MpvThemePlayer
from .themes import ANY_AUDIO, ThemeFinder, make_playable

TICK = 0.15

# kind: 'browse' (library list), 'info' (video info dialog) or 'other'
UI = namedtuple('UI', 'kind media content dbtype dbid')
OTHER = UI('other', '', '', '', 0)

KEEP = object()   # "do not change the theme"

# A movie whose info dialog was opened, or a show whose seasons/episodes were entered, keeps its own
# theme in the list until another item is focused. dbtype is 'movie' or 'tvshow'.
Sticky = namedtuple('Sticky', 'dbtype dbid key files')


def _to_int(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return 0


def _media_from(folder_path, content, dbtype=''):
    fp = (folder_path or '').lower()
    if fp.startswith(('videodb://movies', 'videodb://recentlyaddedmovies')):
        return 'movies'
    if fp.startswith(('videodb://tvshows', 'videodb://inprogresstvshows', 'videodb://recentlyaddedepisodes')):
        return 'tvshows'
    if content in ('movies', 'sets') or dbtype in ('movie', 'set'):
        return 'movies'
    if content in ('tvshows', 'seasons', 'episodes') or dbtype in ('tvshow', 'season', 'episode'):
        return 'tvshows'
    return ''


class _Monitor(xbmc.Monitor):
    def __init__(self, service):
        super(_Monitor, self).__init__()
        self._service = service

    def onSettingsChanged(self):
        self._service.settings_dirty = True


class ThemeService(object):
    def __init__(self):
        self.settings_dirty = False
        self.cfg = Config()
        set_debug(self.cfg.debug)
        self.monitor = _Monitor(self)
        self.focus = FocusWatcher(log)
        self.library = Library()
        self.finder = ThemeFinder()
        self.player = MpvThemePlayer(lambda: self.cfg, log, self._on_player_error)

        self._notice = None
        self._pending_sig = None
        self._pending_since = 0.0
        self._committed_sig = None
        self._committed_kind = None
        self._last_ctx_sig = None
        self._target = (None, [])
        self._last_root = {}
        self._last_browse = None   # (media, dbtype, dbid) of the last focused library item
        self._sticky = None
        self._global_cache = None   # (timestamp, (key, files) or None)

    # ------------------------------------------------------------------ main loop
    def run(self):
        log('Service started')
        self.player.start()
        try:
            while not self.monitor.abortRequested():
                if self.settings_dirty:
                    self._reload()
                try:
                    self._tick()
                except Exception:
                    log('Error in service loop:\n%s' % traceback.format_exc())
                self.player.watchdog()
                self._show_notice()
                if self.monitor.waitForAbort(TICK):
                    break
        finally:
            self.player.shutdown()
            log('Service stopped')

    def _reload(self):
        self.settings_dirty = False
        new_cfg = Config()
        if vars(new_cfg) == vars(self.cfg):
            # Kodi sends "settings changed" for other reasons too (for example when the Game
            # Launcher's external player starts). Nothing of ours changed: keep everything,
            # including the sticky theme, so the movie's theme is still there afterwards.
            log('Settings notification ignored: none of this add-on\'s settings changed')
            return
        old_vars, new_vars = vars(self.cfg), vars(new_cfg)
        changed = sorted(k for k in new_vars if new_vars[k] != old_vars.get(k))
        old_sticky = self._sticky
        self.cfg = new_cfg
        set_debug(self.cfg.debug)
        self.finder.clear()
        self.library.clear()
        self._last_root.clear()
        self._global_cache = None
        # A reload must not make the add-on forget the movie or show you are on (for example
        # when Kodi's settings change while a game runs): its theme is looked up again with
        # the new settings instead of being dropped.
        self._sticky = self._refresh_sticky(old_sticky)
        self._committed_sig = None          # force the theme to be resolved again
        log('Settings reloaded (changed: %s)' % (', '.join(changed) or '-'))

    def _refresh_sticky(self, sticky):
        """The sticky theme again, from the current settings (None when it no longer applies)."""
        if not sticky:
            return None
        try:
            info = self.library.item_info(sticky.dbtype, sticky.dbid)
            if not (info and info.folder):
                return None
            files = self.finder.find(info.folder, self.cfg.keyword)
            if not files:
                return None
            key, playable = self._finish(paths.norm(info.folder), files)
            if key is None:
                return None
            return Sticky(sticky.dbtype, sticky.dbid, key, playable)
        except Exception:
            return None

    def _on_player_error(self, message):
        self._notice = message

    def _show_notice(self):
        if self._notice:
            message, self._notice = self._notice, None
            xbmcgui.Dialog().notification('Cinema Themes', message, xbmcgui.NOTIFICATION_ERROR, 6000)

    # ------------------------------------------------------------------ per-tick logic
    def _tick(self):
        cfg = self.cfg
        now = time.monotonic()
        if self._game_launcher_playing():
            # Game Launcher: Kodi "plays" Play.avi while the game starts and runs. The screen
            # (splash, game, Kodi coming back) says nothing about what to play, so the theme of
            # the game stays; it only follows the focus (faded out while the game is in front).
            focused = self.focus.has_focus() if cfg.pause_on_focus_loss else True
            key, files = self._target
            self.player.set_target(key, files, bool(focused), self._is_global_key(key),
                                   self._is_root_key(key))
            return
        ui = self._read_ui()
        sig = ('other',) if ui.kind == 'other' else tuple(ui)

        if sig != self._pending_sig:
            self._pending_sig = sig
            self._pending_since = now

        if sig != self._committed_sig:
            returning = (self._committed_kind == 'other' and sig == self._last_ctx_sig)
            if returning or now - self._pending_since >= cfg.switch_delay:
                self._commit(sig, ui)

        focused = self.focus.has_focus() if cfg.pause_on_focus_loss else True
        playing = cfg.fade_on_playback and xbmc.getCondVisibility('Player.HasMedia')
        audible = bool(focused and not playing)

        if ui.kind == 'other':
            # Outside the video library. Once that has settled, the global theme (if there is
            # one) plays here; without it the library theme fades out and pauses.
            if self._committed_kind == 'other':
                glob = self._global_target()
                if glob:
                    self.player.set_target(glob[0], glob[1], audible, True)
                    return
            key, files = self._target
            self.player.set_target(key, files, audible and not cfg.fade_outside_library,
                                   self._is_global_key(key), self._is_root_key(key))
            return

        if self._committed_kind not in ('browse', 'info'):
            return      # the selection has not settled yet: keep whatever is playing

        key, files = self._target
        self.player.set_target(key, files, audible, self._is_global_key(key), self._is_root_key(key))

    @staticmethod
    def _game_launcher_playing():
        """True while Kodi's "playing" item is the Game Launcher's Play.avi (the game is running
        or starting). Only that exact file name is ignored; every other video still counts."""
        try:
            if not xbmc.getCondVisibility('Player.HasMedia'):
                return False
            path = xbmc.getInfoLabel('Player.Filenameandpath') or xbmc.getInfoLabel('Player.Filename')
            return path.replace('\\', '/').rsplit('/', 1)[-1].lower() == 'play.avi'
        except Exception:
            return False

    @staticmethod
    def _is_global_key(key):
        return bool(key) and key.startswith('global:')

    @staticmethod
    def _is_root_key(key):
        return bool(key) and key.startswith('root:')

    def _global_target(self):
        """(key, files) of the global theme folder, or None when it is not set or empty."""
        now = time.monotonic()
        cached = self._global_cache
        if cached and now - cached[0] < 30.0:
            return cached[1]
        result = None
        folder = self.cfg.global_folder
        if folder and self.cfg.global_enabled:
            real = paths.translate(folder)
            files = self.finder.find(real, ANY_AUDIO)
            if files:
                key, playable = self._finish('global:' + paths.norm(real), files)
                if key is not None:
                    result = (key, playable)
            else:
                debug('Global theme folder has no audio files: %s' % real)
        self._global_cache = (now, result)
        return result

    def _commit(self, sig, ui):
        self._committed_sig = sig
        self._committed_kind = ui.kind
        if ui.kind == 'other':
            return
        self._last_ctx_sig = sig
        result = self._resolve(ui)
        if result is not KEEP:
            self._target = result
            debug('Target: %s (%s)' % (result[0], ui,))

    # ------------------------------------------------------------------ reading the screen
    def _read_ui(self):
        cond = xbmc.getCondVisibility
        info_open = cond('Window.IsActive(movieinformation)')
        videos_open = cond('Window.IsActive(videos)')
        if not (info_open or videos_open):
            return OTHER

        label = xbmc.getInfoLabel
        dbtype = label('ListItem.DBType').lower()
        dbid = _to_int(label('ListItem.DBID'))
        has_item = dbtype in ('movie', 'tvshow', 'season', 'episode', 'set') and (dbid > 0 or dbtype == 'set')

        if info_open:
            if has_item:
                media = _media_from('', '', dbtype)
                self._last_browse = (media, dbtype, dbid)
                return UI('info', media, '', dbtype, dbid)
            if self._last_browse:
                media, dbtype, dbid = self._last_browse
                return UI('info', media, '', dbtype, dbid)
            return OTHER

        content = label('Container.Content').lower()
        media = _media_from(label('Container.FolderPath'), content, dbtype)
        if not media:
            return OTHER
        if has_item:
            self._last_browse = (media, dbtype, dbid)
        return UI('browse', media, content, dbtype if has_item else '', dbid if has_item else 0)

    # ------------------------------------------------------------------ choosing the theme
    def _resolve_sticky(self, ui):
        """Return the sticky theme while it still applies, otherwise forget it."""
        sticky = self._sticky
        if not sticky:
            return None
        media = 'movies' if sticky.dbtype == 'movie' else 'tvshows'
        same_item = ui.dbtype == sticky.dbtype and ui.dbid == sticky.dbid
        no_item = ui.kind == 'browse' and ui.media == media and not ui.dbtype
        if same_item or no_item:
            return (sticky.key, sticky.files)
        self._sticky = None
        return None

    def _resolve(self, ui):
        sticky = self._resolve_sticky(ui)
        if sticky:
            return sticky
        cfg = self.cfg
        in_show = ui.media == 'tvshows' and (ui.dbtype in ('season', 'episode') or ui.content in ('seasons', 'episodes'))
        item_scope = ui.kind == 'info' and ui.dbtype in ('movie', 'tvshow', 'season', 'episode') or in_show

        info = None
        if ui.dbtype in ('movie', 'tvshow', 'season', 'episode') and ui.dbid > 0:
            info = self.library.item_info(ui.dbtype, ui.dbid)
        media = info.media if info else ui.media
        if not media:
            return KEEP

        # 1. the item's own theme (info dialog, seasons, episodes)
        if item_scope and info and info.folder:
            files = self.finder.find(info.folder, cfg.keyword)
            if files:
                is_root_folder = bool(info.source) and paths.norm(info.folder) == paths.norm(info.source)
                folder_key = 'root:' + paths.norm(info.folder)
                if is_root_folder or any(v[0] == folder_key for v in self._last_root.values()):
                    is_root_folder = True        # a movie sitting in the root folder: same theme as the root
                    result = self._finish(folder_key, files)
                else:
                    result = self._finish(paths.norm(info.folder), files)
                if result[0] is not None and not is_root_folder:
                    if ui.kind == 'info' and ui.dbtype == 'movie':
                        self._sticky = Sticky('movie', ui.dbid, result[0], result[1])
                    elif in_show and info.show_id > 0:
                        # inside the show: remember it, so leaving to the show list keeps its theme
                        self._sticky = Sticky('tvshow', info.show_id, result[0], result[1])
                return result

        # 2. the root theme of the source folder the item lives in (when it is switched on).
        #    A missing root theme is treated the same as the switch being off.
        if cfg.use_root:
            root = info.source if info else None
            if info and not root:
                root = self._guess_root(info.folder)
            if root:
                files = self.finder.find(root, cfg.keyword)
                if files:
                    root_key = 'root:' + paths.norm(root)
                    self._last_root[media] = (root_key, files)
                    return self._finish(root_key, files)
            else:
                # no usable item under the cursor: reuse the last root we found
                last = self._last_root.get(media)
                if last:
                    return self._finish(last[0], last[1])

        # 3. no root theme: the global theme takes its place, when that is switched on
        if cfg.global_replaces_root:
            glob = self._global_target()
            if glob:
                return glob

        # 4. nothing above covers the lists: the focused movie or show plays its own theme
        #    while hovering (when switched on); otherwise nothing plays until an info
        #    dialog, seasons or episodes are opened
        if cfg.hover_own and ui.kind == 'browse' and info and info.folder and ui.dbtype in ('movie', 'tvshow'):
            files = self.finder.find(info.folder, cfg.keyword)
            if files:
                return self._finish(paths.norm(info.folder), files)

        return (None, [])

    def _guess_root(self, folder):
        """No library source matched: use the closest parent folder that holds a theme file."""
        current = paths.parent(folder)
        for _ in range(3):
            if not current:
                break
            if self.finder.find(current, self.cfg.keyword):
                debug('Guessed root folder %s for %s' % (current, folder))
                return current
            nxt = paths.parent(current)
            if not nxt or nxt == current:
                break
            current = nxt
        return None

    def _finish(self, key, files):
        playable = [p for p in (make_playable(f) for f in files) if p]
        if not playable:
            return (None, [])
        return (key, playable)
