#!/usr/bin/env python3
"""Check availability and basic HTTP metadata for COPC links in a coverage JSON."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def probe(url: str) -> dict:
    headers = {"User-Agent": "BAZARAMA-WORLD-asset-probe/1.0", "Range": "bytes=0-0"}
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            first_byte = response.read(1)
            return {
                "status": response.status,
                "content_type": response.headers.get("Content-Type"),
                "content_length": response.headers.get("Content-Length"),
                "content_range": response.headers.get("Content-Range"),
                "accept_ranges": response.headers.get("Accept-Ranges"),
                "final_url": response.geturl(),
                "range_probe_received_byte": bool(first_byte),
            }
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "error": str(exc), "final_url": exc.geturl()}
    except Exception as exc:
        return {"status": None, "error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path("asset-probe.json"))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))

    urls = {}
    for tile in manifest.get("tiles", []):
        links = tile.get("download_links", {})
        url = links.get("url_npl")
        if not url:
            url = next((value for value in links.values()
                        if isinstance(value, str) and ".copc.laz" in value.lower()), None)
        if url:
            urls[url.split("?", 1)[0].rsplit("/", 1)[-1]] = url

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(probe, urls.values()))

    assets = []
    for (filename, url), result in zip(urls.items(), results):
        assets.append({"filename": filename, "url": url, **result})

    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "unique_copc_urls_checked": len(assets),
        "http_200_or_206": sum(item.get("status") in (200, 206) for item in assets),
        "http_errors_or_unavailable": sum(item.get("status") not in (200, 206) for item in assets),
        "assets": assets,
        "note": "A one-byte HTTP range probe checks reachability only; it does not download or validate the complete COPC file.",
    }
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if assets and report["http_200_or_206"] == len(assets) else 1


if __name__ == "__main__":
    raise SystemExit(main())
