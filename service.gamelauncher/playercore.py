# -*- coding: utf-8 -*-
"""Optional Kodi patch: hand Play.avi to the Game Launcher through playercorefactory.xml.

With the patch on, Kodi does not play Play.avi at all. A rule in the user's
playercorefactory.xml sends it to an "external player": a tiny .cmd file that only writes the
file's path to a request file. The service sees the request and runs the normal launch
(fanart + logo splash, then the shortcut), so no video has to load first and it works from
every skin, list and widget.

Everything is added between marker comments, the original file is backed up before the
first edit, and remove() strips exactly what was added. Kodi reads playercorefactory.xml
only when it starts, so a restart is needed after switching the patch on or off.
"""
import os
import re
import shutil
import time
from xml.sax.saxutils import escape

MARK_B = '<!-- GAMELAUNCHER BEGIN -->'
MARK_E = '<!-- GAMELAUNCHER END -->'
PLAYER_NAME = 'GameLauncher'
BAK = '.gamelauncher.bak'
REQUEST_NAME = 'launch.request'
STUB_NAME = 'launch_stub.cmd'
DONE_NAME = 'launch.done'
STUB_WAIT = 90   # seconds the stub waits for the service before it gives up
KEEP_WAIT = 43200  # 12 h: the helper waits this long while it follows a running game
STUB_MIN = 5     # the stub always lives at least ~4 s: Kodi treats a player that exits within
                 # about 2 s as a launcher and shows "external player active, click OK"
MIN_HOLD = 4.5   # seconds after the request before the service launches the game
MAX_AGE = 10.0   # a request older than this (seconds) is stale and ignored

_STRIP = re.compile(r'[ \t]*' + re.escape(MARK_B) + r'.*?' + re.escape(MARK_E) + r'[ \t]*(\r?\n)?', re.S)
_EMPTY = re.compile(r'^\s*(<\?xml[^>]*\?>)?\s*<playercorefactory>\s*</playercorefactory>\s*$', re.S)


def profile_dir():
    import xbmcaddon
    import xbmcvfs
    path = xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo('profile'))
    os.makedirs(path, exist_ok=True)
    return path


def config_file():
    import xbmcvfs
    return os.path.join(xbmcvfs.translatePath('special://profile/'), 'playercorefactory.xml')


def request_path(profile):
    return os.path.join(profile, REQUEST_NAME)


def stub_path(profile):
    return os.path.join(profile, STUB_NAME)


def done_path(profile):
    return os.path.join(profile, DONE_NAME)


def signal_done(profile):
    """Tell the stub the launch is finished, so Kodi's external player can end."""
    try:
        with open(done_path(profile), 'w') as f:
            f.write('1')
    except OSError:
        pass


def write_stub(profile, wait=None):
    """The external 'player': writes the path Kodi passes to the request file, then stays alive
    until the service says the launch is finished (or STUB_WAIT seconds pass). Staying alive
    keeps Kodi from tearing the player down while the splash is being set up."""
    os.makedirs(profile, exist_ok=True)
    path = stub_path(profile)
    text = ('@echo off\r\n'
            'del "%(done)s" 2>nul\r\n'
            '>"%(req)s" echo "%%~1"\r\n'
            'set n=0\r\n'
            ':wait\r\n'
            'set /a n+=1\r\n'
            'if %%n%% geq %(max)d goto end\r\n'
            'if %%n%% lss %(min)d goto sleep\r\n'
            'if exist "%(done)s" goto end\r\n'
            ':sleep\r\n'
            'ping -n 2 127.0.0.1 >nul\r\n'
            'goto wait\r\n'
            ':end\r\n'
            'del "%(done)s" 2>nul\r\n') % {'done': done_path(profile), 'req': request_path(profile),
                                            'max': wait or STUB_WAIT, 'min': STUB_MIN}
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return path


def cmd_exe():
    """Full path of cmd.exe: Kodi starts the external player without searching PATH."""
    return os.environ.get('COMSPEC') or 'C:\\Windows\\System32\\cmd.exe'


def player_xml(profile, wrap=False):
    stub = stub_path(profile)
    args = '/s /c ""%s" "{1}""' % stub
    return (
        '    %s\n' + ('  <players>\n' if wrap else '') +
        '    <player name="%s" type="ExternalPlayer" audio="false" video="true">\n'
        '      <filename>%s</filename>\n'
        '      <args>%s</args>\n'
        '      <hidexbmc>false</hidexbmc>\n'
        '      <hideconsole>true</hideconsole>\n'
        '    </player>\n' + ('  </players>\n' if wrap else '') +
        '    %s\n') % (MARK_B, PLAYER_NAME, escape(cmd_exe()), escape(args), MARK_E)


def rules_xml():
    return (
        '  %s\n'
        '  <rules action="prepend">\n'
        '    <rule filename=".*[\\\\/][Pp][Ll][Aa][Yy]\\.[Aa][Vv][Ii]$" player="%s"/>\n'
        '  </rules>\n'
        '  %s\n') % (MARK_B, PLAYER_NAME, MARK_E)


def patched_text(original, profile):
    """Return `original` (or a new file when None/empty) with our player and rule added."""
    text = strip(original) if original else ''
    if not text.strip():
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<playercorefactory>\n'
                '%s%s</playercorefactory>\n') % (player_xml(profile, wrap=True), rules_xml())
    eol = '\r\n' if '\r\n' in text else '\n'
    block_p, block_r = player_xml(profile).replace('\n', eol), rules_xml().replace('\n', eol)
    m = re.search(r'<players\b[^>]*>', text)
    if m:
        text = text[:m.end()] + eol + block_p.rstrip('\r\n') + text[m.end():]
    else:
        close = text.rfind('</playercorefactory>')
        if close < 0:
            raise ValueError('playercorefactory.xml has no <playercorefactory> root')
        block_w = player_xml(profile, wrap=True).replace('\n', eol)
        text = text[:close] + block_w + text[close:]
    close = text.rfind('</playercorefactory>')
    return text[:close] + block_r + text[close:]


def strip(text):
    return _STRIP.sub('', text or '')


def is_patched(text):
    return MARK_B in (text or '')


def apply(config_path, profile, enable, wait=None):
    """Switch the patch on or off in the file at config_path. Returns 'on', 'off' or 'unchanged'."""
    current = None
    if os.path.isfile(config_path):
        with open(config_path, 'r', encoding='utf-8', newline='') as f:
            current = f.read()
    if enable:
        write_stub(profile, wait)
        new = patched_text(current, profile)
        if current == new:
            return 'unchanged'
        if current is not None and not is_patched(current) and not os.path.exists(config_path + BAK):
            shutil.copyfile(config_path, config_path + BAK)
        with open(config_path, 'w', encoding='utf-8', newline='') as f:
            f.write(new)
        return 'on'
    if current is None or not is_patched(current):
        return 'unchanged'
    new = strip(current)
    probe = re.sub(r'<players>\s*</players>|<rules[^>]*>\s*</rules>', '', new)
    if not os.path.exists(config_path + BAK) and (_EMPTY.match(probe) or not probe.strip()):
        os.remove(config_path)   # we created this file, and nothing else is in it
    else:
        with open(config_path, 'w', encoding='utf-8', newline='') as f:
            f.write(new)
    return 'off'


def take_request(profile, now=None):
    """If the stub left a request, delete it and return (game file path, written time).
    Stale or empty requests are dropped. Returns None when there is none."""
    path = request_path(profile)
    try:
        mtime = os.path.getmtime(path)
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            raw = f.read()
    except OSError:
        return None
    try:
        os.remove(path)
    except OSError:
        return None
    game = raw.strip().strip('"').strip()
    if not game or ((now or time.time()) - mtime) > MAX_AGE:
        return None
    return game, mtime
