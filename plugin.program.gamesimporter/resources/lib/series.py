# -*- coding: utf-8 -*-
"""Group games that belong to the same series, by name.

How a title is read
  1. Clean it: no (tm)/(R), no edition words ("Remastered", "Game of the Year"...).
  2. "Base" = the part before ':' or ' - ', without a trailing sequel marker (2, III, Part 2,
     2016...). "The Witcher 3: Wild Hunt" -> base "the witcher".
  3. "Full" = the whole cleaned title as words.

How a series is found
  A series is a phrase of words shared by at least `min_games` titles, anywhere in the
  title ("Tomb Raider" is in "Rise of the Tomb Raider" and "Shadow of the Tomb Raider").
  Phrases that start or end in filler words ("Shadow of the") are thrown away, which is
  what keeps "Shadow of the Colossus" out of the Tomb Raider series. A single word only
  counts when one game is exactly that word ("Hades" + "Hades II"). Of nested phrases the
  longest one wins.

Confidence
  confident: every game starts with the phrase, or ends with it (2+ words), or one game
             is exactly the phrase. These playlists are written automatically.
  check:     the phrase sits in the middle of some titles. Written only after you tick it
             in the review dialog.
"""
import json
import os
import re
import unicodedata

from . import titles

ARTICLES = {'the', 'a', 'an'}
STOP = ARTICLES | {'of', 'and', 'in', 'on', 'at', 'to', 'for', 'with', 'vs', 'from', 'by', 'or', 'is'}
GENERIC = STOP | {'edition', 'game', 'games', 'pc', 'windows', 'online', 'collection', 'bundle', 'pack', 'demo'}
MAX_MEMBERS = 60
# Common opening words that say nothing about a series (offered only as 'check' otherwise).
GENERIC_FIRST = {'super', 'ultra', 'total', 'grand', 'little', 'hyper', 'great', 'tiny', 'night', 'space',
                 'world', 'blood', 'death', 'dragon', 'dragons', 'battle', 'island', 'tales', 'legend',
                 'legends', 'ghost', 'shadow', 'shadows', 'power', 'rogue', 'monster', 'monsters'}

_EDITION = re.compile(
    r"\b(game of the year|goty|director'?s cut|collector'?s edition|(definitive|deluxe|ultimate|complete|"
    r"enhanced|anniversary|special|gold|digital|standard|legendary|premium|steam)\s+edition|remastered|"
    r"remaster|remake|redux|hd|trilogy|edition)\b", re.I)
_TRAILING_WORDS = {'definitive', 'deluxe', 'ultimate', 'complete', 'enhanced', 'anniversary', 'gold',
                   'digital', 'standard', 'special', 'legendary', 'premium'}
_ROMAN = re.compile(r'^(i{1,3}|iv|vi{0,3}|ix|xi{0,3}|xiv|xv|xvi{0,3}|xix|xx)$')
_SEQUEL = re.compile(r'^(\d{1,2}|(19|20)\d\d|2k\d\d)$')
_PART_WORDS = {'part', 'chapter', 'episode', 'vol', 'volume', 'season', 'book'}
_TOKEN = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def _key(word):
    word = unicodedata.normalize('NFKD', word)
    word = ''.join(c for c in word if not unicodedata.combining(c))
    return word.replace("'", '').replace('’', '').casefold()


def _is_sequel(word):
    return bool(_SEQUEL.match(word) or _ROMAN.match(word))


class _Game(object):
    """A parsed title. The title is cut at ':' and ' - ' into parts; phrases never span a cut."""

    def __init__(self, idx, title, folder):
        self.idx, self.title, self.folder = idx, title, folder
        text = re.sub(r'\s+', ' ', _EDITION.sub(' ', titles.clean_title(title))).strip()
        self.segs = []  # [(part text, [(key, start, end)])]
        for part in re.split(r'\s*:\s*|\s+[-\u2013\u2014]\s+', text):
            toks = [(_key(m.group()), m.start(), m.end()) for m in _TOKEN.finditer(part)]
            if toks:
                self.segs.append((part, toks))
        if not self.segs:
            self.segs = [(title, [(_key(title) or 'x', 0, len(title))])]
        last = self.segs[-1][1]
        while len(last) > 1 and last[-1][0] in _TRAILING_WORDS:
            last.pop()
        self.full = [t[0] for _, toks in self.segs for t in toks]
        base = [t[0] for t in self.segs[0][1]]
        while len(base) > 1 and (_is_sequel(base[-1]) or base[-1] in _PART_WORDS):
            base.pop()
        self.base = base

    def text(self, seg, start, n):
        """The original spelling of n words of a part, starting at word `start`."""
        part, toks = self.segs[seg]
        if start == 1 and seg == 0 and toks[0][0] in ARTICLES:
            start, n = 0, n + 1
        return part[toks[start][1]:toks[start + n - 1][2]], start == 0 and seg == 0


def _core(words):
    """Phrase without a leading article ('the witcher' -> ('witcher',))."""
    words = tuple(words)
    return words[1:] if len(words) > 1 and words[0] in ARTICLES else words


def _valid_phrase(core):
    if not core or core[0] in STOP or core[-1] in STOP:
        return False
    if len(core) > 1 and (_is_sequel(core[-1]) or core[-1] in _PART_WORDS):
        return False  # "resident evil 4" is one entry, not a series
    return not all(w in GENERIC for w in core)


class Series(object):
    def __init__(self, name, key, confident, members, manual=False):
        self.name = name
        self.key = key
        self.confident = confident
        self.members = members  # [(title, folder)]
        self.manual = manual

    def __repr__(self):
        return 'Series(%r, %s, %s)' % (self.name, 'ok' if self.confident else 'check',
                                       [t for t, _ in self.members])


def detect(entries, min_games=2):
    """entries: [(title, folder)]. Returns [Series] (not yet filtered by the user's choices)."""
    min_games = max(2, int(min_games))
    games = [_Game(i, t, f) for i, (t, f) in enumerate(entries)]
    base_cores = {}
    for g in games:
        base_cores.setdefault(_core(g.base), set()).add(g.idx)

    found = {}  # core -> {game idx: (segment, start, length)}
    for g in games:
        for si, (_, toks) in enumerate(g.segs):
            words = [t[0] for t in toks]
            for n in range(2, min(6, len(words)) + 1):
                for st in range(0, len(words) - n + 1):
                    gram = words[st:st + n]
                    if st > 0 and gram[0] in ARTICLES:
                        continue
                    core = _core(gram)
                    if len(core) >= 2 and _valid_phrase(core):
                        found.setdefault(core, {}).setdefault(g.idx, (si, st, n))

    cands = []
    for core, members in found.items():
        if min_games <= len(members) <= MAX_MEMBERS:
            cands.append((core, set(members)))
    # One word: confident when a game is exactly that word ("Hades", "Hades II"); the series
    # is then every title that starts with it ("Portal Reloaded" joins "Portal").
    # Otherwise a longer first word shared by titles is offered as "check" ("Pokemon ...").
    weak = set()
    firsts = {}
    for g in games:
        firsts.setdefault(_core(g.full)[:1], set()).add(g.idx)
    for core, starts_with in firsts.items():
        if len(core) != 1 or not _valid_phrase(core) or len(core[0]) < 3:
            continue
        own = base_cores.get(core, set())
        if own:
            members = set(own) | starts_with
        elif len(core[0]) >= 5 and core[0] not in GENERIC_FIRST:
            members = set(starts_with)
            weak.add(core)
        else:
            continue
        if min_games <= len(members) <= MAX_MEMBERS:
            cands.append((core, members))

    cands.sort(key=lambda c: (-len(c[0]), -len(c[1]), c[0]))
    kept = []
    for core, members in cands:
        if any(_contains(k, core) and kmem >= members for k, kmem in kept):
            continue
        kept.append((core, members))

    out = []
    for core, members in sorted(kept, key=lambda c: c[0]):
        gl = [games[i] for i in sorted(members)]
        own = any(_core(g.base) == core for g in gl)
        starts = all(_core(g.full)[:len(core)] == core for g in gl)
        ends = len(core) >= 2 and all(_core(g.full)[-len(core):] == core for g in gl)
        confident = (own or starts or ends) and core not in weak
        out.append(Series(_display(core, gl, found.get(core)), ' '.join(core), confident,
                          [(g.title, g.folder) for g in gl]))
    return out


def _contains(longer, shorter):
    n = len(shorter)
    return any(longer[i:i + n] == shorter for i in range(len(longer) - n + 1))


def _display(core, games, where=None):
    """Name the series with the original spelling ("Assassin's Creed", "Half-Life")."""
    n = len(core)
    names = []
    for g in sorted(games, key=lambda g: len(g.full)):
        for si, (_, toks) in enumerate(g.segs):
            words = [t[0] for t in toks]
            for st in range(len(words) - n + 1):
                if tuple(words[st:st + n]) == core:
                    names.append(g.text(si, st, n))
    if not names:
        return ' '.join(core).title()
    names.sort(key=lambda t: (not t[1], t[0].isupper() and len(t[0]) > 3, t[0].isascii()))
    return names[0][0]


# ------------------------------------------------------------------ user choices
def overrides_path():
    from . import util
    return os.path.join(util.profile_dir(), 'series.json')


def load_overrides(path=None):
    path = path or overrides_path()
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    for k in ('accepted', 'rejected'):
        if not isinstance(data.get(k), list):
            data[k] = []
    for k in ('include', 'exclude'):
        if not isinstance(data.get(k), dict):
            data[k] = {}
    return data


def save_overrides(data, path=None):
    path = path or overrides_path()
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def _match(entry, names):
    wanted = {_norm(n) for n in names if isinstance(n, str)}
    return _norm(entry[0]) in wanted or _norm(os.path.basename(entry[1])) in wanted


def _norm(text):
    return titles.normalize(titles.clean_title(text))


def build(entries, overrides=None, min_games=2):
    """Detected series after the user's "exclude" and "include" rules. Every series still
    carries `confident`; see selected() for what actually gets a playlist."""
    overrides = overrides or {'include': {}, 'exclude': {}}
    series = detect(entries, min_games)
    exclude = overrides.get('exclude', {})
    result = []
    for s in series:
        banned = []
        for k, v in exclude.items():
            if isinstance(v, list) and _norm(k) in (_norm(s.name), _norm(s.key)):
                banned.extend(v)
        if banned:
            s.members = [m for m in s.members if not _match(m, banned)]
        if len(s.members) >= max(2, int(min_games)):
            result.append(s)
    by_key = {_norm(s.name): s for s in result}
    for name, wanted in overrides.get('include', {}).items():
        if not isinstance(wanted, list):
            continue
        members = [e for e in entries if _match(e, wanted)]
        if len(members) < 2:
            continue
        existing = by_key.get(_norm(name))
        if existing:
            have = {m[1] for m in existing.members}
            existing.members += [m for m in members if m[1] not in have]
            existing.confident = True
        else:
            s = Series(name, 'manual:' + _norm(name), True, members, manual=True)
            result.append(s)
            by_key[_norm(name)] = s
    return sorted(result, key=lambda s: s.name.casefold())


def selected(series, overrides=None):
    """The series that get a playlist: confident ones unless rejected, plus 'check' ones the
    user accepted."""
    overrides = overrides or {}
    accepted, rejected = set(overrides.get('accepted', [])), set(overrides.get('rejected', []))
    return [s for s in series if (s.confident and s.key not in rejected) or s.key in accepted]


def remember_choice(overrides, series, chosen_keys):
    """Store what the user ticked in the review dialog."""
    accepted, rejected = set(overrides['accepted']), set(overrides['rejected'])
    chosen = set(chosen_keys)
    for s in series:
        if s.key in chosen:
            rejected.discard(s.key)
            if not s.confident:
                accepted.add(s.key)
        else:
            accepted.discard(s.key)
            if s.confident:
                rejected.add(s.key)
    overrides['accepted'], overrides['rejected'] = sorted(accepted), sorted(rejected)
    return overrides
