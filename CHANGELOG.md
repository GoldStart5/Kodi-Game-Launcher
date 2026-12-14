# Changelog

## Addon updates since 3.0.0

- **Cinema Themes 1.3.0:** while Kodi "plays" the Game Launcher's `Play.avi` (the game is starting or running), that file no longer counts as "Kodi is playing media"; every other video still does. Nothing else changes: the theme follows the screen and the focus as usual, so after switching back to Kodi mid-game it plays only where it normally would. A "settings changed" notice from Kodi no longer makes it forget the movie's theme; the log names the setting that changed.
- **Game Launcher 2.0.4:** the Kodi patch tab has the option **Keep Kodi playing while the game runs** again (on by default; off: Kodi stops "playing" as soon as the game starts).
- **Cinema Themes 1.2.9:** a settings reload no longer makes it forget the movie or show you are on: the theme is looked up again with the new settings instead of being dropped, so the movie's theme is still playing when you come back from a game. The log now says which setting changed, and every ignored "settings changed" notice is logged too.
- **Game Launcher 2.0.3:** the game is also matched by name when its process name has only 3 letters (for example `re4.exe`).
- **Cinema Themes 1.2.8:** fix: Kodi sends a "settings changed" notice when the Game Launcher's external player starts. Cinema Themes took it for a settings edit, reloaded, and forgot the movie's theme, so the root theme played when you came back from the game. It now reloads only when its own settings actually changed.
- **Cinema Themes 1.2.7:** fix: while the Game Launcher's `Play.avi` is the playing item (the game is starting or running), the theme of the game you pressed Play on keeps playing and no longer jumps to the root theme. Kodi "playing" no longer mutes it; it only fades out while Kodi is not in focus. Any other video or file name behaves as before.
- **Game Launcher 2.0.2:** the game is now found reliably: the running programs are noted before the shortcut starts (a shortcut that points straight at the game's exe created the game process before the old snapshot, so it was never matched). Only programs started after the launch can be taken as the game when nothing matches by name, the log lists them, and Kodi is brought back in front when the game closes (if the minimise/restore settings are on).
- **Game Launcher 2.0.1:** no delay when you close the game with "Minimise Kodi when out of focus" on: Kodi gets the focus back the moment the game's window is gone (it waited 1.5 s before, and looked every 0.5 s, now every 0.2 s).
- **Game Launcher 2.0.0:** new first tab **Kodi patch**, on by default. It patches `playercorefactory.xml` (restart Kodi once) so pressing Play on a `Play.avi` never plays a video: the fanart and logo splash shows with the usual animations and timing, then the game shortcut starts. Kodi keeps showing "playing" while the game runs and stops the moment it closes. The game is followed by process name (shortcut or folder name); if nothing matches within 30 seconds the focused program is followed; if nothing can be followed, Kodi plays until it gets the focus back. There is no grace period.
- **Video Background 1.0.7:** the delays are now exact (about 0.1 s). The library and information screen are noticed within 100 ms by a very light check, and the start delay counts the time Kodi needs to open the video, so the picture shows at the set time.
- **NXE Reborn 2.5.0:** new dark stage floor theme and original Xbox stage floor theme. The icons are now animated while you navigate, and the boxes have better textures.
- **Video Background 1.0.5:** two sliders (0 to 3000 ms): the delay before the video stops and the delay before it starts, for the library and the movie/TV show information screen.
- **Theme & Trailer Grabber 1.0.7:** the video length is now shown in front of each title in the results list (for example `[3:45] Title`), so it is visible in every skin.
- **NXE Reborn 2.4.0:** updated skin files. Version 2.3.9 was removed from the repository (2.3.10 stays).
- **NXE Reborn 2.3.10:** the add-on information now names GoldStart5 as the author of NXE Reborn and credits jurialmunkey as the creator of Arctic Fuse 3, which it is built on (previously the wording could be read as jurialmunkey making the fork).
- **NXE Reborn 2.3.9 (new skin):** Xbox 360 NXE style home screen on top of Arctic Fuse 3 by jurialmunkey. Needs the Jurialmunkey repository for its dependencies. The repository now also publishes add-on screenshots, so they show on the add-on information page.
- **NXE Reborn UI Sounds 1.0.1:** adds a sound for going back.
- **NXE Reborn UI Sounds 1.0.0 (new):** Xbox 360 NXE style navigation, select, context menu, notification and startup sounds. Choose it in Settings > Interface > Sound > UI sounds.
- **Game Launcher 1.7.2:** the "Trigger file name" setting is removed. A game is always started by a file named `Play.avi`, the same name the Games importer creates, so the two add-ons can no longer disagree. If you changed the name before, rename your trigger files to `Play.avi`.
- **Games importer 1.3.2:** "Recently Played" and "Recently Added" now each have their own setting for how many games they show (1 to 200), instead of one shared number.
- **Games importer 1.3.1:** "Recently Played" and "Recently Added" now show exactly the last N games (N is one setting, 1 to 200; the "last days" setting is removed, so a limit of 1 shows only the last game you played). Changing a playlist setting rewrites the playlists automatically, and the update dialog shows the values used.
- **Games importer 1.3.0:** new smart playlists built from what the IGDB scraper stores in your library: `Games - Tag - <tag>` (themes, game modes, perspectives), `Games - Studio - <studio>` (studios with at least 2 games, adjustable) and `Games - Top Rated` (rated 8/10 or more, best first, adjustable). Each can be turned off in the settings. New icon: the Game Launcher controller with a plus badge.
- **PS2 Overlays 2.5.0:** supports the Xperience1080 skin (Kodi 19, 20 and 21 versions): the overlays are drawn inside the skin, above the backdrop and behind the menus and widgets.
- **Games importer 1.2.0:** series playlists. Games with similar names (Tomb Raider, Assassin's Creed, Dark Souls...) are grouped automatically into `Games - Series - <name>` smart playlists. Obvious series are written automatically; doubtful ones are offered unticked in **Series playlists...** and your choices are remembered. Works on any game folder in the library folder, not only ones the add-on created.
- **Games importer 1.1.2:** one-time fix for the library folder: if it was still the old 1.0.0 default (`C:\Games`, now the install folder), it is switched once to `C:\Game Library`, so Update smart playlists and Import use the right folder. A folder you choose yourself afterwards is never changed.
- **Games importer 1.1.1:** the smart playlists now follow the library folder automatically. When you change it in the settings (or after an update), a small background service rewrites the playlists to point at the new folder. The add-on menu and the dialogs now show which library folder is in use.
- **Games importer 1.1.0:** Play.avi and the shortcuts now go in a separate library folder (default `C:\Game Library`, the folder Kodi scans), never next to a game's files. A second setting, the install folder (default `C:\Games`), is only read to find standalone games. Setting both to the same folder still works and sets games up in place.
- **Games importer 1.0.0** added to the repository: finds installed Steam, Epic, GOG, Ubisoft Connect, EA and standalone games and creates a game folder for each (black `Play.avi`, shortcut, local artwork), writes smart playlists (all games, recently played, recently added, by store, by genre, movies without games), adds the games folder as a Kodi source and starts library scans.
- **PS2 Overlays 2.4.1:** the fade in and fade out of the overlays (fixed at 500 ms before) is now a setting in General, from 0 to 1000 ms (0 = no fade).
- **PS2 Overlays 2.4.0:** supports the Arctic Horizon 2 skin: the overlays are drawn inside the skin, behind its widgets and menus, like on Arctic Zephyr Martian.
- **Video Background 1.0.4** added to the repository: an animated looping video behind the Kodi menus, with an option to stop it on the movie and TV show information screen.
- **PS2 Overlays 2.3.4:** updated glossy floor image for the 3D depth layer.
- **Theme & Trailer Grabber 1.0.6:** a title can now have several themes (theme.mp3, theme 1.mp3, ...): add an extra one or replace an existing one.
- **PS2 Overlays 2.3.3:** the sparkles background now has separate opacity settings for the light and haze and for the sparkles themselves. The light sweep overlay was removed.
- **PS2 Overlays 2.3.0:** new 3D depth layer in greys (a glossy curved floor, a pool of light and darker screen edges), and an adaptive colour option that follows the artwork. The floating cubes overlay was removed.
- **PS2 Overlays 2.2.0:** new adaptive colours: the overlays can follow the colours of the focused item's artwork. Needs the optional Pillow module (script.module.pil); without it the fixed colours are used.
- **PS2 Overlays 2.1.8:** the crystal emblem is now a 3D glass crystal with a "Shining light intensity" setting. The waves background has its own colour and opacity settings. The orbiting rings overlay was removed, along with the crystal's shine, zoom and bounce options.
- **PS2 Overlays 2.1.7:** new PS5-style sparkles background and PSP-style waves background (many colours), a crystal emblem with halo glow, shine, zoom and bounce options, and a double light sweep. Supports the Arctic Zephyr Martian skin: the overlays are drawn inside the skin, behind its widgets and menus.
- **Game Launcher 1.7.1:** new options to minimise Kodi after it has been out of focus for a set time (to save GPU while a game runs), and to bring Kodi back when the game closes.
- **Cinema Themes 1.2.5:** the normal fade-in and fade-out can now be set up to 10000 ms. The switch fades stay at 5000 ms at most.
- **Cinema Themes 1.2.4:** root themes now have their own order, loop and random start settings, and every setting has a description.
- **PS2 Overlays 1.1.2:** new light sweep animation with its own on/off switch and settings (colour, opacity, speed, size, position and drift), and an option to make the current hour bar of the clock shine.
- **PS2 Overlays 1.0.2** added to the repository: transparent PlayStation 2 style clock, cubes and rings overlays for the Kodi home screen, each with its own on/off switch and settings.
- **Cinema Themes 1.2.3:** new toggles for the root theme, for the global theme replacing a missing root theme, and for hovering an item to play its own theme.
- **Cinema Themes 1.2.2:** on/off switch for the global theme.
- **Cinema Themes 1.2.1:** going from the global theme to a library theme uses the switch fades.
- **Cinema Themes 1.2.0:** a global theme folder replaces the old fallback root theme settings. It plays outside the library and whenever no other theme applies, with its own order, loop, random start and resume options. If you used the old root theme settings, set up the global theme folder instead.
- **Theme & Trailer Grabber 1.0.5** added to the repository: search YouTube for a movie or show's theme or trailer and download it into the title's folder.
- **Cinema Themes 1.1.1:** a show keeps its theme after you leave its seasons or episodes, until another show is focused.
- **IGDB + SteamGridDB Game Scraper 1.3.1:** new defaults. IGDB artworks and screenshots are now added to the fanart list, with 25 slots reserved for them and a maximum of 50 fanart images.
- **Game Launcher 1.6.3:** faster start of a launch. The splash appears sooner because slow library lookups no longer run before it is on screen.
- **Game Launcher 1.6.1:** new "Splash zoom style" setting (zoom in then out, zoom out then in, or random).
- **Cinema Themes 1.1.0:** separate fades when one theme switches to another, a hovered movie or show plays its own theme when there is no root theme, and a movie keeps its theme after its info dialog closes.
- **Cinema Themes 1.0.4** added to the repository: theme music for movie and show folders, played with mpv.
- **Repository 1.0.1:** new icon, and Cinema Themes is listed.
- **IGDB + SteamGridDB Game Scraper 1.3.0:** new "SteamGridDB fanart size" setting (3840x1240 by default, 1920x620 or both), with IGDB images used when no hero matches. Optionally mix IGDB artworks and screenshots into the fanart list, with reserved slots.
- **Game Launcher 1.5.0:** new "Show splash before launching the game" time (1 to 7 seconds), a "Longest wait for the game to open" timeout, and an option to update "Last played" when a game launches while keeping it unwatched. The fanart zoom setting was removed.

## 3.0.0

- **Playnite and the Playnite Kodi Exporter are no longer needed.** Metadata and artwork now come from the IGDB + SteamGridDB Game Scraper.
- AutoHotkey and the MPV player rule are no longer needed. The Game Launcher service handles everything inside Kodi.
- Both addons are now installed and updated through the Kodi Game Launcher Repository.
- Guides rewritten for the new setup.

Included addons:

- IGDB + SteamGridDB Game Scraper 1.2.1
- Game Launcher 1.2.0
- Kodi Game Launcher Repository 1.0.0
