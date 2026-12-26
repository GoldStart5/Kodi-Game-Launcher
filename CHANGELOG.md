# Changelog

## Addon updates since 3.0.0

- **NXE Reborn UI Sounds 1.1.3:** new select sound, sounds for leaving the home screen, opening other main sections and opening popup dialogs. The separate Settings opening sound is removed.
- **NXE Reborn 2.8.4:** new **Icon colour** option that tints the box icons with a bright shade of the box colour, with an **Icon colour intensity** setting. The glass icon look no longer adds colour.
- **Theme & Trailer Grabber 1.1.2:** settings are reorganised, with short names and info texts. Fixes the right-click menu and the resolution list sharing a text.
- **Video Background 1.0.9:** settings are reorganised, with short names. Settings that have no effect are greyed out.
- **Games importer 1.3.4:** new **Auto update** switch for the smart playlists. Settings are reorganised, with short names and the explanation in each setting's info text.
- **Cinema Themes 1.3.4:** the root theme settings are greyed out when root themes are off, and the global volume is greyed out when the global theme is off.
- **IGDB + SteamGridDB Game Scraper 1.3.5:** **Apply** and **Remove** buttons under **Full-resolution images** replace the **Full-resolution art** switch, so nothing runs in the background. Settings are grouped and have short names, with the explanation in each setting's info text.
- **NXE Reborn 2.8.3** and **Theme & Trailer Grabber 1.1.1:** add-on fanart removed.
- **PS2 Overlays** is no longer offered by the repository.
- **Game Launcher 2.1.0:** the screen turns black as soon as Play is pressed, so the library no longer shows before the splash. Kodi's external player is now stopped behind the splash, which hides the freeze while Kodi reopens audio.
- **Cinema Themes 1.3.3:** shorter setting and option names; the explanations stay in each setting's info text.
- **Cinema Themes 1.3.2:** separate volume sliders for movie (and TV show), root and global themes, each starting at your previous volume. Settings are reorganised into General, Movie themes, Root themes, Global theme, and Fades and pausing.
- **NXE UI Sounds 1.1.2:** new sounds for notifications and for entering Settings.
- **Game Launcher 2.0.9:** games now start without the 4.5-second wait: Kodi's external player is stopped as soon as it hands over `Play.avi`. The **Keep Kodi playing** setting and process tracking are removed. Settings have short names, with the explanation in each setting's info text.
- **NXE Companion 1.0.7:** fixes Kodi freezing on exit. The background thread that picks the raindrop ripple colour is now stopped when Kodi closes.
- **NXE UI Sounds 1.1.1:** new sounds for returning to the home screen and for entering Settings, plus updated select and context menu sounds.
- **NXE Reborn 2.8.2:** reflection and edge-shadow fixes on the library and home views (new `NxeNoReflLib` rule and updated reflection images).
- **NXE UI Sounds 1.1.0:** new sounds for the info dialog (open/close) and the library (open), plus updated back, context menu and startup sounds.
- **Theme & Trailer Grabber 1.1.0:** "Preview" is now called "Play". The resolution settings show plain numbers (pixels). New setting Play resolution lets you play a trailer at one quality and download it at another.
- **NXE Companion 1.0.5 (new add-on):** small background service for NXE Reborn. It picks an adaptive colour for the raindrop ripples from the focused artwork or the wallpaper, tells the skin when Kodi is not the foreground window so the raindrops stop drawing, and remembers the floor setting of each library page. It does nothing when another skin is active. The Pillow add-on is a required dependency, so it is installed automatically.
- **New icons for all add-ons:** Cinema Themes 1.3.1, Game Launcher 2.0.7, Video Background 1.0.8, Theme & Trailer Grabber 1.0.8, Games Importer 1.3.3, IGDB + SteamGridDB Game Scraper 1.3.2, NXE Reborn 2.8.1, NXE Icons 1.0.2, NXE UI Sounds 1.0.2 and NXE Companion 1.0.6. These versions only change the icon.
- **NXE Reborn 2.8.0:** brought up to date with the newer Arctic Fuse 3 base: new tall widgets, arrows for the home sub-menu, gradient options, regional date and time layouts, new and updated dialogs, optimised textures, and new Polish and Ukrainian translations. Needs Skin Variables 2.3.23 and Arctic Splash 1.2.0 (installed automatically). NXE Icons 1.0.1 stays a required dependency. Keeps all 2.7.0 changes.
- **NXE Icons 1.0.1:** the icon pack is optimised and about 30% smaller, and the Kodi icon set gains a Kodi icon.
- **NXE Reborn 2.7.0:** new setting **Icon source** (NXE icons or the skin's own icons). The icon selector now browses the NXE Icons pack with its icon sets. NXE Icons is a required dependency, so it is installed automatically together with the skin. Keeps all 2.6.8 changes.
- **NXE Icons 1.0.0 (new add-on):** icon pack for NXE Reborn: the Arctic Fuse NXE icon set (same names as the skin's own icons) plus Kodi, More, NXE and Streaming icon sets. Pick the icon source in the skin settings, then choose icons from the skin's icon selector.
- **NXE Reborn 2.6.8:** new setting **Settings wallpaper brightness**: darkens the wallpaper in Settings and the windows launched from it (100% is the original wallpaper, default 50%, each click lowers it by 10%). Keeps all 2.6.7 changes.
- **NXE Reborn 2.6.7:** the "dark floor" option is replaced by **Stage floor colour**: tint the stage floor with your own colour using the colour picker (off by default, the floor keeps its normal or Xbox look; Box colour stays separate). The haze under the floor can now follow the floor colour, new floor and reflection textures, and the info dialogs get their own icon reflection and shadow colour. Keeps all 2.6.6 changes.
- **NXE Reborn 2.6.6:** the NXE look settings are now organised into groups (Home screen, Stage floor, Floor ripple rings, Raindrop ripples, Libraries and backgrounds), with a new **Profile picture on Home** option. New glass box and glass icon textures and a ripple pulse texture, updated ring and haze textures, and fixes and tweaks to Home and the background. The reflections under the boxes now follow the **box brightness** setting. Keeps all 2.6.2 changes.
- **NXE Reborn 2.6.2:** new settings **Floor ripple rings** (three thin white rings that ripple outwards across the floor on Home, off by default) and **Ring position** (under the focused box or under the profile picture). Softer, bigger shadows behind the boxes, a re-spaced box row on Home and updated dialogs and windows. NXE Companion is now a dependency, so it is installed automatically together with the skin. Keeps all 2.6.0 changes.
- **NXE Reborn 2.6.0:** a lot of bug fixes. New setting **Shadow intensity behind boxes** (Low, Medium or High). Fixes to the box colour picker and to the home background and box layout. It also keeps the 2.5.1 changes: updated default home menu shortcuts, the dimming layer while a video plays and the list focus animation. Version 2.5.1 was removed from the repository (2.5.0 stays).
- **Cinema Themes 1.3.0:** while Kodi "plays" the Game Launcher's `Play.avi` (the game is starting or running), that file no longer counts as "Kodi is playing media"; every other video still does. Nothing else changes: the theme follows the screen and the focus as usual, so after switching back to Kodi mid-game it plays only where it normally would. A "settings changed" notice from Kodi no longer makes it forget the movie's theme; the log names the setting that changed.
- **Game Launcher 2.0.6:** fixed "Keep Kodi playing" ending at once for apps that are already running (such as VacuumTube): the short-lived copy that hands over to the running app is no longer taken for the game closing, and the running instance is followed instead. Also fixed the game being launched twice when the splash is off.
- **Game Launcher 2.0.5:** fixed Kodi jumping back in front of the game when you press Back on the splash while "Keep Kodi playing" is off (the game now starts only after Kodi has finished with its helper player, behind a black screen). The settings are reorganised into four tabs: Play button (Kodi patch), Launching, Splash screen and Focus and GPU saving. The "Launch the game" option (immediately or after the intro video) is hidden for now and always set to immediately.
- **Game Launcher 2.0.4:** the Kodi patch tab has the option **Keep Kodi playing while the game runs** again (on by default; off: Kodi stops "playing" as soon as the game starts). Also in this release: when you close the game Kodi comes back in front at once (no delay); the game is found reliably by name, including 3-letter process names such as `re4.exe`, because the running programs are noted before the shortcut starts.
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
