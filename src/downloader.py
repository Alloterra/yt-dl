#!/usr/bin/env python3
"""
YouTube to MP3 Parallel Downloader

Downloads YouTube videos as MP3 files in parallel using yt-dlp.
Reads URLs from urls.json (YouTube API format) or urls.txt and saves to downloads/ folder.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print("Error: yt-dlp not installed. Run: pip install yt-dlp")
    sys.exit(1)


# Configuration
MAX_WORKERS = 5  # Concurrent downloads
AUDIO_QUALITY = "192"  # kbps
OUTPUT_DIR = Path(__file__).parent.parent / "downloads"
URLS_JSON = Path(__file__).parent.parent / "songs.json"
URLS_TXT = Path(__file__).parent.parent / "songs.txt"


def create_progress_hook(url_index: int, total: int):
    """Create a progress hook for a specific download."""
    def hook(d):
        if d["status"] == "downloading":
            percent = d.get("_percent_str", "N/A")
            speed = d.get("_speed_str", "N/A")
            print(f"  [{url_index}/{total}] Downloading: {percent} at {speed}", end="\r")
        elif d["status"] == "finished":
            print(f"  [{url_index}/{total}] Download complete, converting to MP3...")
    return hook


def download_video(url: str, index: int, total: int) -> dict:
    """Download a single video as MP3."""
    ydl_opts = {
        "format": "bestaudio/best",
        "extractaudio": True,
        "audioformat": "mp3",
        "audioquality": AUDIO_QUALITY,
        "outtmpl": str(OUTPUT_DIR / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ignoreerrors": False,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [create_progress_hook(index, total)],
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": AUDIO_QUALITY,
        }],
    }

    result = {"url": url, "success": False, "title": None, "error": None}

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            result["success"] = True
            result["title"] = info.get("title", "Unknown")
            print(f"  [{index}/{total}] Completed: {result['title']}")
    except Exception as e:
        result["error"] = str(e)
        print(f"  [{index}/{total}] Failed: {url[:50]}... - {e}")

    return result


def load_urls_from_json(filepath: Path) -> list[str]:
    """Extract YouTube URLs from JSON file (YouTube API format)."""
    data = json.loads(filepath.read_text(encoding="utf-8"))
    urls = []

    # Extract from "latest" array
    if "latest" in data and isinstance(data["latest"], list):
        for item in data["latest"]:
            if "url" in item:
                urls.append(item["url"])
            elif "video_id" in item:
                urls.append(f"https://www.youtube.com/watch?v={item['video_id']}")

    # Extract from "famous" array if present
    if "famous" in data and isinstance(data["famous"], list):
        for item in data["famous"]:
            if "url" in item:
                urls.append(item["url"])
            elif "video_id" in item:
                urls.append(f"https://www.youtube.com/watch?v={item['video_id']}")

    return urls


def load_urls_from_txt(filepath: Path) -> list[str]:
    """Load URLs from plain text file (one per line)."""
    return [
        line.strip()
        for line in filepath.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def main():
    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Read URLs - prefer JSON, fallback to TXT
    urls = []
    source_file = None

    if URLS_JSON.exists():
        try:
            urls = load_urls_from_json(URLS_JSON)
            source_file = URLS_JSON
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Error parsing {URLS_JSON}: {e}")
            sys.exit(1)
    elif URLS_TXT.exists():
        urls = load_urls_from_txt(URLS_TXT)
        source_file = URLS_TXT
    else:
        print(f"Error: No input file found.")
        print(f"Create either:\n  - {URLS_JSON} (JSON format with 'latest' array)\n  - {URLS_TXT} (plain text, one URL per line)")
        sys.exit(1)

    if not urls:
        print(f"No URLs found in {source_file}")
        sys.exit(1)

    print(f"Loaded {len(urls)} URL(s) from {source_file.name}")

    total = len(urls)
    print(f"Starting download of {total} video(s) with {MAX_WORKERS} parallel workers...")
    print(f"Output directory: {OUTPUT_DIR}\n")

    # Download in parallel
    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(download_video, url, i + 1, total): url
            for i, url in enumerate(urls)
        }

        for future in as_completed(futures):
            results.append(future.result())

    # Summary
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]

    print(f"\n{'='*50}")
    print(f"Download Summary")
    print(f"{'='*50}")
    print(f"Total: {total} | Success: {len(successful)} | Failed: {len(failed)}")

    if failed:
        print(f"\nFailed downloads:")
        for r in failed:
            print(f"  - {r['url'][:60]}...")
            print(f"    Error: {r['error']}")

    print(f"\nMP3 files saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
