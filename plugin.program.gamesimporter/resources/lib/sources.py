# -*- coding: utf-8 -*-
"""Add the games folder to Kodi's video sources and trigger library scans."""
import json
import os
import shutil
import xml.etree.ElementTree as ET

from . import util


def sources_file():
    return util.translate('special://profile/sources.xml')


def _same(a, b):
    def n(p):
        return (p or '').replace('/', '\\').rstrip('\\').casefold()
    return n(a) == n(b)


def has_source(root, path=None):
    path = path or sources_file()
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError):
        return False
    return any(_same(p.text or '', root) for p in tree.getroot().findall('./video/source/path'))


def add_source(root, name='Games', path=None):
    """Add `root` as a video source in sources.xml. Returns 'added', 'exists' or raises OSError.
    Kodi only reads the file at start-up, so it has to be restarted afterwards."""
    path = path or sources_file()
    if has_source(root, path):
        return 'exists'
    if os.path.isfile(path):
        try:
            tree = ET.parse(path)
            top = tree.getroot()
        except ET.ParseError as exc:
            raise OSError('sources.xml is not valid XML: %s' % exc)
        backup = path + '.gamesimporter.bak'
        if not os.path.exists(backup):
            shutil.copyfile(path, backup)
    else:
        top = ET.Element('sources')
        tree = ET.ElementTree(top)
    video = top.find('video')
    if video is None:
        video = ET.SubElement(top, 'video')
    if video.find('default') is None:
        ET.SubElement(video, 'default', {'pathversion': '1'})
    taken = {(s.findtext('name') or '') for s in video.findall('source')}
    label, i = name, 2
    while label in taken:
        label, i = '%s %d' % (name, i), i + 1
    src = ET.SubElement(video, 'source')
    ET.SubElement(src, 'name').text = label
    p = ET.SubElement(src, 'path', {'pathversion': '1'})
    p.text = os.path.normpath(root).rstrip('\\/') + '\\'
    ET.SubElement(src, 'allowsharing').text = 'true'
    try:
        ET.indent(tree, space='    ')
    except AttributeError:
        pass
    tmp = path + '.tmp'
    tree.write(tmp, encoding='utf-8', xml_declaration=True)
    os.replace(tmp, path)
    return 'added'


def scan_library(root):
    """Ask Kodi to scan the games folder for new games."""
    import xbmc
    req = {'jsonrpc': '2.0', 'id': 1, 'method': 'VideoLibrary.Scan',
           'params': {'directory': os.path.normpath(root).rstrip('\\/') + '\\', 'showdialogs': True}}
    try:
        res = json.loads(xbmc.executeJSONRPC(json.dumps(req)))
    except (ValueError, TypeError):
        return False
    return res.get('result') == 'OK'
