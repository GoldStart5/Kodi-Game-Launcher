"""Runs when "Apply image settings" or "Remove image settings" is pressed.

Edits advancedsettings.xml once and exits; nothing stays running.
"""
import sys

import xbmc
import xbmcgui
import xbmcvfs

from lib.gamescraper import advanced

ADDON_ID = 'metadata.games.igdb'
XML_PATH = 'special://profile/advancedsettings.xml'


def main(action):
    path = xbmcvfs.translatePath(XML_PATH)
    icon = xbmcgui.NOTIFICATION_INFO
    try:
        if action == 'apply':
            message = ('Image settings added. Restart Kodi.' if advanced.enable(path)
                       else 'Image settings are already there.')
        elif action == 'remove':
            message = ('Image settings removed. Restart Kodi.' if advanced.disable(path)
                       else 'There are no image settings to remove.')
        else:
            return
    except advanced.AdvancedSettingsError as exc:
        icon = xbmcgui.NOTIFICATION_WARNING
        message = '%s. The file was left as it was.' % exc
    xbmc.log('[%s] %s' % (ADDON_ID, message), xbmc.LOGINFO)
    xbmcgui.Dialog().notification('IGDB + SteamGridDB scraper', message, icon, 8000)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '')
