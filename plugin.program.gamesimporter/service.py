# -*- coding: utf-8 -*-
"""Background service: when the library folder changes, rewrite the smart playlists to match."""
import traceback

import xbmc
import xbmcgui

from resources.lib import sync, util


def run_sync(notify):
    try:
        if sync.refresh_if_needed() and notify:
            xbmcgui.Dialog().notification(
                util.ADDON_NAME, 'Smart playlists updated.',
                xbmcgui.NOTIFICATION_INFO, 4000)
    except Exception:
        util.log(traceback.format_exc(), xbmc.LOGERROR)


class SettingsMonitor(xbmc.Monitor):
    def onSettingsChanged(self):
        run_sync(True)


if __name__ == '__main__':
    monitor = SettingsMonitor()
    if not monitor.waitForAbort(15):  # let Kodi finish starting first
        try:
            util.migrate_library_setting()
        except Exception:
            util.log(traceback.format_exc(), xbmc.LOGERROR)
        run_sync(False)
    monitor.waitForAbort()  # sleep until Kodi closes; settings changes still arrive
