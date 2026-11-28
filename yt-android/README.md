# YouTube → Android downloader

Runs **on your phone** via [Termux](https://f-droid.org/packages/com.termux/), using
[yt-dlp](https://github.com/yt-dlp/yt-dlp). Files land in your phone's
`Downloads/YouTube` folder. Share a video from the YouTube app → pick Termux → done.

## Setup (once)

1. Install **Termux** from **F-Droid** (the Play Store version is outdated).
   Optional: also install **Termux:API** (F-Droid) + `pkg install termux-api` so
   downloads appear in Gallery/Music right away.
2. Open Termux and run:
   ```bash
   pkg install -y git
   git clone https://github.com/mcfaddjos/mcfaddjos.git
   bash mcfaddjos/yt-android/setup.sh
   ```
   Tap **Allow** when asked for storage access.

## Use

- **From the YouTube app:** Share → **Termux** → choose Video / 720p / MP3.
- **From Termux:** `ytdl <url>` or `ytdl <url> audio`
- **Playlists** work too — just share/paste the playlist link.
- **If downloads start failing** (YouTube changes often): `ytdl update`

Only download videos you have the right to (your own, Creative Commons, etc.) —
YouTube's Terms of Service restrict downloading.
