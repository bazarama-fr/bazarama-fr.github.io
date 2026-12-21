#!/usr/bin/env python3
"""Find real IGN LiDAR HD tiles intersecting Delle (metadata only).

Primary source: IGN metadata WFS, queried in Lambert-93 as recommended by
IGN/INRAE examples. Independent fallback: consolidated Theia STAC API.
No point-cloud files are downloaded by this script.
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
# Delle town-centre AOI, transformed to RGF93 / Lambert-93 (EPSG:2154).
# Approximate 2 km x 3.2 km rectangle; coordinates are metres.
BBOX_2154 = [1000932, 6717135, 1002879, 6720349]
BBOX_WGS84 = [6.998, 47.486, 7.026, 47.514]
TIMEOUT = 45
HEADERS = {"User-Agent": "BAZARAMA-WORLD-IGN-preflight/2.1",
           "Accept": "application/geo+json, application/json"}

def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))

def wfs_query() -> dict:
    params = {
        "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
        "TYPENAMES": WFS_LAYER, "OUTPUTFORMAT": "application/json",
        "COUNT": "200",
        "BBOX": ",".join(map(str, BBOX_2154)) + ",EPSG:2154",
    }
    return get_json(WFS + "?" + urllib.parse.urlencode(params))

def stac_query() -> dict:
    params = {
        "collections": COLLECTION,
        "bbox": ",".join(map(str, BBOX_WGS84)),
        "limit": "200",
    }
    return get_json(STAC + "?" + urllib.parse.urlencode(params))

def chunk_url(url: str) -> str:
    # IGN's chunk context is recommended for large remote point-cloud access.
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

def main() -> int:
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "area": {"name": "Delle, Territoire de Belfort",
                 "bbox_wgs84": BBOX_WGS84,
                 "bbox_epsg_2154": BBOX_2154},
        "sources": {}, "tiles": [],
        "warning": "Metadata match is not proof of a valid download. Verify HTTP status, file integrity, CRS, vertical datum, classes, acquisition date and licence.",
    }
    try:
        data = wfs_query()
        features = data.get("features", [])
        report["sources"]["ign_wfs"] = {
            "url": WFS, "layer": WFS_LAYER, "bbox_crs": "EPSG:2154",
            "status": "ok", "number_returned": len(features),
        }
        report["tiles"].extend(summarize_feature(f, "IGN_WFS") for f in features)
    except Exception as exc:
        report["sources"]["ign_wfs"] = {
            "status": "error", "error": f"{type(exc).__name__}: {exc}"}

    try:
        data = stac_query()
        features = data.get("features", [])
        report["sources"]["theia_stac"] = {
            "url": STAC, "collection": COLLECTION, "status": "ok",
            "number_returned": len(features),
        }
        seen = {(t.get("id"), json.dumps(t.get("download_links", {}), sort_keys=True))
                for t in report["tiles"]}
        for feature in features:
            tile = summarize_feature(feature, "THEIA_STAC")
            key = (tile.get("id"), json.dumps(tile.get("download_links", {}), sort_keys=True))
            if key not in seen:
                report["tiles"].append(tile)
                seen.add(key)
    except Exception as exc:
        report["sources"]["theia_stac"] = {
            "status": "error", "error": f"{type(exc).__name__}: {exc}"}

    report["tile_count"] = len(report["tiles"])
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
