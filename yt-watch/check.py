"""Check YouTube creators' RSS feeds and write LATEST.md with recent videos."""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
CHANNELS = HERE / "channels.txt"
CACHE = HERE / "channel_ids.json"   # handle -> channel ID, so we only look it up once
SEEN = HERE / "seen.json"           # video IDs already listed, to flag new ones
OUT = HERE / "LATEST.md"
PER_CREATOR = 5
MAX_AGE_DAYS = 30
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def load(path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return default


def resolve(entry, cache):
    m = re.search(r"(UC[\w-]{22})", entry)
    if m:
        return m.group(1)
    if entry in cache:
        return cache[entry]
    handle = entry.rsplit("/", 1)[-1] if "/" in entry else entry
    if not handle.startswith("@"):
        handle = "@" + handle
    html = fetch(f"https://www.youtube.com/{handle}").decode("utf-8", "replace")
    m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', html)
         or re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', html))
    if not m:
        raise ValueError(f"couldn't find channel ID for {entry}")
    cache[entry] = m.group(1)
    return m.group(1)


def parse_feed(xml_bytes):
    root = ET.fromstring(xml_bytes)
    name = root.findtext("a:title", "", NS)
    videos = []
    for e in root.findall("a:entry", NS):
        vid = e.findtext("yt:videoId", "", NS)
        videos.append({
            "id": vid,
            "title": e.findtext("a:title", "", NS),
            "published": e.findtext("a:published", "", NS),
            "url": e.find("a:link", NS).get("href"),
            "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
        })
    return name, videos


def render(sections, seen, now):
    lines = [f"# Latest videos", "",
             f"_Updated {now:%Y-%m-%d %H:%M} UTC. 🆕 = new since last check._", "",
             "Tap a video → it opens in YouTube → **Share → Seal**.", ""]
    for name, videos, err in sections:
        lines += [f"## {name}", ""]
        if err:
            lines += [f"⚠️ {err}", ""]
            continue
        if not videos:
            lines += ["_Nothing in the last %d days._" % MAX_AGE_DAYS, ""]
        for v in videos:
            new = "🆕 " if v["id"] not in seen else ""
            date = v["published"][:10]
            title = v["title"].replace("[", "(").replace("]", ")")
            lines += [f'<a href="{v["url"]}"><img src="{v["thumb"]}" width="240"></a><br>',
                      f'{new}**[{title}]({v["url"]})** · {date}', ""]
    return "\n".join(lines)


def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=MAX_AGE_DAYS)
    cache, seen = load(CACHE, {}), set(load(SEEN, []))
    entries = [l.strip() for l in CHANNELS.read_text().splitlines()
               if l.strip() and not l.strip().startswith("#")]
    sections, failures = [], 0
    for entry in entries:
        try:
            cid = resolve(entry, cache)
            name, videos = parse_feed(fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
            videos = [v for v in videos
                      if datetime.fromisoformat(v["published"]) >= cutoff][:PER_CREATOR]
            sections.append((name or entry, videos, None))
        except Exception as ex:  # keep going if one creator fails
            failures += 1
            sections.append((entry, [], f"Couldn't check this creator: {ex}"))
    OUT.write_text(render(sections, seen, now))
    for _, videos, _ in sections:
        seen.update(v["id"] for v in videos)
    CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n")
    SEEN.write_text(json.dumps(sorted(seen), indent=0) + "\n")
    print(f"Checked {len(entries)} creators, {failures} failed.")
    return 1 if entries and failures == len(entries) else 0


if __name__ == "__main__":
    sys.exit(main())
