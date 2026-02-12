# YouTube to MP3 Parallel Downloader

Downloads YouTube videos as MP3 files in parallel using yt-dlp.

## Requirements

- Python 3.10+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [FFmpeg](https://ffmpeg.org/)

## Installation

```bash
pip install yt-dlp
```

FFmpeg must be installed and available in PATH.

## Usage

1. Create an input file in the project root:

   **Option A: `songs.json`** (YouTube API format)
   ```json
   {
     "latest": [
       {"video_id": "abc123", "url": "https://www.youtube.com/watch?v=abc123"},
       {"video_id": "xyz789", "url": "https://www.youtube.com/watch?v=xyz789"}
     ]
   }
   ```

   **Option B: `urls.txt`** (plain text)
   ```
   https://www.youtube.com/watch?v=abc123
   https://www.youtube.com/watch?v=xyz789
   ```

2. Run the downloader:
   ```bash
   python src/downloader.py
   ```

3. MP3 files are saved to `downloads/`

## Configuration

Edit `src/downloader.py` to change:

| Variable | Default | Description |
|----------|---------|-------------|
| `MAX_WORKERS` | 5 | Concurrent downloads |
| `AUDIO_QUALITY` | 192 | MP3 bitrate (kbps) |

## File Priority

If both input files exist, `urls.json` takes precedence over `urls.txt`.
