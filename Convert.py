"""
yt2mp3 - a small local desktop YouTube -> MP3 converter.

Requirements:
    pip install yt-dlp mutagen
    ffmpeg installed and on PATH (https://ffmpeg.org/download.html)

Run:
    python yt2mp3.py
"""
import queue
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import yt_dlp
from mutagen.id3 import ID3, ID3NoHeaderError, TDRC


def tag_date(path, yyyymmdd):
    """Write the release date into the MP3 as ID3v2.3 (TYER + TDAT),
    which Windows Media Player reads reliably."""
    stamp = f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}"
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    for frame in ("TDRC", "TYER", "TDAT", "TIME"):
        tags.delall(frame)
    tags.add(TDRC(encoding=1, text=stamp))
    tags.save(path, v2_version=3)


def tag_all(ydl, info):
    """Tag every downloaded MP3 with its release date (falls back to upload date)."""
    entries = info.get("entries") or [info]
    tagged = 0
    for e in entries:
        if not e:
            continue
        date = e.get("release_date") or e.get("upload_date")
        if not date:
            continue
        for r in e.get("requested_downloads") or []:
            path = r.get("filepath") or str(Path(ydl.prepare_filename(e)).with_suffix(".mp3"))
            if path.lower().endswith(".mp3") and Path(path).exists():
                try:
                    tag_date(path, date)
                    tagged += 1
                except Exception:
                    pass
    return tagged


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YT to MP3")
        self.geometry("560x290")
        self.resizable(False, False)

        self.msgs = queue.Queue()
        self.url = tk.StringVar()
        self.folder = tk.StringVar(value=str(Path.home() / "Music"))
        self.bitrate = tk.StringVar(value="192")
        self.playlist = tk.BooleanVar(value=False)
        self.cover = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="Ready")

        self._build()
        self.after(100, self._poll)

        if not shutil.which("ffmpeg"):
            messagebox.showwarning(
                "ffmpeg not found",
                "ffmpeg was not found on your PATH.\n"
                "Install it, or MP3 conversion will fail.",
            )

    def _build(self):
        pad = {"padx": 12, "pady": 6}
        frm = ttk.Frame(self)
        frm.pack(fill="both", expand=True, padx=8, pady=8)
        frm.columnconfigure(1, weight=1)

        ttk.Label(frm, text="YouTube URL").grid(row=0, column=0, sticky="w", **pad)
        entry = ttk.Entry(frm, textvariable=self.url)
        entry.grid(row=0, column=1, columnspan=2, sticky="ew", **pad)
        entry.focus()

        ttk.Label(frm, text="Save to").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(frm, textvariable=self.folder).grid(row=1, column=1, sticky="ew", **pad)
        ttk.Button(frm, text="Browse", command=self._browse).grid(row=1, column=2, **pad)

        ttk.Label(frm, text="Quality (kbps)").grid(row=2, column=0, sticky="w", **pad)
        ttk.Combobox(
            frm, textvariable=self.bitrate, state="readonly",
            values=["128", "192", "256", "320"], width=8,
        ).grid(row=2, column=1, sticky="w", **pad)
        ttk.Checkbutton(frm, text="Download whole playlist", variable=self.playlist)\
            .grid(row=2, column=2, sticky="e", **pad)

        ttk.Checkbutton(
            frm, text="Embed thumbnail as cover art (cropped to square)",
            variable=self.cover,
        ).grid(row=3, column=0, columnspan=3, sticky="w", **pad)

        self.btn = ttk.Button(frm, text="Convert", command=self._start)
        self.btn.grid(row=4, column=0, columnspan=3, sticky="ew", **pad)

        self.bar = ttk.Progressbar(frm, maximum=100)
        self.bar.grid(row=5, column=0, columnspan=3, sticky="ew", **pad)

        ttk.Label(frm, textvariable=self.status, wraplength=520)\
            .grid(row=6, column=0, columnspan=3, sticky="w", **pad)

        self.bind("<Return>", lambda e: self._start())

    def _browse(self):
        d = filedialog.askdirectory(initialdir=self.folder.get())
        if d:
            self.folder.set(d)

    def _start(self):
        url = self.url.get().strip()
        if not url:
            self.status.set("Paste a YouTube URL first.")
            return
        out = Path(self.folder.get())
        out.mkdir(parents=True, exist_ok=True)

        self.btn.state(["disabled"])
        self.bar["value"] = 0
        self.status.set("Starting...")
        threading.Thread(
            target=self._download,
            args=(url, out, self.bitrate.get(), self.playlist.get(), self.cover.get()),
            daemon=True,
        ).start()

    def _download(self, url, out, bitrate, playlist, cover):
        def hook(d):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                if total:
                    pct = d["downloaded_bytes"] / total * 100
                    self.msgs.put(("progress", pct))
                    self.msgs.put(("status", f"Downloading... {pct:.0f}%"))
            elif d["status"] == "finished":
                self.msgs.put(("progress", 100))
                self.msgs.put(("status", "Converting to MP3..."))

        opts = {
            "format": "bestaudio/best",
            "outtmpl": str(out / "%(title)s.%(ext)s"),
            "noplaylist": not playlist,
            "progress_hooks": [hook],
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": bitrate,
            }],
            "quiet": True,
            "no_warnings": True,
        }
        if cover:
            opts["writethumbnail"] = True
            opts["postprocessors"] += [
                {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
                {"key": "EmbedThumbnail", "already_have_thumbnail": False},
            ]
            # center-crop the 16:9 thumbnail to a square before embedding
            opts["postprocessor_args"] = {
                "embedthumbnail+ffmpeg_o": [
                    "-c:v", "mjpeg",
                    "-vf", "crop='if(gt(ih,iw),iw,ih)':'if(gt(iw,ih),ih,iw)'",
                ]
            }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                self.msgs.put(("status", "Writing release date..."))
                tagged = tag_all(ydl, info)
            self.msgs.put(("done", f"Done. Saved to {out} (release date tagged on {tagged} file(s))"))
        except Exception as e:
            self.msgs.put(("error", str(e)))

    def _poll(self):
        try:
            while True:
                kind, val = self.msgs.get_nowait()
                if kind == "progress":
                    self.bar["value"] = val
                elif kind == "status":
                    self.status.set(val)
                elif kind in ("done", "error"):
                    self.status.set(val if kind == "done" else f"Error: {val}")
                    self.btn.state(["!disabled"])
        except queue.Empty:
            pass
        self.after(100, self._poll)


if __name__ == "__main__":
    App().mainloop()