from __future__ import annotations

import ctypes.util
import os
import platform
import re
import wave
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

DEFAULT_SAMPLE_RATE = 24000


def ensure_espeak_available() -> None:
    configured = os.environ.get("PHONEMIZER_ESPEAK_LIBRARY")
    if configured and Path(configured).exists():
        return

    try:
        import espeakng_loader

        lib = Path(espeakng_loader.get_library_path())
        data = Path(espeakng_loader.get_data_path())
        if lib.exists():
            os.environ.setdefault("PHONEMIZER_ESPEAK_LIBRARY", str(lib))
        if data.exists():
            os.environ.setdefault("PHONEMIZER_ESPEAK_DATA_PATH", str(data))
        if lib.exists():
            return
    except Exception:
        pass

    if ctypes.util.find_library("espeak-ng") or ctypes.util.find_library("espeak"):
        return

    system = platform.system().lower()
    if "darwin" in system or "mac" in system:
        hint = "brew install espeak-ng"
    elif "linux" in system:
        hint = "sudo apt-get install espeak-ng"
    else:
        hint = "Install espeak-ng"

    raise RuntimeError(
        "Missing dependency: espeak-ng shared library. "
        f"Install it first (e.g. {hint}) or set PHONEMIZER_ESPEAK_LIBRARY."
    )


def create_pipeline(lang_code: str) -> Any:
    ensure_espeak_available()
    from kokoro import KPipeline  # type: ignore

    return KPipeline(lang_code=lang_code, repo_id="hexgrad/Kokoro-82M")


_SUPERSCRIPT_DIGITS_RE = re.compile(r"[\u00B9\u00B2\u00B3\u2070-\u2079]+")
_BRACKETED_NUMBER_RE = re.compile(r"\[\s*\d+\s*\]")
_BRACKET_NUMBER_BLOCK_RE = re.compile(r"(?m)^\[\s*\n\s*\d+\s*\n\]\s*$\n?")


def preprocess_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _BRACKET_NUMBER_BLOCK_RE.sub("", normalized)
    normalized = _BRACKETED_NUMBER_RE.sub("", normalized)
    normalized = _SUPERSCRIPT_DIGITS_RE.sub("", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def chunk_text(text: str, max_chars: int) -> list[str]:
    normalized = preprocess_text(text)
    normalized = "\n".join(line.rstrip() for line in normalized.splitlines()).strip()
    if not normalized:
        return []

    if max_chars <= 0:
        return [normalized]

    paragraphs = [p.strip() for p in normalized.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    def flush_current() -> None:
        nonlocal current, current_len
        if not current:
            return
        chunks.append("\n\n".join(current))
        current = []
        current_len = 0

    def split_long_paragraph(paragraph: str) -> list[str]:
        paragraph = paragraph.strip()
        if len(paragraph) <= max_chars:
            return [paragraph]

        sentences = [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+", paragraph) if s.strip()]
        if len(sentences) <= 1:
            return [paragraph[i : i + max_chars] for i in range(0, len(paragraph), max_chars)]

        parts: list[str] = []
        buf: list[str] = []
        buf_len = 0
        for s in sentences:
            if len(s) > max_chars:
                if buf:
                    parts.append(" ".join(buf))
                    buf = []
                    buf_len = 0
                parts.extend([s[i : i + max_chars] for i in range(0, len(s), max_chars)])
                continue

            sep = 1 if buf else 0
            if buf and buf_len + sep + len(s) > max_chars:
                parts.append(" ".join(buf))
                buf = [s]
                buf_len = len(s)
            else:
                if buf:
                    buf_len += sep
                buf.append(s)
                buf_len += len(s)

        if buf:
            parts.append(" ".join(buf))

        return parts

    for p in paragraphs:
        if len(p) > max_chars:
            flush_current()
            chunks.extend(split_long_paragraph(p))
            continue

        sep_len = 2 if current else 0
        if current and current_len + sep_len + len(p) > max_chars:
            flush_current()

        if current:
            current_len += 2
        current.append(p)
        current_len += len(p)

    flush_current()

    return chunks


def _iter_pipeline_audio(pipeline: Any, text: str, voice: str) -> Iterable[np.ndarray]:
    try:
        generator = pipeline(text, voice=voice, split_pattern=r"\n+")
    except TypeError:
        generator = pipeline(text, voice=voice)
    for _i, (_gs, _ps, audio) in enumerate(generator):
        yield np.asarray(audio, dtype=np.float32)


def iter_synthesize_audio(
    pipeline: Any,
    text: str,
    voice: str,
    *,
    max_chars_per_chunk: int = 4000,
) -> Iterable[tuple[int, int, int, np.ndarray]]:
    chunks = chunk_text(text, max_chars=max_chars_per_chunk)
    if not chunks:
        raise ValueError("Empty text input.")

    total = len(chunks)
    for chunk_index, chunk in enumerate(chunks, start=1):
        segment_iter = _iter_pipeline_audio(pipeline, chunk, voice=voice)
        for segment_index, audio in enumerate(segment_iter, start=1):
            yield chunk_index, total, segment_index, audio


def synthesize_audio(
    pipeline: Any,
    text: str,
    voice: str,
    *,
    max_chars_per_chunk: int = 4000,
) -> np.ndarray:
    chunks = chunk_text(text, max_chars=max_chars_per_chunk)
    if not chunks:
        raise ValueError("Empty text input.")

    parts: list[np.ndarray] = []
    for chunk in chunks:
        for audio in _iter_pipeline_audio(pipeline, chunk, voice=voice):
            parts.append(audio)

    if not parts:
        raise RuntimeError("No audio segments were produced.")

    return np.concatenate(parts, axis=0)


def write_wav(output_path: str | os.PathLike[str], audio: np.ndarray, sample_rate: int) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, sample_rate)
    return path


def write_wav_stream(
    output_path: str | os.PathLike[str],
    audio_iter: Iterable[np.ndarray],
    sample_rate: int,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)

        wrote_any = False
        for audio in audio_iter:
            if audio.size == 0:
                continue
            pcm16 = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16)
            wav_file.writeframes(pcm16.tobytes())
            wrote_any = True

    if not wrote_any:
        raise RuntimeError("No audio segments were produced.")

    return path
