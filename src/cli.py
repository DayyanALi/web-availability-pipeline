from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from urllib.parse import urlparse

from .commoncrawl import CommonCrawlClient
from .crawler import CrawlConfig, WebsiteCrawler
from .data_processing import write_summary


def seed_urls(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()[1:] if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Government web availability research pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    crawl = subparsers.add_parser("crawl")
    crawl.add_argument("--seed-file", type=Path, required=True)
    crawl.add_argument("--output-dir", type=Path, required=True)
    crawl.add_argument("--max-depth", type=int, default=2)

    summarize = subparsers.add_parser("summarize")
    summarize.add_argument("--input", type=Path, required=True)

    archive = subparsers.add_parser("commoncrawl")
    archive.add_argument("--domain", required=True)
    archive.add_argument("--years", nargs="+", type=int, required=True)
    archive.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "crawl":
        for url in seed_urls(args.seed_file):
            domain = urlparse(url).netloc.replace(".", "_")
            crawler = WebsiteCrawler(url, args.output_dir / domain, CrawlConfig(max_depth=args.max_depth))
            print(asyncio.run(crawler.run()))
    elif args.command == "summarize":
        print(write_summary(args.input))
    else:
        print(CommonCrawlClient().write_metadata(args.domain, args.years, args.output))


if __name__ == "__main__":
    main()