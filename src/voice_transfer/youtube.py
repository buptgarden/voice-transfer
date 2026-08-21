from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

SUPPORTED_FORMATS = ("mp3", "m4a", "wav", "opus", "flac", "aac", "best")


def _ensure_ffmpeg(audio_format: str) -> None:
    if audio_format == "best":
        return
    if shutil.which("ffmpeg") is None:
        raise RuntimeError(
            "ffmpeg not found on PATH. Install it (macOS: `brew install ffmpeg`) or "
            "use --format best to keep the original audio track without re-encoding."
        )


def download_audio(
    url: str,
    output_path: str | Path,
    *,
    audio_format: str = "mp3",
    audio_quality: str = "192",
    quiet: bool = False,
    progress_hook: Callable[[dict], None] | None = None,
) -> Path:
    if audio_format not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported audio_format {audio_format!r}. "
            f"Expected one of: {', '.join(SUPPORTED_FORMATS)}"
        )
    _ensure_ffmpeg(audio_format)

    output = Path(output_path).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)

    # yt-dlp appends its own extension after post-processing; we hand it a
    # stem-only template and rename to the caller-provided path afterwards.
    stem_template = str(output.with_suffix("")) + ".%(ext)s"

    ydl_opts: dict = {
        "format": "bestaudio/best",
        "outtmpl": stem_template,
        "quiet": quiet,
        "no_warnings": quiet,
        "noprogress": quiet,
        "restrictfilenames": False,
    }
    if progress_hook is not None:
        ydl_opts["progress_hooks"] = [progress_hook]

    if audio_format != "best":
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": audio_quality,
            }
        ]

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            produced = Path(ydl.prepare_filename(info))
    except DownloadError as exc:
        raise RuntimeError(f"yt-dlp failed to download {url!r}: {exc}") from exc

    if audio_format != "best":
        produced = produced.with_suffix(f".{audio_format}")

    if produced != output:
        # If the caller's output extension differs from the actual produced
        # extension (e.g. --output foo.mp3 while --format best yielded .m4a),
        # keep the real file and return its true path rather than renaming
        # across container formats.
        if produced.suffix == output.suffix:
            produced.replace(output)
            return output
        return produced
    return output
