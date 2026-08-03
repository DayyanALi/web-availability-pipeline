# Government Web Availability Pipeline

A reproducible Python pipeline for collecting, validating, and analyzing internal-link availability on public government websites.

## What it does

- Crawls internal HTTP(S) links up to a configurable depth.
- Stores crawl state in SQLite so interrupted runs can resume.
- Records URL, parent URL, HTTP status, and crawl depth in CSV.
- Queries Common Crawl metadata as a complementary historical source.
- Produces depth-level availability summaries for analysis.

The underlying research workflow processed more than 7.2 million links across 32 national government domains. This repository contains only a small public sample and the reusable pipeline code.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run a small crawl

```bash
python -m src.cli crawl --seed-file data/sample_seed_urls.csv --output-dir data/output --max-depth 2
python -m src.cli summarize --input data/output/example.gov/crawl_results.csv
```

Use only public sites you are authorized to crawl. Respect `robots.txt`, site terms, and rate limits.

## Repository layout

- `src/crawler.py`: asynchronous, same-domain crawler with resumable SQLite state.
- `src/commoncrawl.py`: Common Crawl Index API client.
- `src/data_processing.py`: validation and depth-level summaries.
- `data/`: small public inputs and derived sample output.
- `tests/`: URL and status-classification tests.

## Data fields

| Field | Description |
| --- | --- |
| `url` | Crawled URL after normalization |
| `parent_url` | Page from which the URL was discovered |
| `status` | HTTP status code or crawl error label |
| `depth` | Number of internal-link hops from the seed URL |