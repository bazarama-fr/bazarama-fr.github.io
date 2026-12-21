#!/usr/bin/env python3
"""Create Cesium local-ENU placement metadata using official IGN69/RAF20 conversion."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from pyproj import Transformer
from pyproj.transformer import TransformerGroup

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("terrain_report",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    report=json.loads(a.terrain_report.read_text())
    ox,oy,z0=report["origin_lambert93"]
    # Compound CRS combines Lambert-93 with NGF-IGN69. The vertical operation
    # must use IGN's RAF20 grid; never silently substitute a constant offset.
    network.set_network_enabled(True)\n    group=TransformerGroup("EPSG:2154+5720","EPSG:4979",always_xy=True)
    if not group.transformers:
      raise RuntimeError("No EPSG:2154+5720 to EPSG:4979 operation is available.")
    transformer=group.transformers[0]
    lon,lat,h=transformer.transform(ox,oy,z0)
    if not all(map(lambda v: isinstance(v,(int,float)) and abs(v)<1e8,[lon,lat,h])):
      raise RuntimeError("Vertical/horizontal coordinate transformation returned invalid values.")
    grids=[]
    for op in transformer.operations:
      for grid in op.grids:
        grids.append({"short_name":grid.short_name,"available":grid.available,"url":grid.url})
    if not group.best_available:
      raise RuntimeError("Best geodetic operation unavailable; RAF20 grid may be missing. Refusing approximate placement.")
    result={
      "success":True,
      "horizontal_crs":"EPSG:2154",
      "vertical_crs":"EPSG:5720 NGF-IGN69",
      "target_crs":"EPSG:4979 WGS84 3D",
      "vertical_operation":"IGN RAF20 where required by PROJ operation",
      "lambert93_origin_m":[ox,oy],
      "ign69_origin_m":z0,
      "cesium_origin":{"longitude_deg":lon,"latitude_deg":lat,"ellipsoid_height_m":h},
      "asset_local_coordinates":"X=easting-originX; Y=northing-originY; Z terrain is relative to IGN69 origin; buildings and vegetation Z are absolute IGN69 and must be shifted by -originZ",
      "best_available_operation":group.best_available,
      "grids":grids
    }
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
