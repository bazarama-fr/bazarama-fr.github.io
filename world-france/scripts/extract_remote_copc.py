#!/usr/bin/env python3
"""Extract a small local COPC clip from a remote IGN COPC using HTTP range reads.

Requires PDAL with readers.copc and writers.copc. A spatial bounds argument
is mandatory so the script cannot accidentally materialize an entire 1 km tile.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Verified IGN /chunk/telechargement/ COPC URL")
    parser.add_argument("--bounds", required=True,
                        help='PDAL bounds, e.g. "([1001200,1001600],[6719300,6719700])"')
    parser.add_argument("--out", type=Path, required=True, help="Local output .copc.laz")
    args = parser.parse_args()

    if not args.url.startswith("https://data.geopf.fr/chunk/telechargement/"):
        parser.error("Use a verified IGN URL under https://data.geopf.fr/chunk/telechargement/")
    if ".copc.laz" not in args.url.lower():
        parser.error("URL must point to a .copc.laz asset")
    output = args.out.expanduser().resolve()
    if output.suffix.lower() != ".laz" or not output.name.lower().endswith(".copc.laz"):
        parser.error("Output must end in .copc.laz")

    pdal = shutil.which("pdal")
    if not pdal:
        print(json.dumps({"error": "PDAL CLI not found on PATH"}), file=sys.stderr)
        return 3

    pipeline = {
        "pipeline": [
            {"type": "readers.copc", "filename": args.url, "bounds": args.bounds},
            {"type": "writers.copc", "filename": str(output)},
        ]
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    pipeline_path = output.with_suffix(".pipeline.json")
    pipeline_path.write_text(json.dumps(pipeline, indent=2), encoding="utf-8")
    started = datetime.now(timezone.utc).isoformat()
    try:
        proc = subprocess.run(
            [pdal, "pipeline", str(pipeline_path)],
            capture_output=True, text=True, timeout=3600,
        )
    finally:
        pipeline_path.unlink(missing_ok=True)

    report = {
        "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "source_url": args.url,
        "bounds": args.bounds,
        "output": str(output),
        "returncode": proc.returncode,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-4000:],
        "output_exists": output.is_file(),
        "output_bytes": output.stat().st_size if output.is_file() else 0,
        "note": "The remote source was accessed through PDAL COPC range reads; output is a clipped local COPC, not a 3D mesh.",
    }
    report_path = output.with_suffix(".extract-report.json")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if proc.returncode == 0 and output.is_file() else 1


if __name__ == "__main__":
    raise SystemExit(main())
