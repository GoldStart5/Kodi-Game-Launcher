# -*- coding: utf-8 -*-
"""Find installed games. Nothing here starts a launcher or changes any file."""
import glob
import hashlib
import json
import os
import re
from urllib.parse import unquote, urlsplit

from . import titles, vdf, winenv

STEAM_REDIST = '228980'
_STEAM_TOOL = re.compile(r'^(steamworks|steam linux runtime|proton\b|steam controller|steamvr)', re.I)

# Folder names that are never games (launchers, libraries, engine folders).
SKIP_DIRS = {
    'steam', 'steamlibrary', 'steamapps', 'epicgames', 'epicgameslauncher', 'ubisoftgamelauncher',
    'eadesktop', 'goggalaxy', 'windowsapps', 'commonfiles', 'redist', 'commonredist', 'installers',
    '$recycle.bin', 'systemvolumeinformation',
}
BIN_DIRS = ('bin', 'bin32', 'bin64', 'x64', 'x86_64', 'game',
            os.path.join('Binaries', 'Win64'), os.path.join('Binaries', 'Win32'))
_HELPER = re.compile(
    r'^(setup|install|unins|uninst|update|patcher|crash|unitycrash|vc(redist|runtime)|dxsetup|'
    r'dxwebsetup|prereq|config|repair|diagnostic|benchmark|ue[45]prereq|unrealeditor|dotnet|'
    r'oalinst|redist|physx)|'
    r'(crashreporter|crashreportclient|crashhandler(32|64)?|dedicatedserver|uninstaller|'
    r'configtool|configurator|settings|benchmark|patcher|updater)$')
_WEAK = {'launcher', 'launch', 'start'}
_SHIPPING = re.compile(r'.+-win(32|64)-shipping\.exe$', re.I)


class Game(object):
    """One installed game and how to start it.

    key        stable id such as 'steam:1245620' (used to avoid duplicates)
    store      'Steam', 'Epic Games', 'GOG', 'Ubisoft Connect', 'EA', 'Standalone', ...
    target/args/cwd/icon   what the .lnk should run
    folder     an existing game folder (standalone installs live in their own folder already)
    art        {'fanart': path, 'poster': path, 'clearlogo': path} local files that exist
    choices    several possible executables when the right one is unclear
    """

    def __init__(self, key, store, title, target, args='', cwd='', icon='', folder=None,
                 install_dir=None, art=None, choices=None, app_id=''):
        self.key = key
        self.store = store
        self.title = titles.clean_title(title) or title
        self.target = target
        self.args = args
        self.cwd = cwd
        self.icon = icon
        self.folder = folder
        self.install_dir = install_dir
        self.art = art or {}
        self.choices = choices or []
        self.app_id = app_id

    def __repr__(self):
        return 'Game(%s, %r)' % (self.key, self.title)


# ------------------------------------------------------------------ executables
def _is_exe(path):
    return os.path.isfile(path) and path.lower().endswith('.exe')


def _plausible(name):
    stem = os.path.splitext(name)[0]
    return name.lower().endswith('.exe') and not _HELPER.search(titles.normalize(stem))


def exe_candidates(folder):
    """[(score, path)] for executables that could be the game, best first."""
    key = titles.normalize(os.path.basename(os.path.normpath(folder)))
    found = {}
    for sub in ('',) + BIN_DIRS:
        d = os.path.join(folder, sub) if sub else folder
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for name in names:
            path = os.path.join(d, name)
            if not _plausible(name) or not _is_exe(path):
                continue
            stem = titles.normalize(os.path.splitext(name)[0])
            if stem in _WEAK:
                continue
            score = 1 if sub else 5
            if key and stem == key:
                score += 80
            elif key and (key in stem or stem in key) and len(stem) > 3:
                score += 40
            if os.path.isfile(os.path.join(d, 'UnityPlayer.dll')):
                score += 20
            if _SHIPPING.match(name):
                score += 30
            found[path] = max(found.get(path, 0), score)
    ranked = sorted(found.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    return [(s, p) for p, s in ranked]


def best_exe(folder):
    """(exe or None, [tied candidates]) - None plus a list means 'ask the user'."""
    ranked = exe_candidates(folder)
    if not ranked:
        return None, []
    top = ranked[0][0]
    tied = [p for s, p in ranked if s == top]
    if len(tied) == 1:
        return tied[0], []
    return None, tied


def icon_for(install_dir):
    if not install_dir:
        return ''
    exe, tied = best_exe(install_dir)
    return exe or (tied[0] if tied else '')


# ------------------------------------------------------------------ local artwork
def _find_with_ext(base_no_ext):
    for ext in ('jpg', 'png', 'webp', 'jpeg'):
        p = '%s.%s' % (base_no_ext, ext)
        if os.path.isfile(p):
            return p
    return None


def steam_art_file(root, app_id, *stems):
    cache = os.path.join(root, 'appcache', 'librarycache')
    for stem in stems:
        for base in (os.path.join(cache, '%s_%s' % (app_id, stem)), os.path.join(cache, app_id, stem)):
            hit = _find_with_ext(base)
            if hit:
                return hit
        for hit in sorted(glob.glob(os.path.join(glob.escape(cache), app_id, '*', stem + '.*'))):
            if hit.lower().endswith(('.jpg', '.png', '.webp', '.jpeg')) and os.path.isfile(hit):
                return hit
    return None


def local_art(folder):
    """Artwork that already sits in a game's own folder."""
    art = {}
    for kind, names in (('poster', ('poster', 'cover')), ('fanart', ('fanart', 'background')),
                        ('clearlogo', ('clearlogo', 'logo'))):
        for n in names:
            hit = _find_with_ext(os.path.join(folder, n))
            if hit:
                art[kind] = hit
                break
    return art


# ------------------------------------------------------------------ Steam
def steam_games():
    root = winenv.steam_root()
    if not root:
        return []
    libs = [root]
    cfg = vdf.read_vdf(os.path.join(root, 'steamapps', 'libraryfolders.vdf')).get('libraryfolders')
    if isinstance(cfg, dict):
        for k, entry in cfg.items():
            if not k.isdecimal():
                continue
            p = entry.get('path') if isinstance(entry, dict) else entry
            if isinstance(p, str) and os.path.isabs(p):
                libs.append(os.path.normpath(p))
    explorer = winenv.explorer_exe()
    out = []
    for lib in dict.fromkeys(libs):
        apps = os.path.join(lib, 'steamapps')
        for path in sorted(glob.glob(os.path.join(glob.escape(apps), 'appmanifest_*.acf'))):
            m = vdf.read_vdf(path).get('appstate')
            if not isinstance(m, dict):
                continue
            app_id, name, inst = m.get('appid'), m.get('name'), m.get('installdir')
            flags = m.get('stateflags', '')
            if (not isinstance(app_id, str) or not app_id.isdecimal() or app_id == STEAM_REDIST
                    or not isinstance(name, str) or not name.strip() or _STEAM_TOOL.match(name)
                    or not isinstance(inst, str) or not inst
                    or not isinstance(flags, str) or not flags.isdecimal() or not int(flags) & 4):
                continue
            folder = os.path.normpath(os.path.join(apps, 'common', inst))
            if not os.path.isdir(folder) or os.path.isabs(inst):
                continue
            art = {}
            for kind, stems in (('fanart', ('library_hero_2x', 'library_hero')),
                                ('poster', ('library_600x900_2x', 'library_600x900')),
                                ('clearlogo', ('logo',))):
                hit = steam_art_file(root, app_id, *stems)
                if hit:
                    art[kind] = hit
            if 'fanart' not in art:
                hit = steam_art_file(root, app_id, 'library_header_2x', 'library_header')
                if hit:
                    art['fanart'] = hit
            out.append(Game('steam:' + app_id, 'Steam', name, explorer,
                            args='steam://rungameid/' + app_id, cwd=folder, icon=icon_for(folder),
                            install_dir=folder, art=art, app_id=app_id))
    return out


# ------------------------------------------------------------------ Epic
def epic_games():
    manifests = winenv.env_path('ProgramData', 'Epic', 'EpicGamesLauncher', 'Data', 'Manifests')
    if not manifests or not os.path.isdir(manifests):
        return []
    explorer = winenv.explorer_exe()
    out = []
    for path in sorted(glob.glob(os.path.join(glob.escape(manifests), '*.item'))):
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                item = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(item, dict) or item.get('bIsIncompleteInstall'):
            continue
        vals = [item.get(k) for k in ('CatalogNamespace', 'CatalogItemId', 'AppName', 'DisplayName',
                                       'InstallLocation', 'LaunchExecutable')]
        if not all(isinstance(v, str) and v.strip() for v in vals):
            continue
        ns, cat, app, name, loc, exe = vals
        if not all(re.fullmatch(r'[\w.-]+', v, re.ASCII) for v in (ns, cat, app)):
            continue
        if not os.path.isabs(loc) or not os.path.isdir(loc):
            continue
        exe_path = os.path.normpath(os.path.join(loc, exe))
        if os.path.isabs(exe) or not os.path.isfile(exe_path):
            continue
        uri = 'com.epicgames.launcher://apps/%s%%3A%s%%3A%s?action=launch&silent=true' % (ns, cat, app)
        out.append(Game('epic:' + app.casefold(), 'Epic Games', name, explorer, args=uri,
                        cwd=loc, icon=exe_path, install_dir=loc, art=local_art(loc), app_id=app))
    return out


# ------------------------------------------------------------------ GOG
def gog_games():
    out = []
    try:
        import winreg
        views = (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY)
    except ImportError:
        return out
    seen = set()
    for view in views:
        for sub, v in winenv.registry_subkeys('HKLM', r'SOFTWARE\GOG.com\Games', view):
            game_id = str(v.get('gameID') or sub)
            name, path, exe = v.get('gameName'), v.get('path'), v.get('exe')
            if (game_id in seen or v.get('dependsOn') or not game_id.isdecimal()
                    or not all(isinstance(x, str) and x for x in (name, path, exe))):
                continue
            if not os.path.isfile(exe):
                continue
            seen.add(game_id)
            cwd = v.get('workingDir') if isinstance(v.get('workingDir'), str) and v.get('workingDir') else path
            out.append(Game('gog:' + game_id, 'GOG', name, exe, args=str(v.get('launchParam') or ''),
                            cwd=cwd, icon=exe, install_dir=path, art=local_art(path), app_id=game_id))
    return out


# ------------------------------------------------------------------ launcher .url shortcuts
def _read_url_file(path):
    try:
        raw = open(path, 'rb').read()
    except OSError:
        return {}
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        text = raw.decode('utf-16', errors='replace')
    else:
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeError:
            text = raw.decode('cp1252', errors='replace')
    fields, active = {}, False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('['):
            active = line.lower() == '[internetshortcut]'
        elif active and '=' in line:
            k, v = line.split('=', 1)
            fields[k.strip().lower()] = v.strip()
    return fields


def launcher_identity(url):
    """(key, store) for a launcher URL we know how to start, else None."""
    if not url or re.search(r'[\x00-\x20\x7f"<>\\|#]', url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    host, path = parts.netloc.casefold(), unquote(parts.path)
    if parts.scheme == 'steam' and host == 'rungameid' and re.fullmatch(r'/[0-9]+', path):
        if path[1:] != STEAM_REDIST:
            return 'steam:' + path[1:], 'Steam'
    if parts.scheme == 'com.epicgames.launcher' and host == 'apps' and 'launch' in parts.query:
        tail = path.strip('/').split(':')[-1]
        if re.fullmatch(r'[\w.-]+', tail, re.ASCII):
            return 'epic:' + tail.casefold(), 'Epic Games'
    if parts.scheme == 'goggalaxy' and host == 'launch' and re.fullmatch(r'/[0-9]+/?', path):
        return 'gog:' + path.strip('/'), 'GOG'
    if parts.scheme == 'uplay' and host == 'launch' and re.fullmatch(r'/[0-9]+(/[0-9]+)?/?', path):
        return 'ubisoft:' + path.split('/')[1], 'Ubisoft Connect'
    if parts.scheme in ('origin', 'origin2', 'link2ea', 'ea') and 'game' in host + path.lower():
        ident = re.sub(r'[^\w.:-]+', '', (path.strip('/') or parts.query))[:80]
        if ident:
            return 'ea:' + ident.casefold(), 'EA'
    return None


def url_shortcut_games():
    """Games that only exist as launcher links on the Desktop / Start Menu (Ubisoft, EA, ...)."""
    explorer = winenv.explorer_exe()
    out = []
    for d in winenv.desktop_and_start_menu_dirs():
        for path in sorted(glob.glob(os.path.join(glob.escape(d), '**', '*.url'), recursive=True)):
            fields = _read_url_file(path)
            url = fields.get('url', '')
            ident = launcher_identity(url)
            if not ident:
                continue
            icon = fields.get('iconfile', '').strip('"')
            icon = os.path.expandvars(icon) if icon else ''
            icon = icon if icon and os.path.isabs(icon) and os.path.isfile(icon) else ''
            key, store = ident
            out.append(Game(key, store, os.path.splitext(os.path.basename(path))[0], explorer,
                            args=url, icon=icon, app_id=key.split(':', 1)[1]))
    return out


# ------------------------------------------------------------------ standalone installs
def _gog_info_game(folder):
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), 'goggame-*.info'))):
        m = re.fullmatch(r'goggame-([0-9]+)\.info', os.path.basename(path), re.I)
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                info = json.load(f)
        except (OSError, ValueError):
            continue
        if not m or not isinstance(info, dict) or str(info.get('gameId')) != m.group(1):
            continue
        tasks = [t for t in (info.get('playTasks') or [])
                 if isinstance(t, dict) and t.get('isPrimary') is True and t.get('type') == 'FileTask']
        if len(tasks) != 1:
            continue
        rel = tasks[0].get('path')
        if not isinstance(rel, str) or os.path.isabs(rel) or '..' in rel.replace('\\', '/').split('/'):
            continue
        exe = os.path.normpath(os.path.join(folder, rel))
        if not _is_exe(exe):
            continue
        wd = tasks[0].get('workingDir')
        cwd = os.path.normpath(os.path.join(folder, wd)) if isinstance(wd, str) and wd else os.path.dirname(exe)
        return Game('gog:' + m.group(1), 'GOG', info.get('name') or os.path.basename(folder), exe,
                    args=str(tasks[0].get('arguments') or ''), cwd=cwd, icon=exe, folder=folder,
                    install_dir=folder, art=local_art(folder), app_id=m.group(1))
    return None


def standalone_key(folder):
    norm = os.path.normcase(os.path.normpath(folder))
    return 'standalone:' + hashlib.sha1(norm.encode('utf-8')).hexdigest()[:16]


def standalone_game(folder):
    """Describe a game that is already installed in `folder` (no shortcut yet), or None."""
    game = _gog_info_game(folder)
    if game:
        return game
    exe, tied = best_exe(folder)
    if not exe and not tied:
        return None
    name = os.path.basename(os.path.normpath(folder))
    return Game(standalone_key(folder), 'Standalone', name, exe or '', cwd=os.path.dirname(exe) if exe else '',
                icon=exe or '', folder=folder, install_dir=folder, art=local_art(folder), choices=tied)


def root_subfolders(root):
    """Candidate game folders directly inside the games root."""
    try:
        names = sorted(os.listdir(root), key=str.lower)
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(root, n)
        if n.startswith(('.', '$')) or titles.normalize(n) in SKIP_DIRS or not os.path.isdir(p):
            continue
        out.append(p)
    return out


def discover_store_games(opts):
    """All store games found, keyed by id (first source wins, later ones fill in blanks)."""
    sources = []
    if opts.get('steam', True):
        sources.append(steam_games)
    if opts.get('epic', True):
        sources.append(epic_games)
    if opts.get('gog', True):
        sources.append(gog_games)
    if opts.get('urls', True):
        sources.append(url_shortcut_games)
    found = {}
    for fn in sources:
        try:
            games = fn()
        except Exception:  # one broken launcher must not stop the others
            from . import util
            import traceback
            util.log('Discovery failed in %s: %s' % (fn.__name__, traceback.format_exc()))
            continue
        for g in games:
            prior = found.get(g.key)
            if prior is None:
                found[g.key] = g
            else:  # keep the first, fill gaps
                prior.icon = prior.icon or g.icon
                prior.install_dir = prior.install_dir or g.install_dir
                for k, v in g.art.items():
                    prior.art.setdefault(k, v)
    return list(found.values())
