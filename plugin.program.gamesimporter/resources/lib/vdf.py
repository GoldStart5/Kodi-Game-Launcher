# -*- coding: utf-8 -*-
"""Tiny reader for Valve KeyValues files (Steam's appmanifest_*.acf and libraryfolders.vdf)."""
import re

_TOKEN = re.compile(r'\s+|//[^\n]*|"(?:\\.|[^"\\])*"|[{}]|[^\s{}"]+')


def read_vdf(path):
    """Return the file as nested dicts (keys lower-cased), or {} if it cannot be read."""
    root = {}
    stack = [root]
    key = None
    try:
        with open(path, 'r', encoding='utf-8-sig') as f:
            text = f.read()
    except (OSError, UnicodeError):
        return {}
    pos = 0
    for m in _TOKEN.finditer(text):
        if m.start() != pos:
            return {}
        pos = m.end()
        tok = m.group()
        if tok.isspace() or tok.startswith('//'):
            continue
        if tok == '}':
            if key is not None or len(stack) == 1:
                return {}
            stack.pop()
        elif tok == '{':
            if key is None:
                return {}
            child = {}
            stack[-1][key] = child
            stack.append(child)
            key = None
        else:
            if tok.startswith('"'):
                tok = re.sub(r'\\([\\"])', r'\1', tok[1:-1])
            if key is None:
                key = tok.casefold()
            else:
                stack[-1][key] = tok
                key = None
    return root if pos == len(text) and len(stack) == 1 and key is None else {}
