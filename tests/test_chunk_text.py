import pytest

from voice_transfer.tts import chunk_text, preprocess_text, synthesize_audio


def test_chunk_text_empty() -> None:
    assert chunk_text("", max_chars=10) == []
    assert chunk_text("   \n\n  ", max_chars=10) == []


def test_chunk_text_no_split() -> None:
    assert chunk_text("hello", max_chars=10) == ["hello"]


def test_chunk_text_splits_paragraphs() -> None:
    text = "aaa\n\nbbbb\n\nccccc"
    chunks = chunk_text(text, max_chars=7)
    assert chunks == ["aaa", "bbbb", "ccccc"]


def test_synthesize_audio_rejects_empty() -> None:
    with pytest.raises(ValueError):
        synthesize_audio(object(), "", "af_heart")


def test_preprocess_text_removes_bracketed_footnotes() -> None:
    text = "Hello[8]\n\n[\n8\n]\nWorld¹"
    assert preprocess_text(text) == "Hello\n\nWorld"
