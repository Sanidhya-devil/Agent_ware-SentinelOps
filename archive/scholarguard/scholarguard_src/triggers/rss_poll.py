"""Scheduled arXiv RSS / Atom feed polling."""

from pathlib import Path
from typing import Optional
import feedparser
import httpx


DEFAULT_ARXIV_FEED = "https://rss.arxiv.org/rss/cs.AI"


def poll_arxiv_feed(feed_url: str = DEFAULT_ARXIV_FEED, inbox_dir: str = "workspace/inbox", limit: int = 3) -> list[Path]:
    """Fetch recent feed entries and save summaries/PDF links to inbox."""
    inbox = Path(inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)
    saved_files: list[Path] = []

    feed = feedparser.parse(feed_url)
    for entry in feed.entries[:limit]:
        title = entry.get("title", "Unknown")
        summary = entry.get("summary", "")
        link = entry.get("link", "")
        arxiv_id = entry.get("id", "").split("/")[-1]

        clean_title = "".join(c for c in title if c.isalnum() or c in " _-")[:40].strip()
        filename = f"arxiv_{clean_title}_{arxiv_id}.txt"
        file_path = inbox / filename

        content = f"Title: {title}\nArXiv ID: {arxiv_id}\nLink: {link}\n\nAbstract:\n{summary}\n"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        saved_files.append(file_path)

    return saved_files
