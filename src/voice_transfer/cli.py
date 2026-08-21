from __future__ import annotations

import argparse
import sys
from pathlib import Path

from voice_transfer.tts import (
    DEFAULT_SAMPLE_RATE,
    create_pipeline,
    iter_synthesize_audio,
    preprocess_text,
    write_wav_stream,
)
from voice_transfer.web import extract_text_from_url
from voice_transfer.youtube import SUPPORTED_FORMATS, download_audio


def _read_text_from_args(text: str | None, file_path: str | None) -> str:
    if file_path:
        return Path(file_path).read_text(encoding="utf-8")
    if text is None:
        raise SystemExit("Missing text input. Provide TEXT or --file.")
    return text


def _print_progress(message: str, *, quiet: bool) -> None:
    if quiet:
        return
    print(message, file=sys.stderr, flush=True)


def _synthesize_to_wav(
    *,
    pipeline: object,
    text: str,
    voice: str,
    output_path: str,
    max_chars: int,
    quiet: bool,
) -> Path:
    text = preprocess_text(text)
    total_written_chunks = 0

    def audio_iter():
        nonlocal total_written_chunks
        last_chunk_index = 0
        for chunk_index, total_chunks, segment_index, audio in iter_synthesize_audio(
            pipeline, text, voice, max_chars_per_chunk=max_chars
        ):
            if chunk_index != last_chunk_index:
                _print_progress(
                    f"Generating audio: chunk {chunk_index}/{total_chunks}",
                    quiet=quiet,
                )
                last_chunk_index = chunk_index
                total_written_chunks += 1
            if not quiet and (segment_index == 1 or segment_index % 10 == 0):
                msg = (
                    f"Generating audio: chunk {chunk_index}/{total_chunks}, "
                    f"segment {segment_index}"
                )
                _print_progress(
                    msg,
                    quiet=quiet,
                )
            yield audio

    out = write_wav_stream(output_path, audio_iter(), DEFAULT_SAMPLE_RATE)
    if not quiet and total_written_chunks <= 1:
        _print_progress("Generating audio: done", quiet=quiet)
    return out


def _run_text(args: argparse.Namespace) -> int:
    pipeline = create_pipeline(args.lang)
    text = _read_text_from_args(args.text, args.file)

    out = _synthesize_to_wav(
        pipeline=pipeline,
        text=text,
        voice=args.voice,
        output_path=args.output,
        max_chars=args.max_chars,
        quiet=bool(args.quiet),
    )
    print(str(out))
    return 0


def _run_url(args: argparse.Namespace) -> int:
    pipeline = create_pipeline(args.lang)
    _print_progress(f"Fetching URL: {args.url}", quiet=bool(args.quiet))
    page = extract_text_from_url(args.url, insecure=bool(args.insecure))
    _print_progress("Extracting readable text: done", quiet=bool(args.quiet))

    cleaned_text = preprocess_text(page.text)

    if not bool(args.no_save_text):
        text_path = (
            Path(args.save_text) if args.save_text else Path(args.output).with_suffix(".txt")
        )
        text_path.parent.mkdir(parents=True, exist_ok=True)
        text_path.write_text(cleaned_text, encoding="utf-8")
        _print_progress(f"Saved extracted text: {text_path}", quiet=bool(args.quiet))

    out = _synthesize_to_wav(
        pipeline=pipeline,
        text=cleaned_text,
        voice=args.voice,
        output_path=args.output,
        max_chars=args.max_chars,
        quiet=bool(args.quiet),
    )
    print(str(out))
    return 0


def _run_video(args: argparse.Namespace) -> int:
    quiet = bool(args.quiet)
    _print_progress(f"Fetching audio: {args.url}", quiet=quiet)

    def hook(status: dict) -> None:
        phase = status.get("status")
        if phase == "downloading":
            pct = status.get("_percent_str", "").strip()
            speed = status.get("_speed_str", "").strip()
            if pct:
                _print_progress(f"Downloading: {pct} {speed}".rstrip(), quiet=quiet)
        elif phase == "finished":
            _print_progress("Downloading: done, extracting audio…", quiet=quiet)

    out = download_audio(
        args.url,
        args.output,
        audio_format=args.audio_format,
        audio_quality=args.quality,
        quiet=quiet,
        progress_hook=hook,
    )
    print(str(out))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voice-transfer")
    sub = parser.add_subparsers(dest="command", required=True)

    p_text = sub.add_parser("text", help="Synthesize audio from input text")
    p_text.add_argument("text", nargs="?", help="Text to synthesize")
    p_text.add_argument("--file", help="Read text from a UTF-8 file")
    p_text.add_argument("--lang", default="a", help="Kokoro language code")
    p_text.add_argument("--voice", default="af_heart", help="Kokoro voice id")
    p_text.add_argument("--output", default="out.wav", help="Output WAV path")
    p_text.add_argument("--quiet", action="store_true", help="Disable progress output")
    p_text.add_argument(
        "--max-chars",
        type=int,
        default=4000,
        help="Max characters per chunk before splitting",
    )
    p_text.set_defaults(func=_run_text)

    p_url = sub.add_parser("url", help="Fetch URL and synthesize extracted readable text")
    p_url.add_argument("url", help="Web page URL")
    p_url.add_argument("--lang", default="a", help="Kokoro language code")
    p_url.add_argument("--voice", default="af_heart", help="Kokoro voice id")
    p_url.add_argument("--output", default="out.wav", help="Output WAV path")
    p_url.add_argument("--quiet", action="store_true", help="Disable progress output")
    p_url.add_argument(
        "--insecure",
        action="store_true",
        help="Disable TLS certificate verification when fetching the URL",
    )
    p_url.add_argument(
        "--save-text",
        help="Save extracted text to a file (default: <output>.txt)",
    )
    p_url.add_argument(
        "--no-save-text",
        action="store_true",
        help="Do not save extracted text to disk",
    )
    p_url.add_argument(
        "--max-chars",
        type=int,
        default=4000,
        help="Max characters per chunk before splitting",
    )
    p_url.set_defaults(func=_run_url)

    p_yt = sub.add_parser(
        "video",
        help="Download audio track from a video URL (YouTube, Bilibili, and 1800+ yt-dlp sites)",
    )
    p_yt.add_argument("url", help="Video URL")
    p_yt.add_argument("--output", default="audio.mp3", help="Output audio path")
    p_yt.add_argument(
        "--format",
        dest="audio_format",
        default="mp3",
        choices=SUPPORTED_FORMATS,
        help="Audio codec to extract; 'best' keeps the original track without re-encoding",
    )
    p_yt.add_argument(
        "--quality",
        default="192",
        help="Preferred audio quality in kbps (ignored when --format best)",
    )
    p_yt.add_argument("--quiet", action="store_true", help="Disable progress output")
    p_yt.set_defaults(func=_run_video)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
