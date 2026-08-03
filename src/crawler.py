from __future__ import annotations

import asyncio
import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urldefrag, urljoin, urlparse

import aiohttp
from bs4 import BeautifulSoup

IGNORED_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".zip", ".rar", ".exe",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}


@dataclass(frozen=True)
class CrawlConfig:
    max_depth: int = 3
    concurrency: int = 4
    timeout_seconds: int = 20
    max_retries: int = 3
    user_agent: str = "GovernmentWebAvailabilityResearch/1.0"


def normalize_url(url: str, base_url: str) -> str | None:
    candidate, _ = urldefrag(urljoin(base_url, url.strip()))
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if any(parsed.path.lower().endswith(ext) for ext in IGNORED_EXTENSIONS):
        return None
    return candidate


def is_same_domain(url: str, seed_url: str) -> bool:
    return urlparse(url).netloc.lower() == urlparse(seed_url).netloc.lower()


def classify_status(status: int | str | None) -> str:
    if isinstance(status, int):
        return "down" if status >= 400 else "available"
    return "down" if status else "unknown"


class WebsiteCrawler:
    def __init__(self, seed_url: str, output_dir: Path, config: CrawlConfig | None = None):
        normalized = normalize_url(seed_url, seed_url)
        if normalized is None:
            raise ValueError(f"Invalid seed URL: {seed_url}")
        self.seed_url = normalized
        self.output_dir = output_dir
        self.config = config or CrawlConfig()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.state_db = self.output_dir / "crawl_state.sqlite3"
        self.results_file = self.output_dir / "crawl_results.csv"
        self._initialize_state()

    def _connection(self) -> sqlite3.Connection:
        return sqlite3.connect(self.state_db)

    def _initialize_state(self) -> None:
        with self._connection() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS visited (url TEXT PRIMARY KEY, status TEXT, depth INTEGER)")
            conn.execute("CREATE TABLE IF NOT EXISTS queue (url TEXT PRIMARY KEY, parent_url TEXT, depth INTEGER)")

    def _enqueue(self, rows: Iterable[tuple[str, str | None, int]]) -> None:
        with self._connection() as conn:
            conn.executemany("INSERT OR IGNORE INTO queue (url, parent_url, depth) VALUES (?, ?, ?)", rows)

    def _next_batch(self) -> list[tuple[str, str | None, int]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT url, parent_url, depth FROM queue ORDER BY depth, url LIMIT ?",
                (self.config.concurrency,),
            ).fetchall()
            conn.executemany("DELETE FROM queue WHERE url = ?", [(row[0],) for row in rows])
        return rows

    def _visited(self, url: str) -> bool:
        with self._connection() as conn:
            return conn.execute("SELECT 1 FROM visited WHERE url = ?", (url,)).fetchone() is not None

    def _record(self, url: str, parent_url: str | None, status: int | str, depth: int) -> None:
        with self._connection() as conn:
            conn.execute("INSERT OR REPLACE INTO visited (url, status, depth) VALUES (?, ?, ?)", (url, str(status), depth))
        write_header = not self.results_file.exists()
        with self.results_file.open("a", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["url", "parent_url", "status", "depth"])
            if write_header:
                writer.writeheader()
            writer.writerow({"url": url, "parent_url": parent_url or "", "status": status, "depth": depth})

    async def _fetch(self, session: aiohttp.ClientSession, url: str) -> tuple[int | str, list[str]]:
        for attempt in range(self.config.max_retries):
            try:
                async with session.get(url, allow_redirects=True) as response:
                    text = await response.text(errors="ignore")
                    links = [tag["href"] for tag in BeautifulSoup(text, "html.parser").find_all("a", href=True)]
                    return response.status, links
            except (aiohttp.ClientError, asyncio.TimeoutError):
                if attempt == self.config.max_retries - 1:
                    return "timeout", []
                await asyncio.sleep(2 ** attempt)
        return "error", []

    async def _crawl_url(self, session: aiohttp.ClientSession, url: str, parent_url: str | None, depth: int) -> None:
        if depth > self.config.max_depth or self._visited(url):
            return
        status, links = await self._fetch(session, url)
        self._record(url, parent_url, status, depth)
        if depth == self.config.max_depth or not is_same_domain(url, self.seed_url):
            return
        candidates = []
        for link in links:
            normalized = normalize_url(link, url)
            if normalized and is_same_domain(normalized, self.seed_url) and not self._visited(normalized):
                candidates.append((normalized, url, depth + 1))
        self._enqueue(candidates)

    async def run(self) -> Path:
        if not self._visited(self.seed_url):
            self._enqueue([(self.seed_url, None, 0)])
        timeout = aiohttp.ClientTimeout(total=self.config.timeout_seconds)
        headers = {"User-Agent": self.config.user_agent}
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            while batch := self._next_batch():
                await asyncio.gather(*(self._crawl_url(session, *item) for item in batch))
        return self.results_file