#!/usr/bin/env python3
"""
YouTube to MP3 Parallel Downloader

Downloads YouTube videos as MP3 files in parallel using yt-dlp.
Supports resumption, duplicate detection, cookie authentication, and more.
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    print("Error: yt-dlp not installed. Run: pip install yt-dlp")
    sys.exit(1)


# Default configuration
DEFAULT_WORKERS = 5
DEFAULT_QUALITY = "192"
DEFAULT_OUTPUT_DIR = Path(__file__).parent.parent / "downloads"
DEFAULT_INPUT_JSON = Path(__file__).parent.parent / "songs.json"
DEFAULT_INPUT_TXT = Path(__file__).parent.parent / "songs.txt"

# Error patterns for categorization
ERROR_PATTERNS = {
    "AUTH": [
        r"Sign in to confirm",
        r"login required",
        r"private video",
        r"members-only",
    ],
    "AGE_RESTRICTED": [
        r"age[- ]?restricted",
        r"age[- ]?gate",
        r"confirm your age",
    ],
    "UNAVAILABLE": [
        r"Video unavailable",
        r"has been removed",
        r"no longer available",
        r"does not exist",
    ],
    "GEO_BLOCKED": [
        r"not available in your country",
        r"blocked.*in your",
        r"geo[- ]?blocked",
        r"geographically restricted",
    ],
    "RATE_LIMITED": [
        r"too many requests",
        r"rate limit",
        r"429",
    ],
}

ERROR_SUGGESTIONS = {
    "AUTH": "Use --cookies FILE or --cookies-from-browser BROWSER to authenticate",
    "AGE_RESTRICTED": "Use cookies from a logged-in account with age verification",
    "UNAVAILABLE": "Video may be private, deleted, or removed by uploader",
    "GEO_BLOCKED": "Video not available in your region; consider using a VPN",
    "RATE_LIMITED": "YouTube is rate limiting; wait a few minutes and try again",
    "UNKNOWN": "Check the URL and try again; use --cookies if login is required",
}


def categorize_error(error_message: str) -> tuple[str, str]:
    """Categorize an error message and return (category, suggestion)."""
    error_lower = error_message.lower()
    for category, patterns in ERROR_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, error_lower, re.IGNORECASE):
                return category, ERROR_SUGGESTIONS[category]
    return "UNKNOWN", ERROR_SUGGESTIONS["UNKNOWN"]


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


def download_video(url: str, index: int, total: int, ydl_opts: dict) -> dict:
    """Download a single video as MP3."""
    # Create a copy with the progress hook for this specific download
    opts = ydl_opts.copy()
    opts["progress_hooks"] = [create_progress_hook(index, total)]

    result = {"url": url, "success": False, "title": None, "error": None, "error_category": None, "skipped": False}

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if info is None:
                # Video was skipped (already in archive)
                result["skipped"] = True
                result["success"] = True
                print(f"  [{index}/{total}] Skipped (already downloaded)")
            else:
                result["success"] = True
                result["title"] = info.get("title", "Unknown")
                print(f"  [{index}/{total}] Completed: {result['title']}")
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        category, suggestion = categorize_error(error_msg)
        result["error"] = error_msg
        result["error_category"] = category
        print(f"  [{index}/{total}] Failed ({category}): {url[:50]}...")
        print(f"      Suggestion: {suggestion}")
    except Exception as e:
        result["error"] = str(e)
        result["error_category"] = "UNKNOWN"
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


def load_failed_urls(failed_file: Path) -> list[str]:
    """Load URLs from the failed downloads file."""
    if not failed_file.exists():
        return []
    urls = []
    for line in failed_file.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            # Format: URL\tCATEGORY\tERROR\tTIMESTAMP
            parts = line.split("\t")
            if parts:
                urls.append(parts[0])
    return urls


def save_failed_download(failed_file: Path, url: str, category: str, error: str):
    """Append a failed download to the failed file."""
    timestamp = datetime.now().isoformat()
    # Clean error message (remove newlines)
    error_clean = error.replace("\n", " ").replace("\t", " ")[:200]
    entry = f"{url}\t{category}\t{error_clean}\t{timestamp}\n"

    with open(failed_file, "a", encoding="utf-8") as f:
        f.write(entry)


def clear_url_from_failed(failed_file: Path, url: str):
    """Remove a URL from the failed file after successful download."""
    if not failed_file.exists():
        return

    lines = failed_file.read_text(encoding="utf-8").splitlines()
    remaining = [line for line in lines if not line.startswith(url + "\t")]

    if len(remaining) != len(lines):
        failed_file.write_text("\n".join(remaining) + "\n" if remaining else "", encoding="utf-8")


def build_ydl_opts(args, output_dir: Path) -> dict:
    """Build yt-dlp options dictionary from arguments."""
    opts = {
        "format": "bestaudio/best",
        "extractaudio": True,
        "audioformat": "mp3",
        "audioquality": args.quality,
        "outtmpl": str(output_dir / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ignoreerrors": False,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": args.quality,
        }],
    }

    # Add download archive for resumption (skip already downloaded)
    if not args.force:
        archive_file = output_dir / ".archive.txt"
        opts["download_archive"] = str(archive_file)

    # Add cookie support
    if args.cookies:
        cookie_path = Path(args.cookies)
        if not cookie_path.exists():
            print(f"Warning: Cookie file not found: {args.cookies}")
        else:
            opts["cookiefile"] = str(cookie_path)

    if args.cookies_from_browser:
        opts["cookiesfrombrowser"] = (args.cookies_from_browser,)

    return opts


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Download YouTube videos as MP3 files in parallel",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python src/downloader.py                          # Use default input file
  python src/downloader.py -i urls.txt -w 3         # Custom input, 3 workers
  python src/downloader.py --cookies cookies.txt   # Use cookie file for auth
  python src/downloader.py --cookies-from-browser chrome  # Extract browser cookies
  python src/downloader.py --retry-failed           # Retry previously failed downloads
  python src/downloader.py --force                  # Re-download all (ignore archive)

Cookie files should be in Netscape format. Export using browser extensions like:
  - Chrome: "Get cookies.txt LOCALLY"
  - Firefox: "cookies.txt" extension
        """
    )

    parser.add_argument(
        "-i", "--input",
        type=str,
        metavar="FILE",
        help="Input file (songs.json or songs.txt). Default: auto-detect"
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        metavar="DIR",
        default=str(DEFAULT_OUTPUT_DIR),
        help=f"Output directory. Default: {DEFAULT_OUTPUT_DIR}"
    )
    parser.add_argument(
        "-w", "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        metavar="N",
        help=f"Number of parallel downloads. Default: {DEFAULT_WORKERS}"
    )
    parser.add_argument(
        "-q", "--quality",
        type=str,
        default=DEFAULT_QUALITY,
        metavar="KBPS",
        help=f"Audio quality in kbps. Default: {DEFAULT_QUALITY}"
    )
    parser.add_argument(
        "--cookies",
        type=str,
        metavar="FILE",
        help="Path to Netscape-format cookies file for authentication"
    )
    parser.add_argument(
        "--cookies-from-browser",
        type=str,
        metavar="BROWSER",
        choices=["chrome", "chromium", "firefox", "opera", "edge", "safari", "brave", "vivaldi"],
        help="Extract cookies from browser (chrome, firefox, edge, etc.)"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if file exists in archive"
    )
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Retry previously failed downloads from .failed.txt"
    )

    return parser.parse_args()


def main():
    args = parse_args()

    # Setup output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    failed_file = output_dir / ".failed.txt"

    # Load URLs based on mode
    urls = []
    source_desc = None

    if args.retry_failed:
        # Retry mode: load from failed file
        urls = load_failed_urls(failed_file)
        source_desc = f".failed.txt ({len(urls)} URLs)"
        if not urls:
            print("No failed downloads to retry.")
            print(f"Failed downloads are tracked in: {failed_file}")
            sys.exit(0)
    elif args.input:
        # Explicit input file
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"Error: Input file not found: {input_path}")
            sys.exit(1)

        if input_path.suffix == ".json":
            try:
                urls = load_urls_from_json(input_path)
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Error parsing JSON: {e}")
                sys.exit(1)
        else:
            urls = load_urls_from_txt(input_path)
        source_desc = input_path.name
    else:
        # Auto-detect input file
        if DEFAULT_INPUT_JSON.exists():
            try:
                urls = load_urls_from_json(DEFAULT_INPUT_JSON)
                source_desc = DEFAULT_INPUT_JSON.name
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Error parsing {DEFAULT_INPUT_JSON}: {e}")
                sys.exit(1)
        elif DEFAULT_INPUT_TXT.exists():
            urls = load_urls_from_txt(DEFAULT_INPUT_TXT)
            source_desc = DEFAULT_INPUT_TXT.name
        else:
            print("Error: No input file found.")
            print(f"Create either:")
            print(f"  - {DEFAULT_INPUT_JSON} (JSON format with 'latest' array)")
            print(f"  - {DEFAULT_INPUT_TXT} (plain text, one URL per line)")
            print(f"\nOr specify input with: -i <file>")
            sys.exit(1)

    if not urls:
        print(f"No URLs found in {source_desc}")
        sys.exit(1)

    # Remove duplicates while preserving order
    seen = set()
    unique_urls = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)

    if len(unique_urls) < len(urls):
        print(f"Removed {len(urls) - len(unique_urls)} duplicate URL(s)")
    urls = unique_urls

    # Build yt-dlp options
    ydl_opts = build_ydl_opts(args, output_dir)

    # Print configuration
    total = len(urls)
    print(f"YouTube to MP3 Downloader")
    print(f"{'='*50}")
    print(f"Source: {source_desc}")
    print(f"URLs to process: {total}")
    print(f"Parallel workers: {args.workers}")
    print(f"Audio quality: {args.quality} kbps")
    print(f"Output directory: {output_dir}")

    if args.cookies:
        print(f"Cookie file: {args.cookies}")
    if args.cookies_from_browser:
        print(f"Cookies from: {args.cookies_from_browser}")
    if args.force:
        print(f"Mode: Force re-download")
    elif not args.retry_failed:
        print(f"Resume support: Enabled (archive: .archive.txt)")

    print(f"{'='*50}\n")

    # Download in parallel
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(download_video, url, i + 1, total, ydl_opts): url
            for i, url in enumerate(urls)
        }

        for future in as_completed(futures):
            results.append(future.result())

    # Process results and update failed file
    successful = []
    failed = []
    skipped = []

    for r in results:
        if r["success"]:
            if r["skipped"]:
                skipped.append(r)
            else:
                successful.append(r)
            # Remove from failed file if it was there
            clear_url_from_failed(failed_file, r["url"])
        else:
            failed.append(r)
            # Add to failed file
            save_failed_download(
                failed_file,
                r["url"],
                r.get("error_category", "UNKNOWN"),
                r.get("error", "Unknown error")
            )

    # Summary
    print(f"\n{'='*50}")
    print(f"Download Summary")
    print(f"{'='*50}")
    print(f"Total: {total} | Success: {len(successful)} | Skipped: {len(skipped)} | Failed: {len(failed)}")

    if skipped:
        print(f"\nSkipped (already downloaded): {len(skipped)}")

    if failed:
        print(f"\nFailed downloads ({len(failed)}):")
        for r in failed:
            print(f"  - {r['url'][:60]}...")
            category = r.get("error_category", "UNKNOWN")
            print(f"    Category: {category}")
            print(f"    Suggestion: {ERROR_SUGGESTIONS.get(category, ERROR_SUGGESTIONS['UNKNOWN'])}")

        print(f"\nFailed URLs saved to: {failed_file}")
        print(f"Retry with: python src/downloader.py --retry-failed")

    if successful:
        print(f"\nMP3 files saved to: {output_dir}")


if __name__ == "__main__":
    main()
