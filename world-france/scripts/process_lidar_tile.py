#!/usr/bin/env python3
"""Create mobile-pipeline source layers from one validated local IGN COPC/LAZ tile.

Requires PDAL with COPC/LAZ and GDAL writer support. This script does not
create building meshes or claim photorealistic façades. It extracts classified
point subsets and a ground elevation raster, retaining source CRS/datum.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

CLASSES = {
    "ground": "Classification[2:2]",
    "buildings": "Classification[6:6]",
    "low_vegetation": "Classification[3:3]",
    "medium_vegetation": "Classification[4:4]",
    "high_vegetation": "Classification[5:5]",
    "water": "Classification[9:9]",
}


def run_pipeline(pdal: str, name: str, stages: list[dict], output: Path) -> dict:
    pipeline_file = output / f".{name}.pipeline.json"
    pipeline_file.write_text(json.dumps({"pipeline": stages}, indent=2), encoding="utf-8")
    try:
        proc = subprocess.run(
            [pdal, "pipeline", str(pipeline_file)],
            capture_output=True, text=True, timeout=3600,
        )
        return {
            "pipeline": pipeline_file.name,
            "returncode": proc.returncode,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-4000:],
            "output_exists": (output / name).is_file(),
            "output_bytes": (output / name).stat().st_size if (output / name).is_file() else 0,
        }
    finally:
        pipeline_file.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tile", type=Path, help="Local .copc.laz, .laz or .las source")
    parser.add_argument("--out-dir", type=Path, default=Path("world-france-output"))
    parser.add_argument("--resolution", type=float, default=0.5,
                        help="Ground raster pixel size in source CRS units (default: 0.5 m)")
    parser.add_argument("--bounds", help='Optional PDAL bounds, e.g. "([xmin,xmax],[ymin,ymax])"')
    args = parser.parse_args()

    source = args.tile.expanduser().resolve()
    out = args.out_dir.expanduser().resolve()
    if not source.is_file():
        parser.error(f"Source file does not exist: {source}")
    if not source.name.lower().endswith((".copc.laz", ".laz", ".las")):
        parser.error("Expected a .copc.laz, .laz or .las file")
    if args.resolution <= 0:
        parser.error("--resolution must be positive")

    pdal = shutil.which("pdal")
    if not pdal:
        print(json.dumps({"error": "PDAL CLI not found on PATH"}), file=sys.stderr)
        return 3

    out.mkdir(parents=True, exist_ok=True)
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(source),
        "source_bytes": source.stat().st_size,
        "resolution": args.resolution,
        "bounds": args.bounds,
        "outputs": {},
        "limitations": [
            "Source CRS and vertical datum are retained; no reprojection is performed.",
            "Class 6 extraction is a point subset, not reconstructed building geometry.",
            "Vegetation classes are point subsets, not tree meshes.",
            "Ground raster is an elevation surface, not a Cesium terrain package.",
            "No façade textures or photorealistic materials are generated.",
        ],
    }

    def reader() -> dict:
        stage = {"type": "readers.copc" if source.name.lower().endswith(".copc.laz") else "readers.las",
                 "filename": str(source)}
        if args.bounds:
            stage["bounds"] = args.bounds
        return stage

    failed = []
    for layer, expression in CLASSES.items():
        filename = f"{layer}.copc.laz"
        stages = [reader(), {"type": "filters.range", "limits": expression},
                  {"type": "writers.copc", "filename": str(out / filename)}]
        result = run_pipeline(pdal, filename, stages, out)
        # Water is optional in a local crop. PDAL returns success but does not
        # create a COPC file when class 9 has no points in the selected area.
        result["empty_optional_layer"] = (
            layer == "water" and result["returncode"] == 0
            and not result["output_exists"]
        )
        report["outputs"][layer] = result
        if result["returncode"] != 0 or (
            not result["output_exists"] and layer != "water"
        ):
            failed.append(layer)

    dem_name = "ground-mnt.tif"
    dem_stages = [
        reader(),
        {"type": "filters.range", "limits": "Classification[2:2]"},
        {"type": "writers.gdal", "filename": str(out / dem_name),
         "resolution": args.resolution, "output_type": "idw",
         "dimension": "Z", "data_type": "float32", "nodata": -9999},
    ]
    dem_result = run_pipeline(pdal, dem_name, dem_stages, out)
    report["outputs"]["ground_mnt"] = dem_result
    if dem_result["returncode"] != 0 or not dem_result["output_exists"]:
        failed.append("ground_mnt")

    report["failed_outputs"] = failed
    report["success"] = not failed
    report_path = out / "processing-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
