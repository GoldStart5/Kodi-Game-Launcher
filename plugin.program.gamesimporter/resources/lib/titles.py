# -*- coding: utf-8 -*-
"""Clean game titles and turn them into safe Windows folder names."""
import re

_RESERVED = {'con', 'prn', 'aux', 'nul'} | {'com%d' % i for i in range(1, 10)} | {'lpt%d' % i for i in range(1, 10)}
_TRADEMARK = re.compile('[™®©]')
_PLATFORM_TAG = re.compile(r'\s*[\(\[]\s*(windows|pc|win64|win32)\s*[\)\]]\s*$', re.I)


def clean_title(title):
    """Remove trademark signs and trailing '(Windows)'-style tags, collapse spaces."""
    title = _TRADEMARK.sub('', title or '')
    title = _PLATFORM_TAG.sub('', title)
    return re.sub(r'\s+', ' ', title).strip()


def folder_name(title):
    """A folder name Windows accepts, close to the title ('Witcher 3: Wild Hunt' ->
    'Witcher 3 - Wild Hunt')."""
    name = clean_title(title)
    name = name.replace(':', ' -').replace('/', '-').replace('\\', '-').replace('"', "'")
    name = re.sub(r'[<>|?*\x00-\x1f]', '', name)
    name = re.sub(r'\s+', ' ', name).strip().rstrip('. ').strip()
    name = name[:100].rstrip('. ')
    if not name:
        return 'Game'
    if name.split('.')[0].lower() in _RESERVED:
        name += '_'
    return name


def normalize(text):
    return ''.join(ch for ch in (text or '').casefold() if ch.isalnum())
