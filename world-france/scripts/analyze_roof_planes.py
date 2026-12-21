#!/usr/bin/env python3
"""Associate measured class-6 LiDAR points with BD TOPO footprints and fit roof planes.

This is a diagnostic stage, not a finished multi-facet roof mesh.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely.ops import transform as transform_geometry
from shapely.strtree import STRtree


def polygon_parts(geometry):
    geom = shape(geometry)
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type == "MultiPolygon":
        return list(geom.geoms)
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path)
    parser.add_argument("points_csv", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--min-points", type=int, default=30)
    args = parser.parse_args()

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)
    geometries, owners = [], []
    data = json.loads(args.geojson.read_text(encoding="utf-8"))
    for feature_index, feature in enumerate(data.get("features", [])):
        for polygon in polygon_parts(feature.get("geometry") or {}):
            projected = transform_geometry(transformer.transform, polygon)
            if not projected.is_empty:
                geometries.append(projected)
                owners.append(feature_index)

    samples = defaultdict(list)
    total_points = 0
    assigned_points = 0
    if geometries:
        tree = STRtree(geometries)
        with args.points_csv.open(newline="", encoding="utf-8-sig") as source:
            reader = csv.DictReader(source)
            required = {"X", "Y", "Z"}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                raise RuntimeError(
                    "PDAL CSV must contain X,Y,Z headers; received: "
                    + repr(reader.fieldnames)
                )
            for row in reader:
                try:
                    x, y, z = float(row["X"]), float(row["Y"]), float(row["Z"])
                except (TypeError, ValueError):
                    continue
                total_points += 1
                point = Point(x, y)
                for candidate in tree.query(point):
                    index = int(candidate)
                    if geometries[index].covers(point):
                        samples[owners[index]].append((x, y, z))
                        assigned_points += 1
                        break

    estimates = []
    for feature_index, points in samples.items():
        values = np.asarray(points, dtype=float)
        if len(values) < args.min_points:
            continue
        center_x, center_y = values[:, :2].mean(axis=0)
        design = np.column_stack((
            values[:, 0] - center_x,
            values[:, 1] - center_y,
            np.ones(len(values)),
        ))
        coefficients, _, _, _ = np.linalg.lstsq(design, values[:, 2], rcond=None)
        residuals = values[:, 2] - design @ coefficients
        slope = float(np.degrees(np.arctan(np.hypot(coefficients[0], coefficients[1]))))
        estimates.append({
            "feature_index": feature_index,
            "roof_points": int(len(values)),
            "plane_a": float(coefficients[0]),
            "plane_b": float(coefficients[1]),
            "plane_z_at_centroid": float(coefficients[2]),
            "centroid_lambert93": [float(center_x), float(center_y)],
            "slope_degrees": slope,
            "rmse_m": float(np.sqrt(np.mean(residuals ** 2))),
            "z_min_m": float(values[:, 2].min()),
            "z_max_m": float(values[:, 2].max()),
        })

    report = {
        "source": "IGN LiDAR HD class 6 + BD TOPO",
        "input_class6_points": total_points,
        "points_assigned_to_footprints": assigned_points,
        "buildings_with_plane_estimate": len(estimates),
        "minimum_points_per_building": args.min_points,
        "roof_plane_estimates": estimates,
        "limitations": [
            "One least-squares plane per building is diagnostic only.",
            "Complex roofs require multi-plane segmentation (RANSAC/region growing).",
            "This report does not yet generate pitched-roof geometry.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "input_points": total_points,
        "assigned_points": assigned_points,
        "buildings_with_plane_estimate": len(estimates),
        "report": str(args.out),
    }, indent=2))


if __name__ == "__main__":
    main()
