#!/usr/bin/env python3
"""Find real IGN LiDAR HD tiles intersecting the Delle area.

Primary source: IGN WFS metadata layer.
Fallback: consolidated MTD STAC catalogue.
Standard library only; metadata discovery only, no point-cloud download.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

WFS = "https://data.geopf.fr/wfs/ows"
WFS_LAYER = "IGNF_LIDAR-HD_METADONNEE:metadata"
STAC = "https://api.stac.teledetection.fr/search"
COLLECTION = "lidarhd"
# Small town-centre AOI in WGS84 (west, south, east, north).
BBOX = [6.998, 47.486, 7.026, 47.514]
TIMEOUT = 45
HEADERS = {"User-Agent": "BAZARAMA-WORLD-IGN-preflight/2.0", "Accept": "application/geo+json, application/json"}

def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))

def wfs_query() -> dict:
    params = {
        "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
        "TYPENAMES": WFS_LAYER, "OUTPUTFORMAT": "application/json",
        "COUNT": "100",
        "BBOX": ",".join(map(str, BBOX)) + ",urn:ogc:def:crs:OGC:1.3:CRS84",
    }
    return get_json(WFS + "?" + urllib.parse.urlencode(params))

def stac_query() -> dict:
    params = {
        "collections": COLLECTION,
        "bbox": ",".join(map(str, BBOX)),
        "limit": "100",
    }
    return get_json(STAC + "?" + urllib.parse.urlencode(params))

def summarize_feature(feature: dict, source: str) -> dict:
    props = feature.get("properties") or {}
    assets = feature.get("assets") or {}
    links = {}
    for key in ("url_npl", "url_mnt", "url_mns", "url_mnh", "url"):
        value = props.get(key)
        if isinstance(value, str) and value.startswith("http"):
            links[key] = value
    for key, asset in assets.items():
        href = asset.get("href") if isinstance(asset, dict) else None
        if href:
            links[key] = href
    return {
        "source": source,
        "id": feature.get("id") or props.get("name"),
        "properties": props,
        "download_links": links,
        "geometry": feature.get("geometry"),
    }

def main() -> int:
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "area": {"name": "Delle, Territoire de Belfort", "bbox_wgs84": BBOX},
        "sources": {},
        "tiles": [],
        "warning": "Catalogue matches are not proof of a valid downloadable file. Verify URL, HTTP status, file integrity, CRS, vertical datum, classes and licence before processing.",
    }
    try:
        data = wfs_query()
        features = data.get("features", [])
        report["sources"]["ign_wfs"] = {
            "url": WFS, "layer": WFS_LAYER, "status": "ok",
            "number_returned": len(features),
        }
        report["tiles"].extend(summarize_feature(f, "IGN_WFS") for f in features)
    except Exception as exc:
        report["sources"]["ign_wfs"] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}

    # STAC is an independent fallback and cross-check, not an assumed mirror.
    try:
        data = stac_query()
        features = data.get("features", [])
        report["sources"]["mtd_stac"] = {
            "url": STAC, "collection": COLLECTION, "status": "ok",
            "number_returned": len(features),
        }
        seen = {(t.get("id"), json.dumps(t.get("download_links", {}), sort_keys=True)) for t in report["tiles"]}
        for feature in features:
            tile = summarize_feature(feature, "MTD_STAC")
            key = (tile.get("id"), json.dumps(tile.get("download_links", {}), sort_keys=True))
            if key not in seen:
                report["tiles"].append(tile)
                seen.add(key)
    except Exception as exc:
        report["sources"]["mtd_stac"] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}

    report["tile_count"] = len(report["tiles"])
    report["has_point_cloud_url"] = any(
        any(k in tile.get("download_links", {}) for k in ("url_npl", "url", "data", "pointcloud"))
        for tile in report["tiles"]
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["tile_count"] else 1

if __name__ == "__main__":
    sys.exit(main())
