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
DEFAULT_ROOT = 'C:\\Game Library'
DEFAULT_INSTALL = 'C:\\Games'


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


def _folder_setting(key, default):
    value = get_str(key, default).strip()
    if value.startswith('special://'):
        value = translate(value)
    return os.path.normpath(value) if value else default


def games_root():
    """The library folder: Play.avi + shortcuts go here and Kodi scans it."""
    return _folder_setting('games_root', DEFAULT_ROOT)


def install_root():
    """The folder standalone games are installed in (only read, never written to)."""
    return _folder_setting('install_root', DEFAULT_INSTALL)


def migrate_library_setting():
    """One-time fix for 1.0.0, whose library folder defaulted to the install folder (C:\\Games).
    If the saved library folder is still that old value, point it at the new default once.
    Returns True when the setting was changed."""
    flag = os.path.join(profile_dir(), 'library_folder_migrated')
    if os.path.exists(flag):
        return False
    changed = False
    raw = get_str('games_root', '').strip()
    if raw and os.path.normcase(os.path.normpath(raw)) == os.path.normcase(os.path.normpath(DEFAULT_INSTALL)):
        xbmcaddon.Addon().setSetting('games_root', DEFAULT_ROOT)
        changed = True
        log('Library folder was the old default %s; set to %s' % (raw, DEFAULT_ROOT))
    try:
        with open(flag, 'w') as f:
            f.write('1')
    except OSError:
        pass
    return changed
