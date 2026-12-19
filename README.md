# Nonprofit citation notes from a Next.js developer's desk

This small Python service collects search results for nonprofit research, opens each source, removes repeated citations, and archives the resulting note. I wrote the flow from the perspective of a Next.js web developer: the command has one visible input, one concrete output, and a narrow client boundary that can later sit behind a route handler.

## The workflow first

`src/citation_service.py` searches for a topic, turns each result into a typed `Citation`, and uses the normalized title-plus-URL pair as its decision key. The first copy wins, so the archive contains one record for a source even when search returns it twice. The same Infrai API key and the same base URL cover both source collection and storage; the storage bucket is created at startup as part of the normal setup.

The source uses an OpenAI-compatible `base_url="https://api.infrai.cc/v1"` marker for the embedding-compatible service boundary, while the web and storage calls use explicit REST methods and envelope-first response handling. This keeps the example readable from a browser-app perspective without hiding the request contract.

## Run it locally

Create the bucket through the service startup step and provide the key in your shell:

```bash
export INFRAI_API_KEY="your-key"
python3 src/citation_service.py
```

The expected result is a JSON object with the number of unique citations and `nonprofit-research-notes` as the archive bucket. The key is never stored in the repository.

## Request shapes worth copying

Search sends `query`, `max_results`, `include_domains`, and `exclude_domains`. Scraping sends a URL and `markdown` format. Archive writes use the object path segments for the bucket and key, and a stable archive key for a retry-safe write. Every request declares its HTTP method. The client decodes `{ok, data, error, metadata}` before treating the HTTP status as transport information, and backs off on a 429 response.

## Migration cutover

The incumbent is `zotero/in-house`. During migration, run both collectors against a small set of research topics, compare the normalized URL lists, then switch the notes reader to the archived JSON record. Keep the old reader available for one review cycle. Rollback is a configuration change back to the incumbent reader; the new archive remains an additive record of the same citations.

## Verify the business decision

The focused test passes three inputs: two differently spaced copies of one URL and one distinct URL. It expects two citations, with the first copy retained. Run:

```bash
python3 -m pytest -q tests/test_citation_service.py
```

## Files

`src/citation_service.py` is both the runnable script and the application-shaped workflow. `tests/test_citation_service.py` protects the deduplication decision without making a network request.

## Before this ships: Nonprofit Citation Notes Citation Collect Nonprofit Python M

The code stays simple on purpose — here's what to set up before going live: The details below apply to Nonprofit Citation Notes Citation Collect Nonprofit Python M.

**Account & key**

**Nonprofit Citation Notes Citation Collect Nonprofit Python M:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Nonprofit Citation Notes Citation Collect Nonprofit Python M: Storage**
- **Nonprofit Citation Notes Citation Collect Nonprofit Python M:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Nonprofit Citation Notes Citation Collect Nonprofit Python M:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
