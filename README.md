# YouTube to MP3 Parallel Downloader

Downloads YouTube videos as MP3 files in parallel using yt-dlp. Features resumption support, duplicate detection, cookie authentication, and comprehensive error handling.

## Google Colab

Run directly in your browser with Google Drive integration:

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/YOUR_USERNAME/yt-dl/blob/main/notebooks/youtube_to_mp3_colab.ipynb)

Or upload `notebooks/youtube_to_mp3_colab.ipynb` to Colab manually.

## Requirements

- Python 3.10+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [FFmpeg](https://ffmpeg.org/)

## Installation

```bash
pip install yt-dlp
```

FFmpeg must be installed and available in PATH.

## Quick Start

1. Create an input file (see [Input Formats](#input-formats))
2. Run the downloader:
   ```bash
   python src/downloader.py
   ```
3. MP3 files are saved to `downloads/`

## CLI Options

```
python src/downloader.py [OPTIONS]

Options:
  -i, --input FILE            Input file (songs.json or songs.txt)
  -o, --output DIR            Output directory (default: downloads/)
  -w, --workers N             Parallel downloads (default: 5)
  -q, --quality KBPS          Audio quality in kbps (default: 192)
  --cookies FILE              Cookie file for authentication
  --cookies-from-browser      Browser to extract cookies from
                              (chrome, firefox, edge, opera, brave, safari, vivaldi)
  --force                     Re-download even if already downloaded
  --retry-failed              Retry previously failed downloads
  -h, --help                  Show help message
```

## Examples

```bash
# Basic usage (auto-detect input file)
python src/downloader.py

# Custom input file with 3 parallel workers
python src/downloader.py -i playlist.txt -w 3

# Higher quality audio
python src/downloader.py -q 320

# Use cookie file for authentication
python src/downloader.py --cookies cookies.txt

# Extract cookies from Chrome
python src/downloader.py --cookies-from-browser chrome

# Force re-download (ignore archive)
python src/downloader.py --force

# Retry failed downloads
python src/downloader.py --retry-failed
```

## Input Formats

### Option A: `songs.json` (YouTube API format)

```json
{
  "latest": [
    {"video_id": "abc123", "url": "https://www.youtube.com/watch?v=abc123"},
    {"video_id": "xyz789", "url": "https://www.youtube.com/watch?v=xyz789"}
  ],
  "famous": [
    {"video_id": "def456"}
  ]
}
```

### Option B: `songs.txt` (plain text)

```
# Comments start with #
https://www.youtube.com/watch?v=abc123
https://www.youtube.com/watch?v=xyz789
https://youtu.be/def456
```

If both files exist, `songs.json` takes precedence.

## Features

### Resumption Support

The downloader automatically tracks downloaded videos in `downloads/.archive.txt`. Re-running the script skips already downloaded files.

To force re-download: `--force`

### Duplicate Detection

- URLs are deduplicated before downloading
- Archive file prevents re-downloading across sessions

### Failed Downloads Tracking

Failed downloads are saved to `downloads/.failed.txt` with:
- URL
- Error category
- Error message
- Timestamp

Retry failed downloads: `--retry-failed`

## Cookie Authentication

Some videos require authentication (age-restricted, members-only, etc.). Two methods are supported:

### Method 1: Cookie File

Export cookies from your browser in Netscape format using extensions:
- **Chrome**: "Get cookies.txt LOCALLY"
- **Firefox**: "cookies.txt" extension

```bash
python src/downloader.py --cookies cookies.txt
```

### Method 2: Browser Extraction

Automatically extract cookies from an installed browser:

```bash
python src/downloader.py --cookies-from-browser chrome
```

Supported browsers: `chrome`, `chromium`, `firefox`, `opera`, `edge`, `safari`, `brave`, `vivaldi`

## Error Categories

| Category | Description | Suggestion |
|----------|-------------|------------|
| `AUTH` | Login required | Use `--cookies` or `--cookies-from-browser` |
| `AGE_RESTRICTED` | Age verification needed | Use cookies from verified account |
| `UNAVAILABLE` | Video removed/private | Video may be deleted |
| `GEO_BLOCKED` | Region restricted | Use a VPN |
| `RATE_LIMITED` | Too many requests | Wait and retry |

## File Structure

```
yt-dl/
├── src/
│   └── downloader.py              # Main CLI script
├── notebooks/
│   └── youtube_to_mp3_colab.ipynb # Google Colab notebook
├── downloads/
│   ├── .archive.txt               # Downloaded video IDs (auto-created)
│   ├── .failed.txt                # Failed downloads (auto-created)
│   └── *.mp3                      # Downloaded files
├── songs.json                     # Input (YouTube API format)
├── songs.txt                      # Input (plain text)
└── README.md
```

## Troubleshooting

### "Sign in to confirm you're not a bot"

YouTube requires authentication. Use cookies:
```bash
python src/downloader.py --cookies-from-browser chrome
```

### "Video unavailable"

The video may be:
- Private
- Deleted by the uploader
- Region-restricted (try VPN)

### Downloads keep restarting

Make sure you're not using `--force`. The archive file tracks completed downloads.

### FFmpeg not found

Install FFmpeg and ensure it's in your PATH:
- **Windows**: Download from ffmpeg.org, add to PATH
- **macOS**: `brew install ffmpeg`
- **Linux**: `sudo apt install ffmpeg`
