# -*- coding: utf-8 -*-
"""Keeps Cinema Themes playing over the background video, without changing Cinema Themes.

Cinema Themes fades its theme out whenever Kodi plays media (its setting
"fade_on_playback"), and the background video is media too. So while the background
plays, this switches that one setting off, and switches it back on the moment real
media starts (a movie, a show, Play.avi) or the background is switched off.

  * If you turned "fade_on_playback" off yourself, it is left alone.
  * The original value is written to a small file first and put back at the next
    start, so a Kodi crash can never leave the setting switched off.
  * Cinema Themes reloads its settings on its own when they change.
"""
import json
import os
import threading

import xbmcaddon
import xbmcvfs

CT_ID = 'service.cinemathemes'
CT_SETTING = 'fade_on_playback'


class ThemesLink(object):
    def __init__(self, data_dir, log, debug):
        self.state_file = os.path.join(data_dir, 'cinemathemes.json')
        self.log, self.debug = log, debug
        self.held = False
        self._lock = threading.Lock()

    @staticmethod
    def _addon():
        try:
            return xbmcaddon.Addon(CT_ID)
        except Exception:
            return None          # not installed or disabled

    def _write_state(self):
        try:
            os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
            with open(self.state_file, 'w') as f:
                json.dump({'restore': True}, f)
        except OSError as exc:
            self.log('Could not save the Cinema Themes state: %s' % exc)

    def _clear_state(self):
        try:
            os.remove(self.state_file)
        except OSError:
            pass

    def restore_after_crash(self):
        """At startup: put the setting back if a previous run left it switched off."""
        if not os.path.exists(self.state_file):
            return
        ct = self._addon()
        if ct is not None:
            try:
                ct.setSettingBool(CT_SETTING, True)
                self.log('Cinema Themes "fade on playback" restored after the last run')
            except Exception as exc:
                self.log('Could not restore Cinema Themes: %s' % exc)
                return
        self._clear_state()

    def hold(self):
        """Background is about to play: keep the theme playing."""
        with self._lock:
            if self.held:
                return
            ct = self._addon()
            if ct is None:
                return
            try:
                if not ct.getSettingBool(CT_SETTING):
                    self.debug('Cinema Themes already keeps playing during playback')
                    return
                self._write_state()           # first, so a crash can be undone
                ct.setSettingBool(CT_SETTING, False)
                self.held = True
                self.debug('Cinema Themes: fade on playback off while the background plays')
            except Exception as exc:
                self.log('Could not change Cinema Themes: %s' % exc)
                self._clear_state()

    def release(self, why=''):
        """Real media started or the background is off: back to normal."""
        with self._lock:
            if not self.held:
                return
            ct = self._addon()
            try:
                if ct is not None:
                    ct.setSettingBool(CT_SETTING, True)
                self.held = False
                self._clear_state()
                self.debug('Cinema Themes: fade on playback back on (%s)' % why)
            except Exception as exc:
                self.log('Could not restore Cinema Themes: %s' % exc)


def data_dir(addon_id):
    return xbmcvfs.translatePath('special://profile/addon_data/%s/' % addon_id)
