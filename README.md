# MuxCine

**MuxCine** is a native SDL2 media center, TMDB metadata scraper, and Live TV guide built specifically for **MuOS** handheld devices (such as the Anbernic RG40XXV) with a `640x480` display.

---

## Features

* **Grid & List Media Browsing:** Automatically scans `/mnt/mmc/ROMS/Videos` and `/mnt/sdcard/ROMS/Videos`. Displays portrait poster grids (`4x2`) for folders and movies, landscape thumbnail grids (`3x3`) for TV episodes, and a clean list view for general video folders.
* **TMDB Metadata & Artwork Scraper:** Automatically fetches posters, episode stills, titles, air dates, and synopses from The Movie Database (TMDB).
* **Multi-Language Scraping:** Supports automatic title-based language detection as well as manual language selection (`Auto-Detect`, `English`, `Español (es-MX / es-ES)`, `Português`, `Français`, `Deutsch`, `Italiano`, `日本語`, `한국어`).
* **Watch Progress & Resume Playback:** Integrates directly with MuOS MPV `watch_later` files to display **In-Progress** and **Watched** badges, plus **Resume Playback** and **Play From Beginning** prompts.
* **Live TV & XMLTV EPG Guide:** Supports `.m3u` / `.m3u8` channel streams paired with a local `.xml` XMLTV file or a live XMLTV URL (e.g., ErsatzTV), complete with a live schedule guide and local guide caching.
* **One-Click MPV Button Mapping:** Backs up your stock MuOS MPV configuration and applies custom gamepad controls for video playback, with one-click restoration anytime.
* **Custom Folder Posters:** Built-in image browser (`[Y]` or `[START]` menu) to assign custom `.jpg` or `.png` artwork to any folder.

---

## Folder Structure

Organize your media inside `/mnt/mmc/ROMS/Videos` or `/mnt/sdcard/ROMS/Videos`:

```text
ROMS/Videos/
├── Movies/                  # Scrapable (Movies)
│   └── Inception (2010)/
│       └── Inception.2010.mkv
├── Shows/                   # Scrapable (TV Shows)
│   └── Show Name/
│       └── Season 01/
│           └── Show Name S01E01.mkv
├── Cartoons/                # Scrapable (TV Shows)
├── Anime/                   # Scrapable (TV Shows)
├── Documentaries/           # Scrapable (Movies / TV Shows)
├── LiveTV/                  # Live TV EPG & Channels
│   ├── Channel 1.m3u
│   ├── Channel 2.m3u
│   └── guide.xml            # Optional local XMLTV guide
└── Clips/                   # Any other folder name uses List View (unscraped)
```

> **Note:** Only folders named `Movies`, `Shows`, `Cartoons`, `Anime`, or `Documentaries` are eligible for TMDB scraping. All other folders open in a clean list view.

---

## Installation

1. Copy the `MuxCine` folder to your MuOS applications directory:
   ```text
   /mnt/mmc/MUOS/application/MuxCine/
   ```
2. Ensure your directory contains:
   * `main.py`
   * `mux_launch.sh` (your MuOS launch script)
   * `configs/mpv_buttons/` (optional custom `ext-mpv.sh`, `ext-mpv-general.gptk`, `input.conf`, and `mpv.conf`)
   * `images/system/splash.jpg` (optional `640x480` boot splash screen)
3. Launch **MuxCine** from **Applications** in MuOS.

---

## Setup & Configuration

### 1. Adding Your TMDB API Key
To scrape movie and TV show metadata, you need a free API key (or Read Access Token) from [themoviedb.org](https://themoviedb.org):

1. Save your TMDB API key or Bearer token on the first line of a `.txt` file on your SD card (e.g., `/mnt/mmc/tmdb_key.txt`).
2. Open **MuxCine** and press **`[X]`** (or **`[START]` -> `Open Scrape Manager`**).
3. Select **`[KEY] Add TMDB API Key`**, browse to your `.txt` file, and press **`[A]`**.
4. MuxCine will save the key directly into `config.json`.

### 2. Scraping Metadata & Choosing Language
1. Open **Scrape Manager** (`[X]`).
2. Highlight **`[LANG] Scrape Language`** and press **`[A]`** to keep **`Auto-Detect (Match Title)`** or select a specific language (e.g., `Español - Latinoamérica (es-MX)`).
3. Toggle the folders you want to scrape (`[X] Movies`, `[X] Shows`, etc.) using **`[A]`**.
4. Press **`[START]`** to run the scraper.
5. *(Optional)* Press **`[SELECT]`** inside Scrape Manager to clean up metadata and cached images for deleted media files.

### 3. Setting Up Live TV (XMLTV + M3U)
1. Create a folder named `LiveTV` inside `/mnt/mmc/ROMS/Videos/` or `/mnt/sdcard/ROMS/Videos/`.
2. Place your `.m3u` or `.m3u8` channel files inside `LiveTV`. Name each `.m3u` file to match the channel's `display-name` or `id` in your XMLTV guide.
3. For the TV schedule guide, either:
   * Place a `.xml` XMLTV file directly inside the `LiveTV` folder, **or**
   * Open `LiveTV` in MuxCine, press **`[START]` -> `Replace TV Guide (.xml / .txt)`**, and select a `.txt` or `.url` file containing your XMLTV server URL (such as ErsatzTV).

### 4. Applying Custom MPV Controls
1. On the **MuxCine** home screen, press **`[START]`** and select **`Apply MPV Button Mapping`**.
2. Confirm with **`[A]`**. MuxCine automatically backs up your original MuOS MPV files to `configs/mpv_backup/` before applying the custom mapping.
3. Once applied, you can view the button layout anytime via **`[START]` -> `MPV Button Mapping`**, or revert via **`Restore Default MPV Mapping`**.

---

## Controls

### Navigation & Library

| Button | Action |
| :--- | :--- |
| **D-Pad** | Navigate grid, list, or detail buttons |
| **A** | Open folder / View media details / Play video or channel |
| **B** | Go back / Cancel |
| **X** | Open Scrape Manager (on Home or scrapable folders) |
| **Y** | Set custom folder poster (on Home or non-scrapable folders) |
| **SELECT** | Clear scraped metadata & artwork for selected item |
| **START** | Open context Options menu |
| **L1 / R1** | Scroll long synopsis text on Media Details screen |

### Live TV Guide

| Button | Action |
| :--- | :--- |
| **UP / DOWN** | Switch channel |
| **LEFT / RIGHT** | Scroll schedule forward or backward in time |
| **A** | Launch selected channel in MPV |
| **START** | Open TV Guide menu (Refresh, Replace Guide, Jump to Current Time) |
| **B** | Return to Home |

### MPV Playback Controls (When Custom Mapping is Applied)

| Button | Action |
| :--- | :--- |
| **START** | Play / Pause |
| **B** | Exit video & save resume position |
| **A** | Show filename & timestamp OSD |
| **LEFT / RIGHT** | Rewind / Forward 30 seconds |
| **L2 / R2** | Rewind / Forward 5 minutes |
| **L1 / R1** | Previous / Next chapter |
| **UP / DOWN** | Increase / Decrease volume |
| **SELECT** | Cycle available subtitle tracks |
| **Y** | Enable / Disable subtitles |
| **X** | Toggle Fullscreen / Widescreen aspect |
