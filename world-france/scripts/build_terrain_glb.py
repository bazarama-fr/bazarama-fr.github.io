#!/usr/bin/env python3
"""Build a lightweight GLB terrain mesh from the real IGN ground MNT.

This deliberately exports measured terrain only. Building and vegetation point
clouds remain separate source layers until a geometry reconstruction stage is
implemented; no fake extruded footprints are generated here.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
import trimesh


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("raster", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-side", type=int, default=401)
    parser.add_argument("--vertical-exaggeration", type=float, default=1.0)
    args = parser.parse_args()

    if args.max_side < 2:
        parser.error("--max-side must be >= 2")

    with rasterio.open(args.raster) as src:
        band = src.read(1, masked=True, out_shape=(
            min(args.max_side, src.height),
            min(args.max_side, src.width),
        ))
        transform = src.transform * src.transform.scale(
            src.width / band.shape[1], src.height / band.shape[0]
        )
        crs = str(src.crs)
        nodata = src.nodata

    values = np.asarray(band.filled(np.nan), dtype=np.float64)
    valid = np.isfinite(values)
    if nodata is not None:
        valid &= values != nodata
    if valid.sum() < 4:
        raise RuntimeError("Not enough valid ground elevations to build terrain")

    # Fill small raster holes using nearest valid sample, preserving measured
    # elevations wherever the source has data.
    from scipy.ndimage import distance_transform_edt
    nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    filled = values[tuple(nearest)]
    rows, cols = np.indices(filled.shape)
    xs = transform.c + (cols + 0.5) * transform.a
    ys = transform.f + (rows + 0.5) * transform.e
    origin_x, origin_y = float(xs.mean()), float(ys.mean())
    z0 = float(np.nanmin(values[valid]))
    vertices = np.column_stack((
        (xs - origin_x).ravel(),
        (ys - origin_y).ravel(),
        ((filled - z0) * args.vertical_exaggeration).ravel(),
    )).astype(np.float32)

    h, w = filled.shape
    faces = []
    for r in range(h - 1):
        a = r * w
        b = (r + 1) * w
        for c in range(w - 1):
            i = a + c
            # Consistent winding, two triangles per raster cell.
            faces.append((i, i + 1, i + w))
            faces.append((i + 1, i + w + 1, i + w))
    mesh = trimesh.Trimesh(vertices=vertices, faces=np.asarray(faces, dtype=np.int64), process=False)
    mesh.visual.face_colors = np.tile(np.array([91, 126, 87, 255], dtype=np.uint8), (len(mesh.faces), 1))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    glb = trimesh.Scene(mesh).export(file_type="glb")
    args.out.write_bytes(glb)

    report = {
        "success": True,
        "source_raster": str(args.raster),
        "output_glb": str(args.out),
        "source_crs": crs,
        "origin_lambert93": [origin_x, origin_y, z0],
        "source_resolution_m": [abs(transform.a), abs(transform.e)],
        "mesh_grid": [int(w), int(h)],
        "vertices": int(len(vertices)),
        "triangles": int(len(faces)),
        "valid_source_cells": int(valid.sum()),
        "filled_nodata_cells": int((~valid).sum()),
        "elevation_range_m": [float(values[valid].min()), float(values[valid].max())],
        "vertical_exaggeration": args.vertical_exaggeration,
        "limitations": [
            "Terrain mesh is derived from the classified ground raster.",
            "Buildings and vegetation are not reconstructed in this GLB.",
            "No façade textures or photorealistic materials are generated.",
            "Local coordinates are relative to origin_lambert93 and require geospatial placement by the viewer.",
        ],
    }
    args.out.with_suffix(".report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
