# -*- coding: utf-8 -*-
"""Shared helpers: logging, paths and settings."""
import os

import xbmc
import xbmcaddon
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
ADDON_NAME = ADDON.getAddonInfo('name')
ADDON_PATH = ADDON.getAddonInfo('path')
BLACK_VIDEO = os.path.join(ADDON_PATH, 'resources', 'media', 'Play.avi')
DEFAULT_ROOT = 'C:\\Games'


def log(msg, level=xbmc.LOGINFO):
    xbmc.log('[%s] %s' % (ADDON_ID, msg), level)


def translate(path):
    return xbmcvfs.translatePath(path)


def profile_dir():
    path = translate(xbmcaddon.Addon().getAddonInfo('profile'))
    os.makedirs(path, exist_ok=True)
    return path


def is_windows():
    return os.name == 'nt'


def get_str(key, default=''):
    val = xbmcaddon.Addon().getSetting(key)
    return val if val != '' else default


def get_bool(key, default=False):
    val = xbmcaddon.Addon().getSetting(key)
    if val == '':
        return default
    return val.lower() == 'true'


def get_int(key, default=0):
    try:
        return int(float(get_str(key, str(default))))
    except ValueError:
        return default


def games_root():
    """The folder the games live in (setting, default C:\\Games), without a trailing slash."""
    root = get_str('games_root', DEFAULT_ROOT).strip()
    if root.startswith('special://'):
        root = translate(root)
    return os.path.normpath(root) if root else DEFAULT_ROOT
