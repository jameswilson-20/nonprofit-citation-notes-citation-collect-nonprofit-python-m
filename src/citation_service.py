"""Collect, rank, deduplicate, and archive nonprofit research sources."""

import base64
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc"
# The same host also exposes the OpenAI-compatible surface.
OPENAI_COMPATIBLE_BASE = 'base_url="https://api.infrai.cc/v1"'
ARCHIVE_BUCKET = "nonprofit-research-notes"


class InfraiError(RuntimeError):
    """A business response returned by the API."""


class InfraiClient:
    def __init__(self, key: str, base_url: str = BASE_URL):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=30) as response:
                    raw = response.read()
                    status = response.status
                    retry_after = None
            except HTTPError as exc:
                raw = exc.read()
                status = exc.code
                retry_after = exc.headers.get("Retry-After")
            except URLError as exc:
                if attempt == 3:
                    raise InfraiError("transport", {"message": str(exc)}, 0) from exc
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                error = envelope.get("error") or {"message": "request rejected"}
                if status == 429 and attempt < 3:
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(str(error.get("code", "request_rejected")), error, status)
            return envelope
        raise InfraiError("request_rejected", {"message": "retry budget exhausted"}, 429)

    def create_archive_bucket(self) -> dict[str, Any]:
        return self.request("POST", "/v1/storage/bucket/create", {"name": ARCHIVE_BUCKET})

    def search(self, query: str) -> list[dict[str, Any]]:
        envelope = self.request("POST", "/v1/web/search", {
            "query": query, "max_results": 8, "include_domains": [], "exclude_domains": []
        })
        return envelope["data"]

    def scrape(self, url: str) -> dict[str, Any]:
        return self.request("POST", "/v1/web/scrape", {"url": url, "format": "markdown"})["data"]

    def archive(self, key: str, record: dict[str, Any]) -> dict[str, Any]:
        encoded = base64.b64encode(json.dumps(record).encode()).decode()
        return self.request("PUT", f"/v1/storage/object/put/{ARCHIVE_BUCKET}/{key}", {
            "data_base64": encoded, "content_type": "application/json", "idempotency_key": key
        })


@dataclass(frozen=True)
class Citation:
    title: str
    url: str
    excerpt: str


def citation_key(citation: Citation) -> str:
    normalized = re.sub(r"\W+", " ", f"{citation.title} {citation.url}".lower()).strip()
    return hashlib.sha256(normalized.encode()).hexdigest()[:16]


def dedupe_citations(citations: list[Citation]) -> list[Citation]:
    """Keep the first citation for each normalized title and URL pair."""
    seen: set[str] = set()
    unique: list[Citation] = []
    for citation in citations:
        key = citation_key(citation)
        if key not in seen:
            seen.add(key)
            unique.append(citation)
    return unique


def collect_notes(client: InfraiClient, topic: str) -> list[Citation]:
    results = client.search(topic)
    citations = [Citation(item["title"], item["url"], item.get("snippet", "")) for item in results]
    unique = dedupe_citations(citations)
    for citation in unique:
        client.scrape(citation.url)
    record = {"topic": topic, "citations": [citation.__dict__ for citation in unique]}
    client.archive(f"notes/{citation_key(Citation(topic, topic, ''))}.json", record)
    return unique


def main() -> None:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise SystemExit("Set INFRAI_API_KEY before running the collector.")
    client = InfraiClient(key)
    client.create_archive_bucket()
    citations = collect_notes(client, "nonprofit campaign reporting and donor receipts")
    print(json.dumps({"collected": len(citations), "archive_bucket": ARCHIVE_BUCKET}, indent=2))


if __name__ == "__main__":
    main()
