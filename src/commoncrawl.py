from __future__ import annotations

import json
import time
from pathlib import Path

import requests


class CommonCrawlClient:
    def __init__(self, delay_seconds: float = 1.0, timeout_seconds: int = 30):
        self.delay_seconds = delay_seconds
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "GovernmentWebAvailabilityResearch/1.0"})

    def indices_for_year(self, year: int) -> list[str]:
        response = self.session.get("https://index.commoncrawl.org/collinfo.json", timeout=self.timeout_seconds)
        response.raise_for_status()
        return sorted(item["id"] for item in response.json() if item["id"].startswith(f"CC-MAIN-{year}"))

    def metadata_for_domain(self, domain: str, years: list[int]) -> list[dict]:
        records: dict[str, dict] = {}
        for year in years:
            for index in self.indices_for_year(year):
                endpoint = f"https://index.commoncrawl.org/{index}-index?url={domain}/*&output=json"
                response = self.session.get(endpoint, timeout=self.timeout_seconds)
                if response.status_code != 200:
                    continue
                for line in response.text.splitlines():
                    item = json.loads(line)
                    url = item.get("url")
                    if url and url not in records:
                        records[url] = {
                            "url": url,
                            "status": item.get("status"),
                            "mime": item.get("mime"),
                            "timestamp": item.get("timestamp"),
                            "warc_filename": item.get("filename"),
                        }
                time.sleep(self.delay_seconds)
        return list(records.values())

    def write_metadata(self, domain: str, years: list[int], output_file: Path) -> Path:
        records = self.metadata_for_domain(domain, years)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")
        return output_file