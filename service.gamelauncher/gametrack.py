# -*- coding: utf-8 -*-
"""Follow "the game" after a launch, so Kodi can keep showing "playing" until it closes.

Order of tracking:
  1. Name match: a process (started after the launch) whose name matches the shortcut name or
     the game's folder name. Playback ends the moment every matching process is gone.
  2. No match within MATCH_WAIT seconds: the program that has the foreground is the game.
     Playback ends the moment that process is gone.
  3. Nothing to follow: Kodi keeps "playing" until Kodi gets the focus back.

There is no grace period. The tracker is pure logic: the operating-system calls are passed in,
so it can be tested.
"""
import re

CHECK_EVERY = 0.25     # seconds between looks
SETTLE = 3.0           # a matched program that ends before this may only have been a launcher
MATCH_WAIT = 30.0      # how long to look for a name match before using the focused program
START_TIMEOUT = 180.0  # give up when nothing was ever found or left Kodi (game never started)
MIN_NAME = 3           # shortest name that is compared
IGNORED = ("explorer", "cmd", "conhost", "powershell", "pwsh", "kodi", "python", "svchost",
           "searchhost", "startmenuexperiencehost", "shellexperiencehost", "applicationframehost")


def norm(text):
    """Lower case letters and digits only: 'Hades II (2024)' -> 'hades ii 2024' -> 'hadesii2024'."""
    return re.sub(r"[^0-9a-z]+", "", (text or "").lower())


def name_matches(process_name, names):
    """True when the process (file name, with or without .exe) matches one of the game names."""
    p = norm(re.sub(r"\.exe$", "", process_name or "", flags=re.I))
    if len(p) < MIN_NAME or p in IGNORED:
        return False
    for n in names:
        n = norm(n)
        if len(n) >= MIN_NAME and (p == n or p in n or n in p):
            return True
    return False


class GameTracker(object):
    def __init__(self, foreground, alive, created, kodi_pid, clock, on_finish, log=None,
                 processes=None):
        self._foreground = foreground      # () -> (pid, is_shell)
        self._alive = alive                # (pid) -> bool
        self._created = created            # (pid) -> int creation time (0 when unknown)
        self._kodi_pid = kodi_pid
        self._clock = clock
        self._on_finish = on_finish        # (reason, mark)
        self._log = log or (lambda msg: None)
        self._processes = processes or (lambda: [])    # () -> [(pid, file name)]
        self.active = False
        self.mark = None
        self._reset()

    def _reset(self):
        self.names = []
        self.before = set()
        self.matched = set()       # pids that matched by name
        self.gone = set()          # matched pids that have ended
        self.game = None           # the focused program used when no name matched
        self.focus_mode = False
        self.away = False          # something other than Kodi had the foreground
        self.started = 0.0
        self._next = 0.0

    def start(self, mark=None, names=()):
        self._reset()
        self.active = True
        self.mark = mark
        self.names = [n for n in names if n]
        self.before = set(pid for pid, _ in self._processes())
        self.started = self._clock()
        self._log("Game tracking started (names: %s)" % (", ".join(self.names) or "-"))

    def stop(self):
        self.active = False

    def _finish(self, reason):
        self.active = False
        mark = self.mark
        self._log("Game tracking finished: %s" % reason)
        self._on_finish(reason, mark)

    def _adopt_running(self):
        """Follow programs with the game's name that are already running (single-instance apps)."""
        found = False
        for p, exe in self._processes():
            if (p not in self.gone and p != self._kodi_pid and name_matches(exe, self.names)
                    and self._alive(p)):
                self.matched.add(p)
                found = True
                self._log("Following the running instance: process %s (%s)" % (p, exe))
        return found

    def tick(self):
        if not self.active:
            return
        now = self._clock()
        if now < self._next:
            return
        self._next = now + CHECK_EVERY
        elapsed = now - self.started

        pid, is_shell = self._foreground()
        if pid and pid != self._kodi_pid:
            self.away = True

        # 1. name match (also keeps picking up processes that appear later, e.g. launcher -> game)
        if self.game is None and not self.focus_mode and self.names:
            for p, exe in self._processes():
                if (p not in self.before and p not in self.matched and p != self._kodi_pid
                        and name_matches(exe, self.names)):
                    self.matched.add(p)
                    self._log("Name match: process %s (%s)" % (p, exe))
        if self.matched:
            alive = set(p for p in self.matched if self._alive(p))
            self.gone |= self.matched - alive
            self.matched = alive
            if not self.matched:
                # A single-instance app (already running) starts a short-lived copy that hands
                # over to the running one and exits: that exit is not the game closing. Follow
                # any program with the game's name, including one that started before the launch.
                if elapsed < SETTLE or self._adopt_running():
                    return
                self._finish("game closed")
            return

        # 2. the focused program, once the name match had its time
        if self.game is None and not self.focus_mode and elapsed >= MATCH_WAIT:
            new = sorted(set(exe for p, exe in self._processes() if p not in self.before))
            self._log("No name match. Programs started since the launch: %s"
                      % (", ".join(new[:30]) or "-"))
            # Only a program that started after the launch can be the game: one that was already
            # running (a browser, a store client) would never end the playback.
            if (pid and not is_shell and pid != self._kodi_pid and pid not in self.before
                    and self._alive(pid)):
                self.game = pid
                self._log("Tracking the focused process %s" % pid)
            else:
                self.focus_mode = True
                self._log("Nothing to follow - playing until Kodi gets the focus back")
        if self.game is not None:
            if not self._alive(self.game):
                self._finish("game closed")
            return

        # 3. Kodi focus
        if self.focus_mode and self.away and pid == self._kodi_pid:
            self._finish("Kodi has the focus again")
        elif elapsed >= START_TIMEOUT:
            self._finish("no game found")


# ---------------------------------------------------------------- Windows helpers
_QUERY_LIMITED = 0x1000
_SYNCHRONIZE = 0x100000
_STILL_ACTIVE = 259
_ACCESS_DENIED = 5


def process_alive(pid):
    """True while the process exists (an access-denied process is assumed to be running)."""
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(_QUERY_LIMITED, False, int(pid))
        if not handle:
            return k32.GetLastError() == _ACCESS_DENIED
        try:
            code = ctypes.c_ulong(0)
            if not k32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == _STILL_ACTIVE
        finally:
            k32.CloseHandle(handle)
    except Exception:
        return True


def process_created(pid):
    """Creation time of the process as an integer (0 when it cannot be read)."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(_QUERY_LIMITED, False, int(pid))
        if not handle:
            return 0
        try:
            c, e, k, u = (wintypes.FILETIME() for _ in range(4))
            if not k32.GetProcessTimes(handle, ctypes.byref(c), ctypes.byref(e),
                                       ctypes.byref(k), ctypes.byref(u)):
                return 0
            return (c.dwHighDateTime << 32) | c.dwLowDateTime
        finally:
            k32.CloseHandle(handle)
    except Exception:
        return 0


def list_processes():
    """[(pid, exe file name)] of every running process (Windows)."""
    try:
        import ctypes
        from ctypes import wintypes

        class ENTRY(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]
        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        out = []
        try:
            entry = ENTRY()
            entry.dwSize = ctypes.sizeof(ENTRY)
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                out.append((entry.th32ProcessID, entry.szExeFile))
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k32.CloseHandle(snap)
        return out
    except Exception:
        return []


def end_helpers(kodi_pid):
    """End the helper (cmd.exe) that Kodi started for its external player, so Kodi stops
    "playing" right now instead of waiting for the helper to notice the done file."""
    try:
        import ctypes
        from ctypes import wintypes

        class ENTRY(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]
        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        pids = []
        try:
            entry = ENTRY()
            entry.dwSize = ctypes.sizeof(ENTRY)
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if (entry.th32ParentProcessID == kodi_pid
                        and entry.szExeFile.lower() == "cmd.exe"):
                    pids.append(entry.th32ProcessID)
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k32.CloseHandle(snap)
        for pid in pids:
            h = k32.OpenProcess(0x0001, False, pid)      # PROCESS_TERMINATE
            if h:
                k32.TerminateProcess(h, 0)
                k32.CloseHandle(h)
        return len(pids)
    except Exception:
        return 0
