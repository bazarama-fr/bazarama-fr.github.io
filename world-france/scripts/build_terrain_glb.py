#!/usr/bin/env python3
"""Build a lightweight GLB terrain mesh from the real IGN ground MNT.

This deliberately exports measured terrain only. Building and vegetation point
clouds remain separate source layers until their geometry reconstruction stage.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
import trimesh
from scipy.ndimage import distance_transform_edt


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("raster", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-side", type=int, default=401)\n    parser.add_argument("--origin-x", type=float, default=1000300.0)\n    parser.add_argument("--origin-y", type=float, default=6718500.0)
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
        crs, nodata = str(src.crs), src.nodata

    values = np.asarray(band.filled(np.nan), dtype=np.float64)
    valid = np.isfinite(values)
    if nodata is not None:
        valid &= values != nodata
    if valid.sum() < 4:
        raise RuntimeError("Not enough valid ground elevations to build terrain")

    nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    filled = values[tuple(nearest)]
    rows, cols = np.indices(filled.shape)
    xs = transform.c + (cols + 0.5) * transform.a
    ys = transform.f + (rows + 0.5) * transform.e
    origin_x, origin_y = args.origin_x, args.origin_y
    z0 = float(np.nanmin(values[valid]))
    vertices = np.column_stack((
        (xs - origin_x).ravel(),
        (ys - origin_y).ravel(),
        ((filled - z0) * args.vertical_exaggeration).ravel(),
    )).astype(np.float32)

    h, w = filled.shape
    faces = np.empty(((h - 1) * (w - 1) * 2, 3), dtype=np.int64)
    k = 0
    for r in range(h - 1):
        for c in range(w - 1):
            i = r * w + c
            # Rows run southward (negative Y); this winding makes normals face up.
            faces[k] = (i, i + w, i + 1)
            faces[k + 1] = (i + 1, i + w, i + w + 1)
            k += 2

    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    mesh.fix_normals()
    if not np.all(mesh.face_normals[:, 2] > 0):
        raise RuntimeError("Terrain mesh contains downward-facing triangles")
    mesh.visual.face_colors = np.tile(
        np.array([91, 126, 87, 255], dtype=np.uint8), (len(mesh.faces), 1)
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(trimesh.Scene(mesh).export(file_type="glb"))

    report = {
        "success": True,
        "source_raster": str(args.raster),
        "output_glb": str(args.out),
        "source_crs": crs,
        "origin_lambert93": [origin_x, origin_y, z0],\n        "horizontal_local_origin_shared": True,
        "source_resolution_m": [abs(transform.a), abs(transform.e)],
        "mesh_grid": [int(w), int(h)],
        "vertices": int(len(vertices)),
        "triangles": int(len(faces)),
        "upward_facing_normals": bool(np.all(mesh.face_normals[:, 2] > 0)),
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
