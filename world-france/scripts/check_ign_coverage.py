#!/usr/bin/env python3
"""Check current IGN Géoplateforme WFS LiDAR HD coverage around Delle.

Uses only Python's standard library. It does not download point clouds.
Run: python3 world-france/scripts/check_ign_coverage.py
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

BASE = "https://data.geopf.fr/wfs/ows"
# Approximate 2 km x 2 km starter area around Delle, in CRS84 (lon,lat).
BBOX = "6.998,47.486,7.026,47.514,urn:ogc:def:crs:OGC:1.3:CRS84"
TIMEOUT = 35
HEADERS = {"User-Agent": "BAZARAMA-WORLD-IGN-preflight/1.0"}

def request(params: dict[str, str]) -> bytes:
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        return response.read()

def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]

def main() -> int:
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "service": BASE,
        "area": {"name": "Delle, Territoire de Belfort", "bbox_crs84": BBOX},
        "capabilities_ok": False,
        "matching_layers": [],
        "checks": [],
        "warning": "A WFS tile hit is metadata evidence only; it does not prove that the LAZ/COPC download is valid.",
    }
    try:
        raw = request({"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetCapabilities"})
        root = ET.fromstring(raw)
        report["capabilities_ok"] = True
        names = []
        for element in root.iter():
            if local_name(element.tag) == "Name" and element.text:
                value = element.text.strip()
                if "LIDAR-HD" in value.upper() and ("DALLE" in value.upper() or "METADATA" in value.upper()):
                    names.append(value)
        report["matching_layers"] = sorted(set(names))
    except Exception as exc:
        report["capabilities_error"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    for layer in report["matching_layers"]:
        item = {"layer": layer}
        try:
            raw = request({
                "SERVICE": "WFS",
                "VERSION": "2.0.0",
                "REQUEST": "GetFeature",
                "TYPENAMES": layer,
                "RESULTTYPE": "hits",
                "BBOX": BBOX,
            })
            root = ET.fromstring(raw)
            item["response_root"] = local_name(root.tag)
            item["numberMatched"] = root.attrib.get("numberMatched") or root.attrib.get("numberOfFeatures")
            item["numberReturned"] = root.attrib.get("numberReturned")
            if local_name(root.tag).lower().find("exception") >= 0:
                item["error"] = "WFS returned an exception document"
                item["response_excerpt"] = raw[:1200].decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            item["error"] = f"HTTP {exc.code}: {exc.reason}"
            try:
                item["response_excerpt"] = exc.read(1200).decode("utf-8", "replace")
            except Exception:
                pass
        except Exception as exc:
            item["error"] = f"{type(exc).__name__}: {exc}"
        report["checks"].append(item)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if any(c.get("numberMatched") not in (None, "0") for c in report["checks"]) else 1

if __name__ == "__main__":
    sys.exit(main())
