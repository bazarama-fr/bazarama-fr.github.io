#!/usr/bin/env python3
"""Find real IGN LiDAR HD tiles intersecting Delle (metadata only).

Primary source: IGN metadata WFS, queried in Lambert-93. Independent fallback:
the consolidated Theia STAC API. No point-cloud files are downloaded.
"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

WFS = "https://data.geopf.fr/wfs/ows"
WFS_LAYER = "IGNF_LIDAR-HD_METADONNEE:metadata"
STAC = "https://api.stac.teledetection.fr/search"
COLLECTION = "lidarhd"
BBOX_2154 = [1000932, 6717135, 1002879, 6720349]
BBOX_WGS84 = [6.998, 47.486, 7.026, 47.514]
PAGE_SIZE = 100
MAX_PAGES = 100
TIMEOUT = 45
HEADERS = {
    "User-Agent": "BAZARAMA-WORLD-IGN-preflight/2.2",
    "Accept": "application/geo+json, application/json",
}


def request_json(url: str, method: str = "GET", body: dict | None = None) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = dict(HEADERS)
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def wfs_query_all() -> tuple[list[dict], int]:
    features: list[dict] = []
    for page in range(MAX_PAGES):
        params = {
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
            "TYPENAMES": WFS_LAYER, "OUTPUTFORMAT": "application/json",
            "COUNT": str(PAGE_SIZE), "STARTINDEX": str(page * PAGE_SIZE),
            "BBOX": ",".join(map(str, BBOX_2154)) + ",EPSG:2154",
        }
        data = request_json(WFS + "?" + urllib.parse.urlencode(params))
        batch = data.get("features", [])
        features.extend(batch)
        if len(batch) < PAGE_SIZE:
            return features, page + 1
    raise RuntimeError(f"WFS pagination exceeded safety limit ({MAX_PAGES} pages)")


def stac_query_all() -> tuple[list[dict], int]:
    params = {
        "collections": COLLECTION,
        "bbox": ",".join(map(str, BBOX_WGS84)),
        "limit": str(PAGE_SIZE),
    }
    url = STAC + "?" + urllib.parse.urlencode(params)
    method, body = "GET", None
    features: list[dict] = []
    for page in range(MAX_PAGES):
        data = request_json(url, method, body)
        batch = data.get("features", data.get("items", []))
        features.extend(batch)
        next_link = next(
            (link for link in data.get("links", []) if link.get("rel") == "next"),
            None,
        )
        if not next_link:
            return features, page + 1
        url = urllib.parse.urljoin(url, next_link["href"])
        method = str(next_link.get("method", "GET")).upper()
        body = next_link.get("body") if method == "POST" else None
    raise RuntimeError(f"STAC pagination exceeded safety limit ({MAX_PAGES} pages)")


def chunk_url(url: str) -> str:
    prefix = "https://data.geopf.fr/telechargement/"
    if url.startswith(prefix):
        return url.replace(prefix, "https://data.geopf.fr/chunk/telechargement/", 1)
    return url


def summarize_feature(feature: dict, source: str) -> dict:
    props = feature.get("properties") or {}
    assets = feature.get("assets") or {}
    links = {}
    for key in ("url_npl", "url_mnt", "url_mns", "url_mnh"):
        value = props.get(key)
        if isinstance(value, str) and value.startswith("http"):
            links[key] = chunk_url(value)
    for key, asset in assets.items():
        href = asset.get("href") if isinstance(asset, dict) else None
        if href:
            links[key] = chunk_url(href)
    return {
        "source": source,
        "id": feature.get("id") or props.get("name"),
        "properties": props,
        "download_links": links,
        "geometry": feature.get("geometry"),
    }


def canonical_tile_key(tile: dict) -> str:
    """Prefer the actual COPC filename so WFS and STAC duplicates collapse."""
    links = tile.get("download_links", {})
    candidates = [links.get("url_npl"), *links.values()]
    for candidate in candidates:
        if isinstance(candidate, str) and ".copc.laz" in candidate.lower():
            return candidate.split("?", 1)[0].rsplit("/", 1)[-1].lower()
    return str(tile.get("id"))

def main() -> int:
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "area": {"name": "Delle, Territoire de Belfort",
                 "bbox_wgs84": BBOX_WGS84, "bbox_epsg_2154": BBOX_2154},
        "sources": {}, "tiles": [],
        "warning": (
            "Metadata match is not proof of a valid download. Verify HTTP status, "
            "file integrity, CRS, vertical datum, classes, acquisition date and licence."
        ),
    }
    try:
        features, pages = wfs_query_all()
        report["sources"]["ign_wfs"] = {
            "url": WFS, "layer": WFS_LAYER, "bbox_crs": "EPSG:2154",
            "status": "ok", "number_returned": len(features), "pages_read": pages,
        }
        report["tiles"].extend(summarize_feature(f, "IGN_WFS") for f in features)
    except Exception as exc:
        report["sources"]["ign_wfs"] = {
            "status": "error", "error": f"{type(exc).__name__}: {exc}"}

    try:
        features, pages = stac_query_all()
        report["sources"]["theia_stac"] = {
            "url": STAC, "collection": COLLECTION, "status": "ok",
            "number_returned": len(features), "pages_read": pages,
        }
        seen = {canonical_tile_key(tile) for tile in report["tiles"]}
        for feature in features:
            tile = summarize_feature(feature, "THEIA_STAC")
            key = canonical_tile_key(tile)
            if key not in seen:
                report["tiles"].append(tile)
                seen.add(key)
    except Exception as exc:
        report["sources"]["theia_stac"] = {
            "status": "error", "error": f"{type(exc).__name__}: {exc}"}

    report["tile_count"] = len(report["tiles"])
    report["unique_copc_tile_count"] = len({canonical_tile_key(tile) for tile in report["tiles"] if canonical_tile_key(tile) != "None"})
    report["point_cloud_link_count"] = sum(
        1 for tile in report["tiles"]
        if "url_npl" in tile.get("download_links", {})
        or any("copc" in str(v).lower() or "laz" in str(v).lower()
               for v in tile.get("download_links", {}).values())
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["tile_count"] else 1


if __name__ == "__main__":
    sys.exit(main())
