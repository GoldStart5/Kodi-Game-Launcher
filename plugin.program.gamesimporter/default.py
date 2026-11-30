# -*- coding: utf-8 -*-
"""Games importer: set up game folders (Play.avi + shortcut) and smart playlists for Kodi."""
import os
import sys
import traceback

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

from resources.lib import discovery, importer, playlists, sources, util

NAME = util.ADDON_NAME


def _opts():
    return {
        'steam': util.get_bool('use_steam', True),
        'epic': util.get_bool('use_epic', True),
        'gog': util.get_bool('use_gog', True),
        'urls': util.get_bool('use_url_shortcuts', True),
        'standalone': util.get_bool('scan_standalone', True),
        'art': util.get_bool('copy_artwork', True),
        'nfo': util.get_bool('write_nfo', False),
    }


def _need_windows():
    if util.is_windows():
        return True
    xbmcgui.Dialog().ok(NAME, 'This add-on works on Windows only.')
    return False


def _ensure_root():
    root = util.games_root()
    if os.path.isdir(root):
        return root
    if xbmcgui.Dialog().yesno(NAME, 'The library folder does not exist:\n%s\n\nCreate it? '
                                    '(You can change it in the add-on settings.)' % root):
        try:
            os.makedirs(root)
            return root
        except OSError as exc:
            xbmcgui.Dialog().ok(NAME, 'Could not create the folder:\n%s' % exc)
    return None


def _update_playlists(root, quiet=False):
    try:
        (written, removed), genres = playlists.update(
            root,
            genre_lists=util.get_bool('genre_playlists', True),
            movies_list=util.get_bool('movies_playlist', True),
            days=max(1, util.get_int('playlist_days', 30)),
            limit=max(1, util.get_int('playlist_limit', 25)))
    except OSError as exc:
        xbmcgui.Dialog().ok(NAME, 'Could not write the playlists:\n%s' % exc)
        return
    if not quiet:
        extra = ('Genre lists use the %d genres found in your library.' % genres if genres
                 else 'Genre lists use the common game genres (your library has no games yet).')
        xbmcgui.Dialog().ok(NAME, '%d smart playlists written, %d old ones removed.\nLibrary folder: %s\n%s\n\n'
                                  'Find them in Videos > Playlists, or pick them for a menu item '
                                  'or widget in your skin.' % (written, removed, root, extra))


def _offer_source(root):
    if sources.has_source(root):
        return False
    if not xbmcgui.Dialog().yesno(NAME, 'Add the library folder to Kodi as a video source?\n%s' % root):
        return False
    return add_source(root)


def add_source(root=None):
    root = root or _ensure_root()
    if not root:
        return False
    try:
        result = sources.add_source(root)
    except OSError as exc:
        xbmcgui.Dialog().ok(NAME, 'Could not add the source:\n%s' % exc)
        return False
    if result == 'exists':
        xbmcgui.Dialog().ok(NAME, 'The games folder is already a Kodi source.')
        return False
    text = ('The games folder was added to sources.xml.\n\nKodi reads sources when it starts, so '
            'restart Kodi. Then, one time only: Videos > Files > the "Games" source > Set content: '
            'Movies, scraper "IGDB + SteamGridDB Game Scraper", folders contain a single movie.\n\n'
            'Quit Kodi now?')
    if xbmcgui.Dialog().yesno(NAME, text):
        xbmc.executebuiltin('Quit')
    return True


def import_games():
    if not _need_windows():
        return
    root = _ensure_root()
    if not root:
        return
    opts = _opts()
    prog = xbmcgui.DialogProgress()
    prog.create(NAME, 'Looking for installed games...')
    try:
        games = discovery.discover_store_games(opts)
        prog.update(60, 'Checking %s...' % root)
        items, skipped = importer.build_plan(root, games, util.install_root() if opts['standalone'] else None)
    finally:
        prog.close()
    if not items:
        xbmcgui.Dialog().ok(NAME, 'Nothing new to set up.\n%d games are already set up in:\n%s'
                            % (skipped, root))
        return
    chosen = xbmcgui.Dialog().multiselect('Set up these games (%d found)' % len(items),
                                          [i.label for i in items], preselect=list(range(len(items))))
    if not chosen:
        return
    todo = [items[i] for i in chosen]

    prog = xbmcgui.DialogProgress()
    prog.create(NAME, 'Creating folders and shortcuts...')

    def progress(i, total, text):
        prog.update(int(100.0 * i / max(total, 1)), text)
        return prog.iscanceled()

    def choose(title, paths):
        labels = [os.path.join(os.path.basename(os.path.dirname(p)), os.path.basename(p)) for p in paths]
        idx = xbmcgui.Dialog().select('Which file starts "%s"?' % title, labels)
        return paths[idx] if idx >= 0 else None

    try:
        summary = importer.apply_plan(todo, opts, progress, choose)
    finally:
        prog.close()

    lines = ['%d games set up, %d repaired.' % (summary.created, summary.repaired),
             'Library folder: %s' % root]
    if summary.skipped:
        lines.append('%d skipped (no file chosen).' % len(summary.skipped))
    if summary.errors:
        lines.append('%d problems:' % len(summary.errors))
        lines.extend(summary.errors[:4])
        util.log('Import problems: %s' % summary.errors, xbmc.LOGWARNING)
    xbmcgui.Dialog().ok(NAME, '\n'.join(lines))

    if summary.done:
        if util.get_bool('make_playlists', True):
            _update_playlists(root, quiet=True)
        restarted = _offer_source(root)
        if not restarted and util.get_bool('scan_after_import', True) and sources.has_source(root):
            sources.scan_library(root)


def update_playlists():
    root = _ensure_root()
    if root:
        _update_playlists(root)


def scan_library():
    root = _ensure_root()
    if not root:
        return
    if not sources.has_source(root):
        xbmcgui.Dialog().ok(NAME, 'The games folder is not a Kodi source yet. Use "Add games '
                                  'folder as Kodi source" first.')
        return
    if sources.scan_library(root):
        xbmcgui.Dialog().notification(NAME, 'Scanning the games folder...', xbmcgui.NOTIFICATION_INFO)
    else:
        xbmcgui.Dialog().ok(NAME, 'Kodi could not start the scan. Is the folder set up with '
                                  '"Set content"?')


def remove_uninstalled():
    if not _need_windows():
        return
    root = _ensure_root()
    if not root:
        return
    opts = _opts()
    games = discovery.discover_store_games(opts)
    checked = {p for p, on in (('steam', opts['steam']), ('epic', opts['epic']),
                               ('gog', opts['gog']), ('ubisoft', opts['urls']), ('ea', opts['urls'])) if on}
    stale = importer.find_stale(root, {g.key for g in games}, checked)
    if not stale:
        xbmcgui.Dialog().ok(NAME, 'No uninstalled games found among the folders this add-on created.')
        return
    chosen = xbmcgui.Dialog().multiselect(
        'Remove these (game no longer installed)', ['[%s] %s' % (m.get('store'), m.get('title')) for _, m in stale])
    if not chosen:
        return
    if not xbmcgui.Dialog().yesno(NAME, 'Remove the shortcut, Play.avi and artwork this add-on created '
                                        'for %d games? Your own files are kept.' % len(chosen)):
        return
    removed = kept = 0
    for i in chosen:
        folder, m = stale[i]
        r, k = importer.remove_managed(folder, m)
        removed += len(r)
        kept += len(k)
    xbmcgui.Dialog().ok(NAME, 'Removed %d files%s.\n\nIn Kodi, run Settings > Media > Videos > Clean '
                              'library to drop them from the library.'
                        % (removed, ', kept %d you changed' % kept if kept else ''))
    if util.get_bool('make_playlists', True):
        _update_playlists(root, quiet=True)


MENU = [
    ('Import games...', import_games),
    ('Update smart playlists', update_playlists),
    ('Add games folder as Kodi source', add_source),
    ('Scan Kodi library for new games', scan_library),
    ('Remove uninstalled games...', remove_uninstalled),
    ('Settings', lambda: xbmcaddon.Addon().openSettings()),
]


def main():
    handle = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    try:
        if util.migrate_library_setting():
            xbmcgui.Dialog().ok(NAME, 'The library folder was still set to the old default (C:\\Games), '
                                      'which is now the install folder. It is now %s.\n\nChange it in '
                                      'Settings if you want another folder.' % util.games_root())
        while True:
            idx = xbmcgui.Dialog().select('%s - library: %s' % (NAME, util.games_root()),
                                          [label for label, _ in MENU])
            if idx < 0:
                break
            MENU[idx][1]()
            if MENU[idx][0] == 'Settings':
                break
    except Exception:
        util.log(traceback.format_exc(), xbmc.LOGERROR)
        xbmcgui.Dialog().ok(NAME, 'Something went wrong. Details are in the Kodi log.')
    finally:
        if handle >= 0:
            xbmcplugin.endOfDirectory(handle, succeeded=False)


if __name__ == '__main__':
    main()
