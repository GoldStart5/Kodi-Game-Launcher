# -*- coding: utf-8 -*-
"""Keep the smart playlists pointed at the library folder, whatever it is set to."""
import os
import re

from . import playlists, util


def playlist_folder():
    """The folder our 'Games - All' playlist currently points at, or None if we have none."""
    path = os.path.join(playlists.playlist_dir(), playlists._file_name(playlists.PREFIX + 'All'))
    try:
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
    except (OSError, UnicodeError):
        return None
    if playlists.MARK not in text:
        return None
    m = re.search(r'<rule field="path" operator="contains"><value>(.*?)</value>', text)
    if not m:
        return None
    return m.group(1).replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')


def refresh_if_needed():
    """Rewrite our playlists if they point at a different folder than the library setting,
    or if a playlist setting changed since they were written.
    Returns True when they were rewritten."""
    if not util.get_bool('make_playlists', True):
        return False
    current = playlist_folder()
    wanted = playlists.root_value(util.games_root())
    if current is None:
        return False
    moved = current.rstrip('\\/').casefold() != wanted.rstrip('\\/').casefold()
    if not moved and not playlists.settings_changed():
        return False
    playlists.update_from_settings(util.games_root())
    util.log('Playlists rewritten for %s (was %s)' % (wanted, current))
    return True
