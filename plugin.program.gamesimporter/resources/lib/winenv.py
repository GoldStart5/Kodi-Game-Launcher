# -*- coding: utf-8 -*-
"""Windows-only lookups (registry, special folders) and shortcut creation."""
import base64
import json
import os
import subprocess

SHELL_FOLDERS = r'Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders'

_PS_SCRIPT = r'''
$ErrorActionPreference = 'Continue'
$json = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:GI_DATA))
$items = $json | ConvertFrom-Json
$shell = New-Object -ComObject WScript.Shell
foreach ($i in @($items)) {
  try {
    $s = $shell.CreateShortcut([string]$i.path)
    $s.TargetPath = [string]$i.target
    $s.Arguments = [string]$i.args
    $s.WorkingDirectory = [string]$i.cwd
    if ($i.icon) { $s.IconLocation = [string]$i.icon }
    $s.Save()
  } catch { }
}
'''


def env_path(name, *parts):
    value = os.environ.get(name)
    if value and os.path.isabs(value):
        return os.path.join(value, *parts)
    return None


def registry_value(hive_name, key, name, view=0):
    """Read one registry value, or None. hive_name: 'HKCU' or 'HKLM'."""
    try:
        import winreg
    except ImportError:
        return None
    hive = winreg.HKEY_CURRENT_USER if hive_name == 'HKCU' else winreg.HKEY_LOCAL_MACHINE
    try:
        with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as handle:
            value, _ = winreg.QueryValueEx(handle, name)
        return value
    except OSError:
        return None


def registry_subkeys(hive_name, key, view=0):
    """[(subkey name, {value name: value})] below a key (empty if it does not exist)."""
    try:
        import winreg
    except ImportError:
        return []
    hive = winreg.HKEY_CURRENT_USER if hive_name == 'HKCU' else winreg.HKEY_LOCAL_MACHINE
    out = []
    try:
        with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as parent:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(parent, i)
                except OSError:
                    break
                i += 1
                values = {}
                try:
                    with winreg.OpenKey(parent, sub) as child:
                        j = 0
                        while True:
                            try:
                                name, value, _ = winreg.EnumValue(child, j)
                            except OSError:
                                break
                            j += 1
                            values[name] = value
                except OSError:
                    continue
                out.append((sub, values))
    except OSError:
        pass
    return out


def steam_root():
    candidates = [registry_value('HKCU', r'Software\Valve\Steam', 'SteamPath')]
    try:
        import winreg
        views = (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY)
    except ImportError:
        views = ()
    for view in views:
        candidates.append(registry_value('HKLM', r'Software\Valve\Steam', 'InstallPath', view))
    candidates += [env_path('ProgramFiles(x86)', 'Steam'), env_path('ProgramFiles', 'Steam')]
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, 'steamapps')):
            return os.path.normpath(c)
    return None


def steam_exe(root):
    exe = os.path.join(root, 'steam.exe') if root else None
    return exe if exe and os.path.isfile(exe) else None


def desktop_and_start_menu_dirs():
    """Folders that hold launcher shortcuts (.url files)."""
    dirs = [
        registry_value('HKCU', SHELL_FOLDERS, 'Desktop') or env_path('USERPROFILE', 'Desktop'),
        registry_value('HKLM', SHELL_FOLDERS, 'Common Desktop') or env_path('PUBLIC', 'Desktop'),
        env_path('APPDATA', 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
        env_path('ProgramData', 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
    ]
    seen, out = set(), []
    for d in dirs:
        if d and os.path.isdir(d) and os.path.normcase(d) not in seen:
            seen.add(os.path.normcase(d))
            out.append(d)
    return out


def explorer_exe():
    root = os.environ.get('SystemRoot') or r'C:\Windows'
    return os.path.join(root, 'explorer.exe')


def create_shortcuts(specs):
    """Create .lnk files. specs: [{path, target, args, cwd, icon}].
    Returns the set of paths that exist afterwards."""
    done = set()
    for start in range(0, len(specs), 25):
        batch = specs[start:start + 25]
        data = base64.b64encode(json.dumps(batch).encode('utf-8')).decode('ascii')
        script = base64.b64encode(_PS_SCRIPT.encode('utf-16-le')).decode('ascii')
        env = dict(os.environ, GI_DATA=data)
        try:
            subprocess.run(
                ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                 '-EncodedCommand', script],
                env=env, capture_output=True, timeout=90,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError):
            pass
        done.update(s['path'] for s in batch if os.path.isfile(s['path']))
    return done
