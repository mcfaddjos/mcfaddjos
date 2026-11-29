# YouTube creator watcher

Every 6 hours, a GitHub Action reads the creators' public RSS feeds and updates
**[LATEST.md](LATEST.md)** with their newest videos (🆕 marks ones you haven't seen).
Open it on your phone, tap a video, then **Share → Seal** to download.

## Add or remove creators

Edit [`channels.txt`](channels.txt) (works in the GitHub app or website). One per line:
`@handle`, a channel URL, or a channel ID (`UC...`). Saving it triggers a fresh check.

## Settings

At the top of `check.py`: `PER_CREATOR` (videos shown per creator, default 5) and
`MAX_AGE_DAYS` (default 30). The schedule is in `.github/workflows/yt-watch.yml`.

To check right now: **Actions → Check YouTube creators → Run workflow**.
