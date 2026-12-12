# -*- coding: utf-8 -*-
"""Logging and settings."""
import xbmc
import xbmcaddon

ADDON_ID = 'service.videobackground'

# encoder setting: 0 = auto, then a fixed choice
ENCODERS = {0: 'auto', 1: 'nvenc', 2: 'qsv', 3: 'amf', 4: 'cpu'}

_debug = False


def set_debug(enabled):
    global _debug
    _debug = bool(enabled)


def log(msg, level=None):
    xbmc.log('[%s] %s' % (ADDON_ID, msg), xbmc.LOGINFO if level is None else level)


def debug(msg):
    if _debug:
        log(msg)


def notify(msg, ms=4000):
    try:
        import xbmcgui
        xbmcgui.Dialog().notification('Video Background', msg, xbmcgui.NOTIFICATION_INFO, ms)
    except Exception:
        pass


class Config(object):
    """Snapshot of the add-on settings."""

    def __init__(self):
        addon = xbmcaddon.Addon()
        gs, gi, gb = addon.getSettingString, addon.getSettingInt, addon.getSettingBool

        self.enabled = gb('enabled')
        self.video = gs('video_path').strip()
        self.show_in_library = gb('show_in_library')
        self.show_in_info = gb('show_in_info')
        self.stop_delay = max(0, min(3000, gi('stop_delay_ms'))) / 1000.0
        self.start_delay = max(0, min(3000, gi('start_delay_ms'))) / 1000.0

        self.stop_unfocused = gb('stop_unfocused')
        self.idle_minutes = max(0, gi('idle_stop_minutes'))
        self.restart_delay = max(0, gi('restart_delay')) / 1.0
        self.keep_themes = gb('keep_cinema_themes')

        self.prepare = gb('prepare_video')
        self.ffmpeg = gs('ffmpeg_path').strip()
        self.target_minutes = max(1, min(120, gi('target_minutes')))
        self.encoder = ENCODERS.get(gi('encoder'), 'auto')

        self.debug = gb('debug_logging')

    def prepare_key(self):
        """Settings that change the prepared file."""
        return (self.target_minutes, self.encoder)
