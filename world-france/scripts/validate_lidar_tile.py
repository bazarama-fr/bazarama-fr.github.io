#!/usr/bin/env python3
"""Validate a locally downloaded IGN LiDAR HD LAZ/COPC file with PDAL.

Requirements: PDAL CLI available on PATH.
Usage:
  python3 world-france/scripts/validate_lidar_tile.py /path/to/tile.copc.laz
  python3 world-france/scripts/validate_lidar_tile.py tile.copc.laz --out tile-validation.json

This performs metadata/schema/statistics inspection only. It does not mesh or
reproject the source and never uploads raw point clouds.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def run_pdal(pdal: str, mode: str, path: Path) -> dict:
    proc = subprocess.run(
        [pdal, "info", f"--{mode}", str(path)],
        check=False, capture_output=True, text=True, timeout=180,
    )
    result = {
        "command": ["pdal", "info", f"--{mode}", str(path)],
        "returncode": proc.returncode,
    }
    if proc.stdout.strip():
        try:
            result["json"] = json.loads(proc.stdout)
        except json.JSONDecodeError:
            result["stdout_excerpt"] = proc.stdout[:4000]
    if proc.stderr.strip():
        result["stderr_excerpt"] = proc.stderr[:2000]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tile", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    tile = args.tile.expanduser().resolve()
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "file": str(tile),
        "exists": tile.is_file(),
        "validation_scope": ["metadata", "schema", "statistics"],
        "note": "Inspection only. No geometry conversion, CRS transformation or visual validation was performed.",
    }
    if not tile.is_file():
        report["error"] = "Input file does not exist."
        exit_code = 2
    elif tile.suffix.lower() not in {".laz", ".las"} and not tile.name.lower().endswith((".copc.laz", ".copc.las")):
        report["warning"] = "Unexpected extension; PDAL will still be asked to inspect the file."
        exit_code = 0
    else:
        pdal = shutil.which("pdal")
        if not pdal:
            report["error"] = "PDAL CLI not found on PATH. Install PDAL before validating LAZ/COPC."
            exit_code = 3
        else:
            report["size_bytes"] = tile.stat().st_size
            report["pdal_version"] = subprocess.run(
                [pdal, "--version"], capture_output=True, text=True, timeout=15
            ).stdout.strip()
            for mode in ("metadata", "schema", "stats"):
                report[mode] = run_pdal(pdal, mode, tile)
            failed = [mode for mode in ("metadata", "schema", "stats")
                      if report[mode].get("returncode") != 0]
            report["checks_passed"] = not failed
            report["failed_checks"] = failed
            exit_code = 1 if failed else 0

    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.expanduser().write_text(output + "\n", encoding="utf-8")
    print(output)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
