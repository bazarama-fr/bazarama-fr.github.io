#!/usr/bin/env python3
"""Download a bounded, paginated BD TOPO building-footprint extract from IGN WFS.

The extract is a vector baseline only. Roof geometry must still be measured from
class-6 LiDAR points; this script never invents roofs or façade textures.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://data.geopf.fr/wfs/ows"
LAYER = "BDTOPO_V3:batiment"


def fetch_page(bbox: str, start: int, count: int, timeout: int) -> dict:
    params = {
        "SERVICE": "WFS",
        "VERSION": "2.0.0",
        "REQUEST": "GetFeature",
        "TYPENAMES": LAYER,
        "SRSNAME": "CRS:84",
        "BBOX": f"{bbox},CRS:84",
        "COUNT": str(count),
        "STARTINDEX": str(start),
        "OUTPUTFORMAT": "application/json",
    }
    url = BASE_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url, headers={"User-Agent": "BAZARAMA-WORLD-prototype/0.1",
                      "Accept": "application/geo+json, application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read()
        if response.status != 200:
            raise RuntimeError(f"WFS HTTP {response.status}")
    data = json.loads(payload)
    if not isinstance(data, dict) or "features" not in data:
        raise RuntimeError("WFS response is not a GeoJSON FeatureCollection")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", default="6.998,47.486,7.026,47.514",
                        help="WGS84 west,south,east,north (default: Delle sample AOI)")
    parser.add_argument("--out", type=Path, default=Path("build/delle-buildings.geojson"))
    parser.add_argument("--page-size", type=int, default=500)
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()

    try:
        coords = [float(v) for v in args.bbox.split(",")]
        if len(coords) != 4 or coords[0] >= coords[2] or coords[1] >= coords[3]:
            raise ValueError
    except ValueError:
        parser.error("--bbox must be west,south,east,north with increasing bounds")
    if not 1 <= args.page_size <= 1000 or args.max_pages < 1:
        parser.error("--page-size must be 1..1000 and --max-pages must be positive")

    features = []
    matched = None
    pages = 0
    try:
        for page in range(args.max_pages):
            data = fetch_page(args.bbox, page * args.page_size,
                              args.page_size, args.timeout)
            pages += 1
            features.extend(data["features"])
            matched = data.get("totalFeatures", data.get("numberMatched", matched))
            if len(data["features"]) < args.page_size:
                break
            time.sleep(0.15)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError,
            RuntimeError, OSError) as exc:
        print(json.dumps({"success": False, "error": str(exc),
                          "pages_completed": pages,
                          "features_received": len(features)}, ensure_ascii=False),
              file=sys.stderr)
        return 2

    output = {
        "type": "FeatureCollection",
        "name": "BDTOPO_V3:batiment",
        "crs": {"type": "name", "properties": {"name": "CRS:84"}},
        "features": features,
        "metadata": {
            "source": BASE_URL,
            "layer": LAYER,
            "bbox_wgs84": coords,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "pages": pages,
            "feature_count": len(features),
            "reported_total": matched,
            "truncated_by_max_pages": pages == args.max_pages and len(features) == args.page_size * args.max_pages,
            "limitations": [
                "Building footprints and attributes only; not roof meshes.",
                "Use class-6 LiDAR points to derive measured roof planes and ridges.",
                "No façade imagery or photorealistic textures are provided by this extract."
            ]
        }
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"success": True, **output["metadata"],
                      "output": str(args.out)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
