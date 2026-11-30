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
    """Rewrite our playlists if they point at a different folder than the library setting.
    Returns True when they were rewritten."""
    if not util.get_bool('make_playlists', True):
        return False
    current = playlist_folder()
    wanted = playlists.root_value(util.games_root())
    if current is None or current.rstrip('\\/').casefold() == wanted.rstrip('\\/').casefold():
        return False
    playlists.update(
        util.games_root(),
        genre_lists=util.get_bool('genre_playlists', True),
        movies_list=util.get_bool('movies_playlist', True),
        days=max(1, util.get_int('playlist_days', 30)),
        limit=max(1, util.get_int('playlist_limit', 25)))
    util.log('Playlists now point at %s (was %s)' % (wanted, current))
    return True
