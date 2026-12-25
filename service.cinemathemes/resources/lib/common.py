# -*- coding: utf-8 -*-
"""Logging and settings."""
import xbmc
import xbmcaddon

ADDON_ID = 'service.cinemathemes'

SELECT_RANDOM = 0
SELECT_ORDER = 1

_debug = False


def set_debug(enabled):
    global _debug
    _debug = bool(enabled)


def log(msg, level=None):
    xbmc.log('[%s] %s' % (ADDON_ID, msg), xbmc.LOGINFO if level is None else level)


def debug(msg):
    if _debug:
        log(msg)


def split_volume():
    """Once: start the root and global sliders at the level of the old single volume."""
    addon = xbmcaddon.Addon()
    if addon.getSettingBool('volumes_split'):
        return
    level = addon.getSettingInt('volume')
    addon.setSettingInt('root_volume', level)
    addon.setSettingInt('global_volume', level)
    addon.setSettingBool('volumes_split', True)


class Config(object):
    """Snapshot of the add-on settings."""

    def __init__(self):
        addon = xbmcaddon.Addon()
        gs, gi, gb = addon.getSettingString, addon.getSettingInt, addon.getSettingBool

        self.mpv_path = gs('mpv_path').strip()
        self.extra_args = gs('mpv_extra_args').strip()
        self.keyword = gs('theme_keyword').strip() or 'theme'

        self.volume = max(0, min(100, gi('volume')))   # movie and TV show themes
        self.root_volume = max(0, min(100, gi('root_volume')))
        self.global_volume = max(0, min(100, gi('global_volume')))
        self.fade_in_ms = max(0, gi('fade_in_ms'))
        self.fade_out_ms = max(0, gi('fade_out_ms'))
        self.switch_fade_in_ms = max(200, min(5000, gi('switch_fade_in_ms')))
        self.switch_fade_out_ms = max(200, min(5000, gi('switch_fade_out_ms')))

        self.selection_mode = gi('selection_mode')
        self.loop = gb('loop_theme')
        self.random_start = gb('random_start')

        self.pause_on_focus_loss = gb('pause_on_focus_loss')
        self.fade_on_playback = gb('fade_on_playback')
        self.fade_outside_library = gb('fade_outside_library')
        self.switch_delay = max(0, gi('switch_delay_ms')) / 1000.0

        self.root_selection_mode = gi('root_selection_mode')
        self.root_loop = gb('root_loop')
        self.root_random_start = gb('root_random_start')

        self.use_root = gb('use_root_theme')
        self.global_replaces_root = gb('global_replaces_root')
        self.hover_own = gb('hover_own_theme')

        self.global_enabled = gb('global_enabled')
        self.global_folder = gs('global_folder').strip()
        self.global_selection_mode = gi('global_selection_mode')
        self.global_loop = gb('global_loop')
        self.global_random_start = gb('global_random_start')
        self.global_resume_mode = gi('global_resume_mode')   # 0 = resume, 1 = new track

        self.debug = gb('debug_logging')
