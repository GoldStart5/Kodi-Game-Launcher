# -*- coding: utf-8 -*-
"""Plan and create game folders: Play.avi + <title>.lnk (+ artwork, optional .nfo).

Safe by design: nothing existing is overwritten, every file we create is recorded in a
.gamesimporter.json marker inside the game folder, and only those files are ever removed.
"""
import hashlib
import json
import os
import shutil
from xml.sax.saxutils import escape

from . import discovery, titles, util, winenv

MARKER = '.gamesimporter.json'
PLAY = 'Play.avi'
ART_NAMES = {'fanart': 'fanart', 'poster': 'poster', 'clearlogo': 'clearlogo'}

# Replaced in tests.
create_shortcuts = winenv.create_shortcuts


# ------------------------------------------------------------------ helpers
def _norm(path):
    return os.path.normcase(os.path.normpath(path))


def sha1(path):
    h = hashlib.sha1()
    try:
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(65536), b''):
                h.update(block)
    except OSError:
        return ''
    return h.hexdigest()


def lnk_files(folder):
    try:
        return [n for n in os.listdir(folder) if n.lower().endswith('.lnk')]
    except OSError:
        return []


def has_play(folder):
    try:
        return any(n.lower() == PLAY.lower() for n in os.listdir(folder))
    except OSError:
        return False


def _has_image(folder, base):
    try:
        names = {n.lower() for n in os.listdir(folder)}
    except OSError:
        return False
    return any(('%s.%s' % (base, e)) in names for e in ('jpg', 'jpeg', 'png', 'webp'))


# ------------------------------------------------------------------ markers
def read_markers(root):
    """{folder path: marker dict} for every folder in the games root that we manage."""
    out = {}
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for n in names:
        p = os.path.join(root, n)
        m = os.path.join(p, MARKER)
        if os.path.isfile(m):
            try:
                with open(m, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and isinstance(data.get('key'), str):
                out[p] = data
    return out


def write_marker(folder, data):
    path = os.path.join(folder, MARKER)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


# ------------------------------------------------------------------ plan
class Item(object):
    """One thing to do: kind is 'new' (create folder), 'adopt' (add to an existing folder
    without a shortcut) or 'repair' (existing managed/own folder is missing a piece)."""

    def __init__(self, kind, folder, game=None, need_lnk=True, need_play=True):
        self.kind = kind
        self.folder = folder
        self.game = game
        self.need_lnk = need_lnk
        self.need_play = need_play

    @property
    def label(self):
        name = self.game.title if self.game else os.path.basename(self.folder)
        store = self.game.store if self.game else 'Folder'
        notes = {'new': '', 'adopt': ' (existing folder)', 'repair': ' (add missing files)'}
        return '[%s] %s%s' % (store, name, notes[self.kind])


def build_plan(root, store_games, install_root=None):
    """Work out what to create. `root` is the library folder (Play.avi + shortcuts go here);
    `install_root` is where standalone games are installed (only read, never written to,
    unless it is the same folder as `root`). Returns (items, skipped_count)."""
    markers = read_markers(root)
    managed = {m['key']: p for p, m in markers.items()}
    used = {_norm(p) for p in markers}
    same_root = bool(install_root) and _norm(install_root) == _norm(root)
    items, skipped = [], 0

    candidates = list(store_games)
    if install_root and os.path.isdir(install_root):
        known = {_norm(g.install_dir) for g in store_games if g.install_dir}
        for folder in discovery.root_subfolders(install_root):
            if _norm(folder) in known:
                continue
            g = discovery.standalone_game(folder)
            if g is not None:
                candidates.append(g)

    for g in candidates:
        if g.key in managed:
            folder = managed[g.key]
            need_lnk, need_play = not lnk_files(folder), not has_play(folder)
            if need_lnk or need_play:
                items.append(Item('repair', folder, g, need_lnk, need_play))
            else:
                skipped += 1
            continue
        if g.folder and same_root:
            folder = g.folder  # library == install folder: set the game up in place
        else:
            folder = os.path.join(root, titles.folder_name(g.title))
            if _norm(folder) in used:
                folder = '%s (%s)' % (folder, g.store)
        used.add(_norm(folder))
        if os.path.isdir(folder):
            if lnk_files(folder):
                if has_play(folder):
                    skipped += 1
                else:
                    items.append(Item('repair', folder, None, False, True))
                continue
            items.append(Item('adopt', folder, g, True, not has_play(folder)))
        else:
            items.append(Item('new', folder, g))

    # Folders in the library the user made by hand: a shortcut but no Play.avi yet.
    for folder in discovery.root_subfolders(root):
        if _norm(folder) not in used and lnk_files(folder) and not has_play(folder):
            items.append(Item('repair', folder, None, False, True))
    return items, skipped


# ------------------------------------------------------------------ apply
class Summary(object):
    def __init__(self):
        self.created = 0
        self.repaired = 0
        self.errors = []
        self.skipped = []

    @property
    def done(self):
        return self.created + self.repaired


def _copy_art(game, folder, created):
    for kind, src in game.art.items():
        base = ART_NAMES.get(kind)
        if not base or not src or _has_image(folder, base):
            continue
        ext = os.path.splitext(src)[1].lower() or '.jpg'
        dst = os.path.join(folder, base + ext)
        try:
            shutil.copyfile(src, dst)
            created.append(os.path.basename(dst))
        except OSError as exc:
            util.log('Could not copy art %s: %s' % (src, exc))


def _write_nfo(game, folder, created):
    path = os.path.join(folder, 'movie.nfo')
    if os.path.exists(path):
        return
    ids = ''
    if game.app_id and game.store in ('Steam', 'GOG', 'Epic Games'):
        kind = {'Steam': 'steam', 'GOG': 'gog', 'Epic Games': 'epic'}[game.store]
        ids = '  <uniqueid type="%s">%s</uniqueid>\n' % (kind, escape(game.app_id))
    body = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<movie>\n'
            '  <title>%s</title>\n%s  <tag>%s</tag>\n</movie>\n') % (escape(game.title), ids, escape(game.store))
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(body)
        created.append('movie.nfo')
    except OSError as exc:
        util.log('Could not write nfo: %s' % exc)


def apply_plan(items, opts, progress=None, choose=None):
    """Create everything in `items`. progress(i, n, text) -> True to cancel.
    choose(title, [paths]) -> path or None (used when several executables fit)."""
    summary = Summary()
    prepared, specs = [], []
    total = len(items)
    for i, item in enumerate(items):
        if progress and progress(i, total, item.label):
            break
        game = item.game
        try:
            exe, args, cwd, icon = None, '', '', ''
            if item.need_lnk:
                if game is None:
                    raise ValueError('nothing to launch')
                exe, args, cwd, icon = game.target, game.args, game.cwd, game.icon
                if not exe and game.choices:
                    exe = choose(game.title, game.choices) if choose else None
                    if not exe:
                        summary.skipped.append(game.title)
                        continue
                    cwd, icon = os.path.dirname(exe), exe
                if not exe:
                    raise ValueError('no executable found')
            created = []
            if item.kind == 'new':
                os.makedirs(item.folder)
            if item.need_play:
                shutil.copyfile(util.BLACK_VIDEO, os.path.join(item.folder, PLAY))
                created.append(PLAY)
            if game is not None and item.kind != 'repair':
                if opts.get('art', True):
                    _copy_art(game, item.folder, created)
                if opts.get('nfo', False):
                    _write_nfo(game, item.folder, created)
            lnk = None
            if item.need_lnk:
                lnk = os.path.basename(item.folder) + '.lnk'
                specs.append({'path': os.path.join(item.folder, lnk), 'target': exe, 'args': args,
                              'cwd': cwd or os.path.dirname(exe), 'icon': icon})
                created.append(lnk)
            prepared.append((item, created, lnk, exe))
        except (OSError, ValueError) as exc:
            summary.errors.append('%s: %s' % (item.label, exc))
            util.log('Failed preparing %s: %s' % (item.label, exc))

    made = create_shortcuts(specs) if specs else set()
    for item, created, lnk, exe in prepared:
        if lnk and os.path.join(item.folder, lnk) not in made:
            created = [c for c in created if c != lnk]
            summary.errors.append('%s: could not create the shortcut' % item.label)
            if item.kind == 'new' and not created:
                _rmdir_quiet(item.folder)
                continue
        game = item.game
        marker_path = os.path.join(item.folder, MARKER)
        data = {}
        if os.path.isfile(marker_path):
            try:
                with open(marker_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {}
        files = list(dict.fromkeys((data.get('created') or []) + created))
        if game is not None:
            data.update({'version': 1, 'key': game.key, 'store': game.store, 'title': game.title})
            if exe and exe.lower().endswith('.exe') and exe.replace('\\', '/').rsplit('/', 1)[-1].lower() != 'explorer.exe':
                data['target'] = exe
        elif 'key' not in data:
            data.update({'version': 1, 'key': 'folder:' + _norm(item.folder), 'store': 'Folder',
                         'title': os.path.basename(item.folder)})
        data['created'] = files
        if PLAY in created:
            data['play_sha'] = sha1(os.path.join(item.folder, PLAY))
        try:
            write_marker(item.folder, data)
        except OSError as exc:
            util.log('Could not write marker in %s: %s' % (item.folder, exc))
        if item.kind == 'repair':
            summary.repaired += 1
        else:
            summary.created += 1
    if progress:
        progress(total, total, '')
    return summary


def _rmdir_quiet(folder):
    try:
        os.rmdir(folder)
    except OSError:
        pass


# ------------------------------------------------------------------ cleanup of uninstalled games
def find_stale(root, discovered_keys, checked_prefixes):
    """Managed folders whose game is gone. Returns [(folder, marker)]."""
    stale = []
    for folder, m in sorted(read_markers(root).items(), key=lambda kv: kv[0].lower()):
        target = m.get('target')
        if target:
            if not os.path.isfile(target):
                stale.append((folder, m))
            continue
        prefix = m['key'].split(':', 1)[0]
        if prefix in checked_prefixes and m['key'] not in discovered_keys:
            stale.append((folder, m))
    return stale


def remove_managed(folder, marker):
    """Delete only what we created (a replaced Play.avi is kept). Returns (removed, kept)."""
    removed, kept = [], []
    for name in marker.get('created', []):
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        if name == PLAY and marker.get('play_sha') and sha1(path) != marker['play_sha']:
            kept.append(name)
            continue
        try:
            os.remove(path)
            removed.append(name)
        except OSError:
            kept.append(name)
    try:
        os.remove(os.path.join(folder, MARKER))
    except OSError:
        pass
    _rmdir_quiet(folder)
    return removed, kept
