#!/data/data/com.termux/files/usr/bin/bash
# One-time setup for the YouTube downloader inside Termux on Android.
set -euo pipefail

echo "==> Granting storage access (tap 'Allow' if prompted)"
termux-setup-storage || true
sleep 2

echo "==> Installing packages"
pkg update -y
pkg install -y python ffmpeg nodejs-lts

echo "==> Installing yt-dlp"
pip install -U "yt-dlp[default]"

echo "==> Writing yt-dlp config"
mkdir -p ~/.config/yt-dlp
cat > ~/.config/yt-dlp/config <<'CFG'
# Save into the phone's Downloads/YouTube folder
-o ~/storage/downloads/YouTube/%(title).150B [%(id)s].%(ext)s
# YouTube needs a JS runtime for signature solving
--js-runtimes node
--no-mtime
--embed-metadata
--embed-thumbnail
CFG

echo "==> Installing share-menu handler + ytdl command"
SRC="$(cd "$(dirname "$0")" && pwd)"
mkdir -p ~/bin
install -m 755 "$SRC/ytdl" "$PREFIX/bin/ytdl"
# Termux runs ~/bin/termux-url-opener when you "Share" a link to it
cat > ~/bin/termux-url-opener <<'OPENER'
#!/data/data/com.termux/files/usr/bin/bash
exec ytdl "$1"
OPENER
chmod 755 ~/bin/termux-url-opener

echo
echo "Done! In the YouTube app: Share -> Termux. Or run: ytdl <url>"
