from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExtractedPage:
    url: str
    title: str | None
    text: str


def _download_html(url: str, *, insecure: bool, timeout_s: float) -> str:
    import httpx

    headers = {"User-Agent": "Mozilla/5.0 (voice-transfer)"}
    try:
        resp = httpx.get(
            url,
            headers=headers,
            follow_redirects=True,
            timeout=timeout_s,
            verify=not insecure,
        )
    except Exception as e:
        raise RuntimeError(f"Failed to download URL: {url} ({e})") from e

    try:
        resp.raise_for_status()
    except Exception as e:
        raise RuntimeError(f"Failed to download URL: {url} ({resp.status_code})") from e

    return resp.text


def extract_text_from_url(
    url: str,
    *,
    insecure: bool = False,
    timeout_s: float = 20.0,
) -> ExtractedPage:
    import trafilatura

    downloaded = _download_html(url, insecure=insecure, timeout_s=timeout_s)

    extracted = trafilatura.extract(
        downloaded,
        include_comments=False,
        include_tables=False,
        output_format="txt",
    )
    if not extracted:
        extracted = trafilatura.extract(
            downloaded,
            include_comments=False,
            include_tables=False,
            output_format="txt",
            favor_recall=True,
        )
    if not extracted:
        raise RuntimeError(f"Failed to extract readable text from URL: {url}")

    metadata = trafilatura.metadata.extract_metadata(downloaded)
    title = metadata.title if metadata else None

    return ExtractedPage(url=url, title=title, text=extracted.strip())
