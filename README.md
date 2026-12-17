# MuxCine

![Version](https://shields.io)
![Platform](https://shields.io)
![Python](https://shields.io)

**MuxCine** is a native SDL2 media center, TMDB metadata scraper, and Live TV EPG viewer built in Python for the Anbernic RG40XX running muOS.

---

## Screenshots

| Home Screen | Live TV Guide |
| :---: | :---: |
| ![Home Screen](screenshots/home_grid.png) | ![Live TV Guide](screenshots/live_tv.png) |

| Movies Grid | Movie Details |
| :---: | :---: |
| ![Movies Grid](screenshots/movies.png) | ![Movie Details](screenshots/movies_detail.png) |

| TV Shows Grid | Seasons View |
| :---: | :---: |
| ![TV Shows Grid](screenshots/tv_shows.png) | ![Seasons View](screenshots/tv_show_seasons.png) |

| Episode Selector | Episode Details |
| :---: | :---: |
| ![Episode Selector](screenshots/tv_show_episode_selector.png) | ![Episode Details](screenshots/tv_show_episode_details.png) |

| Custom Folders | Custom Folders (List View) |
| :---: | :---: |
| ![Custom Folders](screenshots/custom_folders.png) | ![Custom Folders List View](screenshots/custom_folders_list_view.png) |

---

## Features

* **Media Library & Grid Views:** Browse Movies, Shows, Cartoons, Anime, and custom video folders with a 5×2 portrait poster grid (`2:3` aspect ratio) and a 3×3 landscape episode thumbnail grid (`16:9` / `4:3` aspect ratio).
* **TMDB Metadata & Clearlogos:** Automatically scrapes posters, episode stills, transparent show clearlogos (with automatic transparent border trimming), synopses, air dates, directors, and runtimes in multiple languages.
* **Live TV & Multi-Guide EPG:** Combines multiple local `.xml` XMLTV files and remote EPG URLs into a unified channel guide with `mpv` playlist channel surfing.
* **Resume & Watch Tracking:** Integrates directly with `mpv` watch-later positions, showing in-progress and watched badges plus optional folder auto-play.
* **Custom MPV Button Mapping:** Apply or restore custom muOS `mpv` gamepad controls directly from the Settings menu.

---

## Installation

1. Download or clone this repository and copy the `MuxCine` folder to your SD card under `/mnt/mmc/MUOS/application/` (or `/mnt/sdcard/MUOS/application/`).
2. Create a plain text file at `MuxCine/configs/tmdb_key.txt` and paste your **TMDB API Key** (v3 API Key or v4 Read Access Token) on the first line.
3. Organize your video files inside `/mnt/mmc/ROMS/Videos/` or `/mnt/sdcard/ROMS/Videos/` (see **Folder Hierarchy** below).
4. On your Anbernic RG40XX, open **Applications** in muOS and launch **MuxCine**.
5. Press **[X]** (or press **[START]** → **Open Scrape Manager**) to select your scrapable folders, choose your preferred language, and press **[START]** to download metadata and artwork.

---

## Folder Hierarchy

MuxCine automatically scans `/mnt/mmc/ROMS/Videos` and `/mnt/sdcard/ROMS/Videos`. Folders named `Movies`, `Shows`, `Cartoons`, `Anime`, `Documentaries`, `Peliculas`, `Programas`, or `Comicas` are treated as scrapable TMDB libraries, while any other folder is displayed as a standard media browser.

```text
/mnt/mmc/ (or /mnt/sdcard/)
├── MUOS/
│   └── application/
│       └── MuxCine/
│           ├── mux_launch.sh
│           ├── main.py
│           ├── config.json              # Auto-generated settings
│           ├── library.json             # Auto-generated scraped metadata
│           ├── cache/                   # Cached posters, stills & clearlogos
│           ├── configs/
│           │   ├── tmdb_key.txt         # Your TMDB API key
│           │   └── mpv_buttons/         # Custom muOS MPV control configs
│           └── images/
│               ├── posters/             # Default folder for custom 2:3 folder covers
│               └── system/
│                   └── splash.jpg
└── ROMS/
    └── Videos/
        ├── Movies/
        │   ├── Movie Title (1999).mkv
        │   └── Another Movie (2004)/
        │       └── Another Movie (2004).mp4
        ├── Shows/                       # Also works for Cartoons, Anime, Programas, Comicas
        │   └── Show Name (1997)/
        │       ├── Season 01/
        │       │   ├── Show Name - S01E01.mkv
        │       │   └── Show Name - S01E02.mkv
        │       └── Season 02/
        │           └── Show Name - S02E01.mkv
        ├── LiveTV/
        │   ├── Channel 4.m3u            # Stream URL inside .m3u/.m3u8
        │   ├── Music Videos.m3u
        │   ├── xmltv.xml                # Local XMLTV guide(s)
        │   └── epg.xml                  # Additional XMLTV guide (auto-merged)
        └── Personal Videos/             # Non-scrapable folder (list view)
            └── clip.mp4
```

---

## Button Mappings

### MuxCine Navigation Controls

| Button / Input | Action |
| :--- | :--- |
| **D-Pad** | Navigate grids, lists, and menus |
| **Left Analog Stick (Up/Down)** | Scroll long descriptions on the Media Details screen |
| **L3 (Left Stick Click)** | Save a PNG screenshot to `MuxCine/screenshots/` |
| **A** | Open folder / View details / Play video / Confirm |
| **B** | Back / Cancel |
| **X** | Open Scrape Manager (from Home or scrapable folders) |
| **Y** | Set custom folder poster (from Home or non-scrapable folders) |
| **L1 / L2** | Scroll synopsis up (Media Details) |
| **R1 / R2** | Scroll synopsis down (Media Details) |
| **SELECT** | Clear metadata for selected item (in scrapable folders) or clean unused cache (in Scrape Manager) |
| **START** | Open Options / Settings menu (or start scraping inside Scrape Manager) |

### Custom MPV Playback Controls
*(Optional — enable via **START → Settings → Apply MPV Button Mapping** on the Home screen; backs up your original muOS MPV settings automatically.)*

| Button | MPV Action |
| :--- | :--- |
| **START** | Play / Pause |
| **B** | Exit video back to MuxCine |
| **A** | Show filename & timestamp OSD |
| **D-Pad Left / Right** | Rewind / Forward 30 seconds |
| **L2 / R2** | Rewind / Forward 5 minutes (or Previous / Next channel in Live TV) |
| **L1 / R1** | Previous / Next chapter |
| **L3** | Squeeze horizontally to 4:3 (fixes 4:3 videos stretched as 16:9) |
| **D-Pad Up / Down** | Increase / Decrease volume |
| **SELECT** | Cycle available subtitle tracks |
| **Y** | Toggle subtitles On / Off |
| **X** | Toggle Fullscreen / Widescreen zoom (Panscan) |

---

## Changelog

### v1.2.0
* **True Aspect-Ratio 5×2 & 3×3 Grids:** Updated portrait poster cards to a 5×2 grid (`2:3` aspect ratio) and landscape episode thumbnails to true `16:9` / `4:3` aspect ratios so artwork never squishes vertically.
* **4:3 Screenshot Support on Media Details:** Episode screenshots dynamically scale to fill the full left-column width in their native `4:3` or `16:9` aspect ratio.
* **Transparent PNG Clearlogo Trimming:** Automatically crop empty transparent borders around downloaded TMDB clearlogos so logos fill the right column cleanly.
* **Scraping Progress Bar & Breadcrumbs:** Added a live percentage progress bar (`0%–100%`), active scrape language display, and `Show > Season > Episode` file breadcrumbs during scraping.
* **Stop Scraping Button:** Added an interactive **Stop Scraping** button (`[A]` / `[B]` / `[START]`) to cancel scraping early while saving all progress scraped so far.
* **Scrape Language Legend:** Added an explanatory legend under the Scrape Language selector in the Scrape Manager.
* **Multi-Guide EPG Merging:** Automatically load and merge all `.xml` files and `.txt`/`.url` links in the `LiveTV` folder into a single unified TV guide.
* **Default Posters Directory & Screenshot Capture:** Set the Poster Picker to open directly in `images/posters/` and mapped `L3` to save `640×480` PNG screenshots.

### v1.1.0
* **TMDB Show Clearlogos:** Scraped transparent `.png` show logos prioritized by language and preserved them during unused cache cleanup.
* **Expanded Episode Details:** Added full formatted Air Date, Director, Runtime, and two-digit Season/Episode labels (`Season 01, Episode 01`).
* **Redesigned Media Details Screen:** Added a two-column episode layout with stacked playback buttons on the left and clearlogo, gold episode title, metadata, and synopsis on the right; expanded movie posters to full height with full-column-width buttons.
* **Left Analog Stick Scrolling:** Added smooth hold-to-scroll support on the left analog stick for long synopses on the Media Details screen.
* **List View Icon Alignment:** Centered pause and watched status badges vertically with row text in non-scrapable list views.

### v1.0.0
* Initial release for Anbernic RG40XX (muOS) with SDL2 UI, TMDB movie/TV scraping, watch-later resume tracking, auto-play, custom MPV button mapping, and XMLTV Live TV guide.