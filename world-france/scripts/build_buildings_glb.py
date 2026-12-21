#!/usr/bin/env python3
"""Build a first measured BD TOPO building-volume GLB for the Delle LiDAR sample.

Footprints and vertical attributes come from IGN BD TOPO. This is a conservative
flat-cap geometry stage: it does not pretend to infer pitched roofs or façades.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh
from pyproj import Transformer
from shapely.geometry import Polygon, shape
from shapely.ops import triangulate, transform as transform_geometry

SOURCE_CRS = "EPSG:4326"
TARGET_CRS = "EPSG:2154"


def polygon_parts(geometry):
    geom = shape(geometry)
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type == "MultiPolygon":
        return list(geom.geoms)
    return []


def feature_base_z(feature, polygon):
    props = feature.get("properties") or {}
    value = props.get("altitude_minimale_sol")
    if value is not None:
        return float(value), "BD_TOPO.altitude_minimale_sol"
    # GeoJSON coordinate Z is retained by the IGN footprint service on some features.
    coords = list(polygon.exterior.coords)
    zs = [c[2] for c in coords if len(c) > 2 and c[2] is not None]
    if zs:
        return float(np.median(zs)), "GeoJSON footprint Z"
    return None, None


def roof_z(feature, base_z):
    props = feature.get("properties") or {}
    top = props.get("altitude_maximale_toit")
    if top is not None and float(top) > base_z:
        return float(top), "BD_TOPO.altitude_maximale_toit"
    height = props.get("hauteur")
    if height is not None and float(height) > 0:
        return base_z + float(height), "base + BD_TOPO.hauteur"
    return None, None


def add_triangle(vertices, faces, points):
    start = len(vertices)
    vertices.extend([[float(p[0]), float(p[1]), float(p[2])] for p in points])
    faces.append([start, start + 1, start + 2])


def build_part(poly, base_z, top_z, transformer, vertices, faces, walls_only=False):
    projected = transform_geometry(transformer.transform, poly)
    if projected.is_empty or projected.area < 1.0:
        return 0
    # Keep roof triangulation inside the footprint, including concave outlines.
    roof_triangles = [] if walls_only else [t for t in triangulate(projected)
                      if projected.covers(t.representative_point())]
    for tri in roof_triangles:
        coords = list(tri.exterior.coords)[:3]
        # IGN GeoJSON footprints may carry a third coordinate (Z); the
        # triangulation is horizontal, so intentionally use only X and Y.
        add_triangle(vertices, faces, [(coord[0], coord[1], top_z) for coord in coords])

    rings = [projected.exterior, *projected.interiors]
    wall_count = 0
    for ring in rings:
        coords = list(ring.coords)
        for a, b in zip(coords, coords[1:]):
            p0 = (a[0], a[1], base_z)
            p1 = (b[0], b[1], base_z)
            p2 = (b[0], b[1], top_z)
            p3 = (a[0], a[1], top_z)
            add_triangle(vertices, faces, [p0, p1, p2])
            add_triangle(vertices, faces, [p0, p2, p3])
            wall_count += 2
    return len(roof_triangles) + wall_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--origin-x", type=float, default=1000300.0,
                        help="Lambert-93 local origin easting (m)")
    parser.add_argument("--origin-y", type=float, default=6718500.0,
                        help="Lambert-93 local origin northing (m)")
    parser.add_argument("--walls-only", action="store_true",
                        help="Omit flat roof caps when measured roof facets are provided separately")
    args = parser.parse_args()

    data = json.loads(args.geojson.read_text(encoding="utf-8"))
    transformer = Transformer.from_crs(SOURCE_CRS, TARGET_CRS, always_xy=True)
    vertices, faces = [], []
    included = 0
    skipped_no_base = 0
    skipped_no_roof = 0
    source_z_counts = {}
    roof_z_counts = {}
    feature_count = len(data.get("features", []))

    for feature in data.get("features", []):
        for poly in polygon_parts(feature.get("geometry") or {}):
            base, base_source = feature_base_z(feature, poly)
            if base is None:
                skipped_no_base += 1
                continue
            top, top_source = roof_z(feature, base)
            if top is None:
                skipped_no_roof += 1
                continue
            if top <= base:
                skipped_no_roof += 1
                continue
            before = len(faces)
            build_part(poly, base, top, transformer, vertices, faces, walls_only=args.walls_only)
            if len(faces) > before:
                included += 1
                source_z_counts[base_source] = source_z_counts.get(base_source, 0) + 1
                roof_z_counts[top_source] = roof_z_counts.get(top_source, 0) + 1

    if not faces:
        raise RuntimeError("No buildings had sufficient measured footprint and height data")

    # Local Lambert-93 coordinates keep the GLB numerically stable.
    mesh_vertices = np.asarray(vertices, dtype=np.float64)
    mesh_vertices[:, 0] -= args.origin_x
    mesh_vertices[:, 1] -= args.origin_y
    mesh = trimesh.Trimesh(vertices=mesh_vertices, faces=np.asarray(faces), process=True)
    mesh.remove_unreferenced_vertices()
    mesh.visual.face_colors = np.tile(np.array([205, 184, 151, 255], dtype=np.uint8), (len(mesh.faces), 1))
    scene = trimesh.Scene()
    scene.add_geometry(mesh, node_name="delle-bdtopo-building-volumes")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(scene.export(file_type="glb"))

    report = {
        "success": True,
        "source": "IGN BD TOPO V3 batiment",
        "source_crs": SOURCE_CRS,
        "projected_crs": TARGET_CRS,
        "local_origin_lambert93": [args.origin_x, args.origin_y],
        "source_features": feature_count,
        "building_parts_meshed": included,
        "skipped_missing_ground_altitude": skipped_no_base,
        "skipped_missing_roof_altitude_or_height": skipped_no_roof,
        "vertices": int(len(mesh.vertices)),
        "triangles": int(len(mesh.faces)),
        "ground_elevation_sources": source_z_counts,
        "roof_elevation_sources": roof_z_counts,
        "roof_geometry": "open wall shells; measured LiDAR roof facets are supplied separately" if args.walls_only else "flat cap from measured BD TOPO maximum roof altitude or height attribute",
        "limitations": [
            "This is a first wall-shell massing model; measured roof facets are a separate mesh.",
            "No façade imagery, window geometry or photorealistic textures are generated.",
            "Buildings without usable ground and roof elevation/height attributes are omitted rather than assigned invented heights.",
            "Local coordinates require the viewer to apply the Lambert-93 origin transform."
        ]
    }
    args.out.with_suffix(".report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
