# YT Converter

A small desktop app for downloading YouTube audio and converting it to MP3. It uses
[yt-dlp](https://github.com/yt-dlp/yt-dlp) to retrieve audio and FFmpeg to convert it.

## Features

- Choose an output folder and MP3 quality (128, 192, 256, or 320 kbps).
- Download a single video or an entire playlist.
- Optionally embed the thumbnail as cover art.
- Add the release date to downloaded MP3 files, falling back to the upload date.

## Requirements

- Python 3
- FFmpeg installed and available on your `PATH`
- The Python packages `yt-dlp` and `mutagen`

## Setup and run

Open PowerShell in this project folder and run:

```powershell
python -m pip install yt-dlp mutagen
python Convert.py
```

If FFmpeg is not installed, install it and make sure its `bin` folder is on your
`PATH`. Restart the terminal after changing `PATH`, then run the app again.

## Using the app

1. Paste a video or playlist URL.
2. Select where to save the MP3 files.
3. Choose the quality and any optional playlist or cover-art settings.
4. Click **Convert** and check the status shown in the app.

By default, files are saved in the current user's `Music` folder. The output folder
can be changed in the app.

## Windows executable

The packaged executable is `dist/YTConvert.exe`. It includes the Python runtime and
Python dependencies, so Python does not need to be installed. FFmpeg still needs to
be installed and available on `PATH`.

## Responsible use

Only download or convert content when you have the right to do so. Follow YouTube's
Terms of Service and respect copyright and the creator's rights.
