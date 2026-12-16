# MuxCine

![Version](https://shields.io)
![Platform](https://shields.io)
![Python](https://shields.io)

**MuxCine** is a native SDL2 media center, TMDB metadata scraper, and Live TV EPG viewer built in Python for the Anbernic RG40XX running muOS.

---

## Features

* **Media Library & Grid Views:** Browse Movies, Shows, Cartoons, Anime, and custom video folders with automatic 2:3 portrait posters and 16:9 / 4:3 landscape episode thumbnails.
* **TMDB Metadata & Clearlogos:** Automatically scrapes posters, episode stills, transparent show clearlogos, synopses, air dates, directors, and runtimes in multiple languages.
* **Live TV & Multi-Guide EPG:** Combines multiple local `.xml` XMLTV files and remote EPG URLs into a unified channel guide with `mpv` playlist channel surfing.
* **Resume & Watch Tracking:** Integrates directly with `mpv` watch-later positions, showing in-progress and watched badges plus optional folder auto-play.
* **Custom MPV Button Mapping:** Apply or restore custom muOS `mpv` gamepad controls directly from the Settings menu.

---

## Setup

1. Place your TMDB API key (v3 key or v4 Read Access Token) in `configs/tmdb_key.txt`.
2. Add your media folders under `/mnt/mmc/ROMS/Videos` or `/mnt/sdcard/ROMS/Videos` (e.g., `Movies`, `Shows`, `Cartoons`, `LiveTV`).
3. Launch **MuxCine** from muOS Applications, press `[X]` to open the **Scrape Manager**, select your folders, and press `[START]` to scrape metadata.

---

## Changelog

### v1.2.0
* **4:3 Screenshot Aspect Support:** Display 4:3 episode thumbnails in true 4:3 in the grid and dynamically fill the full left-column width on the Media Details screen.
* **Transparent PNG Clearlogo Trimming:** Automatically crop empty transparent borders around downloaded TMDB clearlogos so logos fill the right column cleanly.
* **Scraping Progress Bar & Breadcrumbs:** Added a live percentage progress bar (`0%–100%`), active scrape language display, and `Show > Season > Episode` file breadcrumbs during scraping.
* **Stop Scraping Button:** Added an interactive **Stop Scraping** button (`[A]` / `[B]` / `[START]`) to cancel scraping early while saving all progress scraped so far.
* **Scrape Language Legend:** Added an explanatory legend under the Scrape Language selector in the Scrape Manager.
* **Multi-Guide EPG Merging:** Automatically load and merge all `.xml` files and `.txt`/`.url` links in the `LiveTV` folder into a single unified TV guide.

### v1.1.0
* **TMDB Show Clearlogos:** Scraped transparent `.png` show logos prioritized by language and preserved them during unused cache cleanup.
* **Expanded Episode Details:** Added full formatted Air Date, Director, Runtime, and two-digit Season/Episode labels (`Season 01, Episode 01`).
* **Redesigned Media Details Screen:** Added a two-column episode layout with stacked playback buttons on the left and clearlogo, gold episode title, metadata, and synopsis on the right; expanded movie posters to full height with full-column-width buttons.
* **Left Analog Stick Scrolling:** Added smooth hold-to-scroll support on the left analog stick for long synopses on the Media Details screen.
* **List View Icon Alignment:** Centered pause and watched status badges vertically with row text in non-scrapable list views.

### v1.0.0
* Initial release for Anbernic RG40XX (muOS) with SDL2 UI, TMDB movie/TV scraping, watch-later resume tracking, auto-play, custom MPV button mapping, and XMLTV Live TV guide.